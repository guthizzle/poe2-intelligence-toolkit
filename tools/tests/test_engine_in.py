#!/usr/bin/env python3
"""Tests of engine_in.py, with two builds known to be strong as standing controls (decision 0085): the quick search may lose neither.

  python tools/pob_headless.py setup && python tools/tests/test_engine_in.py
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import engine_in  # noqa: E402


def plan(skill, *more):
    return {"ascendancy": "", "loadouts": [{"skills": [{"gems": [skill]}, *({"gems": [m]} for m in more)], "items": {}, "jewels": {}, "passives": [], "config": {}, "custom": {}}]}


def put(skill, *more):
    new, said = engine_in.put_in(plan(skill, *more), skill)
    return new["loadouts"][0], said


class EngineIn(unittest.TestCase):
    def test_the_grenade_control_keeps_its_engine(self):
        x, said = put("Cluster Grenade")
        small = [g for g in x["skills"] if g.get("stat_set") == 2]
        self.assertEqual([g["count"] for g in small], [18])
        self.assertIn(engine_in.FREE, x["custom"])
        self.assertIn(["Scrap Collector"], [g["gems"] for g in x["skills"]])
        self.assertEqual(len(said), 2)
        self.assertEqual(engine_in.still_open({"loadouts": [x]}, "Cluster Grenade"), [])

    def test_it_can_be_run_twice_and_leaves_the_first_plan_alone(self):
        first = plan("Cluster Grenade", "Scrap Collector")
        once, _ = engine_in.put_in(first, "Cluster Grenade")
        self.assertEqual(first, plan("Cluster Grenade", "Scrap Collector"))
        again, said = engine_in.put_in(once, "Cluster Grenade")
        self.assertEqual((again, said), (once, []))

    def test_the_slam_control_is_neither_raised_nor_stopped(self):
        x, said = put("Sunder")
        self.assertEqual((x["custom"], said, len(x["skills"])), ({}, [], 1))
        self.assertEqual(engine_in.still_open(plan("Sunder"), "Sunder"), [])

    def test_bolts_that_pick_a_target_count_once(self):
        x, said = put("Storm Lance")
        self.assertEqual([g["count"] for g in x["skills"] if g.get("stat_set") == 4], [1])
        self.assertIn("The game says 16", " ".join(said))

    def test_a_grenade_that_drops_too_little_waits_and_says_so(self):
        x, _ = put("Explosive Grenade")
        self.assertEqual(x["custom"], {})
        self.assertIn("Scrap Collector", engine_in.still_open({"loadouts": [x]}, "Explosive Grenade")[0])

    def test_a_skill_that_is_held_has_no_wait_to_break(self):
        self.assertEqual(engine_in.still_open(plan("Flame Breath"), "Flame Breath"), [])


if __name__ == "__main__":
    unittest.main()
