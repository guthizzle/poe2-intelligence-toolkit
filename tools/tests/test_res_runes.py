#!/usr/bin/env python3
"""Tests of tools/res_runes.py on a pretend PoB that adds up the resistances an item's text gives: which runes the caps need, and what frees the others.

    python tools/tests/test_res_runes.py
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import res_runes as rr  # noqa: E402
import review_checks as rc  # noqa: E402

BASE = {"dps": 1e6, "ehp": 20000.0, "move": 1.3, "rarity": 100, "spirit_unreserved": 0, "chaos_res": 50, "mana_regen": 50, "mana": 1000, "mana_leech": 0, "mana_cost_ps": 0, "life_regen": 0, "life_leech": 0, "life_cost_ps": 0,
        **{a: 100 for a in ("str", "dex", "int")}, **{f"req_{a}": 50 for a in ("str", "dex", "int")}}
BOOTS = "Rarity: RARE\nMud Foot\nRough Greaves\nItem Level: 82\nSockets: S\nRune: {rune}\nImplicits: 1\n{{enchant}}{{rune}}x\n{lines}"


class FakePob:
    """Fire resistance is `bare` and what the texts give; an Iron Rune adds a tenth of effective life, a life rune half of that."""

    def __init__(self, bare: int, items: dict[str, str]):
        self.bare, self.items = bare, items

    def numbers(self, items):
        text = "\n".join(items.values())
        fire = sum(int(n) for n in re.findall(r"\+(\d+)% to Fire", text)) + 22 * text.count("Perfect Desert Rune")
        speed = 1.1 if "Attack Speed" in text else 1
        return {**BASE, "fire_res": self.bare + fire, "cold_res": 75, "lightning_res": 75, "dps": BASE["dps"] * speed, "ehp": BASE["ehp"] * (1 + 0.1 * text.count("Iron Rune") + 0.05 * text.count("Body Rune"))}

    def swap_all(self, changes):
        return [self.numbers({**self.items, **{i["slot"]: i["raw"] for i in c["items"]}}) for c in changes]

    def socket_item(self, raw, runes):
        return {"raw": re.sub(r"Rune: .+", f"Rune: {runes[0]}", raw), "lines": ["x"]}


class Runes(unittest.TestCase):
    def found(self, bare, lines):
        items = {"Boots": BOOTS.format(rune="Perfect Desert Rune", lines=lines)}
        pob = FakePob(bare, items)
        return rr.free(pob, items, pob.numbers(items), 97)

    def test_which_runes_are_for_resistance(self):
        for name in ("Perfect Desert Rune", "Soul Core of Tacati", "Soul Core of Citaqualotl", "Rune of the Prism"):
            self.assertIn(name, rr.given())
        for name in ("Perfect Iron Rune", "Soul Core of Puhuarte", "Perfect Mind Rune"):
            self.assertNotIn(name, rr.given(), "above the cap, or no resistance")
        m = {"fire_res": 60, "cold_res": 75, "lightning_res": 75, "chaos_res": 50}
        self.assertTrue(rr.needed("Perfect Desert Rune", m))
        self.assertFalse(rr.needed("Perfect Glacial Rune", m))
        self.assertTrue(rr.needed("Perfect Iron Rune", m), "the rule is only about resistance")

    def test_only_the_last_stages_are_min_maxed(self):
        for name, level, is_it in (("Full juice (lvl 95)", 95, True), ("Super investment (lvl 98)", 98, True), ("Tiers 11-15 (lvl 90)", 90, False), ("Levels 60-80 (lvl 80)", 80, False), ("Full juice, budget (lvl 95)", 95, False)):
            self.assertEqual(rr.minmaxed(name, level), is_it, name)

    def test_a_rune_above_the_cap_just_goes(self):
        (f,) = self.found(60, "+40% to Fire Resistance")
        self.assertEqual((f.instead, f.change), ("Perfect Iron Rune", ""))
        self.assertAlmostEqual(f.ehp, 0.1)
        self.assertIn("the caps hold as it is", rr.told(f))

    def test_the_lowest_tier_that_is_enough_takes_its_place(self):
        (f,) = self.found(40, "+15% to Fire Resistance")        # 77 with the rune: 20 more are missing without it
        self.assertEqual(f.instead, "Perfect Iron Rune")
        new = int(re.search(r"> \+(\d+)% to Fire", f.change)[1])
        self.assertTrue(35 <= new < 41, f.change)

    def test_without_any_way_it_stays_and_says_so(self):
        (f,) = self.found(20, "{fractured}+33% to Fire Resistance")
        self.assertEqual(f.instead, "")
        self.assertIn("has to stay", rr.told(f))

    def test_the_check_names_them_on_the_best_gear_only(self):
        items = {"Boots": BOOTS.format(rune="Perfect Desert Rune", lines="+40% to Fire Resistance")}
        pob, said = FakePob(60, items), []
        out = SimpleNamespace(add=lambda *a: said.append(a[:4]))
        rc.runes_for_caps(pob, "Tiers 11-15 (lvl 90)", items, pob.numbers(items), 90, out)
        self.assertEqual(said, [])
        rc.runes_for_caps(pob, "Full juice (lvl 97)", items, pob.numbers(items), 97, out)
        self.assertEqual(said[0][:2], ("res-runes", "warn"))
        self.assertIn("Boots: Perfect Desert Rune > Perfect Iron Rune", said[0][3])
        self.assertIn("res-runes", rc.STANDING)


if __name__ == "__main__":
    unittest.main()
