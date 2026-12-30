#!/usr/bin/env python3
"""Tests for get_crafts, on made-up saved routes in a folder of its own. Run: python harness/tests/test_crafts.py"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def run(craft: str, at: str, **over) -> dict:
    return {"id": f"{craft}@{at}", "craft": craft, "at": at, "name": craft, "base": "Oak Stick", "pool": "sticks", "bank": 300.0, "start": "", "start_rarity": "magic", "item_level": 82, "start_cost": 1.0, "start_most": 6.0,
            "start_listed": 3, "profit": 5.0, "promised": 4.0, "error": 0.5, "typical": 4.0, "loses": 0.1, "spent": 2.0, "spent_bad": 4.0, "sells_day": 9.0, "buyers_pool": "sticks", "proof": "market", "profit_day": 20.0, "priced_at": at[:16] + "Z",
            "places": [{"n": 1, "looks": "a", "role": "sell", "use": None, "met": 1, "worth": 7, "sells": 7}], "omens": [], "lines": [], "leads": [], "basis": [{"what": "odds", "basis": "community", "says": "x", "ref": "craft_weight", "seen": None}]} | over


def ask(rows: list[dict], *calls: dict) -> list[dict]:
    code = ("import sys, json; sys.path[:0] = [sys.argv[1], sys.argv[1] + '/tools']; import craft; rows = json.loads(sys.argv[2]); rows and craft.save(rows); import records; "
            "[records.add('craft-reviews', {'run': r['id'], 'at': r['at'], 'reviewer': f'{p} {n}', 'part': p, 'verdict': 'pass', 'why': 'x'}) for r in rows for p, need in craft.PASSED.items() for n in range(need)]; "
            "from harness import registry; "
            "print(json.dumps([registry.run('get_crafts', c, log=False) for c in json.loads(sys.argv[3])]))")
    with tempfile.TemporaryDirectory() as folder:
        done = subprocess.run([sys.executable, "-c", code, str(ROOT), json.dumps(rows), json.dumps(calls)], capture_output=True, text=True, env={**os.environ, "POE2_DATA_DIR": folder})
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


class Crafts(unittest.TestCase):
    def test_the_list_and_one_craft(self):
        every, poor, one, missing = ask([run("stick--magic", "2099-01-01T00:00:00Z")], {}, {"money": 3}, {"craft": "stick--magic"}, {"craft": "nope"})
        self.assertEqual([c["craft"] for c in every["data"]["crafts"]], ["stick--magic"])
        self.assertIn("unproven", " ".join(w["text"] for w in every["warnings"]))
        self.assertEqual(poor["status"], "not_found")          # bad luck costs more than this money
        self.assertIn("Sell it", " ".join(one["data"]["steps"]))
        self.assertTrue(one["data"]["rests_on"])
        self.assertEqual((missing["status"], missing["error"]["choices"]), ("not_found", ["stick--magic"]))

    def test_what_a_newer_search_did_not_find_again_is_out(self):
        rows = [run("stick--old", "2099-01-01T00:00:00Z", profit=90.0, promised=90.0, profit_day=90.0), run("stick--new", "2099-01-02T00:00:00Z"), run("stick--cheap", "2099-01-01T00:00:00Z", bank=6.0)]
        self.assertEqual({c["craft"] for c in ask(rows, {})[0]["data"]["crafts"]}, {"stick--new", "stick--cheap"})

    def test_a_run_from_before_the_last_pricing_change_is_out(self):
        rows = [run("old--1", "2026-01-01T00:00:00Z", base="A"), run("new--1", "2099-01-01T00:00:00Z", base="B")]
        self.assertEqual([c["craft"] for c in ask(rows, {})[0]["data"]["crafts"]], ["new--1"])

    def test_the_lower_number_ranks_and_a_guess_comes_last(self):
        rows = [run("a--1", "2099-01-01T00:00:00Z", base="A", profit=50.0, promised=1.0, profit_day=50.0), run("b--1", "2099-01-01T00:00:00Z", base="B", profit_day=20.0),
                run("c--1", "2099-01-01T00:00:00Z", base="C", proof="guess", profit_day=500.0), run("d--1", "2099-01-01T00:00:00Z", base="D", promised=-1.0)]
        self.assertEqual([c["craft"] for c in ask(rows, {})[0]["data"]["crafts"]], ["b--1", "a--1", "c--1"])

    def test_nothing_saved(self):
        self.assertEqual(ask([], {})[0]["status"], "not_found")


if __name__ == "__main__":
    unittest.main()
