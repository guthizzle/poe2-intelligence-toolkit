#!/usr/bin/env python3
"""Time-Lost jewels (time_lost.py): how a modifier is multiplied, and which ones a jewel gets. No PoB, no network.

    python tools/tests/test_time_lost.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import time_lost as tl  # noqa: E402

RED, BLUE = "Time-Lost Ruby", "Time-Lost Sapphire"


def mod(i, side="prefix", family="", bases=(RED,)):
    return tl.Mod(i, side, family or i, f"Small Passive Skills in Radius also grant {i}", set(bases))


class Lines(unittest.TestCase):
    def test_a_line_counts_once_for_each_passive(self):
        self.assertEqual(tl.middle("(1-2)% increased Loud Damage", 4), "6% increased Loud Damage")
        self.assertEqual(tl.middle("5% of Mud every 2 seconds", 3), "15% of Mud every 2 seconds", "only the first number is the roll")
        self.assertEqual(tl.ALSO.match("Notable Passive Skills in Radius also grant +1 to Mud").groups(), ("Notable", "+1 to Mud"))
        self.assertEqual(tl.EFFECT.match("20% increased Effect of Small Passive Skills in Radius")[3], "Small")

    def test_two_prefixes_two_suffixes_one_of_a_family(self):
        mods = [mod("a"), mod("b", family="a"), mod("c"), mod("d"), mod("blue", bases=(BLUE,)), mod("s", "suffix"), mod("bad", "suffix")]
        worth = {"a": 3, "b": 2.5, "c": 2, "d": 1, "blue": 9, "s": 1, "bad": 0}
        ids = lambda room, base=RED: [m.id for m in tl.best_mods(mods, worth, base, room)]  # noqa: E731
        self.assertEqual(ids(2), ["a", "c", "s"])
        self.assertEqual(ids(1), ["a", "s"], "a larger radius takes one prefix")
        self.assertEqual(ids(2, BLUE), ["blue"])

    def test_only_what_is_taken_counts(self):
        at = {1: (0, 0), 2: (100, 0), 3: (200, 0), 4: (300, 0), 5: (1100, 0)}
        tree = {"nodes": {1: {"isJewelSocket": True}, 2: {"isNotable": True}, 3: {}, 4: {}, 5: {"isNotable": True}}}
        self.assertEqual(tl.near(tree, at, 1, "small", False, {2, 4, 5}), {"Small": [4], "Notable": [2]})
        self.assertEqual(tl.near(tree, at, 1, "small", True, {2, 4, 5}), {"Small": [4], "Notable": [2, 5]}, "Baryanic Leylines")


if __name__ == "__main__":
    unittest.main()
