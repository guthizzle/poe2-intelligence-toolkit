#!/usr/bin/env python3
"""Tests which refunds between levelling stages pass (levelling_tree.py), and what a respec cuts off (build_order_check.py)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build_order_check  # noqa: E402
import levelling_tree as lt  # noqa: E402

NAMES = {1: "Blackflame Covenant", 2: "Mana", 3: "Life", 4: "Armour"}
STAGES = [("Acts (lvl 40)", {1, 2, 3, 4}), ("Early maps (lvl 70)", {3, 4, 5})]


class Refunds(unittest.TestCase):
    def verdict(self, *respec):
        with mock.patch.object(lt, "node_names", lambda: NAMES):
            return lt.check(STAGES, 0.9, lt.planned(respec))[0]["verdict"]

    def test_only_exactly_the_planned_passives_pass(self):
        self.assertEqual(self.verdict(), "refunds (violation)")
        self.assertEqual(self.verdict("65=blackflame covenant"), "refunds (violation)")
        self.assertEqual(self.verdict("65=Blackflame Covenant,2"), "planned respec")
        self.assertEqual(self.verdict("65"), "planned respec")

    def test_what_a_respec_gives_back_is_the_same_for_every_tool(self):
        nodes = {1: {"name": "Big"}, 2: {"name": "Small"}, 3: {"name": "Small"}}
        self.assertEqual(lt.given_back([20, 60, 90], lt.planned(["50=big,3", "61"]), nodes), ({1: {1, 3}}, {2}))
        for words, why in ((["10=Big"], "no stage"), (["99=Big"], "no stage"), (["50=Small"], "give the id"), (["50=Nope"], "no passive")):
            with self.assertRaisesRegex(lt.BadRespec, why):
                lt.given_back([20, 60, 90], lt.planned(words), nodes)

    def test_a_respec_outside_the_stages_or_badly_said_is_refused(self):
        for wrong in ("85", "65=", "soon", "=1"):
            with self.subTest(wrong), self.assertRaises(lt.BadRespec):
                self.verdict(wrong)


class CutOff(unittest.TestCase):
    def test_a_passive_whose_way_ends_is_named(self):
        nodes = {1: {"stringId": "start", "classesStart": ["Witch"], "connections": [{"id": 2}]},
                 2: {"stringId": "a", "name": "A", "connections": [{"id": 3}]}, 3: {"stringId": "b", "name": "B"}}
        with mock.patch.object(build_order_check.tp, "load_tree", lambda: nodes):
            for ends, want in ((64, [(65, "B", "b")]), (100, [])):
                build = {"passives": [{"id": "a", "level_interval": [2, ends]}, {"id": "b", "level_interval": [3, 100]}]}
                self.assertEqual(build_order_check.cut_off(build, "Witch"), want)

    def test_a_small_passive_the_planner_never_leads_anywhere_is_named(self):
        """start - a - B (notable), and a side branch a - c - d that nothing finishes."""
        links = {1: [2], 2: [3, 4], 4: [5]}
        nodes = {i: {"stringId": s, "name": s.upper(), "isNotable": s == "b", **({"classesStart": ["Witch"]} if i == 1 else {}), "connections": [{"id": j} for j in links.get(i, [])]}
                 for i, s in enumerate(("start", "a", "b", "c", "d"), 1)}
        with mock.patch.object(build_order_check.tp, "load_tree", lambda: nodes):
            build = {"passives": [{"id": s, "level_interval": [lo, 100]} for s, lo in (("a", 2), ("b", 3))]}
            self.assertEqual(build_order_check.astray(build, "Witch"), [], "on the way to B at level 2")
            build["passives"] += [{"id": s, "level_interval": [lo, 100]} for s, lo in (("c", 5), ("d", 4))]
            self.assertEqual(build_order_check.astray(build, "Witch"), [(5, ["C (4)", "D (5)"], ["c", "d"])])

    def test_another_kind_of_file_is_named_as_such(self):
        with mock.patch.object(sys, "argv", ["x", str(Path(build_order_check.__file__))]), self.assertRaises(SystemExit) as stop:
            build_order_check.main()
        self.assertIn("build_check.py", str(stop.exception))


if __name__ == "__main__":
    unittest.main()
