#!/usr/bin/env python3
"""The route finder's data: which items a rune fits.

    python tools/tests/test_craft_sim.py

Stdlib only, no network. The rules themselves are tested in projects/craft-planner/tests/test_sim.js.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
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

    def test_old_material_prices_are_read_again_before_a_craft_is_worked_out(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertEqual(craft_sim.fresh(folder), "", "a copy without the craft data")
            (folder / "sticks.json").write_text(json.dumps({"essences": {"Essence of Oak": []}, "runes": {}}), encoding="utf-8")

            def saved(hours: float) -> dict:
                at = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%MZ")
                (folder / "index.json").write_text(json.dumps({"bases": [{"pool": "sticks"}], "prices": {"at": at, "div": {"Chaos Orb": 0.1, "Rare Omen": 5}}}), encoding="utf-8")
                return {"at": at, "div": {"Chaos Orb": 0.1, "Rare Omen": 5}}
            read = lambda: json.loads((folder / "index.json").read_text(encoding="utf-8"))["prices"]  # noqa: E731
            with mock.patch.object(craft_sim, "costs", side_effect=lambda names: {"at": "2099-01-01T00:00Z", "div": {"Chaos Orb": 0.2} if "Essence of Oak" in names else {}}):
                was = saved(1)
                self.assertEqual((craft_sim.fresh(folder), read()), ("", was))
                saved(9)
                self.assertIn("again", craft_sim.fresh(folder))
                self.assertEqual(read(), {"at": "2099-01-01T00:00Z", "div": {"Chaos Orb": 0.2, "Rare Omen": 5}}, "what nobody sold lately keeps its last price")
            with mock.patch.object(craft_sim, "costs", return_value={"at": "", "div": {}}):
                was = saved(9)
                self.assertIn("WARNING", craft_sim.fresh(folder))
                self.assertEqual(read(), was)


@unittest.skipUnless((craft_sim.ROOT / "data/item-mods/pools/jewels-emerald.md").exists() and craft_sim.modlib.MODS.exists(), "no game tables here")
class Liquids(unittest.TestCase):
    def test_a_jewel_gets_the_line_of_its_colour_and_both_sides_where_there_are_two(self) -> None:
        file = craft_sim.pool_file("jewels-emerald", "Jewel", "Jewels", {m["id"]: m for m in craft_sim.db.rows(craft_sim.modlib.MODS)}, [])
        lines = lambda liquid: [(file["mods"][i]["text"], file["mods"][i]["side"]) for i in file["essences"][liquid]]  # noqa: E731
        self.assertEqual(lines("Liquid Paranoia"), [("(2-4)% increased Attack Speed", "suffix")])
        self.assertEqual(lines("Potent Liquid Ferocity"), [("(40-60)% increased Effect of Suffixes", "prefix"), ("(40-60)% increased Effect of Prefixes", "suffix")])


if __name__ == "__main__":
    unittest.main()
