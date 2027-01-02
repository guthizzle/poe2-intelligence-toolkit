#!/usr/bin/env python3
"""A held skill whose Ignites Compound (held_burns.py), with made-up numbers in place of Path of Building.

    python tools/tests/test_held_burns.py

Stdlib only, no network, no PoB.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fight_rows  # noqa: E402
import fights  # noqa: E402
import held_burns as hb  # noqa: E402

USE = {"holds_s": 5.0, "least_s": 3.0, "wind_up": 0.0}
ROW = {"id": "WyvernFlameBreathPlayer", "name": "Mud Breath", "main": True, "picked": True, "hits_ps": 10.0, "crit": 50.0, "plain": 0.0, "crit_hit": 0.0, "cooldown": 6.0,
       "ailments": {"ignite": {"plain": 50.0, "crit": 150.0, "on_hit": 100, "on_crit": 100, "seconds": 5.0}}}


class Held(unittest.TestCase):
    def one(self, **how):
        return hb.play(0.0, 100.0, 10.0, 5.0, 6.0, USE, **{"every": 1e9, "takes": 0.6, "seconds": 60.0, **how})

    def test_the_burn_grows_with_every_hit_of_one_use_and_stays_until_it_ends(self):
        """10 hits a second for 5 s: 50 Ignites of 100 each, so 5,000 a second at the end, which burns on while the next use grows."""
        first = self.one(seconds=5.0)["burned"]
        self.assertAlmostEqual(first, 100 * 10 * 5 * 5 / 2, delta=0.03 * first)      # a straight climb
        average = self.one()["burned"] / 60
        self.assertGreater(average, 4300)
        self.assertLess(average, 5000)

    def test_dodges_cut_a_use_short_and_never_before_its_shortest_time(self):
        calm, busy = (sum(self.one(every=e, seed=str(i))["burned"] for i in range(20)) for e in (15, 2))
        self.assertLess(busy, 0.85 * calm)
        self.assertGreater(busy, 0.4 * calm)

    def test_the_fight_ends_with_the_boss(self):
        f = self.one(life=20_000.0)
        self.assertTrue(f["killed"])
        self.assertLess(f["time_s"], 10)

    def test_fights_plays_it_for_the_skill_whose_text_says_so(self):
        r = fights.simulate([ROW], {"plan": {}, "main": "Mud Breath"}, {}, seconds=30, n=20)["cases"]
        self.assertLess(r["low"]["dps"], r["likely"]["dps"])
        self.assertLess(r["likely"]["dps"], r["high"]["dps"])
        self.assertGreater(r["likely"]["dps"], 20 * 100)
        self.assertIsNone(fights.compounding([{**ROW, "id": "MadeUpPlayer"}]))
        self.assertEqual(fight_rows.compounds("WyvernFlameBreathPlayer")["gem"], "flame-breath")


if __name__ == "__main__":
    unittest.main()
