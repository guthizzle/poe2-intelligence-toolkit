#!/usr/bin/env python3
"""Tests for owned.py on made-up gear: copied text, a character's gear, the player's word, things that are gone, and prices of 0."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import obtainable  # noqa: E402
import owned  # noqa: E402

BOOTS = """Item Class: Boots
Rarity: Unique
Seven-League Step
Featherweight Boots
--------
Quality: +20% (augmented)
Evasion Rating: 24 (augmented)
--------
Requires: Level 11, 18 Dex
--------
Item Level: 70
--------
10% increased Stun Threshold (rune)
--------
47(20-50)% increased Movement Speed
--------
Corrupted
"""
RING = """Item Class: Rings
Rarity: Rare
Made Loop
Topaz Ring
--------
Item Level: 80
--------
+28% to Lightning Resistance (implicit)
--------
{ Prefix Modifier "Virile" (Tier: 1) }
+100(90-104) to maximum Life
{ Suffix Modifier "of Haast" (Tier: 1) }
+41(41-45)% to Cold Resistance
"""


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.at = Path(tmp.name)
        env = mock.patch.dict(os.environ, {"POE2_DATA_DIR": tmp.name})
        env.start()
        self.addCleanup(owned.everything.cache_clear)
        self.addCleanup(env.stop)
        owned.everything.cache_clear()

    def saved(self, *texts):
        file = self.at / "list.json"
        file.write_text(json.dumps({"title": "x", "savedAt": "now", "items": [{"at": "1", "text": t} for t in texts]}), encoding="utf-8")
        return owned.add(file)

    def test_a_copied_item_becomes_one_pob_can_read(self):
        row = owned.read(BOOTS)
        self.assertEqual((row["name"], row["base"], row["rarity"]), ("Seven-League Step", "Featherweight Boots", "unique"))
        self.assertEqual(row["pob"], "Rarity: UNIQUE\nSeven-League Step\nFeatherweight Boots\nItem Level: 70\nQuality: 20\nImplicits: 1\n"
                                     "{rune}10% increased Stun Threshold\n47% increased Movement Speed\nCorrupted")
        self.assertEqual(owned.read(RING)["pob"].split("\n")[4:], ["Implicits: 1", "+28% to Lightning Resistance", "+100 to maximum Life", "+41% to Cold Resistance"])

    def test_copied_items_are_kept_once_and_the_rest_is_named(self):
        self.assertIn("2 new, 0 already there, 1 not read", self.saved(BOOTS, RING, "hello"))
        self.assertIn("0 new, 1 already there", self.saved(BOOTS))
        self.assertEqual(len(owned.everything()), 2)
        self.assertEqual(owned.slots("Topaz Ring"), ["Ring 1", "Ring 2"])

    def test_an_owned_unique_costs_nothing_until_it_is_gone(self):
        book = mock.Mock(rows={})
        self.assertIsNone(obtainable.dearest(book, "Seven-League Step"))
        self.saved(BOOTS)
        self.assertEqual(obtainable.dearest(book, "Seven-League Step"), (0.0, "owned"))
        self.assertIsNone(obtainable.dearest(book, "Seven-League Step", "3"), "a copy with another roll is another item")
        owned.gone("seven-league step")
        self.assertIsNone(obtainable.dearest(book, "Seven-League Step"))

    def test_what_a_character_wears_counts_and_a_copy_of_it_is_the_same_item(self):
        (self.at / "characters").mkdir()
        (self.at / "characters/me.xml").write_text("<PathOfBuilding2><Items><Item id='1'>Rarity: UNIQUE\nSeven-League Step\nFeatherweight Boots\nImplicits: 0\n"
                                                   "20% increased Movement Speed</Item></Items></PathOfBuilding2>", encoding="utf-8")
        owned.everything.cache_clear()
        self.assertEqual(owned.says(owned.unique("Seven-League Step")), "owned, worn by me")
        self.saved(BOOTS)
        [x] = owned.everything()
        self.assertEqual((x["mods"][-1], x["worn_by"]), ("47% increased Movement Speed", "me"))

    def test_the_players_word_has_no_rolls_until_the_item_is_copied(self):
        owned.say(["Seven-League Step"], "said so")
        self.assertEqual(owned.says(owned.unique("Seven-League Step")), "owned, rolls unknown")
        self.assertNotIn("pob", owned.unique("Seven-League Step"))
        self.saved(BOOTS)
        self.assertEqual(len(owned.everything()), 1)
        with self.assertRaises(SystemExit):
            owned.say(["No Such Thing"], "")


if __name__ == "__main__":
    unittest.main()
