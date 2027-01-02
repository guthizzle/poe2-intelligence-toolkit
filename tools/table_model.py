#!/usr/bin/env python3
"""Whether the tables of both databases keep to one model (decisions 0052 and 0057): a fact stands once, a link is a key the database checks, a list is rows.

  python tools/table_model.py            what breaks it, in the schemas and in this copy's own rows; `check.py` runs it too
  python tools/table_model.py keys       every key: table.column -> table.column
  python tools/table_model.py unmatched  what a saved row or a source names that no table has, counted

A new table: give it a primary key, REFERENCES for every column that names a row elsewhere, and a table of its own for a list.
The index each key needs is made with the database (db.index_keys). A table of the records database also hangs on `saved_row` or on the row it is part of; its keys to the game and to other
saved rows go through tools/record_keys.py, where a key beside saved words gets a line in LINKS.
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
import record_keys  # noqa: E402
import records  # noqa: E402

NO_KEY = {   # "table.column" or "*.column" -> why it needs no key
    "gem.game_id": "the client's name for the gem itself",
    "fight_hit.source": "a page of the library, or a ledger id", "fight_trigger.source": "a page of the library, or a ledger id", "fight_echo.source": "a page of the library, not a row", "fight_echo.pob_id": "PoB's own name for the skill; gem is the key",
    "fight_line.source": "a page of the library, not a row", "fight_stage.source": "a page of the library, not a row", "fight_release.source": "a page of the library, not a row", "fight_release.pob_id": "PoB's own name for the skill", "fight_compound.source": "a page of the library, not a row", "fight_compound.pob_id": "PoB's own name for the skill; gem is the key", "pack_burst.pob_id": "PoB's own name for what it sets off; gem is the key", "pack_burst.source": "a page of the library, not a row", "pack_skill.source": "a page of the library, not a row", "pack_skill.pob_id": "PoB's own name for the skill; gem is the key", "fight_stage.pob_id": "PoB's own name for the skill; gem is the key",
    "close_play.source": "a page of the library, not a row",
    "condition_uptime.source": "a page of the library, not a row",
    "pob_stat_condition.condition": "Path of Building's own name for a condition, not our state",
    "pob_place.group_id": "Path of Building's number for a cluster on its drawing", "pob_place.client_id": "the client's name for a passive, some of places no table has",
    "pob_skill_stat.stat_id": "a stat of the client, and most of them PoB doesn't count", "pob_gem_id.game_id": "an id in old build files, some of gems that are gone",
    "trade_filter_option.id": "the trade site's word for the choice",
}
ALONE = {   # a table no key reaches or leaves -> why
    "built_from": "names files, not rows", "source": "every table with a source_id points here",
    "source_row": "the rows as their files have them, by table and place", "unmatched": "what fits no table",
    "close_play": "by a tag of the main skill, and a tag is no row of its own",
    "fight_line": "lines a build is searched for, not rows", "fight_setting": "what every simulation assumes",
    "keyword": "the game's words, which stand for themselves", "game_constant": "numbers of the game that belong to nothing", "monster_base": "life by level",
    "build_stage": "ranges of levels, looked up by level", "level_step": "the same",
    "pob_tree_part": "the parts of one drawing, looked up by name",
    "trade_league": "the leagues to choose from, looked up by place",
    "craft_length": "when a craft is short, medium or long", "craft_batch": "how big a batch may be and what a very fast one has to make", "craft_goal": "what one more use, and what a craft has to bring for a search to aim at it",
}
RECORDS_NO_KEY = {   # the same for the records database
    "sale.price": "what was asked, in words", "listing_seen.price": "what was asked, in words", "verdict.verdict": "what was decided", "engine_piece.verdict": "in or out", "craft_review.verdict": "pass or fail", "last_read.verdict": "pass or fail", "note_link.row_id": "the id of the saved row it is part of",
    "pob_delta.build": "the file that was measured, often one made for the test", "blind_pick.job": "the question in words", "receipt.commit_id": "a commit of this repository",
    "job.commit_id": "a commit of this repository", "run.commit_id": "a commit of this repository", "build_receipt.fingerprint": "of the file's contents",
    "worn_look.target": "a craft target of tools/top_gear.py", "gear_target.finished": "the name of a trade search", "gear_target.start": "the name of a trade search", "listing_seen.search": "the search's own name", "old_id.old_id": "an id that no longer is one",
    "map_run.area": "the name the game showed; area_id is the key", "map_side_area.area": "the name the log gave; area_id is the key", "boss_fight.area": "as read off the screen; area_id is the key",
    "boss_prediction.build": "as saved; build_id is the key", "setup.build": "as saved; build_id is the key", "verdict.build": "as saved; build_id is the key", "combo.build": "as saved; build_id is the key",
    "prediction.build": "as saved; build_id is the key", "upgrade_price.build": "as saved; build_id is the key", "owner_test.build": "as saved; build_id is the key", "owner_question.build": "as saved; build_id is the key",
    "effort_review.build": "the job in words, or its file; effort_review_job names the jobs",
}
RECORDS_ALONE = {
    "unmatched_word": "what fits no table", "note_link": "part of a row of any ledger, by saved_row", "owner_line": "part of an owner_test or an owner_question, by saved_row",
    "filled_from": "names a folder, not rows", "matched_with": "names a version, not rows", "bone_reveal": "words read off the screen, on a bone nobody named", "owner_setting": "one fact under a name",
    "account_says": "a stretch of time", "trade_search": "a search by its own name; listing_seen has what it read", "line_search": "the same, for searches that asked for one line alone", "owner_bar": "a limit in the owner's words",
    "price_error": "what was learned from all sales at one moment", "price_error_part": "part of a price_error, by saved_row",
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
    out, linked, names = [], {c.split(".")[0] for columns in record_keys.SAVED.values() for c in columns}, tables(con)
    for t in names:
        columns = [r[1:3] + r[5:6] for r in con.execute(f'pragma table_info("{t}")')]
        if not any(pk for *_, pk in columns):
            out.append(f"{t} has no primary key")
        has = db.keys(con, t)
        linked |= {x for _, to, _ in has if to not in ("source", "saved_row") for x in (t, to)}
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
    with contextlib.closing(schema([records.SCHEMA])) as con:
        out += shape(con, RECORDS_NO_KEY, RECORDS_ALONE) + one_way(con)
    return out + rows(db.game()) + left_out(db.game(), shipped) + rows(records.connect(), raw=("saved_row", "lost"))


def one_way(con: sqlite3.Connection) -> list[str]:
    """What tools/record_keys.py says of the records database that its schema doesn't have, or the other way round."""
    out, points = [], {f"{t}.{cols[0]}": to for t in tables(con) for cols, to, _ in db.keys(con, t)}
    out += [f"{x} has a line in record_keys.LINKS and is no key" for x in record_keys.LINKS if x not in points]
    out += [f"{to}, which {x} points at, is filled from nowhere (record_keys.GAME or SAVED)" for x, to in points.items() if to.startswith("known_") and to not in {**record_keys.GAME, **record_keys.SAVED}]
    for k in {k.table for k in records.KINDS.values()}:
        if not any(to == "saved_row" for _, to, _ in db.keys(con, k)):
            out.append(f"{k} doesn't hang on saved_row, so its rows would stay when their save changes")
    return out


def left_out(con: sqlite3.Connection, shipped: list[str]) -> list[str]:
    """Rows this repository ships (craft.sql, farming.sql) that name something the game's tables in this copy lack. Seen on GitHub, whose copy has the smaller tables of Path of Building."""
    return [f"{t}: {n} shipped rows are left out, such as {said!r} ({why})" for t, why, n, said in
            con.execute("select table_name, why, count(*), min(text) from unmatched where why like '%left out' group by 1, 2") if t in shipped]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("show", nargs="?", choices=("keys", "unmatched"))
    a = p.parse_args()
    if a.show == "keys":
        for files in ([db.SCHEMA / f for f in db.GAME_SQL], [records.SCHEMA]):
            with contextlib.closing(schema(files)) as con:
                for t in tables(con):
                    for cols, to, there in db.keys(con, t):
                        if to not in ("source", "saved_row"):
                            print(f"{t}.{'/'.join(cols)} -> {to}.{'/'.join(there)}")
        return 0
    if a.show == "unmatched":
        for r in db.game().execute("select table_name, column_name, why, count(*), min(text) from unmatched group by 1, 2, 3 order by 4 desc"):
            print(f"{r[3]:>6}  {r[0]}.{r[1]}: {r[2]}, such as {r[4]!r}")
        for name, why, n, text in record_keys.unlinked(records.connect()):
            print(f"{n:>6}  {name}: {why}, such as {text!r}")
        return 0
    found = problems()
    print("\n".join(found) or "Every table keeps to the model.")
    return 1 if found else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
