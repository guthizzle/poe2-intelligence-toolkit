#!/usr/bin/env python3
"""tree_art.py without the game's art: the arcs between passives, their kinds, and the texts.

    python tools/tests/test_tree_art.py
"""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tree_art as t  # noqa: E402

K = {"orbitRadii": [0, 82, 164]}


def curve(a, b, orbit, one=(1, 1), two=(1, 1), groups=({"x": 0, "y": 0},)):
    """a, b: places. one, two: each passive's (group, orbit)."""
    n, m = ({"group": g, "orbit": o} for g, o in (one, two))
    return t._curve([0, *a], [1, *b], n, m, orbit, K, list(groups), {})


class Curves(unittest.TestCase):
    def ends(self, c):
        x, y, r, start, turn = c
        return [(round(x + r * math.cos(v)), round(y + r * math.sin(v))) for v in (start, start + turn)]

    def test_neighbours_on_one_circle_follow_it(self):
        c = curve((82, 0), (0, 82), 0)
        self.assertEqual(c[:3], [0, 0, 82])
        self.assertEqual(self.ends(c), [(82, 0), (0, 82)])
        self.assertAlmostEqual(abs(c[4]), math.pi / 2, places=3)

    def test_the_arc_goes_the_short_way_over_the_seam(self):
        a = [(82 * math.cos(v), 82 * math.sin(v)) for v in (math.pi - .3, -math.pi + .3)]
        self.assertAlmostEqual(abs(curve(*a, 0)[4]), .6, places=3)

    def test_a_named_circle_bends_to_either_side(self):
        left, right = (curve((0, 0), (100, 0), o, two=(2, 0)) for o in (2, -2))
        self.assertEqual(self.ends(left), [(0, 0), (100, 0)])
        self.assertEqual(self.ends(right), [(0, 0), (100, 0)])
        self.assertEqual(left[1], -right[1])

    def test_straight_when_too_far_or_unrelated(self):
        self.assertEqual(curve((0, 0), (900, 0), 1), [])
        self.assertEqual(curve((0, 0), (100, 0), 0, two=(2, 1)), [])
        self.assertEqual(curve((5, 5), (5, 5), 1), [])


class Words(unittest.TestCase):
    def test_markup_goes(self):
        self.assertEqual(t.text("[Critical|Critical Hit] Chance for [Spell]"), "Critical Hit Chance for Spell")

    def test_kinds(self):
        self.assertEqual(t.kind_of({"isNotable": True, "isKeystone": True}), t.KEYSTONE)
        self.assertEqual(t.kind_of({"isNotable": True}), t.NOTABLE)
        self.assertEqual(t.kind_of({}), t.SMALL)

    def test_file_names(self):
        self.assertEqual(t.slug("Smith of Kitava"), "smith-of-kitava")


if __name__ == "__main__":
    unittest.main()
