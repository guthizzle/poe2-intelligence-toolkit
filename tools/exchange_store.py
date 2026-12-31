#!/usr/bin/env python3
"""The hours of GGG's currency exchange feed, in a database: tools/exchange_feed.py, flips.py and money.py read it. No command of its own.

`hours([start, ...], league)` gives {start of the hour: its trades}. An hour nobody read yet is fetched, once for every copy: it is kept in the private
folder (raw/exchange/, one packed table an hour), and db/exchange.sqlite of this copy takes in only the hours somebody asks for.
Source: https://web.poecdn.com/api/currency-exchange/poe2/<unix hour>. It needs no login and also gives past hours; the current one isn't published.
Item names come from the pinned RePoE export (vendor/repoe-poe2.lock). Stdlib only.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import re
import secrets
import sqlite3
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Iterable, NamedTuple

import db
import paths

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "schema" / "exchange.sql"
FEED = "https://web.poecdn.com/api/currency-exchange/poe2/"
DIVINE, CHAOS, EXALTED = ORBS = ("Divine Orb", "Chaos Orb", "Exalted Orb")
HOUR, PAUSE = 3600, 0.6   # seconds; the pause is between two requests


class Trade(NamedTuple):
    """An item against an orb in one hour: units bought, orbs paid for all of them, the hour's lowest and highest price of one, and the most on offer on both sides."""
    item: str
    paid_in: str
    units: float
    paid: float
    low: float | None = None
    high: float | None = None
    on_offer: int = 0
    orbs_on_offer: int = 0


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "poe2-price-reader/1.0", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=90) as r:
        body = r.read()
    return gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body


def item_names() -> dict[str, str]:
    """{the feed's item id: its name}."""
    lock = json.loads((ROOT / "vendor" / "repoe-poe2.lock").read_text(encoding="utf-8"))
    src = next(s for s in lock["sources"] if s["name"] == "repoe-poe2")
    path = src["repo"].replace("https://github.com/", "")
    base = json.loads(get(f"https://raw.githubusercontent.com/{path}/{src['commit']}/data/base_items.json"))
    return {k: x["name"] for k, x in base.items() if x.get("name")}


def trades(markets: Iterable[dict], names: dict[str, str], league: str) -> list[Trade]:
    """One hour of the feed as rows. A pair of two orbs is two rows, one for each side. Two ids with one name count together."""
    found: dict[tuple[str, str], Trade] = {}
    for m in markets:
        traded = m["volume_traded"]
        if m["league"] != league or len(traded) != 2 or not all(traded.values()):
            continue
        ends, most = [m.get("lowest_ratio") or {}, m.get("highest_ratio") or {}], m.get("highest_stock") or {}
        for i, orb in (tuple(traded), tuple(traded)[::-1]):
            if names.get(orb) not in ORBS or not names.get(i) or names[i] == names[orb]:
                continue
            each = [x[orb] / x[i] for x in ends if x.get(i) and x.get(orb)]
            new = Trade(names[i], names[orb], traded[i], traded[orb], min(each, default=None), max(each, default=None), most.get(i, 0), most.get(orb, 0))
            old = found.get(new[:2])
            found[new[:2]] = new if old is None else Trade(*new[:2], old.units + new.units, old.paid + new.paid,
                                                           min((x for x in (old.low, new.low) if x is not None), default=None), max((x for x in (old.high, new.high) if x is not None), default=None),
                                                           old.on_offer + new.on_offer, old.orbs_on_offer + new.orbs_on_offer)
    return [found[k] for k in sorted(found)]


def _file(league: str, hour: int) -> Path:
    slug = re.sub(r"\W+", "-", league.lower())
    return paths.private("raw", "exchange") / f"{slug}-{hour}.tsv.gz"


def _keep(file: Path, rows: list[Trade]) -> None:
    out = io.StringIO()
    csv.writer(out, delimiter="\t", lineterminator="\n").writerows([Trade._fields, *(["" if v is None else format(v, ".12g") if isinstance(v, float) else v for v in r] for r in rows)])
    file.parent.mkdir(parents=True, exist_ok=True)
    part = file.with_name(f"{file.name}.{secrets.token_hex(3)}.part")
    part.write_bytes(gzip.compress(out.getvalue().encode(), mtime=0))
    part.replace(file)


def _kept(file: Path) -> list[Trade]:
    """A saved hour, or nothing when it isn't there or is broken (then it is fetched again)."""
    try:
        lines = csv.DictReader(io.StringIO(gzip.decompress(file.read_bytes()).decode()), delimiter="\t")
        number = lambda v: float(v) if v else None   # noqa: E731
        return [Trade(r["item"], r["paid_in"], float(r["units"]), float(r["paid"]), number(r["low"]), number(r["high"]), int(r["on_offer"]), int(r["orbs_on_offer"])) for r in lines]
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        return []


_opened: dict[Path, sqlite3.Connection] = {}


def connect() -> sqlite3.Connection:
    """This copy's database, one for each private folder and version of the tables. Its rows can always be filled again from the saved hours."""
    folder, temp = paths.private(), Path(tempfile.gettempdir()).resolve()
    home = folder if temp in folder.resolve().parents else db.FOLDER   # a test's folder keeps its own
    place = home / f"exchange-{hashlib.sha256(SCHEMA.read_bytes() + str(folder).encode()).hexdigest()[:10]}.sqlite"
    if place not in _opened:
        home.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(place, timeout=60, isolation_level=None, check_same_thread=False)
        con.execute("pragma synchronous = off")
        con.execute("begin immediate")
        if not con.execute("select 1 from sqlite_master where name = 'exchange_trade'").fetchone():
            for statement in SCHEMA.read_text(encoding="utf-8").split(";\n"):
                con.execute(statement)
        con.execute("commit")
        _opened[place] = con
    return _opened[place]


def forget() -> None:
    for con in _opened.values():
        con.close()
    _opened.clear()


def _take(con: sqlite3.Connection, league: str, hour: int, rows: list[Trade]) -> None:
    con.execute("begin immediate")
    try:
        new = con.execute("insert or ignore into exchange_hour (league, hour) values (?, ?)", (league, hour))
        if new.rowcount:   # else another process took it in meanwhile
            con.executemany("insert into exchange_trade values (?, ?, ?, ?, ?, ?, ?, ?, ?)", [(new.lastrowid, *r) for r in rows])
        con.execute("commit")
    except BaseException:
        con.execute("rollback")
        raise


def have(starts: Iterable[int], league: str) -> set[int]:
    """Which of these hours are saved, here or in the private folder."""
    here = {h for h, in connect().execute("select hour from exchange_hour where league = ?", (league,))}
    return {h for h in starts if h in here or _file(league, h).is_file()}


def hours(starts: Iterable[int], league: str, fetch: bool = True, item: str = "") -> dict[int, list[Trade]]:
    """{start of a finished hour: its trades}, oldest first, only those of `item` and the orbs' own rates when one is named. Without `fetch`, an hour nobody read yet is left out."""
    con, wanted, names = connect(), sorted(set(starts)), None
    here = {h for h, in con.execute("select hour from exchange_hour where league = ?", (league,))}
    for hour in wanted:
        if hour in here:
            continue
        rows = _kept(_file(league, hour))
        if not rows and fetch:
            names = names or item_names()
            if rows := trades(json.loads(get(FEED + str(hour)))["markets"], names, league):   # else it isn't published yet
                _keep(_file(league, hour), rows)
            time.sleep(PAUSE)
        if rows:
            _take(con, league, hour, rows)
            here.add(hour)
    out: dict[int, list[Trade]] = {h: [] for h in wanted if h in here}
    if out:
        marks = ",".join("?" * len(out))
        for hour, *row in con.execute(f"""select h.hour, t.item, t.paid_in, t.units, t.paid, t.low, t.high, t.on_offer, t.orbs_on_offer
                from exchange_hour h join exchange_trade t on t.hour_id = h.id where h.league = ? and h.hour in ({marks}) {"and t.item in (?, 'Chaos Orb', 'Exalted Orb')" if item else ""}""",
                                      (league, *out, *([item] if item else []))):
            out[hour].append(Trade(*row))
    return out
