#!/usr/bin/env python3
"""Tests for ladder_build.py's comparison of two snapshots, on made-up searches.

Run: python -m unittest tools/tests/test_ladder.py
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import ladder_build  # noqa: E402


def search(total, dims, **params):
    return {"params": params, "total": total, "dims": dims}


class Changes(unittest.TestCase):
    def test_shares_not_counts(self):
        old = search(1000, {"class": [["Knight", 100], ["Lich", 50]]})
        new = search(2000, {"class": [["Knight", 300], ["Lich", 100]]})
        self.assertEqual(ladder_build.moved(new, old, "class"), [("Knight", 10.0, 15.0), ("Lich", 5.0, 5.0)])

    def test_a_name_missing_from_a_cut_list_is_unknown_not_zero(self):
        full = [[f"U{i}", 500 - i] for i in range(200)]
        old = search(1000, {"items": full})
        new = search(1000, {"items": full[:-1] + [["New Unique", 400]]})
        self.assertNotIn("New Unique", [k for k, _, _ in ladder_build.moved(new, old, "items")])
        short = search(1000, {"items": full[:50]})
        self.assertIn(("New Unique", 0.0, 40.0), ladder_build.moved(new, short, "items"))

    def test_page(self):
        old = [search(1000, {"class": [["Knight", 100]]}), search(40, {}, **{"class": "Knight", "skills": "Shield Wall"})]
        new = [search(1000, {"class": [["Knight", 150]]}), search(60, {}, **{"class": "Knight", "skills": "Shield Wall"}),
               search(30, {}, **{"class": "Knight", "skills": "Boneshatter"})]
        page = "\n".join(ladder_build.changes_page(new, old, []))
        self.assertIn("| Knight | 10.0% | 15.0% | +5.0 |", page)
        self.assertIn("| Knight: Shield Wall | 40 | 60 | +50% |", page)
        self.assertIn("Knight: Boneshatter (30)", page)


if __name__ == "__main__":
    unittest.main()
