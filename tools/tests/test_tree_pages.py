#!/usr/bin/env python3
"""Tests for the passive tree comparison and ladder tree pages on made-up trees: no empty rows, choices shown.

  python tools/tests/test_tree_pages.py
"""
import contextlib
import csv
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ladder_tree_build  # noqa: E402
import tree_diff  # noqa: E402


def node(name, *stats, options=None, links=(), **flags):
    return {"name": name, "stats": dict(enumerate(stats, 1)), "connections": {i: {"id": x} for i, x in enumerate(links, 1)},
            "options": {i: {"name": n, "stats": {1: s}} for i, (n, s) in enumerate(options or [], 1)}, **flags}


OLD = {1: node("Kept", "+1 Life"), 2: node("Gone", "+2 Life"), 3: node("Pick", options=[("Left", "+3 Life")]), 4: node("Moved", "+4 Life", links=[1])}
NEW = {1: node("Kept", "+1 Life"), 3: node("Pick", options=[("Left", "+5 Life")]), 4: node("Moved", "+4 Life", links=[3]),
       5: node("Skull", "+30 to Spirit", isQuestReward=True), 6: node("Says nothing"), 7: node(""),
       8: node("New Class", ascendancyName="New Class", isAscendancyStart=True), 9: node("Totem", "Can be Overgrown\nnSkills used have:"),
       10: node("Picture", isOnlyImage=True)}


class Comparison(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        with mock.patch.object(tree_diff, "ROOT", Path(folder.name)), mock.patch.object(tree_diff, "load", {"a": OLD, "b": NEW}.get), \
                mock.patch.object(tree_diff.datasets, "stamp"), mock.patch.object(sys, "argv", ["tree_diff.py", "a", "b"]), \
                contextlib.redirect_stdout(io.StringIO()):
            tree_diff.main()
        with open(Path(folder.name) / "data/passive-tree-diff-a-to-b/changes.csv", encoding="utf-8", newline="") as f:
            self.rows = {int(r["id"]): r for r in csv.DictReader(f)}

    def test_each_kind_of_change(self):
        self.assertEqual({i: r["change"] for i, r in self.rows.items()}, {2: "removed", 3: "changed", 4: "relinked", 5: "new", 8: "new", 9: "new"})

    def test_nodes_that_say_nothing_are_left_out(self):
        for i in (6, 7, 10):
            self.assertNotIn(i, self.rows)

    def test_choices_are_shown(self):
        self.assertEqual((self.rows[3]["stats_old"], self.rows[3]["stats_new"]), ("Choice Left: +3 Life", "Choice Left: +5 Life"))

    def test_quest_rewards_are_named_as_such(self):
        self.assertEqual(self.rows[5]["kind"], "quest reward")

    def test_a_broken_line_break_is_repaired(self):
        self.assertEqual(self.rows[9]["stats_new"], "Can be Overgrown | Skills used have:")


class LadderPages(unittest.TestCase):
    def test_quest_rewards_are_not_drawn_on_the_tree(self):
        place = {"group": 1, "orbit": 0, "orbitIndex": 0}
        tree = {"constants": {"orbitRadii": {1: 0}, "skillsPerOrbit": {1: 1}, "orbitAnglesByOrbit": {}}, "groups": {1: {"x": 5, "y": 6}},
                "nodes": {1: node("On the tree") | place, 2: node("Skull", isQuestReward=True) | place}}
        self.assertEqual(ladder_tree_build.positions(tree), {1: (5.0, 6.0)})


if __name__ == "__main__":
    unittest.main()
