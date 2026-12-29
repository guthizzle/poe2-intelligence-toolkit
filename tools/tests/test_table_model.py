#!/usr/bin/env python3
"""The check on the tables (tools/table_model.py): what it must catch, and that this toolkit's own tables pass. No network.

  python tools/tests/test_table_model.py
"""
from __future__ import annotations

import contextlib
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import db  # noqa: E402
import table_model  # noqa: E402

GOOD = """create table base (id text primary key, name text);
create table listing (id text primary key, base_id text references base(id), price real);
create table listing_line (listing_id text references listing(id), n integer, text text, primary key (listing_id, n));"""


class Model(unittest.TestCase):
    def shape(self, more: str = "") -> list[str]:
        with contextlib.closing(sqlite3.connect(":memory:")) as con:
            con.executescript(GOOD + more)
            return table_model.shape(con)

    def test_a_good_table_passes(self):
        self.assertEqual(self.shape(), [])

    def test_what_breaks_the_model_is_named(self):
        for table, said in {
            "create table x (n integer, base_id text references base(id))": "x has no primary key",
            "create table x (id text primary key, base_id text, at text references base(id))": "x.base_id names a row elsewhere and is no key",
            "create table x (id text primary key, base text, at text references base(id))": "x.base names a row elsewhere and is no key",
            "create table x (id text primary key, at text references gone(id))": "x.at points at gone, which is no table",
            "create table x (id text primary key, at text references base(name))": "x.at points at base.name, which isn't unique",
            "create table x (id text primary key, text text)": "x is linked to nothing",
        }.items():
            with self.subTest(table):
                self.assertEqual(self.shape(table), [said])

    def test_rows_that_name_nothing_and_lists_in_a_field_are_found(self):
        with contextlib.closing(sqlite3.connect(":memory:")) as con:
            con.executescript(GOOD + """insert into base values ('a', 'Cap'), ('b', '["Cap", "Hood"]'), ('c', '[DNT] Cap');
                insert into listing values ('1', 'a', 2), ('2', 'zz', 3);""")
            self.assertEqual(table_model.rows(con), ["listing: 1 keys name no row of base", "base.name holds 1 lists or sets of fields: give them a table"])

    def test_every_key_gets_an_index(self):
        with contextlib.closing(sqlite3.connect(":memory:")) as con:
            con.executescript(GOOD)
            db.index_keys(con)
            self.assertIn("listing_by_base_id", str(con.execute("explain query plan select * from listing where base_id = 'a'").fetchall()))
            self.assertEqual(con.execute("select count(*) from sqlite_master where name like 'listing_line_by%'").fetchone(), (0,), "its primary key does already")

    def test_a_shipped_row_that_was_left_out_is_found(self):
        with contextlib.closing(sqlite3.connect(":memory:")) as con:
            con.executescript("""create table unmatched (table_name, "row", column_name, text, why);
                insert into unmatched values ('craft_omen', 1, 'name', 'Omen', 'not in item_name, so the row was left out'), ('gem', 1, 'name', 'x', 'so the row was left out'), ('craft_omen', 2, 'name', 'y', 'not in z');""")
            self.assertEqual(table_model.left_out(con, ["craft_omen"]), ["craft_omen: 1 shipped rows are left out, such as 'Omen' (not in item_name, so the row was left out)"])


class Ours(unittest.TestCase):
    def test_our_tables_keep_to_the_model(self):
        with contextlib.closing(table_model.schema([db.SCHEMA / f for f in db.GAME_SQL])) as con:
            self.assertEqual(table_model.shape(con), [])

    def test_the_records_keep_to_it_too(self):
        with contextlib.closing(table_model.schema([table_model.records.SCHEMA])) as con:
            self.assertEqual(table_model.shape(con, table_model.RECORDS_NO_KEY, table_model.RECORDS_ALONE) + table_model.one_way(con), [])
            con.executescript("alter table verdict drop column build_id")
            self.assertEqual(table_model.one_way(con), ["verdict.build_id has a line in record_keys.LINKS and is no key"])


if __name__ == "__main__":
    unittest.main()
