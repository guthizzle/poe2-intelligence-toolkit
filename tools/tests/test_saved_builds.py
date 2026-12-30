#!/usr/bin/env python3
"""tools/builds.py: an entry reads back whole from the tables, and a number that no longer holds is never shown as current."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import builds  # noqa: E402
import receipt  # noqa: E402
import records  # noqa: E402

FILE = "builds/Monk/Palm Monk/Palm Monk - dev.xml"
ENTRY = {"id": "palm", "name": "Palm", "cls": "Monk, Invoker", "sub": "One palm.", "art": "bell", "c": "#111111", "d": "#222222", "ac": "#333333", "loop": ["Dash.", "Hit."], "buttons": "One", "catch": "Slow.",
         "main": "End", "boss": 5e6, "low": [2e6, "it misses"], "making": "Acts are next", "leans": {"custom-modifier:x": {"kind": "open", "about": "It hits twice.", "without": 3e6}},
         "files": [{"path": FILE, "label": "Main", "loadouts": ["End", "Start"], "names": {"End": "best"}, "facts": {"*": {"Travel speed": "10.3 m/s"}, "End": {"Average on a boss": "5M, estimate"}},
                    "own": {"Start": {"loop": ["Walk."], "buttons": "None", "catch": "Weak."}}}]}


def run(*args: str) -> str:
    out = io.StringIO()
    with mock.patch.object(sys, "argv", ["builds.py", *args]), contextlib.redirect_stdout(out):
        builds.main()
    return out.getvalue()


class Saved(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(mock.patch.dict(os.environ, {"POE2_DATA_DIR": tmp.name}))
        self.addCleanup(records.forget)
        self.addCleanup(builds._file_now.cache_clear)
        self.file = Path(tmp.name, FILE)
        self.file.parent.mkdir(parents=True)
        self.file.write_text("<x/>", encoding="utf-8")

    def check(self, dps: float, made: str, played: dict | None = None, **more) -> None:
        load = {"loadout": "End", "level": 98, "stage": "endgame", "main_skill": "Palm", "dps": dps, "effective_life": 40000, "rarity": 100, "boss_time_s": 3,
                "resistances": {"fire": 75, "cold": 75, "lightning": 75, "chaos": 50}, "travel_speed": 10, "buttons": [{}], **({"played_out": played} if played else {})}
        lean = {"id": "condition:x@end", "loadout": "End", "level": "warn", "what": "the boss is Shocked", "known": "unproven", "rests": {"dps": -0.5}}
        body = {"id": f"r{dps:.0f}", "made": made, "pob": receipt.pob_pin(), "ok": True, "fingerprint": receipt.fingerprint(self.file), "loadouts": [load], "findings": [lean], "job": None}
        builds.keep(self.file, body | more)

    def test_an_entry_reads_back_whole_and_the_newest_counts(self):
        builds.save_entry({**ENTRY, "name": "Old"}, at="2026-01-01T00:00:00Z")
        builds.save_entry(ENTRY)
        self.assertEqual(builds.entries(), [ENTRY])

    def test_an_entry_with_a_wrong_field_or_file_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "unknown field yours"):
            builds.save_entry({**ENTRY, "yours": True})
        with self.assertRaisesRegex(SystemExit, "no such file"):
            builds.save_entry({"id": "x", "name": "x", "files": [{"path": "builds/no.xml"}]})

    def test_a_final_check_saves_the_numbers_and_a_new_build_waits(self):
        self.check(9e6, "2026-12-28 10:00 UTC")
        said = run("show", "palm monk")
        for words in ("WAITING", "9.0M PoB damage (whether it leaves something out wasn't checked: fights.py play), 40k effective life, 10 m/s, rarity 100%, resistances 75/75/75/50", "CONDITIONAL [End]: the boss is Shocked", "Not tested in game"):
            self.assertIn(words, said)

    def test_a_quoted_number_says_what_it_leaves_out(self):
        self.check(9e6, "2026-12-28 10:00 UTC", {"leaves_out": ["the Afterimages", "the Forged Mirage"], "low": 10e6, "likely": 12e6, "high": 15e6})
        words = "(leaves out the Afterimages; the Forged Mirage. With them 12.0M on average, 10.0M to 15.0M)"
        self.assertIn(f"9.0M PoB damage {words}, 40k", run("show", "palm monk"))
        self.assertIn(f"9.0M PoB {words}, 40k", run("list"))
        self.check(8e6, "2026-12-28 11:00 UTC", {"leaves_out": [], "low": None, "likely": None, "high": None})
        self.assertIn("8.0M PoB damage, 40k", run("show", "palm monk"))

    def test_a_number_that_no_longer_holds_says_so(self):
        builds.save_entry(ENTRY)
        self.check(9e6, "2026-12-28 10:00 UTC")
        self.check(4e6, "2026-12-28 11:00 UTC")
        self.assertEqual([(m["dps"], m["holds"]) for m in builds.numbers(ENTRY, all_=True)], [(4e6, ""), (9e6, "an older check")])
        self.assertNotIn("9.0M", run("show", "palm"))
        self.file.write_text("<y/>", encoding="utf-8")
        builds._file_now.cache_clear()
        self.assertIn("NOT CURRENT, the file changed since: End: 4.0M", run("show", "palm"))
        run("withdraw", "palm", "--why", "counted twice")
        said = run("show", "palm")
        self.assertIn("WITHDRAWN: counted twice", said)
        self.assertNotIn("4.0M", said)
        self.assertNotIn("4.0M", run("list"))

    def test_a_check_after_the_withdrawal_counts_on_the_same_day_too(self):
        builds.save_entry(ENTRY)
        self.check(9e6, "2026-12-28 10:00 UTC")
        builds._save("build-withdrawn", builds.row("BW", at="2026-12-28T10:30:00Z", build="palm", loadout="End", why="wrong gloves"))
        self.assertEqual([m["holds"] for m in builds.numbers(ENTRY)], ["WITHDRAWN: wrong gloves"])
        self.check(4e6, "2026-12-28 11:00 UTC")
        self.assertEqual([(m["dps"], m["holds"]) for m in builds.numbers(ENTRY)], [(4e6, "")])

    def test_the_owners_words_go_to_the_verdicts_and_the_status_names_them(self):
        builds.save_entry(ENTRY)
        run("status", "palm", "rejected", "--why", "Too slow.", "--said", "no thanks")
        said = run("show", "palm")
        self.assertIn("REJECTED", said)
        self.assertIn('"no thanks" (V-', said)
        self.assertNotIn("palm", run("list"))
        self.assertIn("rejected  palm", run("list", "--status", "all"))

    def test_working_notes_beside_the_file_are_named(self):
        builds.save_entry(ENTRY)
        self.assertNotIn("Working notes", run("show", "palm"))
        notes = self.file.with_name("working-notes.md")
        notes.write_text("Tried the bell twice.", encoding="utf-8")
        self.assertIn(f"Working notes, older than the numbers above: {notes}", run("show", "palm"))

    def test_what_happened_in_game_and_the_minimums(self):
        builds.save_entry(ENTRY)
        run("tested", "palm", "the wave hits twice", "works", "--source", "recording")
        self.assertIn("works: the wave hits twice (recording)", run("show", "palm"))
        run("bar", "damage", "20000000", "--unit", "DPS", "--said", "20m")
        self.assertIn("damage: at least 20.0M DPS (", run("bar"))
        run("bar", "damage", "10000000", "--goal", "20000000", "--unit", "DPS", "--said", "10m, 20m is the goal")
        self.assertIn("damage: at least 10.0M DPS, goal 20.0M (", run("bar"))
        self.assertEqual((builds.least("damage"), builds.goal("damage"), builds.goal("speed")), (1e7, 2e7, None))


if __name__ == "__main__":
    unittest.main()
