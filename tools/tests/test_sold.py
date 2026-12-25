#!/usr/bin/env python3
"""Tests for tools/sold.py on made-up sales and listings. Run: python tools/tests/test_sold.py"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import unittest

import test_listings
from test_listings import lid

sys.path.insert(0, str(test_listings.TOOLS))
import listings  # noqa: E402
import sold  # noqa: E402

STAFF = test_listings.Nearest.STAFF
MODS = ["150% increased Physical Damage", "Adds 50 to 150 Fire Damage", "+4 to Level of all Melee Skills", "25% increased Attack Speed"]


def sale(n, amount=100, mods=MODS, rarity="rare", currency="divine"):
    return {"item_id": lid(n), "time": f"2026-12-22T17:{n % 60:02}:00+00:00", "price": {"amount": amount, "currency": currency},
            "item": {"name": f"Doom {n}", "baseType": "Dreaming Quarterstaff", "rarity": rarity, "explicitMods": list(mods)}}


class Sold(test_listings.Case):
    listing = test_listings.Nearest.staff

    def tool(self, *args) -> str:
        out, old = io.StringIO(), sys.argv
        sys.argv = ["sold.py", *map(str, args)]
        try:
            with contextlib.redirect_stdout(out):
                sold.main()
        finally:
            sys.argv = old
        return out.getvalue()

    def history(self, *sales) -> str:
        path = self.dir / "history.json"
        path.write_text(json.dumps({"result": sales}), encoding="utf-8")
        return self.tool("add", path)

    def test_the_sales_page_keeps_rares_once_with_their_mods(self):
        self.assertIn("1 sales added", self.history(sale(1), sale(2, rarity="unique")))
        self.assertIn("0 sales added, 1 were already saved", self.history(sale(1)))
        [r] = sold.saved()
        self.assertEqual((r["name"], r["price"], r["mods"]), ("Doom 1", "100 divine", MODS))

    def test_a_copied_item_becomes_the_page_s_sale(self):
        path = self.dir / "item.txt"
        path.write_text(STAFF.replace("Doom Pole", "Doom 1"), encoding="utf-8")
        self.tool("add", path, "--price", "100 divine", "--time", "2026-12-22T17:01Z", "--asked", "120 divine")
        self.history(sale(1))
        [r] = sold.saved()
        self.assertEqual((r["id"], r["asked"]), (lid(1), "120 divine"))

    def test_damage_is_worked_out_from_the_base(self):
        got = sold.worked_out("Dreaming Quarterstaff", MODS)
        self.assertAlmostEqual(got["pdps"], 114 * 1.2 * 2.5 * 1.25 / 0.714, places=1)
        self.assertAlmostEqual(got["edps"], 100 * 1.25 / 0.714, places=1)

    def test_a_sold_item_is_no_evidence_for_its_own_price(self):
        self.history(sale(1))
        self.add(self.listing(1, 900))
        self.assertEqual(listings.history(), [])

    def test_value_says_what_sales_went_at(self):
        self.add(*(self.listing(n, 200) for n in range(20, 25)))
        path = self.dir / "item.txt"
        path.write_text(STAFF, encoding="utf-8")
        self.assertIn("Too few saved sales", self.run_tool("value", "--item", path))
        self.history(*(sale(n, 100, [f"{n + 150}% increased Physical Damage", *MODS[1:]]) for n in range(1, 11)))
        out = self.run_tool("value", "--item", path)
        self.assertIn("ESTIMATE 200.00 div", out)
        self.assertIn("10 sales of quarterstaves went at 50% of such an estimate", out)
        self.assertIn("here 100.00 to 100.00 div", out)
        self.assertIn("quarterstaves: 10 sold at 50% to 50%", self.tool("show"))


if __name__ == "__main__":
    unittest.main()
