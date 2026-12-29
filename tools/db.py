#!/usr/bin/env python3
"""The one way tools read the toolkit's data: SQLite databases in db/, built from files and never edited.

  python tools/db.py                       what is in the databases, and whether they are up to date
  python tools/db.py build                 build db/game.sqlite again now (it also happens by itself when its files change)
  python tools/db.py tables [<table>]      the tables, or one table's columns with an example row
  python tools/db.py sql "<select ...>"    read anything: python tools/db.py sql "select name, life from monster where life > 2000"

For tools:
  db.rows(path)                every row of a data file such as data/item-mods/mods.jsonl, as that file holds it
  db.where(path, name="...")   only the rows with that value in a column's field, without reading the rest
  db.game()                    a read-only connection for a query of your own

db/game.sqlite holds the game's data (schema/game.sql, decision 0030). Its columns are for searching, and `record` keeps each
source row whole. A path outside this copy's data/ (a test's own folder) is read from the file.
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
import time
from pathlib import Path
from typing import Callable, NamedTuple

ROOT = Path(__file__).resolve().parent.parent
DATA, SCHEMA, FOLDER = ROOT / "data", ROOT / "schema", ROOT / "db"
GAME = FOLDER / "game.sqlite"


class Child(NamedTuple):
    """A table with several rows for each row of the set."""
    table: str
    split: Callable[[dict], list[tuple]]   # row -> its rows there, without the first column, which names the row they belong to


class Set(NamedTuple):
    """One data file and the table its rows go in. The table's `record` column keeps each row whole; the others are for searching."""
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
    import obtainable
    why = obtainable.gem_gone(row)
    return ("no", why) if why else ("listed", None) if obtainable.gem_known(row) else ("unknown", row["data_status"])


def _base_judge(row: dict) -> tuple[str, str | None]:
    import obtainable
    if obtainable.removed_base(row["name"]):
        return "no", "gone from the game in 1.0"
    return ("listed", None) if row["release_state"] == "released" else ("unknown", f"the client calls it {row['release_state']}")


def _unique_judge(row: dict) -> tuple[str, str | None]:
    import obtainable
    return ("no", "Path of Building marks it as no longer obtainable") if row["name"].lower() in obtainable.uniques()[1] else ("listed", None)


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
        same("id", "name", "class_name", "domain", "release_state", "drop_level", item_class="class", mod_pool="pool", properties="properties:json"), (
        Child("base_line", _base_lines), Child("base_tag", lambda r: list(enumerate(r["tags"], 1)))), source="repoe-poe2", judge=_base_judge,
        more=lambda r: {k: r["requirements"].get(k) for k in ("level", "strength", "dexterity", "intelligence")} | dict(zip(("width", "height"), r["size"]))),
    Set("item-mods/essences.md", "essence", same(Essence="name", Tier="tier", Target="target", Classes="classes", Mod="modifier_id", Text="text"),
        source="dat-export", more=lambda r: {"modifier_id": r["Mod"].strip("`")}),
    Set("item-mods/socketables.md", "socketable", same(Socketable="name", Type="type", Level="level", Limit="wear_limit", Target="target",
                                                       Grants="grants", Bonded="bonded"), source="repoe-poe2", judge=listed),
    Set("uniques/uniques.jsonl", "unique_item",
        same("name", "slot", "level", "requirements", "stats", "renamed_from", "flavour", "note", slug="id", item_class="class", base_type="base",
             change_0_5_to_1_0="change", released_in="league", source="url", mechanics="mechanics:json", patch_notes_1_0="notes:json",
             corrections="corrections:json"), (Child("unique_line", _unique_lines),), source="pob-poe2", judge=_unique_judge),
    Set("skill-gems-1_0/gems.csv", "gem",
        same("name", "kind", "colour", "tier", "max_level", "tags", "weapons", "family", "cast_time", "crit_chance", "cooldown", "uses", "pob_change",
             "data_status", "mechanics", name_1_0="name_now", id="game_id", gem_type="type", source="comes_from", attack_speed_mult="attack_speed",
             notes_1_0="patch_note", notes_detail="patch_note_text"),
        (Child("gem_level", _gem_levels),), source="pob-poe2", judge=_gem_judge, more=lambda r: {"id": Path(r["file"]).stem}),
    Set("passives-1_0/passives.jsonl", "passive", same("name", "kind", "needs", stats="text:json", anoint="anoint:json"),
        (Child("passive_node", lambda r: [(i,) for i in r["ids"]]),), source="pob-poe2", judge=listed),
    Set("passive-tree-diff-0_5-to-1_0/changes.csv", "passive_change",
        same("change", "what_changed", "kind", "ascendancy", "name_old", "name_new", id="node", stats_old="text_old", stats_new="text_new"),
        source="pob-poe2", more=lambda r: {"from_version": "0.5", "to_version": "1.0.0"}),
    Set("atlas-passives-1_0/nodes.md", "atlas_passive", same(Id="id", Section="section", Name="name", Kind="kind", Stats="stats"),
        source="dat-export", more=lambda r: {"tree": re.sub(r" \(\d+ nodes?\)$", "", r["under"])}),
    Set("monsters-1_0/monsters.tsv", "monster",
        same("id", "name", "type", "life", "damage", "attack_ms", "speed", "armour", "evasion", "energy_shield", "spirit", "areas", range="reach"),
        (Child("monster_resist", _words("resistances", " ")),), source="dat-export", judge=unknown),
    Set("monsters-1_0/resistances.tsv", "resist_value", same("element", "rarity", "from_level", "value", resistance="resist_set"), source="dat-export"),
    Set("monsters-1_0/base-life.tsv", "monster_base", same("level", "life"), source="pob-poe2"),
    Set("world-areas-1_0/areas.tsv", "area", same("id", "name", "act", "level", "kind", "waypoint", "bosses", "reach", parent_town="town"),
        (Child("area_link", _words("connections", ";")),), source="dat-export"),
    Set("keywords/keywords.jsonl", "keyword", same("id", "term", "text"), source="dat-export"),
    Set("game-constants-1_0/constants.md", "game_constant", same(Id="id", Value="value", Divisor="divisor"), source="dat-export"),
    Set("achievements-1_0/achievements.md", "achievement", same(Id="id", Name="name", Objective="objective", Needs="needs", Items="parts"), source="dat-export"),
    Set("wombgift-rates/rates.tsv", "wombgift_rate", same("kind", "gift", "item", "level", "value", "evidence", "basis"), source="dat-export"),
    Set("wombgift-tree/nodes.jsonl", "wombgift_node", same("id", "gift", "name", "kind", "icon", "start", text="text:json"), (
        Child("wombgift_effect", lambda r: list(r["effects"].items())), Child("wombgift_link", lambda r: [(n,) for n in r["links"]])), source="dat-export"),
    Set("atlas-tree/nodes.jsonl", "atlas_node", same("id", "tree", "name", "kind", "free", "needs", "x", "y", "icon", text="text:json"), (
        Child("atlas_option", lambda r: [(i, o["name"], json.dumps(o["text"], ensure_ascii=False)) for i, o in enumerate(r["options"], 1)]),
        Child("atlas_link", lambda r: [(n,) for n in r["links"]])), source="dat-export"),
    Set("hideout-decorations/decorations.tsv", "decoration", same("id", "name", "category", "paid", "variations", "hideouts", "picture", "models"), source="dat-export"),
    Set("trade/stats.tsv", "trade_stat", same("text", "kinds", stat="id"), source="pob-poe2"),
    Set("trade/items.tsv", "trade_item", same("type", "variant", group="group_name", unique="unique_name"), source="pob-poe2"),
)}
OWNER = {"modifier_stat": "modifier_id", "modifier_label": "modifier_id", "pool_modifier": "modifier_id", "base_line": "base_id", "base_tag": "base_id",
         "unique_line": "unique_id", "gem_level": "gem_id", "passive_node": "passive_id", "monster_resist": "monster_id", "area_link": "area_id",
         "wombgift_effect": "node_id", "wombgift_link": "node_id", "atlas_option": "node_id", "atlas_link": "node_id"}
BESIDE = ("skill-gems-1_0/gems", "ascendancies", "trade/filters.json")   # read by extras(), not as rows


def text(value) -> str:
    return "" if value is None else str(value)


def insert(con: sqlite3.Connection, table: str, columns: list[str], found: list) -> None:
    con.executemany(f'insert into "{table}" ({", ".join(f"{chr(34)}{c}{chr(34)}" for c in columns)}) values ({", ".join("?" * len(columns))})', found)


def load(con: sqlite3.Connection, s: Set, found: list[dict], source: int) -> None:
    """Put a file's rows in their table, each kept whole in `record`, and their parts in the tables beside it."""
    types = {r[1]: r[2] for r in con.execute(f'pragma table_info("{s.table}")')}
    fields = [(f, *c.partition(":")[::2]) for f, c in s.fields.items()]
    main, parts, plain = [], [[] for _ in s.children], not s.file.endswith(".jsonl")
    for n, row in enumerate(found, 1):
        values = {c: None if (v := row.get(f)) is None or plain and v == "" and types[c] != "TEXT" else json.dumps(v, ensure_ascii=False) if kind else v
                  for f, c, kind in fields} | s.more(row)
        if types.get("id") == "INTEGER":
            values["id"] = n
        if s.judge:
            values["obtainable"], values["why_not"] = s.judge(row)
        main.append([*values.values(), source, json.dumps(row, ensure_ascii=False)])
        for mine, child in zip(parts, s.children):
            mine += [(values["id"], *r) for r in child.split(row)]
    if main:
        insert(con, s.table, [*values, "source_id", "record"], main)
    for mine, child in zip(parts, s.children):
        insert(con, child.table, [r[1] for r in con.execute(f'pragma table_info("{child.table}")')], mine)


def unload(con: sqlite3.Connection, s: Set, where: str = "", args: tuple = ()) -> list[dict]:
    """Rows as the file holds them, all or those a condition picks. An ascendancy's passives have no row in the file."""
    found = con.execute(f'select record from "{s.table}" where record is not null{" and " + where if where else ""} order by rowid', args)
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
        out[short] = con.execute('insert into "source" (name, url, version, game_version, fetched_at, command) values (?, ?, ?, ?, ?, ?)',
                                 (short, repos.get(short, f"research/{short}" if short.startswith("raw/") else "this repository"), commit or None,
                                  version[1] if version else "unknown", at, datasets.BUILD.get(folder.name, "ships in Git"))).lastrowid
    return out


def extras(con: sqlite3.Connection, ids: dict[str, dict[str, int]]) -> None:
    """What only pages and the filter list hold: a gem's lines, ascendancy passives, the trade site's filters."""
    known = {i for i, in con.execute("select id from gem")}
    lines, facts = [], []
    for page in sorted((DATA / "skill-gems-1_0" / "gems").glob("*.md")):
        if page.stem not in known:
            continue
        level, n, told = None, 0, []
        for line in page.read_text(encoding="utf-8").splitlines():
            if m := re.match(r"## (?:Level (\d+)|Quality)", line):
                level, n = int(m[1] or 0), 0
            elif line.startswith("## "):
                level = None
            elif line.startswith("> ") and level is None:
                told.append(line[2:])
            elif (m := re.match(r"- \*\*(.+?):\*\* (.*)", line)) and level is None:
                facts.append((page.stem, sum(f[0] == page.stem for f in facts[-40:]) + 1, m[1], m[2]))
            elif line.startswith("- ") and level is not None:
                n += 1
                lines.append((page.stem, level, n, line[2:]))
        con.execute("update gem set description = ? where id = ?", ("\n".join(told) or None, page.stem))
    con.executemany("insert into gem_line values (?, ?, ?, ?)", lines)
    con.executemany("insert into gem_fact values (?, ?, ?, ?)", facts)
    for page in sorted((DATA / "ascendancies").glob("*.md")):
        if page.name == "README.md":
            continue
        body = page.read_text(encoding="utf-8")
        title = re.search(r"^# (.+)$", body, re.M)[1]
        for part in re.split(r"^## ", body, flags=re.M)[1:]:
            name, _, rest = part.partition("\n")
            con.execute("insert into passive (name, kind, ascendancy, text, obtainable, source_id) values (?, 'notable', ?, ?, 'listed', ?)",
                        (name.strip(), title, json.dumps(re.findall(r"^- (.+)$", rest, re.M), ensure_ascii=False), ids.get("ascendancies", {}).get("pob-poe2")))
    filters = DATA / "trade" / "filters.json"
    if filters.exists():
        for name, f in json.loads(filters.read_text(encoding="utf-8"))["filters"].items():
            con.execute("insert into trade_filter values (?, ?, ?, ?, NULL)", (name, f["group"], f.get("text"), json.dumps(f.get("options"), ensure_ascii=False)))


def weights(con: sqlite3.Connection) -> None:
    """craft_weight: every ordinary modifier of every pool that is in play, with its weight and where that comes from."""
    if not (DATA / "item-mods/mods.jsonl").exists():
        return
    import mods   # it reads this module
    version = (con.execute("select game_version from source where name = 'repoe-poe2'").fetchone() or [None])[0]
    lend = dict(con.execute("select pool, from_pool from craft_borrow"))
    pools = [p for p, in con.execute("select distinct pool from item_base join craft_class on craft_class.class = item_base.class where pool is not null and in_play")]
    loaded, known = {p: mods.load(p) for p in {*pools, *lend.values()}}, {i for i, in con.execute("select id from modifier")}
    for pool in pools:
        near = {(m["generation_type"], m["family"], m["ilvl"]): m["weight"] for m in loaded.get(lend.get(pool, ""), ())}
        con.executemany("insert or ignore into craft_weight values (?, ?, ?, ?, ?, ?)", [
            (pool, m["id"], m["weight"], "assumed" if "assumed" in m["weight_source"] or "equal" in m["weight_source"] else "community", None, version) if m["weight"] is not None else
            (pool, m["id"], w, "borrowed", lend[pool], version) if (w := near.get((m["generation_type"], m["family"], m["ilvl"]))) else
            (pool, m["id"], None, "none", None, version) for m in loaded[pool] if m["id"] in known])


GAME_SQL = ("game.sql", "craft.sql", "farming.sql")   # the last two carry their own rows


def source_files() -> dict[str, tuple[int, int]]:
    """Every file the game database is built from, with its size and time of change. This tool and the schema count too."""
    out = {}
    for path in [DATA / f for f in (*SETS, *BESIDE)] + [DATA / f.partition("/")[0] / "_source.json" for f in SETS] + [*(SCHEMA / f for f in GAME_SQL), Path(__file__)]:
        with contextlib.suppress(OSError):
            stats = [e.stat() for e in os.scandir(path)] if path.is_dir() else [path.stat()]
            out[path.relative_to(ROOT).as_posix()] = (sum(s.st_size for s in stats), max((s.st_mtime_ns for s in stats), default=0))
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
            weights(con)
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
            return {f: (size, at) for f, size, at in con.execute("select file, size, changed from built_from")} == source_files()
    except sqlite3.Error:
        return False


# ---------------------------------------------------------------- reading
@functools.cache
def game() -> sqlite3.Connection:
    """The game database, read-only and up to date: built first when it is missing or a file changed."""
    if not current():
        build()
    return sqlite3.connect(f"{GAME.as_uri()}?mode=ro", uri=True, check_same_thread=False)


def forget() -> None:
    """Look at the files again on the next read. For a tool that has just written some."""
    if game.cache_info().currsize:
        game().close()
    game.cache_clear()


def _set(path: Path) -> Set | None:
    """The set of a data file of this copy; None for any other file."""
    with contextlib.suppress(ValueError):
        return SETS.get(Path(path).resolve().relative_to(DATA.resolve()).as_posix())
    return None


def _read(path: Path, where: str = "", args: tuple = ()) -> list[dict] | None:
    """From the database, or None when the file has to answer."""
    s = _set(path)
    if s is None or _busy:
        return None
    if not Path(path).exists():
        raise FileNotFoundError(2, "No such file or directory", str(path))
    try:
        return unload(game(), s, where, args)
    except (sqlite3.Error, OSError) as e:   # a full or read-only disk must not cost the answer
        print(f"db.py: reading {Path(path).name} from its file, because the database can't be used ({e})", file=sys.stderr)
        return None


def rows(path: Path | str, part: tuple[str, str, str] | None = None) -> list[dict]:
    """Every row of a data file, as the file holds it. `part` (table, column, value) spares the database the rows without such a row in
    a table beside it, such as the modifiers of one pool. The file ignores it, so the caller still checks."""
    if part:
        table, column, value = part
        found = _read(Path(path), f'id in (select "{OWNER[table]}" from "{table}" where "{column}" = ?)', (value,))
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
def tables(con: sqlite3.Connection) -> list[tuple[str, int]]:
    names = [n for n, in con.execute("select name from sqlite_master where type = 'table' and name not like 'sqlite_%' order by rowid")]
    return [(n, con.execute(f'select count(*) from "{n}"').fetchone()[0]) for n in names]


def about(table: str, schema: Path | None = None) -> str:
    """The sentence above a table in its schema."""
    m = re.search(rf'((?:^-- .*\n)+)CREATE TABLE "{re.escape(table)}"', (schema or SCHEMA / "game.sql").read_text(encoding="utf-8"), re.M)
    return m[1].splitlines()[0][3:] if m else ""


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


def show_tables(con: sqlite3.Connection, schema: Path, table: str | None) -> None:
    if not table:
        for name, n in tables(con):
            print(f"{name:<17} {n:>7,}  {about(name, schema)}")
        return
    columns = list(con.execute(f'pragma table_info("{table}")'))
    if not columns:
        raise SystemExit(f"no table {table}. The tables: {', '.join(n for n, _ in tables(con))}")
    example = con.execute(f'select * from "{table}" limit 1').fetchone() or [None] * len(columns)
    print(about(table, schema), *(f"  {c[1]:<16} {c[2]:<8} {text(v)[:90]!r}" for c, v in zip(columns, example)), sep="\n")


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
