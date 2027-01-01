#!/usr/bin/env python3
"""Tests of the tools that approve builds and prices, on made-up examples only: each good one passes, each bad one is refused.

Legality (obtainable.py), supports (support_check.py) and saved prices (prices.py). Item
legality as a whole is in test_affix_check.py and craft odds are in test_craft_odds.py. Needs no game data and no prices.

  python tools/tests/test_approvals.py
"""
import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import gear_search  # noqa: E402
import mana_fix  # noqa: E402
import obtainable as ob  # noqa: E402
import own_data  # noqa: E402
import prices  # noqa: E402
import repoe_items_capture  # noqa: E402
import support_check as sc  # noqa: E402


LIMITED_RUNES = ob.limited_runes  # the real one: Legality swaps it for a made-up game's
NEVER_RARE = ob.never_rare


def gem(name, status="", notes="", kind="active"):
    return {"name": name, "name_1_0": name, "notes_1_0": notes, "data_status": status, "kind": kind, "tags": ""}


def made_up_pool(name):
    """Boots that roll life up to 50 and speed up to 30, and one corrupted line."""
    out = defaultdict(list)
    for section, family, line, mod in (("prefix", "Life", "+(10-50) to maximum Life", "Life1"), ("prefix", "Speed", "(10-30)% increased Movement Speed", "Speed1"),
                                       ("corrupted", "Fire", "+(1-3)% to maximum Fire Resistance", "Fire1"), ("special: decay tag", "Decay", "(5-9)% increased Decay", "Decay1")):
        key, nums = ob.shape(line)
        out[key].append((section, family, nums, mod))
    return out if name == "boots" else defaultdict(list)


GAME = {  # what the made-up game holds
    "gem_index": lambda: {g["name"].lower(): g for g in (gem("Fine Bolt"), gem("Lost Bolt", notes="unobtainable"), gem("Old Bolt", status="legacy in PoB"))},
    "gem_ids": lambda: {"Metadata/Items/Gems/Fine": "Fine Bolt", "Metadata/Items/Gems/Lost": "Lost Bolt"},
    "uniques": lambda: ({"made-up crown", "gone crown"}, {"gone crown"}),
    "unique_bases": lambda: {"made-up crown": "Plain Crown"},
    "bases": lambda: {"Plain Boots": {"boots"}, "Runemastered Boots": {"boots"}},
    "never_rare": lambda: {"Runemastered Boots": "it is only made from Gone Crown"},
    "tree": lambda: ({"10", "11"}, {"Real Notable"}),
    "pool": made_up_pool,
    "mod_texts": lambda: {},
    "limited_runes": lambda: {"Lone Rune": 1},
    "shared_runes": lambda: {"Old Eye": "Ancient Thing", "Old Skull": "Ancient Thing"},
}


class BasesOfRares(unittest.TestCase):
    def test_which_bases_no_rare_can_have(self):
        made = {"release_state": "unique_only", "made_from": ["Hoghunt"]}
        rows = [{"id": f"Metadata/Items/{i}", "name": n, "release_state": "released", **more} for i, n, more in (
            ("Weapons/FourMace3VerisiumUnique1", "Runemastered Club", made), ("Weapons/FourBow2Verisium", "Runeforged Bow", {}),
            ("Armours/FourGloves4Verisium", "Runeforged Gloves", {}), ("Weapons/FourMace3Cruel", "Old Maul", {}), ("Rings/FourRing13a", "Two-Stone Ring", {}),
            ("Helmets/FourHelmetDemigod", "Golden Hat", {}), ("Gloves/FourGlovesDexIntAscendancy", "Stone Hands", {}),
            ("Armours/FourBoots4Cruel", "Shared Boots", {}), ("Armours/FourBoots4", "Shared Boots", {}), ("Weapons/FourSceptreUnique1", "Shrine Sceptre", {}))]
        NEVER_RARE.cache_clear()
        self.addCleanup(NEVER_RARE.cache_clear)
        with mock.patch.object(ob.db, "rows", lambda path: rows):
            self.assertEqual(set(NEVER_RARE()), {"Runemastered Club", "Runeforged Bow", "Old Maul", "Two-Stone Ring", "Golden Hat", "Stone Hands"})
            self.assertEqual(NEVER_RARE()["Runemastered Club"], "it is only made from Hoghunt")
            self.assertIn("Martial Artist", NEVER_RARE()["Stone Hands"])
            self.assertEqual(ob.turned_bases(["1", "39595"]), {"Stone Hands"})   # with the passive the character does wear them
            self.assertEqual(ob.turned_bases(["1"]), set())

    def test_no_search_offers_gloves_that_only_a_passive_makes(self):
        """An Invoker was planned in Fists of Stone (29 December 2026), and a rare Golden Visage."""
        NEVER_RARE.cache_clear()
        text = "Rarity: RARE\nNew\nFists of Stone\nImplicits: 0\n+20 to maximum Life"
        with mock.patch.object(ob, "never_rare", NEVER_RARE):
            plain, artist = mana_fix.Gear(60), mana_fix.Gear(60, ob.turned_bases(["39595"]))
            self.assertFalse({"Fists of Stone", "Runeforged Fists of Stone", "Golden Visage"} & set(plain.bases))
            self.assertIn("Fists of Stone", artist.bases)
            self.assertTrue(gear_search.cannot_exist(text))
            self.assertFalse(gear_search.cannot_exist(text, artist.turned))

    def test_the_recipes_say_which_unique_a_rune_made_base_needs(self):
        bases = [{"Id": f"Items/{i}"} for i in ("FourBow", "FourBowVerisium", "FourGlovesVerisium", "FourBowVerisiumUnique1", "GlovesAscendancyVerisium")]
        words = [{"Text": "Void"}, {"Text": "Slivertongue"}]
        crafts = [{"NewBaseType": "1", "UniqueName": "1"}, {"NewBaseType": "2", "UniqueName": "1"}, {"NewBaseType": "2", "UniqueName": "0"}]
        self.assertEqual(repoe_items_capture.unique_only_bases(crafts, bases, words), {"Items/FourBowVerisium": ["Slivertongue"], "Items/FourBowVerisiumUnique1": []})


class UsableByTheClass(unittest.TestCase):
    """What another class or ascendancy has: made-up passives and skills, the real Fists of Stone."""

    def setUp(self):
        made = {"ascendancies": {"Monk1": "Martial Artist", "Monk2": "Invoker", "Witch3": "Lich", "Witch3b": "Abyssal Lich"},
                "ascendancy_nodes": {"39595": ("Martial Artist", "Way of the Stonefist", "MA9", ""), "7": ("Invoker", "Storm Form", "IN1", ""), "8": ("Lich", "Bone Form", "LI1", "")},
                "ascendancy_skills": {"storm skill": {"7": "Invoker"}}, "gem_ids": {"Gem/Storm": "Storm Skill"}}
        for name, value in made.items():
            patch = mock.patch.object(ob, name, lambda v=value: v)
            patch.start()
            self.addCleanup(patch.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    GLOVES = "Rarity: RARE\nNew\nFists of Stone\nImplicits: 0"

    def things(self, own, passives=(), skills=(), items=()):
        return [thing for thing, _ in ob.not_for(own, passives, skills, items)]

    def test_fists_of_stone_are_for_the_martial_artist_who_makes_them(self):
        self.assertEqual(self.things("Monk2", items=[self.GLOVES]), ["Fists of Stone"])
        self.assertEqual(self.things("Monk1", items=[self.GLOVES]), ["Fists of Stone"])   # without the passive
        self.assertEqual(self.things("Monk1", ["39595"], items=[self.GLOVES]), [])

    def test_passives_and_skills_of_another_ascendancy(self):
        self.assertEqual(self.things("Monk1", ["7"]), ["Storm Form"])
        self.assertEqual(self.things("Monk2", ["7"], ["Storm Skill"]), [])
        self.assertEqual(self.things("Monk2", [], ["Storm Skill"]), ["Storm Skill"])
        self.assertEqual(self.things("Witch3b", ["8"]), [])   # the Abyssal Lich is a Lich
        self.assertEqual(self.things(None, ["7"]), ["Storm Form"])

    def test_an_item_that_names_its_class(self):
        item = "Rarity: UNIQUE\nOdd Hat\nPlain Crown\nRequires Class Witch\nImplicits: 0"
        self.assertEqual(self.things("Monk2", items=[item]), ["Odd Hat"])
        self.assertEqual(self.things("Witch3", items=[item]), [])

    def test_a_pob_file_and_a_planner_file(self):
        path = self.folder / "made up.xml"
        path.write_text(f'''<PathOfBuilding2><Skills><SkillSet title="Late"><Skill source="Tree:7"><Gem nameSpec="Storm Skill"/></Skill></SkillSet></Skills><Items><Item id="1">{self.GLOVES}</Item>
            <ItemSet title="Late"><Slot name="Gloves" itemId="1"/></ItemSet><ItemSet title="Early"/></Items>
            <Tree><Spec title="Late" ascendancyInternalId="Monk2" nodes="1"/><Spec title="Early" ascendancyInternalId="Monk2" nodes="7"/></Tree></PathOfBuilding2>''', encoding="utf-8")
        self.assertEqual({(t, *w) for (t, _), w in ob.wrong_class(path).items()}, {("Fists of Stone", "Late")})
        plan = self.folder / "made up.build"
        plan.write_text(json.dumps({"ascendancy": "Monk2", "passives": [{"id": "LI1"}], "skills": [{"id": "Gem/Storm"}],
                                    "inventory_slots": [{"additional_text": "<rgb(1, 1, 1)>{<b>{New\nFists of Stone}}"}]}), encoding="utf-8")
        self.assertEqual({t for t, _ in ob.wrong_class(plan)}, {"Bone Form", "Storm Skill", "Fists of Stone"})


class Legality(unittest.TestCase):
    def setUp(self):
        for name, value in GAME.items():
            patch = mock.patch.object(ob, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "made up.xml"

    def build(self, gems="Fine Bolt", nodes="10,11", version="1_0", item="", worn=True):
        text = "".join(f'<Gem nameSpec="{g}"/>' for g in gems.split(",") if g)
        slot = '<Slot name="Boots" itemId="1"/>' if worn else ""
        self.path.write_text(f'<PathOfBuilding2><Skills><SkillSet title="Late"><Skill>{text}</Skill></SkillSet></Skills><Items><Item id="1">{item}</Item>'
                             f'<ItemSet title="Late">{slot}</ItemSet></Items><Tree><Spec title="Late" treeVersion="{version}" nodes="{nodes}"/></Tree></PathOfBuilding2>',
                             encoding="utf-8")
        return {(level, kind, thing) for (level, kind, thing, _), where in ob.check_xml(self.path).items() if where == {"Late"}}

    def boots(self, *mods, base="Plain Boots", rarity="RARE", extra="", title="Made Up"):
        return "\n".join([f"Rarity: {rarity}", title, base, *([extra] if extra else []), "Implicits: 0", *mods])

    def test_a_limited_rune_is_worn_once(self):
        def hits(*slots, rune="Lone Rune"):
            items = "".join(f'<Item id="{i}">Rarity: RARE\nMade Up\nPlain Boots\nRune: {rune}\nImplicits: 0</Item>' for i in range(len(slots)))
            worn = "".join(f'<Slot name="{name}" itemId="{i}"/>' for i, name in enumerate(slots))
            root = ob.ET.fromstring(f'<PathOfBuilding2><Items>{items}<ItemSet title="Late">{worn}</ItemSet></Items></PathOfBuilding2>')
            return ob.too_many_runes(root)

        self.assertEqual(hits("Boots", "Gloves"), [("Late", "Lone Rune", "worn 2 times, limited to 1")])
        self.assertEqual(hits("Boots"), [])
        self.assertEqual(hits("Boots", "Gloves", rune="Common Rune"), [])
        self.assertEqual(hits("Weapon 1", "Weapon 1 Swap"), [])
        self.assertEqual(hits("Boots", rune="Old Eye\nRune: Old Skull"), [("Late", "Old Eye and Old Skull", "worn together, limited to one Ancient Thing in all")])
        self.assertEqual(hits("Boots", rune="Old Eye\nRune: Common Rune"), [])

    def test_a_limited_jewel_is_in_the_tree_once(self):
        def hits(*names, nodes="1,2,3", limits={"Lone Gem": (1, ""), "Old War": (1, "Historic"), "Old Peace": (1, "Historic"), "Trio": (3, "")}):
            items = "".join(f'<Item id="{i}">\nRarity: UNIQUE\n{n}\nDiamond\nImplicits: 0</Item>' for i, n in enumerate(names, 1))
            sockets = "".join(f'<Socket nodeId="{i}" itemId="{i}"/>' for i in range(1, len(names) + 1))
            with mock.patch.object(ob, "limited_jewels", lambda: limits):
                return ob.too_many_jewels(ob.ET.fromstring(f'<P><Items>{items}</Items><Tree><Spec title="Late" nodes="{nodes}"><Sockets>{sockets}</Sockets></Spec></Tree></P>'))

        self.assertEqual(hits("Lone Gem", "Lone Gem"), [("Late", "Lone Gem", "2 in the tree, limited to 1")])
        self.assertEqual(hits("Lone Gem", "Lone Gem", nodes="1,3"), [], "a socket nobody took holds nothing")
        self.assertEqual(hits("Trio", "Trio", "Trio"), [])
        self.assertEqual(hits("Old War", "Old Peace"), [("Late", "Old Peace and Old War", "2 in the tree, limited to 1 Historic in all")])

    def test_pob_says_which_jewels_are_limited(self):
        found = ob.limited_jewels()
        self.assertEqual([found.get(x) for x in ("Prism of Belief", "Megalomaniac", "Grand Spectrum", "Heroic Tragedy")], [(1, ""), (1, ""), (3, ""), (1, "Historic")])

    def test_the_limits_of_runes_come_from_the_games_tables(self):
        con = sqlite3.connect(":memory:")
        self.addCleanup(con.close)
        con.execute("create table socketable (name, wear_limit)")
        con.executemany("insert into socketable values (?, ?)", [("Lone Rune", "1"), ("Common Rune", None), ("Old Eye", "1 Ancient Augment")])
        with mock.patch.object(ob.db, "game", lambda: con):
            self.assertEqual(LIMITED_RUNES.__wrapped__(), {"Lone Rune": 1, "Old Eye": 1})

    def levels(self, raw):
        return [level for level, *_ in ob.check_item(raw)]

    def test_a_good_build_passes(self):
        self.assertEqual(self.build(item=self.boots("+45 to maximum Life", "25% increased Movement Speed")), set())

    def test_gems_that_are_gone_fail_and_unknown_ones_are_not_passed_silently(self):
        self.assertEqual(self.build(gems="Fine Bolt,Lost Bolt,Old Bolt,No Such Bolt"),
                         {("FAIL", "gem", "Lost Bolt"), ("FAIL", "gem", "Old Bolt"), ("UNCONFIRMED", "gem", "No Such Bolt")})

    def test_passives_and_trees_of_another_version_fail(self):
        self.assertEqual(self.build(nodes="10,99"), {("FAIL", "passive", "node 99")})
        self.assertEqual(self.build(version="0_5"), {("FAIL", "tree", "tree version 0_5")})

    def test_an_item_only_counts_when_it_is_worn(self):
        bad = self.boots("90% increased Movement Speed")
        self.assertEqual(len(self.build(item=bad)), 1)
        self.assertEqual(self.build(item=bad, worn=False), set())

    def test_modifiers_the_base_cannot_have_fail(self):
        for line in ("+51 to maximum Life", "10% increased Attack Speed", "+2% to maximum Fire Resistance"):
            self.assertEqual(self.levels(self.boots(line)), ["FAIL"], line)

    def test_a_modifier_behind_a_rune_is_only_right_with_the_rune(self):
        self.assertEqual(self.levels(self.boots("7% increased Decay")), ["UNCONFIRMED"])
        self.assertEqual(self.levels(self.boots("7% increased Decay", extra="Can roll Decay modifiers")), [])

    def test_uniques(self):
        self.assertEqual(self.levels(self.boots(rarity="UNIQUE", title="Made-up Crown")), [])
        self.assertEqual(self.levels(self.boots(rarity="UNIQUE", title="Gone Crown")), ["FAIL"])
        self.assertEqual(self.levels(self.boots(rarity="UNIQUE", title="Unheard-of Crown")), ["UNCONFIRMED"])

    def test_a_rare_with_a_uniques_name_is_still_checked(self):
        self.assertEqual(self.levels(self.boots("90% increased Movement Speed", title="Made-up Crown")), ["FAIL"])
        self.assertEqual(self.levels(self.boots("90% increased Movement Speed", title="Made-up Crown", base="Plain Crown")), [])

    def test_bases_and_anoints(self):
        self.assertEqual(self.levels(self.boots(base="No Such Boots")), ["UNCONFIRMED"])
        self.assertEqual(self.levels(self.boots(base=next(iter(ob.removed.REMOVED_BASES)))), ["FAIL"])
        self.assertEqual(self.levels(self.boots("{enchant}Allocates Real Notable")), [])
        self.assertEqual(self.levels(self.boots("{enchant}Allocates No Such Notable")), ["FAIL"])

    def test_a_base_no_rare_can_have_fails_on_rares_only(self):
        self.assertEqual(self.levels("Rarity: RARE\nTest\nRunemastered Boots\nImplicits: 0\n+45 to maximum Life"), ["FAIL"])
        self.assertEqual(self.levels("Rarity: UNIQUE\nMade-Up Crown\nRunemastered Boots\nImplicits: 0"), [])

    def test_an_in_game_build_file(self):
        path = self.path.with_suffix(".build")
        path.write_text(json.dumps({"skills": [{"id": "Metadata/Items/Gems/Fine"}, {"id": "Metadata/Items/Gems/Lost"}, {"id": "Metadata/Items/Gems/Other"}]}), encoding="utf-8")
        self.assertEqual({(level, name) for level, _, name, _ in ob.check_ingame(path)}, {("FAIL", "Lost Bolt"), ("UNCONFIRMED", "Metadata/Items/Gems/Other")})


def skill(key, name, lists, support=False, stats=""):
    return (f'\nskills["{key}"] = {{\n\tname = "{name}",\n' + ("\tsupport = true,\n" if support else "")
            + "".join(f"\t{k} = {{ {v} }},\n" for k, v in lists.items()) + f"\tstats = {{ {stats} }},\n}}")


def kinds(*names):
    return {"skillTypes": ", ".join(f"[SkillType.{n}] = true" for n in names)}


SKILLS = "".join((
    skill("Bolt", "Fine Bolt", kinds("Spell", "Projectile")),
    skill("Beam", "Stubborn Beam", kinds("Spell", "Projectile"), stats='"projectiles_cannot_fork", "number_of_projectiles_cannot_be_modified"'),
    skill("Cry", "Loud Cry", kinds("Warcry")),
    skill("CryHit", "Loud Cry Steps", kinds("Attack", "Slam")),
    skill("Fork", "Fork", {"requireSkillTypes": "SkillType.Projectile", "excludeSkillTypes": "SkillType.Channel"}, True),
    skill("More", "Many Bolts", {"requireSkillTypes": "SkillType.Projectile"}, True, '"number_of_additional_projectiles"'),
    skill("Hit", "Heavy Hits", {"requireSkillTypes": "SkillType.Attack"}, True),
    skill("Both", "Loud Projectiles", {"requireSkillTypes": "SkillType.Projectile, SkillType.Warcry, SkillType.AND"}, True),
    skill("Rare", "Old Line", {"requireSkillTypes": "SkillType.Spell"}, True)))
GEMS = '\n\t["Metadata/Cry"] = {\n\t\tname = "Loud Cry",\n\t\tadditionalGrantedEffectId1 = "CryHit",\n\t},'


class RealGame(unittest.TestCase):
    """What PoB still lists and 1.0 doesn't have, on the library's own data."""

    def test_a_support_that_was_removed(self):
        for name in ("Armour Break", "Armour Break II", "Armour Break III", "Fire Penetration II"):
            self.assertEqual((ob.check_gem(name) or ("",))[0], "FAIL", name)
            self.assertNotIn(name, ob.allowed("supports"))

    def test_a_unique_has_its_own_lines_and_values(self):
        said = lambda *lines, end=(): [lv for lv, _, _ in ob.check_item("\n".join(["Rarity: UNIQUE", "The Vertex", "Tribal Mask", "Implicits: 0", *lines, *end]))]  # noqa: E731
        self.assertEqual(said("150% increased Evasion and Energy Shield", "+17% to Chaos Resistance"), [])
        self.assertEqual(said("+30% to Chaos Resistance"), ["FAIL"])
        self.assertEqual(said("+20% to Chaos Resistance", end=["Corrupted"]), [])  # a corruption goes to x1.22
        cultivated = [] if own_data.HAVE["client uniques"]() else ["UNCONFIRMED"]  # PoB doesn't list these modifiers
        self.assertEqual(said("+5 to Level of all Curse Skills", end=["Corrupted"]), cultivated)
        self.assertEqual(said("+100 to maximum Life"), ["UNCONFIRMED"])
        old = "Rarity: UNIQUE\nHeadhunter\nHeavy Belt\nVersion: Pre 1.0.0\nVersion: Current\nImplicits: 0\n{version:1}+(20-40) to Strength\n{version:2}+(10-20) to Strength"
        self.assertEqual(ob.check_item(old), [])  # the version of now counts
        self.assertEqual([lv for lv, _, _ in ob.check_item(old.replace("Implicits", "Selected Version: 1\nImplicits"))], ["FAIL"])


class Supports(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        (self.dir / "Data" / "Skills").mkdir(parents=True)
        (self.dir / "Data" / "Skills" / "made_up.lua").write_text(SKILLS, encoding="utf-8")
        (self.dir / "Data" / "Gems.lua").write_text(GEMS, encoding="utf-8")
        for patch in (mock.patch.object(sc, "TYPES", {}), mock.patch.object(sc, "EXTRA", {}), mock.patch.object(sc, "lineage_levels", lambda: {"Old Line": 65})):
            patch.start()
            self.addCleanup(patch.stop)

    def blocked(self, *gems, title="Late (lvl 90)", more=""):
        path = self.dir / "made up.xml"
        path.write_text(f'<PathOfBuilding2><Build level="90"/><Skills><SkillSet title="{title}"><Skill enabled="true">' + "".join(f'<Gem nameSpec="{g}"/>' for g in gems)
                        + f"{more}</Skill></SkillSet></Skills></PathOfBuilding2>", encoding="utf-8")
        return {f["support"]: f["blocked"] for f in sc.check(path, *sc.load(self.dir))}

    def test_supports_that_work_pass(self):
        self.assertEqual(self.blocked("Fine Bolt", "Fork", "Many Bolts", "Old Line"), {})

    def test_the_wrong_kind_of_skill_is_refused(self):
        self.assertEqual(self.blocked("Fine Bolt", "Heavy Hits", "Loud Projectiles"), {"Heavy Hits": ["wrong skill type"], "Loud Projectiles": ["wrong skill type"]})

    def test_what_the_skill_itself_forbids_is_refused(self):
        self.assertEqual(self.blocked("Stubborn Beam", "Fork", "Many Bolts"), {"Fork": ["cannot fork"], "Many Bolts": ["fixed projectiles"]})

    def test_a_gems_hidden_second_skill_counts(self):
        self.assertEqual(self.blocked("Loud Cry", "Heavy Hits"), {})

    def test_a_lineage_support_waits_for_its_level(self):
        self.assertEqual(self.blocked("Fine Bolt", "Old Line", title="Acts 3-4 (lvl 45)"), {"Old Line": ["requires level 65, loadout is level 45"]})

    def test_what_is_switched_off_is_left_alone(self):
        self.assertEqual(self.blocked("Fine Bolt", more='<Gem nameSpec="Heavy Hits" enabled="false"/>'), {})


ROW = {"time": "2026-01-02T03:04Z", "key": "made-up bow", "status": "listed", "asks": "3d 4d 9d", "listed": "3", "sample": "3", "league": prices.LEAGUE,
       "source": "test", "note": ""}


class SavedPrices(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        patch = mock.patch.object(prices, "PRICES", self.dir / "prices")
        patch.start()
        self.addCleanup(patch.stop)

    def add(self, *rows):
        path = self.dir / "rows.tsv"
        path.write_text("\n".join("\t".join(r) for r in [prices.COLUMNS, *([r[c] for c in prices.COLUMNS] for r in rows)]) + "\n", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            prices.cmd_add(mock.Mock(file=str(path), dry_run=False))

    def test_a_good_row_is_saved_and_priced_by_the_second_cheapest(self):
        self.add(ROW)
        self.assertEqual(prices.Book().price("made-up bow"), 4)
        self.assertEqual(prices.Book().price("made-up bow", rank=1), 3)

    def test_each_bad_row_is_refused(self):
        self.assertEqual(prices.problems(ROW), [])
        for change in ({"time": "2 January"}, {"status": "guess"}, {"asks": "3 divines"}, {"key": ""}, {"league": ""}, {"source": ""}, {"listed": "many"},
                       {"status": "estimate"}):
            self.assertEqual(len(prices.problems({**ROW, **change})), 1, change)
        self.assertEqual(len(prices.problems({k: v for k, v in ROW.items() if k != "sample"})), 1)

    def test_one_bad_row_stops_the_whole_file(self):
        with self.assertRaisesRegex(SystemExit, "row 2: "):
            self.add(ROW, {**ROW, "key": "other", "asks": "free"})
        self.assertEqual(prices.Book().rows, {})

    def test_a_saved_row_is_never_changed(self):
        self.add(ROW)
        with self.assertRaisesRegex(SystemExit, "already saved"):
            self.add({**ROW, "asks": "1d 1d"})
        self.add({**ROW, "time": "2026-01-03T03:04Z", "asks": "6d 7d"})
        self.assertEqual(prices.Book().price("made-up bow"), 7)
        self.assertEqual(prices.Book(prices.when("2026-01-02T12:00")).price("made-up bow"), 4)

    def test_no_price_is_an_error_and_never_a_zero(self):
        self.add({**ROW, "asks": "", "listed": "0", "sample": "0"})
        for key, why in (("made-up bow", "nothing was listed"), ("unknown bow", "no price for")):
            with self.assertRaisesRegex(KeyError, why):
                prices.Book().price(key)

    def test_an_old_price_says_so(self):
        self.add(ROW)
        for at, says in (("2026-01-02T04:00", "UTC"), ("2026-03-01T00:00", "too old to act on")):
            book = prices.Book(prices.when(at))
            book.price("made-up bow")
            self.assertIn(says, book.stamp())
        self.assertNotIn("WARNING", self.stamp_soon())

    def stamp_soon(self):
        book = prices.Book(prices.when("2026-01-02T04:00"))
        book.price("made-up bow")
        return book.stamp()


if __name__ == "__main__":
    unittest.main()
