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

    def test_what_the_class_cannot_take_is_refused(self):
        for wanted in ("No Such Passive", 11861, "Bolstering Implants"):  # 11861 is the Oracle's, the last a Gemling's
            with self.assertRaisesRegex(mb.BadPlan, "can take"):
                join(wanted)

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

    def test_a_choice_with_no_name_is_passed_over(self):
        self.assertEqual(mb.options({"options": {"1": {}, "2": {"name": "Sun Clan Relic", "effectId": 5, "stats": {}}}}), {5: "Sun Clan Relic"})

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
        plan["loadouts"].append({"name": "Endgame (lvl 90)", "like": "Campaign (lvl 40)", "passives": ["Heavy Frost"], "attributes": {"dex": 1},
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
        plan["in_game"] = {"stages": {"1": "Campaign (lvl 40)", "60": "Endgame (lvl 90)"}}
        rows, _ = mb.make(plan, dev)
        long = mb.plan_of(dev)
        self.assertTrue(long["loadouts"][1]["weapon_set_1"])
        self.assertEqual(long["loadouts"][1]["active"], ["Flask 1"])
        short = mb.shorten(copy.deepcopy(long))
        self.assertEqual(short["loadouts"][1]["like"], "Campaign (lvl 40)")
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
        life = next(k for k, v in mb.options(NODES[goddess]).items() if "Life" in v)
        self.assertEqual(join("Goddess of Justice: 30% increased Life Recovery from Flasks")[2], {goddess: life})
        self.assertEqual(mb.own_attack({"from": "Weapon 1 Swap attack"}), "Weapon 1 Swap")
        self.assertIsNone(mb.own_attack({"from": "Weapon 1"}))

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
