#!/usr/bin/env python3
"""Tests for get_top_player_gear, on a made-up reading in a folder of its own. Run: python harness/tests/test_worn_gear.py"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
GLOVES = {"inv": "Gloves", "r": "Rare", "n": "Cold Grip", "b": "Secured Wraps", "il": 80, "c": True, "ex": ["+2 to Level of all [Projectile] Skills"], "fr": ["40% increased Projectile Speed"]}


def ask(rows: list[dict], *calls: dict) -> list[dict]:
    code = ("import sys, json; sys.path[:0] = [sys.argv[1], sys.argv[1] + '/tools']; from harness import registry; "
            "print(json.dumps([registry.run('get_top_player_gear', c, log=False) for c in json.loads(sys.argv[2])]))")
    with tempfile.TemporaryDirectory() as folder:
        if rows:
            day = Path(folder, "meta", "top-gear", "2026-01-02")
            day.mkdir(parents=True)
            (day / "a.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        done = subprocess.run([sys.executable, "-c", code, str(ROOT), json.dumps(calls)], capture_output=True, text=True, env={**os.environ, "POE2_DATA_DIR": folder})
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


class WornGear(unittest.TestCase):
    def test_a_slot_with_rolls_wearer_and_day(self):
        who = {"kind": "ladder", "place": 1, "cls": "Deadeye", "level": 100, "skill": "Snipe"}
        found, page, nobody = ask([{**who, "items": [GLOVES]}, {**who, "place": 2, "items": [GLOVES]}], {"slot": "gloves"}, {"slot": "gloves", "offset": 1}, {"slot": "gloves", "line": "spirit"})
        one = found["data"]["items"][0]
        self.assertEqual((one["who"], one["day"], one["corrupted"], one["lines"][0]), ("ladder place 1 of its ascendancy", "2026-01-02", True, "40% increased Projectile Speed (fractured)"))
        self.assertIn("+2 to Level of all Projectile Skills", one["lines"])
        self.assertEqual(found["sources"][0]["at"], "2026-01-02")
        self.assertIn("old", " ".join(w["text"] for w in found["warnings"]))
        self.assertEqual((found["data"]["total"], len(page["data"]["items"])), (2, 1))
        self.assertEqual(nobody["status"], "not_found")

    def test_nothing_saved_is_not_nobody(self):
        self.assertEqual(ask([], {"slot": "Gloves"})[0]["status"], "unavailable")


if __name__ == "__main__":
    unittest.main()
