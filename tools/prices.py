#!/usr/bin/env python3
"""Dated prices: look one up, add new ones, compare two moments, and see what is too old.

  python tools/prices.py show "sinistral necromancy" [--as-of 2026-12-22T04:00]
        every matching price with its time, source and age
  python tools/prices.py add <rows.tsv> [--dry-run]
        append trade-site or sales rows to data/prices/<day>/trade.tsv; nothing is ever overwritten
  python tools/prices.py diff 2026-12-21 2026-12-22T14:40 [--min 10]
        what moved between two moments, and which scored crafts changed profit or rank
  python tools/prices.py history "Fracturing Orb" [--days 10]
        every dated price of one item, its recent average and whether today's price is unusual
  python tools/prices.py own "<key>" --time 2026-12-22T21:46Z --ask 70d      (or: own --id <listing id>)
        mark an ask or a saved listing as your own. It stays saved, and no price or valuation counts it any more
  python tools/prices.py age
        the price behind every scored craft, oldest first, with a warning past the limit
  python tools/prices.py moves
        how fast prices have really moved, from the snapshots here; the age limit comes from this

The newest price is always the one used for buying, selling and scoring. Averages are context only: they
weigh a price by half for each day of age, stay inside one league (LEAGUE_STARTS below; a new line there refuses every older price), say how many prices they use, and
leave the newest one out so it can be compared with them. A price far from its average is flagged, never
blended; one that hardly trades says "thin market" instead, because its price jumps anyway. Every price shown says what it covers, worked out when it is read (no saved row holds it):
  exact     every copy is the same thing (currency, runes, a normal base at one item level, a unique's only roll named)
  any roll  the cheapest copy of a unique or tablet, whatever it rolled: never a price for a copy with good rolls
  wide      a search that many different items meet: the price of the cheapest ones, not of any one item Days before the first snapshot come from poe.ninja's own history and are marked backfilled.

Prices live in the private data folder's prices/ (tools/paths.py), written data/prices below.
Sources read: every data/prices/<snapshot>/prices.tsv (poe.ninja) and every data/prices/<day>/trade.tsv.
A moment is a UTC day or time; a price "as of" a moment is the newest one taken at or before it (a
bare day means its end). Keys: <page>/<name> for poe.ninja rows ("omens/Omen of Whittling"), and the
search or item in words for trade rows. Everything is in divines. Format: data/prices/README.md.
Stdlib only.
"""
from __future__ import annotations

import argparse
import csv
import functools
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import paths  # noqa: E402
import records  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PRICES = paths.prices()
NONE_YET = ("no prices saved yet. Fetch poe.ninja's with python tools/prices_capture.py, then python tools/prices_build.py <the file it wrote>; "
            "or add your own with python tools/prices.py add")
COLUMNS = ["time", "key", "status", "asks", "listed", "sample", "league", "source", "note"]
OWN = ["time", "key", "ask", "id", "note"]  # own.tsv: an ask of one trade row, or a listing id
STATUS = {"listed": "asking prices, cheapest first", "sold": "completed sales", "estimate": "a judgement; the note says from what"}
# A new league: add its line here, newest last. From then on no price of an older league is used anywhere; none is deleted.
LEAGUE_STARTS = {"Conquerors of Wraeclast": "2026-12-12"}
LEAGUE = os.environ.get("POE2_LEAGUE") or list(LEAGUE_STARTS)[-1]
UNITS = {"d": "divine", "c": "currency/Chaos Orb", "e": "currency/Exalted Orb"}
# `moves` on 21-22 December: at 12 hours a typical traded item is 8% off and one in ten 19% off;
# at 24 hours 11% and 32%. Past OLD, refresh before quoting; past STALE, don't act on it.
OLD, STALE = timedelta(hours=12), timedelta(hours=24)
HALF_LIFE = timedelta(hours=24)
UNUSUAL = 0.30  # about what one traded item in ten moves in a day
# Under these a jump says nothing: between the saved snapshots a third of thinly traded items moved 30% or more, against one
# in ten of the others. Enough of any one of them makes a market busy.
BUSY = {"divines traded": 100, "copies traded": 1000, "copies listed": 20}
WINDOW = timedelta(days=7)


def when(text: str, end: bool = False) -> datetime:
    """'2026-12-22', '2026-12-22T14:40', with seconds, 'Z' or '+00:00' too, as UTC; a bare day is its last minute if end."""
    t = re.sub(r"(T\d\d:\d\d)(:\d\d(\.\d+)?)?(Z|\+00:00)?$", r"\1", text.strip()).rstrip("Z")
    if re.fullmatch(r"\d{4}-\d\d-\d\d", t):
        t += "T23:59" if end else "T00:00"
    try:
        return datetime.strptime(t, "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    except ValueError:
        sys.exit(f"not a day or a UTC time: {text!r} (use 2026-12-22 or 2026-12-22T14:40)")


def captured(folder: Path) -> datetime:
    """When a poe.ninja snapshot was taken, from its INDEX.md."""
    hit = re.search(r"captured (\d{4}-\d\d-\d\dT\d\d:\d\dZ)", (folder / "INDEX.md").read_text(encoding="utf-8"))
    if not hit:
        sys.exit(f"{folder}/INDEX.md does not say when it was captured")
    return when(hit[1])


def leagues(folder: Path) -> set[str]:
    """The leagues a snapshot's INDEX.md names, in its title and its source line; empty when it names none."""
    try:
        text = (folder / "INDEX.md").read_text(encoding="utf-8")
    except FileNotFoundError:
        return set()
    return set(re.findall(r"^# Price snapshot \S+ \((.+)\)", text, re.M) + re.findall(r"economy, ([^,]+), captured", text))


def snapshots() -> list[Path]:
    """The poe.ninja snapshots of this league, oldest first."""
    return sorted(p.parent for p in PRICES.glob("20*/prices.tsv") if not leagues(p.parent) - {LEAGUE})


def this_league(day: str) -> bool:
    """Whether a price dated 'YYYY-MM-DD' without a league can be this league's. An unknown start date means no."""
    start = LEAGUE_STARTS.get(LEAGUE)
    return bool(start) and day >= start


def trade_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def saved(kind: str) -> dict[Path, list[dict]]:
    """{file: its rows} for "prices" (poe.ninja), "sales" (trade.tsv), "own-marks", "listings" or "old-prices", from the database (tools/records.py)."""
    if PRICES == paths.prices():
        return {paths.private(save): rows for save, rows in records.by_save(kind).items()}
    return records.read(kind, PRICES)   # prices kept somewhere else


def own_marks() -> list[dict]:
    return [r for rows in saved("own-marks").values() for r in rows]


def own_ids() -> set[str]:
    """Listing ids marked as the seller's own."""
    return {r["id"] for r in own_marks() if r["id"]}


def own_problems() -> list[str]:
    """Marks that hit no saved ask or listing, so that a typo can't pass for a mark."""
    import listings
    asks: dict[tuple, list[str]] = {}
    for rows in saved("sales").values():
        for r in rows:
            asks[r["time"], r["key"].lower()] = r["asks"].split()
    ids, out = {r["id"] for r in listings.saved_rows()}, []
    for n, r in enumerate(own_marks(), 1):
        if set(r) != set(OWN) or None in r.values():
            out.append(f"mark {n}: needs exactly these columns: {', '.join(OWN)}")
        elif bool(r["id"]) == bool(r["key"]):
            out.append(f"mark {n}: give either a listing id or a key with its time and ask")
        elif r["id"] and r["id"] not in ids:
            out.append(f"mark {n}: no saved listing has the id {r['id'][:16]}")
        elif r["key"]:
            left = asks.get((r["time"], r["key"].lower()), [])
            if r["ask"] not in left:
                out.append(f"mark {n}: {r['key']!r} at {r['time']} has no ask {r['ask'] or '(blank)'} left to mark")
            else:
                left.remove(r["ask"])
    return out


def problems(row: dict) -> list[str]:
    out = []
    if set(row) != set(COLUMNS) or None in row.values():
        return [f"needs exactly these columns: {', '.join(COLUMNS)}"]
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\dZ", row["time"]):
        out.append(f"time {row['time']!r} is not like 2026-12-22T16:42Z")
    if row["status"] not in STATUS:
        out.append(f"status {row['status']!r} is not one of {', '.join(STATUS)}")
    if row["asks"] and not all(re.fullmatch(r"\d+(\.\d+)?[dce]", x) for x in row["asks"].split()):
        out.append(f"asks {row['asks']!r}: write each price as a number and d, c or e")
    if not row["key"] or not row["league"] or not row["source"]:
        out.append("key, league and source can't be blank")
    if row["status"] == "estimate" and not row["note"]:
        out.append("an estimate needs a note saying what it is based on")
    for col in ("listed", "sample"):
        if not re.fullmatch(r"\d*", row[col]):
            out.append(f"{col} {row[col]!r} is not a whole number")
    return out


@functools.cache
def uniques() -> dict[str, int]:
    """{unique's name in lower case: how many of its lines roll a range}"""
    path = ROOT / "data/uniques/uniques.jsonl"
    rows = db.rows(path) if path.exists() else []
    return {u["name"].lower(): sum(len(re.findall(r"\(\d[\d.]*—", x)) for x in u["implicit"] + u["explicit"]) for u in rows}


@functools.cache
def base_names() -> frozenset[str]:
    path = ROOT / "data/item-bases/names.md"
    found = re.findall(r"^\| ([^|*]+?)\*? \|", path.read_text(encoding="utf-8"), re.M) if path.exists() else []
    return frozenset(x.lower() for x in found)


def covers(key: str) -> str:
    """'exact', 'any roll' or 'wide': which items a saved price speaks for. In doubt it is the weaker claim."""
    page, slash, _ = key.partition("/")
    if slash and re.fullmatch(r"[a-z-]+", page):  # poe.ninja's and the official exchange's keys
        return "any roll" if page.startswith("unique-") or page == "precursor-tablets" else "exact"
    text = re.sub(r"^sold: ", "", key.lower()).strip()
    if text in uniques() or text.startswith("legacy of ") and "+" not in text and "," not in text:
        return "any roll"
    name = max((u for u in uniques() if text.startswith(u + " ")), key=len, default="")
    if name:  # "Prism of Belief +3 Comet": its one roll is named, so nothing is left to vary
        return "exact" if uniques()[name] == 1 and re.match(r" \+\d+ \S", text[len(name):]) else "wide"
    plain = re.fullmatch(r"(.+?) normal(?: il\d+)?", text)
    return "exact" if plain and (plain[1] in base_names() or plain[1].endswith(" tablet")) else "wide"


class Book:
    """Every price as it was known at one moment."""

    def __init__(self, as_of: datetime | None = None):
        self.as_of = as_of or datetime.now(timezone.utc)
        self.rows: dict[str, dict] = {}
        self.used: dict[str, dict] = {}
        self.seen: dict[str, list[dict]] = {}
        self.left_out: list[tuple[datetime, str, str]] = []  # other leagues' snapshots: (time, folder, leagues)
        self.unnamed: set[str] = set()  # snapshots that don't say which league they are from
        for file, rows in sorted(saved("prices").items()):
            folder = file.parent
            there = (folder / "INDEX.md").exists() or not rows   # else its file vanished, and the rows say when and where they are from
            t = captured(folder) if there else when(rows[0]["taken_at"])
            named = leagues(folder) if there else {rows[0]["league"]} - {None}
            if t > self.as_of:
                continue
            if named - {LEAGUE}:
                self.left_out.append((t, folder.name, ", ".join(sorted(named - {LEAGUE}))))
                continue
            if not named:
                self.unnamed.add(folder.name)
            self._ninja(folder, rows, t)
        mine: dict[tuple, list[str]] = {}
        for r in own_marks():
            mine.setdefault((r["time"], r["key"].lower()), []).append(r["ask"])
        for _, rows in sorted(saved("sales").items()):
            for r in rows:
                t = when(r["time"])
                if t <= self.as_of and r["league"] == LEAGUE:
                    asks, own = r["asks"].split(), []
                    for ask in mine.get((r["time"], r["key"].lower()), []):
                        if ask in asks:
                            asks.remove(ask)
                            own.append(ask)
                    listed = str(int(r["listed"]) - len(own)) if own and r["listed"] else r["listed"]
                    self._keep(r["key"], {**r, "time": t, "asks": asks, "own": own, "listed": listed})

    def _keep(self, key: str, row: dict) -> None:
        self.seen.setdefault(key.lower(), []).append(row)
        old = self.rows.get(key.lower())
        if old is None or row["time"] >= old["time"]:
            self.rows[key.lower()] = {**row, "key": key}

    def _ninja(self, folder: Path, rows: list[dict], t: datetime) -> None:
        best: dict[str, dict] = {}
        for r in rows:
            if not r["divine"]:
                continue
            key = f"{r['page']}/{r['name']}"
            row = {"divine": float(r["divine"]), "time": t, "status": "poe.ninja", "asks": [],
                   "listed": r["listings"], "volume": float(r["volume_divine"] or 0),
                   "source": f"data/prices/{folder.name}", "note": r["base"]}
            # A unique has a row per base and corruption: the plain key is the cheapest.
            if key not in best or row["divine"] < best[key]["divine"]:
                best[key] = row
        for key, row in best.items():
            self._keep(key, row)

    def empty(self) -> str:
        """Why there is no price at all."""
        old = sorted({league for _, _, league in self.left_out})
        return f"no prices saved yet for {LEAGUE}; those of {', '.join(old)} aren't used for it" if old else NONE_YET

    def rate(self, unit: str) -> float:
        return 1.0 if unit == "d" else self.rows[UNITS[unit].lower()]["divine"]

    def rate_at(self, key: str, t: datetime) -> float | None:
        """Divines for one of a currency at the saved moment nearest to t. None when this copy has no price of it."""
        return min(self.series(key), key=lambda o: abs(o[0] - t), default=(None, None))[1]

    def asks(self, row: dict) -> list[float]:
        return sorted(float(x[:-1]) * self.rate(x[-1]) for x in row["asks"])

    def price(self, key: str, rank: int = 2) -> float:
        """Divines. For a trade row, the rank-th cheapest listing (the very cheapest is often bait) or the middle sale."""
        row = self.rows.get(key.lower())
        if row is None:
            if not self.rows:
                raise KeyError(self.empty())
            raise KeyError(f"no price for {key!r} at or before {self.as_of:%Y-%m-%dT%H:%MZ}")
        self.used[key] = row
        if "divine" in row:
            return row["divine"]
        asks = self.asks(row)
        if not asks:
            raise KeyError(f"{key!r}: nothing was listed at {row['time']:%Y-%m-%dT%H:%MZ}")
        if row["status"] == "sold":
            return asks[len(asks) // 2]
        return asks[min(rank, len(asks)) - 1]

    def for_sale(self, key: str) -> int | None:
        """How many copies were listed at the newest look. That is supply: it says nothing about how many sell."""
        row = self.rows.get(key.lower())
        return int(row["listed"]) if row and row["listed"] else None

    def volume(self, keys: list[str]) -> float | None:
        """Divines' worth traded of the least traded of these, for those poe.ninja counts trades of."""
        return min((v for k in keys if (v := self.rows.get(k.lower(), {}).get("volume"))), default=None)

    def _value(self, row: dict) -> float | None:
        """Divines at the time of the row, so an old chaos price uses that day's chaos rate."""
        if "divine" in row:
            return row["divine"]
        rates = {"d": 1.0}
        for unit in {x[-1] for x in row["asks"]} - {"d"}:
            rates[unit] = self.rate_at(UNITS[unit], row["time"])
        if None in rates.values():
            return None
        asks = sorted(float(x[:-1]) * rates[x[-1]] for x in row["asks"])
        if not asks:
            return None
        return asks[len(asks) // 2] if row["status"] == "sold" else asks[min(2, len(asks)) - 1]

    def series(self, key: str) -> list[tuple[datetime, float, bool]]:
        """(time, divines, backfilled), oldest first."""
        real = [(r["time"], v, False) for r in self.seen.get(key.lower(), []) if (v := self._value(r)) is not None]
        first = min((t for t, _, _ in real), default=self.as_of)
        return sorted([o for o in backfill().get(key.lower(), []) if o[0].date() < first.date()] + real)

    def busy(self, key: str) -> bool:
        """Whether enough of it is traded, or listed where trades aren't counted, for a jump in price to mean something."""
        row = self.rows[key.lower()]
        sold = re.search(r"(\d+) sold$", row.get("note") or "") if row["status"] == "sold" else None  # the official exchange
        if sold:
            return int(sold[1]) >= BUSY["copies traded"]
        if row.get("volume"):
            return row["volume"] >= BUSY["divines traded"] or row["volume"] >= BUSY["copies traded"] * row["divine"]
        return int(row["listed"] or 0) >= BUSY["copies listed"]

    def usual(self, key: str) -> dict | None:
        """The recent average before the newest price, and how far the newest is from it."""
        s = self.series(key)
        if len(s) < 2:
            return None
        now, before = s[-1], [o for o in s[:-1] if s[-1][0] - o[0] <= WINDOW]
        if not before:
            return None
        w = [0.5 ** ((now[0] - t) / HALF_LIFE) for t, _, _ in before]
        mean = sum(x * v for x, (_, v, _) in zip(w, before)) / sum(w)
        return {"newest": now[1], "average": mean, "n": len(before), "backfilled": sum(b for _, _, b in before),
                "gap": (gap := now[1] / mean - 1 if mean else 0.0), "thin": (thin := not self.busy(key)),
                "unusual": abs(gap) >= UNUSUAL and not thin}

    def unusual(self) -> list[str]:
        """A line for every used price that is far from its recent average, and one for those too thinly traded to say."""
        out, thin = [], []
        for key in self.used:
            u = self.usual(key)
            if u and u["thin"] and abs(u["gap"]) >= UNUSUAL:
                thin.append(f"{key} {u['gap']:+.0%}")
            elif u and u["unusual"]:
                out.append(f"unusual: {key} is {u['gap']:+.0%} against its recent average ({u['newest']:.3g} now, "
                           f"{u['average']:.3g} over {u['n']} earlier, {u['backfilled']} backfilled)")
        return out + ([f"thin market, so a jump means little: {', '.join(thin)}"] if thin else [])

    def ref(self, x) -> float:
        """A price in a craft file: {"price": key, "rank": 2, "factor": 1.0}."""
        return self.price(x["price"], x.get("rank", 2)) * x.get("factor", 1.0)

    def stamp(self) -> str:
        """One line for a tool's output: when the used prices were taken, and a warning if too old."""
        if not self.used:
            return "no prices used"
        times = [r["time"] for r in self.used.values()]
        line = f"prices from {min(times):%Y-%m-%d %H:%M} to {max(times):%Y-%m-%d %H:%M} UTC, oldest {age(min(times), self.as_of)}"
        gap = self.as_of - min(times)
        if gap > STALE:
            line += "\nWARNING: too old to act on. Refresh first (data/prices/README.md)"
        elif gap > OLD:
            line += "\nWARNING: getting old. Refresh before quoting (data/prices/README.md)"
        return "\n".join([line, *self.unusual()])


_BACKFILL: dict[str, list] = {}


def backfill() -> dict[str, list]:
    """{key: [(time, divines, True)]} from data/prices/backfill, the newest file winning a shared day."""
    if not _BACKFILL:
        days: dict[tuple, tuple] = {}
        for _, rows in sorted(saved("old-prices").items()):
            for r in rows:
                if r["league"] == LEAGUE:
                    days[r["key"].lower(), r["time"]] = (when(r["time"]), float(r["divine"]), True)
        for (key, _), o in days.items():
            _BACKFILL.setdefault(key, []).append(o)
        _BACKFILL.setdefault("", [])
    return _BACKFILL


def age(t: datetime, now: datetime) -> str:
    hours = (now - t).total_seconds() / 3600
    return f"{hours:.0f} h old" if hours < 48 else f"{hours / 24:.0f} days old"


def money(text: str) -> float:
    """Divines from "1443", or from a share of a mirror at its newest saved price: "half a mirror", "0.5 mirror", "2 mirrors". For --budget."""
    m = re.fullmatch(r"\s*(half a|a|[\d.]+)?\s*mirrors?\s*", text, re.I)
    if not m:
        return float(text)
    try:
        said = (m[1] or "a").lower()
        return float(round(({"half a": 0.5, "a": 1.0}.get(said) or float(said)) * Book().price("currency/mirror of kalandra")))
    except KeyError as e:
        raise argparse.ArgumentTypeError(f"{e.args[0]}; give the budget in divines") from e


def crafting(book: Book) -> list[tuple[str, str]]:
    """(page, name) of every crafting material and omen the book has a price of."""
    import craft_rules
    names = {n for t in ("craft_material", "craft_omen") for n, in craft_rules.tables().execute(f"select name from {t}")}
    return [(page, name) for page, _, name in (r["key"].partition("/") for r in book.rows.values()) if name in names]


def some(a) -> Book:
    """The book the command asks for, or the reason why it has no price at all."""
    book = Book(when(a.as_of, end=True) if a.as_of else None)
    return book if book.rows or a.as_of else sys.exit(book.empty())


def cmd_show(a) -> None:
    book = some(a)
    hits = [r for k, r in sorted(book.rows.items()) if a.text.lower() in k]
    for r in hits[:a.limit]:
        value = r.get("divine") if "divine" in r else (book.price(r["key"]) if r["asks"] else None)
        extra = f"  asks {' '.join(r['asks'])}" if r["asks"] else ""
        extra += f"  left out as your own: {' '.join(r['own'])}" if r.get("own") else ""
        print(f"{'none' if value is None else f'{value:.4g}':>9} div  {r['key']}  [{covers(r['key'])}, {r['status']}, {r['listed'] or '?'} listed, "
              f"{r['time']:%Y-%m-%d %H:%M}, {age(r['time'], book.as_of)}, {r['source']}]{extra}")
    print(f"{len(hits)} match" + ("" if len(hits) == 1 else "es") + (f", first {a.limit} shown" if len(hits) > a.limit else ""))


def cmd_add(a) -> None:
    rows = trade_rows(Path(a.file))
    bad = [f"row {i}: {p}" for i, r in enumerate(rows, 1) for p in problems(r)]
    seen = {(r["time"], r["key"].lower()) for rs in saved("sales").values() for r in rs}
    for i, r in enumerate(rows, 1):
        if not bad and (r["time"], r["key"].lower()) in seen:
            bad.append(f"row {i}: {r['key']!r} at {r['time']} is already saved; rows are never changed, add a newer one")
        seen.add((r["time"], (r["key"] or "").lower()))
    if bad:
        sys.exit("\n".join(bad))
    days: dict[str, list[dict]] = {}
    for r in rows:
        days.setdefault(r["time"][:10], []).append(r)
    for day, new in days.items():
        path = paths.adding(PRICES / day / "trade.tsv")
        if not a.dry_run:
            path.parent.mkdir(parents=True, exist_ok=True)
            fresh = not path.exists()
            with path.open("a", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, COLUMNS, delimiter="\t", lineterminator="\n")
                if fresh:
                    w.writeheader()
                w.writerows(new)
        print(f"{'would add' if a.dry_run else 'added'} {len(new)} rows to {paths.shown(path)}")


def cmd_own(a) -> None:
    row = {"time": a.time or "", "key": a.key or "", "ask": a.ask or "", "id": a.id or "", "note": a.note or ""}
    before = len(own_problems())
    path = paths.adding(PRICES / "own.tsv")
    old = path.read_bytes() if path.exists() else None
    with path.open("a", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, OWN, delimiter="\t", lineterminator="\n")
        if old is None:
            w.writeheader()
        w.writerow(row)
    bad = own_problems()
    if len(bad) > before:  # not saved after all
        path.unlink() if old is None else path.write_bytes(old)
        sys.exit(bad[-1])
    print(f"marked as your own in {paths.shown(path)}: {row['id'] or row['ask'] + ' in ' + row['key']}")


def cmd_diff(a) -> None:
    old, new = Book(when(a.before, end=True)), Book(when(a.after, end=True))
    print(f"{old.as_of:%Y-%m-%d %H:%M} against {new.as_of:%Y-%m-%d %H:%M} UTC")
    wanted = {f'{page}/{name}'.lower() for page, name in crafting(new)}
    moved = []
    for key in old.rows.keys() & new.rows.keys():
        o, n = old.rows[key], new.rows[key]
        if o["time"] == n["time"] or not (("divine" in o or o["asks"]) and ("divine" in n or n["asks"])):
            continue
        p, q = old.price(o["key"]), new.price(n["key"])
        change = 100 * (q / p - 1) if p else 0
        if abs(change) >= a.min and (key in wanted or n.get("volume", 0) >= 1000 or n["asks"] or key in ("currency/chaos orb", "currency/exalted orb")):
            moved.append((key not in wanted, -abs(change), n["key"], p, q, change))
    print(f"\nmoved {a.min:g}% or more (* = a crafting material; others trade 1,000+ div or come from the trade site)")
    for free, _, key, p, q, change in sorted(moved)[:a.limit]:
        print(f"{' ' if free else '*'} {change:+6.0f}%  {p:.4g} to {q:.4g}  {key}")
    if len(moved) > a.limit:
        print(f"  and {len(moved) - a.limit} more (--limit)")


def cmd_history(a) -> None:
    book = some(a)
    keys = [k for k in book.rows if a.text.lower() in k]
    keys = [k for k in keys if k == a.text.lower() or k.split("/")[-1] == a.text.lower()] or keys
    if len(keys) != 1:
        sys.exit(f"{len(keys)} items match {a.text!r}" + (": " + "; ".join(sorted(book.rows[k]["key"] for k in keys)[:15]) if keys else ""))
    key, s = keys[0], book.series(keys[0])
    print(f"{book.rows[key]['key']} ({LEAGUE}), in divines, {covers(book.rows[key]['key'])}")
    for t, v, filled in s:
        if book.as_of - t <= timedelta(days=a.days):
            print(f"  {t:%Y-%m-%d %H:%M}  {v:10.4g}{'  backfilled day average' if filled else ''}")
    u = book.usual(key)
    if not u:
        print("only one price so far: no average")
        return
    past = [o for o in s if s[-1][0] - o[0] >= timedelta(days=2.5)]
    print(f"use {u['newest']:.4g} (newest, {age(s[-1][0], book.as_of)}). Recent average {u['average']:.4g} from {u['n']} earlier prices, "
          f"{u['backfilled']} backfilled; newest is {u['gap']:+.0%} against it"
          f"{', UNUSUAL' if u['unusual'] else ', thin market' if u['thin'] else ''}")
    if past:
        print(f"trend: {s[-1][1] / past[-1][1] - 1:+.0%} since {past[-1][0]:%d %B}")


def cmd_age(a) -> None:
    book = some(a)
    for page, name in crafting(book):
        book.price(f'{page}/{name}')
    for key, r in sorted(book.used.items(), key=lambda x: x[1]["time"]):
        gap = book.as_of - r["time"]
        flag = "TOO OLD" if gap > STALE else "old" if gap > OLD else "ok"
        print(f"{flag:8}{age(r['time'], book.as_of):>12}  {key}")
    print(book.stamp())


def cmd_moves(_) -> None:
    snaps, rows = [(captured(p), p) for p in snapshots()], {file.parent: r for file, r in saved("prices").items()}
    print(f"{'from':17}{'to':17}{'hours':>6}  {'what':28}{'items':>6}{'half moved':>12}{'1 in 10 moved':>15}")
    for i, (t0, p0) in enumerate(snaps):
        for t1, p1 in snaps[i + 1:]:
            books = []
            for t, p in ((t0, p0), (t1, p1)):
                b = Book.__new__(Book)
                b.as_of, b.rows, b.used, b.seen = t, {}, {}, {}
                b._ninja(p, rows.get(p, []), t)
                books.append(b)
            for label, ok in (("traded 100+ div", lambda r: r["volume"] >= 100),
                              ("uniques, 20+ listed", lambda r: int(r["listed"] or 0) >= 20 and r["divine"] >= 0.5)):
                m = sorted(abs(books[1].rows[k]["divine"] / r["divine"] - 1) for k, r in books[0].rows.items()
                           if k in books[1].rows and ok(r))
                if m:
                    print(f"{t0:%Y-%m-%d %H:%M} {t1:%Y-%m-%d %H:%M} {(t1 - t0).total_seconds() / 3600:5.0f}  {label:28}{len(m):6}"
                          f"{m[len(m) // 2]:12.0%}{m[len(m) * 9 // 10]:15.0%}")
    print(f"limits in this tool: old after {OLD.total_seconds() / 3600:.0f} h, too old after {STALE.total_seconds() / 3600:.0f} h")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show"); p.set_defaults(f=cmd_show)
    p.add_argument("text"); p.add_argument("--as-of"); p.add_argument("--limit", type=int, default=40)
    p = sub.add_parser("add"); p.set_defaults(f=cmd_add)
    p.add_argument("file"); p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("own"); p.set_defaults(f=cmd_own)
    p.add_argument("key", nargs="?"); p.add_argument("--time"); p.add_argument("--ask"); p.add_argument("--id"); p.add_argument("--note")
    p = sub.add_parser("diff"); p.set_defaults(f=cmd_diff)
    p.add_argument("before"); p.add_argument("after")
    p.add_argument("--min", type=float, default=10); p.add_argument("--limit", type=int, default=40)
    p = sub.add_parser("history"); p.set_defaults(f=cmd_history)
    p.add_argument("text"); p.add_argument("--as-of"); p.add_argument("--days", type=float, default=10)
    p = sub.add_parser("age"); p.set_defaults(f=cmd_age); p.add_argument("--as-of")
    sub.add_parser("moves").set_defaults(f=cmd_moves)
    a = ap.parse_args()
    if a.cmd != "add" and not any(PRICES.glob("*/*.tsv")):
        sys.exit(NONE_YET)
    a.f(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
