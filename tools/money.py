#!/usr/bin/env python3
"""The Money tab of the owner's app: how far a Mirror of Kalandra is, sales per day, what sells fast and when.

  python tools/money.py            works everything out and writes sales/money.json in the private folder, which the tab reads
  python tools/money.py --offline  the same with the mirror prices saved so far
  python tools/money.py sells [Amulets]    how many hours it took until a quarter, half and three quarters of a kind had sold, those still up counted

Every sale says whose it is (tools/accounts.py): the tab shows main, the crafting alt or both. What sells fast, when, and how far off our prices
are is learned from both together, as buyers can't tell the accounts apart. "on_sale" is main's: only its listings are read so far.

`tools/my_listings.py check` runs it by itself after every read of the owner's listings. What the tab adds is what only its owner knows:
the divines in their stash, typed there (projects/money-report/README.md).

Where it comes from: every sale the sales page gave (tools/browsed.py, tools/sold.py, sales/history.visits.jsonl); the searches for the
owner's own listings, from the clone of the shared repository beside this checkout, kept in sales/own-looks.json; and the official
exchange feed for the mirror. Sales are what buyers paid, before the cost of crafting. An item listed and sold between two searches
isn't in "what sells fast", so items really sell a little faster than it says. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import accounts
import browsed
import exchange_feed as feed
import paths
import prices
import sold

MIRROR, HOUR = "Mirror of Kalandra", 3600
FIRST, STEP = 10 * 24, 6      # hours of mirror prices to fetch the first time, one in STEP
KEEP = 60 * 24 * HOUR         # seconds a mirror price is kept
DAYS = 14                     # listings newer than this count for "what sells fast"
BLOCK = 4                     # hours in one row of the time of day
SURE = 15.09                  # chi-square of six rows that chance alone passes once in a hundred
FEWEST = 5                    # listings of a kind before it is shown
CALLED = {"Staff": "Caster staves", "Warstaff": "Quarterstaves", "TowerAugmentation": "Tablets"}  # the game's own names say "Staves" and "Tablet"


def folder() -> Path:
    return sold.folder()


def stamp(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def rows(path: Path) -> list[dict]:
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()] if path.exists() else []


def sales(book: prices.Book) -> list[dict]:
    """Every saved sale once, of any kind of item, oldest first: id, at, div at that day's rate, account."""
    out: dict[tuple, dict] = {}
    for x in sold.every(visits=True):
        if x.get("league", prices.LEAGUE) == prices.LEAGUE:
            out[x["item_id"], x["time"][:16]] = {"id": x["item_id"], "time": x["time"][:16] + "Z", "account": x["account"], "price": f"{x['price']['amount']:g} {x['price']['currency']}"}
    for x in (r for f in sorted(folder().glob("sold.*jsonl")) for r in rows(f) if r["id"]):  # rares that only a visit read
        out.setdefault((x["id"], x["time"][:16]), x)
    done = [{"id": x["id"], "at": (at := prices.when(x["time"])), "div": sold.in_divines(x["price"], at, book), "account": accounts.of(x)} for x in out.values()]
    return sorted((x for x in done if x["div"] is not None), key=lambda x: x["at"])


def looks() -> dict[str, dict]:
    """{listing id: base, first time listed, last time seen} of the owner's own listings, from every search for them."""
    file = folder() / "own-looks.json"
    out = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    for clone in browsed.clones_near():
        for f in sorted((clone / "trade" / "searches").glob("*own-listings*.tsv")):
            for ln in f.read_text(encoding="utf-8").splitlines():
                c = ln.split("\t")
                if c[0] == "listed" and len(c) > 6:
                    was = out.setdefault(c[3], {"base": c[6], "first": c[5], "seen": c[1]})
                    was["first"], was["seen"] = min(was["first"], c[5]), max(was["seen"], c[1])
    if out:
        file.write_text(json.dumps(out, ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return out


@lru_cache
def classes() -> dict[str, str]:
    return {b["name"]: CALLED.get(b["item_class"], b["class_name"]) for b in sold.db.rows(sold.ROOT / "data/item-bases/bases.jsonl")}


def kind(base: str) -> str:
    """The class of an item, also when the name holds a magic item's affixes."""
    names = classes()
    return names.get(base) or names.get(max((n for n in names if n in base), key=len, default=""), "Other")


def spans(listed: dict[str, dict], done: list[dict], now: datetime) -> list[dict]:
    """Each listing's time on sale: from when it went up until it sold, or until it was last seen. Nothing after the last known sale
    counts: later sales aren't read yet, and hours in which none could be seen would look like bad hours."""
    at, known, out = {x["id"]: x["at"] for x in done}, done[-1]["at"] if done else now, []
    for i, x in listed.items():
        first = prices.when(x["first"])
        end = at.get(i) or min(prices.when(x["seen"]), known)
        if end >= first and now - first <= timedelta(days=DAYS):
            out.append({"kind": kind(x["base"]), "first": first, "end": end, "sold": i in at})
    return out


def fast(items: list[dict]) -> list[dict]:
    """For each kind: how many of its listings sold within a day. One that wasn't up for a day yet doesn't count."""
    seen: dict[str, list[bool]] = defaultdict(list)
    for x in items:
        within = x["end"] - x["first"] <= timedelta(days=1)
        if x["sold"] or not within:
            seen[x["kind"]].append(x["sold"] and within)
    found = [{"name": k, "sold": sum(v), "of": len(v)} for k, v in seen.items() if len(v) >= FEWEST]
    return sorted(found, key=lambda x: (-x["sold"] / x["of"], -x["of"]))


def get_time_to_sell(kind_: str = "", items: list[dict] | None = None) -> list[dict]:
    """For each kind of the owner's listings: {"name", "sold", "of", "hours": {0.25, 0.5, 0.75: hours until that share had sold, or None when it never got
    there}, "watched": the longest time one was up}. An unsold listing counts for as long as it was seen up (the product-limit estimate), so
    slow items don't make a kind look fast. Items at any price: a dear one that waits counts too."""
    if items is None:
        items = spans(looks(), sales(prices.Book()), datetime.now(timezone.utc))
    by: dict[str, list[tuple[float, bool]]] = defaultdict(list)
    for x in items:
        if kind_.lower() in ("", x["kind"].lower()):
            by[x["kind"]].append(((x["end"] - x["first"]).total_seconds() / HOUR, x["sold"]))
    out = []
    for name, found in by.items():
        left, hours = 1.0, dict.fromkeys((0.25, 0.5, 0.75))
        for t in sorted({t for t, gone in found if gone}):
            left *= 1 - sum(gone and u == t for u, gone in found) / sum(u >= t for u, _ in found)
            for share in hours:
                if hours[share] is None and left <= 1 - share + 1e-9:
                    hours[share] = t
        if len(found) >= FEWEST:
            out.append({"name": name, "sold": sum(gone for _, gone in found), "of": len(found), "hours": hours, "watched": max(t for t, _ in found)})
    return sorted(out, key=lambda x: (x["hours"][0.5] or math.inf, x["hours"][0.25] or math.inf, -x["of"]))


def show_sells(kind_: str) -> int:
    rows_ = get_time_to_sell(kind_)
    if not rows_:
        print(f"Under {FEWEST} listings" + (f" of {kind_!r}. The kinds: {', '.join(sorted({x['name'] for x in get_time_to_sell()}))}" if kind_ else " of any kind"))
        return 1
    print(f"Hours until this share had sold (the owner's own listings of the last {DAYS} days, at whatever they asked)\n{'':28}{'quarter':>9}{'half':>9}{'3 in 4':>9}")
    for x in rows_:
        print(f"{x['name']:28}" + "".join(f"{'over ' + format(x['watched'], '.0f') if h is None else format(h, '.1f'):>9}" for h in x["hours"].values()) + f"   {x['sold']} of {x['of']} sold")
    print("Only the owner's own sales are known: how fast others' items sell isn't.")
    return 0


def by_hour(items: list[dict]) -> dict:
    """The chance that a listed item sells in one hour, for each part of the day (UTC), and whether they really differ."""
    up, gone = [0.0] * (24 // BLOCK), [0] * (24 // BLOCK)
    for x in items:
        t = x["first"]
        while t < x["end"]:
            edge = min(x["end"], t.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1))
            up[t.hour // BLOCK] += (edge - t).total_seconds() / HOUR
            t = edge
        gone[x["end"].hour // BLOCK] += x["sold"]
    if not sum(gone) or not all(up):
        return {"rows": [], "differ": False, "sales": sum(gone)}
    rate = sum(gone) / sum(up)
    chi = sum((n - rate * h) ** 2 / (rate * h) for n, h in zip(gone, up))
    out = []
    for i, (n, h) in enumerate(zip(gone, up)):
        off = 1.96 * math.sqrt(max(n, 1))
        out.append({"from": i * BLOCK, "to": (i + 1) * BLOCK, "chance": n / h, "low": max(0.0, (n - off) / h), "high": (n + off) / h})
    return {"rows": out, "differ": chi > SURE and min(rate * h for h in up) >= 5, "sales": sum(gone)}


def mirror(before: list, offline: bool) -> list[list]:
    """[[time, divines]] of the mirror, one price in STEP hours and the newest finished hour."""
    have, end = {int(prices.when(t).timestamp()): p for t, p in before}, int(time.time()) // HOUR * HOUR
    if not offline:
        start = max((h for h in have if h % (STEP * HOUR) == 0), default=end - FIRST * HOUR) // (STEP * HOUR) * STEP * HOUR
        want = [h for h in range(start, end, STEP * HOUR) if h not in have]
        names = {k: x.get("name", "") for k, x in feed.base_items().items()}
        for h in dict.fromkeys([*want, end - HOUR]):
            got = feed.sold(json.loads(feed.get(feed.FEED + str(h)))["markets"], names, prices.LEAGUE).get(MIRROR)
            if got:
                have[h] = round(got[0] / got[1], 1)
            time.sleep(0.4)
    newest = max(have, default=0)
    return [[stamp(datetime.fromtimestamp(h, timezone.utc)), p] for h, p in sorted(have.items())
            if h > end - KEEP and (h % (STEP * HOUR) == 0 or h == newest)]


def on_sale(book: prices.Book) -> dict:
    """What the last read of the owner's listings holds, and what they ask for all of it."""
    file = folder() / "my-listings" / "page.json"
    page = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    worth = [sold.in_divines(f"{i['price']['amount']:g} {i['price']['unit']}", datetime.now(timezone.utc), book) or 0 for i in page.get("items", [])]
    return {"at": page.get("read_at", ""), "count": len(worth), "asked": round(sum(worth), 1)}


def write(offline: bool = False) -> dict:
    now, book, file = datetime.now(timezone.utc), prices.Book(), folder() / "money.json"
    before = json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}
    done, trouble = sales(book), ""
    try:
        line = mirror(before.get("mirror", []), offline)
    except (OSError, ValueError, KeyError) as e:   # the feed is away: the last prices still stand, with their time
        line, trouble = before.get("mirror", []), f"mirror price not refreshed ({type(e).__name__})"
    items = spans(looks(), done, now)
    out = {"made_at": stamp(now), "mirror": line, "sales": [[stamp(x["at"]), round(x["div"], 3), *([x["account"]] if x["account"] != accounts.MAIN else [])] for x in done],
           "on_sale": on_sale(book), "fast": fast(items), "hours": by_hour(items)}
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    return {**out, "trouble": trouble}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="ask the exchange feed nothing")
    ap.add_argument("what", nargs="?", choices=("write", "sells"), default="write")
    ap.add_argument("kind", nargs="?", default="", help="sells: only this kind, such as Amulets")
    a = ap.parse_args()
    if a.what == "sells":
        return show_sells(a.kind)
    out = write(a.offline)
    line, sum_ = out["mirror"], sum(d for _, d, *_ in out["sales"])
    print(f"{len(out['sales'])} sales, {sum_:.0f} div" + (f", the last at {out['sales'][-1][0]}" if out["sales"] else "")
          + (f". Mirror {line[-1][1]:.0f} div at {line[-1][0]}" if line else ". No mirror price"))
    print("Sold within a day: " + (", ".join(f"{x['name']} {x['sold']} of {x['of']}" for x in out["fast"]) or "nothing to go by yet"))
    print(f"Time of day: {'the parts of the day differ' if out['hours']['differ'] else 'no part of the day stands out'}, on {out['hours']['sales']} sales")
    if unsure := [x for x in out["sales"] if x[2:] == [accounts.UNKNOWN]]:
        print(f"WARNING: {len(unsure)} sales for {sum(x[1] for x in unsure):.0f} div can't be told to an account: python tools/accounts.py", file=sys.stderr)
    if out["trouble"]:
        print("WARNING: " + out["trouble"], file=sys.stderr)
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
