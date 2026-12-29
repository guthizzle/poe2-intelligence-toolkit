#!/usr/bin/env python3
"""The route finder's data: which items a rune fits.

    python tools/tests/test_craft_sim.py

Stdlib only, no network. The rules themselves are tested in projects/craft-planner/tests/test_sim.js.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import craft_sim  # noqa: E402


class WithoutTables(unittest.TestCase):
    """What needs no game tables, so it is tested in a fresh copy too."""

    def test_a_rune_fits_only_the_items_it_names(self) -> None:
        self.assertTrue(craft_sim.fits("Martial Weapon", "Bow", "Bow"))
        self.assertFalse(craft_sim.fits("Martial Weapon", "Wand", "Wand"))
        self.assertTrue(craft_sim.fits("Wand or Staff", "Wand", "Wand"))
        self.assertFalse(craft_sim.fits("All Equipment", "Belt", "Belt"))

    def test_every_liquid_line_has_an_id_or_words_with_a_side(self) -> None:
        for liquid, mod, line, side in craft_sim.table("select liquid, modifier_id, line, side from craft_liquid"):
            self.assertTrue(mod or line and side in ("prefix", "suffix"), liquid)


@unittest.skipUnless((craft_sim.ROOT / "data/item-mods/pools/jewels-emerald.md").exists() and craft_sim.modlib.MODS.exists(), "no game tables here")
class Liquids(unittest.TestCase):
    def test_a_jewel_gets_the_line_of_its_colour_and_both_sides_where_there_are_two(self) -> None:
        file = craft_sim.pool_file("jewels-emerald", "Jewel", "Jewels", {m["id"]: m for m in craft_sim.db.rows(craft_sim.modlib.MODS)}, [])
        lines = lambda liquid: [(file["mods"][i]["text"], file["mods"][i]["side"]) for i in file["essences"][liquid]]  # noqa: E731
        self.assertEqual(lines("Liquid Paranoia"), [("(2-4)% increased Attack Speed", "suffix")])
        self.assertEqual(lines("Potent Liquid Ferocity"), [("(40-60)% increased Effect of Suffixes", "prefix"), ("(40-60)% increased Effect of Prefixes", "suffix")])


if __name__ == "__main__":
    unittest.main()
