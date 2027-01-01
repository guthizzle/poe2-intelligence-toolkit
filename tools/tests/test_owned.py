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
import records  # noqa: E402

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
WORN = "Rarity: UNIQUE\nSeven-League Step\nFeatherweight Boots\nItem Level: 70\nImplicits: 1\n{rune}10% increased Stun Threshold\n{range:0.5}(10-30)% increased Movement Speed\nCorrupted"


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.at = Path(tmp.name).resolve() / "mine"      # its database lies in it
        self.at.mkdir()
        env = mock.patch.dict(os.environ, {"POE2_DATA_DIR": str(self.at)})
        env.start()
        records.forget()
        self.addCleanup(records.forget)
        self.addCleanup(owned.everything.cache_clear)
        self.addCleanup(env.stop)
        owned.everything.cache_clear()

    def wears(self, *items, read_at="2026-12-20T10:00:00Z"):
        (self.at / "characters").mkdir(exist_ok=True)
        (self.at / "characters/me.xml").write_text("<PathOfBuilding2><Items>" + "".join(f"<Item>{i}</Item>" for i in items) + "</Items></PathOfBuilding2>", encoding="utf-8")
        (self.at / "characters/me.json").write_text(json.dumps({"name": "me", "class": "Titan", "updated": read_at}), encoding="utf-8")
        owned.wear()

    def table(self, query):
        return records.connect("owned").execute(query).fetchall()

    def saved(self, *texts, at="2026-12-21T10:00:00.000Z"):
        file = self.at / "list.json"
        file.write_text(json.dumps({"title": "Boots to craft", "savedAt": "now", "items": [{"at": at, "text": t} for t in texts]}), encoding="utf-8")
        return owned.add(file)

    def test_a_copied_item_becomes_one_pob_can_read(self):
        row = owned.read(BOOTS)
        self.assertEqual((row["name"], row["base"], row["rarity"]), ("Seven-League Step", "Featherweight Boots", "unique"))
        self.assertEqual(owned.pob(row), "Rarity: UNIQUE\nSeven-League Step\nFeatherweight Boots\nItem Level: 70\nQuality: 20\nLevelReq: 11\nImplicits: 1\n"
                                     "{rune}10% increased Stun Threshold\n47% increased Movement Speed\nCorrupted")
        self.assertEqual(owned.pob(owned.read(RING)).split("\n")[4:], ["Implicits: 1", "+28% to Lightning Resistance", "+100 to maximum Life", "+41% to Cold Resistance"])

    def test_copied_items_are_kept_once_and_the_rest_is_named(self):
        self.assertIn("2 new, 0 already there, 1 not read", self.saved(BOOTS, RING, "hello"))
        self.assertIn("0 new, 1 already there", self.saved(BOOTS))
        self.assertEqual(len(owned.everything()), 2)
        self.assertEqual(owned.slots("Topaz Ring"), ["Ring 1", "Ring 2"])

    def test_a_copy_nobody_wears_comes_before_a_worn_one(self):
        worn, free = ({"name": "Seven-League Step", "rarity": "unique", "mods": [], "worn_by": w} for w in ("me", ""))
        with mock.patch.object(owned, "everything", return_value=[worn, free]):
            self.assertIs(owned.unique("Seven-League Step"), free)

    def test_an_owned_unique_costs_nothing_until_it_is_gone(self):
        book = mock.Mock(rows={})
        self.assertIsNone(obtainable.dearest(book, "Seven-League Step"))
        self.saved(BOOTS)
        self.assertEqual(obtainable.dearest(book, "Seven-League Step"), (0.0, "owned"))
        self.assertIsNone(obtainable.dearest(book, "Seven-League Step", "3"), "a copy with another roll is another item")
        owned.gone("seven-league step")
        self.assertIsNone(obtainable.dearest(book, "Seven-League Step"))

    def test_what_a_character_wears_counts_and_a_copy_of_it_is_the_same_item(self):
        self.wears(WORN)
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

    def test_every_item_and_every_roll_is_a_row(self):
        self.saved(BOOTS, RING)
        self.assertEqual(self.table("select name, base, slot, rarity, item_level, quality, corrupted, count, list, state, source from owned_item order by name"),
                         [("Made Loop", "Topaz Ring", "Ring 1", "rare", 80, None, None, 1, "Boots to craft", "owned", "copied"),
                          ("Seven-League Step", "Featherweight Boots", "Boots", "unique", 70, 20, "yes", 1, "Boots to craft", "owned", "copied")])
        self.assertEqual(self.table("select r.n, r.kind, r.stat, r.value from owned_roll r join owned_item i on i.id = r.item_id where i.name = 'Made Loop' order by n"),
                         [(1, "implicit", "+#% to Lightning Resistance", 28.0), (2, "rolled", "+# to maximum Life", 100.0), (3, "rolled", "+#% to Cold Resistance", 41.0)])
        self.assertEqual(self.table("select copied_text from owned_item where name = 'Made Loop'"), [(RING.strip(),)])

    def test_only_modifiers_become_rolls(self):
        text = "\n".join(["Item Class: Amulets", "Rarity: Rare", "Made Eye", "Azure Amulet", "--------", "Quality (Speed Modifiers): +20% (augmented)", "--------", "Item Level: 9", "--------",
                          "Grants Skill: Level 6 Glow", "--------", "{ Prefix Modifier \"A\" }", "13(10-15)% chance to gain Onslaught when you kill an", "enemy affected by Chill",
                          "{ Suffix Modifier \"B\" }", "-12(-10)% to Fire Resistance", "Zealot's Oath \u2014 Unscalable Value", "--------", "Some said 3 words", "nobody heard."])
        row = owned.read(text)
        self.assertEqual([(r["kind"], r["text"]) for r in row["rolls"]],
                         [("skill", "Grants Skill: Level 6 Glow"), ("rolled", "13% chance to gain Onslaught when you kill an enemy affected by Chill"),
                          ("rolled", "-12% to Fire Resistance"), ("rolled", "Zealot's Oath")])
        self.assertEqual(row["quality"], 20)

    def test_the_players_word_is_the_copied_item_also_on_a_better_base(self):
        owned.say(["Seven-League Step"], "said so")
        self.saved(BOOTS.replace("Featherweight Boots", "Runeforged Featherweight Boots"))
        self.assertEqual([x["source"] for x in owned.everything()], ["copied"])

    def test_changing_an_item_leaves_one_row_and_no_old_rolls(self):
        self.saved(BOOTS)
        owned.gone("Seven-League Step")
        self.assertEqual(self.table("select state, gone_at is not null from owned_item"), [("gone", 1)])
        self.assertEqual(self.table("select count(*) from owned_roll"), [(2,)])
        self.assertEqual(records.lost(), [])

    def test_two_sources_of_one_item_are_told_apart_and_go_together(self):
        self.wears(WORN)
        self.saved(BOOTS)
        self.assertEqual(self.table("select source, state, worn_by, same_as = (select id from owned_item where source = 'copied') from owned_item order by source"),
                         [("copied", "owned", "me", None), ("worn", "same item", "me", 1)])
        owned.gone("Seven-League Step")
        self.assertEqual(owned.everything(), [])

    def test_a_plan_finds_the_very_piece_it_means_rares_too(self):
        self.saved(BOOTS)
        self.saved(RING)
        self.assertEqual(owned.piece("Made Loop", "Topaz Ring", "RARE")["name"], "Made Loop")
        self.assertIsNone(owned.piece("Made Loop", "Ruby Ring", "RARE"), "a rare on another base is another item")
        self.assertIsNone(owned.piece("Made Loop", "Topaz Ring", "MAGIC"))
        self.assertEqual(owned.piece("seven-league step", "", "UNIQUE")["name"], "Seven-League Step")

    def test_the_level_the_game_asks_for_goes_with_the_item(self):
        self.saved(BOOTS)
        self.assertIn("LevelReq: 11", owned.everything()[0]["pob"])

    def test_taken_off_is_not_owned_and_put_on_again_is(self):
        self.wears(WORN)
        self.assertEqual(owned.everything()[0]["mods"], ["10% increased Stun Threshold", "20% increased Movement Speed"])
        self.wears(read_at="2026-12-21T10:00:00Z")
        self.assertEqual(owned.everything(), [])
        self.wears(WORN, read_at="2999-01-01T10:00:00Z")
        self.assertEqual(len(owned.everything()), 1)

    def test_a_mark_from_the_app_counts_until_the_item_is_copied_again(self):
        marks = self.at / "marks.json"
        i = owned.key(BOOTS)
        marks.write_text(json.dumps({"gone": {i: "2026-12-22T10:00:00.000Z"}}), encoding="utf-8")
        self.assertIn("add the list", owned.marks(marks))
        self.saved(BOOTS)
        self.assertEqual(owned.marks(marks), "1 more marked as gone.")
        self.saved(BOOTS)
        self.assertEqual(owned.everything(), [], "the same list read again is older than the mark")
        self.saved(BOOTS, at="2026-12-23T10:00:00.000Z")
        owned.marks(marks)
        self.assertEqual(len(owned.everything()), 1)


if __name__ == "__main__":
    unittest.main()
