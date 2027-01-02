#!/usr/bin/env python3
"""The one way tools read the toolkit's data: SQLite databases in db/, built from files and never edited.

  python tools/db.py                       what is in the databases, and whether they are up to date
  python tools/db.py build                 build db/game.sqlite again now (it also happens by itself when its files change)
  python tools/db.py tables [<table>]      the tables, or one table's columns with an example row and how it connects to others
  python tools/db.py sql "<select ...>"    read anything: python tools/db.py sql "select name, life from monster where life > 2000"

For tools:
  db.rows(path)                every row of a data file such as data/item-mods/mods.jsonl, as that file holds it
  db.where(path, name="...")   only the rows with that value in a column's field, without reading the rest
  db.game()                    a read-only connection for a query of your own

db/game.sqlite holds the game's data (schema/game.sql, decisions 0030 and 0052): a fact stands once, and what one table says of another is a key that
has to exist. `source_row` keeps each row as its file has it. A path outside this copy's data/ (a test's own folder) is read from the file.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import functools
import json
import os
import re
import sqlite3
import sys
import tempfile
import threading
import time
import weakref
from collections import defaultdict
from pathlib import Path
from typing import Callable, NamedTuple

import mod_weights
import removed

ROOT = Path(__file__).resolve().parent.parent
DATA, SCHEMA, FOLDER = ROOT / "data", ROOT / "schema", ROOT / "db"
GAME = FOLDER / "game.sqlite"


class Child(NamedTuple):
    """A table with several rows for each row of the set."""
    table: str
    split: Callable[[dict], list[tuple]]   # row -> its rows there, without the first columns, which name the row they belong to
    key: tuple[str, ...] = ("id",)         # the columns of the main row that name it


class Set(NamedTuple):
    """One data file and the table its rows go in. `source_row` keeps each row whole."""
    file: str
    table: str
    fields: dict[str, str]         # field in the file -> column; "field:json" for a value kept as JSON
    children: tuple[Child, ...] = ()
    source: str = ""               # the source it mostly comes from, of those in the folder's _source.json
    judge: Callable[[dict], tuple[str, str | None]] | None = None   # row -> obtainable, why not
    more: Callable[[dict], dict] = lambda row: {}                   # columns that aren't one field of the row


# ---------------------------------------------------------------- reading the files
def md_rows(path: Path) -> list[dict]:
    """The rows of a page's tables, each with the heading it stands under."""
    out, head, under = [], None, ""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            under = line.lstrip("# ")
        if not line.startswith("|"):
            head = None
            continue
        cells = [c.replace("\\|", "|").strip() for c in re.split(r"(?<!\\)\|", line.strip()[1:-1])]
        if head is None:
            head = cells
        elif not re.fullmatch(r"\|[\s|:\-]+\|", line.strip()):
            out.append({**dict(zip(head, cells)), "under": under})
    return out


def file_rows(path: Path) -> list[dict]:
    """A data file's rows as the file has them: JSON values, or text for .csv, .tsv and .md."""
    if path.suffix == ".jsonl":
        with path.open(encoding="utf-8") as fh:
            return [json.loads(line) for line in fh if line.strip()]
    if path.suffix == ".md":
        return md_rows(path)
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh) if path.suffix == ".csv" else csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))


# ---------------------------------------------------------------- what goes where
def _lists(**fields: str) -> Callable[[dict], list[tuple]]:
    """Lists of plain values as (kind, n, value)."""
    return lambda row: [(kind, n, v) for field, kind in fields.items() for n, v in enumerate(row[field], 1)]


def _words(field: str, sep: str) -> Callable[[dict], list[tuple]]:
    return lambda row: [(w,) for w in dict.fromkeys(row[field].split(sep)) if w]


def _parts(sep: str = "", **fields: str) -> Callable[[dict], list[tuple]]:
    """Lists as (kind, n, text), of fields that hold a list or words with `sep` between them. A field given as "" has no kind: (n, text)."""
    def split(row: dict) -> list[tuple]:
        out = []
        for field, kind in fields.items():
            found = row.get(field) or []
            words = [w.strip() for w in found.split(sep)] if isinstance(found, str) else found
            out += [(*([kind] if kind else []), n, text(w)) for n, w in enumerate(filter(None, words), 1)]
        return out
    return split


THING = ("unique_id", "node", "gem_id", "modifier_id", "item")   # a line's owner, in the column of its kind


def _named(field: str, *columns: str) -> Callable[[dict], list[tuple]]:
    """A list of rows, each a set of named values."""
    return lambda row: [tuple(x.get(c) for c in columns) for x in row[field]]


def _properties(row: dict) -> list[tuple]:
    return [(k, *((v.get("min"), v.get("max"), None) if isinstance(v, dict) else (None, None, v) if isinstance(v, str) else (v, None, None)))
            for k, v in row["properties"].items() if v not in ("", None)]


def _requirements(row: dict) -> dict:
    """"Level 65, 34 Str, Dex 12" as a column each."""
    said = row["requirements"] or ""
    return {column: float(m[1] or m[2]) if (m := re.search(rf"([\d.]+) {short}|{short} ([\d.]+)", said)) else None
            for column, short in (("strength", "Str"), ("dexterity", "Dex"), ("intelligence", "Int"))}


def _stats(row: dict) -> list[tuple]:
    return [(name, value) for name, _, value in (x.strip().rpartition("=") for x in row["Stats"].split(";")) if name]


def _base_lines(row: dict) -> list[tuple]:
    lines = [("implicit", i["id"], i["text"]) for i in row["implicits"]] + [("skill", None, g) for g in row["grants"] or []]
    return [(n, *line) for n, line in enumerate(lines, 1)]


UNIQUE_LINES = {"implicit": "implicit", "explicit": "explicit", "grants_skills": "skill", "cultivated_mods": "cultivated",
                "some_copies": "some copies", "utility_lines": "utility", "hidden_lines": "hidden"}


def _unique_lines(row: dict) -> list[tuple]:
    lines = [(section, x if isinstance(x, str) else " ".join(map(str, x))) for field, section in UNIQUE_LINES.items() for x in row[field]]
    return [(n, *line) for n, line in enumerate(lines, 1)]


def _gem_levels(row: dict) -> list[tuple]:
    first = (1, row["req_level_1"], row["cost_1"], row["spirit_1"], row["dmg_mult_1"])
    last = (int(row["max_level"] or 1), row["req_level_max"], row["cost_max"], row["spirit_max"], row["dmg_mult_max"])
    return [first] if last[0] == 1 else [first, last]


def _gem_judge(row: dict) -> tuple[str, str | None]:
    why = removed.gem_gone(row)
    return ("no", why) if why else ("listed", None) if removed.gem_known(row) else ("unknown", row["data_status"])


def _base_judge(row: dict) -> tuple[str, str | None]:
    if removed.removed_base(row["name"]):
        return "no", "gone from the game in 1.0"
    return ("listed", None) if row["release_state"] == "released" else ("unknown", f"the client calls it {row['release_state']}")


def _unique_judge(row: dict) -> tuple[str, str | None]:
    return ("no", "Path of Building marks it as no longer obtainable") if row["name"].lower() in removed.uniques() else ("listed", None)


def _socketable_judge(row: dict) -> tuple[str, str | None]:
    return ("no", "gone from the game in 1.0") if removed.removed_base(row["Socketable"]) else ("listed", None)


def listed(row: dict) -> tuple[str, str | None]:
    return "listed", None


def unknown(row: dict) -> tuple[str, str | None]:
    return "unknown", "nobody publishes where monsters are placed"


def same(*names: str, **renamed: str) -> dict[str, str]:
    return {**{n: n for n in names}, **renamed}


SETS = {s.file: s for s in (
    Set("item-mods/mods.jsonl", "modifier", same("id", "affix", "domain", "family", "text", generation_type="kind", ilvl="item_level"), (
        Child("modifier_stat", lambda r: [(n, s["id"], s["min"], s["max"]) for n, s in enumerate(r["stats"], 1)]),
        Child("modifier_label", _lists(groups="group", mod_tags="tag", spawn_tags="rolls_on", essences="essence")),
        Child("pool_modifier", lambda r: [(p, r["tier_in_pool"].get(p), r["weight_in_pool"].get(p)) for p in r["pools"]])),
        source="repoe-poe2", judge=listed),
    Set("item-bases/bases.jsonl", "item_base",
        same("id", "name", "domain", "release_state", "drop_level", item_class="class", mod_pool="pool"), (
        Child("base_property", _properties), Child("base_line", _base_lines), Child("base_tag", lambda r: list(enumerate(r["tags"], 1)))), source="repoe-poe2", judge=_base_judge,
        more=lambda r: {k: r["requirements"].get(k) for k in ("level", "strength", "dexterity", "intelligence")} | dict(zip(("width", "height"), r["size"]))),
    Set("stonefist/changes.jsonl", "stonefist_change", same("id", "side", "comes_from", "was", "becomes"), (Child("stonefist_modifier", lambda r: [(m,) for m in r["modifiers"]]),), source="poe2db"),
    Set("item-mods/essences.md", "essence", same(Essence="name", Tier="tier", Target="target", Text="text"), (Child("essence_class", lambda r: [(c,) for c in r["Classes"].split(", ")]),),
        source="dat-export", more=lambda r: {"modifier_id": r["Mod"].strip("`") or None}),
    Set("item-mods/socketables.md", "socketable", same(Socketable="name", Type="type", Level="level", Limit="wear_limit", Target="target",
                                                       Grants="grants", Bonded="bonded"), source="repoe-poe2", judge=_socketable_judge),
    Set("uniques/uniques.jsonl", "unique_item",
        same("name", "slot", "level", "stats", "renamed_from", "flavour", "note", slug="id", base_type="base",
             change_0_5_to_1_0="change", released_in="league", source="url"),
        (Child("unique_line", _unique_lines), Child("unique_note", _parts(mechanics="mechanic", patch_notes_1_0="patch note", corrections="correction"))),
        source="pob-poe2", judge=_unique_judge, more=lambda r: {"class": r["item_class"], **_requirements(r)}),
    Set("build-stages/stages.tsv", "build_stage", same("id", "name", "from_level", "to_level", "level", "boss", "about")),
    Set("build-stages/steps.tsv", "level_step", same("level", "quest_points", "penalty")),
    Set("affinities/affinities.jsonl", "affinity", same("id", "name", "rank", "tag"), (Child("affinity_bonus", _parts(bonuses="")),), source="pob-poe2"),
    Set("skill-gems-1_0/gems.csv", "gem",
        same("name", "kind", "colour", "tier", "max_level", "family", "cast_time", "crit_chance", "cooldown", "uses", "pob_change",
             "data_status", name_1_0="name_now", id="game_id", gem_type="type", source="comes_from", attack_speed_mult="attack_speed",
             notes_1_0="patch_note", notes_detail="patch_note_text"),
        (Child("gem_level", _gem_levels), Child("gem_label", _parts(",", tags="tag", weapons="weapon", mechanics="mechanic"))), source="pob-poe2", judge=_gem_judge, more=lambda r: {"id": Path(r["file"]).stem}),
    Set("passives-1_0/passives.jsonl", "passive", same("name", "kind"),
        (Child("passive_line", _parts(stats="")), Child("passive_node", lambda r: [(i,) for i in r["ids"]])), source="pob-poe2", judge=listed),
    Set("passives-1_0/nodes.tsv", "tree_node", same("node", "name", "kind", "ascendancy"), source="pob-poe2", more=lambda r: {"now": 1}),
    Set("passive-tree-diff-0_5-to-1_0/changes.csv", "passive_change",
        same("change", "kind", "ascendancy", "name_old", "name_new", id="node"),
        (Child("passive_change_line", _parts(" | ", stats_old="old", stats_new="new"), ("from_version", "to_version", "node")),), source="pob-poe2", more=lambda r: {"from_version": "0.5", "to_version": "1.0.0"}),
    Set("atlas-passives-1_0/nodes.md", "atlas_passive", same(Id="id", Section="section", Name="name", Kind="kind"), (Child("atlas_passive_stat", _stats),),
        source="dat-export", more=lambda r: {"tree": re.sub(r" \(\d+ nodes?\)$", "", r["under"])}),
    Set("monsters-1_0/monsters.tsv", "monster",
        same("id", "name", "type", "life", "damage", "attack_ms", "speed", "armour", "evasion", "energy_shield", "spirit", range="reach"),
        (Child("monster_resist", _words("resistances", " ")),), source="dat-export", judge=unknown),
    Set("monsters-1_0/resistances.tsv", "resist_value", same("element", "rarity", "from_level", "value", resistance="resist_set"), source="dat-export"),
    Set("monsters-1_0/base-life.tsv", "monster_base", same("level", "life"), source="pob-poe2"),
    Set("world-areas-1_0/areas.tsv", "area", same("id", "name", "act", "level", "kind", "waypoint", "reach", parent_town="town"),
        (Child("area_link", _words("connections", ";")), Child("area_boss", _parts(";", bosses=""))), source="dat-export"),
    Set("keywords/keywords.jsonl", "keyword", same("id", "term", "text"), source="dat-export"),
    Set("game-constants-1_0/constants.md", "game_constant", same(Id="id", Value="value", Divisor="divisor"), source="dat-export"),
    Set("achievements-1_0/achievements.md", "achievement", same(Id="id", Name="name", Objective="objective", Needs="needs"), (Child("achievement_part", _parts(";", Items="")),), source="dat-export"),
    Set("wombgift-rates/rates.tsv", "wombgift_rate", same("kind", "gift", "item", "level", "value", "evidence", "basis"), source="dat-export"),
    Set("wombgift-tree/nodes.jsonl", "wombgift_node", same("id", "gift", "name", "kind", "icon", "start"), (
        Child("wombgift_line", _parts(text="")),
        Child("wombgift_effect", lambda r: list(r["effects"].items())), Child("wombgift_link", lambda r: [(n,) for n in r["links"]])), source="dat-export"),
    Set("atlas-tree/nodes.jsonl", "atlas_node", same("id", "tree", "name", "kind", "free", "needs", "x", "y", "icon"), (
        Child("atlas_option", lambda r: [(i, o["name"]) for i, o in enumerate(r["options"], 1)]),
        Child("atlas_line", lambda r: [(i, n, t) for i, said in enumerate((r["text"], *(o["text"] for o in r["options"]))) for n, t in enumerate(said, 1)]),
        Child("atlas_link", lambda r: [(n,) for n in r["links"]])), source="dat-export"),
    Set("hideout-decorations/decorations.tsv", "decoration", same("id", "name", "category", "paid", "variations", "picture"), (Child("decoration_model", lambda r: list(enumerate(filter(None, r["models"].split(";"))))),), source="dat-export"),
    Set("client-stats/stats.tsv", "client_stat", same("id", "semantic", "local", "weapon_local", "virtual", "not_for_minions"), source="dat-export"),
    Set("buffs/buffs.jsonl", "buff", same("id", "name", "text", "hidden", "ends_on_death", "merge_mode", "most", "category", "works_by", "from_skill", "count_stat", "most_stat"),
        (Child("buff_stat", lambda r: [(kind, n, s) for kind, found in r["stats"].items() for n, s in enumerate(found, 1)]),), source="dat-export"),
    Set("npc-dialogue/flags.tsv", "quest_flag", same("id"), source="dat-export"),
    Set("npc-dialogue/npcs.tsv", "npc", same("id", "name", "flag"), source="dat-export"),
    Set("npc-dialogue/lines.jsonl", "npc_line", same("id", "text", "script", npc="npc_id"),
        (Child("npc_line_flag", lambda r: [(kind, n, f) for kind, found in r["flags"].items() for n, f in enumerate(found, 1)]),), source="dat-export"),
    Set("conditions/conditions.jsonl", "condition", same("id", "name", "who", "rule", "setting", "label", keyword="keyword_id"), (
        Child("condition_enabler", _named("enablers", "id", "does", "amount", *THING, "line", "pob")), Child("condition_payoff", _named("payoffs", "id", *THING, "line", "pob"))), source="pob-poe2"),
    Set("passive-weights/weights.jsonl", "passive_weight", same("name", "change_kind", "method", "runs", "game_version", "pob_commit"),
        more=lambda r: {"node": int(r["key"]), "context": " ".join(r["context"]), "points": r["cost"]["points"], "dps_percent": r["delta"]["dps_pct"], "ehp_percent": r["delta"]["ehp_pct"]}),
    Set("skill-gems-1_0/lineage-levels.tsv", "lineage_level", same("name"), source="pob-poe2", more=lambda r: {"level": int(r["requires_level"]) if r["requires_level"].isdigit() else None}),
    Set("pob-facts/tree.jsonl", "pob_place", same("node"), (Child("pob_link", lambda r: [(c["id"], c.get("orbit")) for c in (r["place"].get("connections") or {}).values()], ("node",)),), source="pob-poe2",
        more=lambda r: {"group_id": r["place"].get("group"), "orbit": r["place"].get("orbit"), "orbit_index": r["place"].get("orbitIndex"), "client_id": r["place"].get("stringId")}),
    Set("pob-facts/tree-parts.jsonl", "pob_tree_part", same("part", "key"), source="pob-poe2"),
    Set("pob-facts/counted.jsonl", "pob_stat", same(stat="id"), (Child("pob_stat_condition", _parts(conditions="")),), source="pob-poe2"),
    Set("pob-facts/skills.jsonl", "pob_skill", same("id", "name", "kind", "attack", "forms", "slows"), (
        Child("pob_skill_level", lambda r: [(x["level"], x["needs"], x["damage"]) for x in r["levels"]]), Child("pob_skill_stat", lambda r: [(s,) for s in r["stats"]])), source="pob-poe2"),
    Set("pob-facts/gems.jsonl", "pob_gem", same("id", "name", "support", "tier", "family"), (
        Child("pob_gem_skill", lambda r: list(enumerate(r["skills"], 1))), Child("pob_gem_id", lambda r: [(i,) for i in r["game_ids"]])), source="pob-poe2"),
    Set("pob-facts/bases.jsonl", "pob_base", same("id", "name", "sockets", "attacks_per_second"), (Child("pob_base_hit", lambda r: [(h["type"], h["low"], h["high"]) for h in r["hits"]]),),
        source="pob-poe2", more=lambda r: {k: (r["flask"] or {}).get(k) for k in ("gives", "amount", "seconds", "charges_used", "charges")}),
    Set("pob-facts/uniques.jsonl", "unique_jewels", same("name", "jewels", "most", "most_of"), source="pob-poe2"),
    Set("pob-facts/spectres.jsonl", "spectre", same("id", "name"), source="pob-poe2"),
    Set("trade/stats.tsv", "trade_stat", same("text", stat="id"), (Child("trade_stat_kind", _words("kinds", ","), ("id", "text")),), source="pob-poe2"),
    Set("trade/items.tsv", "trade_item", same("type", "variant", group="group_name", unique="unique_name"), source="pob-poe2"),
)}
def keys(con: sqlite3.Connection, table: str) -> list[tuple[tuple[str, ...], str, tuple[str, ...]]]:
    """(columns, the table they point at, its columns) of each key of a table."""
    found: dict[int, list] = {}
    for r in con.execute(f'pragma foreign_key_list("{table}")'):
        found.setdefault(r[0], []).append(r)
    own = lambda t: tuple(r[1] for r in sorted(con.execute(f'pragma table_info("{t}")'), key=lambda r: r[5]) if r[5])  # noqa: E731
    return [(tuple(r[3] for r in rows), rows[0][2], tuple(r[4] for r in rows) if rows[0][4] else own(rows[0][2])) for _, rows in sorted(found.items())]


def indexed(con: sqlite3.Connection, table: str) -> list[tuple[str, ...]]:
    """The columns each index of a table starts with, the primary key among them."""
    out = [tuple(r[2] for r in con.execute(f'pragma index_info("{name}")')) for _, name, *_ in con.execute(f'pragma index_list("{table}")')]
    return out + [(r[1],) for r in con.execute(f'pragma table_info("{table}")') if r[5] == 1]


def index_keys(con: sqlite3.Connection) -> None:
    """An index on every key that has none, so that a row's rows elsewhere are found without reading that table."""
    for t, in con.execute("select name from sqlite_master where type = 'table' and name not like 'sqlite_%'").fetchall():
        for cols, to, _ in sorted(keys(con, t), key=lambda k: -len(k[0])):
            if to != "source" and not any(set(i[:len(cols)]) == set(cols) or len(cols) > 2 and i[:2] == cols[:2] for i in indexed(con, t)):   # two columns find a row's few parts
                con.execute(f'create index "{t}_by_{"_".join(cols)}" on "{t}" ({", ".join(f"{chr(34)}{c}{chr(34)}" for c in cols)})')


BESIDE = ("skill-gems-1_0/gems", "ascendancies", "trade/filters.json", "item-mods/pools")   # read by extras(), not as rows


def text(value) -> str:
    return "" if value is None else str(value)


def insert(con: sqlite3.Connection, table: str, columns: list[str], found: list) -> None:
    con.executemany(f'insert into "{table}" ({", ".join(f"{chr(34)}{c}{chr(34)}" for c in columns)}) values ({", ".join("?" * len(columns))})', found)


def load(con: sqlite3.Connection, s: Set, found: list[dict], source: int) -> None:
    """Put a file's rows in their table, each kept whole in `source_row`, and their parts in the tables beside it."""
    types = {r[1]: r[2] for r in con.execute(f'pragma table_info("{s.table}")')}
    keys = {r[3] for r in con.execute(f'pragma foreign_key_list("{s.table}")')}
    fields, main, parts, plain = [*s.fields.items()], [], [[] for _ in s.children], not s.file.endswith(".jsonl")
    for n, row in enumerate(found, 1):
        values = {c: None if (v := row.get(f)) is None or v == "" and (plain and types[c] != "TEXT" or c in keys) else v for f, c in fields} | s.more(row)
        if types.get("id") == "INTEGER":
            values["id"] = n
        if s.judge:
            values["obtainable"], values["why_not"] = s.judge(row)
        main.append([n, *values.values(), source])
        for mine, child in zip(parts, s.children):
            me = tuple(values[k] for k in child.key)
            mine += [(*me, *r) for r in child.split(row)]
    if main:
        insert(con, s.table, ["rowid", *values, "source_id"], main)
        insert(con, "source_row", ["table_name", "row", "record"], [(s.table, n, json.dumps(row, ensure_ascii=False)) for n, row in enumerate(found, 1)])
    for mine, child in zip(parts, s.children):
        insert(con, child.table, [r[1] for r in con.execute(f'pragma table_info("{child.table}")')], mine)


def unload(con: sqlite3.Connection, s: Set, where: str = "", args: tuple = ()) -> list[dict]:
    """Rows as the file holds them, all or those a condition picks. What other sources add to a table has no row in the file."""
    picked = f' and "row" in (select rowid from "{s.table}" where {where})' if where else ""
    found = con.execute(f'select record from source_row where table_name = ?{picked} order by "row"', (s.table, *args))
    return json.loads(f"[{','.join(r for r, in found)}]")


# ---------------------------------------------------------------- building
def sources(con: sqlite3.Connection, folder: Path) -> dict[str, int]:
    """The folder's sources, each a row of `source` -> its id."""
    import datasets
    front = folder / "README.md"
    version = re.search(r"^game_version: *(\S+)", front.read_text(encoding="utf-8"), re.M) if front.exists() else None
    stamp = folder / datasets.STAMP
    at = time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime((stamp if stamp.exists() else folder).stat().st_mtime))
    repos = {}
    for lock in datasets.VENDOR.glob("*.lock"):
        d = json.loads(lock.read_text(encoding="utf-8"))
        repos |= {s.get("name", lock.stem): s["repo"] for s in d.get("sources", [d])}
    out = {}
    for name in datasets.read(folder).get("built_from", ["ships with the toolkit"]):
        short, _, commit = name.partition("@")
        out[short] = con.execute('insert into "source" (name, url, version, game_version, fetched_at, command, dataset) values (?, ?, ?, ?, ?, ?, ?)',
                                 (short, repos.get(short, f"research/{short}" if short.startswith("raw/") else "this repository"), commit or None,
                                  version[1] if version else "unknown", at, datasets.BUILD.get(folder.name, "ships in Git"), folder.name)).lastrowid
    return out


def extras(con: sqlite3.Connection, ids: dict[str, dict[str, int]]) -> None:
    """What only pages and the filter list hold: a gem's lines, ascendancy passives, the trade site's filters, what essences and runes add to a pool."""
    for page in sorted((DATA / "item-mods" / "pools").glob("*.md")):
        n: dict[str, int] = defaultdict(int)
        for r in md_rows(page):
            way = re.sub(r"^special: |\s*\(\d+\)$", "", r["under"])
            if way != "essence" and not r["under"].startswith("special: "):
                continue
            n[way] += 1
            level, mod = r.get("ilvl", ""), re.search(r"`([^`]+)`", r.get("Mod") or r.get("Mod id") or "")
            con.execute("insert into pool_addition values (?, ?, ?, ?, ?, ?, ?)",
                        (page.stem, way, n[way], r.get("Essence") or r.get("Affix"), int(level) if level.isdigit() else None, mod and mod[1], r["Text"]))
    known = {i for i, in con.execute("select id from gem")}
    lines, facts = [], []
    for page in sorted((DATA / "skill-gems-1_0" / "gems").glob("*.md")):
        if page.stem not in known:
            continue
        section, level, n, told, piece, part, fact = "", 0, 0, [], 0, None, 0
        for line in page.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                m = re.fullmatch(r"## (?:Level (\d+)|Quality \(at 20%\)|What it sets off, at level (\d+) of its own)", line)
                if not m:
                    raise ValueError(f"{page.name}: the gem tables don't know the heading {line!r}")
                section, level, n, part = "level" if m[1] else "sets off" if m[2] else "quality", int(m[1] or m[2] or 0), 0, None
                piece = 0
            elif not section and line.startswith("> "):
                told.append(line[2:])
            elif not section and (m := re.match(r"- \*\*(.+?):\*\* (.*)", line)):
                fact += 1
                facts.append((page.stem, fact, m[1], m[2]))
            elif section and (m := re.fullmatch(r"\*(.+)\*", line)):
                piece, part = piece + 1, m[1]
            elif section and line.startswith("- "):
                n += 1
                lines.append((page.stem, section, level, n, piece, part, line[2:]))
        con.execute("update gem set description = ? where id = ?", ("\n".join(told) or None, page.stem))
    for target, in con.execute("select distinct target from socketable where target like '%[%'").fetchall():   # the client's own "[MartialWeapon|Martial Weapon]"
        con.execute("update or ignore socketable set target = ? where target = ?", (re.sub(r"\[[^\[\]|]*\|([^\]]*)\]", r"\1", target), target))
    con.executemany("insert into gem_line values (?, ?, ?, ?, ?, ?, ?)", lines)
    con.executemany("insert into gem_fact values (?, ?, ?, ?)", facts)
    for page in sorted((DATA / "ascendancies").glob("*.md")):
        if page.name == "README.md":
            continue
        body = page.read_text(encoding="utf-8")
        title = re.search(r"^# (.+)$", body, re.M)[1]
        con.execute("insert into ascendancy values (?)", (title,))
        for part in re.split(r"^## ", body, flags=re.M)[1:]:
            name, _, rest = part.partition("\n")
            i = con.execute("insert into passive (name, kind, ascendancy, obtainable, source_id) values (?, 'notable', ?, 'listed', ?)",
                            (name.strip(), title, ids.get("ascendancies", {}).get("pob-poe2"))).lastrowid
            con.executemany("insert into passive_line values (?, ?, ?)", [(i, n, t) for n, t in enumerate(re.findall(r"^- (.+)$", rest, re.M), 1)])
    filters = DATA / "trade" / "filters.json"
    if filters.exists():
        found = json.loads(filters.read_text(encoding="utf-8"))
        con.executemany("insert into trade_league values (?, ?)", enumerate(found["leagues"], 1))
        for name, f in found["filters"].items():
            con.execute("insert into trade_filter values (?, ?, ?, NULL)", (name, f["group"], f.get("text")))
            con.executemany("insert into trade_filter_option values (?, ?, ?, ?)", [(name, n, *o) for n, o in enumerate((f.get("options") or {}).items(), 1)])


NAMES = {   # tables that hold nothing but what others may point at -> the tables that comes from (with what a full one holds), and how
    "item_class": (("item_base",), "select distinct record ->> 'item_class', record ->> 'class_name' from source_row where table_name = 'item_base'"),
    "item_name": (("item_base", "unique_item", "gem", "essence", "trade_item where group_name = 'currency'"), "select name from item_base union select name from unique_item union select name from gem "
                  "union select name from essence union select type from trade_item union select unique_name from trade_item where unique_name != ''"),
    "pool": (("item_base", "pool_modifier"), "select pool from item_base where pool is not null union select pool from pool_modifier"),
    "resist_set": (("resist_value",), "select resist_set from resist_value"),
    "monster_name": (("monster",), "select name from monster"),
    "tree_node": (("passive_node", "passive_change"), "(node, now) select node, max(now) from (select node, 1 now from passive_node union all select node, 0 from passive_change) group by node"),
}


def link(con: sqlite3.Connection) -> None:
    """Turn the names a source uses for rows of other tables into keys. What fits nothing, or more than one, is written down in `unmatched`."""
    missed: list[tuple] = []
    said = lambda table, field: [(row, v) for row, v in con.execute(f"select \"row\", record ->> ? from source_row where table_name = ?", (f'$."{field}"', table)) if v]  # noqa: E731
    con.execute("insert into modifier (id, domain, kind, text, obtainable, source_id) select modifier_id, 'item', 'implicit', min(l.text), 'listed', min(source_id) "
                "from base_line l join item_base b on b.id = l.base_id where modifier_id is not null and modifier_id not in (select id from modifier) group by modifier_id")
    for table, (_, query) in NAMES.items():
        con.execute(f'insert or ignore into "{table}" {query}')

    con.execute("update essence_class set class = coalesce((select i.class from item_class i where i.name = essence_class.class), class)")
    bases = defaultdict(list)
    for name, i in con.execute("select name, id from item_base"):
        bases[name].append(i)
    for row, base in con.execute("select rowid, base from unique_item where base is not null").fetchall():
        if len(bases[base]) == 1:
            con.execute("update unique_item set base_id = ? where rowid = ?", (bases[base][0], row))
        else:
            missed.append(("unique_item", row, "base_id", base, f"{len(bases[base])} bases have this name"))
    con.execute("update unique_item set class = coalesce((select i.class from item_class i where i.name = unique_item.class), (select b.class from item_base b where b.id = base_id), "
                "nullif(class, ''))")

    emotion = {name.rpartition("Liquid ")[2]: name for name, in con.execute("select name from item_name where name like '%Liquid %' and name not like 'Ancient%'")}
    passives = defaultdict(list)
    for i, name in con.execute("select id, name from passive"):
        passives[name].append(i)
    ascendancies = {a for a, in con.execute("select name from ascendancy")}
    for i, words in said("passive", "anoint"):
        con.executemany("insert into passive_anoint values (?, ?, ?)", [(i, n, emotion.get(w, w)) for n, w in enumerate(json.loads(words), 1)])
    for i, words in said("passive", "needs"):
        for n, w in enumerate(words.split(", "), 1):
            row = con.execute("insert into passive_need values (?, ?, ?, ?)", (i, n, passives[w][0] if len(passives[w]) == 1 else None, w if w in ascendancies else None)).lastrowid
            if len(passives[w]) != 1 and w not in ascendancies:
                missed.append(("passive_need", row, "needs_id", w, f"{len(passives[w])} passives have this name"))

    areas = defaultdict(list)
    for i, name, act, kind in con.execute("select id, name, act, kind from area"):
        areas[name].append((i, f"Act {act}", "Map" if kind == "map" else ""))
    for row, words in said("monster", "areas"):
        monster, = con.execute("select id from monster where rowid = ?", (row,)).fetchone()
        for n, place in enumerate(words.split("; "), 1):
            name, where = re.fullmatch(r"(.*?)(?: \((.*)\))?", place).groups()
            fits = [a for a in areas[place] or areas[name] if where is None or place in areas or where in a[1:]]
            at = con.execute("insert into monster_area values (?, ?, ?, ?)", (monster, n, place, fits[0][0] if len(fits) == 1 else None)).lastrowid
            if len(fits) != 1 and place != "Found in Maps":
                missed.append(("monster_area", at, "area_id", place, f"{len(fits)} areas fit"))
    for row, words in said("decoration", "hideouts"):
        for name in words.split("; "):
            if len(areas[name]) == 1:
                con.execute("insert into decoration_hideout select id, ? from decoration where rowid = ?", (areas[name][0][0], row))
            else:
                missed.append(("decoration", row, "hideouts", name, f"{len(areas[name])} areas have this name"))
    if con.execute("select 1 from atlas_node limit 1").fetchone():   # only fetched when asked for
        for table in ("atlas_farm_node", "atlas_farm_pick"):
            con.execute(f"update {table} set node_id = (select id from atlas_node a where a.tree = {table}.tree and a.name = {table}.node "
                        f"and (select count(*) from atlas_node b where b.tree = a.tree and b.name = a.name) = 1)")
            missed += [(table, row, "node_id", node, f"the {tree} tree has no node of this name, or several")
                       for row, tree, node in con.execute(f"select rowid, tree, node from {table} where node_id is null")]
    con.executemany("insert into unmatched values (?, ?, ?, ?, ?)", missed)


def filled(con: sqlite3.Connection, table: str, base: str = "main") -> bool:
    """Whether a table has rows from everything it comes from. If not, a key to it proves nothing: this copy hasn't fetched that data, or a smaller set of it."""
    return all(con.execute(f'select 1 from {base}.{t} limit 1').fetchone() for t in NAMES.get(table, ((table,),))[0])


def fit(con: sqlite3.Connection) -> None:
    """Every key names a row that exists. One that doesn't is emptied, or its row left out where the key may not be empty; `unmatched` says which and why.
    A table that hasn't been fetched, or not from all it comes from, is no reason."""
    left_out, looked = [], set()
    while broken := {v for v in con.execute("pragma foreign_key_check").fetchall() if filled(con, v[2])} - looked:
        looked |= broken   # leaving a row out can leave others without theirs, so look again
        for table, row, parent, n in sorted(broken):
            columns = [r[3] for r in con.execute(f'pragma foreign_key_list("{table}")') if r[0] == n]
            may_be_empty = {r[1] for r in con.execute(f'pragma table_info("{table}")') if not r[3] and not r[5]}
            found = con.execute(f'select {", ".join(f"{chr(34)}{c}{chr(34)}" for c in columns)} from "{table}" where rowid = ?', (row,)).fetchone()
            if not found:
                continue
            said = " / ".join(map(text, found))
            if columns[-1] in may_be_empty:
                con.execute(f'update "{table}" set "{columns[-1]}" = null where rowid = ?', (row,))
            else:
                con.execute(f'delete from "{table}" where rowid = ?', (row,))
                left_out.append(f"{table}.{columns[-1]} {said!r} is not in {parent}")
            con.execute("insert or replace into unmatched values (?, ?, ?, ?, ?)", (table, row, columns[-1], said, f"not in {parent}" + ("" if columns[-1] in may_be_empty else ", so the row was left out")))
    if left_out:
        print(f"db.py: {len(left_out)} rows name something the game's data doesn't have and were left out: {'; '.join(left_out[:5])}", file=sys.stderr)


def weights(con: sqlite3.Connection) -> None:
    """craft_weight: every ordinary modifier of every pool, with its weight and where that comes from. A pool in play borrows what it lacks from the pool next to it."""
    if not (DATA / "item-mods/mods.jsonl").exists():
        return
    version = (con.execute("select game_version from source where name = 'repoe-poe2'").fetchone() or [None])[0]
    if mod_weights.COE.exists():
        page = ROOT / "research" / "raw" / mod_weights.COE.with_suffix(".md").name
        said = re.search(r"^game_version: *(\S+)", page.read_text(encoding="utf-8"), re.M) if page.exists() else None
        con.execute("insert into source (name, url, game_version, fetched_at, command, dataset) values ('R-0374', 'https://www.craftofexile.com', ?, ?, 'read by hand', ?)",
                    (said[1] if said else "unknown", mod_weights.COE.name[:10], mod_weights.COE.stem))
    lend = dict(con.execute("select pool, from_pool from craft_borrow"))
    in_play = {p for p, in con.execute("select distinct pool from item_base join craft_class on craft_class.class = item_base.class where pool is not null and in_play")}
    of, known = defaultdict(list), {i for i, in con.execute("select id from modifier")}
    for m in file_rows(DATA / "item-mods/mods.jsonl"):
        for pool in m["pools"]:
            of[pool].append(m)
    loaded = {pool: mod_weights.weigh(pool, rows_) for pool, rows_ in of.items()}
    for pool, rows_ in of.items():
        beside = lend.get(pool, "") if pool in in_play else ""
        near = {(m["generation_type"], m["family"], m["ilvl"]): loaded[beside][m["id"]][0] for m in of[beside] if m["id"] in loaded[beside]} if beside in loaded else {}
        for m in rows_:
            if m["id"] not in known or m["id"] not in loaded[pool]:
                continue
            weight, said = loaded[pool][m["id"]]
            other = near.get((m["generation_type"], m["family"], m["ilvl"])) if weight is None else None
            basis = "borrowed" if other else "none" if weight is None else "assumed" if "assumed" in said or "equal" in said else "community"
            con.execute("insert or ignore into craft_weight values (?, ?, ?, ?, ?, ?, ?)", (pool, m["id"], other or weight, basis, beside if other else None, version, said))


GAME_SQL = ("game.sql", "craft.sql", "farming.sql", "fights.sql", "gear.sql")   # all but the first carry their own rows


def source_files() -> dict[str, tuple[int, int]]:
    """Every file the game database is built from, with its size and time of change. This tool and the schema count too."""
    out = {}
    for path in [DATA / f for f in (*SETS, *BESIDE)] + [DATA / f.partition("/")[0] / "_source.json" for f in SETS] + [*(SCHEMA / f for f in GAME_SQL), *map(Path, (__file__, removed.__file__, mod_weights.__file__))]:
        with contextlib.suppress(OSError):
            stats = [e.stat() for e in os.scandir(path)] if path.is_dir() else [path.stat()]
            out[path.relative_to(ROOT).as_posix()] = (sum(s.st_size for s in stats), max((s.st_mtime_ns for s in stats), default=0))
    with contextlib.suppress(OSError):   # it can lie in the private folder
        out[mod_weights.COE.name] = (mod_weights.COE.stat().st_size, mod_weights.COE.stat().st_mtime_ns)
    return out


_busy = False   # while a build runs, what it asks other tools about must come from the files


def build() -> Path:
    """Build the game database from the files here, check every row, and put it in place at once."""
    global _busy
    FOLDER.mkdir(exist_ok=True)
    was = source_files()
    handle, name = tempfile.mkstemp(prefix="game.", suffix=".part", dir=FOLDER)
    os.close(handle)
    _busy = True
    try:
        with contextlib.closing(sqlite3.connect(name, isolation_level=None)) as con:
            con.execute("pragma journal_mode = off")
            con.execute("pragma synchronous = off")
            for name_ in GAME_SQL:
                con.executescript((SCHEMA / name_).read_text(encoding="utf-8"))
            con.execute("begin")
            ids: dict[str, dict[str, int]] = {}
            for s in SETS.values():
                if not (DATA / s.file).exists():
                    continue
                folder = s.file.partition("/")[0]
                if folder not in ids:
                    ids[folder] = sources(con, DATA / folder)
                rows_ = file_rows(DATA / s.file)
                load(con, s, rows_, ids[folder].get(s.source, min(ids[folder].values())))
                if unload(con, s) != rows_:
                    raise RuntimeError(f"data/{s.file} doesn't come back from the database as the file has it")
            if (DATA / "ascendancies").is_dir():
                ids["ascendancies"] = sources(con, DATA / "ascendancies")
            extras(con, ids)
            link(con)
            weights(con)
            fit(con)
            index_keys(con)
            con.executemany("insert into built_from values (?, ?, ?)", [(f, *v) for f, v in was.items()])
            con.execute("commit")
        forget()
        os.replace(name, GAME)
    finally:
        _busy = False
        with contextlib.suppress(OSError):
            os.remove(name)
    return GAME


def current() -> bool:
    """Whether the game database is here and was built from the files as they are now."""
    if not GAME.exists():
        return False
    try:
        with contextlib.closing(sqlite3.connect(f"{GAME.as_uri()}?mode=ro", uri=True)) as con:
            was, now = {f: (size, at) for f, size, at in con.execute("select file, size, changed from built_from")}, source_files()
            if mod_weights.COE.name not in now:   # another private folder, without these weights: what was read in from them stays
                was.pop(mod_weights.COE.name, None)
            return was == now
    except sqlite3.Error:
        return False


# ---------------------------------------------------------------- reading
class _Connection(sqlite3.Connection):
    """One that forget() can find again; a finished thread's own is dropped with it."""


_mine = threading.local()   # each thread's connection: threads that share one get each other's rows
_opened: weakref.WeakSet[_Connection] = weakref.WeakSet()
_opening = threading.RLock()
_checked = False   # whether the files were looked at since the start or the last forget()
_away = 0.0        # until then the files answer: the database couldn't be used, such as while another program on Windows holds the old one open
AWAY = 600         # seconds; a build is far too long to try again at every read


PASSES = re.compile(r"locked|busy|readonly|read-only|unable to open|disk I/O|disk is full|database or disk", re.I)


def game() -> sqlite3.Connection:
    """The game database, read-only and up to date: built first when it is missing or a file changed. Each thread has its own connection."""
    global _checked
    con = getattr(_mine, "con", None)
    if con in _opened:
        return con
    with _opening:
        if not _checked:
            if not current():
                build()
            _checked = True
        _mine.con = sqlite3.connect(f"{GAME.as_uri()}?mode=ro", uri=True, check_same_thread=False, factory=_Connection)
        _opened.add(_mine.con)
        return _mine.con


def forget() -> None:
    """Look at the files again on the next read. For a tool that has just written some."""
    global _checked, _away
    _away = 0.0
    with _opening:
        for con in list(_opened):
            con.close()
        _opened.clear()
        _checked = False


def _set(path: Path) -> Set | None:
    """The set of a data file of this copy; None for any other file."""
    with contextlib.suppress(ValueError):
        return SETS.get(Path(path).resolve().relative_to(DATA.resolve()).as_posix())
    return None


def _read(path: Path, where: str = "", args: tuple = ()) -> list[dict] | None:
    """From the database, or None when the file has to answer."""
    global _away
    s = _set(path)
    if s is None and path.resolve().is_relative_to(DATA.resolve()):
        raise LookupError(f"no table holds {path.name}: add it to SETS in tools/db.py, or read what holds the same facts (python tools/db.py tables)")
    if s is None or _busy:
        return None
    if not Path(path).exists():
        raise FileNotFoundError(2, "This game table isn't in this copy yet; python tools/setup_toolkit.py brings all of them", str(path))
    if time.monotonic() < _away:
        return None
    try:
        return unload(game(), s, where, args)
    except (sqlite3.Error, OSError) as e:
        if isinstance(e, sqlite3.Error) and not PASSES.search(str(e)):
            raise   # a missing table or column, or a broken database, is a fault to mend: the files would hide it
        # A full, locked or read-only disk must not cost the answer, and the files hold the same rows.
        _away = time.monotonic() + AWAY
        print(f"db.py: reading {Path(path).name} and what follows from the files, because the database can't be used ({e})", file=sys.stderr)
        return None


@functools.cache
def _owner(table: str) -> str:
    """The first column of a table beside another, which names the row it belongs to."""
    with contextlib.closing(sqlite3.connect(":memory:")) as con:
        con.executescript((SCHEMA / "game.sql").read_text(encoding="utf-8"))
        return con.execute("select name from pragma_table_info(?) where cid = 0", (table,)).fetchone()[0]


def rows(path: Path | str, part: tuple[str, str, str] | None = None) -> list[dict]:
    """Every row of a data file, as the file holds it. `part` (table, column, value) spares the database the rows without such a row in
    a table beside it, such as the modifiers of one pool. The file ignores it, so the caller still checks."""
    if part:
        table, column, value = part
        found = _read(Path(path), f'id in (select "{_owner(table)}" from "{table}" where "{column}" = ?)', (value,))
    else:
        found = _read(Path(path))
    return file_rows(Path(path)) if found is None else found


def where(path: Path | str, **wanted: str) -> list[dict]:
    """The rows whose fields have these values. Upper and lower case count as the same, as people type names."""
    s = _set(Path(path))
    columns = {f: c.partition(":")[0] for f, c in s.fields.items()} if s else {}
    if set(wanted) <= set(columns):
        found = _read(Path(path), " and ".join(f'"{columns[f]}" = ? collate nocase' for f in wanted), tuple(wanted.values()))
        if found is not None:
            return found
    return [r for r in rows(path) if all(str(r.get(f)).lower() == str(v).lower() for f, v in wanted.items())]


# ---------------------------------------------------------------- the command
def version(dataset: str) -> str:
    """The game version a dataset in data/ says it describes: version("uniques")."""
    found = game().execute("select game_version from source where dataset = ? limit 1", (dataset,)).fetchone()
    return found[0] if found else "unknown"


def tables(con: sqlite3.Connection) -> list[tuple[str, int]]:
    names = [n for n, in con.execute("select name from sqlite_master where type = 'table' and name not like 'sqlite_%' order by rowid")]
    return [(n, con.execute(f'select count(*) from "{n}"').fetchone()[0]) for n in names]


def about(table: str, schema: Path | None = None, whole: bool = False) -> str:
    """The first line above a table in its schema, or all that is said there."""
    m = re.search(rf'((?:^-- .*\n)+)CREATE TABLE "{re.escape(table)}"', (schema or SCHEMA / "game.sql").read_text(encoding="utf-8"), re.M)
    said = [line[3:] for line in m[1].splitlines()] if m else [""]
    return "\n".join(said) if whole else said[0]


def show_query(con: sqlite3.Connection, query: str, limit: int) -> None:
    con.execute("pragma query_only = on")
    try:
        cursor = con.execute(query)
        found = cursor.fetchmany(limit + 1)
    except sqlite3.Error as e:
        raise SystemExit(f"{e}. `tables` lists the tables, `tables <name>` the columns of one") from None
    print("\t".join(d[0] for d in cursor.description or []))
    print("\n".join("\t".join(text(v).replace("\n", " / ") for v in r) for r in found[:limit]))
    if len(found) > limit:
        print(f"... more than {limit} rows; narrow it down or give --limit")


def links(con: sqlite3.Connection, table: str) -> list[str]:
    """How a table connects, a line for each key: what it points at and what points at it, with how many rows really do."""
    out = []
    for t, _ in tables(con):
        for cols, to, there in keys(con, t):
            if table in (t, to):
                n = con.execute(f'select count(*) from "{t}" where ' + " and ".join(f'"{c}" is not null' for c in cols)).fetchone()[0]
                out.append(f"  {'points at' if t == table else 'reached by'}: {t}.{', '.join(cols)} -> {to}.{', '.join(there)} ({n:,} rows)")
    return sorted(out)


def show_tables(con: sqlite3.Connection, schema: Path, table: str | None) -> None:
    if not table:
        for name, n in tables(con):
            print(f"{name:<17} {n:>7,}  {about(name, schema)}")
        return
    columns = list(con.execute(f'pragma table_info("{table}")'))
    if not columns:
        raise SystemExit(f"no table {table}. The tables: {', '.join(n for n, _ in tables(con))}")
    example = con.execute(f'select * from "{table}" limit 1').fetchone() or [None] * len(columns)
    print(about(table, schema, whole=True), *(f"  {c[1]:<16} {c[2]:<8} {text(v)[:90]!r}" for c, v in zip(columns, example)), *links(con, table), sep="\n")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("build", help="build the game database again now")
    t = sub.add_parser("tables", help="the tables, or one table's columns")
    t.add_argument("table", nargs="?")
    q = sub.add_parser("sql", help="read anything with a select")
    q.add_argument("query")
    q.add_argument("--limit", type=int, default=50, help="rows shown (default 50)")
    a = p.parse_args()
    if a.cmd == "build":
        started = time.time()
        build()
        print(f"built   {GAME.relative_to(ROOT).as_posix()} in {time.time() - started:.1f} s: {sum(n for _, n in tables(game())):,} rows")
    elif a.cmd == "sql":
        show_query(game(), a.query, a.limit)
    elif a.cmd == "tables":
        show_tables(game(), SCHEMA / "game.sql", a.table)
    else:
        ready = current()
        show_tables(game(), SCHEMA / "game.sql", None)
        print("Up to date." if ready else "It was missing or behind its files, so it has just been built.")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
