#!/usr/bin/env python3
"""Tests for tools/known_by.py: only a saved in-game capture may be called a measurement, and search says so.

  python tools/tests/test_known_by.py

The ledger rows and captures are made up; the test files are the real ones. No network.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import find  # noqa: E402
import known_by  # noqa: E402
import ledger  # noqa: E402
import records  # noqa: E402

CAPTURES = {"R-9001": "T-9001", "R-9002": "T-9002"}
ROW = {"id": "PV-9001", "date": "2027-01-05", "game_version": "1.0.0c", "build": "made up", "evidence": ["R-9001"], "confidence": "measured",
       "by": "test", "mechanic": "made-up-rate", "skill": "Made-up Skill", "pob": 2.0, "game": 3.0, "unit": "hits a second",
       "basis": "in-game-test", "status": "known-miss", "correction": "Multiply by 1.5."}


class MadeUp(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(known_by, "captures", return_value=CAPTURES)
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_measured_row_needs_a_saved_capture(self):
        self.assertEqual(ledger.row_problems("predictions", ROW), [])
        for change in ({}, {"confidence": "likely"}, {"basis": "game-text"}):  # any of its fields may make the claim
            with self.subTest(change):
                fake = ROW | {"evidence": ["R-8000", "T-9001"]} | change
                self.assertIn("names no saved in-game capture", " ".join(ledger.row_problems("predictions", fake)))

    def test_old_pob_rows_pass_and_new_ones_need_the_right_word(self):
        row = {"id": "PD-000001", "date": "2026-12-22", "confidence": "measured", "evidence": ["tools/tree_weights.py"]}
        self.assertIsNone(known_by.row_problem(row))
        self.assertIsNotNone(known_by.row_problem(row | {"date": "2026-12-24"}))
        self.assertIsNotNone(known_by.row_problem(row | {"id": "PV-0014"}))
        self.assertIsNone(known_by.row_problem(row | {"date": "2026-12-24", "confidence": "pob-result"}))

    def test_rows_are_labelled_from_their_own_fields(self):
        def label(ledger_name="predictions", **change):
            return str(known_by.for_row(ledger_name, ROW | change))
        self.assertEqual(label(), "in-game measurement [R-9001]")
        self.assertEqual(label(basis="pob-source"), "PoB result")
        self.assertEqual(label(basis="pob-source", confidence="likely"), "PoB result")
        self.assertEqual(label(basis="game-text", confidence="likely"), "theoretical")
        self.assertEqual(label(basis="game-text", confidence="unverified"), "unverified")
        self.assertEqual(label(basis="player-report", confidence="confirmed"), "unverified (a player's word)")
        self.assertEqual(label("pob-deltas", basis=None), "PoB result")
        self.assertEqual(label("combos", basis=None, confidence="likely"), "None")

    def test_measurements_are_listed_one_by_one_and_first(self):
        rows = [ROW | {"id": "PV-9003", "mechanic": "a-text-one", "basis": "game-text", "confidence": "likely"},
                ROW, ROW | {"id": "PV-9002", "game": 5.0, "evidence": ["R-9002"]}]
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(ledger, "DIR", Path(folder)), \
                mock.patch.dict(os.environ, POE2_DATA_DIR=str(Path(folder) / "own")):
            (Path(folder) / "predictions.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
            first, second = ledger.corrections()
            records.forget()  # Windows can't delete an open database
        self.assertEqual([(m["id"], m["test"], m["tests"], m["game_over_pob"]) for m in first["in_game_measurements"]],
                         [("PV-9001", "T-9001", 1, 1.5), ("PV-9002", "T-9002", 1, 2.5)])
        self.assertEqual(second["in_game_measurements"], [])
        self.assertNotIn("median", json.dumps(first))

    def test_a_protocol_needs_a_capture_of_its_own_test(self):
        def problems(text, test="T-9001"):
            return " ".join(known_by.problems(text, test))
        self.assertEqual(problems("in-game measurement [R-9001]"), "")
        self.assertEqual(problems("A: unverified (seen by eye); B: in-game measurement [R-9001]"), "")
        self.assertIn("names no saved capture", problems("in-game measurement"))
        self.assertIn("names no saved capture", problems("theoretical; B: in-game measurement [R-9002]"))
        self.assertIn("missing 'known_by'", problems(""))
        self.assertIn("can't read 'measured'", problems("measured"))
        self.assertIn("twice", problems("theoretical; unverified"))


class RealTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.labels = {}
        for kind, ref, *_, m in (r for p in sorted((find.ROOT / "projects/test-lab/protocols").glob("T*.md"))
                                 for r in find.page_records(p, "test")):
            cls.labels[ref] = find.label(m)

    def test_an_unrun_test_says_so(self):
        self.assertEqual(self.labels["T-0031"], "test, answered by reasoning, never run in game, theoretical, 1.0.0c")

    def test_a_run_test_is_measured_only_where_it_was(self):
        self.assertIn("in-game measurement [R-0386]", self.labels["T-0036"])
        self.assertIn("A: unverified (seen by eye); B: in-game measurement [R-0335]", self.labels["T-0033"])

    def test_a_file_of_tests_labels_each_one(self):
        of = {ref.split("#")[1][:6]: tag for ref, tag in self.labels.items() if ref.startswith("T-0002..T-0008#t-")}
        self.assertEqual(of["t-0004"], "test, never run in game, unverified (player reports), 1.0.0c")
        self.assertEqual(of["t-0005"], "test, answered by reasoning, never run in game, theoretical, 1.0.0c")


if __name__ == "__main__":
    unittest.main()
