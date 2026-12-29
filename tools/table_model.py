#!/usr/bin/env python3
"""Whether the tables keep to one model (decision 0052): a fact stands once, a link is a key the database checks, a list is rows.

  python tools/table_model.py            what breaks it, in the schemas and in this copy's own rows; `check.py` runs it too
  python tools/table_model.py keys       every key: table.column -> table.column
  python tools/table_model.py unmatched  what a saved row or a source names that no table has, counted

A new table: give it a primary key, REFERENCES for every column that names a row elsewhere, and a table of its own for a list.
The index each key needs is made with the database (db.index_keys).
A column that looks like a link and is none stands in NO_KEY with the reason.
"""
from __future__ import annotations

import argparse
import contextlib
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402

NO_KEY = {   # "table.column" or "*.column" -> why it needs no key
    "gem.game_id": "the client's name for the gem itself",
    "sale_count.source": "a page of the library, not a row", "fight_hit.source": "the same, or a ledger id", "fight_trigger.source": "the same, or a ledger id",
    "fight_line.source": "a page of the library, not a row",
    "trade_filter_option.id": "the trade site's word for the choice",
}
ALONE = {   # a table no key reaches or leaves -> why
    "built_from": "names files, not rows", "source": "every table with a source_id points here",
    "source_row": "the rows as their files have them, by table and place", "unmatched": "what fits no table",
    "fight_line": "lines a build is searched for, not rows", "fight_setting": "what every simulation assumes",
    "keyword": "the game's words, which stand for themselves", "game_constant": "numbers of the game that belong to nothing", "monster_base": "life by level",
}


def schema(files: list[Path]) -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    for f in files:
        con.executescript(f.read_text(encoding="utf-8"))
    return con


def tables(con: sqlite3.Connection) -> list[str]:
    return [t for t, in con.execute("select name from sqlite_master where type = 'table' and name not like 'sqlite_%' order by rowid")]


def shape(con: sqlite3.Connection, no_key: dict[str, str] = NO_KEY, alone: dict[str, str] = ALONE) -> list[str]:
    """What breaks the model in the tables as they are declared."""
    out, linked, names = [], set(), tables(con)
    for t in names:
        columns = [r[1:3] + r[5:6] for r in con.execute(f'pragma table_info("{t}")')]
        if not any(pk for *_, pk in columns):
            out.append(f"{t} has no primary key")
        has = db.keys(con, t)
        linked |= {t for _, to, _ in has if to != "source"} | {to for _, to, _ in has if to != "source"}
        for cols, to, there in has:
            if to not in names:
                out.append(f"{t}.{cols[0]} points at {to}, which is no table")
            elif not any(i[:len(there)] == there for i in db.indexed(con, to)):
                out.append(f"{t}.{cols[0]} points at {to}.{'/'.join(there)}, which isn't unique")
        keyed = {c for cols, *_ in has for c in cols}
        for c, _, pk in columns:
            own = pk and sum(1 for *_, p in columns if p) == 1
            if (c.endswith("_id") or c in names) and c not in keyed and not own and not {f"{t}.{c}", f"*.{c}"} & set(no_key):
                out.append(f"{t}.{c} names a row elsewhere and is no key")
    return out + [f"{t} is linked to nothing" for t in names if t not in linked and t not in alone]


def rows(con: sqlite3.Connection, base: str = "main", raw: tuple[str, ...] = ("source_row",)) -> list[str]:
    """What breaks it in the rows: a key that names nothing, and lists or fields kept as JSON."""
    out = [f"{t}: {n} keys name no row of {to}" for t, to, n in con.execute(f"select \"table\", parent, count(*) from pragma_foreign_key_check(null, '{base}') group by 1, 2")
           if db.filled(con, to, base)]
    for t, in con.execute(f"select name from {base}.sqlite_master where type = 'table' and name not like 'sqlite_%'").fetchall():
        for c in [r[1] for r in con.execute(f'pragma {base}.table_info("{t}")')] if t not in raw else ():
            n, = con.execute(f"""select count(*) from {base}."{t}" where typeof("{c}") = 'text' and (("{c}" like '["%' or "{c}" like '[[%' or "{c}" like '[{{%' or "{c}" like '{{"%') and json_valid("{c}"))""").fetchone()
            if n:
                out.append(f"{t}.{c} holds {n} lists or sets of fields: give them a table")
    return out


def problems() -> list[str]:
    with contextlib.closing(schema([db.SCHEMA / f for f in db.GAME_SQL])) as con:
        out = shape(con)
    shipped = [t for f in db.GAME_SQL[1:] for t in re.findall(r'CREATE TABLE "(\w+)"', (db.SCHEMA / f).read_text(encoding="utf-8"))]
    return out + rows(db.game()) + left_out(db.game(), shipped)


def left_out(con: sqlite3.Connection, shipped: list[str]) -> list[str]:
    """Rows this repository ships (craft.sql, farming.sql) that name something the game's tables in this copy lack. Seen on GitHub, whose copy has the smaller tables of Path of Building."""
    return [f"{t}: {n} shipped rows are left out, such as {said!r} ({why})" for t, why, n, said in
            con.execute("select table_name, why, count(*), min(text) from unmatched where why like '%left out' group by 1, 2") if t in shipped]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("show", nargs="?", choices=("keys", "unmatched"))
    a = p.parse_args()
    if a.show == "keys":
        with contextlib.closing(schema([db.SCHEMA / f for f in db.GAME_SQL])) as con:
            for t in tables(con):
                for cols, to, there in db.keys(con, t):
                    if to != "source":
                        print(f"{t}.{'/'.join(cols)} -> {to}.{'/'.join(there)}")
        return 0
    if a.show == "unmatched":
        for r in db.game().execute("select table_name, column_name, why, count(*), min(text) from unmatched group by 1, 2, 3 order by 4 desc"):
            print(f"{r[3]:>6}  {r[0]}.{r[1]}: {r[2]}, such as {r[4]!r}")
        return 0
    found = problems()
    print("\n".join(found) or "Every table keeps to the model.")
    return 1 if found else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
