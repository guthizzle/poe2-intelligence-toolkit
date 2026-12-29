#!/usr/bin/env python3
"""Tests for harness/components/asking.py on a made-up game and market. Run: python harness/tests/test_asking.py"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "tests")]
import small_game  # noqa: E402
from small_game import listing  # noqa: E402
from test_asking_prices import LIFE, NEW, OLD, SPEED, Market  # noqa: E402

from harness import registry  # noqa: E402


class Asking(Market):
    def ask(self, tool: str, **args) -> dict:
        return registry.run(tool, args, log=False)

    def test_each_function_answers_with_its_date_and_says_asks(self):
        import craft
        small_game.listings(self.folder, *(listing(NEW, f"a{n}", f"{n + 1} divine", "Oak Stick", f"{LIFE} | {SPEED}") for n in range(3)))
        craft.save([small_game.craft_run("stick--magic", NEW, [("15% increased Attack Speed", "#% increased attack speed, 12 or more")])])
        for tool, args, key in (("get_asking_prices", {"base": "Oak Stick", "lines": ["Speed1"]}, "asks"), ("get_craft_asking_prices", {"craft": "stick--magic"}, "items"),
                                ("get_modifier_values", {"base": "Oak Stick"}, "rows"), ("get_base_values", {"lines": ["Speed1"]}, "rows"),
                                ("get_tier_values", {"base": "Oak Stick", "line": "Attack Speed"}, "rows")):
            got = self.ask(tool, **args)
            self.assertEqual((got["status"], got["sources"][0]["at"], got["trust"]["confidence"]), ("ok", NEW, "observed"), got)
            self.assertTrue(got["data"][key])
            self.assertIn("never sales", got["warnings"][0]["text"])

    def test_a_search_that_ran_twice(self):
        small_game.listings(self.folder, *(listing(at, i, ask, "Oak Stick", LIFE) for at, i, ask in ((OLD, "a", "1 divine"), (OLD, "b", "2 divine"), (NEW, "b", "2 divine"))))
        got = self.ask("get_listing_turnover", search="s1")
        self.assertEqual((got["status"], got["data"]["rows"][0]["gone"]), ("ok", 1), got)
        self.assertTrue(any("Never call it sold" in w["text"] for w in got["warnings"]))
        self.assertEqual(self.ask("get_own_listing_values")["status"], "not_found")

    def test_nothing_found_and_unknown_names(self):
        self.assertEqual(self.ask("get_asking_prices", base="Oak Stick")["status"], "not_found")
        self.assertIn("Close: Oak Stick", self.ask("get_modifier_values", base="Oak Stic")["error"]["message"])
        self.assertEqual(self.ask("get_craft_asking_prices", craft="nope")["error"]["retry"]["tool"], "get_crafts")


if __name__ == "__main__":
    unittest.main()
