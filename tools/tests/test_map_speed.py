#!/usr/bin/env python3
"""Tests for tools/map_speed.py: the walk, and what it reads from a made-up build. Needs PoB: tools/pob_headless.py setup."""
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

    def test_packs_cost_time_and_more_packs_cost_more(self):
        alone, near, far = ms.speeds({"move": 1.3, "jumps": [("Blink", .5, .3, 5.0)]})
        self.assertLess(near, far)
        self.assertLess(far, alone)


class Reading(unittest.TestCase):
    def test_blink_is_read_from_the_build(self):
        plan = copy.deepcopy(make_build.EXAMPLE)
        plan["loadouts"][0]["skills"].append({"gems": ["Blink"]})
        with tempfile.TemporaryDirectory() as folder, Pob() as pob:
            file = Path(folder) / "blink.xml"
            make_build.make(plan, file)
            base = pob.load(file)["base"]
            found = ms.travel(base, pob.costs(), pob.gem_text()["groups"])
        (name, cooldown, use, metres), = found["jumps"]
        self.assertEqual(name, "Blink")
        self.assertTrue(4 <= metres <= 5.5, metres)
        self.assertTrue(2 <= cooldown <= 4.6, cooldown)
        self.assertTrue(0.3 <= use <= 0.7, use)
        self.assertEqual(found["move"], base["move"])


if __name__ == "__main__":
    unittest.main()
