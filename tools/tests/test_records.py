#!/usr/bin/env python3
"""The records database (tools/records.py) on a made-up private folder: nothing saved is skipped, counted twice or lost without a word.

  python tools/tests/test_records.py
"""
from __future__ import annotations

import contextlib
import gzip
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]
import records  # noqa: E402

HEAD = {"date": "2026-12-20", "game_version": "1.0.0", "build": "Test build", "evidence": ["R-0001"], "confidence": "likely", "by": "test"}


def combo(n: int, claim: str = "It works") -> dict:
    return {"id": f"C-{n:018d}", **HEAD, "pieces": ["A", "B"], "claim": claim, "result": "works", "why": "it says so"}


class Folder(unittest.TestCase):
    """A private folder of its own; its database lies in it."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve() / "mine"
        self.folder.mkdir()
        for patch in (mock.patch.dict(os.environ, {"POE2_DATA_DIR": str(self.folder)}),):
            patch.start()
            self.addCleanup(patch.stop)
        records.forget()
        self.addCleanup(records.forget)

    def save(self, name: str, *rows: dict) -> Path:
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        return path

    def ids(self) -> list[int]:
        return [int(r["id"][2:]) for r in records.rows("combos", own=True)]

    def lost(self) -> list[tuple[str, str]]:
        return [(what, key) for _, what, _, key, _, _ in records.lost()]


class Saving(Folder):
    def test_every_agents_file_counts_once(self):
        self.save("ledgers/combos.jsonl", combo(1))
        self.save("ledgers/combos.20261223-120000-aaaaaa.jsonl", combo(2))
        self.assertEqual(self.ids(), [1, 2])
        self.save("ledgers/combos.20261223-130000-bbbbbb.jsonl", combo(3))
        self.assertEqual(self.ids(), [1, 2, 3])
        records.sync()   # the other kinds, with what this toolkit ships
        self.assertEqual(records.sync(), {"new": 0, "lost": 0, "away": False})

    def test_a_save_that_another_session_adds_while_reading_is_no_crash(self):
        """A run on Windows failed on it: the save wasn't in the list of saves yet when its rows were read."""
        self.save("ledgers/combos.jsonl", combo(1))
        real = records.connect("combos")

        class Between:
            def execute(self, sql, args=()):
                return [] if sql.startswith('select id from "save"') else real.execute(sql, args)
        with mock.patch.object(records, "connect", lambda *names: Between()):
            self.assertEqual(self.ids(), [1])

    def test_a_long_command_looks_for_new_files_once(self):
        self.save("ledgers/combos.jsonl", combo(1))
        with records.once():
            self.assertEqual(self.ids(), [1])
            self.save("ledgers/combos.20261223-120000-aaaaaa.jsonl", combo(2))
            self.assertEqual(self.ids(), [1])
        self.assertEqual(self.ids(), [1, 2])

    def test_rows_added_to_a_file_later_are_read_in(self):
        path = self.save("ledgers/combos.20261223-120000-aaaaaa.jsonl", combo(1))
        self.assertEqual(self.ids(), [1])
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(combo(2)) + "\n")
        self.assertEqual(self.ids(), [1, 2])
        self.assertEqual(self.lost(), [])

    def test_a_row_comes_back_as_it_was_saved_and_can_be_searched(self):
        self.save("ledgers/combos.jsonl", combo(1))
        row, = records.rows("combos", own=True)
        self.assertEqual({k: v for k, v in row.items() if k != "_line"}, combo(1))
        con = records.connect("combos")
        self.assertEqual(con.execute("select n.value from combo c join note_link n on n.row_id = c.id where c.id = ? and n.kind = 'piece' order by 1", (combo(1)["id"],)).fetchall(),
                         [("A",), ("B",)])
        self.assertEqual(records.rows("combos", own=True, result="WORKS"), [row])
        self.assertEqual(records.rows("combos", own=True, result="broken"), [])

    def test_an_odd_row_is_kept_whole(self):
        (self.folder / "ledgers").mkdir()
        (self.folder / "ledgers/combos.jsonl").write_text('{"id": "C-1", "pieces": 7}\nnot json\n' + json.dumps(combo(3)) + "\n", encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()):
            found = records.rows("combos", own=True)
        self.assertEqual([r.get("id") for r in found], ["C-1", None, combo(3)["id"]])
        self.assertIn("_error", found[1])

    def test_several_processes_at_once(self):
        for n in range(20):
            self.save(f"ledgers/combos.20261223-1200{n:02d}-aaaaaa.jsonl", combo(n))
        code = f"import sys; sys.path.insert(0, {str(ROOT / 'tools')!r}); import records; print(len(records.rows('combos', own=True)))"
        running = [subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(6)]
        self.assertEqual([p.communicate()[0].strip() for p in running], ["20"] * 6)
        self.assertEqual(self.ids(), list(range(20)))


class Losing(Folder):
    def test_a_changed_row_is_reported_and_the_old_one_kept(self):
        self.save("ledgers/combos.jsonl", combo(1), combo(2))
        self.assertEqual(self.ids(), [1, 2])
        self.save("ledgers/combos.jsonl", combo(1, "It never worked"), combo(2))
        self.assertEqual([r["claim"] for r in records.rows("combos", own=True)], ["It never worked", "It works"])
        self.assertEqual(self.lost(), [("changed", combo(1)["id"])])
        before, = records.connect().execute("select before from lost").fetchone()
        self.assertEqual(json.loads(before)["claim"], "It works")

    def test_a_vanished_row_is_reported_and_still_counts(self):
        self.save("ledgers/combos.jsonl", combo(1), combo(2))
        self.assertEqual(self.ids(), [1, 2])
        self.save("ledgers/combos.jsonl", combo(2))
        self.assertEqual(sorted(self.ids()), [1, 2])
        self.assertEqual(self.lost(), [("vanished", combo(1)["id"])])
        self.save("ledgers/combos.jsonl", combo(2), combo(3))
        self.assertEqual(sorted(self.ids()), [1, 2, 3])
        self.assertEqual(len(self.lost()), 1, "the same loss was reported twice")

    def test_vanished_rows_that_were_never_real_are_taken_out(self):
        """A replay had written into the real files, and its rows went on counting after the files were right again (2027-01-02)."""
        self.save("ledgers/combos.jsonl", combo(1), combo(2, "A test"), combo(3, "A test"))
        self.assertEqual(self.ids(), [1, 2, 3])
        self.save("ledgers/combos.jsonl", combo(1), combo(3, "A test"))
        found = records.vanished("combos", {"claim": "A *"})
        self.assertEqual([row["id"] for _, _, row in found], [combo(2)["id"]], "a row its file still has was among them")
        records.take_out("combos", found, "a test's")
        self.assertEqual((sorted(self.ids()), self.lost()), ([1, 3], []))
        before, why = records.connect().execute("select before, accepted from lost").fetchone()
        self.assertEqual((json.loads(before)["claim"], why), ("A test", "taken out: a test's"))
        self.save("ledgers/combos.jsonl", combo(1), combo(3, "A test"), combo(4))
        self.assertEqual(sorted(self.ids()), [1, 3, 4], "it came back with the next change of its file")

    def test_a_row_of_a_day_to_come_is_only_saved_in_a_folder_of_its_own(self):
        row = {"id": "x", "at": f"{datetime.now(timezone.utc) + timedelta(days=5):%Y-%m-%dT%H:%M:%SZ}"}
        records.add("rolls", row)
        self.assertEqual(len(records.monthly("rolls")), 1)
        with mock.patch.object(records, "_passing", lambda place: False), self.assertRaises(SystemExit):
            records.add("rolls", row)
        self.assertEqual(len(records.monthly("rolls")), 1)

    def test_a_vanished_file_is_reported_and_its_rows_still_count(self):
        path = self.save("ledgers/combos.20261223-120000-aaaaaa.jsonl", combo(1))
        self.save("ledgers/combos.jsonl", combo(2))
        self.assertEqual(sorted(self.ids()), [1, 2])
        path.unlink()
        self.assertEqual(sorted(self.ids()), [1, 2])
        self.assertEqual(self.lost(), [("vanished", combo(1)["id"])])
        path.write_text(json.dumps(combo(1)) + "\n", encoding="utf-8")
        self.assertEqual(sorted(self.ids()), [1, 2], "a file that came back was counted twice")
        self.assertEqual(self.lost(), [], "a file that is back is still called lost")

    def test_moving_rows_to_another_file_loses_nothing(self):
        path = self.save("ledgers/combos.20261223-120000-aaaaaa.jsonl", combo(1))
        self.assertEqual(self.ids(), [1])
        path.unlink()
        self.save("ledgers/combos.jsonl", combo(1))
        self.assertEqual((self.ids(), self.lost()), ([1], []))

    def test_a_folder_that_does_not_answer_is_no_loss(self):
        self.save("ledgers/combos.jsonl", combo(1))
        place = self.folder.with_name("records.sqlite")
        with mock.patch.object(records, "_place", lambda: place):
            self.assertEqual(self.ids(), [1])
            self.folder.rename(self.folder.with_name("away"))
            said = io.StringIO()
            with contextlib.redirect_stderr(said):
                self.assertEqual(self.ids(), [1])
            self.assertIn("doesn't answer", said.getvalue())
            self.folder.with_name("away").rename(self.folder)
            self.assertEqual(self.lost(), [])

    def test_a_job_file_may_change(self):
        self.save("jobs/1.json", {"id": "1", "kind": "build", "job": "Test", "started": "now", "finished": None})
        records.sync()
        self.save("jobs/1.json", {"id": "1", "kind": "build", "job": "Test", "started": "now", "finished": "later"})
        self.assertEqual([r["finished"] for r in records.rows("jobs")], ["later"])
        self.assertEqual(self.lost(), [])


class Keys(Folder):
    """Rows arrive in any order, and nothing is refused: a key is filled when the row it names is there."""

    def setUp(self) -> None:
        super().setUp()
        import small_game
        self.game = small_game.play(self)

    def all(self, query: str) -> list[tuple]:
        return records.connect().execute(query).fetchall()

    def test_a_key_waits_for_the_row_it_names(self):
        self.save("build-records/status/a.jsonl", {"id": "S1", "at": "1", "build": "fast-toad", "status": "playing"})
        self.save("ledgers/verdicts.jsonl", {"id": "V-1", **HEAD, "build": "Fast Toad", "subject": "x"}, {"id": "V-2", **HEAD, "build": "general", "subject": "y"})
        self.assertEqual(self.all("select build from build_status"), [(None,)])
        self.assertEqual(self.all("select column_name, text, why from unmatched_word"), [("build", "fast-toad", "nothing with this id was saved")])
        self.save("build-records/builds/b.jsonl", {"id": "fast-toad", "at": "2", "name": "Fast Toad", "files": []})
        self.assertEqual(self.all("select build from build_status"), [("fast-toad",)])
        self.assertEqual(self.all("select count(*) from unmatched_word"), [(0,)])
        self.assertEqual(self.all("select build, build_id from verdict order by id"), [("Fast Toad", "fast-toad"), ("general", None)])

    def test_an_id_that_does_not_exist_is_refused(self):
        self.save("build-records/builds/b.jsonl", {"id": "b", "at": "2", "name": "B", "files": []})
        self.save("build-records/status/a.jsonl", {"id": "S1", "at": "1", "build": "b", "status": "playing"})
        self.assertEqual(self.all("select build from build_status"), [("b",)])
        with self.assertRaises(sqlite3.IntegrityError):
            records.connect().execute("update build_status set build = 'nothing'")

    def test_what_hangs_on_a_row_goes_and_comes_with_it(self):
        build = {"id": "b", "at": "2", "name": "B", "loop": ["Jump", "Hit"], "files": [{"path": "builds/b.xml", "label": "PoB"}]}
        path = self.save("build-records/builds/b.jsonl", build)
        self.assertEqual(self.all("select n, text from build_text"), [(1, "Jump"), (2, "Hit")])
        path.write_text(json.dumps(build | {"loop": ["Hit"]}) + "\n", encoding="utf-8")
        self.assertEqual(self.all("select text from build_text"), [("Hit",)])
        self.assertEqual(self.all("select count(*) from saved_row join build using (save, line)"), [(1,)])

    def test_a_row_whose_parts_contradict_each_other_is_kept_without_them(self):
        fight = {"id": "R1", "path": "builds/b.xml", "made": "1", "findings": [], "loadouts": [{"loadout": "End", "level": 90}, {"loadout": "End", "level": 90}]}
        (self.folder / "build-records/receipts").mkdir(parents=True)
        (self.folder / "build-records/receipts/a.json").write_text(json.dumps(fight), encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(self.all("select id, (select count(*) from build_measure) from build_receipt"), [("R1", 0)])
        self.assertIn("without its parts", said.getvalue())
        self.assertEqual(records.rows("build-receipts")[0]["path"], "builds/b.xml")

    def test_new_game_tables_fill_the_keys_that_were_empty(self):
        self.save("jobs/1.json", {"id": "1"})
        (self.folder / "prices/2026-12-20").mkdir(parents=True)
        (self.folder / "prices/2026-12-20/prices.tsv").write_text("taken_at\tleague\tpage\tname\tbase\tdivine\n2026-12-20\tL\tcurrency\tNew Orb\t\t2\n", encoding="utf-8")
        self.assertEqual(self.all("select name, item_name from price"), [("New Orb", None)])
        self.game.execute("insert into item_name values ('New Orb')")
        self.game.execute("update built_from set size = size + 1")
        self.assertEqual(self.all("select name, item_name from price"), [("New Orb", "New Orb")])


class Copies(Folder):
    def test_code_of_another_version_never_replaces_a_file_that_is_open(self):
        self.save("ledgers/combos.jsonl", combo(1))
        con, mine = records.connect("combos"), records._place()
        with mock.patch.object(records, "version", lambda: 7), mock.patch.object(records, "_opened", {}):
            other = records._place()
            self.assertEqual(self.ids(), [1])
            records.forget()
        self.assertNotEqual(mine, other)
        con.execute("insert into filled_from values ('still mine')")   # "attempt to write a readonly database" once the file was replaced
        self.save("ledgers/combos.jsonl", combo(1), combo(2))
        self.assertEqual(self.ids(), [1, 2])

    def test_files_of_other_versions_go_once_nothing_uses_them(self):
        old, used, else_ = (self.folder / n for n in ("records-0000001-aaaaaa.sqlite", "records-0000002-aaaaaa.sqlite", "mine.sqlite"))
        for f in (old, used, else_):
            f.write_bytes(b"")
        for f in (old, else_):
            os.utime(f, (0, 0))
        records.connect("combos")
        self.assertEqual([f.exists() for f in (old, used, else_)], [False, True, True])

    def test_a_new_copy_starts_from_the_dated_one_and_notices_what_changed_since(self):
        self.save("ledgers/combos.jsonl", combo(1), combo(2))
        records.sync()
        self.assertTrue(records.snapshot().exists())
        self.assertIsNone(records.snapshot(), "a second copy the same day")
        records.forget()
        records._place().unlink()
        self.save("ledgers/combos.jsonl", combo(1))
        self.assertEqual(sorted(self.ids()), [1, 2])
        self.assertEqual(self.lost(), [("vanished", combo(2)["id"])])

    def test_a_copy_of_another_version_is_not_fetched_and_a_new_one_is_made(self):
        self.save("ledgers/combos.jsonl", combo(1))
        records.sync()
        made = records.snapshot()
        head = bytearray(gzip.decompress(made.read_bytes()))
        head[60:64] = (5).to_bytes(4, "big")   # from before a change to the tables
        made.write_bytes(gzip.compress(head))
        records.forget()
        records._place().unlink()
        with mock.patch.object(records.shutil, "copyfileobj", side_effect=AssertionError("fetched for nothing")):
            self.assertEqual(self.ids(), [1])
        self.assertIsNotNone(records.snapshot(), "none fits, so the same day another is made")

    def test_a_copy_from_before_they_were_packed_still_serves(self):
        self.save("ledgers/combos.jsonl", combo(1))
        records.sync()
        made = records.snapshot()
        made.with_suffix("").write_bytes(gzip.decompress(made.read_bytes()))
        made.unlink()
        self.assertEqual([p.suffix for p in records._fitting_snapshots()], [".sqlite"])
        records.forget()
        records._place().unlink()
        self.assertEqual(self.ids(), [1])

    def test_only_the_newest_copies_stay_and_nothing_else_is_removed(self):
        records.sync()
        place = self.folder / "records/snapshots"
        for n in range(5):
            records.snapshot(force=True)
            for p in place.glob("2*.sqlite.gz"):   # made within one second here
                p.rename(place / (f"2026010{n}-000000-{p.name[-16:-10]}.sqlite" + ".gz" * (n > 1))) if not p.name.startswith("202601") else None   # the oldest are from before they were packed
        (place / "0-mine.sqlite").write_text("not a copy", encoding="utf-8")
        records.snapshot(force=True)
        self.assertEqual(len(list(place.glob("2*.sqlite*"))), records.KEPT)
        self.assertTrue((place / "0-mine.sqlite").exists())

    def test_without_a_working_database_the_files_answer(self):
        self.save("ledgers/combos.jsonl", combo(1))
        with mock.patch.object(records, "sync", side_effect=sqlite3.OperationalError("disk full")), contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(self.ids(), [1])
        self.assertIn("disk full", said.getvalue())


class Ids(Folder):
    def test_an_old_id_shows_every_row_it_can_mean(self):
        self.save("ledgers/combos.jsonl", combo(5, "Now five"), combo(6, "Now six"))
        (self.folder / "old-ids").mkdir()
        (self.folder / "old-ids/a.tsv").write_text(f"old_id\tnamed_in\trow_id\tledger\tclaim\nC-7\tbranch a\t{combo(5)['id']}\tcombos\t\nC-7\tbranch b\t{combo(6)['id']}\tcombos\t\n"
                                                   "C-8\tbranch b\t\tcombos\tDropped\n", encoding="utf-8")
        self.assertEqual(records.named("C-7"), [(combo(5)["id"], "Now five", "branch a"), (combo(6)["id"], "Now six", "branch b")])
        self.assertEqual(records.named("C-8"), [("never merged", "Dropped", "branch b")])
        self.assertEqual(records.named("C-9"), [])


class Schema(unittest.TestCase):
    def test_every_kind_fits_its_table(self):
        with contextlib.closing(sqlite3.connect(":memory:")) as con:
            con.executescript(records.SCHEMA.read_text(encoding="utf-8"))
            for name, kind in records.KINDS.items():
                columns = {r[1] for r in con.execute(f'pragma table_info("{kind.table}")')}
                self.assertLessEqual({*kind.fields.values(), "save", "line"}, columns, name)
                strict = [r[1] for r in con.execute(f'pragma table_info("{kind.table}")') if r[3] and r[1] not in ("save", "line")]
                self.assertEqual(strict, [], "a column that refuses a value would lose a saved row")


if __name__ == "__main__":
    unittest.main()
