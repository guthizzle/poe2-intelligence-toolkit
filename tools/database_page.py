#!/usr/bin/env python3
"""Writes the toolkit's databases out for the Database section of the owner's app, because a page can't open a database itself.

  python tools/database_page.py              write what changed (tools/task.py finish does it too, at most once an hour)
  python tools/database_page.py --all        write every table again, also game tables that are no newer than those there
  python tools/database_page.py --stale 60   do nothing when the last run is under 60 minutes ago

It writes app/database/ in the private folder (tools/paths.py), never into Git:
  index.json                 the tables with their columns, groups, sources and number of rows
  names.json.gz              every name, for the search over all tables
  <table>.json.gz            its rows, column by column
  <table>.links.json.gz      how many rows of other tables belong to each row
  <table>.saved.json.gz      each row whole, as it was saved
Titles, groups and which tables belong together: projects/database-viewer/tables.json. A table without an entry still shows.

A game table is replaced only by one from a newer download, and never by one that lost more than a tenth of its rows, so a copy with
fewer tables can't empty the owner's page. --all replaces older ones too, but keeps the second rule.
"""
from __future__ import annotations

import argparse
import contextlib
import gzip
import hashlib
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import metrics  # noqa: E402
import paths  # noqa: E402
import record_keys  # noqa: E402
import records  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "projects" / "database-viewer" / "tables.json"
FORMAT = 1                                        # change it when the files' shape changes: everything is then written again
ASIDE = {"record", "save", "line"}                # columns that go in the .saved file, not in the table
WHEN = re.compile(r"(\d{4}-\d\d-\d\d)(?:[T ](\d\d:\d\d)(?::\d\d(?:\.\d+)?)?(?:Z| UTC|\+00:00)?)?")
MARKED = re.compile(r"\[(?!DNT)(?:[^\[\]|]*\|)?([^\[\]|]+)\]")   # the client's marks round a keyword: [Critical|Critical Hits] is read as Critical Hits
MAY_LOSE = 0.1


def folder() -> Path:
    return paths.private("app", "database")


def plan() -> dict:
    p = json.loads(PLAN.read_text(encoding="utf-8"))
    p["tables"] = {t: spec for g in p["groups"] for t, spec in g["tables"].items()}
    return p


def words(name: str) -> str:
    name = name.replace("_", " ")
    return name[:1].upper() + name[1:]


# ---------------------------------------------------------------- one table
def flat(v: object) -> str:
    return v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)


def opened(v: str) -> str | None:
    """A list or a set of fields kept as JSON, as lines of text; None for anything else."""
    with contextlib.suppress(ValueError):
        d = json.loads(v)
        if isinstance(d, list):
            return "\n".join(flat(x) for x in d)
        if isinstance(d, dict):
            return "\n".join(f"{words(k)}: {flat(x)}" for k, x in d.items() if x not in (None, "", [], {}))
    return None


def stamp(v: str) -> str:
    day, at = WHEN.fullmatch(v).groups()
    return f"{day}T{at}Z" if at else day


def column(values: list, marked: bool = False) -> tuple[str, list]:
    """A column's kind (number, time, text) and its values, tidied. An empty text is no value. `marked`: it may hold the client's marks."""
    values = [None if v == "" else v for v in values]
    there = [v for v in values if v is not None]
    if there and all(isinstance(v, (int, float)) for v in there):
        return "number", values
    values = [None if v is None else str(v) for v in values]
    there = [v for v in values if v is not None]
    if there and all(WHEN.fullmatch(v) for v in there):
        return "time", [v and stamp(v) for v in values]
    if there and all(v[0] in "[{" for v in there):
        lines = [v and opened(v) for v in values]
        if all(a is not None for a, v in zip(lines, values) if v is not None):
            values = [a or None for a in lines]
    if marked:
        values = [v and MARKED.sub(r"\1", v) for v in values]
    return "text", values


def packed(values: list) -> list | dict:
    """Text that repeats is written once: {"d": the different values, "i": which one each row has}."""
    different = list(dict.fromkeys(values))
    if len(different) * 2 > len(values) or not any(isinstance(v, str) for v in different):
        return values
    at = {v: n for n, v in enumerate(different)}
    return {"d": different, "i": [at[v] for v in values]}


# A key table of the records database -> the table and column it stands for: the game's, or the one about such a thing.
KEYS_OF = {**record_keys.GAME, **{here: tuple(columns[0].split(".")) for here, columns in record_keys.SAVED.items()}}
WHOLE = {k.table for k in records.KINDS.values()}   # tables with a row for each saved row


class Table:
    def __init__(self, con: sqlite3.Connection, base: str, name: str, spec: dict):
        self.base, self.name, self.spec = base, name, spec
        info = list(con.execute(f'pragma {base}.table_info("{name}")'))
        own = [r[1] for r in info]
        self.columns = [c for c in own if c not in ASIDE] + list(spec.get("add", {}))
        want = ", ".join([f't."{c}"' for c in own if c not in ASIDE] + [f"{sql}" for sql in spec.get("add", {}).values()])
        join = spec.get("join", "") if base == "records" else re.sub(r"join (?!game\.)", "join game.", spec.get("join", ""))
        order = f't."{spec["newest"]}" desc, t.rowid desc' if spec.get("newest") in own else "t.rowid"
        found = con.execute(f'select t.rowid, {want} from {base}."{name}" t {join} order by {order}').fetchall()
        self.rowids = [r[0] for r in found]
        self.raw = dict(zip(self.columns, map(list, zip(*(r[1:] for r in found))))) if found else {c: [] for c in self.columns}
        self.rows = len(found)
        tidy = {c: column(v, base == "game") for c, v in self.raw.items()}
        self.kinds, self.values = {c: k for c, (k, _) in tidy.items()}, {c: v for c, (_, v) in tidy.items()}
        keys = [r[1] for r in info if r[5]]
        self.key = next((c for c in (keys if len(keys) == 1 else []) + ["id"] if c in own and c not in ASIDE and None not in self.raw[c]
                         and len(set(self.raw[c])) == self.rows), None)
        # A key of several columns is a part's: it says its row by save and line, and by its id where it has one.
        self.parents = {r[3]: KEYS_OF.get(r[2], (r[2], r[4])) for r in con.execute(f'pragma {base}.foreign_key_list("{name}")')
                        if r[3] in own and r[3] not in ASIDE and (r[1] == 0 or r[4] == "id")}
        self.parents = {c: to for c, to in self.parents.items() if to != (name, c)}   # the id of the thing itself
        self.saved = ["record", "save", "line"] if base == "records" and name in WHOLE else [c for c in ("save", "line") if c in own]
        if base == "game" and con.execute("select 1 from game.source_row where table_name = ? limit 1", (name,)).fetchone():
            self.saved = ["record"]

    def whole(self, con: sqlite3.Connection) -> list:
        """Each row as it was saved, in this table's order, with the file and line it stands in."""
        if "record" not in self.saved:
            return []
        if self.base == "game":
            at = {n: (r,) for n, r in con.execute('select "row", record from game.source_row where table_name = ?', (self.name,))}
        else:
            at = {r[0]: r[1:] for r in con.execute(f'select t.rowid, r.record, r.save, r.line from records."{self.name}" t join records.saved_row r on r.save = t.save and r.line = t.line')}
        at = {i: at.get(i, (None,)) for i in self.rowids}
        return [json.loads(at[i][0]) if at[i][0] and len(at[i]) == 1 else [json.loads(at[i][0] or "null"), *at[i][1:]] if at[i][0] else None for i in self.rowids]


# ---------------------------------------------------------------- writing
def put(name: str, data: object) -> tuple[bool, str]:
    """Write a file at once, and only when what it holds changed. (whether it was written, its checksum)"""
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    new = gzip.compress(body, 6, mtime=0) if name.endswith(".gz") else body
    file = folder() / name
    with contextlib.suppress(OSError):
        if file.read_bytes() == new:
            return False, hashlib.sha256(body).hexdigest()[:12]
    file.parent.mkdir(parents=True, exist_ok=True)
    handle, part = tempfile.mkstemp(prefix=name + ".", suffix=".part", dir=file.parent)
    try:
        with os.fdopen(handle, "wb") as fh:
            fh.write(new)
        os.chmod(part, 0o644)
        os.replace(part, file)
    finally:
        with contextlib.suppress(OSError):
            os.remove(part)
    return True, hashlib.sha256(body).hexdigest()[:12]


def before() -> dict:
    with contextlib.suppress(OSError, ValueError):
        old = json.loads((folder() / "index.json").read_text(encoding="utf-8"))
        return old if old.get("format") == FORMAT else {}
    return {}


def connect() -> sqlite3.Connection:
    """Both databases on one connection, brought up to date first."""
    db.game()
    place = Path(records.connect().execute("pragma database_list").fetchone()[2])
    con = sqlite3.connect(":memory:", uri=True)
    con.execute("attach ? as game", (f"{db.GAME.as_uri()}?mode=ro",))
    con.execute("attach ? as records", (f"{place.as_uri()}?mode=ro",))
    return con


def links(tables: dict[str, Table], p: dict) -> dict[str, list[dict]]:
    """For each table, which rows elsewhere belong to its rows: {table: [{table, column, from, title, n: [per row]}]}."""
    pairs = [(*t.parents[c], t.name, c, None) for t in tables.values() for c in t.parents if t.parents[c][0] != "source"]
    declared = {p[:4] for p in pairs}
    for a, b, *title in p["same"]:
        (ta, ca), (tb, cb) = a.split("."), b.split(".")
        if (ta, ca, tb, cb) not in declared:   # a key says it already
            pairs.append((ta, ca, tb, cb, title[0] if title else None))
        if a != b:
            pairs.append((tb, cb, ta, ca, title[0] if title else None))
    out: dict[str, list[dict]] = {t: [] for t in tables}
    counted: dict[tuple[str, str], Counter] = {}
    for ta, ca, tb, cb, title in pairs:
        if ta not in tables or tb not in tables or ca not in tables[ta].raw or cb not in tables[tb].raw:
            continue
        if (tb, cb) not in counted:
            counted[tb, cb] = Counter(v for v in tables[tb].raw[cb] if v is not None)
        least = 2 if (ta, ca) == (tb, cb) else 1   # a row alone in its own table has nothing to show
        n = [c if v is not None and (c := counted[tb, cb][v]) >= least else 0 for v in tables[ta].raw[ca]]
        if any(n):
            out[ta].append({"table": tb, "column": cb, "from": ca, "title": title or tables[tb].spec.get("title") or words(tb), "n": n})
    return out


def names(tables: dict[str, Table]) -> dict[str, list]:
    """What the search over all tables looks through: {table: [[name, how many rows, the first one's place], ...]}."""
    out = {}
    for t in tables.values():
        spec, seen = t.spec, {}
        if not t.rows or spec.get("part") or spec.get("name") not in t.values:
            continue
        other = t.values.get(spec.get("or"), [None] * t.rows)
        for n, (a, b) in enumerate(zip(t.values[spec["name"]], other)):
            if (v := a if a is not None else b) is not None:
                seen.setdefault(str(v)[:160], [0, n])[0] += 1
        out[t.name] = [[v, *x] for v, x in seen.items()]
    return out


def write(everything: bool = False) -> dict:
    p, old, con, started = plan(), before(), connect(), time.time()
    was = {t["id"]: t for t in old.get("tables", [])}
    parts = {t for g in p["groups"] if g.get("fold") for t in g["tables"]}
    tables: dict[str, Table] = {}
    for base in ("game", "records"):
        for name, in con.execute(f"select name from {base}.sqlite_master where type = 'table' and name not like 'sqlite_%' order by rowid").fetchall():
            if name not in p["hidden"]:
                tables[name] = Table(con, base, name, {**p["tables"].get(name, {}), "part": name in parts})
    origin = {r[0]: dict(zip(("name", "url", "version", "game_version", "fetched_at"), r[1:]))
              for r in con.execute("select id, name, url, version, game_version, fetched_at from game.source")}
    linked, listed, wrote, kept = links(tables, p), [], [], []
    for t in tables.values():
        there, holder = was.get(t.name), t if "source_id" in t.raw else next((tables[a] for a, _ in t.parents.values() if a in tables), None)
        used = sorted({i for i in holder.raw["source_id"] if i}) if holder and "source_id" in holder.raw else []
        fetched = max((v for v in t.raw["fetched_at"]) if t.name == "source" else (origin[i]["fetched_at"] for i in used), default="")
        if there and t.base == "game":
            fewer, older = t.rows < there["rows"] * (1 - MAY_LOSE), bool(fetched) and fetched <= there.get("fetched_at", "") and not everything
            if fewer or older and t.rows != there["rows"]:
                kept.append(f"{t.name}: {there['rows']:,} rows stay, this copy has {t.rows:,}")
                listed.append(there)
                continue
            if older:   # the same download: its rows stay, only what belongs to them may be new
                if len(there["columns"]) == len(t.columns):
                    wrote += [t.name] if put(f"{t.name}.links.json.gz", linked[t.name])[0] else []
                    listed.append(there)
                    continue
        entry = {"id": t.name, "db": t.base, "about": db.about(t.name, records.SCHEMA if t.base == "records" else None), "rows": t.rows, "key": t.key,
                 "fetched_at": fetched, "sources": [origin[i] for i in used],
                 "columns": [{"id": c, "kind": t.kinds[c], "empty": not any(v is not None for v in t.values[c])} for c in t.columns if c != "source_id"],
                 "parents": {c: a for c, (a, _) in t.parents.items() if a != "source" and a in tables}, "saved": "record" in t.saved}
        new, entry["sum"] = put(f"{t.name}.json.gz", {"columns": {c: packed(t.values[c]) for c in t.columns if c != "source_id"}})
        put(f"{t.name}.links.json.gz", linked[t.name])
        if entry["saved"] and (new or not (folder() / f"{t.name}.saved.json.gz").exists()):
            put(f"{t.name}.saved.json.gz", {"beside": t.saved[1:], "rows": t.whole(con)})
        wrote += [t.name] if new else []
        listed.append(entry)
    put("names.json.gz", names(tables))
    placed = {t for g in p["groups"] for t in g["tables"]}
    groups = [{"name": g["name"], "fold": g.get("fold", False), "tables": list(g["tables"])} for g in p["groups"]]
    rest = [t for t in tables if t not in placed]
    if rest:
        groups.append({"name": "Other", "fold": False, "tables": rest})
    keep = ("title", "about", "name", "or", "sub", "value", "lines", "zero", "show", "newest")
    for e in listed:
        spec = p["tables"].get(e["id"], {})
        e |= {"title": words(e["id"])} | {k: spec[k] for k in keep if k in spec}
        for c in e["columns"]:
            c["label"] = p["labels"].get(c["id"]) or words(c["id"])
    put("index.json", {"format": FORMAT, "made_at": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime()), "groups": groups, "tables": listed})
    return {"wrote": wrote, "kept": kept, "tables": len(listed), "rows": sum(e["rows"] for e in listed), "seconds": time.time() - started}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--all", action="store_true", help="write every table again")
    p.add_argument("--stale", type=float, metavar="MINUTES", help="only when the last run is longer ago")
    a = p.parse_args()
    if not paths.data_dir().is_dir():
        raise SystemExit(f"the private folder doesn't answer: {paths.data_dir()}")
    index = folder() / "index.json"
    if a.stale and before() and time.time() - index.stat().st_mtime < a.stale * 60:
        print("The Database section was filled a short while ago.")
        return 0
    import browsed
    with contextlib.suppress(OSError):
        print(browsed.collect() or "Nothing new from the owner's computer.")
    did = write(a.all)
    metrics.count(tables=did["tables"], rows=did["rows"], tables_changed=len(did["wrote"]))
    print(f"{did['tables']} tables, {did['rows']:,} rows in {did['seconds']:.0f} s. Changed: {', '.join(did['wrote']) or 'none'}.", *did["kept"], sep="\n")
    records.snapshot()   # once a day, or after a change to the tables: without one that fits, a new copy starts by reading every save
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
