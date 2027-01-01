#!/usr/bin/env python3
"""Tests for set_price.py on a made-up loadout with made-up prices: every part has its line, the owned costs nothing, an unknown stays unknown.

  python tools/tests/test_set_price.py
"""
import contextlib
import sys
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import make_build  # noqa: E402
import set_price  # noqa: E402

RARE = "Rarity: RARE\nTry\nGold Amulet\nImplicits: 1\n{enchant}Allocates Heavy Blade\n+50 to maximum Life\n"
UNIQUE = "Rarity: UNIQUE\nMade Up\nWool Gloves\nRune: Small Rune\nImplicits: 0\n+1 to maximum Life\n"
LOADOUT = {"items": {"Amulet": RARE, "Gloves": UNIQUE, "Weapon 1": RARE}, "jewels": {"7": RARE}, "skills": [{"gems": [{"name": "Main"}, {"name": "Help"}]}]}
NEAR = [{"divine": 9.0, "apart": 0.4, "seen": "2026-12-28T10:00Z", "mods": "F:Adds 1 to 5 Cold Damage {P1} | +5 to Strength {S1}"}, {"divine": 12.0, "apart": 1.4, "seen": "2026-12-30T10:00Z", "mods": ""}]
COSTS = {"rune": 2.0, "anoint": None, "support": 0.5}


class Whole(unittest.TestCase):
    def priced(self, *args, owned=False) -> list[dict]:
        self.asked = []

        def reckon(raw, damage=()):
            self.asked.append((raw, damage))
            return {"divine": 10.0, "low": 5.0, "high": 20.0, "near": NEAR}

        pob = SimpleNamespace(weapon_damage=lambda raw: ["Physical Damage: 1-2"])
        with mock.patch.multiple(set_price.upgrades, reckon=reckon, gem_name=lambda g: g["gems"][0]["name"]), \
                mock.patch.object(set_price.upgrades.Upgrades, "cost", lambda _, s: (COSTS[s.kind], "")), \
                mock.patch.object(set_price.prices, "Book", lambda: None), mock.patch.object(set_price, "Pob", lambda: contextlib.nullcontext(pob)), \
                mock.patch.object(set_price.obtainable, "dearest", lambda book, name, mine, raw: (3.0, "owned, seen in game" if owned and mine else "poe.ninja")):
            return set_price.whole(LOADOUT, *args)

    def test_every_part_is_priced_once(self):
        got = [(r["slot"], r["div"]) for r in self.priced()]
        self.assertEqual(got, [("Amulet", 10), ("Amulet", None), ("Gloves", 3), ("Gloves", 2), ("Weapon 1", 10), ("Weapon 1", None), ("Jewel 7", 10), ("Jewel 7", None), ("Main", 0.5)])
        self.assertNotIn("Allocates", self.asked[0][0], "the anoint has a price of its own")
        self.assertEqual([d for _, d in self.asked], [(), ("Physical Damage: 1-2",), ()], "only a weapon needs its damage worked out")

    def test_a_skill_listed_for_two_parts_of_its_damage_is_one_gem(self):
        twice = {**LOADOUT, "skills": [*LOADOUT["skills"], {**LOADOUT["skills"][0], "stat_set": 2, "count": 18}, {"gems": [{"name": "Main"}, {"name": "Other"}]}]}
        with mock.patch.dict(globals(), LOADOUT=twice):
            self.assertEqual([r["what"] for r in self.priced() if r["slot"] == "Main"], ["Help", "Other"])

    def test_an_owned_unique_costs_nothing_unless_asked(self):
        self.assertEqual([r["div"] for r in self.priced(owned=True) if r["slot"] == "Gloves"], [0, 0])
        self.assertEqual([r["div"] for r in self.priced([], False, owned=True) if r["slot"] == "Gloves"], [3, 2])

    def test_your_own_price_takes_the_place_of_one(self):
        self.assertEqual(self.priced([("amulet: allocates", 4.0)])[1]["div"], 4)
        with self.assertRaises(make_build.BadPlan):
            self.priced([("no such piece", 4.0)])

    def test_a_rare_says_how_alike_and_how_old_what_prices_it_is(self):
        first = self.priced()[0]
        self.assertEqual(first["alike"], "closest listings: 9 div on 2026-12-28 (elemental damage, yours has none), 12 div on 2026-12-30 (another item)")
        self.assertEqual((first["seen"], first["weak"]), ("2026-12-30", True))
        self.assertTrue(set_price.unlike("", [], 5.0)["weak"])
        self.assertFalse(set_price.unlike("", [{**NEAR[0], "mods": ""}], 9.5)["weak"])
        self.assertIn("below all of these", set_price.unlike("", [{**NEAR[0], "mods": ""}], 5.0)["alike"])

    def test_the_age_of_a_price_is_told(self):
        row = {"div": 500.0, "seen": "2026-12-28"}
        self.assertEqual(set_price.old(row, date(2026, 12, 31)), 3)
        self.assertEqual(set_price.old({"div": 1.0}), 0)
        self.assertIn("days ago", set_price.words(row))
        self.assertEqual(set_price.priced((2.0, "2 div (2026-12-28)")), {"div": 2.0, "seen": "2026-12-28"})
        self.assertIn("--price", set_price.words(set_price.priced((None, "unknown"))))

    def test_a_unique_rolled_near_its_best_says_the_saved_price_is_another_copys(self):
        good = "Rarity: UNIQUE\nThe Vertex\nTribal Mask\nImplicits: 0\n{range:1}150% increased Evasion and Energy Shield\n30% increased Critical Hit Chance\n+13% to Chaos Resistance"
        self.assertEqual(set_price.obtainable.near_best(good), (2, 3))


if __name__ == "__main__":
    unittest.main()
