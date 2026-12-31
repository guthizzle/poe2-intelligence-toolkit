#!/usr/bin/env python3
"""The route finder's data: which items a rune fits.

    python tools/tests/test_craft_sim.py

Stdlib only, no network. The rules themselves are tested in projects/craft-planner/tests/test_sim.js.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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

    def test_a_material_nobody_sold_lately_keeps_its_last_price(self) -> None:
        self.addCleanup(craft_sim.material_prices.cache_clear)
        feed = craft_sim.exchange_feed
        with mock.patch.object(craft_sim, "material_names", return_value={"Chaos Orb", "Rare Omen"}):
            craft_sim.material_prices.cache_clear()
            with mock.patch.object(feed, "recent", return_value=(7200, {"Chaos Orb": (0.2, 9, 3)})), \
                    mock.patch.object(feed, "sold_in", return_value={3600: {"Rare Omen": (10.0, 2.0), "Chaos Orb": (9.0, 9.0), "Old Hat": (1.0, 1.0)}}):
                self.assertEqual(craft_sim.material_prices(), {"at": "1970-01-01T02:00Z", "div": {"Chaos Orb": 0.2, "Old Hat": 1.0, "Rare Omen": 5.0, "Divine Orb": 1.0}})
            craft_sim.material_prices.cache_clear()
            for kept, want in (({3600: {"Rare Omen": (10.0, 2.0)}}, {"at": "1970-01-01T02:00Z", "div": {"Rare Omen": 5.0, "Divine Orb": 1.0}}), ({}, {"at": "", "div": {}})):
                craft_sim.material_prices.cache_clear()
                with mock.patch.object(feed, "recent", side_effect=OSError("no net")), mock.patch.object(feed, "sold_in", return_value=kept):
                    self.assertEqual(craft_sim.material_prices(), want)

    def test_what_the_finder_reads_is_written_again_when_a_table_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(craft_sim, "EXPORTS", Path(tmp)), mock.patch.object(craft_sim, "pool", side_effect=lambda n: {"pool": n}), \
                mock.patch.object(craft_sim, "bases", return_value={}), mock.patch.object(craft_sim, "version", return_value="one") as version:
            first = craft_sim.exported("sticks")
            self.assertEqual(json.loads((first / "sticks.json").read_text(encoding="utf-8")), {"pool": "sticks"})
            os.utime(first, (0, 0))
            version.return_value = "two"
            self.assertNotEqual(craft_sim.exported("sticks"), first)
            self.assertFalse(first.exists(), "an old one goes")


@unittest.skipUnless((craft_sim.ROOT / "data/item-mods/pools/jewels-emerald.md").exists() and craft_sim.modlib.MODS.exists(), "no game tables here")
class Liquids(unittest.TestCase):
    def test_a_jewel_gets_the_line_of_its_colour_and_both_sides_where_there_are_two(self) -> None:
        file = craft_sim.pool_file("jewels-emerald", "Jewel", "Jewels", {m["id"]: m for m in craft_sim.db.rows(craft_sim.modlib.MODS)}, [])
        lines = lambda liquid: [(file["mods"][i]["text"], file["mods"][i]["side"]) for i in file["essences"][liquid]]  # noqa: E731
        self.assertEqual(lines("Liquid Paranoia"), [("(2-4)% increased Attack Speed", "suffix")])
        self.assertEqual(lines("Potent Liquid Ferocity"), [("(40-60)% increased Effect of Suffixes", "prefix"), ("(40-60)% increased Effect of Prefixes", "suffix")])


if __name__ == "__main__":
    unittest.main()
