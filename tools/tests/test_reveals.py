#!/usr/bin/env python3
"""Tests for tools/reveals.py: words put into the three options, one row per offer, and the odds.

  python tools/tests/test_reveals.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import browsed  # noqa: E402
import records  # noqa: E402
import reveals  # noqa: E402

# Real offers on a bow, patch 1.0, as a reader gave them: one bone-only line, then two.
ONE = ["33% increased Immobilisation Buildup", "Gain 64 Life per enemy killed", "Leeches 7.84% of Physical Damage as Life"]
TWO = ["20% of Skill Mana Costs Converted to Life Costs", "Gain 67 Life per enemy killed", "7% increased Spirit Reservation Efficiency of Skills"]
LORD = ["Projectile Attacks have a 12% chance to fire two / additional Projectiles while moving",
        "12% increased Attack Speed / 10% increased Attack Speed while your Companion is / in your Presence", "17% of Skill Mana Costs Converted to Life Costs"]
NOW = datetime(2026, 12, 29, 5, 0, tzinfo=timezone.utc)

    return dict(zip(("option_1", "option_2", "option_3"), options, strict=True)) | {"item": "MADE UP NAME / BASE / REQUIRES: LEVEL 70"}
def row(options: list[str]) -> dict:
    return dict(zip(("option_1", "option_2", "option_3"), options, strict=True))


def words(text: str, x: float, y: float) -> list[list]:
    """A line as the text reader gives it, on a 1080 screen counted from the corner of LOOK."""
    out = []
    for w in text.split():
        out.append([w, x + 5 * len(w), y, 14.0, x])
        x += 10 * len(w) + 8
    return out


class Private(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patch = mock.patch.dict(os.environ, {"POE2_DATA_DIR": self.tmp.name})
        patch.start()
        self.addCleanup(patch.stop)
        self.addCleanup(records.forget)


class Looking(unittest.TestCase):
    def test_words_go_to_their_option(self) -> None:
        y = reveals.OPTIONS[1] - reveals.LOOK[1]
        seen = words("in your Presence", 200, y + 145) + words("Take this item", 700, 20) + words("Gain 64 Life", 200, y + 200) + words("10% increased Attack Speed", 150, y + 125) \
            + words("+13 to Dexterity", 180, y + 40) + words("Confirm", 220, y + 270) + words("Mind Stinger Requires: Level 77", 600, 60)
        options, item = reveals.options_of(seen)
        self.assertEqual(options, ["+13 to Dexterity", "10% increased Attack Speed / in your Presence", "Gain 64 Life"])
        self.assertIn("Mind Stinger", item)
        self.assertEqual(reveals.options_of(words("Lurking Creature Waypoint", 700, 20))[1], "")


class Saving(Private):
    def test_one_row_for_an_offer_however_often_it_is_read(self) -> None:
        visit = reveals.Visit(reveals.Book())
        visit.take(["33% increased Immobilisation Buildup", "", ""], "")            # still opening
        for text in (ONE, [ONE[0].replace("Imm", "lmm"), *ONE[1:]], ONE):
            visit.take(text, "")
        visit.take(TWO, "")                                                         # rerolled, then closed after one reading
        visit.end()
        again = reveals.Visit(reveals.Book())
        again.take(ONE, "")                                                         # the window opened again
        again.end()
        got = reveals.saved()
        self.assertEqual([(r["option_1"], r["sure"]) for r in got], [(ONE[0], "yes"), (TWO[0], "no")])

    def test_another_roll_of_the_same_lines_is_another_offer(self) -> None:
        book = reveals.Book()
        self.assertTrue(book.add(ONE, "", 2, now=NOW))
        self.assertTrue(book.add(["29% increased Immobilisation Buildup", "Gain 71 Life per enemy killed", "Leeches 6.12% of Physical Damage as Life"], "", 2, now=NOW))
        self.assertFalse(book.add(list(ONE), "", 2, now=NOW))

    def test_the_rows_reach_the_database_and_the_shared_folder(self) -> None:
        reveals.Book().add(ONE, "Mind Stinger", 2, now=NOW)
        self.assertEqual(records.rows("reveals")[0]["option_2"], ONE[1])
        self.assertIn("reveals", browsed.MONTHLY)

    def test_a_file_a_month(self) -> None:
        for at in ("2026-12-31T23:59:59Z", "2027-01-01T00:00:00Z", "2027-01-02T00:00:00Z"):
            records.add("reveals", {"id": at[:10], "at": at, "item": "two\tparts\nhere"})
        self.assertEqual([p.name for p in sorted((Path(self.tmp.name) / "reveals").iterdir())], ["2026-12.tsv", "2027-01.tsv"])
        self.assertEqual([(r["id"], r["item"]) for r in records.monthly("reveals")][-1], ("2027-01-02", "two parts here"))

    def test_the_watcher_reads_a_window_once_and_rests_while_nothing_changes(self) -> None:
        look, watcher = mock.Mock(), reveals.Watcher()
        look.grey.side_effect = lambda place, size: b"\0" * (48 * 10) + reveals.SIGN.shape + b"\0" * (48 * 51) if size == (48, 70) else bytes(range(200)) * 4
        y = reveals.OPTIONS[1] - reveals.LOOK[1]
        look.words.return_value = [w for n, o in enumerate(ONE) for w in words(o, 60, y + 40 + 81 * n)] + words("Mind Stinger Requires: Level 77", 600, 60)
        for _ in range(5):
            self.assertEqual(watcher.step(look), reveals.BUSY)
        self.assertEqual(look.words.call_count, 2)
        self.assertEqual(look.words.call_args[0][0][1], reveals.SIGN.strip[1] + 40 + reveals.LOOK[1])
        self.assertEqual(watcher.step(None), reveals.IDLE)
        self.assertEqual([(r["option_1"], r["sure"]) for r in reveals.saved()], [(ONE[0], "yes")])


MARKSMAN = "GRIM HOLD / ELEGANT WRAPS / GLOVES / REQUIRES: LEVEL 70, 48 DEX, 48 It / CAN ROLL MARKSM / +12 TO DEXTERITY"
GLOVES = ["+17% TO FIRE AND CHAOS RESISTANCES", "+27 TO INTELLIGENCE", "MARK SKILLS HAVE 100% INCREASED SKILL EFFECT DURATION"]


class Runes(Private):
    """Sets as Windows reads them on gloves with a Marksman rune, patch 1.0.1; the item is made up."""

    def test_a_set_read_while_it_fades_in_is_saved_once_and_in_full(self) -> None:
        visit = reveals.Visit(reveals.Book())
        visit.take([*GLOVES[:2], "SKI LLS I DURATION"], "")
        visit.take(GLOVES, MARKSMAN)
        visit.take(["+37% TO LIGHTNING RESISTANCE", "+15 TO STRENGTH AND DEXTERITY", "LEECH 8.4% OF PHYSICAL ATTACK DAMAGE AS MANA"], "")   # the next item
        visit.end()
        self.assertEqual([(r["option_3"][:4], r["item"]) for r in reveals.saved()], [("MARK", MARKSMAN), ("LEEC", "")])

    def test_what_was_taken_is_seen_on_the_item_afterwards(self) -> None:
        book, waiting = reveals.Book(), MARKSMAN + " / TAKE THIS ITEM TO THE WELL OF SOULS TO REVEAL THE"
        visit = reveals.Visit(book)
        for _ in range(2):
            visit.take(["+34% TO COLD RESISTANCE", "+4 TO LEVEL OF ALL MARK SKILLS", "PROJECTILES HAVE 99% CHANCE FOR AN ADDITIONAL / PROJECTILE WHEN FORKING"], waiting)
        self.assertEqual(book.tooltip("STORM CLASP / SECURED WRAPS / GLOVES / REQUIRES: LEVEL 80 / +34% TO COLD RESISTANCE"), "")       # another pair
        self.assertEqual(book.tooltip(waiting), "")
        self.assertIn("FORKING", book.tooltip(MARKSMAN + " / PROJECTILES HAVE 99% CHANCE FOR AN ADDITIONAL PR"))
        self.assertEqual(book.tooltip(MARKSMAN + " / +34% TO COLD RESISTANCE"), "")            # noted once
        self.assertEqual(list(reveals.taken(reveals.saved()).values()), ["PROJECTILES HAVE 99% CHANCE FOR AN ADDITIONAL / PROJECTILE WHEN FORKING"])

    def test_what_was_saved_half_and_again_in_full_counts_once(self) -> None:
        for n, last in enumerate(("SKI LLS I DURATION", GLOVES[2])):
            records.add("reveals", {"id": str(n), "at": f"2026-12-30T01:13:1{n}Z", "option_1": GLOVES[0], "option_2": GLOVES[1], "option_3": last, "item": MARKSMAN})
        self.assertEqual([r["id"] for r in reveals.saved()], ["1"])

    def test_they_stand_apart_from_the_ordinary_odds(self) -> None:
        plain_one, nobody_knows = row(ONE) | {"at": "2026-12-29T01:00:00Z"}, row(ONE) | {"item": "", "at": "2026-12-29T02:00:00Z"}
        marked = row(GLOVES) | {"item": MARKSMAN, "at": "2026-12-30T01:13:16Z"}
        near = row(["10% INCREASED MANA COST EFFICIENCY", "LEECH 7.82% OF PHYSICAL ATTACK DAMAGE AS MANA", "+29% TO COLD RESISTANCE"]) | {"item": "", "at": "2026-12-30T01:12:40Z"}
        got = reveals.judged([plain_one, near, marked])
        self.assertEqual([g["rune"] for g in got], ["", "marksman", "marksman"])
        self.assertEqual(got[2]["kinds"], ["only", "plain", "rune"])
        by_the_hunt = reveals.judged([row([GLOVES[0], "+20% TO FIRE RESISTANCE", "+2 TO LEVEL OF ALL PROJECTILE SKILLS"]) | {"item": MARKSMAN}])[0]
        self.assertEqual(by_the_hunt["kinds"], ["only", "plain", "rune"], "amulets have that line of their own, gloves don't")
        self.assertEqual(reveals.odds([plain_one, nobody_knows])["unknown"], 1, "no item text isn't the same as no rune")
        self.assertEqual(reveals.shares([plain_one, nobody_knows]), reveals.shares([plain_one]))
        o = reveals.odds([plain_one, near, marked])
        self.assertEqual((o["free"], o["runes"]), (1, {"marksman": {"sets": 2, "only": [1, 1], "rune": 1}}))
        self.assertEqual(reveals.shares([plain_one, near, marked]), reveals.shares([plain_one]))


class Odds(unittest.TestCase):
    def test_bone_only_lines_are_told_from_ordinary_ones(self) -> None:
        got = reveals.judged([row(ONE), row(TWO), row(LORD), row(["nothing like it here", *ONE[1:]])])
        self.assertEqual([g["kinds"] for g in got], [["only", "plain", "plain"], ["only", "plain", "only"], ["only"] * 3, ["unread", "plain", "plain"]])
        self.assertEqual([g["lord"] for g in got], ["", "", "ulaman", ""])
        self.assertEqual(got[0]["side"], "suffix")

    def test_what_the_reader_of_windows_made_of_real_frames(self) -> None:
        lines = reveals.catalogue()
        for said, wanted in (("+22% TO CRITICAL DAMAGE BONUS", "to Critical Damage Bonus"), ("LEECHES 7.83% OF PHYSICAL DAMAGE AS MANA", "of Physical Damage as Mana"),
                             ("+50% SURPASSING CHANCE TO PIERCE A TARGET", "Surpassing chance to Pierce")):
            self.assertIn(wanted, (reveals.match(said, lines) or {"text": said})["text"])
        for said in ("HAVE A 12% CHANCE TO FIRE nvo / ADDITIONAL _P_EQJ! ILES WHILE MOVING", "CONFIRM", "Place an item with an Unrevealed Desecrated", "Fire Damage", "increased Damage"):
            self.assertIsNone(reveals.match(said, lines))

    def test_the_share_leaves_out_lord_omens_and_what_was_not_read(self) -> None:
        o = reveals.odds([row(ONE), row(TWO), row(LORD), row(["nothing like it here", *ONE[1:]])])
        self.assertEqual((o["sets"], o["read"], o["lord"], o["free"], o["extra"]), (4, 3, 1, 2, 0.25))
        self.assertTrue(o["low"] < 0.25 < o["high"])


if __name__ == "__main__":
    unittest.main()
