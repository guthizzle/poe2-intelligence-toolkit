#!/usr/bin/env python3
"""The game database (tools/db.py) on a small made-up copy: what goes in comes out, and a changed file is noticed. No network.

  python tools/tests/test_db.py
"""
from __future__ import annotations

import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT)]
import db  # noqa: E402

BASE = {"id": "Metadata/Hat", "name": "Test Hat", "item_class": "Helmet", "class_name": "Helmets", "domain": "item", "release_state": "released", "drop_level": 3,
        "requirements": {"level": 3, "intelligence": 9}, "properties": {"ward": {"min": 1, "max": 2}}, "implicits": [{"id": "Warm", "text": "+5 to Cold"}],
        "tags": ["helmet", "default", "helmet"], "size": [2, 2], "grants": None, "mod_pool": "helmets-int", "duplicate_name": False}
MOD = {"id": "Life1", "affix": "Hale", "domain": "item", "generation_type": "prefix", "family": "Life", "groups": ["Life"], "ilvl": 1, "text": "+(1-9) to maximum Life",
       "stats": [{"id": "life", "min": 1, "max": 9}], "mod_tags": ["life"], "spawn_tags": ["helmet"], "pools": ["helmets-int", "rings"],
       "tier_in_pool": {"helmets-int": 1, "rings": 2}, "weight_in_pool": {"rings": 500}, "essences": []}
CONSTANTS = """# Constants

| Id | Value | Divisor | Effective |
|---|---|---|---|
| StunBase | 15 | 100 | 0.15 |
| Odd \\| name | 1 | 1 | 1 |
"""


class Copy(unittest.TestCase):
    """A toolkit copy of its own in a temporary folder."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for name, value in {"ROOT": self.root, "DATA": self.root / "data", "FOLDER": self.root / "db", "GAME": self.root / "db" / "game.sqlite"}.items():
            patch = mock.patch.object(db, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch.object(db, "source_files", lambda: {f: (len(p.read_bytes()), hash(p.read_bytes())) for f in db.SETS if (p := db.DATA / f).exists()})
        patch.start()
        self.addCleanup(patch.stop)
        db.forget()
        self.addCleanup(db.forget)
        self.bases = self.put("item-bases/bases.jsonl", json.dumps(BASE) + "\n")
        self.mods = self.put("item-mods/mods.jsonl", json.dumps(MOD) + "\n" + json.dumps(MOD | {"id": "Life2", "text": "Größe"}) + "\n")
        self.constants = self.put("game-constants-1_0/constants.md", CONSTANTS)
        self.monsters = self.put("monsters-1_0/monsters.tsv", "id\tname\ttype\tlife\tdamage\tattack_ms\trange\tspeed\tarmour\tevasion\tenergy_shield\tresistances\tspirit\tareas\n"
                                 "m/rat\tRat \"Big\"\tRat\t100\t050\t\t1\t2\t0\t0\t0\tFire Cold\t\tSewer\n")

    def put(self, name: str, content: str) -> Path:
        path = db.DATA / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path


class Reading(Copy):
    def test_every_row_comes_back_as_its_file_has_it(self):
        for path in (self.bases, self.mods, self.constants, self.monsters):
            self.assertEqual(db.rows(path), db.file_rows(path), path.name)
        self.assertEqual(db.rows(self.monsters)[0]["damage"], "050")
        self.assertEqual([r["Id"] for r in db.rows(self.constants)], ["StunBase", "Odd | name"])

    def test_a_dataset_says_its_game_version(self):
        self.put("game-constants-1_0/README.md", "---\nid: D-made-up\ngame_version: 9.9.9\n---\n")
        db.build()
        self.assertEqual((db.version("game-constants-1_0"), db.version("monsters-1_0"), db.version("nothing")), ("9.9.9", "unknown", "unknown"))

    def test_measured_passives_keep_their_numbers_apart(self):
        row = {"game_version": "9.9", "pob_commit": "abc", "change_kind": "passive-cluster", "key": "13", "name": "Warm Hat", "method": "add-node", "context": ["crit", "type:spell"],
               "runs": 2, "cost": {"points": 1.0}, "delta": {"dps_pct": 1.5, "ehp_pct": -2.0}}
        path = self.put("passive-weights/weights.jsonl", json.dumps(row) + "\n")
        self.assertEqual(db.where(path, name="warm hat"), [row])
        self.assertEqual(db.game().execute("select node, context, dps_percent, ehp_percent from passive_weight").fetchall(), [(13, "crit type:spell", 1.5, -2.0)])

    def test_columns_and_parts_can_be_searched(self):
        con = db.game()
        self.assertEqual(con.execute("select level, strength, intelligence, width, obtainable from item_base").fetchall(), [(3, None, 9, 2, "listed")])
        self.assertEqual(con.execute("select pool, tier, weight from pool_modifier where modifier_id = 'Life1' order by pool").fetchall(),
                         [("helmets-int", 1, None), ("rings", 2, 500)], "an unknown weight must stay unknown, never 0")
        self.assertEqual(con.execute("select resist_set from monster_resist order by 1").fetchall(), [("Cold",), ("Fire",)])
        self.assertEqual(con.execute("select obtainable from monster").fetchall(), [("unknown",)])
        self.assertEqual(con.execute("select name, low, high from base_property").fetchall(), [("ward", 1, 2)])
        self.assertEqual([r for r in con.execute("pragma foreign_key_check") if db.filled(con, r[2])], [])

    def test_where_finds_a_name_in_any_case(self):
        self.assertEqual(db.where(self.bases, name="test hat"), [BASE])
        self.assertEqual(db.where(self.bases, name="No Hat"), [])
        self.assertEqual([m["id"] for m in db.where(self.mods, ilvl=1, id="life2")], ["Life2"])

    def test_rows_with_a_part_are_found_without_reading_the_rest(self):
        self.put("item-mods/mods.jsonl", json.dumps(MOD) + "\n" + json.dumps(MOD | {"id": "Belt1", "pools": ["belts"], "tier_in_pool": {}, "weight_in_pool": {}}) + "\n")
        self.assertEqual([m["id"] for m in db.rows(self.mods, part=("pool_modifier", "pool", "belts"))], ["Belt1"])

    def test_a_field_without_a_column_is_still_found(self):
        self.assertEqual(db.where(self.bases, duplicate_name=False), [BASE])

    def test_a_file_outside_this_copys_data_is_read_itself(self):
        other = self.root / "mods.jsonl"
        other.write_text('{"id": "elsewhere"}\n', encoding="utf-8")
        self.assertEqual(db.rows(other), [{"id": "elsewhere"}])
        self.assertEqual(db.where(other, id="elsewhere"), [{"id": "elsewhere"}])
        self.assertFalse(db.GAME.exists())

    def test_a_missing_table_is_a_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            db.rows(db.DATA / "uniques/uniques.jsonl")


    def test_every_node_of_the_tree_is_known_and_a_removed_one_marked(self):
        change = {"id": 7, "change": "removed", "kind": "small", "ascendancy": "", "name_old": "Old", "name_new": "", "stats_old": "x", "stats_new": ""}
        self.put("passive-tree-diff-0_5-to-1_0/changes.csv", ",".join(change) + "\n" + ",".join(map(str, change.values())) + "\n")
        self.put("passives-1_0/nodes.tsv", "node\tname\tkind\tascendancy\n16\tAttribute\tattribute\t\n")
        self.assertEqual(db.game().execute("select node, now, kind from tree_node order by node").fetchall(), [(7, 0, None), (16, 1, "attribute")])


class Building(Copy):
    def test_a_changed_file_is_noticed(self):
        db.rows(self.bases)
        self.assertTrue(db.current())
        self.put("item-bases/bases.jsonl", json.dumps(BASE | {"name": "New Hat"}) + "\n")
        self.assertFalse(db.current())
        db.forget()
        self.assertEqual(db.rows(self.bases)[0]["name"], "New Hat")

    def test_a_broken_table_leaves_the_old_database_alone(self):
        db.build()
        before = db.GAME.read_bytes()
        self.put("item-bases/bases.jsonl", json.dumps(BASE) + "\n" + json.dumps(BASE) + "\n")
        with self.assertRaises(sqlite3.IntegrityError):
            db.build()
        self.assertEqual(db.GAME.read_bytes(), before)
        self.assertEqual([p.name for p in db.FOLDER.iterdir()], ["game.sqlite"])

    def test_without_a_working_database_the_file_answers(self):
        said = io.StringIO()
        with mock.patch.object(db, "build", side_effect=OSError("disk full")) as build, contextlib.redirect_stderr(said):
            self.assertEqual(db.rows(self.bases), [BASE])
            self.assertEqual(len(db.rows(self.mods)), 2)
        self.assertEqual(build.call_count, 1, "a build that just failed isn't tried again at every read")
        self.assertIn("disk full", said.getvalue())

    def test_a_fault_in_the_database_or_a_file_without_a_table_is_said_not_hidden(self):
        with mock.patch.object(db, "game", side_effect=sqlite3.OperationalError("no such column: colour")), self.assertRaises(sqlite3.OperationalError):
            db.rows(self.bases)
        with mock.patch.object(db, "game", side_effect=sqlite3.OperationalError("database is locked")), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(db.rows(self.bases), [BASE])
        with self.assertRaises(LookupError):
            db.rows(db.DATA / "item-bases" / "nobody-knows.jsonl")

    def test_a_fixed_line_is_a_modifier_and_a_mods_file_stays_as_it_is(self):
        con = db.game()
        self.assertEqual(con.execute("select m.kind, m.text from base_line l join modifier m on m.id = l.modifier_id").fetchall(), [("implicit", "+5 to Cold")])
        self.assertEqual([m["id"] for m in db.rows(self.mods)], ["Life1", "Life2"])

    def test_a_key_that_names_nothing_is_emptied_or_its_row_left_out(self):
        con, said = sqlite3.connect(":memory:"), io.StringIO()
        self.addCleanup(con.close)
        con.executescript("create table unmatched (table_name, row, column_name, text, why, primary key (table_name, row, column_name));"
                          "create table a (id text primary key); insert into a values ('one');"
                          "create table b (id text primary key, may text references a(id), must text not null references a(id));"
                          "insert into b values ('x', 'one', 'one'), ('y', 'none', 'one'), ('z', 'one', 'gone');"
                          "create table c (b text not null references b(id)); insert into c values ('x'), ('z');"
                          "create table empty (id text primary key); create table d (e text references empty(id)); insert into d values ('not fetched');")
        with contextlib.redirect_stderr(said):
            db.fit(con)
        self.assertEqual(con.execute("select * from b").fetchall(), [("x", "one", "one"), ("y", None, "one")])
        self.assertEqual(con.execute("select * from c").fetchall(), [("x",)], "what belonged to the row goes with it")
        self.assertEqual(con.execute("select * from d").fetchall(), [("not fetched",)], "a table nobody fetched is no reason")
        self.assertEqual(con.execute("select table_name, text from unmatched order by 1, 2").fetchall(), [("b", "gone"), ("b", "none"), ("c", "z")])
        self.assertIn("left out", said.getvalue())

    def test_threads_reading_at_once_each_get_their_own_rows(self):
        said = "with recursive n(i) as (select ? union all select i + 1 from n where i < ? + 200) select i from n"

        def read(i):
            return [r[0] for r in db.game().execute(said, (i, i))] == list(range(i, i + 201))
        with ThreadPoolExecutor(8) as pool:
            self.assertTrue(all(pool.map(read, range(400))))

    def test_after_forget_every_thread_opens_the_database_again(self):
        with ThreadPoolExecutor(1) as pool:
            before, here = pool.submit(db.game).result(), db.game()
            self.assertIsNot(before, here)
            db.forget()
            self.assertIsNot(pool.submit(db.game).result(), before)
            self.assertEqual(db.game().execute("select 1").fetchone(), (1,))

    def test_the_database_is_read_only(self):
        with self.assertRaises(sqlite3.OperationalError):
            db.game().execute("delete from item_base")


class Schema(unittest.TestCase):
    def test_every_set_has_its_table_and_every_table_says_what_it_is(self):
        with contextlib.closing(sqlite3.connect(":memory:")) as con:
            con.executescript((db.SCHEMA / "game.sql").read_text(encoding="utf-8"))
            names = [n for n, _ in db.tables(con)]
        self.assertLessEqual({s.table for s in db.SETS.values()} | {c.table for s in db.SETS.values() for c in s.children}, set(names))
        self.assertEqual([n for n in names if not db.about(n)], [])

    def test_a_table_shows_all_that_is_said_of_it(self):
        self.assertIn("NEVER_SET", db.about("npc_line", whole=True))
        self.assertNotIn("\n", db.about("npc_line"))

    def test_a_table_says_what_it_connects_to(self):
        with contextlib.closing(sqlite3.connect(":memory:")) as con:
            con.executescript("create table a (id integer primary key); create table b (n integer primary key, a_id integer references a(id));"
                              "insert into a values (1); insert into b values (1, 1), (2, null);")
            self.assertEqual(db.links(con, "b"), ["  points at: b.a_id -> a.id (1 rows)"])
            self.assertEqual(db.links(con, "a"), ["  reached by: b.a_id -> a.id (1 rows)"])


if __name__ == "__main__":
    unittest.main()
