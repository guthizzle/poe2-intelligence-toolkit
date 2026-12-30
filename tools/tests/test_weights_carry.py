#!/usr/bin/env python3
"""Tests of weights_carry.py: which saved results still count after a PoB update or a patch. Needs no PoB.

  python tools/tests/test_weights_carry.py
"""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import find  # noqa: E402
import records  # noqa: E402
import tree_weights as tw  # noqa: E402
import weights_carry as wc  # noqa: E402

GAME = wc.GAME_VERSION
CONTEXT = ["asc:titan", "class:warrior", "dmg:physical", "type:attack", "type:melee"]


def row(key="1", pob="aaa", game=GAME, method="add-node", **more):
    return {"id": "PD-1", "game_version": game, "pob_commit": pob, "change_kind": "passive-cluster", "key": key, "name": f"node {key}", "method": method,
            "context": CONTEXT, "cost": {"points": 1}, "delta": {"dps_pct": 5.0, "ehp_pct": 0.0}, "build": "b.xml", **more}


def link(a, b, old=(), silent=()):
    return {"from": dict(zip(("pob_commit", "game_version"), a)), "to": dict(zip(("pob_commit", "game_version"), b)), "old": set(old), "silent": set(silent)}


@mock.patch.object(wc, "now", return_value="ccc")
class Counts(unittest.TestCase):
    TWO = [link(("aaa", "1.0.0b"), ("bbb", "1.0.0b"), old={"2"}, silent={"3"}), link(("bbb", "1.0.0b"), ("ccc", GAME), old={"4"}, silent={"3"})]

    def w(self, r, links=None):
        return wc.weight(r, GAME, self.TWO if links is None else links)

    def test_today_counts_and_an_uncompared_version_does_not(self, _):
        self.assertEqual(self.w(row(pob="ccc"), []), 1)
        self.assertEqual(self.w(row(), []), 0)
        self.assertEqual(self.w(row(pob="zzz", game="0.5")), 0)

    def test_step_by_step_to_today(self, _):
        old = {"pob": "aaa", "game": "1.0.0b"}
        self.assertEqual([self.w(row(k, **old)) for k in "1234"], [1, 0, 0.25, 0])
        self.assertEqual(self.w(row("2", pob="bbb", game="1.0.0b")), 1, "what was old in an earlier step doesn't touch later results")

    def test_a_path_falls_with_any_passive_on_it(self, _):
        self.assertEqual(self.w(row("1", "aaa", "1.0.0b", "add-path", nodes=["7", "4", "1"])), 0)
        self.assertEqual(self.w(row("1", "aaa", "1.0.0b", "add-path", nodes=["3", "1"])), 1, "silent travel on the way changes nothing")

    def test_a_summed_up_row_goes_by_its_game_version(self, _):
        r = row("1", game="1.0.0b")
        del r["pob_commit"]
        self.assertEqual(self.w(r), 1)
        self.assertEqual(self.w(r | {"game_version": GAME}, []), 1)

    def test_a_link_back_does_not_loop(self, _):
        self.assertEqual(self.w(row(), [link(("aaa", GAME), ("bbb", GAME)), link(("bbb", GAME), ("aaa", GAME))]), 0)

    def test_estimates_and_answers_use_it(self, _):
        rows = [row("1"), row("2"), row("3"), row("*", method="add-node-zero", nodes=["1", "2"]), row("1", pob="ccc")]
        with mock.patch.object(wc, "carried", return_value=[link(("aaa", GAME), ("ccc", GAME), old={"2"}, silent={"3"})]), \
                mock.patch.object(tw, "context_tags", return_value=CONTEXT), mock.patch.object(tw.Tree, "_nodes", {}, create=True):
            got = tw.Estimator({}, rows).node_rows
            self.assertEqual({k: [x[0] for x in v] for k, v in got.items()}, {"1": [1, 1, 1], "3": [0.5]})
            with mock.patch.object(find, "ledger_files", return_value=[Path("x")]), mock.patch.object(find, "jsonl", return_value=[]), \
                    mock.patch.object(records, "rows", side_effect=lambda _, /, name: [r for r in rows if r["name"] == name]):
                self.assertIn("OLD: all", find.node_summary("node 2"))
                self.assertNotIn("OLD", find.node_summary("node 1"))


class Sorting(unittest.TestCase):
    def test_match_silent_and_old(self):
        text = dict.fromkeys("1234567", "same")
        before = [{"1": (10, 0), "2": (10, 0), "3": (0, 0), "4": (0.4, 0), "5": (1, 0), "7": (0, 0)}, {"1": (0, 0), "2": (4, 0)}]
        after = [{"1": (10.9, 0), "2": (10, 0), "3": (0, 0), "4": (0, 0), "5": (1, 0), "7": (0, 5)}, {"1": (0, 0), "2": (0, 0)}]
        now = {k: v for k, v in text.items() if k != "6"} | {"5": "other"}
        got = wc.sort_out(before, after, text, now, set("1234567"))
        self.assertEqual((got["matches"], got["silent"], sorted(got["old"])), (["1", "4"], ["3"], ["2", "5", "6", "7"]))
        self.assertEqual((got["old"]["5"], got["old"]["6"]), ("other text", "gone"))


class Budget(unittest.TestCase):
    def test_the_points_of_a_weapon_set_are_left_out_of_what_the_shared_tree_may_spend(self):
        from types import SimpleNamespace
        most = tw.level_gives(90, 0)
        points = {"set1": 12, "set2": 10, "set3": 0, "extra": 0}
        search = SimpleNamespace(points=most)
        self.assertIn(f"searching with {most - 12}", tw.within(search, 90, points, True))
        self.assertEqual(search.points, most - 12)
        self.assertEqual(tw.within(search, 90, points, True), "")
        search.points = most
        self.assertIn(f"use --points {most - 12}", tw.within(search, 90, points, False))
        self.assertEqual(search.points, most, "nobody asked for a number, so the tree of now only gets the warning")


if __name__ == "__main__":
    unittest.main()
