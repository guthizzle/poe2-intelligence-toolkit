#!/usr/bin/env python3
"""When a comparison of two builds or classes is refused (fair_compare.py), with made-up sides: no build is opened.

    python tools/tests/test_fair_compare.py

Stdlib only, no network, no PoB.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fair_compare as fc  # noqa: E402

SIDE = {"name": "Mud", "who": "Witch", "skill": "Comet", "level": 95, "dps": 4e6, "life": 2e4, "boss_s": 9, "average": None, "unspent": 0, "ascended": 8, "jewels": 5, "slots": ["Boots", "Helmet"],
        "supports": 9, "price": 500, "unpriced": [], "tried": 90_000, "searched": ["gear", "tree"], "settings": {"Is the enemy a Boss": "Pinnacle"}, "custom": [], "class": "Witch", "ends": {i: f"Notable {i}" for i in range(10)}, "mana": "", "void": []}


def pair(how: dict = {}, **changes) -> tuple[list[str], list[str], str]:  # noqa: B006
    a, b = dict(SIDE), {**SIDE, "name": "Clay", "who": "Shaman", "class": "Druid", "ends": {i: f"Notable {i}" for i in range(8, 20)}, "dps": 6e6, **changes}
    out, beside = fc.unfair(a, b, **how)
    return out, beside, fc.told(a, b, out, beside)


class Fair(unittest.TestCase):
    def test_two_builds_made_alike_may_be_compared(self):
        out, beside, said = pair()
        self.assertEqual((out, beside), ([], []))
        self.assertIn("A FAIR PAIR: Clay does 1.50 times", said)

    def test_each_thing_only_one_side_had_makes_it_unfair(self):
        for change, word in (({"level": 80}, "level"), ({"unspent": 9}, "points"), ({"ascended": 6}, "ascendancy"), ({"slots": ["Boots"]}, "Helmet"), ({"price": 90}, "div"),
                             ({"unpriced": ["Belt: Mageblood"]}, "Mageblood"), ({"searched": []}, "untuned draft"), ({"tried": 300}, "a draft"), ({"settings": {}}, "enemy"),
                             ({"custom": ["10% more damage"]}, "by hand"), ({"mana": "runs dry at 6 s"}, "runs dry"), ({"void": ["class: no such ring"]}, "no such ring"), ({"engine": "Shaman alone gets half of it back"}, "build on it first")):
            out, _, said = pair(**change)
            self.assertEqual(len(out), 1, change)
            self.assertIn(word, out[0])
            self.assertIn("NOT A FAIR PAIR", said)
            self.assertNotIn("times the damage", said)

    def test_one_class_on_the_other_ones_tree_is_refused(self):
        """The owner, 31 Dec 2026: the second class had been started from the first one's tree and walked across to it."""
        out, _, said = pair(ends={**{i: f"Notable {i}" for i in range(9)}, 30: "Own"})
        self.assertEqual(len(out), 1)
        self.assertIn("two classes with one tree: 9 of the 10", out[0])
        self.assertNotIn("times the damage", said)
        self.assertEqual(pair(ends={i: f"Notable {i}" for i in range(2, 12)})[0], [], "one skill wants much the same on two classes that start side by side")
        self.assertEqual(pair(ends=SIDE["ends"], **{"class": "Witch"})[0], [])
        self.assertIn("last_read.py pack interim", pair()[2])

    def test_what_may_differ_is_said_beside_it(self):
        out, beside, _ = pair(settings={**SIDE["settings"], "Are you on Low Life": "True"}, average=3e6, unpriced=["Charm 1: Mud Charm"], price=510)
        self.assertEqual((out, len(beside)), ([], 2))
        self.assertEqual([len(x) for x in pair(jewels=3)[:2]], [0, 1])
        self.assertIn("jewels: 5 against 3", " ".join(pair(jewels=3, searched=["gear"])[0]))
        self.assertEqual(pair({"budget_off": "a cheap version", "searched": "by hand, before the rename"}, price=20, searched=[])[0], [])


if __name__ == "__main__":
    unittest.main()
