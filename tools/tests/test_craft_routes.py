#!/usr/bin/env python3
"""The craft routes: the magic-item sums, the fracture sum and the refusals, with made-up prices.

    python tools/tests/test_craft_routes.py

Stdlib only, no network.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import craft_plan as cp  # noqa: E402
import craft_routes as cr  # noqa: E402
from own_data import needs  # noqa: E402

PRICES = {"Orb of Transmutation": 1, "Orb of Augmentation": 1, "Orb of Annulment": 1000, "Regal Orb": 1, "Exalted Orb": 1,
          "Orb of Alchemy": 1, "Chaos Orb": 10, "Fracturing Orb": 100}
MELEE, SPIRIT = "+3 to Level of all Melee Skills", "to Spirit >= 43"


def routes(wants=(), tries=60, **changed) -> cr.Routes:
    return cr.Routes("Solar Amulet", 82, MELEE, list(wants), [], {**PRICES, **changed}.get, tries)


class Numbers(unittest.TestCase):
    def test_part_of_a_range(self):
        self.assertEqual(cr.reaches("+(41-50) to Spirit", 46), 0.5)
        self.assertEqual(cr.reaches("+(41-50) to Spirit", 51), 0)
        self.assertEqual(cr.reaches("+3 to Level of all Melee Skills", None), 1)


@needs("client items")
class Routes(unittest.TestCase):
    def test_magic_item_on_new_bases(self):
        """One Transmute, then an Augment only when the first mod is on the other side."""
        r = routes()
        good, side = r.share(r.goal[0], r.side[0], 0)
        other = sum(m["weight"] for m in r.plan.pool("prefix", 0))
        first, p = side / (side + other), good / side
        cost, how = r.magic(5, None)
        self.assertAlmostEqual(cost, (5 + 1 + (1 - first) * 1) / (first * p + (1 - first) * p), delta=cost * 0.001)
        self.assertNotIn("Annul", how)

    def test_annul_only_when_the_base_costs_more(self):
        self.assertIn("Annul", routes(**{"Orb of Annulment": 1}).magic(500, None)[1])
        self.assertIn("buy", routes().magic(5, 10)[1])

    def test_failed_fractures_are_paid_for(self):
        rows = {x["route"]: x for x in routes().all(5, 10, 300)}
        one = 10 + 2 + 100
        self.assertAlmostEqual(rows["fracture"]["cost"], 4 * one)
        self.assertAlmostEqual(rows["bought"]["cost"], 300)
        self.assertAlmostEqual({x["route"]: x for x in routes().all(5, 10, 300, miss=20)}["fracture"]["cost"], 4 * one - 60)

    def test_chaos_finds_the_mod_as_often_as_its_weight_says(self):
        """Between a roll on the mod's side only (the other side is full) and a roll on both."""
        r = routes([SPIRIT], tries=400)
        p, cost, _ = r.chaos(True)
        good, side = r.share(r.goal[1], "prefix", 0)
        both = side + sum(m["weight"] for m in r.plan.pool("suffix", 0))
        self.assertEqual(p, 1)
        self.assertTrue(0.9 * side / good < cost / 10 < 1.1 * both / good, cost / 10)

    def test_the_bank_can_run_out(self):
        row = {"route": "fracture", "cost": 40.0, "parts": (10.0, 0.25, 0.0)}
        self.assertAlmostEqual(cr.broke(row, 40), 0.75 ** 4, delta=0.03)
        self.assertEqual(cr.broke({"route": "chaos", "cost": cr.math.inf}, 40), 1)

    def test_a_jewel_holds_two_of_each(self):
        r = cr.Routes("Emerald", 82, "increased Projectile Damage >= 8", [], [], PRICES.get)
        self.assertEqual(r.plan.most, 2)

    def test_a_patch_can_change_a_weight(self):
        def rate(scale):
            r = cr.Routes("Sapphire Ring", 82, "increased Cast Speed >= 19", [], [], PRICES.get, scale=scale)
            return r.share(r.goal[0], "suffix", 0)[0]
        self.assertGreater(rate(["increased Cast Speed=1.25"]), rate(None) * 1.2)
        with self.assertRaises(cr.cp.Refused):
            rate(["no such mod=2"])

    def test_refusals(self):
        with self.assertRaisesRegex(cp.Refused, "--weapon"):
            routes(["physical DPS >= 500"])
        with self.assertRaisesRegex(cp.Refused, "one side"):
            routes(["to Strength >= 5"]).magic(1, None, 1)


if __name__ == "__main__":
    unittest.main()
