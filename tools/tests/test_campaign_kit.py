#!/usr/bin/env python3
"""Tests campaign_kit.py with made-up items: places on both grids, acts, what is carried, and the faults it stops at.

  python tools/tests/test_campaign_kit.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import campaign_kit as K  # noqa: E402


class Known:
    bases = {n: {"name": n, "requirements": {"level": lvl}, "size": size} for n, lvl, size in
             (("Staff", 5, [2, 4]), ("Hood", 16, [2, 2]), ("High Hood", 38, [2, 2]), ("Coat", 1, [2, 3]), ("Ring", 1, [1, 1]))}
    uniques = {"Torch": {"base_type": "Staff", "level": 11, "implicit": [], "explicit": ["Burns"], "flavour": "Hot"}, "Grief": {"base_type": "Hood", "level": 16, "implicit": [], "explicit": []}}
    gems = {"Burn": {"kind": "support", "colour": "red"}, "Blast": {"kind": "active", "colour": "red"}}

    def gem_text(self, name):
        return [name]


STACKS = {"Orb": [20, "Changes it"]}
STAGES = [{"act": 1, "level": 14}, {"act": 2, "level": 28}]


def item(i, slot, level, base="Ring", **more):
    return {"id": i, "name": i, "base": base, "slot": slot, "level": level, **more}


def plan(**kit):
    return K.plan({"stages": STAGES, **kit}, Known(), STACKS)


class Layout(unittest.TestCase):
    def overlap(self, things, place, size):
        seen = set()
        for t in things:
            x, y = place(t)
            for a in range(x, x + t["w"]):
                for b in range(y, y + t["h"]):
                    self.assertTrue(a < size[0] and b < size[1])
                    self.assertNotIn((t.get("tab"), a, b), seen)
                    seen.add((t.get("tab"), a, b))

    def test_everything_has_its_own_squares(self):
        run = plan(items=[item("Torch", "Weapon 1", 11, "Staff", unique=True), item("coat", "Body Armour", 1, "Coat"), item("ring", "Ring 1", 3), item("hood", "Helmet", 16, "Hood")],
                   gems=[{"name": "Burn", "kind": "support", "level": 16, "in_skill": "Blast"}, {"name": "Blast", "kind": "skill", "level": 1}], currency=[{"name": "Orb", "qty": 45}])
        self.assertEqual(run["tabs"], ["Campaign"])
        self.overlap(run["things"], lambda t: t["at"], K.STASH)
        self.assertEqual([t["name"] for t in run["things"] if t["kind"] == "gear"], ["coat", "ring", "Torch", "hood"])
        self.assertEqual([t["qty"] for t in run["things"] if t["kind"] == "currency"], [20, 20, 5])
        self.assertEqual([t["name"] for t in run["things"] if t.get("skill")], ["Blast", "Burn"])
        self.assertEqual({t["at"][1] for t in run["things"] if t["kind"] == "currency"}, {11})

    def test_a_second_tab_when_one_is_too_small(self):
        slots = [s for s in K.SLOTS if s != "Jewel"]
        run = plan(items=[item(f"{s} {n}", s, lvl, "Staff", **({"out_level": 20} if n == 0 else {})) for n, lvl in ((0, 5), (1, 20)) for s in slots[:6]],
                   gems=[{"name": "Burn", "kind": "support", "level": 28, "in_skill": f"s{n}", "qty": 5} for n in range(1)] + [{"name": "Blast", "kind": "skill", "level": 1, "in_skill": f"k{n}"} for n in range(12)])
        self.assertEqual(run["tabs"], ["Gear", "Gems"])
        self.overlap(run["things"], lambda t: t["at"], K.STASH)

    def test_what_is_carried(self):
        run = plan(items=[item("old", "Helmet", 1, "Hood", out_level=16) | {"level": 16, "out_level": 20}, item("new", "Helmet", 20, "Hood", replaces="old"), item("ring", "Ring 1", 14)])
        old, new, ring = (next(t for t in run["things"] if t["id"] == i) for i in ("old", "new", "ring"))
        self.assertEqual((ring["act"], old["act"], new["act"]), (1, 2, 2))
        self.assertEqual(ring["bag"], {1: [11, 0]})
        self.assertNotEqual(old["bag"][2], new["bag"][2])   # both are carried at the act's start
        self.assertEqual(old["off"][2], new["bag"][2])
        self.assertEqual(run["acts"][1]["room"], 60 - 8)

    def test_faults(self):
        for fault, kit in {"needs 38": {"items": [item("Grief", "Helmet", 16, "High Hood", unique=True)]}, "needs 11": {"items": [item("Torch", "Weapon 1", 8, "Staff", unique=True)]},
                           "no unique is called Nope": {"items": [item("Nope", "Ring 1", 1, unique=True)]}, "no gem is called": {"gems": [{"name": "Nope", "kind": "support", "level": 1}]},
                           "no currency": {"currency": [{"name": "Nope", "qty": 1}]}, "is no slot": {"items": [item("a", "Hat", 1)]}, "no item's id": {"items": [item("a", "Ring 1", 1, replaces="b")]},
                           "still on at level 9": {"items": [item("a", "Ring 1", 1), item("b", "Ring 1", 9)]}}.items():
            with self.subTest(fault), self.assertRaisesRegex(SystemExit, fault):
                plan(**kit)

    def test_amount_not_decided(self):
        self.assertEqual([t["qty"] for t in plan(currency=[{"name": "Orb", "qty": None}])["things"]], [None])


if __name__ == "__main__":
    unittest.main()
