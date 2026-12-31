#!/usr/bin/env python3
"""database_page.py with two small made-up databases: columns, links, names, what is written again and what is kept.

    python tools/tests/test_database_page.py

Stdlib only, no network. Nothing is written to the real private folder.
"""
from __future__ import annotations

import gzip
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import database_page as d  # noqa: E402
import db  # noqa: E402
import records  # noqa: E402


class Written(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.at = Path(folder.name)
        self.con = sqlite3.connect(":memory:")
        self.addCleanup(self.con.close)
        for base, schema in (("game", db.SCHEMA / "game.sql"), ("records", records.SCHEMA)):
            self.con.execute(f"attach ':memory:' as {base}")
            other = sqlite3.connect(":memory:")
            other.executescript(schema.read_text(encoding="utf-8"))
            other.commit()
            for sql, in other.execute("select sql from sqlite_master where type = 'table' and name not like 'sqlite_%'").fetchall():
                self.con.execute(sql.replace("CREATE TABLE ", f"CREATE TABLE {base}.", 1))
            other.close()
        self.fill("2026-12-20T10:00Z", ["Cap", "Hood"])
        for n, (name, divine, taken) in enumerate((("Cap", 2, "2026-12-20T10:00Z"), ("Cap", 3.5, "2026-12-21T10:00Z"), ("Boot", None, "2026-12-21T10:00Z"))):
            self.con.execute("insert into records.price (save, line, name, divine, taken_at) values ('p.tsv', ?, ?, ?, ?)", (n, name, divine, taken))
            self.con.execute("insert into records.saved_row values ('p.tsv', ?, ?)", (n, json.dumps({"name": name})))
        for p in (mock.patch.object(d, "folder", lambda: self.at), mock.patch.object(d, "connect", lambda: self.con)):
            p.start()
            self.addCleanup(p.stop)

    def fill(self, fetched: str, uniques: list[str]) -> None:
        for t in ("unique_line", "unique_item", "source"):
            self.con.execute(f"delete from game.{t}")
        self.con.execute("insert into game.source values (1, 'pob', 'https://example.com', 'abc', '1.0.1', ?, 'x', 'made-up')", (fetched,))
        for u in uniques:
            self.con.execute("insert into game.unique_item (id, name, slot, class, base, stats, change, note, obtainable, source_id) values (?, ?, 'helmet', 'H', 'B', 's', ?, ?, 'listed', 1)",
                             (u.lower(), u, '["armour", "life"]', "[Critical|Critical Hits] and [Life], not [DNT]"))
            self.con.execute("insert into game.unique_line values (?, 1, 'explicit', '+1 to Life')", (u.lower(),))

    def read(self, name: str):
        data = (self.at / name).read_bytes()
        return json.loads(gzip.decompress(data) if name.endswith(".gz") else data)

    def entry(self, table: str) -> dict:
        return next(t for t in self.read("index.json")["tables"] if t["id"] == table)

    def test_a_table_is_written_by_column(self):
        d.write()
        columns = self.read("unique_item.json.gz")["columns"]
        self.assertEqual(columns["name"], ["Cap", "Hood"])
        self.assertEqual(columns["slot"], {"d": ["helmet"], "i": [0, 0]})
        self.assertEqual(columns["change"]["d"], ["armour\nlife"])
        self.assertEqual(columns["note"]["d"], ["Critical Hits and Life, not [DNT]"])
        self.assertNotIn("record", columns)
        e = self.entry("unique_item")
        self.assertEqual((e["title"], e["key"], e["rows"], e["sources"][0]["game_version"]), ("Uniques", "id", 2, "1.0.1"))

    def test_the_newest_price_comes_first_and_keeps_its_saved_row(self):
        d.write()
        self.assertEqual(self.read("price.json.gz")["columns"]["divine"], [None, 3.5, 2.0])
        saved = self.read("price.saved.json.gz")
        self.assertEqual((saved["beside"], saved["rows"][1]), (["save", "line"], [{"name": "Cap"}, "p.tsv", 1]))
        self.assertEqual({c["id"]: c["kind"] for c in self.entry("price")["columns"]} | {"x": 1}, self.kinds | {"x": 1})

    kinds = {"taken_at": "time", "league": "text", "game_version": "text", "page": "text", "name": "text", "base": "text", "variant": "text", "corrupted": "text", "divine": "number",
             "listings": "text", "volume_divine": "text", "change_7d": "text",
             "base_id": "text", "item_name": "text"}

    def test_rows_that_belong_together_are_counted_both_ways(self):
        d.write()
        links = {(l["table"], l["column"]): l["n"] for l in self.read("unique_item.links.json.gz")}
        self.assertEqual(links, {("unique_line", "unique_id"): [1, 1], ("price", "name"): [2, 0]})
        back = {(l["table"], l["column"]): l["n"] for l in self.read("price.links.json.gz")}
        self.assertEqual(back, {("unique_item", "name"): [0, 1, 1], ("price", "name"): [0, 2, 2]})

    def test_names_say_how_many_rows_and_where_the_first_is(self):
        d.write()
        names = self.read("names.json.gz")
        self.assertEqual(names["price"], [["Boot", 1, 0], ["Cap", 2, 1]])
        self.assertNotIn("unique_line", names)

    def test_nothing_changed_nothing_written(self):
        d.write()
        self.assertEqual(d.write()["wrote"], [])

    def test_an_older_or_smaller_copy_does_not_replace_the_tables(self):
        d.write()
        self.fill("2026-12-19T10:00Z", ["Cap", "Hood", "Mask"])
        self.assertIn("unique_item: 2 rows stay, this copy has 3", d.write()["kept"])
        self.fill("2026-12-25T10:00Z", ["Cap"])
        self.assertIn("unique_item: 2 rows stay, this copy has 1", d.write(everything=True)["kept"])
        self.assertEqual(self.read("unique_item.json.gz")["columns"]["name"], ["Cap", "Hood"])
        self.fill("2026-12-25T10:00Z", ["Cap", "Hood", "Mask"])
        self.assertIn("unique_item", d.write()["wrote"])
        self.assertEqual(self.entry("unique_item")["rows"], 3)

    def test_a_table_nobody_named_still_shows(self):
        self.con.execute("create table game.new_thing (id text primary key, big_word text)")
        self.con.execute("insert into game.new_thing values ('a', 'b')")
        d.write()
        self.assertEqual(self.read("index.json")["groups"][-1]["tables"], ["new_thing"])
        self.assertEqual((self.entry("new_thing")["title"], self.entry("new_thing")["columns"][1]["label"]), ("New thing", "Big word"))


class Plan(unittest.TestCase):
    def test_every_name_in_the_plan_is_a_column(self):
        p = d.plan()
        con = sqlite3.connect(":memory:")
        con.executescript("".join((db.SCHEMA / f).read_text(encoding="utf-8") for f in db.GAME_SQL) + records.SCHEMA.read_text(encoding="utf-8"))
        have = {t: {r[1] for r in con.execute(f'pragma table_info("{t}")')} | set(p["tables"].get(t, {}).get("add", {}))
                for t, in con.execute("select name from sqlite_master where type = 'table'")}
        for t, spec in p["tables"].items():
            self.assertIn(t, have)
            for c in [spec.get(k) for k in ("name", "or", "sub", "value", "newest") if spec.get(k)] + spec.get("show", []):
                self.assertIn(c, have[t], t)
        for pair in p["same"]:
            for x in pair[:2]:
                t, c = x.split(".")
                self.assertIn(c, have[t], x)
        self.assertEqual({t for t in have if not t.startswith("sqlite_")} - set(p["tables"]) - set(p["hidden"]), set(), "a table without a title")


if __name__ == "__main__":
    unittest.main()
