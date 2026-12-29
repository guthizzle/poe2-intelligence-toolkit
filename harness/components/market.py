"""Saved prices: what one thing costs, how that moved, and what a rare is worth.

Every named price comes from tools/prices.py (Book) and every rare valuation from tools/listings.py, whose own words are
passed on, so the numbers here and on their command lines can't drift apart. Two things are added: a poe.ninja snapshot
from another league is left out, and the other bases a unique is priced on are shown, not only the cheapest.
"""
from __future__ import annotations

import csv
import io
import math
import difflib
import re
import tempfile
from argparse import Namespace
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path

from harness.core import Answer, Problem, Tool, next_call, rel, source, utc, warn, words

NAME = "get_market_history"
MAX_DAYS, MAX_LIMIT = 60, 100
WIDE = 12000          # characters, for a call that asks for many points or a long comparison
LISTING_HOURS = 168   # the default --max-age of listings.py value
NO_PRICE = "That isn't zero, and no proof that it can't be bought."


def number(x: float) -> float:
    return float(f"{x:.6g}")


def named_in(path: Path, pattern: str) -> list[str]:
    try:
        return re.findall(pattern, path.read_text(encoding="utf-8"), re.M)
    except FileNotFoundError:
        return []


def version() -> str | None:
    """Trade rows, listings and daily averages share the version in the price folder's README."""
    import prices
    return next(iter(named_in(prices.PRICES / "README.md", r"^game_version: *(\S+)")), None)


# --- the book ------------------------------------------------------------------
def league_warnings(book, since: datetime | None = None) -> list[dict]:
    """since: only snapshots newer than this price, which would otherwise have replaced it."""
    import prices
    return [warn("partial_data", f"The snapshot {name} ({utc(t)}) is from {league}, not {prices.LEAGUE}, so it was left out.")
            for t, name, league in book.left_out if since is None or t > since]


def moment(text: str) -> datetime | None:
    """as_of in UTC; None when it means now, as today's date does."""
    import prices
    now = datetime.now(timezone.utc)
    try:
        start, end = prices.when(text), prices.when(text, end=True)
    except SystemExit:
        raise Problem("invalid", "as_of must be a UTC day or time, like 2026-12-22 or 2026-12-22T14:40.") from None
    if start > now:
        raise Problem("invalid", f"as_of is in the future; it is {utc(now)} now.")
    return end if end < now else None


# --- finding the item ----------------------------------------------------------
def shown_name(row: dict) -> str:
    """The name without poe.ninja's page. A trade search's key is its name."""
    return row["key"].split("/", 1)[-1] if "divine" in row else row["key"]


def find_key(book, item: str) -> tuple[str | None, bool]:
    """(key, whether the name is exact). Exact key, then exact name, then the one name that contains the words."""
    if item.lower() in book.rows:
        return item.lower(), True
    want = words(item)
    if not want:
        return None, False
    names = {k: words(shown_name(r)) for k, r in book.rows.items()}
    exact = [k for k, n in names.items() if n == want]
    hits = exact or [k for k, n in names.items() if " ".join(want) in " ".join(n)] or [k for k, n in names.items() if set(want) <= set(n)]
    if len(hits) > 1:
        hits.sort(key=lambda k: ("divine" not in book.rows[k], len(k), k))  # things before trade searches
        raise Problem("ambiguous", f"{len(hits)} saved prices match {item[:80]!r}. Give one key or a longer name.",
                      choices=[book.rows[k]["key"] for k in hits], all_choices=len(hits) <= 25)
    return (hits[0] if hits else None), bool(exact)


def find_base(item: str) -> str | None:
    import listings
    want = words(item)
    return next((b for b in listings.bases() if words(b) == want), None) if want else None


# --- prices --------------------------------------------------------------------
def freshness(t: datetime, at: datetime, historical: bool) -> str:
    import prices
    return "historical" if historical else "too-old" if at - t > prices.STALE else "old" if at - t > prices.OLD else "fresh"


def price(book, row: dict, historical: bool) -> dict:
    """One saved price, as `prices.py show` gives it: a trade search counts as its 2nd cheapest ask at the newest rates."""
    import prices
    out = {"key": row["key"], "covers": prices.covers(row["key"]), "divine": number(book.price(row["key"])) if "divine" in row or row["asks"] else None,
           "status": row["status"], "at": utc(row["time"]), "age_h": round((book.as_of - row["time"]).total_seconds() / 3600, 1),
           "listed": int(row["listed"]) if row["listed"] else None, "freshness": freshness(row["time"], book.as_of, historical)}
    if row["asks"]:
        out["asks"] = row["asks"][:10]
    if row.get("own"):
        out["left_out_as_own"] = row["own"]
    if "divine" not in row and row["note"]:
        out["note"] = row["note"]
    return out


def age_warnings(t: datetime, book, historical: bool) -> list[dict]:
    import prices
    if historical:
        return [warn("historical", f"Historical: what was known at {utc(book.as_of)}, taken {utc(t)}. Not today's price.")]
    state = freshness(t, book.as_of, False)
    if state == "fresh":
        return []
    limit = prices.STALE if state == "too-old" else prices.OLD
    return [warn("price_too_old" if state == "too-old" else "price_old",
                 f"Taken {utc(t)}, over {limit.total_seconds() / 3600:.0f} hours ago: say when it was taken"
                 + (" and don't act on it." if state == "too-old" else "."))]


def price_source(row: dict) -> dict:
    import prices
    if "divine" in row:
        folder = prices.PRICES / Path(row["source"]).name
        made = named_in(folder / "INDEX.md", r"^game_version: *(\S+)")
        return source(f"D-prices/{folder.name}", "price", rel(folder / "prices.tsv"), made[0] if made else None, "observed", at=utc(row["time"]))
    return source(row["source"], "price", rel(prices.PRICES / f"{row['time']:%Y-%m-%d}" / "trade.tsv"), version(),
                  "unverified" if row["status"] == "estimate" else "observed", at=utc(row["time"]))


def sources_of(rows: list[dict]) -> list[dict]:
    """One entry per saved source and confidence, at its newest row."""
    out = {}
    for s in sorted(map(price_source, rows), key=lambda s: s["at"]):
        out[s["ref"], s["path"], s["confidence"]] = s
    return list(out.values())[::-1]


def versions(row: dict) -> list[dict]:
    """Every base or variant poe.ninja prices under this name. Book keeps the cheapest and drops the rest."""
    import prices
    page, name = row["key"].split("/", 1)
    with (prices.PRICES / Path(row["source"]).name / "prices.tsv").open(encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)
                if (r["page"], r["name"]) == (page, name) and r["divine"]]
    return [{"base": r["base"], **({"variant": r["variant"]} if r["variant"] else {}), **({"corrupted": True} if r["corrupted"] else {}),
             "divine": float(r["divine"]), "listed": int(r["listings"]) if r["listings"] else None}
            for r in sorted(rows, key=lambda r: float(r["divine"]))]


def searches(book, name: str, but: str = "") -> list[dict]:
    """Rows of saved trade searches whose words name this item, newest first."""
    text = " ".join(words(name))
    return sorted((r for k, r in book.rows.items() if "divine" not in r and k != but and text in " ".join(words(r["key"]))),
                  key=lambda r: r["time"], reverse=True)


# --- a named thing ---------------------------------------------------------------
def named(book, key: str, exact: bool, item: str, days: int, limit: int, as_of: str | None) -> Answer:
    import prices
    row, history = book.rows[key], as_of is not None
    latest = price(book, row, history)
    warnings = league_warnings(book, row["time"]) + age_warnings(row["time"], book, history)
    if not exact:
        warnings.append(warn("partial_data", f"No price is saved under exactly {item[:80]!r}; this is the only saved name with those words."))
    if "divine" in row and Path(row["source"]).name in book.unnamed:
        warnings.append(warn("partial_data", "This snapshot doesn't say which league it is from."))
    if latest["divine"] is None:
        warnings.append(warn("partial_data", "That search found nothing for sale at that time, so there is no price."))
    if row["status"] == "estimate":
        warnings.append(warn("partial_data", f"An estimate, not a price anyone asked: {row['note']}"))

    kinds = versions(row) if "divine" in row else []
    unique = key.startswith("unique-")
    if unique:
        base = f" ({kinds[0]['base']})" if len(kinds) > 1 and kinds[0]["base"] else ""
        warnings.append(warn("any_roll_price", f"{latest['divine']:.4g} div is the cheapest copy of any roll{base}. Never quote it for a copy with particular rolls."))
    if len(kinds) > 1:
        warnings.append(warn("partial_data", f"{len(kinds)} versions are priced under this name; latest and points are the cheapest. "
                                             "See variants, and say which one you mean."))
    if len({r["note"] for r in book.seen[key] if "divine" in r}) > 1:
        warnings.append(warn("partial_data", "The cheapest base changed between snapshots, so part of the movement is a different item."))

    series, usual = book.series(key), book.usual(key) if latest["divine"] is not None else None
    points = [o for o in series if (book.as_of - o[0]).total_seconds() <= days * 86400][-limit:]
    if usual:
        warnings.append(warn("averages_are_context"))
        if usual["thin"]:
            warnings.append(warn("thin_market"))
        elif usual["unusual"]:
            warnings.append(warn("price_unusual", f"The newest price is {usual['gap']:+.0%} against its recent average."))

    rows = searches(book, shown_name(row), key)
    data = {"mode": "named", "item": shown_name(row), "as_of": utc(book.as_of) if history else None, "league": prices.LEAGUE,
            "unit": "divine", "latest": latest,
            "recent": usual and {"average": number(usual["average"]), "from_prices": usual["n"], "backfilled": usual["backfilled"],
                                 "latest_vs_average_pct": round(100 * usual["gap"], 1), "unusual": usual["unusual"], "thin_market": usual["thin"]},
            "points": [{"at": utc(t), "divine": number(v), **({"backfilled": True} if filled else {})} for t, v, filled in points],
            "points_total": len(series), "variants": kinds if len(kinds) > 1 else [],
            "searches": [price(book, r, history) for r in rows[:5]]}
    sources = sources_of([row, *rows[:5], *(r for r in book.seen[key] if r["time"] in {t for t, _, _ in points})])
    if usual and usual["backfilled"] or any(filled for *_, filled in points):
        sources.append(source("D-prices", "price", rel(prices.PRICES / "backfill"), version(), "observed"))

    left, more = [], None
    if len(series) > len(points):
        left.append(f"{len(series) - len(points)} older prices")
        age = math.ceil((book.as_of - series[0][0]).total_seconds() / 86400)
        wider = {"days": min(MAX_DAYS, max(days, age)), "limit": min(MAX_LIMIT, max(limit, len(series)))}
        if wider != {"days": days, "limit": limit}:
            more = next_call(NAME, item=row["key"], as_of=as_of, **wider)
    if len(rows) > 5:
        left.append(f"{len(rows) - 5} more saved searches naming it")
    return Answer(data, sources, warnings, more={"reason": ", ".join(left), "next": more} if left else None, budget=WIDE)


# --- a rare ----------------------------------------------------------------------
def said(command, **args) -> str:
    """What a listings.py command prints."""
    out = io.StringIO()
    with redirect_stdout(out):
        command(Namespace(**args))
    return out.getvalue().strip()


def read_item(text: str) -> dict:
    """The copied item, or Problem for a text listings.py would exit on."""
    import listings
    text = text.lstrip("\ufeff")
    rarity = re.search(r"^Rarity: *(\w+)[^\S\n]*\r?\n(.+)", text, re.M)
    if rarity and rarity[1] == "Unique":
        raise Problem("invalid", "This is a unique, and saved prices don't tell its rolls apart. Look it up by name.",
                      retry=next_call(NAME, item=rarity[2].strip()[:80]))
    try:
        item, _ = listings.read_item(text)
    except SystemExit:
        raise Problem("invalid", "item_text names no known base. Copy the whole item in game with Ctrl+C.") from None
    if not listings.rolls(item["mods"]):
        raise Problem("invalid", f"item_text shows no mods on this {item['base']}, so there is nothing to compare. "
                                 "An unidentified or normal item can't be valued.")
    return item


def valuation(report: str) -> dict | None:
    """The result line of `listings.py value`; None at NO VALUATION. The strong matches' summary comes first."""
    if guess := re.search(r"^ESTIMATE ([\d.]+) div, confidence (\w+)", report, re.M):
        near = re.findall(r"^ +([\d.]+) div  [\d.]+ apart  ", report, re.M)
        return {"estimate": float(guess[1]), "confidence": guess[2].lower(), "strong_matches": 0, "nearest": len(near),
                "asks": [min(map(float, near)), max(map(float, near))]}
    got = re.search(r"^MEDIAN ASK ([\d.]+) div, confidence (\w+)$", report, re.M)
    if not got:
        return None
    n, low, high = re.search(r"^(\d+) listings, asks ([\d.]+) to ([\d.]+) div", report, re.M).groups()
    seen = re.search(r"^strong matches seen (\S+ \S+) to (\S+ \S+) UTC", report, re.M)
    return {"median_ask": float(got[1]), "confidence": got[2].lower(), "strong_matches": int(n), "asks": [float(low), float(high)],
            "seen": [x.replace(" ", "T") + "Z" for x in seen.groups()]}


def listing_sources(report: str) -> list[dict]:
    """The saved listings of every base the report shows."""
    import listings
    import prices
    out = {}
    for r in sorted(listings.saved_rows(), key=lambda r: r["time"]):
        if r["base"] and r["base"] in report and r["league"] == prices.LEAGUE:
            path = rel(prices.PRICES / r["time"][:10] / "listings.tsv")
            out[r["source"], path] = source(r["source"], "price", path, version(), "observed", at=r["time"])
    return list(out.values())[::-1]


def rare(book, base: str, mods: list[str], item_text: str | None, limit: int, as_of: str | None) -> Answer:
    """mods is empty when only the base is known. listings.py has no 'as of', so a past moment gets searches only."""
    import listings
    import prices
    history = as_of is not None
    have = not history and any(i["base"] == base for i in listings.history())
    report = worth = moved = None
    warnings = league_warnings(book)
    if history:
        why = "Saved listings can't be valued as of a past moment, so only the searches known then are given. Use what is given to make your own estimate and say that it is yours."
    elif not (mods or item_text):
        why = "Without its mods a rare can't be valued: give mods or item_text. get_item_value estimates one from its item text; otherwise make your own estimate and say that it is yours."
        if have:
            report = said(listings.cmd_find, text=base, mod=[], stat=[], sanctified=None, max_age=LISTING_HOURS, show=8)
    else:
        args = {"base": base, "mod": mods, "must": [], "max_age": LISTING_HOURS, "show": 8, "spec": None}
        if item_text:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "item.txt"
                path.write_text(item_text, encoding="utf-8")
                report = said(listings.cmd_value, item=str(path), **args)
        else:
            report = said(listings.cmd_value, item=None, **args)
        worth = valuation(report)
        why = "Too few true matches for a price from them alone: get_item_value reasons one out from every factor. " + " ".join(re.findall(r"^  - (.+)$", report, re.M)) + "."
    if have:
        moved = said(listings.cmd_trends, text=base, mod=[], show=5)
    if worth is None:
        warnings.append(warn("no_valuation", why))
    else:
        if "seen" in worth:
            warnings += age_warnings(prices.when(worth["seen"][1]), book, False)

    rows = searches(book, base)
    sources = (listing_sources(report) if report else []) + sources_of(rows[:limit])
    if not sources:
        raise Problem("not_found", f"No saved listing or trade search for {base}{f' at or before {utc(book.as_of)}' if history else ''}. "
                                   f"{NO_PRICE} A new trade search needs the owner to ask for one.", warnings=warnings)
    if rows and worth is None:
        warnings += age_warnings(rows[0]["time"], book, history)
    more = None
    if len(rows) > limit:
        wider = min(MAX_LIMIT, len(rows))
        again = {"item_text": item_text} if item_text else {"item": base, "mods": mods or None}
        more = {"reason": f"{len(rows) - limit} more saved searches", "next": next_call(NAME, **again, as_of=as_of, limit=wider) if wider > limit else None}
    data = {"mode": "rare", "item": base, "as_of": utc(book.as_of) if history else None, "league": prices.LEAGUE, "unit": "divine",
            "valuation": worth, "report": report, "movement": moved, "searches": [price(book, r, history) for r in rows[:limit]]}
    return Answer(data, sources, warnings, more=more, cut="searches", budget=WIDE)


# --- the tool --------------------------------------------------------------------
def get_market_history(days: int, limit: int, item: str | None = None, mods: list[str] | None = None,
                       item_text: str | None = None, as_of: str | None = None) -> Answer:
    import listings
    import prices
    if not item and not item_text:
        raise Problem("invalid", "Give item, or item_text for a rare.")
    at = moment(as_of) if as_of else None
    as_of = as_of if at else None
    book = prices.Book(at)
    if item_text:
        return rare(book, read_item(item_text)["base"], [], item_text, limit, as_of)

    base = find_base(item)
    if mods:
        mods = [" / ".join(x.strip() for x in m.splitlines() if x.strip()) for m in mods]  # a mod of two lines, as listings.py writes it
        if not base:
            raise Problem("invalid", f"mods are for a rare, and {item[:80]!r} is not a base type. Rolled uniques can't be valued from saved prices.",
                          retry=next_call(NAME, item=item[:200]))
        if not listings.rolls(mods):
            raise Problem("invalid", "None of these mods can be compared: runes, implicits and enchants don't count.")
        return rare(book, base, mods, None, limit, as_of)

    known = {" ".join(words(shown_name(r))) for r in book.rows.values()}
    if base and " ".join(words(item)) not in known:
        return rare(book, base, [], None, limit, as_of)
    key, exact = find_key(book, item)
    if key:
        return named(book, key, exact, item, days, limit, as_of)
    if at:
        whole = prices.Book(None)
        key, _ = find_key(whole, item)
        if key:
            series = whole.series(key)
            taken = min(r["time"] for r in whole.seen[key])
            averages = f", with daily averages from {utc(series[0][0])}" if series and series[0][2] else ""
            raise Problem("not_found", f"No price of {whole.rows[key]['key']} was saved at or before {utc(at)}. The first is from {utc(taken)}{averages}.",
                          retry=next_call(NAME, item=whole.rows[key]["key"], days=MAX_DAYS))
    near = difflib.get_close_matches(" ".join(words(item))[:60], known, 4, 0.8)
    raise Problem("not_found", f"No saved price for {item[:80]!r}. {NO_PRICE}", warnings=league_warnings(book),
                  choices=[next(shown_name(r) for r in book.rows.values() if " ".join(words(shown_name(r))) == n) for n in near])


TOOLS = [Tool(
    NAME,
    "What something costs now and has cost: every dated price saved for one item, its recent average and whether today is unusual. "
    "Works for currency, omens, essences, runes, gems, uniques and saved trade searches. For a rare, give its base and mods to get a "
    "valuation from its true matches, or a note that too few match; get_item_value goes further and prices any copied rare. Reads saved prices only and never searches the trade site.",
    {"type": "object", "additionalProperties": False, "required": [], "properties": {
        "item": {"type": "string", "description": "Item name, price key such as \"currency/Fracturing Orb\", or a rare's base type."},
        "mods": {"type": "array", "items": {"type": "string"},
                 "description": "For a rare: its mods with their rolls, such as \"+90 to maximum Energy Shield\"."},
        "item_text": {"type": "string", "description": "For a rare: the text the game copies with Ctrl+C. Replaces item and mods."},
        "days": {"type": "integer", "description": "How far back a named item's prices go.", "default": 10, "minimum": 1, "maximum": MAX_DAYS},
        "as_of": {"type": "string", "description": "UTC day or time, to see prices as they were known then: 2026-12-22 or 2026-12-22T14:40."},
        "limit": {"type": "integer", "description": "Price points (newest kept) or, for a rare, saved searches to return.", "default": 10,
                  "minimum": 1, "maximum": MAX_LIMIT}}},
    get_market_history,
    ({"item": "Fracturing Orb", "limit": 5}, {"item": "Mageblood"}, {"item": "Ancestral Tiara", "mods": ["+90 to maximum Energy Shield"]}),
)]
