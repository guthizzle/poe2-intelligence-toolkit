#!/usr/bin/env python3
"""What agents saved, in one database: prices, listings, owned gear, verdicts, combos, PoB measurements, gaps, jobs, receipts and the meta.

  python tools/records.py sync [--logs]          read in every save not seen yet, and say if a saved row was changed or vanished
  python tools/records.py tables [<table>]       the tables, or one table's columns with an example row and how it connects to others
  python tools/records.py sql "<select ...>"     read anything: python tools/records.py sql "select claim from combo where result = 'broken'"
  python tools/records.py id <old id>            the rows an id means, also one that was renamed
  python tools/records.py lost                   saved rows that were changed or vanished
  python tools/records.py accept <n> ... --why "<reason>"     a change that was meant; a vanished row still counts
  python tools/records.py take-out <kind> --has <field>=<value> --why "<reason>" [--yes]     vanished rows that were never real (a test's) count no more

For tools: `rows(kind)` gives every saved row as it was saved, `connect(kind)` a connection for a query of your own, and `add(kind, *rows)` saves
rows of a kind kept in one file a month.

An agent saves with the commands it always used (ledger.py add, prices.py add, gaps.py...). Each writes a file of its own in the
private folder, so agents never write to one file at once. db/records.sqlite (its name on disk also holds the version and the folder: _place()) reads those files in: a file is known by name, size, time and
checksum, so none is skipped or counted twice. The files stay, as the proof and for other copies (decision 0031). Once a day at most, `sync` (setup runs it) puts a
dated copy of the database beside them (records/snapshots/), so a new copy starts quickly and knows what was there before.
Without a private folder that answers, the database still does, and says so.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import fnmatch
import functools
import gzip
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import sqlite3
import sys
import tempfile
import threading
import time
import zlib
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import paths  # noqa: E402
import record_keys  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schema" / "records.sql"
FILE = db.FOLDER / "records.sqlite"
SHIPPED = "toolkit:"          # a save that is a file of this repository, not of the private folder
GONE = 10**9                  # from this line number on: rows that are no longer in their file
SNAPSHOT_AFTER, KEPT = 24 * 3600, 3   # seconds between dated copies, and how many stay


class Kind(NamedTuple):
    """One kind of save: where its files are, how they are read, and the table their rows go in."""
    table: str
    files: tuple[str, ...]                         # patterns in the private folder
    fields: dict[str, str]                         # field of a saved row -> column
    key: tuple[str, ...]                           # the fields that name a row within its kind
    more: Callable[[dict, str], dict] = lambda row, save: {}          # columns that aren't one field
    parts: Callable[[dict, str], dict[str, list]] = lambda row, save: {}   # table -> rows beside it, by place or by column
    changes: bool = False                          # its files are rewritten as work goes on, so a change is no loss
    shipped: str = ""                              # a file of the repository with rows of this kind
    large: bool = False                            # only read in when asked for
    apart: tuple[str, ...] = ()                    # fields that have tables of their own, so `record` leaves them out


def same(*names: str, **renamed: str) -> dict[str, str]:
    return {**{n: n for n in names}, **renamed}


def _notes(**fields: str) -> Callable[[dict, str], dict[str, list[tuple]]]:
    return lambda row, save: {"note_link": [(row.get("id"), kind, v) for field, kind in fields.items() for v in dict.fromkeys(map(str, row.get(field) or []))]}


def _ledger(name: str, table: str, *fields: str, more=lambda row, save: {}, shipped: str = "", **renamed: str) -> Kind:
    return Kind(table, (f"ledgers/{name}.jsonl", f"ledgers/{name}.*-*.jsonl"),
                same("id", "date", "game_version", "build", "confidence", "by", *fields, **renamed), ("id",), more,
                _notes(evidence="evidence", tags="tag", watch="watch", pieces="piece"), shipped=shipped)


def _delta(row: dict, save: str) -> dict:
    part = lambda name, key: (row.get(name) or {}).get(key)
    return {"points": part("cost", "points"), "base_dps": part("baseline", "dps"), "base_ehp": part("baseline", "ehp"),
            "dps_pct": part("delta", "dps_pct"), "ehp_pct": part("delta", "ehp_pct")}


def _upgrade(row: dict, save: str) -> dict:
    return {"dps_pct": (row.get("delta") or {}).get("dps_pct"), "price_page": (row.get("price_key") or {}).get("page"),
            "price_name": (row.get("price_key") or {}).get("name")}


def _search(row: dict, save: str) -> dict:
    asked, shown = row.get("params") or {}, row.get("rows") or {}
    out = {"id": f"{save}#{row['line']}", "what": row.get("kind") or "shares", "ascendancy": asked.get("class"), "skill": asked.get("skills"), "sort": asked.get("sort"),
           "taken_at": (row["taken"].get("captured") or "")[:16] or row["taken"].get("date"), "league": row["taken"].get("league"), "levels": row["taken"].get("level_range")}
    if row.get("kind") is None:
        out |= {f"{n}_{w}": v for n in ("life", "es", "ehp", "dps") for w, v in zip(("low", "mid", "high"), shown.get(n) or ())}
    return out


def _counts(row: dict, save: str) -> dict[str, list[tuple]]:
    me = f"{save}#{row['line']}"
    if row.get("kind") == "heatmap":
        return {"meta_node": [(me, int(node), n) for node, n in row["passives"]]}
    if row.get("kind") == "sorted":
        r = row["rows"]
        place = lambda name, i: (r.get(name) or [None] * (i + 1))[i]
        return {"meta_top": [(me, i + 1, *(place(n, i) for n in ("cls", "level", "life", "es", "ehp", "dps", "skill"))) for i in range(len(r.get("cls") or r.get("level") or []))]}
    return {"meta_count": [(me, kind, name, n) for kind, found in row.get("dims", {}).items() for name, n in found if n]}


NUMBER = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?")


def _rolls(row: dict, save: str, table: str = "owned_roll") -> dict[str, list[tuple]]:
    """Each line of an item with its numbers beside it: "Adds 5 to 10 Fire Damage" is the stat "Adds # to # Fire Damage" with 5 and 10."""
    numbers = lambda text: ([float(x) for x in NUMBER.findall(text)] + [None, None])[:2]
    return {table: [(row["id"], n, r["kind"], r["text"], NUMBER.sub("#", r["text"]), *numbers(r["text"])) for n, r in enumerate(row["rolls"], 1)]}


WORN_SLOTS = {"Helm": "Helmet", "BodyArmour": "Body Armour", "Ring2": "Ring", "Ring3": "Ring", "Weapon2": "Weapon", "Offhand2": "Offhand"}   # poe.ninja's names for a slot
WORN_LINES = {"imp": "implicit", "ench": "enchantment", "fr": "fractured", "ex": "explicit", "de": "desecrated", "cr": "crafted", "ru": "rune"}


def plain(text: str) -> str:
    """poe.ninja's [Id|Words] and [Words] as words."""
    return re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", text).replace("\n", " / ")


def _look(row: dict, save: str) -> dict:
    return {"day": save.split("/")[-2]}


def _worn(row: dict, save: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {"worn_item": [], "worn_roll": [], "worn_count": []}
    for n, x in enumerate(row.get("items") or [], 1):
        quality = next(((int(m[0]), q[1] if (q := re.search(r"\((\w+) Modifiers\)", plain(name))) else None) for name, value in x.get("p") or []
                        if plain(name).startswith("Quality") and (m := re.search(r"\d+", value))), (None, None))   # jewellery says which modifiers its quality raises
        out["worn_item"].append({"n": n, "slot": WORN_SLOTS.get(x["inv"], x["inv"]), "name": x.get("n"), "base": plain(x["b"]).removeprefix("Runeforged "), "rarity": x.get("r"),
                                 "item_level": x.get("il"), "corrupted": int(bool(x.get("c"))), "sanctified": int(bool(x.get("s"))), "sockets": x.get("so"),
                                 "quality": quality[0], "quality_of": quality[1]})
        lines = [{"id": n, "kind": kind, "text": plain(t)} for field, kind in WORN_LINES.items() for t in x.get(field) or []]
        names = ("item", "n", "kind", "text", "stat", "value", "value_2")
        out["worn_roll"] += [dict(zip(names, (n, k, *r[2:]))) for k, one in enumerate(lines, 1) for r in _rolls({"id": n, "rolls": [one]}, save)["owned_roll"]]
    for kind, field in (("line", "lines"), ("base", "bases")):
        out["worn_count"] += [{"kind": kind, "name": plain(name), "characters": count} for name, count in row.get(field) or []]
    return out


def _asked(row: dict, save: str) -> dict:
    """Its price, its cost and its sale as an amount and a currency each."""
    return {f"{what}_{part}": (row.get(what) or {}).get(part) for what in ("price", "cost", "sale") for part in ("amount", "unit")}


def _whose(row: dict, save: str) -> dict:
    return {"account": row.get("account") or "main"}   # as accounts.of


def _game() -> str:
    """The game's tables and matching rules as they are now, in a few characters."""
    import item_links
    return _game_of(tuple(db.game().execute("select file, size from built_from order by file")), item_links.RULES)


@functools.lru_cache(4)
def _game_of(files: tuple, rules: int) -> str:
    return hashlib.sha256(repr([rules, record_keys.LINKS, *files]).encode()).hexdigest()[:16]


@functools.lru_cache(1)
def _links_of(game: str):
    import item_links
    return item_links.Links(db.game())


def _links():
    return _links_of(_game())


def _base_of(words: str | None) -> str | None:
    return _links().base(words or None)[0]


@functools.lru_cache(None)
def _area_of_now(game: str, words: str | None) -> str | None:
    """The area with this id or name, when it is one alone. A map without its boss has an id of its own in the log, "MapCrypt_NoBoss"."""
    found = {i for i, in db.game().execute("select id from area where id = ?1 union select id from area where name = ?1 and not exists (select 1 from area where id = ?1)", ((words or "").removesuffix("_NoBoss"),))}
    return found.pop() if len(found) == 1 else None


def _area_of(words: str | None) -> str | None:
    return _area_of_now(_game(), words)


def _based(row: dict, save: str) -> dict:
    """The base's id behind its name."""
    return {"base_id": _links().base(row.get("base") or None)[0]}


def _listing(row: dict, save: str) -> dict:
    base, unique, _ = _links().base(row.get("base") or None)
    amount_, _, unit = (row.get("price") or "").partition(" ")
    return {"price_amount": float(amount_) if amount_ else None, "price_unit": unit or None, "unique_name": unique, "base_id": base}


def _seen(row: dict, save: str) -> dict[str, list]:
    stats = dict(x.partition("=")[::2] for x in (row.get("stats") or "").split())
    return _item_lines("listing_mod", row.get("base"), row["mods"].split(" | ") if row.get("mods") else []) | {"listing_stat": [(name, float(v) if v else None) for name, v in stats.items()]}


def _sides(row: dict, save: str) -> dict[str, list]:
    return {"map_side_area": [{"n": n, "area": x} for n, x in enumerate((row.get("side_areas") or "").split(", "), 1) if x]}


def _shapes(row: dict, save: str) -> dict[str, list]:
    names = {3: ("x", "y", "radius"), 6: ("x", "y", "x2", "y2", "x3", "y3")}
    return {"decoration_shape": [{"n": n, **dict(zip(names[len(o)], o))} for n, o in enumerate(json.loads(row.get("outline") or "[]"), 1)]}


def counts_of(text: str | None) -> list[tuple[str, float | None]]:
    """A plan's "counts" taken apart: "Comet: Fire-Infused; Vivid Stampede@2.5" is [("Comet: Fire-Infused", None), ("Vivid Stampede", 2.5)]."""
    found = (re.fullmatch(r"(.+?)\s*(?:@\s*([\d.]+))?", p.strip()) for p in re.split(r"[;\n]", text or "") if p.strip())
    return [(m[1], float(m[2]) if m[2] else None) for m in found]


def _counted(row: dict, save: str) -> dict[str, list]:
    return {"fight_plan_count": [{"n": n, "part": part, "hits_ps": hits} for n, (part, hits) in enumerate(counts_of(row.get("counts")), 1)]}


def _weighed(row: dict, save: str) -> dict[str, list]:
    return {"effort_review_part": [{"n": n, **{k: p.get(k) for k in ("part", "minutes", "outcome", "gained", "why", "gap")}} for n, p in enumerate(row["parts"], 1)],
            "effort_review_job": [{"n": n, "job_id": j} for n, j in enumerate(row["jobs"], 1)]}


def _outlook_days(row: dict, save: str) -> dict[str, list]:
    outlook = [{"route": row["id"], "n": n, **r} for n, r in enumerate(row.get("outlook", ()), 1)]
    days = [{"n": r["n"], "stage": stage, "day": int(day)} for r in outlook for stage, day in enumerate((r.get("stage_days") or "").split(), 1)]
    return {"money_route_outlook": outlook, "money_route_day": days, "money_route_pick": [{"route": row["id"], **r} for r in row.get("picks", ())]}


def _receipt_named(row: dict, save: str) -> dict:
    """The id in a job's receipt line: "Receipt 9e85747823 (...): ..."."""
    said = re.match(r"Receipt (\w+)", row.get("receipt") or "")
    return {"receipt_id": said[1] if said else row.get("receipt")}

def _item_lines(table: str, name: str | None, lines: list[str], unique: bool = False) -> dict[str, list]:
    """The rows beside an item: each of its lines with its modifier's id, and what couldn't be matched."""
    base, named, why = _links().base(name or None)
    found = _links().lines(base, tuple(lines), unique or bool(named))
    return {table: [x[:-1] for x in found], "unmatched_word": _unknown_base(table.removesuffix("_mod") if table != "listing_mod" else "listing_seen", name, why)
            + [(table, "modifier_id", x.text, x.unlinked) for x in found if x.unlinked]}


def _unknown_base(table: str, name: str | None, why: str | None) -> list[tuple]:
    return [(table, "base_id", name, why)] if why else []


def _only_base(table: str) -> Callable[[dict, str], dict[str, list]]:
    return lambda row, save: {"unmatched_word": _unknown_base(table, row.get("base"), _links().base(row.get("base") or None)[2])}


def _sold_lines(row: dict, save: str) -> dict[str, list]:
    import trade_rows
    item = row["item"]
    lines = [mark + trade_rows.plain(m if isinstance(m, str) else m.get("description") or "") + trade_rows.tier(item, kind, n, m)
             for kind, mark in trade_rows.MOD_KINDS for n, m in enumerate(item.get(f"{kind}Mods") or [])]
    return _item_lines("own_sale_mod", item.get("baseType"), lines, (item.get("rarity") or "").lower() == "unique")


def _sale(row: dict, save: str) -> dict:
    return _whose(row, save) | {"base_id": _links().base(row["item"].get("baseType"))[0], "name": row["item"].get("name"), "base": row["item"].get("baseType"), "rarity": (row["item"].get("rarity") or "").lower(),
                                "price_amount": row["price"]["amount"], "price_unit": row["price"]["currency"]}


def _sale_seen(row: dict, save: str) -> dict:
    amount_, _, unit = (row.get("price") or "").partition(" ")
    return _based(row, save) | {"item_id": row.get("id") or None, "price_amount": float(amount_) if amount_ else None, "price_unit": unit or None}


# part of a setup's list -> its table, and each field of a row there -> its column. campaign_kit.py turns the tables back into the list.
SETUP_PARTS: dict[str, tuple[str, dict[str, str]]] = {
    "stages": ("setup_act", same("act", level="to_level")),
    "items": ("setup_item", same("name", "base", "rarity", "slot", "level", "out_level", "replaces", "owned", "note", id="item", unique="is_unique", second_set="second_set_level", item_level="least_item_level")),
    "gems": ("setup_gem", same("name", "kind", "level", "out_level", "replaces", "owned", "note", in_skill="skill", qty="copies")),
    "currency": ("setup_currency", same("name", "level", "owned", "use", qty="amount")),
}
SETUP_LINES = {"mods": "modifier", "must": "must", "sockets": "socket"}   # lists of words of an item -> setup_item_line.kind


def _corrections(row: dict, save: str) -> dict[str, list[tuple]]:
    """What a kind of item adds to the share, then what each of its lines adds."""
    kinds = [(kind, None, x) for kind, x in (row.get("kinds") or {}).items()]
    return {"price_error_part": [(n, *r) for n, r in enumerate(kinds + [(kind, line, x) for kind, of in (row.get("mods") or {}).items() for line, x in of.items()], 1)]}


def _setup(row: dict, save: str) -> dict[str, list[dict]]:
    me = {"setup_id": row["id"]}
    out = {table: [me | {column: _plain(r.get(field)) for field, column in fields.items()} for r in row.get(part) or []] for part, (table, fields) in SETUP_PARTS.items()}
    out["setup_item_line"] = [me | {"item": i["id"], "kind": kind, "place": n, "text": text} for i in row.get("items") or [] for field, kind in SETUP_LINES.items()
                              for n, text in enumerate(i.get(field) or [], 1)]
    return out


def _steps(row: dict, save: str) -> dict[str, list[dict]]:
    """What a command's steps took, and what it said about its work."""
    called = {"s": "seconds", "own_s": "own_seconds", "slowest_s": "slowest"}
    return {"run_step": [{"run_id": row["id"], **{called.get(k, k): v for k, v in s.items()}} for s in row.get("steps") or []],
            "run_number": [{"run_id": row["id"], **n} for n in row.get("numbers") or []]}


def _versions(row: dict, save: str) -> dict[str, list[dict]]:
    """Each version of a blind pick with its numbers, and each fault found in it. `source` stays empty until the pick is made."""
    out: dict[str, list[dict]] = {"blind_version": [], "blind_number": [], "blind_fault": []}
    for v in row["versions"]:
        me = {"pick_id": row["id"], "label": v["label"]}
        out["blind_version"].append(me | {"source": v.get("source"), "picked": int(v["label"] == row.get("pick")), "passives": v.get("passives")})
        out["blind_number"] += [me | {"name": n, "value": x} for n, x in {**v["numbers"], **v["skills"]}.items()]
        out["blind_fault"] += [me | f for f in v["faults"]]
    return out


CRAFT_PARTS = {"places": "craft_place", "omens": "craft_place_omen", "lines": "craft_place_line", "leads": "craft_lead", "basis": "craft_basis"}   # a run's list -> its table

BUILD_PARTS = ("build_file", "build_version", "build_text", "build_fact", "build_lean")
AMOUNT = re.compile(r"(\d+(?:\.\d+)?)\s*([Mk]?)")


def amount(text) -> float | None:
    """The first number in words: '25.1M, estimate' is 25,100,000 and '10.3 m/s' is 10.3."""
    m = AMOUNT.search(str(text or ""))
    return float(m[1]) * {"M": 1e6, "k": 1e3, "": 1}[m[2]] if m else None


def _lines(table: str, **fields: str) -> Callable[[dict, str], dict[str, list[tuple]]]:
    """Lists of a row in one table beside it: (kind, place, text, more), field by field."""
    def parts(row: dict, save: str) -> dict[str, list[tuple]]:
        said = lambda x: (x, None) if isinstance(x, str) else (x.get("label") or x.get("name"), x.get("then") or x.get("count"))  # noqa: E731
        return {table: [(kind, n, *map(_plain, said(x))) for field, kind in fields.items() for n, x in enumerate(row.get(field) or [], 1)]}
    return parts


def _outcome(row: dict, save: str) -> dict:
    r = row.get("result") or {}
    return {"result": r.get("verdict"), "showed": r.get("said"), "changes": r.get("changes"), "result_at": r.get("at")}


def _reply(row: dict, save: str) -> dict:
    a, d = row.get("answer") or {}, row.get("done") or {}
    return {"answer": a.get("pick"), "note": a.get("note"), "answered_at": a.get("at"), "did": d.get("did"), "done_at": d.get("at")}


def _build(row: dict, save: str) -> dict:
    boss, low = row.get("boss"), row.get("low") or (None, None)
    return {"boss_dps": None if isinstance(boss, str) else boss, "boss_words": boss if isinstance(boss, str) else None, "low_dps": low[0], "low_when": low[1]}


def _build_parts(row: dict, save: str) -> dict[str, list[dict]]:
    """A build's files, versions, words, facts and what it leans on. builds.py turns the tables back into the entry."""
    out: dict[str, list[dict]] = {t: [] for t in BUILD_PARTS}

    def words(of: dict, path: str | None = None, loadout: str | None = None) -> None:
        for kind in ("loop", "buttons", "catch"):
            said = of.get(kind) or []
            out["build_text"] += [{"path": path, "loadout": loadout, "kind": kind, "place": n, "text": t} for n, t in enumerate([said] if isinstance(said, str) else said, 1)]
    words(row)
    for n, f in enumerate(row.get("files") or [], 1):
        path, order, names = f["path"], f.get("loadouts") or [], f.get("names") or {}
        out["build_file"].append({"n": n, "path": path, "label": f.get("label")})
        out["build_version"] += [{"path": path, "loadout": x, "place": order.index(x) + 1 if x in order else None, "name": names.get(x)} for x in dict.fromkeys([*order, *names])]
        out["build_fact"] += [{"path": path, "loadout": x, "name": k, "text": str(v), "amount": amount(v), "estimate": int("estimate" in str(v))}
                              for x, facts in (f.get("facts") or {}).items() for k, v in facts.items()]
        for loadout, own in (f.get("own") or {}).items():
            words(own, path, loadout)
    out["build_lean"] = [{"finding": k, "kind": v.get("kind"), "about": v.get("about"), "without_dps": v.get("without")} for k, v in (row.get("leans") or {}).items()]
    return out


def _measures(row: dict, save: str) -> dict[str, list[dict]]:
    import known_by
    me, unproven = {"receipt_id": row["id"]}, {id(f) for f in known_by.leans_on(row["findings"])}
    return {"build_measure": [me | {k: x.get(k) for k in ("loadout", "level", "stage", "main_skill", "dps", "boss_dps", "effective_life", "rarity", "mana_in", "mana_out")} | (x.get("resistances") or {})
                              | {"boss_seconds": x.get("boss_time_s"), "chaos_hit": x.get("chaos_hit_survived"), "speed": x.get("travel_speed"), "buttons": len(x["buttons"]) if "buttons" in x else None}
                              | {f"sim_{k}": (x.get("played_out") or {}).get(k) for k in ("low", "likely", "high")} | {"looked": int("played_out" in x)} for x in row["loadouts"]],
            "build_left_out": [me | {"loadout": x["loadout"], "what": w} for x in row["loadouts"] for w in (x.get("played_out") or {}).get("leaves_out", ())],
            "build_finding": [me | {"finding": f["id"], **{k: f.get(k) for k in ("loadout", "level", "what", "reason")}, "unproven": int(id(f) in unproven), "dps_without": (f.get("rests") or {}).get("dps")} for f in row["findings"]]}


KINDS: dict[str, Kind] = {
    "verdicts": _ledger("verdicts", "verdict", "subject", "kind", "verdict", "lesson", "quote"),
    "combos": _ledger("combos", "combo", "claim", "result", "why", "pob_commit", shipped="ledgers/combos.jsonl"),
    "predictions": _ledger("predictions", "prediction", "mechanic", "skill", "pob", "game", "unit", "basis", "status", "correction", shipped="ledgers/predictions.jsonl"),
    "pob-deltas": _ledger("pob-deltas", "pob_delta", "pob_commit", "build_sha1", "change_kind", "key", "name", "method", more=_delta)._replace(parts=lambda row, save: {}),   # 40,000 rows with the same few notes
    "stat-prices": _ledger("stat-prices", "upgrade_price", "change", "slot", more=_upgrade),
    "prices": Kind("price", ("prices/20*/prices.tsv",), same("taken_at", "league", "game_version", "page", "name", "base", "variant", "corrupted", "divine", "listings", "volume_divine",
                                                             change_7d_pct="change_7d"), ("page", "name", "base", "variant", "corrupted")),
    "old-prices": Kind("old_price", ("prices/backfill/*.tsv",), same("time", "divine", "league", key="thing", volume_or_listed="traded"), ("time", "key", "league")),
    "own-listings": Kind("own_listing", ("sales/own-looks.json",), same("base", first="first_at", seen="seen_at", id="listing_id"), ("id",), _based, _only_base("own_listing"), changes=True),
    "own-prices": Kind("own_price", ("sales/own-prices.json",), same("base", "stats", id="listing_id"), ("id",), _based,
                       lambda row, save: {"own_price_look": [(row["id"], at, amount(price), price.partition(" ")[2], since) for at, (price, since) in sorted(row["looks"].items())]} | _only_base("own_price")(row, save), changes=True),
    "for-sale": Kind("own_offer", ("sales/my-listings/page.json",), same("id", "name", "base", "ilvl", "stats", "read_at", first="since"), ("id",),
                     lambda row, save: {"price_amount": row["price"]["amount"], "price_unit": row["price"]["unit"], **_based(row, save)}, _only_base("own_offer"), changes=True),
    "sales": Kind("sale", ("prices/*/trade.*tsv",), same("time", "status", "listed", "sample", "league", "note", key="thing", asks="price", source="origin"),
                  ("time", "key", "status", "asks", "sample", "source")),
    "own-marks": Kind("own_mark", ("prices/own.*tsv",), same("time", "ask", "note", key="thing", id="listing_id"), ("time", "key", "ask", "id")),
    "price-errors": Kind("price_error", ("price-errors/*.jsonl",), same("at", "slope", "half", "top_at", n="items", most="dearest", start="share"), ("at",),
                         lambda row, save: dict(zip(("least", "greatest"), row.get("seen") or (None, None))), _corrections),
    "exchange-fees": Kind("exchange_fee", ("exchange-fees/*.jsonl",), same("at", "item", "gold"), ("at", "item")),
    "craft-said": Kind("craft_said", ("crafting/said*.jsonl",), same("id", "at", "craft", "base", "row", list="list_div"), ("id", "at")),
    "craft-runs": Kind("craft_run", ("crafts/runs/20*.jsonl",), same("id", "craft", "at", "name", "base", "pool", "item_level", "account", "bank", "start", "start_rarity", "start_cost", "start_most", "start_listed",
                                                                     "start_seen", "tries", "profit", "error", "typical", "loses", "promised", "spent", "spent_bad", "spent_worst", "lost_bad", "brings",
                                                                     "uses", "proof", "backed", "buyers_pool", "buyers_day", "sells_day", "profit_day", "priced_at", "game_version", "aim",
                                                                     "finish", "finish_error", "finish_paid", "finish_typical", "finish_bad", "finish_starts", "faults"), ("id",),
                       _based, lambda row, save: {t: [{"run": row["id"], **r} for r in row.get(f, ())] for f, t in CRAFT_PARTS.items()} | _only_base("craft_run")(row, save), apart=("places", "omens", "lines", "leads", "basis")),
    "money-routes": Kind("money_route", ("money-routes/20*.jsonl",), same("id", "at", "account", "mirror", "tries", "game_version"), ("id",),
                         parts=_outlook_days, apart=("outlook", "picks")),
    "craft-reviews": Kind("craft_review", ("crafts/reviews/20*.tsv",), same("run", "at", "reviewer", "part", "verdict", "why"), ("run", "reviewer", "at")),
    "craft-withdrawn": Kind("craft_withdrawn", ("crafts/withdrawn/20*.tsv",), same("run", "at", "why"), ("run",)),
    "craft-tries": Kind("craft_try", ("crafts/tries/20*.tsv",), same("id", "craft", "run", "at", "account", "spent", "ended", "brought", "item_id", "item", "note"), ("id",)),
    "listings": Kind("listing_seen", ("prices/*/listings.*tsv",), same("time", "state", "search", "price", "base", "league", id="listing_id",
                                                                       listed="listed_at", ilvl="item_level", source="origin"), ("time", "id", "search"), _listing,
                     _seen),
    "meta": Kind("meta_search", ("raw/*poeninja*-meta.jsonl", "raw/*poeninja*-tree.jsonl", "raw/*poeninja-meta.jsonl", "raw/*poeninja-tree.jsonl"),
                 same(total="characters"), ("kind", "params"), _search, _counts),
    "creators": Kind("creator_build", ("raw/*poeninja-streamer-builds.jsonl",), {"streamer": "creator", "cls": "ascendancy", "lv": "level", "up": "taken_at", "tier": "tier"},
                     ("streamer", "cls", "lv", "up")),
    "top-gear": Kind("worn_look", ("meta/top-gear/20*/*.jsonl",), same("creator", "place", "level", "skill", "item", "base", kind="what", cls="ascendancy", id="target", total="characters"),
                     ("kind", "creator", "name", "cls", "place", "item", "base", "id"), _look, _worn),
    "gear-targets": Kind("gear_target", ("meta/gear-targets/*.jsonl",), same("what", "id", "at", "place", "name", "item", "base", "finished", "start", "note", dropped="dropped_at"),
                         ("what", "id", "at"), lambda row, save: {}, _lines("gear_target_line", lines="line")),
    "trade-searches": Kind("trade_search", ("profit-crafting/market-map/overnight/results/*.tsv",), same("id", "listed", "read", seen="seen_at"), ("id", "seen")),
    "line-searches": Kind("line_search", ("profit-crafting/market-map/requests*.json", "profit-crafting/market-map/overnight/requests*.json"), same("id", "item", "words", "least", "locked"), ("id",), changes=True),
    "characters": Kind("own_character", ("characters/*.json",), same("name", "level", "league", "account", updated="read_at", **{"class": "ascendancy", "from": "read_from"}), ("name",), changes=True),
    "old-ids": Kind("old_id", ("old-ids/*.tsv",), same("old_id", "named_in", "row_id", "ledger", "claim"), ("old_id", "named_in", "row_id")),
    "maps": Kind("map_run", ("maps/20*.tsv",), same("id", "area", "code", "kind", "level", "character", "character_level", "seconds", "away", "visits", "deaths",
                                                    "game_version", started="started_at", ended="ended_at", **{"class": "ascendancy"}), ("id",), parts=_sides, changes=True),
    "reveals": Kind("bone_reveal", ("reveals/20*.tsv",), same("id", "option_1", "option_2", "option_3", "item", "reads", "sure", "game_version", at="revealed_at"), ("id",)),
    "reveal-picks": Kind("bone_pick", ("reveal-picks/20*.tsv",), same("reveal_id", "picked", at="seen_at"), ("reveal_id",)),
    "rolls": Kind("craft_roll", ("rolls/20*.tsv",), same("id", "at", "base", "item_level", "rarity_before", "currency", "currency_how", "uses", "uses_how", "side", "rarity_after", "sure", "source", "unread",
                                                         "attempt_id", "game_version", "step", "item_name", "before", "after"), ("id",), _based, _only_base("craft_roll")),
    "roll-mods": Kind("craft_roll_mod", ("roll-mods/20*.tsv",), same("roll_id", "part", "modifier_id", "side", kind="mod_kind"), ("roll_id", "part", "modifier_id")),
    "boss-fights": Kind("boss_fight", ("boss-fights/20*.tsv",), same("id", "at", "boss", "area", "area_level", "character", "seconds", "hitting", "shielded", "damage", "dps", "dps_hitting",
                                                                     "dps_best", "boss_life", "life_left", "looks", "reads", "game_version"), ("id",)),
    "boss-predictions": Kind("boss_prediction", ("boss-predictions/20*.tsv",), same("id", "at", "build", "loadout", "skill", "real_dps", "pob_dps", "game_version", fight="fight_id"), ("id",)),
    "build-players": Kind("build_player", ("build-players/20*.tsv",), same("id", "at", "character", "build", "why"), ("id",)),
    "roll-omens": Kind("craft_roll_omen", ("roll-omens/20*.tsv",), same("roll_id", "omen"), ("roll_id", "omen")),
    "owned": Kind("owned_item", ("gear/items/*.json",), same("id", "name", "base", "slot", "rarity", "item_class", "item_level", "quality", "corrupted", "mirrored", "count", "state", "source",
                                                             "why", "list", "worn_by", "ascendancy", "recorded_at", "gone_at", "same_as", text="copied_text"), ("id",), lambda row, save: _whose(row, save) | _based(row, save),
                  lambda row, save: _rolls(row, save) | _only_base("owned_item")(row, save), changes=True),
    "my-items": Kind("my_item", ("sales/my-listings/items.jsonl",), same("id", "name", "base", "rarity", "state", "count", "craft", "seen", "marked", "ended", "note", "read_at", cls="item_class",
                                                                         ilvl="item_level", text="copied_text", first="first_at", **{"from": "made_by_craft"}), ("id",),
                     lambda row, save: _asked(row, save) | _whose(row, save) | _based(row, save),
                     lambda row, save: _rolls(row, save, "my_item_roll") | _only_base("my_item")(row, save), changes=True),
    "estimates": Kind("price_told", ("sales/told/*.jsonl", "sales/values*.jsonl"), same("base", "sells", "how", "behind", "rough", time="told_at", estimate="divine", item="item_id"), ("time", "base", "item", "estimate"), _based, _only_base("price_told")),
    "own-sales": Kind("own_sale", ("sales/history.*.jsonl",), same("item_id", "league", time="sold_at"), ("item_id", "time"), _sale, _sold_lines),
    "sales-seen": Kind("sale_seen", ("sales/sold*.jsonl",), same("name", "base", "asked", "source", "corrupted", id="item_id", time="sold_at"), ("id", "time", "name"), _sale_seen, _only_base("sale_seen")),
    "setups": Kind("setup", ("setups/*.json",), same("id", "build", "start", "name", "updated", "settled", "note", "first_saved", "saved_at", "dropped"), ("id",),
                   parts=_setup, changes=True),
    "blind-picks": Kind("blind_pick", ("blind/BP-*/pack.json",), same("id", "at", "job", "loadout", "life_goal", "state", "pick", "why", "sure", "knew", "blind", "picked_at"), ("id",),
                        parts=_versions, changes=True),
    "decorations-owned": Kind("decoration_owned", ("hideout/owned/*.tsv",), same("seen_at", "decoration_id", "name", "category", "status", "note"), ("seen_at", "decoration_id", "name")),
    "decoration-sizes": Kind("decoration_size", ("hideout/sizes/*.tsv",), same("decoration_id", "name", "variation", "left", "right", "front", "back", "lowest", "height", "game_version"),
                             ("decoration_id", "variation", "game_version"), parts=_shapes),
    "hideout-layouts": Kind("hideout_piece", ("hideout/layouts/*.tsv",), same("saved_at", "layout", "hideout", "hideout_hash", "number", "decoration_id", "name", "x", "y", "turn", "variation"),
                            ("layout", "saved_at", "number")),
    "builds": Kind("build", ("build-records/builds/*.jsonl",), same("id", "at", "name", "making", "unchecked", "fault", "left_out", cls="class", sub="summary", art="picture", c="colour", d="dark_colour",
                                                                    ac="accent", main="main_version"), ("id", "at"), _build, _build_parts),
    "build-receipts": Kind("build_receipt", ("build-records/receipts/*.json",), same("id", "path", "ok", "fingerprint", "game_version", made="made_at", pob="pob_commit"), ("id",),
                           lambda row, save: {"job_id": (row.get("job") or {}).get("id")}, _measures, apart=("loadouts", "findings")),
    "build-status": Kind("build_status", ("build-records/status/*.jsonl",), same("id", "at", "build", "status", "why", "verdict_id", "source"), ("id",)),
    "build-withdrawn": Kind("build_withdrawn", ("build-records/withdrawn/*.jsonl",), same("id", "at", "build", "loadout", "number", "why", "source"), ("id",)),
    "build-game": Kind("build_game", ("build-records/game/*.jsonl",), same("id", "at", "build", "what", "result", "value", "source"), ("id",)),
    "fight-plans": Kind("fight_plan", ("build-records/fight-plans/*.jsonl",), same("at", "build", "loadout", "cycle", "extra_mana", "ramp", "ramp_from", "ramp_to", "ramp_seconds", "why",
                                                                                   dropped="dropped_at"), ("build", "loadout", "at"), parts=_counted),
    "fight-runs": Kind("fight_run", ("build-records/fight-runs/*.jsonl",), same("id", "at", "build", "loadout", "boss", "cycle", "pob_dps", "low", "likely", "high", "seconds", "fights", "seed",
                                                                                "game_version"), ("id",)),
    "package-tries": Kind("package_try", ("build-records/package-tries/*.jsonl",), same("id", "at", "build", "loadout", "scene", "share", "dps_without", "dps_with", "life_without", "life_with", "kept", "why",
                                                                                       "game_version", state="condition_id"), ("id",),
                          parts=lambda row, save: {"package_try_part": [{"n": n, **{k: p[k] for k in ("does", "kind", "name", "place")}, "node_id": p["node"]} for n, p in enumerate(row["parts"], 1)]}),
    "package-looks": Kind("package_look", ("build-records/package-looks/*.jsonl",), same("id", "at", "build", "loadout", "looked", "best", "gain", "share", "unproven", "game_version", state="condition_id", skill="main_skill"), ("id",)),
    "engine-pieces": Kind("engine_piece", ("build-records/engine-pieces/*.jsonl",), same("id", "at", "job_id", "ascendancy", "engine", "source", "piece", "standing", "damage", "life", "said", "verdict", "why", "game_version",
                                                                                        skill="main_skill"), ("id", "at")),
    "owner-bars": Kind("owner_bar", ("build-records/bars/*.jsonl",), same("id", "at", "what", "gear", "least", "goal", "unit", "said", "build"), ("id",)),
    "owner-rules": Kind("owner_rule", ("owner-records/rules/*.jsonl",), same("id", "at", "place", "rule", "said", "said_at", "source", "build", "phase", "how", "instead_of", "why_dropped",
                                                                             dropped="dropped_at"), ("id", "at"), lambda row, save: {}, _lines("owner_rule_line", jobs="job", checks="check")),
    "last-reads": Kind("last_read", ("owner-records/last-reads/*.jsonl",), same("id", "at", "job_id", "kind", "subject", "asked", "message", "reader", "verdict", "read_at"), ("id", "at"),
                       lambda row, save: {}, _lines("last_read_line", shown="shown", objections="objection", answered="answered", slips="slip", causes="cause")),
    "review-causes": Kind("review_cause", ("build-records/review-causes/*.jsonl",), same("id", "at", "job_id", "kind", "cause", "event", "sort", "said", "subject", "review", "proof", "reader"), ("id",)),
    "idea-scores": Kind("idea_score", ("build-records/idea-scores/*.jsonl",), same("id", "at", "job_id", "idea", "question", "score", "basis", "why", "reader", "review"), ("id",)),
    "effort-reviews": Kind("effort_review", ("build-records/effort-reviews/*.jsonl",), same("id", "at", "build", "minutes", "reader"), ("id", "at"), parts=_weighed),
    "owner-tests": Kind("owner_test", ("owner-records/tests/*.jsonl",), same("id", "at", "place", "title", "build", "picked", "minutes", "why", "until", "pass", "fail",
                                                                             "why_dropped", record="film", added="added_at", dropped="dropped_at"), ("id", "at"), _outcome,
                        _lines("owner_line", need="need", steps="step", runs="run")),
    "owner-questions": Kind("owner_question", ("owner-records/questions/*.jsonl",), same("id", "at", "place", "title", "build", "worth", "why", "until", "looked", "why_dropped",
                                                                                         added="added_at", dropped="dropped_at"), ("id", "at"), _reply, _lines("owner_line", answers="answer")),
    "owner-settings": Kind("owner_setting", ("owner-records/settings/*.jsonl",), same("id", "at", "value"), ("id", "at")),
    "search-aims": Kind("search_aim", ("search-aims/*.jsonl",), same("id", "at", "goal", "note", dropped="dropped_at"), ("id", "at"), lambda row, save: {},
                        _lines("search_aim_line", keep="keep", ban="ban", hold="hold")),
    "account-says": Kind("account_says", ("owner-records/account-says/*.jsonl",), same("at", "account", "why", to="until", **{"from": "since"}), ("at",)),
    "app-menu": Kind("app_menu", ("app-records/menu/*.jsonl",), same("id", "at", "place", "what", "title", "blurb", "kind", "icon", "file", "feed", "link", "first", "updated", "old", "hidden",
                                                                     "why_dropped", group="group_id", dropped="dropped_at"), ("what", "id", "at"), lambda row, save: {},
                     _lines("app_menu_line", css="css", to="to")),
    "tool-gaps": Kind("tool_gap", ("tool-gaps/*.json",), same("id", "at", "tool", "needed", "instead", "minutes", job="job_id", closed="closed_by"), ("id", "at")),
    "web-gaps": Kind("data_gap", ("web-gaps/*.json",), same("id", "at", "had", "by", version="game_version", what="looked_up", source="found_at", target="belongs_in",
                                                            closed="closed_by"), ("id", "at", "what", "source")),
    "jobs": Kind("job", ("jobs/*.json",), same("id", "kind", "subject", job="title", started="started_at", commit="commit_id", finished="finished_at",
                                               ended="ended_at", outcome="outcome"),
                 ("id",), lambda row, save: _receipt_named(row, save) | {"minutes": (row.get("time") or {}).get("minutes"), "command_minutes": (row.get("time") or {}).get("commands")}, changes=True),
    "receipts": Kind("receipt", ("receipts/*.json",), same("id", "kind", "subject", made="made_at", pob="pob_commit"), ("id",),
                     lambda row, save: {"commit_id": (row.get("toolkit") or {}).get("commit"), "findings": len(row.get("findings") or [])}),
    "runs": Kind("run", ("logs/*.sqlite",), same("id", "at", "tool", "args", "exit", "crash", "said", "parent", "cpu", "child_cpu", "loading", "metrics_ms", s="seconds", v="commit_id"), ("id",),
                 lambda row, save: {"job_id": Path(save).stem}, _steps, changes=True, large=True, apart=("steps", "numbers")),
    "old-runs": Kind("run", ("logs/*.jsonl",), same("at", "tool", "args", "exit", "crash", s="seconds", v="commit_id"), ("at", "tool", "args"),
                     lambda row, save: {"job_id": Path(save).stem}, changes=True, large=True),   # before the logs were databases: 1.3 GB
}
MATCHED = ("listings", "own-listings", "own-prices", "for-sale", "own-sales", "sales-seen", "craft-runs", "my-items", "owned", "rolls")   # kinds whose base and lines tools/item_links.py matches


# ---------------------------------------------------------------- the saved files
def folder() -> Path:
    return paths.data_dir()


def _files(kind: Kind, place: Path | None = None) -> dict[str, tuple[Path, int, int]]:
    """Every save of a kind: its name -> (file, size, time of change)."""
    at = place or folder()
    found = {p.relative_to(at).as_posix(): p for pattern in kind.files for p in at.glob(pattern)}
    if not place and kind.shipped and (ROOT / kind.shipped).exists():
        found[SHIPPED + kind.shipped] = ROOT / kind.shipped

    def stat(item: tuple[str, Path]):
        with contextlib.suppress(OSError):
            s = item[1].stat()
            return item[0], (item[1], s.st_size, s.st_mtime_ns)
        return None
    with ThreadPoolExecutor(16) as pool:   # a shared folder answers slowly, but many at once
        return dict(filter(None, pool.map(stat, found.items())))


PLAIN_ASK = {"corrupted", "sanctified", "mirrored", "fractured_item"}   # conditions that leave what a line alone costs as it is


def _line_searches(words: str) -> list[dict]:
    """The searches of a request file that asked for one line and nothing else, cheapest first."""
    try:
        told = json.loads(words)
    except ValueError as e:
        return [{"_error": str(e), "_text": words[:2000]}]
    out = []
    for e in told if isinstance(told, list) else told.get("requests", []):
        named = [m for m in e.get("mods", []) if not m.startswith("# ")]
        if len(named) == 1 and " :: " in named[0] and not e.get("any") and e.get("sort", "cheapest") == "cheapest" and not e.get("min_div") and {f.split("=")[0] for f in e.get("filters", [])} <= PLAIN_ASK:
            line, least = named[0].removeprefix("fractured: ").split(" :: ", 1)
            out.append({"id": e["id"], "item": e.get("item", ""), "words": line, "least": float(re.match(r"[\d.]*", least)[0] or 0), "locked": int(named[0].startswith("fractured: "))})
    return out


def _parse(name: str, save: str, data: bytes, place: Path | None = None) -> list[dict]:
    """The rows of one saved file. A line that can't be read stays, marked, because losing it silently would be worse."""
    if save.endswith(".sqlite"):
        import runlog
        try:
            return [r for r in runlog.unpacked(data) if r["kind"] == "run"]
        except sqlite3.Error as e:
            return [{"_error": str(e), "_text": save}]
    words = data.decode("utf-8", errors="replace")
    if name == "line-searches":
        return _line_searches(words)
    if save.endswith(".json"):
        if name in ("own-listings", "own-prices"):   # {listing id: what was seen of it}
            return [{"id": i, **x} for i, x in _json(words).items() if isinstance(x, dict)]
        if name == "for-sale":   # the page of the owner's listings, with what they sold and were advised beside it
            page = _json(words)
            return [{**x, "read_at": page.get("read_at")} for x in page.get("items", [])]
        found = _json(words)
        return [] if name == "characters" and "connected" in found else [found]   # characters/account.json, from before settings were rows
    if name == "trade-searches":   # the first line of what a booked search read; its listings are saved with the prices
        head = re.match(r"# (\S+): ([\d,]+) listed, (\d+) read at (\S+?Z)", words)
        return [{"id": head[1], "listed": int(head[2].replace(",", "")), "read": int(head[3]), "seen": head[4]}] if head else []
    if save.endswith(".tsv"):
        quoting = {} if name in ("sales", "own-marks", "old-prices") else {"quoting": csv.QUOTE_NONE}   # as each tool writes its own
        found = list(csv.DictReader(io.StringIO(words, newline=""), delimiter="\t", **quoting))
        if name == "prices":
            about = ((place or folder()) / save).with_name("INDEX.md")
            said = about.read_text(encoding="utf-8") if about.exists() else ""
            at, league = re.search(r"captured (\d{4}-\d\d-\d\dT\d\d:\d\dZ)", said), re.search(r"economy, ([^,]+), captured", said)
            patch = re.search(r"^game_version: *(\S+)", said, re.M)
            return [{**r, "taken_at": at[1] if at else Path(save).parent.name, "league": league[1] if league else None, "game_version": patch[1] if patch else None} for r in found]
        return found
    found = [_json(x) | ({"_line": n} if name in LEDGERS else {}) for n, x in enumerate(words.split("\n"), 1) if x.strip()]
    if name == "meta":
        taken = found[0] if found and found[0].get("_meta") else {}
        return [{**r, "line": n, "taken": {k: taken.get(k) for k in ("captured", "date", "league", "level_range")}} for n, r in enumerate(found, 1) if not r.get("_meta")]
    if name == "creators":
        tiers = {r["streamer"]: r.get("tier") for r in found if r.get("kind") == "creator"}
        return [{**{k: v for k, v in r.items() if k not in ("ac", "nm")}, "tier": tiers.get(r["streamer"])} for r in found if r.get("kind") == "character"]
    if name == "old-runs":
        return [r for r in found if r.get("kind") == "run"]
    return found


LEDGERS = ("verdicts", "combos", "predictions", "pob-deltas", "stat-prices")


def _json(words: str) -> dict:
    try:
        row = json.loads(words)
        return row if isinstance(row, dict) else {"_error": "not an object", "_text": words[:2000]}
    except ValueError as e:
        return {"_error": str(e), "_text": words[:2000]}


# ---------------------------------------------------------------- the database
def _open(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(path, timeout=60, isolation_level=None, check_same_thread=False)
    con.execute("pragma synchronous = off")   # it can be filled again from the files
    con.execute("pragma foreign_keys = on")   # SQLite checks keys only where a connection asks for it
    con.create_function("base_of", 1, _base_of)
    con.create_function("area_of", 1, _area_of)
    return con


def _fitting_snapshots() -> list[Path]:
    """The dated copies of this version, oldest first. The version is in a database's first 100 bytes, so none is fetched whole to be refused."""
    out = []
    for path in sorted((folder() / "records" / "snapshots").glob("*.sqlite*")):
        if path.suffix not in (".sqlite", ".gz"):
            continue
        with contextlib.suppress(OSError, EOFError), (gzip.open(path, "rb") if path.suffix == ".gz" else open(path, "rb", buffering=0)) as f:
            if int.from_bytes(f.read(100)[60:64], "big") == version():
                out.append(path)
    return out


def _new(place: Path) -> None:
    """A database to start from: the newest dated copy that fits this version, or an empty one."""
    place.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(prefix="records.", suffix=".part", dir=place.parent)
    os.close(handle)
    try:
        for old in reversed(_fitting_snapshots()):
            with contextlib.suppress(sqlite3.Error, OSError, EOFError, zlib.error):
                with gzip.open(old, "rb") if old.suffix == ".gz" else open(old, "rb") as packed, open(name, "wb") as whole:
                    shutil.copyfileobj(packed, whole, 1 << 20)
                with contextlib.closing(_open(Path(name))) as con:
                    if con.execute("pragma quick_check").fetchone()[0] == "ok":
                        break
        else:
            Path(name).write_bytes(b"")
            with contextlib.closing(_open(Path(name))) as con:
                con.executescript(SCHEMA.read_text(encoding="utf-8"))
                db.index_keys(con)
                con.execute(f"pragma user_version = {version()}")
        with contextlib.closing(_open(Path(name))) as con:
            con.execute("delete from filled_from")
            con.execute("insert into filled_from values (?)", (str(folder()),))
        os.replace(name, place)
    finally:
        with contextlib.suppress(OSError):
            os.remove(name)


@functools.cache
def version() -> int:
    """Changes with the schema and with how rows are read, so an older database is filled anew."""
    return int(hashlib.sha256(SCHEMA.read_bytes() + repr([[(n, k[:4]) for n, k in KINDS.items()], record_keys.SAVED]).encode()).hexdigest()[:7], 16)


_opened: dict[Path, sqlite3.Connection] = {}


def _passing(place: Path) -> bool:
    """Whether this private folder is a test's own, inside the temporary folder."""
    return Path(tempfile.gettempdir()).resolve() in place.resolve().parents


def _place() -> Path:
    """This copy's database: records-<version>-<private folder>.sqlite. Code of another version, or one that reads another folder, has a file of
    its own, so none replaces a file that another program has open. A private folder inside the temporary folder is a test's, so its database goes there too."""
    of = folder() / FILE.name if _passing(folder()) else FILE
    return of.with_name(f"{of.stem}-{version():07x}-{hashlib.sha256(str(folder()).encode()).hexdigest()[:6]}{of.suffix}")


UNUSED = 24 * 3600   # seconds after which another version's file, a third of a gigabyte, is taken away


def _tidy(place: Path) -> None:
    """Take away the files of other versions that nothing opened for a day. They hold nothing of their own: the saved files fill a new one."""
    for old in place.parent.glob(f"{FILE.stem}*{FILE.suffix}"):
        with contextlib.suppress(OSError):   # Windows keeps a file that is open
            if old != place and time.time() - old.stat().st_mtime > UNUSED:
                old.unlink()


@contextlib.contextmanager
def _alone(place: Path):
    """One process at a time makes the database new; the others wait here. Two at once swapped it under each other, and the first then couldn't write to it.
    The lock is SQLite's own on a small file beside it, so it ends with the process, also when that crashes."""
    place.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.closing(sqlite3.connect(place.with_name("records.lock"), timeout=600, isolation_level=None)) as lock:
        lock.execute("begin exclusive")
        yield


def _con() -> sqlite3.Connection:
    place = _place()
    if place not in _opened:
        if not (place.exists() and _fits(place)):
            with _alone(place):
                if not (place.exists() and _fits(place)):   # another process may have made it meanwhile
                    _new(place)
                    _tidy(place)
        _opened[place] = _open(place)
    with contextlib.suppress(OSError):
        os.utime(place)   # in use, so _tidy() of another version leaves it
    return _opened[place]


def _fits(place: Path) -> bool:
    with contextlib.suppress(sqlite3.Error), contextlib.closing(_open(place)) as con:
        return (con.execute("pragma user_version").fetchone()[0] == version()
                and [f for f, in con.execute("select folder from filled_from")] == [str(folder())])
    return False


def forget() -> None:
    for con in _opened.values():
        con.close()
    _opened.clear()
    _agreed.clear()


def _insert(con: sqlite3.Connection, kind: Kind, save: str, numbered: list[tuple[int, dict]]) -> None:
    """The rows of one save in their tables. One that doesn't fit them, as two parts under one name don't, is kept whole and as its own row, without its parts."""
    if not numbered:
        return
    con.execute("savepoint one_save")
    try:
        _put(con, kind, save, numbered)
    except sqlite3.IntegrityError:
        con.execute("rollback to one_save")
        for n, row in numbered:
            con.execute("savepoint one_row")
            try:
                _put(con, kind, save, [(n, row)])
            except sqlite3.IntegrityError as e:
                con.execute("rollback to one_row")
                print(f"records.py: line {n} of {save} is kept without its parts ({e})", file=sys.stderr)
                _put(con, kind, save, [(n, row)], whole=False)
            con.execute("release one_row")
    con.execute("release one_save")


def _put(con: sqlite3.Connection, kind: Kind, save: str, numbered: list[tuple[int, dict]], whole: bool = True) -> None:
    names, main, parts = [], [], defaultdict(list)
    for n, row in numbered:
        values = {column: _plain(row.get(field)) for field, column in kind.fields.items()}
        try:
            more, beside = ({}, {}) if "_error" in row else (kind.more(row, save), kind.parts(row, save) if whole else {})
        except (AttributeError, IndexError, KeyError, TypeError, ValueError) as e:   # a row in a shape nobody planned for is kept whole
            print(f"records.py: line {n} of {save} is kept, but only as a whole ({type(e).__name__}: {e})", file=sys.stderr)
            more, beside = {}, {}
        values |= {c: _plain(v) for c, v in more.items()}
        for table, found in beside.items():
            parts[table] += [(save, n, r if isinstance(r, tuple) or "n" in r else {"n": i, **r}) for i, r in enumerate(found, 1)]
        names = names or [*values]
        if [*values] != names:
            values = {c: values.get(c) for c in dict.fromkeys([*names, *values])}
            names = [*values]
        main.append((n, values, json.dumps({k: v for k, v in row.items() if k not in kind.apart} if kind.apart else row, ensure_ascii=False)))
    db.insert(con, "saved_row", ["save", "line", "record"], [(save, n, record) for n, _, record in main])
    db.insert(con, kind.table, ["save", "line", *names], [(save, n, *(v.get(c) for c in names)) for n, v, _ in main])
    for table, found in parts.items():
        columns = [r[1] for r in con.execute(f'pragma table_info("{table}")')][2:]
        for shape, some in _by(found, lambda x: tuple(c for c in columns if c in x[2]) if isinstance(x[2], dict) else tuple(columns[:len(x[2])])).items():
            db.insert(con, table, ["save", "line", *shape], [(s, n, *([r[c] for c in shape] if isinstance(r, dict) else r)) for s, n, r in some])


def _by(found: list, key: Callable) -> dict:
    out: dict = {}
    for x in found:
        out.setdefault(key(x), []).append(x)
    return out


def _plain(v):
    return None if v == "" else json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v


def _key(kind: Kind, row: dict) -> str:
    return " | ".join(str(_plain(row.get(f)) or "") for f in kind.key) if "_error" not in row else row["_text"][:200]


_looked: set[str] | None = None     # inside once(): the kinds whose saves were looked through already


@contextlib.contextmanager
def once():
    """While this is open, new saves of a kind are looked for once: for a tool that only reads, asks many times and is done in a minute."""
    global _looked
    before, _looked = _looked, set() if _looked is None else _looked
    try:
        yield
    finally:
        _looked = before


def sync(names: list[str] | None = None, logs: bool = False) -> dict:
    """Read in every new or changed save. {"new": rows read in, "lost": rows noticed as changed or vanished, "away": folder didn't answer}."""
    con, out = _con(), {"new": 0, "lost": 0, "away": not folder().is_dir()}
    if out["away"]:
        return out
    names = [n for n in names or [n for n, k in KINDS.items() if logs or not k.large] if n not in (_looked or ())]
    if _looked is not None:
        _looked.update(names)
    if any(record_keys.names_game(KINDS[n].table) for n in names):
        _match_again(con)
    for name in names:
        kind = KINDS[name]
        now = _files(kind)
        known = {i: (size, at, gone) for i, size, at, gone in con.execute('select id, size, changed, gone from "save" where kind = ?', (name,))}
        fresh = [s for s, (_, size, at) in now.items() if known.get(s) != (size, at, 0)]
        away = [s for s, k in known.items() if s not in now and not k[2]]
        if not fresh and not away:
            continue
        with ThreadPoolExecutor(16) as pool:
            read = dict(zip(fresh, pool.map(lambda s: _bytes(now[s][0]), fresh)))
        con.execute("begin immediate")
        try:
            _take(con, name, kind, now, read, away, out)
            con.execute("commit")
        except BaseException:
            con.execute("rollback")
            raise
    return out


_agreed: dict[Path, set[str]] = {}   # database file -> the game tables this process has seen it matched with


def _match_again(con: sqlite3.Connection) -> None:
    """When the game's tables or the matching rules changed: takes over the ids there are now, and finds every saved row's keys anew.
    The words are matched before the database is taken, and only what comes out different is written, so other processes hardly wait. Once for each
    version of the tables: a process that still has the tables from before a merge open doesn't turn it back, which had two of them undo each other for minutes."""
    game, seen = _game(), _agreed.setdefault(_place(), set())
    now = lambda: [g for g, in con.execute("select game from matched_with")] == [game]   # noqa: E731
    if game in seen or not db.game().execute("select 1 from item_base limit 1").fetchone():   # a copy without the game's tables keeps the keys it has
        return
    if not now():
        saves = lambda: dict(con.execute(f'select id, sha256 from "save" where kind in ({", ".join("?" * len(MATCHED))})', MATCHED))   # noqa: E731
        before = saves()
        found = {name: _rematched(con, KINDS[name]) for name in MATCHED}
        con.execute("begin immediate")
        try:
            if not now():   # another process may have done it while this one worked or waited
                late = {s for s, sha in saves().items() if before.get(s) != sha}   # read in meanwhile
                record_keys.take_game(con, db.game())
                for name, rows_ in found.items():
                    _put_keys(con, KINDS[name], [r for r in rows_ if r[0] not in late] + (_rematched(con, KINDS[name], late) if late else []))
                record_keys.match_game(con)
                con.execute("delete from matched_with")
                con.execute("insert into matched_with values (?)", (game,))
            con.execute("commit")
        except BaseException:
            con.execute("rollback")
            raise
    seen.add(game)


BESIDE = {"listing_mod": "", "own_sale_mod": "", "unmatched_word": " and column_name in ('base_id', 'modifier_id')"}   # what item_links fills beside a row


def _rematched(con: sqlite3.Connection, kind: Kind, only: set[str] | None = None) -> list[tuple[str, int, dict, dict]]:
    """The rows whose keys come out different with the game's tables of now: (save, line, its columns, table -> the rows beside it). only: in these saves."""
    out, had = [], {}
    keyed = [c for c in ("base_id", "unique_name") if c in {r[1] for r in con.execute(f'pragma table_info("{kind.table}")')}]
    stands = {(s, n): v for s, n, *v in con.execute(f'select save, line{"".join(", " + c for c in keyed)} from "{kind.table}"')}
    for table, where in BESIDE.items():
        had[table] = defaultdict(list)
        for s, n, *v in con.execute(f'select t.* from "{table}" t join "{kind.table}" k using (save, line) where 1{where}'):
            had[table][s, n].append(tuple(v))
    for save, line, record in con.execute(f'select save, line, record from saved_row join "{kind.table}" using (save, line)'):
        if only is not None and save not in only:
            continue
        row = json.loads(record)
        if "_error" in row:
            continue
        try:
            more, parts = kind.more(row, save), kind.parts(row, save)
        except (AttributeError, IndexError, KeyError, TypeError, ValueError):   # said when it was read in
            continue
        keys = {c: more[c] for c, old in zip(keyed, stands[save, line]) if c in more and more[c] != old}
        beside = {t: parts[t] for t in BESIDE if t in parts and Counter(map(tuple, parts[t])) != Counter(h[:len(parts[t][0])] if parts[t] else h for h in had[t][save, line])}
        if keys or beside:
            out.append((save, line, keys, beside))
    return out


def _put_keys(con: sqlite3.Connection, kind: Kind, found: list[tuple[str, int, dict, dict]]) -> None:
    for save, line, keys, beside in found:
        if keys:
            con.execute(f'update "{kind.table}" set {", ".join(f"{c} = ?" for c in keys)} where save = ? and line = ?', (*keys.values(), save, line))
        for table, rows_ in beside.items():
            con.execute(f'delete from "{table}" where save = ? and line = ?{BESIDE[table]}', (save, line))
            if rows_:
                columns = [r[1] for r in con.execute(f'pragma table_info("{table}")')]
                db.insert(con, table, columns[:2 + len(rows_[0])], [(save, line, *r) for r in rows_])


def _bytes(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None


def _take(con: sqlite3.Connection, name: str, kind: Kind, now: dict, read: dict, away: list[str], out: dict) -> None:
    at = time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime())
    missing: list[tuple[str, int, dict, dict | None]] = []   # save, line, row before, the row with its key now
    keep: dict[str, list[dict]] = defaultdict(list)          # rows gone from a file that is still there
    for save, data in read.items():
        if data is None:
            continue
        _, size, changed = now[save]
        sha = hashlib.sha256(data).hexdigest()
        had = con.execute('select sha256, size, changed, gone from "save" where id = ?', (save,)).fetchone()
        if had and had[0] == sha:   # another process read it in meanwhile, only its time changed, or a vanished file is back
            con.execute("delete from lost where save = ? and what = 'vanished' and accepted is null and ?", (save, had[3]))
            con.execute('update "save" set size = ?, changed = ?, gone = 0 where id = ?', (size, changed, save))
            continue
        found = _parse(name, save, data)
        if had:
            before = [(n, json.loads(r)) for n, r in con.execute("select line, record from saved_row where save = ? order by line", (save,))]
            left = Counter(_same(r) for r in found)
            keyed = {_key(kind, r): r for r in found}
            for n, row in before:
                if left[_same(row)] > 0:
                    left[_same(row)] -= 1
                elif n >= GONE:   # reported when it vanished
                    keep[save].append(row)
                elif not (kind.changes or save.startswith(SHIPPED)):
                    missing.append((save, n, row, keyed.get(_key(kind, row))))
            _drop(con, save)
            out["new"] += max(0, len(found) - len(before))
        else:
            out["new"] += len(found)
        con.execute("""insert into "save" values (?, ?, ?, ?, ?, ?, ?, 0) on conflict (id) do update set kind = excluded.kind, size = excluded.size, changed = excluded.changed,
                       sha256 = excluded.sha256, rows = excluded.rows, read_at = excluded.read_at, gone = 0""", (save, name, size, changed, sha, len(found), at))
        _insert(con, kind, save, list(enumerate(found, 1)))
    for save in away:
        con.execute('update "save" set gone = 1 where id = ?', (save,))
        if not (kind.changes or save.startswith(SHIPPED)):
            missing += [(save, n, json.loads(r), None) for n, r in con.execute("select line, record from saved_row where save = ? order by line", (save,))]
    elsewhere: dict[str, set[str]] = defaultdict(set)
    for save, record in con.execute('select r.save, r.record from saved_row r join "save" s on s.id = r.save where s.kind = ?', (name,)) if missing else ():
        elsewhere[_same(json.loads(record))].add(save)
    for save, n, row, after in missing:
        if elsewhere[_same(row)] - {save}:   # moved to another file, so nothing is lost
            if save in away:
                _drop(con, save, n)
            continue
        out["lost"] += 1
        con.execute("insert into lost (save, kind, key, what, before, after, noticed_at) values (?, ?, ?, ?, ?, ?, ?)",
                    (save, name, _key(kind, row), "changed" if after else "vanished", json.dumps(row, ensure_ascii=False),
                     json.dumps(after, ensure_ascii=False) if after else None, at))
        if not after and save not in away:
            keep[save].append(row)
    for save, rows_ in keep.items():   # a vanished row still counts, after the rows its file has now
        _insert(con, kind, save, list(enumerate(rows_, GONE)))
    record_keys.settle(con, kind.table)


def _same(row: dict) -> str:
    return json.dumps({k: v for k, v in row.items() if k not in ("_line", "line")}, ensure_ascii=False, sort_keys=True)


def _drop(con: sqlite3.Connection, save: str, line: int | None = None) -> None:
    """Takes a save's rows out, or one of them; everything that hangs on a row goes with it (on delete cascade)."""
    con.execute("delete from saved_row where save = ?" + (" and line = ?" if line else ""), (save, line) if line else (save,))


# ---------------------------------------------------------------- reading
def connect(*names: str) -> sqlite3.Connection:
    """The database with these kinds up to date (all but the logs when none is named)."""
    if sync(list(names) or None)["away"] and _con().execute('select 1 from "save" limit 1').fetchone():
        print(f"records.py: the private folder doesn't answer ({folder()}), so this is what was read in before", file=sys.stderr)
    return _con()


ONE_AT_A_TIME = threading.RLock()   # build_check.py reads from several threads, and one connection can't answer two at once


def by_save(name: str, where: str = "", args: tuple = ()) -> dict[str, list[dict]]:
    with ONE_AT_A_TIME:
        return _by_save(name, where, args)


def _by_save(name: str, where: str = "", args: tuple = ()) -> dict[str, list[dict]]:
    """Every save of a kind with its rows as they were saved: the toolkit's own file first, then yours, oldest first. `where` is a condition
    on the table's columns. When the database can't be used (a full disk), the files answer and a condition is ignored, so the caller still checks."""
    kind = KINDS[name]
    order = lambda save: (not save.startswith(SHIPPED), not re.fullmatch(r"[^.]*\.\w+", Path(save).name), save)
    try:
        con = connect(name)
        found: dict[str, list[str]] = {s: [] for s, in con.execute('select id from "save" where kind = ?', (name,))}
        some = f' and (r.save, r.line) in (select save, line from "{kind.table}" where {where})' if where else ""
        for save, record in con.execute(f'select r.save, r.record from "save" s join saved_row r on r.save = s.id where s.kind = ?{some} order by r.save, r.line', (name, *args)):
            found.setdefault(save, []).append(record)   # another session can save between the two questions
        return {s: json.loads(f"[{','.join(found[s])}]") for s in sorted(found, key=order)}
    except (sqlite3.Error, OSError) as e:
        print(f"records.py: reading {name} from the saved files, because the database can't be used ({e})", file=sys.stderr)
        now = _files(kind)
        return {s: _parse(name, s, data) for s in sorted(now, key=order) if (data := _bytes(now[s][0])) is not None}


def read(name: str, place: Path) -> dict[Path, list[dict]]:
    """The same from files kept somewhere else, without the database. place stands for the private folder's own (prices/ for prices)."""
    kind = KINDS[name]
    now = _files(kind._replace(files=tuple(p.split("/", 1)[1] for p in kind.files)), place)
    return {now[s][0]: _parse(name, s, data, place) for s in sorted(now) if (data := _bytes(now[s][0])) is not None}


def add(name: str, *new: dict) -> None:
    """Saves rows of a kind kept in monthly files (`20*.tsv`). The `at` of a row (2026-12-29T05:00:00Z) picks its month.
    A row of a day to come is a test's or a replay's: it is only saved in a folder of its own, inside the temporary folder."""
    tomorrow = f"{datetime.now(timezone.utc) + timedelta(days=1):%Y-%m-%dT%H:%M:%SZ}"
    if any(row["at"] > tomorrow for row in new) and not _passing(folder()):
        raise SystemExit(f"not saved: a {name} row is dated {max(row['at'] for row in new)}, which is still to come. A test or a replay needs a private folder of its own: "
                         "set POE2_DATA_DIR to a new temporary folder before it starts")
    for row in new:
        path = folder() / KINDS[name].files[0].replace("20*", row["at"][:7])
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [[*row.values()]] if path.exists() else [[*row], [*row.values()]]
        with path.open("a", encoding="utf-8", newline="") as fh:
            fh.write("".join("\t".join(re.sub(r"\s+", " ", str(v)) for v in line) + "\n" for line in lines))


def save(name: str, *new: dict) -> None:
    """Saves rows of a kind kept in files of JSON lines, each call in a file of its own, so that two sessions can't lose each other's rows."""
    where = folder() / KINDS[name].files[0].rsplit("/", 1)[0]
    where.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in new)
    (where / f"{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}-{secrets.token_hex(3)}.jsonl").write_text(text, encoding="utf-8", newline="\n")


def kept(name: str) -> list[dict]:
    """The rows that count now of a kind whose changes are new rows: the newest of each, in their order, without the dropped ones' places."""
    key, last = KINDS[name].key[:-1], {}
    for r in sorted(rows(name), key=lambda r: r["at"]):
        last[tuple(r.get(k) for k in key)] = r
    return sorted(last.values(), key=lambda r: r.get("place") or 0)


def keep(name: str, items: list[dict]) -> int:
    """Saves what is new or changed in this list, in this order, as new rows. An item that isn't wanted any more stays in it with `dropped`."""
    key, was = KINDS[name].key[:-1], {}
    for r in kept(name):
        was[tuple(r.get(k) for k in key)] = {k: v for k, v in r.items() if k != "at"}
    at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")   # parts of a second, so that two changes in one keep their order
    new = [{"at": at, **r} for n, x in enumerate(items, 1) if (r := {**{k: v for k, v in x.items() if k != "at"}, "place": n}) != was.get(tuple(x.get(k) for k in key))]
    if new:
        save(name, *new)
    return len(new)


def newest_setting(name: str) -> dict | None:
    """The row of a setting that counts: {"id", "at", "value"}."""
    return max((r for r in monthly("owner-settings") if r["id"] == name), key=lambda r: r["at"], default=None)


def setting(name: str) -> str | None:
    return (newest_setting(name) or {}).get("value")


def set_setting(name: str, value: str, at: str = "") -> None:
    save("owner-settings", {"id": name, "at": at or datetime.now(timezone.utc).isoformat(timespec="microseconds"), "value": value})


def monthly(name: str) -> list[dict]:
    """The rows `add` or `save` saved, straight from their files: for a program in the background, which leaves the database alone."""
    return [r for found in read(name, folder() / KINDS[name].files[0].split("/")[0]).values() for r in found]


def rows(name: str, /, own: bool | None = None, **wanted) -> list[dict]:
    """Every saved row of a kind, as it was saved. own: only yours (True) or only the toolkit's (False). wanted: only rows with this
    value in a field that is a column of the same name, in any case (rows("pob-deltas", name="Giant's Blood"))."""
    found = by_save(name, " and ".join(f'"{f}" = ? collate nocase' for f in wanted), tuple(wanted.values()))
    return [r for s, rows_ in found.items() if own is None or own != s.startswith(SHIPPED) for r in rows_
            if all(str(r.get(f)).lower() == str(v).lower() for f, v in wanted.items())]


def lost(con: sqlite3.Connection | None = None) -> list[tuple]:
    """(n, what, kind, key, save, noticed) of every changed or vanished row nobody has accepted."""
    return (con or connect()).execute("select n, what, kind, key, save, noticed_at from lost where accepted is null order by n").fetchall()


def vanished(name: str, has: dict[str, str]) -> list[tuple[str, int, dict]]:
    """(save, line, row) of the rows that are no longer in their file and whose fields look like this ("2027-01-15T*"). A row its file still has is never among them."""
    found = ((s, n, json.loads(r)) for s, n, r in connect(name).execute(
        'select r.save, r.line, r.record from saved_row r join "save" s on s.id = r.save where s.kind = ? and (r.line >= ? or s.gone = 1) order by r.save, r.line', (name, GONE)))
    return [(s, n, row) for s, n, row in found if all(fnmatch.fnmatchcase(str(row.get(f, "")), like) for f, like in has.items())]


def take_out(name: str, found: list[tuple[str, int, dict]], why: str) -> None:
    """These vanished rows count no more, for rows that were never real. The table `lost` keeps each as it was, with the reason."""
    con, kind = _con(), KINDS[name]
    con.execute("begin immediate")
    try:
        for save, line, row in found:
            at = con.execute("select max(n) from lost where save = ? and kind = ? and key = ? and what = 'vanished' and before = ?",
                             (save, name, _key(kind, row), json.dumps(row, ensure_ascii=False))).fetchone()[0]
            if at is None:
                raise SystemExit(f"nothing taken out: {name} {_key(kind, row)} isn't in the table `lost`, so it would be gone for good")
        for save, line, row in found:
            _drop(con, save, line)
            con.execute("update lost set accepted = ? where save = ? and kind = ? and key = ? and what = 'vanished' and before = ?",
                        (f"taken out: {why}", save, name, _key(kind, row), json.dumps(row, ensure_ascii=False)))
        record_keys.settle(con, kind.table)
        con.execute("commit")
    except BaseException:
        con.execute("rollback")
        raise


def named(old: str) -> list[tuple[str, str, str]]:
    """(id now, what it says, where the old id was used) for every row an id can mean. It never picks one."""
    con = connect(*LEDGERS, "old-ids")
    says = {"verdict": "subject", "combo": "claim", "prediction": "correction", "pob_delta": "name", "upgrade_price": "change"}
    find = lambda i: [(i, text) for table, column in says.items() for text, in con.execute(f'select "{column}" from "{table}" where id = ? collate nocase', (i,))]
    out = [(i, text, "this id") for i, text in find(old)]
    for now, where, claim in con.execute("select row_id, named_in, claim from old_id where old_id = ? collate nocase", (old,)):
        out += [(i, text, where) for i, text in find(now)] if now and find(now) else [(now or "never merged", claim or "", where)]
    where: dict[tuple[str, str], list[str]] = defaultdict(list)
    for i, text, place in out:
        if place not in where[i, text]:
            where[i, text].append(place)
    return [(i, text, ", ".join(places)) for (i, text), places in where.items()]


def snapshot(force: bool = False) -> Path | None:
    """A dated copy of the database beside the saves, when the newest of this version is a day old. Only the newest few stay: each holds all there is.
    Packed: the whole one passed the 500 MB a shared folder takes in one file, and a seventh of it is fetched faster."""
    place = folder() / "records" / "snapshots"
    have = _fitting_snapshots()   # after a change to the tables there is none, and every new copy would read all saves one by one
    if not folder().is_dir() or have and not force and time.time() - have[-1].stat().st_mtime < SNAPSHOT_AFTER:
        return None
    place.mkdir(parents=True, exist_ok=True)
    name = f"{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}-{secrets.token_hex(3)}.sqlite.gz"
    with tempfile.TemporaryDirectory() as tmp:
        _con().execute("vacuum into ?", (str(Path(tmp) / "whole"),))
        with open(Path(tmp) / "whole", "rb") as whole, gzip.open(Path(tmp) / name, "wb", compresslevel=1) as packed:
            shutil.copyfileobj(whole, packed, 1 << 20)
        shutil.copyfile(Path(tmp) / name, place / f"{name}.part")
    os.replace(place / f"{name}.part", place / name)
    for old in sorted(p for p in place.glob("*.sqlite*") if p.suffix != ".part")[:-KEPT]:
        if re.fullmatch(r"\d{8}-\d{6}-[0-9a-f]{6}\.sqlite(\.gz)?", old.name):
            with contextlib.suppress(OSError):
                old.unlink()
    return place / name


# ---------------------------------------------------------------- the command
def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sync", help="read in every save not seen yet")
    s.add_argument("--logs", action="store_true", help="the job logs too (hundreds of MB the first time)")
    s.add_argument("--snapshot", action="store_true", help="put a dated copy in the private folder now")
    t = sub.add_parser("tables", help="the tables, or one table's columns")
    t.add_argument("table", nargs="?")
    q = sub.add_parser("sql", help="read anything with a select")
    q.add_argument("query")
    q.add_argument("--limit", type=int, default=50, help="rows shown (default 50)")
    i = sub.add_parser("id", help="the rows an id means, also one that was renamed")
    i.add_argument("id")
    sub.add_parser("lost", help="saved rows that were changed or vanished")
    a_ = sub.add_parser("accept", help="mark a change as meant")
    a_.add_argument("n", nargs="+", type=int)
    a_.add_argument("--why", required=True)
    o = sub.add_parser("take-out", help="vanished rows that were never real count no more; without --yes it only lists them")
    o.add_argument("kind", choices=sorted(KINDS))
    o.add_argument("--has", action="append", required=True, metavar="FIELD=VALUE", help="only rows with this value; * stands for anything; can be repeated")
    o.add_argument("--why", required=True)
    o.add_argument("--yes", action="store_true", help="take them out, after the list was read")
    a = p.parse_args()
    if a.cmd == "sync":
        began = time.time()
        did = sync(logs=a.logs)
        if did["away"]:
            raise SystemExit(f"the private folder doesn't answer: {folder()}")
        made = snapshot(a.snapshot)
        con = _con()
        n, = con.execute('select count(*) from "save" where gone = 0').fetchone()
        print(f"{did['new']:,} new rows read in {time.time() - began:.1f} s; {n:,} saves in all." + (f" Dated copy: records/snapshots/{made.name}" if made else ""))
        _show_lost(lost(con))   # `lost` and check.py say it with their result; setup must not stop at it
        return 0
    if a.cmd == "lost":
        return _show_lost(lost())
    if a.cmd == "accept":
        con = _con()
        done = sum(con.execute("update lost set accepted = ? where n = ? and accepted is null", (a.why, n)).rowcount for n in a.n)
        print(f"{done} accepted.")
        return 0
    if a.cmd == "take-out":
        has = dict(h.split("=", 1) if "=" in h else p.error(f"--has wants FIELD=VALUE, not {h}") for h in a.has)
        found = vanished(a.kind, has)
        if a.yes:
            take_out(a.kind, found, a.why)
            print(f"{len(found)} rows taken out of this copy's database. The table `lost` keeps them. Other copies have their own database: run it there too.")
            return 0
        for save, line, row in found:
            print(f"{save} {line}: " + " | ".join(str(v) for v in row.values() if v not in ("", None))[:200])
        print(f"{len(found)} {a.kind} rows that are no longer in their file would be taken out. Nothing was changed. Read the list, then the same with --yes.")
        return 0
    if a.cmd == "id":
        found = named(a.id)
        if not found:
            raise SystemExit(f"no saved row is or was called {a.id}")
        print("\n".join(f"{now}: {text}  ({'its id now' if where == 'this id' else f'called {a.id} in {where}'})" for now, text, where in found))
        if len({now for now, _, _ in found}) > 1:
            print(f"{a.id} means more than one row. Which one depends on where you read it.")
        return 0
    con = connect()
    if a.cmd == "sql":
        db.show_query(con, a.query, a.limit)
    else:
        db.show_tables(con, SCHEMA, a.table)
    return 0


def _show_lost(found: list[tuple]) -> int:
    for n, what, kind, key, save, at in found[:30]:
        print(f"{what.upper()} {n}: {kind} {key[:110]} (in {save}, noticed {at})")
    if found:
        print(f"{len(found)} saved rows were changed or vanished. The database still has them as they were (table lost). "
              "If a change was meant: python tools/records.py accept <n> --why \"...\"")
    return 1 if found else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
