#!/usr/bin/env python3
"""Tests of tree_sets.py on an example build: each weapon set has no more passives of its own than allowed, and PoB takes the written file.

  python tools/pob_headless.py setup && python tools/tests/test_tree_sets.py
"""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import tree_sets  # noqa: E402
from pob_headless import Pob  # noqa: E402

BOW = HERE.parent.parent / "examples" / "lightning-arrow-deadeye.xml"


class Split(unittest.TestCase):
    def test_two_goals_share_a_tree(self):
        with tempfile.TemporaryDirectory() as folder, Pob() as pob:
            out, said = Path(folder) / "split.xml", io.StringIO()
            pob.load(BOW)
            name = pob.loadouts()[0]
            words = ["tree_sets.py", BOW, "--loadout", name, "--set1", "[Lightning Arrow].hit_dps", "--set2", "ehp * area", "--own", 10, "--minutes", 0.25, "--write", out, "--ban1", "passive: Honed Blade", "--keep2", "passive: Honed Blade"]
            with mock.patch.object(sys, "argv", [*map(str, words)]), contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
                self.assertEqual(tree_sets.main(), 0, said.getvalue())
            pob.load(BOW)
            before = pob.view()
            pob.load(out)
            after = pob.view()
        own = [sum(n.get("weapon_set") == k for n in after["nodes"]) for k in (1, 2)]
        self.assertTrue(all(n <= 10 for n in own) and any(own), own)
        self.assertEqual([n["name"] for n in after["nodes"] if n.get("weapon_set") and tree_sets.tp.defensive(n)], [], "defence belongs to both sets")
        self.assertEqual([n.get("weapon_set") for n in after["nodes"] if n["name"] == "Honed Blade"], [2], "banned from set 1 and kept in set 2")
        self.assertLessEqual(after["points"]["used"] - min(own), before["points"]["used"], "a point of a weapon set is spent in both")

    def test_what_a_character_gives_back(self):
        had = ({1, 2, 3}, {1: {10}, 2: {20}})
        self.assertEqual(tree_sets.given_back(had, {1, 2, 3, 4}, {1: {10, 11}, 2: {20}}), set(), "only added")
        self.assertEqual(tree_sets.given_back(had, {1, 2}, {1: {3, 10}, 2: {21}}), {3, 20}, "one moved into a weapon set, one lost")

    def test_it_grows_the_tree_a_character_has(self):
        with tempfile.TemporaryDirectory() as folder, Pob() as pob:
            out, said = Path(folder) / "split.xml", io.StringIO()
            pob.load(BOW)
            name = pob.loadouts()[0]
            before = {n["id"] for n in pob.view()["nodes"] if not n.get("granted")}
            level = pob.view()["context"]["level"]
            words = ["tree_sets.py", BOW, "--loadout", name, "--from", name, "--level", level, "--refund", 100, "--points", pob.view()["points"]["used"] + 3, "--set1", "[Lightning Arrow].hit_dps", "--set2", "ehp * area", "--own", 10, "--minutes", 0.25, "--write", out]
            with mock.patch.object(sys, "argv", [*map(str, words)]), contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
                self.assertEqual(tree_sets.main(), 0, said.getvalue())
            pob.load(out)
            after = {n["id"] for n in pob.view()["nodes"]}
        self.assertIn("Given back from the tree you have: 0 passives", said.getvalue())
        self.assertLess(before, after)

    def test_points_by_level(self):
        self.assertEqual((tree_sets.allowance(90), tree_sets.allowance(1)), (24, 0))


if __name__ == "__main__":
    unittest.main()
