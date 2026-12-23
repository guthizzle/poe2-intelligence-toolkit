#!/usr/bin/env python3
"""Tests for tools/sale_pace.py: few wearers mean small batches, and own sales move the estimate.

  python tools/tests/test_sale_pace.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import sale_pace  # noqa: E402

WORN = {"Rare Helmet": {"tot": 3000, "m": {"Common": 1000, "Middle": 1000, "Rarely": 1000, "Niche": 100}}}
ROWS = [{"kind": "Helmet", "base": b, "sold5": n, "sold1": 5} for b, n in (("Common", 50), ("Middle", 20), ("Rarely", 10))]


def craft(*bases):
    return {"worn": {"kind": "Helmet", "bases": list(bases)}}


class Pace(unittest.TestCase):
    def test_turnover_is_the_lowest_but_one_and_the_median(self):
        self.assertEqual(sale_pace.turnover(WORN, ROWS), (0.02, 0.02))

    def test_a_counted_base_uses_its_own_count(self):
        self.assertEqual(sale_pace.buyers(craft("Common"), WORN, ROWS), (20.0, 50))
        self.assertEqual(sale_pace.buyers(craft("Niche"), WORN, ROWS), (2.0, 2.0))

    def test_a_cheap_craft_counts_the_sales_from_1_to_5(self):
        self.assertEqual(sale_pace.buyers(dict(craft("Common"), **{"from": 1}), WORN, ROWS), (25.0, 55))
        end = sale_pace.after([(0.1, 1.0)], 4, 100, 1.0, 9, 1.0, low=1.0, runs=50)
        self.assertGreater(end["mean"], 0)

    def test_no_wearer_count_means_unknown(self):
        self.assertIsNone(sale_pace.buyers({}, WORN, ROWS))
        self.assertIsNone(sale_pace.buyers(craft("Common"), {}, ROWS))

    def test_own_sales_move_the_rate(self):
        plain = sale_pace.item_rate(4)
        self.assertAlmostEqual(plain, 0.4)
        self.assertGreater(sale_pace.item_rate(4, sold=2, item_days=0.7), plain)
        self.assertLess(sale_pace.item_rate(4, sold=0, item_days=10), plain)
        self.assertEqual(sale_pace.item_rate(1000), sale_pace.FASTEST)
        self.assertEqual(sale_pace.item_rate(0), 0)

    def test_batch_is_held_by_buyers_and_by_the_bank(self):
        self.assertEqual(sale_pace.batch(2, 0.4, 1, 2), 5)
        self.assertEqual(sale_pace.batch(2, 0.4, 5, 2, bank=40), 2)
        self.assertEqual(sale_pace.batch(2, 0, 1, 2), 0)
        self.assertEqual(sale_pace.batch(5000, 0.4, 1, 2), sale_pace.MOST)

    def test_nothing_sold_costs_the_stake(self):
        end = sale_pace.after([(1.0, 100.0)], 4, 10, 0.0, 2, 1.0, runs=50)
        self.assertEqual((end["mean"], end["loss"]), (-4.0, 1.0))
        cheap = sale_pace.after([(1.0, 4.9)], 4, 10, 1.0, 2, 1.0, runs=50)
        self.assertEqual(cheap["mean"], -4.0)


if __name__ == "__main__":
    unittest.main()
