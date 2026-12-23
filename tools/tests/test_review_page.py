#!/usr/bin/env python3
"""Tests of the page review aid (review_page.py): what it flags, and what a recorded review changes.

  python tools/tests/test_review_page.py
"""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import review_page as rp  # noqa: E402

PAGE = """---
title: Made-up page
summary: About Frobs.
sources: [S-9001]
game_version: 1.0.0
confidence: likely
reviewed: pending
updated: 2026-01-01
---

# Made-up page

## Rules

A Frob lasts 12 seconds
and costs 99 mana [S-9001].

| Frob | Holds |
|---|---|
| Big | 40 charges |

- Super Frob adds 33 [S-9002].
"""
NOTE = """---
id: S-9001
---

- A Frob lasts 12 seconds and holds 40 charges. [R-9001]
"""


class Review(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        root = Path(d.name)
        for rel, text in (("research/curated/made/up.md", PAGE), ("research/sorted/up.md", NOTE), ("research/raw/r.md", "---\nid: R-9001\n---\nCosts 7,500 gold.\n")):
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_text(text, encoding="utf-8")
        (root / "governance").mkdir()
        self.root, self.ledger = root, root / "governance" / "page-reviews.jsonl"
        for what in (mock.patch.object(rp, "ROOT", root), mock.patch.object(rp, "LEDGER", self.ledger),
                     mock.patch.object(rp, "game", lambda: {"super frob": ["unique Super Frob: Adds 33 Frobs"]})):
            what.start()
            self.addCleanup(what.stop)
        self.fresh()
        self.addCleanup(self.fresh)

    def fresh(self):
        for f in (rp.notes, rp.source, rp.names):
            f.cache_clear()

    def text(self):
        return (self.root / "research/curated/made/up.md").read_text(encoding="utf-8")

    def test_a_claim_is_a_paragraph_a_row_or_a_bullet_with_its_line(self):
        self.assertEqual([(n, h) for n, h, _ in rp.claims(PAGE)], [(15, "Rules"), (18, "Rules"), (20, "Rules"), (22, "Rules")])
        self.assertEqual(rp.claims(PAGE)[0][2], "A Frob lasts 12 seconds and costs 99 mana [S-9001].")

    def test_only_a_number_no_source_has_is_flagged(self):
        self.assertEqual(rp.weigh("lasts 12 seconds, costs 99 mana [S-9001]", {"S-9001"})["missing"], ["99"])

    def test_a_number_in_the_raw_note_behind_the_source_counts(self):
        self.assertEqual(rp.weigh("costs 7500 gold", {"S-9001"})["missing"], [])

    def test_a_number_in_todays_game_text_counts_and_a_missing_note_is_named(self):
        got = rp.weigh("- Super Frob adds 33 [S-9002].", {"S-9001"})
        self.assertEqual((got["missing"], got["unknown"]), ([], ["S-9002"]))
        self.assertEqual(got["game"], ["unique Super Frob: Adds 33 Frobs"])

    def test_show_prints_the_flag_and_the_closest_sentence(self):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            rp.show("made/up", doubts=False)
        self.assertIn("no source has 99", said.getvalue())
        self.assertIn("source S-9001: - A Frob lasts 12 seconds", said.getvalue())

    def test_a_review_marks_the_page_and_keeps_its_errors(self):
        rp.record("made/up", "Me", 4, ["costs 99 | costs 7,500 | R-9001 | number"], today="2026-02-02")
        self.assertIn("\nreviewed: 2026-02-02 by Me\n", self.text())
        self.assertIn("\nupdated: 2026-02-02\n", self.text())
        row = json.loads(self.ledger.read_text(encoding="utf-8"))
        self.assertEqual((row["claims"], row["errors"][0]["is"], row["errors"][0]["kind"]), (4, "costs 7,500", "number"))

    def test_a_clean_review_leaves_the_update_date(self):
        rp.record("made/up", "Me", 4, [], today="2026-02-02")
        self.assertIn("\nupdated: 2026-01-01\n", self.text())

    def test_a_bad_error_line_changes_nothing(self):
        for bad in ("only this", "a | b | c | typo"):
            with self.subTest(bad), self.assertRaises(SystemExit):
                rp.record("made/up", "Me", 4, [bad])
        with self.assertRaises(SystemExit):
            rp.record("made/up", "Me", 0, [])
        self.assertIn("reviewed: pending", self.text())
        self.assertFalse(self.ledger.exists())


if __name__ == "__main__":
    unittest.main()
