#!/usr/bin/env python3
"""The keys from saved items to the game's bases and modifiers (tools/item_links.py, tools/records.py), on a made-up game. Run: python tools/tests/test_item_links.py"""
from __future__ import annotations

import sqlite3
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import small_game  # noqa: E402
from test_records import Folder  # noqa: E402

import item_links  # noqa: E402
import records  # noqa: E402

AT = "2026-12-20T10:00Z"


class Words(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.links = item_links.Links(small_game.game())

    def one(self, line: str, base: str = "B/stick", **more) -> item_links.Line:
        return self.links.lines(base, (line,), **more)[0]

    def test_a_base_is_found_under_every_name_an_item_can_have(self):
        for name in ("Oak Stick", "oak stick", "Cruel Oak Stick of Haste", "Old Faithful, Oak Stick"):
            self.assertEqual(self.links.base(name)[0], "B/stick", name)
        self.assertEqual(self.links.base("Old Faithful, Oak Stick")[1], "Old Faithful")

    def test_a_base_nobody_can_tell_stays_open_and_says_why(self):
        self.assertEqual(self.links.base("Twin Belt"), (None, None, "2 bases share this name"))
        self.assertEqual(self.links.base("Oak Stickler")[::2], (None, "no such base in the game's tables"))
        self.assertIn("setup_toolkit", item_links.Links(mock.Mock(execute=lambda q: [])).base("Oak Stick")[2])

    def test_the_number_tells_the_tier_and_a_raised_one_keeps_the_tier_it_was_rolled_with(self):
        self.assertEqual(self.one("+15 to maximum Life {P2}")[8:11], ("Life2", "pool", 1))
        self.assertEqual(self.one("+25 to maximum Life")[8:11], ("Life1", "pool", 1))
        self.assertEqual(self.one("+22 to maximum Life {P2}")[8:11], ("Life2", "pool", 0))    # quality took it past its own tier
        self.assertEqual(self.one("+34 to maximum Life {P1}")[8:11], ("Life1", "pool", 0))
        self.assertIsNone(self.one("+34 to maximum Life").modifier_id)                          # beyond both, and no word on the tier

    def test_no_line_is_put_on_a_near_match(self):
        for line, why in (("+7 to maximum Mana {P1}", "the game has this line, but not on this base"), ("+15 to maximum Lifeforce {P2}", "no such line in the game's tables"),
                          ("7% increased Physical Damage {P1}", "only part of a modifier with more lines")):
            found = self.one(line)
            self.assertEqual((found.modifier_id, found.unlinked), (None, why))

    def test_a_modifier_with_two_lines_needs_both_of_them(self):
        found = self.links.lines("B/stick", ("7% increased Physical Damage {P1}", "+33 to Accuracy Rating {P1}", "12% increased Attack Speed {S1}"))
        self.assertEqual([x.modifier_id for x in found], ["Hybrid1", "Hybrid1", "Speed1"])

    def test_the_ways_past_the_pool(self):
        for line, base, way in (("D:4% increased Bone Size {S1}", "B/stick", "desecrated"), ("C:3% increased Spite", "B/ring", "essence"), ("E:+1 to Level of all Sticks", "B/stick", "corrupted"),
                                ("I:+2 to Tin", "B/ring", "base"), ("R:+5 to Sharpness", "B/stick", "rune")):
            found = self.one(line, base)
            self.assertEqual((found.came_from, found.unlinked, found.modifier_id is None), (way, None, way == "rune"), line)
        self.assertIsNone(self.one("3% increased Spite").modifier_id)              # the essence isn't for sticks
        self.assertIsNone(self.one("+1 to Level of all Sticks").modifier_id)       # only corrupting gives it, and this isn't a corrupted line

    def test_a_uniques_own_lines_are_no_modifiers(self):
        self.assertEqual(self.one("+15 to maximum Life", unique=True).unlinked, "a unique's own line")


class Keys(Folder):
    def setUp(self) -> None:
        super().setUp()
        self.game = small_game.play(self)

    def test_keys_are_real_and_open_ones_are_kept_with_the_reason(self):
        small_game.listings(self.folder, small_game.listing(AT, "a", "3 divine", "Oak Stick", "+15 to maximum Life {P2} | 9% increased Nonsense {S1}"), small_game.listing(AT, "b", "1 divine", "Lost Stick", "+15 to maximum Life {P2}"))
        con = records.connect("listings")
        self.assertEqual(con.execute("select listing_id, base_id, price_amount, price_unit from listing_seen order by 1").fetchall(), [("a", "B/stick", 3, "divine"), ("b", None, 1, "divine")])
        self.assertEqual(con.execute("select line, n, tier, value, modifier_id from listing_mod order by 1, 2").fetchall(), [(1, 1, 2, 15, "Life2"), (1, 2, 1, 9, None), (2, 1, 2, 15, None)])
        self.assertEqual(sorted(con.execute("select line, column_name, text, why from unmatched_word")),
                         [(1, "modifier_id", "9% increased Nonsense", "no such line in the game's tables"), (2, "base_id", "Lost Stick", "no such base in the game's tables"),
                          (2, "modifier_id", "+15 to maximum Life", "the base isn't known")])
        self.assertEqual(con.execute("pragma foreign_key_check").fetchall(), [])
        for change in ("update listing_seen set base_id = 'B/none'", "update listing_mod set modifier_id = 'None1'"):
            with self.assertRaises(sqlite3.IntegrityError):
                con.execute(change)

    def test_new_game_tables_match_saved_rows_again_and_keep_an_id_that_left(self):
        small_game.listings(self.folder, small_game.listing(AT, "a", "3 divine", "Oak Stick", "+15 to maximum Life {P2}"), small_game.listing(AT, "b", "1 divine", "New Stick", "+15 to maximum Life {P2}"))
        read = lambda: records.connect("listings").execute("select s.base_id, m.modifier_id from listing_seen s join listing_mod m using (save, line) order by s.listing_id").fetchall()   # noqa: E731
        self.assertEqual(read(), [("B/stick", "Life2"), (None, None)])
        self.game.execute("update item_base set id = 'B/new', name = 'New Stick' where id = 'B/old'")
        self.game.execute("update item_base set pool = 'sticks', release_state = 'released' where id = 'B/new'")
        self.game.execute("update built_from set size = 2")
        self.assertEqual(read(), [("B/stick", "Life2"), ("B/new", "Life2")])
        con = records.connect("listings")
        self.assertEqual(con.execute("select gone from known_base where id = 'B/old'").fetchall(), [(1,)])
        self.assertEqual(con.execute("select count(*) from unmatched_word").fetchone(), (0,))
        self.assertEqual(records.lost(), [])

    def test_a_process_with_the_tables_from_before_does_not_turn_the_match_back(self):
        small_game.listings(self.folder, small_game.listing(AT, "a", "3 divine", "Oak Stick", "+15 to maximum Life {P2}"))
        con = records.connect("listings")
        con.execute("update matched_with set game = 'a newer copy'")   # another process matched with tables this one hasn't opened
        with mock.patch.object(records, "_rematched", side_effect=AssertionError("matched again")):
            records.connect("listings")
        self.assertEqual(con.execute("select game from matched_with").fetchall(), [("a newer copy",)])

    def test_only_rows_that_match_otherwise_now_are_written(self):
        small_game.listings(self.folder, small_game.listing(AT, "a", "3 divine", "Oak Stick", "+15 to maximum Life {P2} | 9% increased Nonsense {S1}"), small_game.listing(AT, "b", "1 divine", "New Stick", "+15 to maximum Life {P2}"))
        records.connect("listings")
        self.game.execute("update item_base set id = 'B/new', name = 'New Stick', pool = 'sticks', release_state = 'released' where id = 'B/old'")
        self.game.execute("update built_from set size = 3")
        self.assertEqual([line for _, line, *_ in records._rematched(records._con(), records.KINDS["listings"])], [2])

    def test_two_that_start_at_once_make_one_database(self):
        small_game.listings(self.folder, small_game.listing(AT, "a", "3 divine", "Oak Stick", ""))
        made, new = [], records._new
        with mock.patch.object(records, "_new", lambda place: (made.append(1), new(place))):
            place, failed = records._place(), []

            def start() -> None:
                try:
                    with records._alone(place):
                        if not (place.exists() and records._fits(place)):
                            records._new(place)
                except Exception as e:  # noqa: BLE001
                    failed.append(e)
            both = [threading.Thread(target=start) for _ in range(2)]
            for t in both:
                t.start()
            for t in both:
                t.join()
        self.assertEqual((len(made), failed), (1, []))


if __name__ == "__main__":
    unittest.main()
