#!/usr/bin/env python3
"""Tests that a plan becomes the build it describes (make_build.py), on made-up builds. Needs PoB: tools/pob_headless.py setup."""
import contextlib
import copy
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import make_build as mb  # noqa: E402
import tree_path  # noqa: E402
from pob_headless import Pob  # noqa: E402

NODES = mb.tree_data()["nodes"]


def join(*wanted, cls="Sorceress", ascendancy="Stormweaver"):
    notes = []
    return (*mb.join(NODES, list(wanted), cls, ascendancy, notes), notes)


class Joining(unittest.TestCase):
    def test_a_name_is_joined_by_the_way_there_and_ids_already_joined_add_nothing(self):
        taken, *_ = join("Mana Blessing")
        self.assertIn("Mana Blessing", [NODES[i]["name"] for i in taken])
        for order in (taken, taken[::-1]):
            self.assertEqual(join(*order)[0], taken)

    def test_a_passive_added_to_a_tree_given_by_ids_is_said(self):
        taken, *_ = join("Mana Blessing")
        self.assertEqual(join(*taken)[3], [])
        cut = join(*(i for i in taken if i != taken[len(taken) // 2]))
        self.assertEqual((cut[0], len(cut[3])), (taken, 1))
        self.assertIn("1 passives added that the plan doesn't list", cut[3][0])

    def test_a_spell_a_trigger_gem_hides_is_named(self):
        self.assertEqual(mb.inside({"gems": ["Spellslinger", "Frost Wall", "Rapid Casting I"]}), "Frost Wall")
        for g in ({"gems": ["Spellslinger", "Frost Wall"], "part": 2}, {"gems": ["Spellslinger"]}, {"gems": ["Frost Wall", "Spellslinger"]}, {"gems": ["Ancestral Warrior Totem", "Boneshatter"]}):
            self.assertEqual(mb.inside(g), "")

    def test_a_choice_is_named_and_an_open_one_is_pointed_out(self):
        self.assertEqual(join("Sun Clan Relic")[2], {22820: 53229})
        *_, chosen, notes = join("Clan Relics")
        self.assertEqual(chosen, {})
        self.assertIn("'Kabala Clan Relic' or 'Sun Clan Relic'", notes[0])

    def test_path_of_the_warrior_opens_the_warriors_start_to_a_pathfinder(self):
        warrior = next(i for i, n in NODES.items() if isinstance(n, dict) and "Warrior" in tree_path._vals(n.get("classesStart")))
        first = min(i for i in tree_path.main_graph(NODES)[warrior] if not NODES[i].get("classesStart"))
        near, far = (len(join(*wanted, cls="Ranger", ascendancy="Pathfinder")[0]) for wanted in ((first, "Path of the Warrior"), (first,)))
        self.assertLess(near + 5, far)

    def test_the_unseen_path_opens_the_oracles_hidden_passives(self):
        hidden = next(i for i, n in NODES.items() if isinstance(n, dict) and n.get("unlockConstraint") and n.get("isNotable"))
        self.assertIn(hidden, join(hidden, "The Unseen Path", cls="Druid", ascendancy="Oracle")[0])
        with self.assertRaisesRegex(mb.BadPlan, "can take"):
            join(hidden, cls="Druid", ascendancy="Oracle")

    def test_what_the_class_cannot_take_is_refused(self):
        for wanted in ("No Such Passive", 11861, "Bolstering Implants"):  # 11861 is the Oracle's, the last a Gemling's
            with self.assertRaisesRegex(mb.BadPlan, "can take"):
                join(wanted)

    def test_an_alternate_ascendancy_takes_shared_passives_and_its_own_by_name(self):
        taken, *_ = join("Umbral Well", "Eternal Life", cls="Witch", ascendancy="Abyssal Lich")
        self.assertLessEqual({26085, 28431, 23710}, set(taken))
        with self.assertRaisesRegex(mb.BadPlan, "can take"):
            join("Necromantic Conduit", cls="Witch", ascendancy="Abyssal Lich")
        self.assertIn(26085, join("Necromantic Conduit", cls="Witch", ascendancy="Lich")[0])

    def test_attributes_by_number_and_by_id(self):
        self.assertEqual(mb.attribute_picks({"str": 1, "dex": [3]}, {1, 2, 3, 4}, "int"), {"str": [1], "dex": [3], "int": [2, 4]})
        for wrong in ({"str": 5}, {"str": [9]}, {"str": [1], "dex": [1]}, {"luck": 1}):
            with self.assertRaises(mb.BadPlan):
                mb.attribute_picks(wrong, {1, 2, 3, 4}, "int")


class Making(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.dir = Path(tmp.name)

    def test_campaign_rewards_left_out_of_a_map_build_are_named(self):
        self.assertEqual(mb.no_rewards([], 40), "")
        self.assertIn("(100 Spirit among them)", mb.no_rewards([], 70))
        self.assertNotIn("Boon", mb.no_rewards([], 70))
        self.assertEqual(mb.no_rewards([i for i in mb.rewards(70) if isinstance(i, int)], 70), "")

    def test_the_example_becomes_a_file_with_everything_in_it_and_makes_itself_again(self):
        plan = copy.deepcopy(mb.EXAMPLE)
        plan["loadouts"][0]["skills"][0]["count"] = 2
        first, second = self.dir / "first.xml", self.dir / "second.xml"
        rows, _ = mb.make(plan, first)
        with Pob() as pob:
            info = pob.load(first)
            view = pob.view()
        self.assertAlmostEqual(info["base"]["dps"], rows[0]["dps"])
        self.assertEqual((info["context"]["main_skill"], info["context"]["level"], rows[0]["ascendancy_points"]), ("Spark", 40, 2))
        self.assertEqual({i["slot"] for i in view["items"]}, {"Weapon 1", "Belt"})
        storm = next(g for g in view["groups"] if g["gems"][0]["name"] == "Elemental Storm")
        self.assertTrue(storm["source"].startswith("Tree:"))
        again, _ = mb.make(mb.plan_of(first), second)
        self.assertEqual(again, rows)

    def bare(self, **more) -> dict:
        plan = copy.deepcopy(mb.EXAMPLE)
        plan["loadouts"][0] |= more
        return plan

    def test_treefingers_puts_a_two_hander_in_each_hand(self):
        mace = "Rarity: RARE\nTry\nFelled Greatclub\nImplicits: 0"
        gloves = "Rarity: UNIQUE\nTreefingers\nRiveted Mitts\nImplicits: 0\nGiant's Blood"
        plan = self.bare(items={"Weapon 1": mace, "Weapon 2": mace, "Gloves": gloves})
        mb.make(plan, self.dir / "two.xml")
        self.assertEqual(set(mb.plan_of(self.dir / "two.xml")["loadouts"][0]["items"]), {"Weapon 1", "Weapon 2", "Gloves"})
        del plan["loadouts"][0]["items"]["Gloves"]
        with self.assertRaisesRegex(mb.BadPlan, "Weapon 2"):
            mb.make(plan, self.dir / "one.xml")

    def test_an_affinity_counts_typed_items(self):
        ring = {"base": "Ruby Ring", "mods": ["+30 to Strength", "+20% to Fire Resistance"]}
        belt = {"base": "Rawhide Belt", "mods": ["Grants Lesser Fire Affinity"]}
        for name, items, tagged in (("with", {"Ring 1": ring, "Belt": belt}, True), ("without", {"Ring 1": ring}, False)):
            with mock.patch.object(mb, "known_parts"):
                mb.make(self.bare(items=items), self.dir / f"{name}.xml")
            self.assertEqual("{tags:" in (self.dir / f"{name}.xml").read_text(encoding="utf-8"), tagged)

    def test_a_typed_shock_weaker_than_the_builds_own_is_named(self):
        pob = mock.Mock()
        pob.explain.return_value = {"found": [{"shown": "53%"}]}
        said = mb.stronger_shock(pob, {"config": {"conditionShockEffect": 20}})
        self.assertIn("Nearby Enemies take 33% reduced Damage", said[0])
        typed = {"config": {"conditionShockEffect": 20}, "custom": {"Boss": "Nearby Enemies take 33% reduced Damage"}}
        self.assertEqual([mb.stronger_shock(pob, x) for x in (typed, {"config": {"conditionShockEffect": 60}}, {})], [[], [], []])

    def test_an_item_s_own_jewels_a_granted_skill_and_a_catalyst(self):
        ruby = {"base": "Ruby", "mods": ["10% increased Fire Damage"]}
        plan = {"class": "Druid", "ascendancy": "Shaman", "loadouts": [
            {"name": "Maps (lvl 90)", "passives": [], "skills": [{"gems": ["Volcanic Fissure"], "level": 15}],
             "items": {"Weapon 1": {"unique": "Oro's Sacrifice", "jewels": [ruby]}, "Body Armour": {"unique": "Tabula Rasa", "jewels": [ruby, None, ruby]},
                       "Amulet": {"base": "Gold Amulet", "mods": ["Grants Skill: Sigil of Power", "+100 to maximum Life"], "catalyst": "Flesh"}}},
            {"name": "Late (lvl 95)", "like": "Maps (lvl 90)", "items": {"Body Armour": {"base": "Vile Robe"}, "Amulet": {"base": "Gold Amulet", "mods": ["+100 to maximum Life"]}}}]}
        file = self.dir / "jewels.xml"
        _, notes = mb.make(plan, file)
        with Pob() as pob:
            pob.load(file)
            pob.loadout("Maps (lvl 90)")
            slots = {i["slot"] for i in pob.view()["items"] if "Jewel" in i["slot"]}
            groups = {g["gems"][0]["name"]: g["gems"][0]["level"] for g in pob.view()["groups"] if g["gems"]}
            amulet = pob.describe()["items"]["Amulet"]
        self.assertEqual(slots, {"Weapon 1 Jewel Socket 1", "Body Armour Jewel Socket 1", "Body Armour Jewel Socket 3"})
        self.assertGreater(groups["Sigil of Power"], 1)
        self.assertIn("{tags:resource,life}+100 to maximum Life", amulet)
        said = "\n".join(notes)
        self.assertIn("names no level", said)
        self.assertIn("Body Armour: 4 of its 6 jewel sockets hold no jewel", said)
        self.assertEqual({i.split(" Jewel")[0] for i in mb.full(plan)["loadouts"][1]["items"] if "Jewel" in i}, {"Weapon 1"})

    def test_a_build_made_in_pob_comes_back_with_the_same_numbers(self):
        source = HERE / "made-up-build.xml"
        name = "Endgame (lvl 90)"
        rows, _ = mb.make(mb.plan_of(source, name), self.dir / "copy.xml")
        with Pob() as pob:
            pob.load(source)
            want = pob.loadout(name)["base"]
        self.assertEqual({k: v for k, v in rows[0].items() if k in want}, want)

    def test_a_skill_group_with_no_gem_switched_on_is_left_out(self):
        raw = (HERE / "made-up-build.xml").read_text(encoding="utf-8")
        with_empty = self.dir / "empty.xml"
        with_empty.write_text(re.sub(r"(<SkillSet [^>]*>)", r'\1<Skill enabled="true" />', raw), encoding="utf-8")
        self.assertEqual(mb.plan_of(with_empty), mb.plan_of(HERE / "made-up-build.xml"))

    def test_a_typed_line_pob_does_not_use_is_said(self):
        plan = copy.deepcopy(mb.EXAMPLE)
        plan["loadouts"][0]["custom"] = {"a": "50% increased Damage", "b": "Attacks cost an additional 6.7% of your maximum Mana"}
        _, warnings = mb.make(plan, self.dir / "typed.xml")
        self.assertEqual(["6.7%" in w for w in warnings if "typed line" in w], [True])

    def test_a_spectre_is_bound_to_its_monster_and_comes_back(self):
        plan = copy.deepcopy(mb.EXAMPLE)
        plan["loadouts"][0]["skills"].append({"gems": [{"name": "Spectre: {0}", "minion": "Blood Elemental", "level": 20}], "full_dps": True})
        out = self.dir / "spectre.xml"
        _, warnings = mb.make(plan, out)
        self.assertEqual([w for w in warnings if "no gem" in w], [])
        gem = next(s["gems"][0] for s in mb.plan_of(out)["loadouts"][0]["skills"] if s["gems"][0]["name"].startswith("Spectre"))
        self.assertEqual(gem["minion"], mb.minion_id("Blood Elemental"))
        with self.assertRaisesRegex(mb.BadPlan, "no spectre"):
            mb.minion_id("No Such Monster")

    def test_the_stage_a_skill_is_let_go_at_is_kept(self):
        plan = copy.deepcopy(mb.EXAMPLE)
        plan["loadouts"][0]["skills"][0]["gems"] = [{"name": "Flameblast", "level": 5, "stages": 10}]
        out = self.dir / "stages.xml"
        mb.make(plan, out)
        self.assertIn(10, [s["gems"][0].get("stages") for s in mb.plan_of(out)["loadouts"][0]["skills"]])

    def test_how_many_of_a_minion_you_have_is_kept(self):
        plan = copy.deepcopy(mb.EXAMPLE)
        plan["loadouts"][0]["skills"].append({"gems": [{"name": "Skeletal Reaver", "level": 5, "copies": 4}]})
        out = self.dir / "copies.xml"
        mb.make(plan, out)
        self.assertIn(4, [mb.gems_of(s)[0].get("copies") for s in mb.plan_of(out)["loadouts"][0]["skills"]])

    def loadout(self, name="Endgame (lvl 90)", who=("Sorceress", "Stormweaver"), **parts):
        """(the numbers, the warnings, what PoB shows, the written file) of a build with one loadout."""
        out = self.dir / "one.xml"
        rows, warnings = mb.make({"class": who[0], "ascendancy": who[1], "loadouts": [{"name": name, "skills": [{"gems": ["Spark"]}], **parts}]}, out)
        self.addCleanup(out.unlink, missing_ok=True)
        with Pob() as pob:
            pob.load(out)
            return rows[0], warnings, pob.view(), out

    def test_boons_is_all_three_of_them(self):
        *_, view, _ = self.loadout(passives=["Boons"])
        self.assertEqual(sorted(n["name"] for n in view["nodes"] if n["name"].endswith("Boon")), ["Medved's Boon", "Uhtred's Boon", "Vorana's Boon"])

    def test_a_skill_an_item_gives_is_the_main_skill_with_supports(self):
        for item, slot, skill, giver in (("Shiversting", "Weapon 1", "Arctic Cyclone", {}), ("Byrnabas", "Belt", "Storm Caster", {"from": "Belt"}),
                                         ("Earthbound", "Weapon 1", "Spark", {"from": "Weapon 1"})):
            with self.subTest(item):
                _, warnings, view, _ = self.loadout(items={slot: {"unique": item}}, skills=[{"gems": [skill, "Rapid Casting II"], "full_dps": True, **giver}])
                main = next(g for g in view["groups"] if g["main"])
                self.assertEqual(([g["name"] for g in main["gems"]], main["slot"]), ([skill, "Rapid Casting II"], slot))
                self.assertTrue(main["source"].startswith("Item:"))
        self.assertTrue([w for w in warnings if "Spark from Weapon 1 is level" in w], "its level is held back by the attributes")
        with self.assertRaisesRegex(mb.BadPlan, "it gives Storm Caster"):
            self.loadout(items={"Belt": {"unique": "Byrnabas"}}, skills=[{"gems": ["Spark"], "from": "Belt"}])

    def test_stages_and_stat_sets_pob_drops_are_said(self):
        _, warnings, *_ = self.loadout(items={"Gloves": {"unique": "Candlemaker"}}, skills=[
            {"gems": [{"name": "Candlemaker's Incinerate", "stages": 8}], "from": "Gloves"}, {"gems": [{"name": "Flameblast", "stages": 5}]}])
        self.assertEqual([w.split(" for ")[1].split(",")[0] for w in warnings if "counts no stages" in w], ["Candlemaker's Incinerate"])
        bow = {"Weapon 1": {"base": "Warmonger Bow"}}
        for n, said in ((1, False), (2, False), (9, True)):
            _, warnings, *_ = self.loadout(items=bow, skills=[{"gems": ["Gas Arrow"], "level": 20, "stat_set": n}])
            self.assertEqual(any("stat_set 9" in w for w in warnings), said)

    def test_a_typed_rune_line_that_its_name_does_not_give_is_said(self):
        item = "Rarity: RARE\nX\nFeathered Robe\nItem Level: 82\nSockets: S\nRune: Lesser Desert Rune\nImplicits: 1\n{enchant}{rune}%s\n+50 to maximum Life"
        for line, said in (("+10% to Fire Resistance", 0), ("+40 to maximum Mana", 1)):
            _, warnings, *_ = self.loadout(items={"Body Armour": item % line})
            self.assertEqual(len([w for w in warnings if "takes a rune's lines" in w]), said)

    def test_a_rare_gets_the_item_level_its_loadout_can_wear(self):
        robe = {"base": "Feathered Robe", "mods": ["+30 to maximum Life"]}
        for item, name, want in ((robe, "Act 3 (lvl 40)", 51), ({**robe, "level": 60}, "Act 3 (lvl 40)", 60), (robe, "Endgame (lvl 90)", 82),
                                 ({**robe, "mods": ["+45% to Fire Resistance"]}, "Act 3 (lvl 40)", 82)):
            _, warnings, _, out = self.loadout(name, items={"Body Armour": item})
            self.assertIn(f"Item Level: {want}\n", out.read_text(encoding="utf-8"))
        self.assertTrue([w for w in warnings if "need a higher item level" in w])

    def test_the_weapon_set_in_hand_is_kept(self):
        plan = {"name": "Second (lvl 90)", "like": "First (lvl 90)", "active_weapon_set": 2}
        out = self.dir / "hands.xml"
        mb.make({"class": "Sorceress", "ascendancy": None, "loadouts": [{"name": "First (lvl 90)", "skills": [{"gems": ["Spark"]}]}, plan,
                                                                        {**plan, "name": "Third (lvl 90)", "like": "Second (lvl 90)", "active_weapon_set": 1}]}, out)
        again = mb.plan_of(out)
        for x in (again, mb.full(mb.shorten(copy.deepcopy(again)))):
            self.assertEqual([y.get("active_weapon_set", 1) for y in x["loadouts"]], [1, 2, 1])

    def test_a_gem_without_a_level_is_said(self):
        plan = lambda gem, **more: {"class": "Sorceress", "ascendancy": None, "loadouts": [{"name": "First (lvl 90)", "skills": [{"gems": [gem], **more}]}]}
        said = [any("stands at level 1" in w for w in mb.make(p, self.dir / f"level{n}.xml")[1]) for n, p in enumerate((plan("Spark"), plan("Spark", level=20), plan({"name": "Spark", "level": 20})))]
        self.assertEqual(said, [True, False, False])

    def test_an_empty_skill_group_is_left_out_and_said(self):
        for more in ({}, {"like": "First (lvl 90)"}):
            loadouts = [{"name": "First (lvl 90)", "skills": [{"gems": ["Spark"]}]}, {"name": "Second (lvl 90)", "skills": [{"gems": ["Spark"]}, {"gems": []}], **more}]
            _, warnings = mb.make({"class": "Sorceress", "ascendancy": None, "loadouts": loadouts}, self.dir / f"empty{len(more)}.xml")
            self.assertEqual([w for w in warnings if "no \"level\"" not in w and "campaign rewards" not in w], ["Second (lvl 90): a skill group without gems is left out"])

    def test_too_many_ascendancy_points_are_said_with_what_each_costs(self):
        names = ["Strike Twice", "Constant Gale", "Tempest Caller", "Multiplying Squalls"]
        self.assertFalse([w for w in self.loadout(passives=names)[1] if "ascendancy points" in w])
        said = [w for w in self.loadout(passives=[*names, "Force of Will"])[1] if "ascendancy points" in w]
        self.assertEqual(len(said), 1)
        self.assertIn("10 ascendancy points, and a character has 8: Strike Twice 2", said[0])

    def test_skills_of_choices_not_made_are_left_out_of_the_plan(self):
        *_, out = self.loadout(who=("Duelist", "Master at Arms"), passives=["Pit Fighter"], skills=[{"gems": ["Spark"]}, {"gems": ["Blood of the Arena"], "from": "Formative Years"}])
        text = out.read_text(encoding="utf-8")
        group = next(g for g in re.findall(r"<Skill .*?</Skill>", text, re.S) if "Blood of the Arena" in g)
        out.write_text(text.replace(group, group + group.replace("Blood of the Arena", "Sand of the Dunes")), encoding="utf-8")
        plan = mb.plan_of(out)
        self.assertEqual([s["gems"][0]["name"] for s in plan["loadouts"][0]["skills"]], ["Spark", "Blood of the Arena"])

    def test_a_choice_with_no_name_is_passed_over(self):
        self.assertEqual(tree_path.options({"options": {"1": {}, "2": {"name": "Sun Clan Relic", "effectId": 5, "stats": {}}}}), {5: "Sun Clan Relic"})

    def test_two_options_with_one_name_are_told_apart(self):
        plan = copy.deepcopy(mb.EXAMPLE)
        name = "Goddess of Justice: 30% increased Life Recovery from Flasks"
        plan["loadouts"][0]["passives"].append(name)
        out = self.dir / "goddess.xml"
        mb.make(plan, out)
        self.assertIn(name, mb.plan_of(out)["loadouts"][0]["passives"])

    def test_a_totems_slam_is_not_one_you_use_yourself(self):
        got = {}
        for gems in (["Sunder"], ["Sunder", "Ancestral Warrior Totem"]):
            for line in ("1% increased Fishing Range", "100% Surpassing chance for Slam Skills you use yourself to cause an Aftershock",
                         "100% Surpassing chance for Slam Skills to cause an Aftershock"):
                plan = copy.deepcopy(mb.EXAMPLE)
                x = plan["loadouts"][0]
                x.update(skills=[{"gems": gems, "level": 9, "full_dps": True}], items={"Weapon 1": {"base": "Leaden Greathammer"}}, custom={"a": line})
                out = self.dir / "slam.xml"
                got[len(gems), line.split(" for ")[-1][:22]] = round(mb.make(plan, out)[0][0]["dps"])
                out.unlink()
        own, totem = ([v for k, v in got.items() if k[0] == n] for n in (1, 2))
        self.assertGreater(own[0], 0)
        self.assertGreater(totem[0], 0)
        self.assertEqual([own[1] > own[0], totem[1] == totem[0], totem[2] > totem[0]], [True, True, True])

    def test_what_pob_does_not_know_stops_it_and_leaves_no_file(self):
        for part, value, said in (("skills", [{"gems": ["Spark", "No Such Support"]}], "No Such Support"),
                                  ("skills", [{"gems": ["Mirage Deadeye"], "from": "Raw Power"}], "gives no skill"),
                                  ("items", {"Belt": {"unique": "No Such Unique"}}, "no unique called"),
                                  ("skills", [{"gems": [{"name": "Spark", "stat_set": 2}]}], "Spark has stat_set"),
                                  ("name", "Endgame", "needs its level")):
            plan = copy.deepcopy(mb.EXAMPLE)
            plan["loadouts"][0][part] = value
            with self.subTest(said), self.assertRaisesRegex(mb.BadPlan, said):
                mb.make(plan, self.dir / "wrong.xml")
            self.assertEqual(list(self.dir.glob("wrong*")), [])

    def staged(self):
        """A campaign stage, and a finished version said in what it adds."""
        plan = copy.deepcopy(mb.EXAMPLE)
        plan["loadouts"][0] |= {"skills": [{"gems": "Spark 9 + Controlled Destruction", "full_dps": True}, {"gems": "Frost Bomb 9"}]}
        plan["loadouts"].append({"name": "Endgame (lvl 90)", "like": "Levels 20-40 (lvl 40)", "passives": ["Heavy Frost"], "attributes": {"dex": 1},
                                 "skills": [{"gems": "Spark 20/20 + Controlled Destruction + Rapid Casting II", "full_dps": True}], "without": {"skills": ["Frost Bomb"]},
                                 "items": {"Belt": None, "Flask 1": {"base": "Ultimate Life Flask"}}, "active": ["Flask 1"], "config": {"enemyDistance": 20}})
        return plan

    def test_a_loadout_takes_over_what_it_is_like(self):
        first, last = mb.full(self.staged())["loadouts"]
        a, b = (mb.joined(x, "Sorceress", "Stormweaver", []) for x in (first, last))
        self.assertLess(set(a[0]), set(b[0]))
        self.assertIn("Heavy Frost", [NODES[i]["name"] for i in b[0]])
        self.assertEqual([g["gems"][0] for g in last["skills"]], [{"name": "Spark", "level": 20, "quality": 20}])
        self.assertEqual((sorted(last["items"]), last["config"], last["active"]), (["Flask 1", "Weapon 1"], {"enemyDistance": 20}, ["Flask 1"]))
        was, now = mb.attribute_picks(first["attributes"], a[2], "int"), last["attributes"]
        for k in was:
            self.assertLessEqual(set(was[k]), set(now.get(k, [])), "a pick made in an earlier stage stays")
        self.assertEqual(len(set(now["dex"]) - set(was["dex"])), 1)

    def test_what_a_like_loadout_cannot_do_is_said(self):
        for change, said in (({"like": "Nobody"}, "no loadout before it"), ({"without": {"passives": [4]}}, "doesn't have"), ({"lik": 1}, "has no lik")):
            plan = self.staged()
            plan["loadouts"][1] |= change
            with self.subTest(said), self.assertRaisesRegex(mb.BadPlan, said):
                mb.known_parts(plan)
                mb.full(plan)

    def test_short_words_make_the_same_build_and_one_planner_file(self):
        plan, dev = self.staged(), self.dir / "Staged - dev.xml"
        plan["loadouts"][1]["weapon_set_1"] = ["Pure Energy"]
        plan["in_game"] = {"stages": {"1": "Levels 20-40 (lvl 40)", "60": "Endgame (lvl 90)"}}
        rows, _ = mb.make(plan, dev)
        long = mb.plan_of(dev)
        self.assertTrue(long["loadouts"][1]["weapon_set_1"])
        self.assertEqual(long["loadouts"][1]["active"], ["Flask 1"])
        short = mb.shorten(copy.deepcopy(long))
        self.assertEqual(short["loadouts"][1]["like"], "Levels 20-40 (lvl 40)")
        self.assertLess(len(json.dumps(short)), len(json.dumps(long)))
        again, _ = mb.make(short, self.dir / "again.xml")
        self.assertEqual(again, rows)
        for x, y in zip(long["loadouts"], mb.full(short)["loadouts"]):
            self.assertEqual(mb.joined(x, "Sorceress", "Stormweaver", []), mb.joined(y, "Sorceress", "Stormweaver", []))
        with self.assertRaisesRegex(mb.BadPlan, "resistance"):
            mb.in_game(plan, dev, self.dir)   # this made-up build has no resistances: the planner file is refused, as ingame_build.py does
        self.assertEqual(list(self.dir.glob("*.build")), [])

    def test_choices_of_one_name_and_a_weapons_own_attack(self):
        goddess = next(i for i, n in NODES.items() if isinstance(n, dict) and n.get("name") == "Goddess of Justice" and n.get("isQuestReward"))
        life = next(k for k, v in tree_path.options(NODES[goddess]).items() if "Life" in v)
        self.assertEqual(join("Goddess of Justice: 30% increased Life Recovery from Flasks")[2], {goddess: life})
        self.assertEqual(mb.own_attack({"from": "Weapon 1 Swap attack"}), "Weapon 1 Swap")
        self.assertIsNone(mb.own_attack({"from": "Weapon 1"}))

    def test_charms_the_gear_has_no_slot_for_are_left_out(self):
        plan = copy.deepcopy(mb.EXAMPLE)
        x = plan["loadouts"][0]
        charms = [f"Charm {i}" for i in range(1, 5)]
        x["items"] |= {c: {"base": "Silver Charm"} for c in charms} | {"Belt": {"base": "Utility Belt", "mods": []}}
        x["active"] = charms
        rows, warned = mb.make(plan, self.dir / "charms.xml")
        said, = mb.no_charm_slot(warned)
        self.assertIn("Charm 4", said)
        self.assertEqual(len(rows), len(plan["loadouts"]))
        kept = mb.plan_of(self.dir / "charms.xml")["loadouts"][0]
        self.assertNotIn("Charm 4", kept["items"])
        self.assertNotIn("Charm 4", kept["active"])
        self.assertIn("Charm 1", kept["items"])

    def test_it_never_writes_over_a_file(self):
        plan, out = self.dir / "plan.json", self.dir / "mine.xml"
        plan.write_text(json.dumps(mb.EXAMPLE), encoding="utf-8")
        out.write_text("mine", encoding="utf-8")
        sys.argv = ["make_build.py", str(plan), "-o", str(out)]
        with mock.patch.object(mb.tempfile, "gettempdir", return_value=str(self.dir / "scratch")):
            self.assertEqual(mb.main(), 2)
        self.assertEqual(out.read_text(encoding="utf-8"), "mine")
        with mock.patch.object(mb.tempfile, "gettempdir", return_value=str(self.dir)), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(mb.main(), 0, "a try-out in the temp folder is made again")
        self.assertIn("PathOfBuilding2", out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
