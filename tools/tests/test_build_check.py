#!/usr/bin/env python3
"""Tests of the one build check (build_check.py) and the item rules it leans on, on made-up builds only.

  python tools/pob_headless.py setup && python tools/tests/test_build_check.py
"""
import copy
import json
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import affix_check  # noqa: E402
import make_build  # noqa: E402
import build_check as bc  # noqa: E402
import tree_path  # noqa: E402
from own_data import leave_out, needs  # noqa: E402
from pob_headless import Pob  # noqa: E402

GOOD = (HERE / "made-up-build.xml").read_text(encoding="utf-8")
BOOTS = """Rarity: RARE
Made Up
Sekhema Sandals
Item Level: {ilvl}
Implicits: 0
{mods}"""


def boots(*mods: str, ilvl: int = 82) -> list[tuple[str, str]]:
    return affix_check.check_item(BOOTS.format(ilvl=ilvl, mods="\n".join(mods)))


def setUpModule():
    """Trying every unique jewel takes half a minute a build, and one test below is for that."""
    import unique_jewels
    p = mock.patch.object(unique_jewels, "answer_for", lambda *a: {})
    p.start()
    unittest.addModuleCleanup(p.stop)


class Items(unittest.TestCase):
    @needs("client items")  # Path of Building puts one boot modifier in another group than the game does
    def test_two_speed_modifiers_fail(self):
        found = boots("35% increased Movement Speed", "30% increased Movement Speed")
        self.assertIn("two modifiers of one group", " ".join(w for lv, w in found if lv == "FAIL"))

    def test_a_rune_beside_a_speed_modifier_is_fine(self):
        self.assertEqual(boots("{enchant}{rune}5% increased Movement Speed", "35% increased Movement Speed"), [])

    def test_item_level_has_to_allow_the_roll(self):
        self.assertEqual(boots("35% increased Movement Speed"), [])
        self.assertRegex(" ".join(w for _, w in boots("35% increased Movement Speed", ilvl=20)), "item level 20 is too low, this roll needs")

    def test_a_split_hybrid_is_one_modifier(self):
        found = affix_check.check_item("Rarity: RARE\nMade Up\nAssassin Garb\nItem Level: 82\nImplicits: 0\n"
                                       "96% increased Evasion and Energy Shield\n36% increased Evasion and Energy Shield\n+34 to Evasion Rating")
        self.assertNotIn("one group", " ".join(w for _, w in found))


class Resistances(unittest.TestCase):
    def test_a_campaign_run_needs_no_cap_and_maps_do(self):
        base = {"fire_res": 75, "cold_res": 12, "lightning_res": 80}
        for when, level in (("campaign", "info"), ("maps", "fail"), ("endgame", "fail")):
            out = bc.Findings()
            bc.capped("End", base, when, out)
            self.assertEqual([(f["id"], f["level"]) for f in out], [("resistance:cold@end", level)])


class Routes(unittest.TestCase):
    """1 is the start and 9 a passive worth having; the long way is 2 3 4 5, the short one 6 7."""
    GRAPH = {1: {2, 6}, 2: {1, 3}, 3: {2, 4, 8}, 4: {3, 5}, 5: {4, 9}, 6: {1, 7}, 7: {6, 9}, 8: {3}, 9: {5, 7}}

    def test_the_long_way_is_swapped_for_the_short_one(self):
        self.assertEqual(tree_path.shortest_route(self.GRAPH, 1, {2, 3, 4, 5, 9}, {2, 3, 4, 5}, set()), {6, 7})

    def test_a_dead_end_goes(self):
        self.assertEqual(tree_path.shortest_route(self.GRAPH, 1, {6, 7, 9, 2, 3}, {2, 3, 6, 7}, set()), {6, 7})

    def test_the_short_way_stays(self):
        self.assertEqual(tree_path.shortest_route(self.GRAPH, 1, {6, 7, 9}, {6, 7}, set()), {6, 7})

    def test_barred_passives_are_not_used(self):
        self.assertEqual(tree_path.shortest_route(self.GRAPH, 1, {2, 3, 4, 5, 9}, {2, 3, 4, 5}, {7}), {2, 3, 4, 5})


class Reasons(unittest.TestCase):
    def test_one_reason_for_one_loadout_or_all(self):
        found = bc.Findings()
        for name in ("Midgame", "Endgame"):
            found.add("rarity", "fail", name, "low", "made up")
            found.add("idle-passive", "fail", name, "nothing", "made up", "4313")
        unused = bc.excuse(found, {"rarity@midgame": "a", "idle-passive:4313": "b", "mana": "c"})
        self.assertEqual({f["id"]: f["reason"] for f in found},
                         {"rarity@midgame": "a", "idle-passive:4313@midgame": "b", "rarity@endgame": None, "idle-passive:4313@endgame": "b"})
        self.assertEqual(unused, ["mana"])

    def test_no_reason_makes_up_for_what_the_character_cant_use(self):
        found = [{"id": i, "level": "fail", "loadout": "Late", "what": "x", "evidence": "", "reason": None} for i in ("class:fists-of-stone@late", "level:big-axe@late", "rings@late")]
        bc.excuse(found, {"class:fists-of-stone": "it looks nice", "level:big-axe@late": "soon", "rings": "a budget"})
        self.assertEqual([f["reason"] for f in found], [None, None, "a budget"])

    def test_two_facts_about_one_subject_share_an_id(self):
        found = bc.Findings()
        found.add("item", "warn", "Midgame", "one", "made up", "Boots")
        found.add("item", "fail", "Midgame", "two", "made up", "Boots")
        self.assertEqual([(f["id"], f["level"], f["what"]) for f in found], [("item:boots@midgame", "fail", "one; two")])

    def test_the_stage_comes_from_level_and_name(self):
        self.assertEqual([bc.stage(*x) for x in (("Acts 5-6", 64), ("Early maps", 74), ("Endgame, budget", 85), ("Ladder", 96))],
                         ["campaign", "maps", "endgame", "endgame"])


class OtherWeapons(unittest.TestCase):
    def test_a_passive_for_a_weapon_nobody_holds(self):
        view = {"items": [{"slot": "Weapon 1", "type": "Crossbow"}]}
        for lines, want in ((["20% increased Damage with Bows"], True), (["20% increased Damage with Two Handed Melee Weapons"], True), (["10% increased Damage with Crossbows"], False),
                            (["20% increased Damage with Bows", "10% increased Attack Speed"], False), (["10% increased Damage"], False), ([], False)):
            self.assertEqual(bc.other_weapon(lines, view), want, lines)


class SetOfItsOwn(unittest.TestCase):
    """A passive of weapon set 1 is off while set 2's skill hits, so that skill's damage says nothing about it."""
    BASE = {1: {"dps": 9, "ehp": 100, "skills": {"Engage": {"speed": 3.0}}}, 2: {"dps": 9, "ehp": 80, "skills": {"Engage": {"speed": 2.0}}}}

    def pob(self):
        def ask(remove=(), weapon_set=None):
            m = self.BASE[weapon_set or 2]
            return {**m, "skills": {"Engage": {"speed": m["skills"]["Engage"]["speed"] - (7 in remove and weapon_set == 1)}}}
        return mock.Mock(eval=mock.Mock(side_effect=ask))

    def test_only_what_does_nothing_in_its_own_set_is_told(self):
        nodes = {7: {"name": "Quick", "weapon_set": 1}, 8: {"name": "Idle", "weapon_set": 1}}
        view = {"groups": [{"enabled": True, "gems": [{"name": n}]} for n in ("Engage", "Eviscerate")]}
        self.assertEqual(bc.main_set(self.pob(), nodes), 2)
        said, = bc.other_set(self.pob(), view, "Eviscerate", nodes, [({7}, 7), ({8}, 8)], 1)
        self.assertIn("Idle (8)", said)


class PressedFlasks(unittest.TestCase):
    """The owner presses no flask, so no passive and no number may need one."""
    CONSTANT = "This Flask cannot be Used but applies its Effect constantly"

    def only(self, *lines, gear=""):
        return bool(bc.tree_path.flask_only({1: {"name": "x", "stats": list(lines)}}, gear))

    def test_life_flask_passives(self):
        for line in ("20% increased Life Recovery from Flasks", "15% increased Life Flask Charges gained", "Life Flasks gain 0.25 charges per Second",
                     "20% increased Damage if you've used a Life Flask in the past 8 seconds", "20% increased Flask Effect Duration"):
            self.assertTrue(self.only(line), line)
            self.assertTrue(self.only(line, gear=self.CONSTANT), "a constant mana flask doesn't make life flasks pay: " + line)
        self.assertFalse(self.only("20% increased Life Recovery from Flasks", gear="Non-Unique Life Flasks apply their Effects constantly"))

    def test_a_flask_that_runs_by_itself(self):
        self.assertTrue(self.only("25% increased Mana Recovery from Flasks"))
        for line in ("25% increased Mana Recovery from Flasks", "15% increased Life and Mana Recovery from Flasks"):
            self.assertFalse(self.only(line, gear=self.CONSTANT), line)

    def test_what_still_pays_stays(self):
        self.assertFalse(self.only("20% increased Life Flask Charges gained", "10% increased maximum Life"))
        self.assertFalse(self.only("20% increased Attack Damage while you have no Life Flask uses left"))
        self.assertFalse(self.only("8% increased Flask and Charm Charges gained"))
        self.assertFalse(self.only("15% increased Life Flask Charges gained", gear="Bow Attacks consume 10% of your maximum Life Flask Charges if possible"))

    def test_a_flask_ticked_in_pob_fails_unless_it_runs_by_itself(self):
        def found(*lines, base="Ultimate Life Flask", active=True):
            out = bc.Findings()
            bc.flask_settings({"groups": [], "nodes": [], "items": [{"slot": "Flask 1", "name": "it", "base": base, "rarity": "UNIQUE", "lines": list(lines), "active": active}]}, "a", out)
            return [f["level"] for f in out]
        self.assertEqual((found(), found(active=False), found(self.CONSTANT, base="Ultimate Mana Flask")), (["fail"], [], []))


class UnnamedSets(unittest.TestCase):
    def test_faults_of_an_unnamed_set_belong_to_the_default_loadout(self):
        """A Lich file's old tree and gems, in its unnamed first set, were once charged to all 28 loadouts."""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.xml"
            path.write_text('<PathOfBuilding2><Skills><SkillSet id="1"><Skill enabled="true"><Gem nameSpec="No Such Gem" enabled="true"/></Skill></SkillSet>'
                            '<SkillSet id="2" title="Later {1}"/></Skills><Tree><Spec treeVersion="0_5"/><Spec title="Later {1}" treeVersion="1_0"/></Tree></PathOfBuilding2>', encoding="utf-8")
            self.assertEqual({title for where in bc.obtainable.check_xml(path).values() for title in where}, {"Default"})


class MadeUpBuild(unittest.TestCase):
    """One build with a fault for every rule, judged at level 90."""

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        cls.path = Path(cls.dir.name) / "bad.xml"
        # A road of attribute passives (22419 to 57710) to minion life (15358) in a build with no minions, and bow
        # damage (21112) that nothing joins to the start. 11861 is a passive only an Oracle can take.
        text = GOOD.replace('title="Endgame (lvl 90)" treeVersion="1_0" classId="7" ascendClassId="0" nodes=""',
                            'title="Endgame (lvl 90)" treeVersion="1_0" classId="7" ascendClassId="0" nodes="54447,4739,22419,18407,47555,39886,56935,57710,40783,15358,21112,53697,3041,59795,11861,22820,64768"')
        text = text.replace('<ItemSet id="1" title="Default"/>',
                            '<Item id="1">' + BOOTS.format(ilvl=82, mods="35% increased Movement Speed\n30% increased Movement Speed").replace(
                                "Sekhema Sandals", "Daggerfoot Shoes") + '</Item><ItemSet id="1" title="Default"><Slot name="Boots" itemId="1"/></ItemSet>')
        text = text.replace('<Input name="enemyLightningResist" number="35"/>',
                            '<Input name="enemyLightningResist" number="35"/><Input name="conditionEnemyShocked" boolean="true"/><Input name="buffOnslaught" boolean="true"/>'
                            '<Input name="multiplierWitheredStackCount" number="5"/><Input name="usePowerCharges" boolean="true"/>'
                            '<Input name="customMods" string="50% more Damage"/>')
        cls.path.write_text(text, encoding="utf-8")
        cls.before = cls.path.read_bytes()
        cls.result = bc.check(cls.path, "Endgame (lvl 90)")
        cls.found = {f["id"].removesuffix("@endgame-lvl-90"): f for f in cls.result["findings"]}

    def fails(self, ident: str) -> str:
        self.assertIn(ident, self.found)
        self.assertEqual(self.found[ident]["level"], "fail", self.found[ident])
        return self.found[ident]["what"]

    def test_a_planner_file_beside_it_is_compared(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "beside.xml"
            path.write_bytes(self.before)
            path.with_suffix(".build").write_text('{"passives": [], "skills": []}', encoding="utf-8")
            self.assertIn("planner-stale", " ".join(f["id"] for f in bc.check(path)["findings"]))

    def test_it_fails_and_measures(self):
        self.assertFalse(self.result["ok"])
        row, = self.result["loadouts"]
        self.assertEqual((row["loadout"], row["level"], row["stage"], row["main_skill"]), ("Endgame (lvl 90)", 90, "endgame", "Spark"))
        self.assertGreater(row["dps"], 0)
        self.assertGreater(row["boss_time_s"], 20)
        self.assertGreater(row["chaos_hit_survived"], 0)
        self.assertGreater(row["mana_out"], 0)

    def test_standing_rules(self):
        for ident in ("resistance:fire", "resistance:cold", "resistance:lightning", "chaos-resistance", "rarity", "boss-time", "mana"):
            self.fails(ident)

    def test_boots(self):
        if not leave_out("the made-up boots' two speed modifiers", "client items"):
            self.assertIn("one group", self.fails("item:made-up-daggerfoot-shoes@default"))  # the item set has its own name in this file
        self.assertIn("Daggerfoot Shoes", self.fails("attribute:dexterity"))

    def test_settings_the_build_does_not_supply(self):
        self.assertIn("no source of Onslaught", self.fails("condition:buffonslaught"))
        self.assertRegex(self.fails("condition:conditionenemyshocked"), r"up only \d+% of the fight: .*\(Spark\)")
        self.assertNotIn("condition:multiplierwitheredstackcount", self.found, "Withered raises Chaos damage only, so Spark gains nothing from it")
        self.assertRegex(self.fails("custom-modifier:50-more-damage"), r"without it DPS is -33%")

    def test_the_tree(self):
        self.assertIn("Bow Damage", self.fails("disconnected"))
        self.assertIn("changes nothing", self.fails("idle-passive:15358"))
        self.assertRegex(self.fails("loose-small:15358"), r"^1 small passive that leads to no notable.*\(15358\)")
        self.assertRegex(self.fails("detour"), r"^\d+ travel passives where \d+ reach everything else")
        self.assertIn("(Oracle)", self.fails("locked"))
        self.assertIn("Gembloom Skull", self.found["rewards:campaign"]["what"])
        self.assertIn("Uhtred's Boon (+10 to Spirit)", self.found["rewards:boons"]["what"])
        self.assertIn("pick Kabala Clan Relic or Sun Clan Relic", self.found["no-choice:22820"]["what"])
        self.assertIn("Life Recovery from Flasks or 30%", self.found["no-choice:64768"]["what"], "choices with one name are told by what they do")

    def test_a_picked_choice_is_seen_when_it_has_the_passives_own_name(self):
        text = self.path.read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as d:
            picked = Path(d) / "picked.xml"
            picked.write_text(re.sub(r'(<Spec title="Endgame \(lvl 90\)"[^>]*)/>', r'\1><Overrides><VariantOverride nodeId="64768" effectId="57480"/></Overrides></Spec>', text),
                              encoding="utf-8")
            found = {f["id"].partition("@")[0] for f in bc.check(picked, "Endgame (lvl 90)")["findings"]}
        self.assertIn("no-choice:22820", found)
        self.assertNotIn("no-choice:64768", found)

    def test_ids_stay_the_same_and_the_file_is_left_alone(self):
        again = bc.check(self.path, "Endgame (lvl 90)")
        self.assertEqual([f["id"] for f in again["findings"]], [f["id"] for f in self.result["findings"]])
        self.assertEqual(self.path.read_bytes(), self.before)
        self.assertEqual([p.name for p in Path(self.dir.name).iterdir()], ["bad.xml"])

    def test_only_the_loadout_that_changed_is_checked_again(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "two.xml"
            path.write_bytes(self.before)
            names = [x["loadout"] for x in bc.check(path)["loadouts"]]
            self.assertGreater(len(names), 1)
            bc.check(path, reuse=True)
            again = bc.check(path, reuse=True)
            self.assertEqual(again["reused"], names)
            new = bc.check(path)
            self.assertEqual((again["findings"], again["loadouts"], new["reused"]), (new["findings"], new["loadouts"], []))
            why = {f"no-such-thing@{bc.slug(names[0])}": str(time.time_ns())}      # only weighed afterwards, so nothing is measured again
            bc.receipt.reasons_file(path).write_text(json.dumps(why), encoding="utf-8")
            weighed = bc.check(path, reuse=True)
            self.assertEqual((weighed["reused"], weighed["unused_reasons"]), (names, list(why)))
            moved = Path(d) / "elsewhere" / "other name.xml"
            moved.parent.mkdir()
            moved.write_bytes(self.before)
            self.assertEqual(bc.check(moved, reuse=True)["reused"], names)
            bc.receipt.reasons_file(path).write_text(json.dumps({f"uptime:shocked@{bc.slug(names[0])}": f"40%: {time.time_ns()}"}), encoding="utf-8")
            self.assertEqual(bc.check(path, reuse=True)["reused"], names[1:])

    def test_recorded_reasons_pass_it(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "kept.xml"
            path.write_bytes(self.before)
            why = {f["id"]: f"made up, {f.get('states', '')}, as gem/spark says" for f in self.result["findings"] if f["level"] == "fail"}
            note = Path(d) / "kept.xml.reasons.json"
            note.write_text(json.dumps(why), encoding="utf-8")
            left = lambda: {f["id"].split("@")[0].split(":")[0] for f in bc.check(path, "Endgame (lvl 90)")["findings"]  # noqa: E731
                            if f["level"] == "fail" and not f.get("reason")}
            final = {"attribute", "locked", "disconnected"}   # what this character can't have at all, so no reason keeps it
            self.assertEqual(left(), final)
            typed = next(k for k in why if k.startswith("custom-modifier:"))
            note.write_text(json.dumps({**why, typed: "made up, as gem/sunder says"}), encoding="utf-8")   # a gem it doesn't have
            self.assertIn(typed.replace("custom-modifier:", "not-in-build:"), [f["id"] for f in bc.check(path, "Endgame (lvl 90)")["findings"]])
            note.write_text(json.dumps({**why, typed: "made up"}), encoding="utf-8")
            again = next(f for f in bc.check(path, "Endgame (lvl 90)")["findings"] if f["id"] == typed)
            self.assertIn("names no source", again["what"])
            self.assertIsNone(again["reason"])
            why.pop("rarity@endgame-lvl-90")
            note.write_text(json.dumps(why), encoding="utf-8")
            self.assertEqual(left(), final | {"rarity"})
            note.write_text('{"rarity": ""}', encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "must hold"):
                bc.check(path, "Endgame (lvl 90)")

    def test_a_harder_boss_is_fought_out_and_keeps_its_own_id(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "giga.xml"
            path.write_bytes(self.before)
            Path(d, "giga.xml.reasons.json").write_text('{"mana": "fine on the usual boss"}', encoding="utf-8")
            found = bc.check(path, "Endgame (lvl 90)", "giga-juice")
        self.assertIn("fight", found["loadouts"][0])
        mana = [f for f in found["findings"] if f["id"].startswith("mana:")]
        self.assertTrue(mana, "the fight says how the mana went")
        self.assertFalse([f for f in mana if f["level"] == "fail" and f["reason"]], "a reason for the usual boss does not cover this one")

    def test_what_if_leaves_the_build_as_it_was(self):
        with Pob() as pob:
            pob.load(self.path)
            base = pob.loadout("Endgame (lvl 90)")["base"]
            self.assertLess(pob.with_settings(without=["50% more Damage"])["dps"], base["dps"])
            self.assertLess(pob.with_settings({"enemyLightningResist": 75})["dps"], base["dps"])
            self.assertGreater(pob.with_settings({"customMods": "50% more Damage"})["dps"], base["dps"] * 1.2)
            self.assertAlmostEqual(pob.eval()["dps"], base["dps"])
            pob.inert()
            self.assertEqual(pob.costs()[0]["name"], "Spark")
            self.assertEqual(pob.eval(), base)
            self.assertIn("conditionEnemyShocked", [s["var"] for s in pob.settings()])

    def test_the_command(self):
        run = lambda *a: subprocess.run([sys.executable, str(HERE.parent / "build_check.py"), *a], capture_output=True, text=True)
        r = run(str(self.path), "--loadout", "Endgame (lvl 90)", "--json")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertFalse(json.loads(r.stdout)["ok"])
        self.assertEqual(run(str(self.path), "--loadout", "No such").returncode, 2)
        self.assertEqual(run(str(Path(self.dir.name) / "missing.xml")).returncode, 2)


class LimitedAreas(unittest.TestCase):
    """A skill whose areas have a limit is laid once and then renewed, not cast without a break."""
    @staticmethod
    def cast(name: str, **more) -> dict:
        return {"name": name, "mana": 100, "speed": 2.0, "duration": 15.0, "limit": 0, "areas": 1, "curse": True, "triggered": False, **more}

    def test_upkeep_is_one_cast_each_time_an_area_ends(self):
        got = bc.mana_fix.laid([self.cast("Toads", limit=6), self.cast("Despair", duration=20.0)], gain=60, pool=1000)
        self.assertEqual((got["casts"], got["every_s"]), (7, 2.5))
        self.assertAlmostEqual(got["upkeep_ps"], 100 / 2.5 + 100 / 20)
        self.assertEqual(got["wait_s"], 0)
        self.assertAlmostEqual(got["low"], 1000 - 7 * 100 + 6 * 30)

    def test_a_small_pool_waits_while_opening(self):
        got = bc.mana_fix.laid([self.cast("Toads", limit=6)], gain=50, pool=300)
        self.assertAlmostEqual(got["wait_s"], (600 - 300 - 5 * 25) / 50)
        self.assertEqual(got["low"], 0)

    def test_nobody_casts_faster_than_the_cast_speed(self):
        self.assertEqual(bc.mana_fix.laid([self.cast("Toads", limit=6, duration=1.0)], gain=50, pool=1000)["every_s"], 0.5)

    def test_other_skills_are_left_to_the_usual_sum(self):
        self.assertIsNone(bc.mana_fix.laid([self.cast("Spark"), self.cast("Toads", limit=6, triggered=True)], gain=50, pool=1000))


class Hands(unittest.TestCase):
    """The game holds some pairs only with a passive; PoB counts both weapons either way."""
    GIANT = {"id": 1, "name": "Giant's Blood", "stats": ["You can wield Two-Handed Axes, Maces and Swords in one hand"]}

    def held(self, one: str, two: str, nodes=(), end="") -> list:
        items = [{"slot": "Weapon 1" + end, "name": "A", "type": one}, {"slot": "Weapon 2" + end, "name": "B", "type": two}]
        return bc.hands({"items": items, "nodes": list(nodes)})

    def test_two_greatswords_need_giants_blood(self):
        self.assertEqual(self.held("Two Hand Sword", "Two Hand Sword"), [("A with B", None)])
        self.assertEqual(self.held("Two Hand Sword", "Shield", [self.GIANT], " Swap"), [("A with B", self.GIANT)])

    def test_gloves_with_the_keystone_on_them_do_it_too(self):
        items = [{"slot": "Weapon 1", "name": "A", "type": "Two Hand Mace"}, {"slot": "Weapon 2", "name": "B", "type": "Two Hand Mace"},
                 {"slot": "Gloves", "name": "Treefingers", "type": "Gloves", "lines": ["+18 to Strength", "Giant's Blood"]}]
        self.assertEqual(bc.hands({"items": items, "nodes": []})[0][1]["name"], "Giant's Blood")
        staff = [{**items[0], "type": "Staff"}, {**items[1], "type": "Focus"}, items[2]]
        self.assertEqual(bc.hands({"items": staff, "nodes": []}), [("A with B", None)])

    def test_a_staff_with_a_focus_needs_its_own_passive(self):
        self.assertEqual(self.held("Staff", "Focus", [self.GIANT]), [("A with B", None)])

    def test_ordinary_pairs_need_nothing(self):
        for pair in (("Bow", "Quiver"), ("One Hand Sword", "Shield"), ("Wand", "Focus"), ("Sceptre", "Focus")):
            self.assertEqual(self.held(*pair), [])


class HeldSkills(unittest.TestCase):
    def test_cast_speed_raises_what_a_held_skill_costs(self):
        """Flameblast: "Modifiers to Cast speed also affect this Skill's cost". PoB leaves that out."""
        cost = {}
        with tempfile.TemporaryDirectory() as d, bc.Pob() as pob:
            for faster in (0, 50):
                path = Path(d) / f"{faster}.xml"
                path.write_text(GOOD.replace('nameSpec="Spark"', 'nameSpec="Flameblast"').replace(
                    '<Input name="enemyLightningResist" number="35"/>', f'<Input name="customMods" string="{faster}% increased Cast Speed"/>'), encoding="utf-8")
                pob.load(path)
                cost[faster] = pob.loadout("Endgame (lvl 90)")["base"]["mana_cost_ps"]
        self.assertGreater(cost[0], 0)
        self.assertAlmostEqual(cost[50] / cost[0], 1.5, delta=0.03)


    def test_a_reason_that_keeps_two_faults_says_so(self):
        found = bc.Findings()
        found.add("item", "fail", "Endgame", "a Chronomancy modifier on boots", "made up", "Boots")
        found.add("rarity", "fail", "Endgame", "low", "made up")
        bc.excuse(found, reasons := {"item:boots": "the rune gives it", "rarity": "soon"})
        self.assertEqual(len(found), 2, "one fault, one reason")
        found = bc.Findings(found[:1])
        found.add("item", "fail", "Endgame", "7 modifiers", "made up", "Boots")
        bc.excuse(found, reasons)
        warned = found[-1]
        self.assertEqual((warned["id"], warned["level"]), ("kept-several:item-boots@endgame", "warn"))
        self.assertIn("(2) 7 modifiers", warned["what"])
        self.assertEqual(bc.excuse(bc.Findings(found[:1]), {**reasons, "kept-several:item-boots": "both looked at"}), ["rarity"])


class Auras(unittest.TestCase):
    def test_a_curse_in_blasphemy_reaches_further_than_pob_shows(self):
        pob = mock.Mock()
        pob.costs.return_value = [{"name": n, "curse": True, "detail": {"radius": 3.0}} for n in ("Enfeeble", "Despair")]
        pob.show.return_value = {"base": {"area": 4.0}}
        gems = [{"name": "Blasphemy", "support": False}, {"name": "Enfeeble", "support": False}]
        found = bc.Findings()
        bc.aura_checks(pob, "Late", {"groups": [{"enabled": True, "gems": gems}, {"enabled": True, "gems": [{"name": "Despair", "support": False}]}]}, "Comet", found)
        self.assertEqual(pob.show.call_args[0], ("Comet",), "later checks measured the curse's own area and crit as if they were the main skill's")
        self.assertEqual([(f["id"], f["level"]) for f in found], [("aura-radius:enfeeble@late", "info")])
        self.assertIn("5.0 m", found[0]["what"])


class OwnMain(unittest.TestCase):
    def test_a_loadout_is_judged_on_the_skill_it_counts(self):
        class Fake:
            def __init__(self, *sources, triggered=()):
                self.sources, self.triggered = sources, triggered
            def view(self):
                return {"sources": [{"name": n, "dps": d} for n, d in self.sources]}
            def costs(self):
                return [{"name": n, "triggered": n in self.triggered} for n in ("Spark", "Comet", "Living Bomb")]
            def show(self, name):
                return {"base": {"dps": 5}, "context": {"main_skill": name}}
        info = {"base": {"dps": 5}, "context": {"main_skill": "Spark"}, "level_from": "title"}
        got, was = bc.own_main(Fake(("Living Bomb", 1), ("Comet", 9)), info)
        self.assertEqual((got["context"]["main_skill"], was, got["level_from"]), ("Comet", "Spark", "title"))
        for name, pob in (("it is counted", Fake(("Comet", 9), ("Spark", 1))), ("nothing is", Fake()), ("the damage is triggered", Fake(("Living Bomb", 9), triggered=("Living Bomb",)))):
            with self.subTest(name):
                self.assertEqual(bc.own_main(pob, info), (info, ""))


class WhoDealsTheDamage(unittest.TestCase):
    def test_a_curse_in_front_does_not_hide_the_shocking_skill(self):
        curse = '<Skill enabled="true" mainActiveSkill="1" slot=""><Gem nameSpec="Elemental Weakness" level="10" quality="0" enabled="true" enableGlobal1="true" enableGlobal2="true" count="1"/></Skill>'
        text = GOOD.replace('<SkillSet id="2" title="Endgame (lvl 90)">', '<SkillSet id="2" title="Endgame (lvl 90)">' + curse)
        text = text.replace('<Input name="enemyLightningResist" number="35"/>', '<Input name="conditionEnemyShocked" boolean="true"/>')
        text = text.replace('activeSpec="1"', 'activeSpec="2"')   # the loadout the main skill was chosen in
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "curse first.xml"
            path.write_text(text, encoding="utf-8")
            result = bc.check(path, "Endgame (lvl 90)")
        self.assertEqual(result["loadouts"][0]["main_skill"], "Elemental Weakness")
        said = next(f for f in result["findings"] if f["id"].startswith("condition:conditionenemyshocked"))
        self.assertIn("(Spark)", said["what"])      # weak as this Spark is, it shocks now and then


class HiddenCooldown(unittest.TestCase):
    def test_a_support_cooldown_pob_leaves_out_fails(self):
        def found(support: str, seconds: int, shown: float) -> list:
            gems = [{"name": "Spark", "support": False, "lines": []}, {"name": support, "support": True, "lines": [f"Supported Skills have a Cooldown of {seconds} seconds"]}]
            out = bc.Findings()
            bc.cooldown_checks("Late", [{"gems": gems}], [{"name": "Spark", "triggered": False, "cooldown": shown}], out)
            return [f["id"] for f in out]
        self.assertEqual(found("Expanse", 8, 0), ["hidden-cooldown:spark@late"])
        self.assertEqual(found("Hourglass", 10, 6.2), [])


class Buttons(unittest.TestCase):
    def test_each_button_beside_the_main_skill_needs_a_reason(self):
        feel = [{"loadout": "Late", "mapping": ["Cyclone", "Vaulting Slam"], "dodge": ["Blink"]}]
        cast = {"triggered": False, "cooldown": 0, "use_time": 0.4}
        casts = [{**cast, "name": "Cyclone"}, {**cast, "name": "Blink", "use_time": 0.9}, {**cast, "name": "Blink", "cooldown": 2.5, "use_time": 2.5},
                 {**cast, "name": "Vaulting Slam", "triggered": True}]
        row, out = {}, bc.Findings()
        with mock.patch.object(bc.build_feel, "loadouts", lambda *_: feel):
            bc.play_checks(Path("x.xml"), "Late", "Cyclone", casts, row, out)
        self.assertEqual([b["skill"] for b in row["buttons"]], ["Cyclone", "Blink"])
        self.assertEqual([(f["id"], f["level"]) for f in out], [("button:blink@late", "fail")])
        self.assertIn("(cooldown 2.5 s)", out[0]["what"])


class KnownMisses(unittest.TestCase):
    def test_a_known_miss_with_no_numbers_still_gives_its_correction(self):
        row = {"id": "PV-9", "skill": "Late Skill", "basis": "pob-source", "status": "known-miss", "pob": None, "game": None, "unit": "dps", "correction": "Count its stages."}
        view = {"sources": [{"name": "Late Skill", "dps": 1}], "groups": [], "items": []}
        out = bc.Findings()
        with mock.patch.object(bc.ledger, "rows", lambda kind: [row] if kind == "predictions" else []), mock.patch.object(bc, "supplies", lambda _: ""):
            bc.assumption_checks("Late", {"dps": 1}, view, out)
        self.assertEqual([f["id"] for f in out], ["assumption:pv-9@late"])
        self.assertTrue(out[0]["what"].endswith("measurement: Count its stages."), out[0]["what"])


class Rings(unittest.TestCase):
    def test_two_rare_rings_are_for_a_budget(self):
        pair = [{"slot": "Ring 1", "rarity": "RARE"}, {"slot": "Ring 2", "rarity": "RARE"}]
        self.assertTrue(bc.two_rings("Endgame", 95, pair))
        self.assertFalse(bc.two_rings("Endgame", 95, [pair[0], {"slot": "Ring 2", "rarity": "UNIQUE"}]))
        self.assertFalse(bc.two_rings("Early maps", 75, pair))
        self.assertFalse(bc.two_rings("Endgame, budget", 95, pair))
        self.assertFalse(bc.two_rings("League start", 92, pair))


class Unpayable(unittest.TestCase):
    def test_a_cost_over_the_whole_pool_fails_and_needs_a_source(self):
        out = bc.Findings()
        bc.cost_checks("Late", [{"name": "Infernal Cry", "prices": [{"resource": "Runic Ward", "cost": 500, "pool": 153}, {"resource": "Mana", "cost": 60, "pool": 60}]},
                                {"name": "Spark", "prices": []}], out)
        self.assertEqual([(f["id"], f["level"]) for f in out], [("cost:infernal-cry-runic-ward@late", "fail")])
        out[0]["reason"] = "it works, trust me"
        bc.sources.weigh(out)
        self.assertIsNone(out[0]["reason"])

    def test_pob_reads_the_cost_a_support_adds(self):
        plan = copy.deepcopy(make_build.EXAMPLE)
        plan["loadouts"][0]["skills"].append({"gems": ["Infernal Cry", "Olroth's Conviction"]})
        with tempfile.TemporaryDirectory() as folder, Pob() as pob:
            file = Path(folder) / "cry.xml"
            make_build.make(plan, file)
            pob.load(file)
            cry = next(c for c in pob.costs() if c["name"] == "Infernal Cry")
        self.assertEqual([(p["resource"], p["cost"]) for p in cry["prices"] if p["resource"] != "Mana"], [("Runic Ward", 500)])


class MarkedHit(unittest.TestCase):
    WORTH = {"dps": 12e6, "without": 10e6, "full": 12e6, "typed": [], "fix": 90}

    def found(self, worth=None, crits=2.0, every=6.0, waits=True, activations=1):
        out = bc.Findings()
        bc.mark_checks("Late", {**self.WORTH, **(worth or {})}, crits, every, waits, activations, out)
        return [(f["id"], f["level"]) for f in out]

    def test_the_bonus_on_every_crit_fails(self):
        self.assertEqual(self.found(), [("mark-crit@late", "fail")])

    def test_a_line_that_takes_it_off_passes_and_one_too_small_warns(self):
        self.assertEqual(self.found({"dps": 10.1e6, "typed": ["90% reduced Critical Damage Bonus"]}), [])
        self.assertEqual(self.found({"dps": 10.4e6, "typed": ["70% reduced Critical Damage Bonus"]}), [("mark-crit@late", "warn")])

    def test_rare_crits_all_find_a_mark(self):
        self.assertEqual(self.found(crits=0.01), [])
        self.assertEqual(self.found(crits=0.3, every=2.0, waits=False), [])
        self.assertEqual(self.found(crits=0.3, every=6.0, waits=False, activations=2), [])

    def test_a_loadout_without_the_mark(self):
        out = bc.Findings()
        bc.mark_checks("Late", {}, 2.0, 6.0, True, 1, out)
        self.assertEqual(list(out), [])

    def test_pob_prices_the_mark_and_leaves_the_build_alone(self):
        plan = copy.deepcopy(make_build.EXAMPLE)
        plan["loadouts"][0]["skills"][0]["gems"] = ["Spark"]   # Controlled Destruction stops critical hits
        with tempfile.TemporaryDirectory() as folder, Pob() as pob:
            file = Path(folder) / "mark.xml"
            make_build.make(plan, file)
            pob.load(file)
            self.assertEqual(pob.mark_crit(), {})
            plan["loadouts"][0]["skills"].append({"gems": ["Sniper's Mark"]})
            make_build.make(plan, file)
            before = pob.load(file)["base"]["dps"]
            worth = pob.mark_crit()
            self.assertEqual(pob.swap()["dps"], before)
        self.assertEqual(worth["dps"], worth["full"])
        self.assertLess(worth["without"], worth["full"])


class CountedTwice(unittest.TestCase):
    SPIRIT = {"nodes": [{"id": i, "stats": ["+30 to Spirit"]} for i in (14354, 46213)] + [{"id": 55625, "stats": ["+40 to Spirit"]}, {"id": 1, "stats": ["+50 to Spirit"]}]}

    def rewards(self, custom: list[str], nodes: list[dict], reasons: dict | None = None, left: float = 61) -> list[dict]:
        out = bc.Findings()
        bc.reward_checks("Late", {"nodes": nodes, "custom": custom}, reasons or {}, {"spirit_unreserved": left}, out)
        bc.sources.weigh(out)
        return list(out)

    def test_campaign_spirit_in_the_tree_and_typed_in(self):
        found = self.rewards(["+100 to Spirit"], self.SPIRIT["nodes"], {"custom-modifier:100-to-spirit": "campaign rewards, PV-0011"})
        self.assertEqual([f["id"] for f in found], ["reward-twice:to-spirit@late"])
        self.assertIn("reserves 29 Spirit more than it has", found[0]["what"])   # 200 counted, the campaign gives 110 with a boon

    def test_counted_once_is_fine(self):
        self.assertEqual(self.rewards(["+100 to Spirit"], []), [])
        self.assertEqual(self.rewards(["-80 to Spirit"], self.SPIRIT["nodes"]), [])   # a campaign stage without its later rewards
        self.assertEqual(self.rewards(["+100 to Spirit"], self.SPIRIT["nodes"], {"custom-modifier:100-to-spirit": "unique/something gives it"}), [])

    def test_resistances_too(self):
        nodes = [{"id": 49123, "stats": ["+10% to Fire Resistance"]}]
        self.assertEqual(len(self.rewards(["+10% to Fire Resistance"], nodes, {"custom-modifier:10-to-fire-resistance": "quest reward"})), 1)

    def test_a_fixed_hit_rate_and_a_count(self):
        def found(count: float, every: float) -> list[str]:
            view, out = {"sources": [{"name": "Ball Lightning", "dps": 10, "count": count, "fixed_hit_time": every}], "groups": [], "items": []}, bc.Findings()
            with mock.patch.object(bc.ledger, "rows", lambda kind: []), mock.patch.object(bc, "supplies", lambda _: ""):
                bc.assumption_checks("Late", {"dps": 100}, view, out)
            return [f["id"] for f in out if f["level"] == "fail"]
        self.assertEqual(found(5, 0.15), ["hit-rate:ball-lightning@late"])
        self.assertEqual(found(1, 0.15), [])
        self.assertEqual(found(5, 0), [])

    def test_both_weapons_are_not_counted_twice(self):
        def found(count: float, both: bool) -> list[str]:
            view, out = {"sources": [{"name": "Rolling Slam", "dps": 50, "count": count, "both_weapons": both}], "groups": [], "items": []}, bc.Findings()
            with mock.patch.object(bc.ledger, "rows", lambda kind: []), mock.patch.object(bc, "supplies", lambda _: ""):
                bc.assumption_checks("Late", {"dps": 100}, view, out)
            return [f["id"] for f in out if f["level"] == "fail"]
        self.assertEqual([found(2, True), found(2, False), found(1, True)], [["hit-rate:rolling-slam@late"], [], []])

    def test_pob_says_which_skills_have_a_fixed_hit_rate(self):
        with tempfile.TemporaryDirectory() as d, Pob() as pob:
            f = Path(d) / "x.xml"
            f.write_text(GOOD.replace("Spark", "Ball Lightning"), encoding="utf-8")
            pob.load(f)
            got = {s["name"]: s["fixed_hit_time"] for s in pob.view()["sources"]}
            pob.load(HERE / "made-up-build.xml")
            plain = {s["name"]: s["fixed_hit_time"] for s in pob.view()["sources"]}
        self.assertEqual(plain.get("Spark"), 0)
        self.assertGreater(got.get("Ball Lightning", 0), 0)


def row(*gems: str, **more) -> dict:
    """A socket group: the names that start with + are supports."""
    return {"enabled": True, "source": None, "label": "", **more, "gems": [{"name": g.lstrip("+"), "support": g.startswith("+"), "enabled": True} for g in gems]}


class SettingsAlone(unittest.TestCase):
    def test_resonance_with_trinity_on_is_a_warning_and_without_it_a_failure(self):
        """As a failure it made a search switch it off and back on: Trinity counts for nothing without it."""
        head = '<ConfigSet id="2" title="Endgame (lvl 90)">'
        text = GOOD.replace(head, head + '<Input name="configResonanceCount" number="100"/>', 1)
        gem = '<SkillSet id="2" title="Endgame (lvl 90)">'
        trinity = '<Skill enabled="true" slot=""><Gem nameSpec="Trinity" level="19" quality="0" enabled="true" enableGlobal1="true" count="1"/></Skill>'
        got = {}
        with tempfile.TemporaryDirectory() as d:
            for on in (False, True):
                (f := Path(d) / f"{on}.xml").write_text(text.replace(gem, gem + trinity, 1) if on else text, encoding="utf-8")
                got[on] = [x["level"] for x in bc.conditions(f, "Endgame (lvl 90)") if "Resonance" in x["what"]]
        self.assertEqual(got[True], ["warn"])
        self.assertNotEqual(got[False], ["warn"])


class SocketedSkills(unittest.TestCase):
    def found(self, check, groups: list[dict], *more, items=(), sources=()) -> dict[str, dict]:
        out = bc.Findings()
        check("Late", {"groups": groups, "items": list(items), "sources": list(sources)}, *more, out)
        return {f["id"].removesuffix("@late"): f for f in out}

    def test_one_gem_twice_with_other_supports_fails(self):
        two = self.found(bc.doubled_gems, [row("Cyclone", "+Heft"), row("Cyclone", "+Momentum")])
        self.assertEqual(two["doubled-gem:cyclone"]["level"], "fail")

    def test_copies_that_are_fine(self):
        for groups in ([row("Cyclone", "+Heft", "+Momentum"), row("Cyclone", "+Momentum", "+Heft")],         # a second row counts another part
                       [row("Spark", "+Pierce I"), row("Cast on Critical", "Spark", "+Heft")],                # inside a persistent buff
                       [row("Cyclone", "+Heft"), row("Cyclone", source="Item:3:Something")],
                       [row("Cyclone", "+Heft"), row("Cyclone", enabled=False)],
                       [row("Spectre: One", "+Heft"), row("Spectre: Two")]):
            self.assertEqual(self.found(bc.doubled_gems, groups), {}, groups)

    def test_a_copy_inside_a_totem_only_warns(self):
        got = self.found(bc.doubled_gems, [row("Leap Slam", "+Heft"), row("Leap Slam", "Ancestral Warrior Totem")])
        self.assertEqual(got["doubled-gem:leap-slam"]["level"], "warn")

    @staticmethod
    def ticks(*sets: tuple) -> dict:
        return {"groups": [{"set1": 1 in s, "set2": 2 in s} for s in sets], "skills": []}

    def test_a_banner_in_the_set_nothing_swaps_to(self):
        groups = [row("War Banner"), row("Comet"), row("Spark")]
        got = lambda *sets: {k: f["level"] for k, f in self.found(bc.banner_sets, groups, self.ticks(*sets)).items()}  # noqa: E731
        self.assertEqual(got((2,), (1,), (1, 2)), {"banner-set:war-banner": "fail"})
        self.assertEqual(got((2,), (1,), (2,)), {"banner-set:war-banner": "warn"})     # Spark swaps back first
        self.assertEqual(got((1, 2), (1,), (2,)), {})
        self.assertEqual(got((1,), (1,), (1, 2)), {})

    def test_a_banner_attack_swaps_like_any_attack(self):
        groups = [row("Liberator's Chariot"), row("Lightning Bolt")]
        self.assertEqual(self.found(bc.banner_sets, groups, self.ticks((1,), (2,))), {})
        got = self.found(bc.banner_sets, [row("War Banner"), row("Liberator's Chariot")], self.ticks((2,), (1,)))
        self.assertEqual(got["banner-set:war-banner"]["level"], "fail")

    def test_one_skill_in_each_weapon_set_needs_the_swap_key(self):
        twice = [row("Cyclone"), row("Cyclone")]
        got = lambda groups, *sets: {k: f["level"] for k, f in self.found(bc.swap_key, groups, self.ticks(*sets)).items()}  # noqa: E731
        self.assertEqual(got(twice, (1,), (2,)), {"swap-key:cyclone": "fail"})
        for groups, sets in ((twice, ((1, 2), (2,))), (twice, ((1,), (1,))), ([row("Cyclone"), row("Spark")], ((1,), (2,))),
                             ([row("Cyclone"), row("Cyclone", source="Item:3:Something")], ((1,), (2,)))):
            self.assertEqual(got(groups, *sets), {}, (groups, sets))

    def test_room_for_supports(self):
        full = ["+Heft", "+Momentum", "+Pierce I", "+Fork", "+Chain I"]
        got = self.found(bc.empty_supports, [row("Cyclone", *full), row("Blink", "+Heft"), row("Comet", label="no more sockets on it"), row("Mace Strike", source="Default Attack")])
        self.assertEqual(got["empty-support"]["level"], "warn")
        self.assertIn("Blink (1 of 5)", got["empty-support"]["what"])
        self.assertNotRegex(got["empty-support"]["what"], "Cyclone|Comet|Mace")

    def test_a_landing_counted_many_times(self):
        use = lambda part: {"skills": [{"name": "Tempest Bell", "part": part, "parts": ["Impact", "Shockwave"], "main": True, "no_break": False, "group": 1}]}  # noqa: E731
        got = lambda part, n: self.found(bc.counted_parts, [], use(part), sources=[{"name": "Tempest Bell", "count": n}])  # noqa: E731
        self.assertIn("'Shockwave'", got("Impact", 9)["one-off-part:tempest-bell"]["what"])
        self.assertEqual((got("Shockwave", 9), got("Impact", 1)), ({}, {}))

    def test_a_second_copy_needs_its_other_part_picked(self):
        # 18 mini grenades with no part picked were 18 whole grenades (2027-01-01)
        got = lambda *dps, skill="Cluster Grenade": self.found(bc.same_part, [], sources=[{"name": skill, "count": n, "dps": d} for n, d in zip((1, 18), dps)])  # noqa: E731
        self.assertIn('"stat_set": 2', got(5.0, 5.0)["same-part:cluster-grenade"]["what"])
        self.assertEqual((got(5.0, 3.0), got(5.0, 5.0, skill="Arc")), ({}, {}))

    def test_an_ascendancy_flask_passive_may_be_the_only_way(self):
        nodes = bc.make_build.tree_data()["nodes"]
        flow = next(i for i, n in nodes.items() if isinstance(n, dict) and n.get("name") == "Sacred Flow")
        self.assertEqual(bc.only_way("Druid", "Shaman", {1855, flow}, 1855), "Sacred Flow")
        self.assertEqual(bc.only_way("Druid", "Shaman", {1855}, 1855), "")

    def test_broken_armour_with_a_main_skill_that_cannot_break_it(self):
        words = next(b for a, b, _ in bc.SUPPLY if a.search("conditionEnemyArmourBroken"))
        use = {"skills": [{"name": "Sunder", "main": True, "no_break": True, "group": 1}]}
        view = {"groups": [row("Sunder", "+Armour Break I")]}
        self.assertIn("can't break Armour", bc.cannot_break(view, use, words))
        breaker = row("Armour Breaker")
        breaker["gems"][0]["description"] = "Slams break Armour."
        self.assertIsNone(bc.cannot_break({"groups": [*view["groups"], breaker]}, use, words))
        use["skills"][0]["no_break"] = False
        self.assertIsNone(bc.cannot_break(view, use, words))

    def test_pob_says_what_view_leaves_out(self):
        with tempfile.TemporaryDirectory() as d, Pob() as pob:
            f = Path(d) / "x.xml"
            hammer = '<Item id="1">Rarity: NORMAL\nLeaden Greathammer\nImplicits: 0</Item><ItemSet id="1" title="Default"><Slot name="Weapon 1" itemId="1"/></ItemSet>'
            text = GOOD.replace("Spark", "Sunder").replace('<ItemSet id="1" title="Default"/>', hammer)
            f.write_text(text.replace("<Skill ", '<Skill set2="false" set1="true" '), encoding="utf-8")
            pob.load(f)
            use = pob.skill_use()
        skill = next(s for s in use["skills"] if s["name"] == "Sunder")
        self.assertTrue(skill["no_break"])
        self.assertEqual(skill["part"], "Wave")
        self.assertIn("Shockwave", skill["parts"])
        self.assertEqual(use["groups"][skill["group"] - 1], {"set1": True, "set2": False})


class WhatToQuote(unittest.TestCase):
    """The number beside PoB's: over a whole fight, without what nobody has proven."""

    def told(self, *rests, fight=None, bar=None) -> tuple[dict, bc.Findings]:
        out = bc.Findings()
        for n, x in enumerate(rests):
            out.add("line", "warn", "Late", "made up", "made up", str(n), rests={"dps": x})
        row = {"loadout": "Late", "stage": "endgame", "dps": 1_000_000, "boss_time_s": 10.0, "fight": fight}
        with mock.patch.object(bc.sources, "leans_on", lambda found: list(found)), mock.patch.object(bc.builds, "least", lambda *_: bar):
            bc.to_quote([row], out, None)
        return row, out

    def test_nothing_unproven_and_no_longer_fight_adds_nothing(self):
        self.assertNotIn("dps_to_quote", self.told()[0])
        self.assertNotIn("dps_to_quote", self.told(fight={"clear": {"killed": True, "time_s": 10.2}})[0])

    def test_both_come_off_and_a_minimum_is_judged_on_what_is_left(self):
        row, out = self.told(-0.5, fight={"clear": {"killed": True, "time_s": 20.0}}, bar=900_000)
        self.assertEqual(row["dps_to_quote"], 250_000)
        self.assertIn("1 thing nobody has proven", row["to_quote_why"])
        self.assertEqual([f["level"] for f in out if f["id"] == "owner-bar:to-quote@late"], ["warn"])
        self.assertFalse([f for f in self.told(-0.5, bar=2_000_000)[1] if f["id"].startswith("owner-bar")], "PoB's own number misses it already")

    def test_a_reason_for_it_counts(self):
        out = bc.Findings()
        out.add("line", "warn", "Late", "made up", "made up", "0", rests={"dps": -0.5})
        row = {"loadout": "Late", "stage": "endgame", "dps": 1_000_000, "boss_time_s": 10.0, "fight": None}
        with mock.patch.object(bc.sources, "leans_on", lambda found: list(found)), mock.patch.object(bc.builds, "least", lambda *_: 900_000), \
                mock.patch.object(bc.builds, "of", lambda _: None), mock.patch.object(bc.receipt, "reasons", lambda _: {"owner-bar:to-quote": "said with the result", "nothing-like-it": "x"}):
            done = bc.finish(Path("x.xml"), [row], out, [])
        self.assertEqual([f["reason"] for f in done["findings"] if f["id"] == "owner-bar:to-quote@late"], ["said with the result"])
        self.assertEqual(done["unused_reasons"], ["nothing-like-it"])


class Clear(unittest.TestCase):
    INFO = {"context": {"main_skill": "Spark"}}

    def judged(self, **by_skill) -> tuple[dict, dict]:
        def measure(_, __, skill):
            if skill not in by_skill:
                raise bc.PobError("not a hit")
            first, seconds, left = by_skill[skill]
            return {"skill": skill or "Spark", "first": first, "seconds": seconds, "left": left, "uses": 3}
        out, row = bc.Findings(), {"buttons": [{"skill": "Spark"}, {"skill": "Comet"}]}
        with mock.patch.object(bc.pack_clear, "measure", measure), mock.patch.object(bc.pack_clear, "covers", lambda _: "a made-up area"):
            bc.clear_checks(None, "Late", self.INFO, row, out)
        return row, out[0]

    def test_the_best_pressed_skill_counts(self):
        row, f = self.judged(**{"": (0.1, 9, 0), "Comet": (0.6, 2, 0)})
        self.assertEqual((f["level"], row["clear"]["skill"]), ("info", "Comet"))

    def test_slow_or_never_all_dead_warns_and_unmeasured_is_said(self):
        for got in ((0.1, 2, 0), (0.6, 9, 0), (0.6, 2, 3)):
            self.assertEqual(self.judged(**{"": got})[1]["level"], "warn")
        f = self.judged()[1]
        self.assertEqual(f["level"], "warn")
        self.assertIn("unknown: not a hit", f["what"])


class NewWarnings(unittest.TestCase):
    """What a build check told nobody: PoB drops a skill group, counts something the game doesn't have, or can't read a line. These warn only."""

    def test_a_skill_of_an_item_that_is_not_worn_any_more(self):
        file = lambda source, more="": bc.ET.fromstring(  # noqa: E731
            '<X><Item id="17">Rarity: UNIQUE\nOld One\nWarpick</Item><Item id="23">Rarity: UNIQUE\nOld One\nWarpick\nGrants Skill: Thunderous Impact</Item>'
            '<ItemSet title="Late"><Slot name="Weapon 1" itemId="23"/></ItemSet><SkillSet title="Late">'
            f'<Skill enabled="true" slot="Weapon 1" source="{source}" {more}><Gem nameSpec="Thunderous Impact"/></Skill></SkillSet></X>')
        (title, skill, what), = bc.item_skill_links(file("Item:17:Old One, Warpick", 'includeInFullDPS="true"'))
        self.assertEqual((title, skill), ("Late", "Thunderous Impact"))
        self.assertIn('source="Item:23:Old One, Warpick"', what)
        self.assertEqual(bc.item_skill_links(file("Item:23:Old One, Warpick", 'includeInFullDPS="true"')), [])
        self.assertEqual(bc.item_skill_links(file("Item:17:Old One, Warpick")), [], "a bare leftover changes nothing")

    def test_a_held_skill_supplies_its_seconds(self):
        lines = ["Supported Skills deal 20% more Damage per second spent Channelling, up to 40%"]
        gems = lambda skill: [{"gems": [{"name": skill, "lines": []}, {"name": "Burgeon II", "lines": lines}]}]  # noqa: E731
        got = lambda skill: bc.supplied_settings({"groups": [row(skill, "+Burgeon II", full_dps=True)]}, gems(skill))  # noqa: E731
        self.assertEqual(got("Cyclone")["multiplierChannelling"][0], 2)
        self.assertEqual(got("Sunder"), {})

    def test_a_spirit_skill_can_empower(self):
        """Align Fate empowers the next cast of the same spell, and a quick build turned the setting off as if nothing did."""
        words = next(b for a, b, _ in bc.SUPPLY if a.search("conditionEmpowered"))
        self.assertTrue(words.search("your next cast of the same Spell aligns your fate, Empowering that Spell"))
        self.assertFalse(words.search("Empowered Attacks deal 16% increased Damage"))

    def test_what_the_build_always_meets_is_supplied(self):
        ailing = {"enemy": {"bleed": {"by": ["Rake"], "share": 0.9}, "shock": {"by": ["Arc"], "share": 0.2}, "chill": {"by": [], "share": 0.0}}}
        got = bc.supplied_settings({"groups": [row("Rake", full_dps=True), row("Trinity", full_dps=False)]}, [], ailing)
        self.assertEqual(set(got), {"conditionEnemyBleeding", "configResonanceCount"})
        self.assertIn("conditionReloadedRecently", bc.supplied_settings({"groups": [row("Explosive Shot", full_dps=True)]}, []))
        self.assertEqual(bc.supplied_settings({"groups": [row("Trinity", enabled=False, full_dps=False)]}, []), {})

    def test_affinity_is_what_the_hits_hold_on_average(self):
        hit = lambda **rolls: {"counted": True, "minion": False, "hits_ps": 2.0, "rolls": {"fire": (0, 0), "cold": (0, 0), "lightning": (0, 0), **rolls}}  # noqa: E731
        self.assertEqual(bc.affinity([hit(fire=(90, 110))]), 100)
        self.assertAlmostEqual(bc.affinity([hit(fire=(90, 110), cold=(80, 120))]), 190, delta=8)   # 200 is only the most: some hits run one way
        self.assertEqual(bc.affinity([hit(fire=(90, 110), cold=(10, 40), lightning=(1, 70))]), 100, "one that is never the highest loses what it has")
        self.assertAlmostEqual(bc.affinity([hit(fire=(90, 110)), hit(cold=(90, 110)), {**hit(lightning=(90, 110)), "counted": False}]), 190, delta=8)
        two = [hit(fire=(90, 110), cold=(80, 120))]
        self.assertLess(bc.affinity(two, (59.0, 8.0)), 175, "for eight seconds at a time Elemental Conflux makes one element the highest of every hit")
        self.assertGreater(bc.affinity([hit(fire=(90, 110), cold=(70, 80))], (59.0, 4.0)), 110, "and now and then lifts one that never was")
        gem = lambda on=True: [{"enabled": on, "gems": [{"name": "Elemental Conflux", "lines": ["8 second duration between Element randomisations", "Buff grants 59% more damage with the affected Element"]}]}]  # noqa: E731
        self.assertEqual(bc.confluxed(gem(), []), (59.0, 8.0))
        self.assertIsNone(bc.confluxed(gem(False), []))
        self.assertIsNone(bc.confluxed(gem(), [{"var": "elementalConfluxElement", "value": "Fire"}]))
        self.assertEqual(bc.affinity([hit()]), 300)

    def test_an_infusion_is_consumed_only_where_one_is_made(self):
        rule = next(r for r in bc.SUPPLY if r[0].search("conditionInfusionConsumedRecently"))
        for text in ("Consumes a Fire Infusion if possible to deal more damage", "to gain an. additional Elemental Infusion of the same type"):
            self.assertIsNone(rule[1].search(text), text)
        for text in ("The Orb leaves behind a Lightning Infusion Remnant when it expires", "has a chance to create an Infusion Remnant when you Freeze",
                     "Spends Ward to generate Verisium Infusions", "30% chance to gain a random Elemental Infusion when you use a Mana Flask"):
            self.assertIsNotNone(rule[1].search(text), text)

    def test_elemental_focus_on_all_that_hits(self):
        stop = {"name": "Elemental Focus", "lines": ["Supported Skills cannot inflict Elemental Ailments"]}
        view = {"groups": [row("Comet", "+Elemental Focus", full_dps=True), row("Spark", full_dps=True)]}
        both = [{"gems": [{"name": "Comet", "lines": []}, stop]}, {"gems": [{"name": "Spark", "lines": []}]}]
        self.assertIsNone(bc.not_inflicted(both, view, "chill", "Comet"), "Spark can still do it")
        view["groups"][1]["full_dps"] = False
        self.assertEqual(bc.not_inflicted(both, view, "chill", "Comet"), "Elemental Focus")
        self.assertIsNone(bc.not_inflicted(both, view, "bleed", "Comet"))
        self.assertIsNone(bc.not_inflicted(both, view, "chill", "Chilled Ground boots"))

    def test_only_one_banner_can_stand(self):
        def found(*groups, placed="bannerPlanted"):
            out = bc.Findings()
            bc.banner_checks("Late", {"groups": list(groups), "sources": []}, [{"var": placed}], out)
            return [(f["id"], f["level"]) for f in out]
        self.assertEqual(found(row("War Banner"), row("Dread Banner")), [("banners@late", "warn")])
        self.assertEqual(found(row("War Banner"), row("Dread Banner", enabled=False)), [])
        self.assertEqual(found(row("War Banner"), row("Dread Banner"), placed="conditionMoving"), [])

    def test_moderate_liturgys_limit_needs_three_curse_items(self):
        item = "Rarity: RARE\nName\nBase\n{}"
        worn = {"Ring 1": item.format("10% increased Curse Magnitudes"), "Amulet": item.format("You can apply an additional Curse"), "Jewel 5": item.format("Grants Moderate Liturgy Affinity\nCurse"), "Belt": item.format("+50 to maximum Life")}
        def found(items, custom=("Skills have +1 to Limit",)):
            out = bc.Findings()
            bc.liturgy_checks("Late", {"custom": list(custom)}, items, out)
            return [f["level"] for f in out]
        self.assertEqual(found(worn), ["warn"])
        self.assertEqual(found({**worn, "Weapon 2": item.format("20% faster Curse Activation")}), [])
        self.assertEqual(found(worn, ()), [])
        self.assertEqual(found({k: v for k, v in worn.items() if k != "Jewel 5"}), [])

    def test_a_corrupted_amulet_that_still_needs_its_anoint_is_named(self):
        raw = "Rarity: RARE\nX\nGold Amulet\n{}Implicits: 1\n{}+50 to Spirit\n{}"
        def found(catalyst="", anoint="", end=""):
            out = bc.Findings()
            bc.corrupted_checks("Late", {"Amulet": raw.format(catalyst, anoint, end)}, out)
            return [f["what"] for f in out]
        quality = "Catalyst: " + next(iter(bc.affix_check.CATALYST_TAGS)) + "\nCatalystQuality: 20\n"
        self.assertEqual(len(found(quality, "{enchant}Allocates Cooked\n", "Corrupted")), 1)
        self.assertIn("the anoint Cooked", found("", "{enchant}Allocates Cooked\n", "Corrupted")[0])
        self.assertEqual(found(quality, "{enchant}Allocates Cooked\n"), [])
        self.assertEqual(found(end="Corrupted"), [])

    def test_a_hazard_that_lies_there_gets_no_attack_speed(self):
        parts = [{"name": "Runemark", "group": 1, "counted": True, "triggered": True, "plain": 9.0, "count": 7}]
        def found(quick):
            pob = mock.Mock()
            pob.with_settings.side_effect = [{"skills": {"Runemark": {"speed": 1.0}}}, {"skills": {"Runemark": {"speed": quick}}}]
            out = bc.Findings()
            bc.hazard_checks(pob, "Late", {"groups": [row("Kalguuran Standard", full_dps=True)]}, parts, out)
            pob.watch.assert_called_with()      # it asks for no skill's own numbers afterwards
            return [(f["id"], f["level"]) for f in out]
        self.assertEqual(found(1.5), [("hazard-rate:runemark@late", "warn")])
        self.assertEqual(found(1.0), [])

    def test_undead_minions_go_into_the_line_pob_cannot_read(self):
        pob = mock.Mock(**{"unread.return_value": [{"where": "Amulet: Bonemeld", "line": "+50 to Armour per Undead Minion"}, {"where": "x", "line": "Something else"}],
                           "counts.return_value": {"minions": [{"skill": "Raise Zombie", "count": 10, "undead": True}, {"skill": "Wolves", "count": 3, "undead": False}]}})
        self.assertEqual([t for _, _, t in bc.uncounted_lines(pob)], ["+500 to Armour"])

    def test_what_a_hit_gives_in_rage(self):
        of = lambda line, **more: {"from": "It", "line": line, "gem": False, **more}  # noqa: E731
        rows = [of("Gain 1 Rage on Melee Hit"), of("Gain 1 Rage on Melee Hit"), of("Gain 2 Rage on Melee Axe Hit"), of("Supported Skills grant 5 Rage on Melee Hit", gem=True, skill="Cyclone"),
                of("Supported Skills grant 5 Rage on Melee Hit", gem=True, skill="Sunder"), of("Gain 5 Rage on Melee Hit if you've spent a Frenzy Charge Recently"),
                of("Gain 2 Rage when Hit by an Enemy"), of("Every Rage also grants 1% increased Armour")]
        each, _, waits = bc.rage_gains(rows, "Cyclone")
        self.assertEqual((each, len(waits)), (9, 1))

    def test_rage_a_named_buff_gives_and_a_support_spends(self):
        gem = lambda name, line: {"from": name, "line": line, "gem": True, "skill": "Sunder"}  # noqa: E731
        rows = [gem("Medved's Felling", "Supported Skills gain Medved's Felling if able to pay the cost of 1% of maximum Life per 5 Rage"),
                gem("Rageforged II", "Supported Skills spend 10 Rage if possible to deal 35% more Damage"),
                gem("Rageforged II", "Supported Skills have 30% chance to gain the benefits of this Support without spending additional Rage")]
        self.assertEqual(bc.rage_gains([*rows, *bc.granted_lines(rows)], "Sunder", 70)[:2], (14, ["Medved's Felling"]))
        self.assertAlmostEqual(bc.rage_spent(rows, "Sunder"), 7)
        self.assertEqual(bc.rage_spent(rows, "Cyclone"), 0)

    def test_rage_climbs_during_the_fight(self):
        with Pob() as pob, tempfile.TemporaryDirectory() as d:
            f = Path(d) / "rage.xml"
            text = GOOD.replace("Spark", "Sunder").replace('<Input name="enemyLightningResist" number="35"/>',
                                                           '<Input name="enemyLightningResist" number="35"/><Input name="multiplierRage" number="99"/>')
            hammer = '<Item id="1">Rarity: RARE\nMade Up\nLeaden Greathammer\nImplicits: 0\nGain 2 Rage on Melee Hit</Item><ItemSet id="1" title="Default"><Slot name="Weapon 1" itemId="1"/></ItemSet>'
            f.write_text(text.replace('<ItemSet id="1" title="Default"/>', hammer), encoding="utf-8")
            pob.load(f)
            r = bc.rage_climb(pob, pob.loadout("Endgame (lvl 90)"))
        self.assertEqual((r["rage"], r["a_hit"]), (30, 2))
        self.assertGreaterEqual(r["every_s"], 0.5)
        self.assertAlmostEqual(r["seconds"], 14 * r["every_s"], msg="the first hit gives 2 at once, 14 more follow")
        self.assertLess(r["dps"], r["dps_full"])

    def test_unique_jewels_are_tried_on_the_last_stage(self):
        import unique_jewels as uj
        with Pob() as pob, mock.patch.dict(uj.CHOSEN, {"Heart of the Well": 0, "Against the Darkness": 0}, clear=True):
            info = pob.load(Path(bc.__file__).parent.parent / "examples/lightning-arrow-deadeye.xml")
            before = pob.eval()
            found, missed = uj.find(pob, info, pob.view())
            self.assertEqual(pob.eval()["dps"], before["dps"], "the build is left as it was")
        self.assertEqual({c.name for c in found}, {"Heart of the Well", "Against the Darkness"})
        self.assertTrue(all(c.m["dps"] > 0 and c.place for c in found))
        self.assertTrue([c for c in found if "new socket" in c.place])
        self.assertIn("From Nothing", missed)


if __name__ == "__main__":
    unittest.main()
