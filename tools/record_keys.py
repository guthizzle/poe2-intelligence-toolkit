"""The keys of db/records.sqlite: which ids its rows may point at, and how the words of a saved row become one. tools/records.py calls it as it reads saves in.

A key points at a `known_` table, which holds ids and nothing else. Two kinds of them:
  GAME    ids of db/game.sqlite, copied when the game's tables change. One that a patch removes stays, marked gone.
  SAVED   ids of what was saved itself: a build, a job, a craft. Each id once, however many rows are about it.
A row can be read in before the one it names. So a key that finds nothing stays empty, and is filled as soon as its row arrives.

Two ways to stand in a table:
  a column of LINKS   the saved words stay in their own column, and the key beside them says which row of the game or of the saves they mean
  any other key       the column is the key. An id nobody knows goes to `unmatched_word`, and comes back from there when its row is saved
Bases and the lines of items need more than a name: tools/item_links.py. Not a command. Stdlib only.
"""
from __future__ import annotations

import functools
import sqlite3
from pathlib import Path
from typing import NamedTuple

import db

SCHEMA = Path(__file__).resolve().parent.parent / "schema" / "records.sql"


class Of(NamedTuple):
    table: str       # where the id stands in the game database
    column: str


GAME = {   # key table -> the ids of the game database it holds
    "known_base": Of("item_base", "id"), "known_modifier": Of("modifier", "id"), "known_item": Of("item_name", "name"), "known_passive": Of("passive", "name"), "known_node": Of("tree_node", "node"),
    "known_ascendancy": Of("ascendancy", "name"), "known_area": Of("area", "id"), "known_monster": Of("monster_name", "name"), "known_decoration": Of("decoration", "id"), "known_pool": Of("pool", "id"),
    "known_stage": Of("route_stage", "n"), "known_condition": Of("condition", "id")}
SAVED = {   # key table -> the columns whose ids it holds: the first is the table that is about such a thing
    "known_build": ("build.id",), "known_rule": ("owner_rule.id",), "known_note": ("verdict.id", "combo.id", "prediction.id", "pob_delta.id", "upgrade_price.id"), "known_job": ("job.id", "run.job_id"),
    "known_receipt": ("receipt.id", "build_receipt.id"), "known_craft": ("craft_run.craft",), "known_craft_run": ("craft_run.id",), "known_roll": ("craft_roll.id",), "known_reveal": ("bone_reveal.id",), "known_try": ("craft_try.id", "craft_roll.attempt_id"),
    "known_fight": ("boss_fight.id",), "known_trade_item": ("listing_seen.listing_id", "own_sale.item_id", "sale_seen.item_id", "own_mark.listing_id", "own_listing.listing_id", "own_price.listing_id", "craft_said.id", "price_told.item_id"),
    "known_owned": ("owned_item.id",), "known_page": ("app_menu.id",), "known_file": ("build_file.path", "build_receipt.path", "fight_plan.build", "fight_run.build", "package_try.build", "package_look.build")}

UNIQUE = "case when rarity = 'unique' collate nocase then name end"   # a rare's name is made up by the game
PAGED = "case when instr(thing, '/') then substr(thing, instr(thing, '/') + 1) end"   # "currency/Chaos Orb"; anything else is a search's own name
SAID = "lower(replace(replace({0}, 'idea: ', ''), ' ', '-'))"
# "Sigil Toad Stormweaver", in any spelling of it. Its order names no column of the outer table: SQLite before 3.46 or so can't find one there.
BUILD = f"coalesce((select id from build where id = {SAID} limit 1), (select id from build where lower(replace(name, ' ', '-')) = {SAID} order by at desc limit 1))"
GEMS = "kind in ('skills', 'allskills', 'items', 'spiritgems', 'squireitems') or kind like 'linkedgems-%'"
# table.column of a key -> the words it stands for, as an expression over the table's columns. base_of and area_of are functions of tools/records.py.
LINKS = {
    "price.base_id": "base_of(base)", "price.item_name": "name", "old_price.item_name": PAGED, "sale.item_name": PAGED, "exchange_fee.item_name": "item", "craft_said.base_id": "base_of(base)", "price_told.base_id": "base_of(base)", "craft_said.craft_id": "craft",
    "map_run.area_id": "area_of(code)", "map_run.ascendancy_id": "ascendancy", "map_side_area.area_id": "area_of(area)", "boss_fight.area_id": "area_of(area)", "boss_fight.monster_name": "boss",
    "boss_prediction.build_id": BUILD.format("boss_prediction.build"), "boss_prediction.skill_name": "skill", "craft_roll.currency_name": "currency", "craft_roll_omen.item_name": "omen",
    "hideout_piece.area_id": "area_of(hideout)", "owned_item.unique_name": UNIQUE, "owned_item.ascendancy_id": "ascendancy", "my_item.unique_name": UNIQUE, "my_item.craft_id": "made_by_craft",
    "own_sale.unique_name": UNIQUE, "meta_search.ascendancy_id": "ascendancy", "meta_search.skill_name": "skill", "meta_top.ascendancy_id": "ascendancy", "meta_top.skill_name": "skill",
    "meta_count.item_name": f"case when {GEMS} then name end", "meta_count.passive_name": "case when kind in ('anointed', 'keypassives') then name end",
    "meta_count.ascendancy_id": "case when kind = 'class' then name end", "meta_node.node_id": "node", "creator_build.ascendancy_id": "ascendancy",
    "worn_look.base_id": "base_of(base)", "gear_target.base_id": "base_of(base)", "own_character.ascendancy_id": "ascendancy", "worn_look.ascendancy_id": "ascendancy", "worn_look.skill_name": "skill", "worn_item.base_id": "base_of(base)", "worn_item.unique_name": UNIQUE,
    "setup.build_id": BUILD.format("setup.build"), "setup_item.base_id": "base_of(base)", "setup_item.unique_name": "case when is_unique then name end", "setup_gem.gem_name": "name", "setup_gem.skill_name": "skill",
    "setup_currency.item_name": "name", "verdict.build_id": BUILD.format("verdict.build"), "combo.build_id": BUILD.format("combo.build"), "prediction.build_id": BUILD.format("prediction.build"),
    "prediction.skill_name": "skill", "pob_delta.node_id": "case when change_kind like 'passive%' then cast(key as integer) end",
    "upgrade_price.build_id": BUILD.format("upgrade_price.build"), "upgrade_price.item_name": "price_name", "data_gap.job_id": "by", "craft_run.pool_id": "pool", "craft_place.use_name": "use",
    "craft_place_omen.item_name": "omen", "money_route_pick.craft_id": "craft", "money_route_pick.stage_id": "stage", "money_route_day.stage_id": "stage", "craft_try.craft_id": "craft",
    "package_try_part.item_name": "case when kind != 'passive' then name end", "build_measure.skill_name": "main_skill", "owner_test.build_id": BUILD.format("owner_test.build"), "owner_question.build_id": BUILD.format("owner_question.build")}
BY_ITEM_LINKS = {"listing_mod.modifier_id", "own_sale_mod.modifier_id"}   # set as the row is read in, by tools/item_links.py; so is every base_id that isn't in LINKS


@functools.cache
def _schema() -> tuple[dict[str, dict[str, str]], dict[str, tuple[str, ...]]]:
    """(table -> its key columns -> the known_ table each points at, table -> the tables that hold parts of its rows)."""
    con = sqlite3.connect(":memory:")
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    names = [t for t, in con.execute("select name from sqlite_master where type = 'table' and name not like 'sqlite_%' order by rowid")]
    found = {t: db.keys(con, t) for t in names}
    con.close()
    points = {t: {cols[0]: to for cols, to, _ in ks if to in GAME or to in SAVED} for t, ks in found.items()}
    parts = {t: tuple(u for u in names if any(to == t and cols[:2] == ("save", "line") for cols, to, _ in found[u])) for t in names}
    return points, parts


def tables(table: str) -> tuple[str, ...]:
    """A table with those that hold its parts, and theirs."""
    out = [table]
    for t in out:
        out += [u for u in _schema()[1][t] if u not in out]
    return tuple(out)


def names_game(table: str) -> bool:
    """Whether a kind of row points at the game anywhere."""
    return any(to in GAME for t in tables(table) for to in _schema()[0][t].values())


def take_game(con: sqlite3.Connection, game: sqlite3.Connection) -> None:
    """The ids the game's tables have now."""
    for here, of in GAME.items():
        con.execute(f'update "{here}" set gone = 1')
        con.executemany(f'insert into "{here}" (id, gone) values (?, 0) on conflict (id) do update set gone = 0',
                        game.execute(f'select distinct "{of.column}" from "{of.table}" where "{of.column}" is not null').fetchall())


def settle(con: sqlite3.Connection, table: str) -> None:
    """After rows went into a table and those beside it: their ids are known from now on, and every key that finds its row is filled, here and wherever one waited for these."""
    points, mine = _schema()[0], tables(table)
    grown = set()
    for here, columns in SAVED.items():
        for t, c in (x.split(".") for x in columns):
            if t in mine and con.execute(f'insert or ignore into "{here}" select distinct "{c}" from "{t}" where "{c}" is not null').rowcount > 0:
                grown.add(here)
    if "run" in mine:
        _set_aside(con, "run", "parent", "select id from run p where p.save = run.save", "no such run in this log")
    for t, keys in points.items():
        for c, to in keys.items():
            if t in mine or to in grown:
                _fill(con, t, c, to)


def match_game(con: sqlite3.Connection) -> None:
    """After the game's tables changed: every key to them again."""
    for t, keys in _schema()[0].items():
        for c, to in keys.items():
            if to in GAME:
                if f"{t}.{c}" in LINKS:
                    con.execute(f'update "{t}" set "{c}" = null where "{c}" is not null')
                _fill(con, t, c, to)


def _fill(con: sqlite3.Connection, table: str, column: str, to: str) -> None:
    link, here = LINKS.get(f"{table}.{column}"), f'(select id from "{to}")'
    if link:
        con.execute(f'update "{table}" set "{column}" = {link} where "{column}" is null and ({link}) in {here}')
    elif to != "known_base" and f"{table}.{column}" not in BY_ITEM_LINKS:
        waiting = "from unmatched_word where table_name = ? and column_name = ? and text in " + here
        con.execute(f'update "{table}" set "{column}" = w.text from (select save, line, text {waiting}) w where "{table}".save = w.save and "{table}".line = w.line', (table, column))
        con.execute(f"delete {waiting}", (table, column))
        _set_aside(con, table, column, f'select id from "{to}"', "nothing with this id was saved" if to in SAVED else "not in the game's tables")


def _set_aside(con: sqlite3.Connection, table: str, column: str, known: str, why: str) -> None:
    bad = f'"{column}" is not null and "{column}" not in ({known})'
    con.execute(f'insert into unmatched_word (save, line, table_name, column_name, text, why) select save, line, ?, ?, "{column}", ? from "{table}" where {bad}', (table, column, why))
    con.execute(f'update "{table}" set "{column}" = null where {bad}')


def unlinked(con: sqlite3.Connection) -> list[tuple[str, str, int, str]]:
    """(table.column, why, how often, an example) of every saved word that should name something and doesn't."""
    out = [(f"{t}.{c}", why, n, text) for t, c, why, n, text in con.execute("select table_name, column_name, why, count(*), min(text) from unmatched_word group by 1, 2, 3")]
    for name, words in LINKS.items():
        t, c = name.split(".")
        shown = words if not words.startswith(("coalesce((select", "base_of", "area_of")) else words[words.rindex("(") + 1:].rstrip(")") if not words.startswith("coalesce") else f"{t}.build"
        n, text = con.execute(f'select count(*), min({shown}) from "{t}" where "{c}" is null and ({shown}) is not null and ({shown}) != \'\'').fetchone()
        if n:
            out.append((name, f"not in {_schema()[0][t][c]}", n, text))
    return sorted(out, key=lambda r: -r[2])
