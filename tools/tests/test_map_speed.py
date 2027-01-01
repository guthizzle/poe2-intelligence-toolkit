#!/usr/bin/env python3
"""Tests for tools/ms.py: the walk, and what it reads from a made-up build. Needs PoB: tools/pob_headless.py setup."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import make_build  # noqa: E402
import map_speed as ms  # noqa: E402
from pob_headless import Pob  # noqa: E402


class Walk(unittest.TestCase):
    def test_running_alone(self):
        self.assertAlmostEqual(ms.pace(1.5, []), 3.7 * 1.5, places=3)

    def test_the_fastest_known_blink(self):
        self.assertAlmostEqual(ms.pace(1.38, [(.198, .199, 11.0)]), 38, delta=0.3)   # mechanics/blink-speed

    def test_running_fills_the_gaps(self):
        slow = ms.pace(1.3, [(2.0, .3, 5.0)])
        self.assertGreater(slow, 3.7 * 1.3)
        self.assertLess(slow, 5 / 2.09 + 3.7 * 1.3)

    def test_a_dash_that_kills_give_back_and_a_warp_into_the_next_pack(self):
        """Shroud (9 s, but ready again after a kill) and Lightning Warp builds were worked out by hand."""
        once, again = (ms.pace(1.3, [(9.0, 0.5, 4.5, 1, back)], 20, 0.5) for back in (False, True))
        self.assertGreater(again, once)
        # a pack every 20 m: 0.59 s of stop, 0.59 s for 4.5 m, and the other 15.5 m on foot
        self.assertAlmostEqual(again, 20 / (0.59 + 0.59 + 15.5 / (3.7 * 1.3)), delta=0.1)
        self.assertAlmostEqual(ms.pace(1.3, [], 20, 0.0, (20.0, 0.2)), 20 / (0.09 + 0.29), delta=2)   # the first pack is reached on foot
        found = ms.travel({"move": 1.3}, [{"name": "Shroud", "cooldown": 9.0, "cast": 0.5}, {"name": "Lightning Warp", "cooldown": 0, "cast": 0.3}], [])
        self.assertEqual((found["jumps"], found["warp"]), ([("Shroud", 9.0, 0.5, 4.5, 1, True)], 0.3))
        self.assertIn("again after each kill", ms.said(found))

    def test_packs_cost_time_and_more_packs_cost_more(self):
        alone, near, far = ms.speeds({"move": 1.3, "jumps": [("Blink", .5, .3, 5.0)]})
        self.assertLess(near, far)
        self.assertLess(far, alone)

    def test_travel_skills_share_a_cooldown(self):
        blink, dash = ("Blink", .73, .3, 5.1), ("Rending Dash", 1.09, .4, 9.0)
        one = [ms.speeds({"move": 1.4, "jumps": [j]})[0] for j in (blink, dash)]
        self.assertAlmostEqual(ms.speeds({"move": 1.4, "jumps": [blink, dash]})[0], max(one))

    def test_stored_uses_help_after_a_stop(self):
        one, two = ({"move": 1.3, "jumps": [("Blink", 1.5, .3, 5.0, n)]} for n in (1, 2))
        a, b = ms.speeds(one), ms.speeds(two)
        self.assertAlmostEqual(a[0], b[0], delta=0.05)      # in the long run the cooldown decides
        self.assertGreater(ms.pace(1.3, [(1.5, .3, 5.0, 2)], 20, 2), ms.pace(1.3, [(1.5, .3, 5.0)], 20, 2) + 0.05)
        self.assertIn("2 stored", ms.said(two))

    def test_sprinting(self):
        self.assertAlmostEqual(ms.sprint(1.3), 3.7 * 1.8)

    def test_rolling(self):
        self.assertAlmostEqual(ms.roll(1.2, {}), 4.6 * 1.2)
        worn = {"Boots": "30% faster Dodge Roll\n+0.3 metres to Dodge Roll distance", "Amulet": "+1 metre to Dodge Roll distance"}
        self.assertAlmostEqual(ms.roll(1.2, worn), 5.9 * 1.2 * 1.3 ** .5)
        self.assertAlmostEqual(ms.roll(1.2, {"Boots": "(20-30)% faster Dodge Roll"}), ms.roll(1.2, {"Boots": "25% faster Dodge Roll"}))


class Fastest(unittest.TestCase):
    def test_a_search_can_keep_it(self):
        from formula import Formula
        for jumps in ([], [("Rending Dash", 1.09, .4, 9.0, 1)], [("Blink", 2.0, .3, 5.0, 1)], [("Blink", .15, .2, 11.0, 1)]):
            found = {"move": 1.4, "jumps": jumps}
            m = {"move": 1.4, "roll": ms.roll(1.4, {}), "skills": {j[0]: {"cooldown": j[1], "cast": j[2]} for j in jumps}}
            self.assertAlmostEqual(Formula(ms.as_formula(found)).of(m), ms.fastest(found, {})[0], delta=0.05)

    def test_a_build_without_blink_rolls_when_that_is_faster(self):
        plain = {"move": 1.95, "jumps": [], "others": []}
        speed, how = ms.fastest(plain, [])      # as PoB tells of nothing worn
        self.assertAlmostEqual(speed, ms.roll(1.95, {}))
        self.assertIn("rolling", how)

    def test_rolls_between_two_dashes(self):
        dash = {"move": 1.5, "jumps": [("Rending Dash", 3.0, .4, 9.0, 1)], "others": []}
        speed, how = ms.fastest(dash, {})
        self.assertAlmostEqual(speed, (9 + 2.6 * 4.6 * 1.5) / 3.09, delta=0.05)
        self.assertGreater(speed, max(ms.roll(1.5, {}), ms.speeds(dash)[0]))
        self.assertIn("dodge rolling between at 6.9 m/s", how)

    def test_blink_takes_the_roll_away(self):
        slow = {"move": 1.95, "jumps": [("Blink", 8.0, 0.4, 5.0, 1)], "others": []}
        speed, how = ms.fastest(slow, {})
        self.assertAlmostEqual(speed, ms.speeds(slow)[0])
        self.assertIn("Blink", how)


class Reading(unittest.TestCase):
    def test_blink_is_read_from_the_build(self):
        plan = copy.deepcopy(make_build.EXAMPLE)
        plan["loadouts"][0]["skills"].append({"gems": ["Blink"]})
        with tempfile.TemporaryDirectory() as folder, Pob() as pob:
            file = Path(folder) / "blink.xml"
            make_build.make(plan, file)
            base = pob.load(file)["base"]
            found = ms.travel(base, pob.costs(), pob.gem_text()["groups"])
        (name, cooldown, use, metres, stored, _), = found["jumps"]
        self.assertEqual((name, stored), ("Blink", 1))
        self.assertTrue(4 <= metres <= 5.5, metres)
        self.assertTrue(2 <= cooldown <= 4.6, cooldown)
        self.assertTrue(0.3 <= use <= 0.7, use)
        self.assertEqual(found["move"], base["move"])


if __name__ == "__main__":
    unittest.main()
