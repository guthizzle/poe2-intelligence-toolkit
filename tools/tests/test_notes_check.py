"""Tests of tools/notes_check.py on made-up notes. Run: python tools/tests/test_notes_check.py"""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import notes_check as nc  # noqa: E402

NOW = datetime(2026, 12, 30, tzinfo=timezone.utc)
FINE = "---\nname: Crafting\ndescription: Read before a craft\n---\n- Their words.\n"


def note(size=900, day=29):
    return size, datetime(2026, 12, day, tzinfo=timezone.utc)


class Notes(unittest.TestCase):
    def faults(self, notes, texts=None, **more):
        return nc.faults(notes, texts or {}, now=NOW, **more)

    def test_reads_the_listing_with_and_without_previews(self):
        got = nc.listed("/a/MEMORY.md  (120 bytes, updated 2026-12-30T05:54:48.664166+00:00)\n  Some preview\n/a/b.md  (7 bytes, updated 2026-12-01T00:00:00Z)\n")
        self.assertEqual({k: v[0] for k, v in got.items()}, {"MEMORY.md": 120, "b.md": 7})

    def test_a_clean_set_passes(self):
        self.assertEqual(self.faults({"MEMORY.md": note(), "crafting.md": note()},
                                     {"MEMORY.md": "- [crafting.md](crafting.md): x", "crafting.md": FINE}), [])

    def test_size_count_age_and_names(self):
        got = "\n".join(self.faults({"long.md": note(4001), "old.md": note(day=1), "hunt-12.md": note(), "plan-2026-12-23.md": note(), "ice-build.md": note()},
                                    builds=("ice-build",)))
        for part in ("long.md: 4,001 bytes", "old.md: unchanged for 29 days", "hunt-12.md: a date or part", "plan-2026-12-23.md: a date or part",
                     "ice-build.md: named after a saved build"):
            self.assertIn(part, got)
        self.assertIn("33 notes, more than 32", self.faults({f"n{chr(97 + i // 26)}{chr(97 + i % 26)}.md": note() for i in range(33)})[0])

    def test_a_game_version_is_no_part_number_and_allow_leaves_a_note_out(self):
        self.assertEqual(self.faults({"farming-1-0.md": note(), "ice-build.md": note(day=1)}, allow=("ice-build",)), [])

    def test_texts(self):
        got = "\n".join(self.faults({"MEMORY.md": note(), "a.md": note(), "b.md": note(), "c.md": note()}, {
            "MEMORY.md": "[a](a.md) [gone](gone.md)", "a.md": "no top", "b.md": FINE.replace("Read before a craft", "x" * 81),
            "c.md": FINE + "It does 12.5M DPS, receipt 0123456789."}))
        for part in ("links to gone.md, which is gone", "doesn't name b.md", "a.md: no name and description", "b.md: its description has 81",
                     "c.md: holds a receipt", "c.md: holds a damage number"):
            self.assertIn(part, got)


if __name__ == "__main__":
    unittest.main()
