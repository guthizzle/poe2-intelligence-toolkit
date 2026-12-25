#!/usr/bin/env python3
"""Tests for tools/item_value.py and tools/value_model.py on made-up listings. Run: python tools/tests/test_item_value.py"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

import test_listings
from test_listings import row

sys.path[:0] = [str(test_listings.TOOLS), str(Path(test_listings.TOOLS).parent)]
import item_value  # noqa: E402
import listings  # noqa: E402
import price_match  # noqa: E402
import sold  # noqa: E402
import value_model  # noqa: E402
from harness import registry  # noqa: E402

STAFF = test_listings.Nearest.STAFF
MELEE = "+4 to Level of all Melee Skills"


class Value(test_listings.Case):
    staff = test_listings.Nearest.staff

    def sword(self, n, price, level):
        return row(n, base="Greatsword", price=f"{price} divine", stats=f"pdps={600 + n} edps=0 quality=20 corrupted=0",
                   mods=f"{n + 50}% increased Physical Damage | {level} | +{n} to Strength")

    def market(self, *more):
        """Staves without melee levels ask about 10; swords ask 10 without and 80 with them."""
        self.add(*(self.staff(n, 10 + n % 3, "+20 to Dexterity", pdps=700 + 5 * n) for n in range(30)),
                 *(self.sword(n, 10 + n % 3, "+20 to Dexterity") for n in range(40, 60)), *(self.sword(n, 80 + n % 5, MELEE) for n in range(60, 80)), *more)

    def tool(self, *args) -> str:
        path = self.dir / "item.txt"
        path.write_text(STAFF, encoding="utf-8")
        out, old = io.StringIO(), sys.argv
        sys.argv = ["item_value.py", str(path), *args]
        try:
            with contextlib.redirect_stdout(out):
                item_value.main()
        finally:
            sys.argv = old
        return out.getvalue()

    def answer(self, *args) -> dict:
        return json.loads(self.tool("--json", *args))

    def factor(self, v, name) -> dict:
        return next(f for f in v["factors"] if f["name"] == name)

    def test_a_line_seen_only_on_other_items_still_raises_the_price(self):
        self.market()
        v = self.answer()
        self.assertGreater(v["price"]["divine"], 20)
        self.assertLess(v["price"]["divine"], 200)
        self.assertIsNone(self.factor(v, "matches")["estimate"])
        self.assertEqual(v["missing"], [f"no {MELEE} on quarterstaves in the data"])
        self.assertEqual(v["lines"][0]["line"], MELEE)
        self.assertEqual((v["lines"][0]["on_this_kind"], v["lines"][0]["on_other_kinds"]), (0, 20))

    def test_the_table_names_what_is_missing_and_says_once_to_decide(self):
        self.market()
        out = self.tool()
        self.assertIn(f"| Missing | nothing | no {MELEE} on quarterstaves in the data | none | |", out)
        self.assertEqual(out.count(item_value.DECIDE), 1)
        self.assertRegex(out, r"\| Similar items \| \d+ to \d+ div \| 70 saved listings, 30 of this kind \(seen .+\) \| low \| x")

    def test_true_matches_decide_alone(self):
        self.market(*(self.staff(n, 200) for n in range(90, 94)))
        v = self.answer()
        self.assertAlmostEqual(v["price"]["divine"], 200)
        self.assertEqual((v["missing"], self.factor(v, "similar")["used"]), ([], False))
        self.assertLess(self.answer("--hide-matches")["price"]["divine"], 200)

    def test_your_own_number_needs_a_reason_and_moves_the_price(self):
        self.market()
        before = self.answer()
        after = self.answer("--set", "damage=500", "--why", "a listing")
        self.assertGreater(after["price"]["divine"], before["price"]["divine"])
        self.assertEqual(self.factor(after, "damage")["trust"], "yours")
        line = self.answer("--set", "melee skills=x1", "--why", "a sale")
        self.assertLess(line["price"]["divine"], before["price"]["divine"])
        for bad in (["--set", "damage=500"], ["--set", "damage=500", "--why", " "], ["--set", "luck=5", "--why", "x"], ["--set", "damage=lots", "--why", "x"]):
            with self.assertRaises(SystemExit):
                self.tool(*bad)

    def test_what_was_said_stands_beside_the_sale(self):
        self.market()
        for _ in range(2):
            self.tool("--set", "price=150", "--why", "two like it sold")
        [said] = item_value.recorded()
        item, _ = listings.read_item(STAFF)
        sale = {"base": item["base"], "mods": item["mods"], "time": "2099-01-01T00:00Z"}
        self.assertIn("verdict 150 (two like it sold)", sold.told_before(sale, [said]))
        self.assertEqual(sold.told_before({**sale, "time": "2020-01-01T00:00Z"}, [said]), "")

    def test_an_empty_copy_says_so(self):
        v = self.answer()
        self.assertIsNone(self.factor(v, "similar")["estimate"])
        self.assertIn(v["price"] and v["price"]["because"], (None, "craft cost only"))
        self.assertIn("| Missing |", self.tool())

    def test_one_search_of_its_own_kind_is_enough_to_learn_from(self):
        self.add(*(self.staff(n, 10 + n, "+20 to Dexterity", pdps=700 + 5 * n) for n in range(12)))
        v = self.answer()
        self.assertTrue(self.factor(v, "similar")["used"])
        self.assertNotEqual(v["price"]["because"], "craft cost only")

    def test_lines_from_special_sources_are_known(self):
        self.assertIn(value_model.mods.shape("+1 to Level of all Spell Skills"), value_model.special())
        self.assertNotIn(value_model.mods.shape("+20 to Dexterity"), value_model.special())

    def test_agents_get_the_same_answer(self):
        self.market()
        out = registry.run("get_item_value", {"item_text": STAFF}, log=False)
        self.assertEqual(out["status"], "ok", out)
        self.assertAlmostEqual(out["data"]["price"]["divine"], self.answer()["price"]["divine"], places=3)
        self.assertIn(item_value.DECIDE, " ".join(w["text"] for w in out["warnings"]))
        changed = registry.run("get_item_value", {"item_text": STAFF, "changes": ["price=90 because one sold at 90"]}, log=False)
        self.assertEqual(changed["data"]["verdict"], {"divine": 90, "why": "one sold at 90"})
        self.assertEqual(registry.run("get_item_value", {"item_text": STAFF, "changes": ["price=90"]}, log=False)["status"], "invalid")

    def test_the_cap_is_the_second_cheapest_better_item(self):
        found = {"matches": {"estimate": None, "better": [5, 40]}, "similar": {"estimate": 100.0}, "damage": {"estimate": None}, "cost": {"estimate": 9.0}}
        self.assertEqual(item_value.combined(found)[0], 40)
        self.assertEqual(price_match.KEY.pattern[:12], "level of all")


if __name__ == "__main__":
    unittest.main()
