#!/usr/bin/env python3
"""Tests for tools/recheck.py: which builds it takes, what it calls them, and the table."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import recheck  # noqa: E402
import sources  # noqa: E402


class Recheck(unittest.TestCase):
    def test_only_builds_with_a_receipt_count(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            for f in ("a.xml", "a.xml.receipt.json", "b.xml", "gone.xml.receipt.json", "c.build", "c.build.receipt.json"):
                (folder / f).write_text("", encoding="utf-8")
            self.assertEqual([f.name for f in recheck.finished(folder, [])], ["a.xml"])
            self.assertEqual(recheck.finished(folder, ["toad"]), [])

    def test_what_a_check_comes_to(self):
        bad = {"id": "rarity@endgame", "level": "fail", "reason": None}
        lean = {"id": "custom-modifier:x@endgame", "level": "fail", "reason": "seen", "known": sources.UNPROVEN, "rests": {"dps": -0.5}}
        self.assertEqual(recheck.verdict([bad, lean]), ("REFUSED", ["rarity@endgame"]))
        self.assertEqual(recheck.verdict([lean])[0], "CONDITIONAL")
        self.assertEqual(recheck.verdict([{**bad, "level": "warn"}]), ("PASS", []))
        self.assertEqual(recheck.short(["a@x", "a@y", "b", "c", "d", "e"]), "a, b, c, d and 1 more")

    def test_the_worst_come_first_and_a_change_stands_out(self):
        row = {"receipt": "1", "was": "PASS", "why": "", "dps": 1, "changed": False}
        lines = recheck.table([{**row, "build": "A", "now": "PASS"}, {**row, "build": "B", "now": "REFUSED", "why": "rarity"}]).split("\n")[2:]
        self.assertIn("| B | 1 | PASS | **REFUSED** | 1 | rarity |", lines[0])
        self.assertIn("| PASS | PASS |", lines[1])


if __name__ == "__main__":
    unittest.main()
