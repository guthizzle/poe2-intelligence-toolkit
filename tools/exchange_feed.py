#!/usr/bin/env python3
"""GGG's official hourly PoE2 currency exchange feed: traded volumes and prices.

  python tools/exchange_feed.py capture --hours 48 --out research/raw/<date>_exchange-feed.jsonl
        write one row per hour, item and paying currency for the bench recipes' items
  python tools/exchange_feed.py now ["Omen of Whittling"] [--hours 6]
        what every item (or the ones with this in the name) really sold for in the last finished hours, and how much was traded
  python tools/exchange_feed.py check "Omen of Whittling" "1.4 div" [--count 20] [--hours 24]
        does this trade at that price? What buying and selling at it would have done, hour by hour, and how long the amount takes
  python tools/exchange_feed.py rows --out rows.tsv [--hours 6] [--min-volume 1]
        the same as rows for `python tools/prices.py add`, for items that already have a price page
  python tools/exchange_feed.py margins <capture.jsonl> [--lag 1]
        what each always-succeeding recipe made, buying in one hour and selling --lag hours later
  python tools/exchange_feed.py backtest <capture.jsonl> --recipe "Concentrated Liquid Isolation"
        roll a 20 div bankroll through the recorded hours

Source: https://web.poecdn.com/api/currency-exchange/poe2/<unix hour>. It needs no
login; each file is one finished hour (the current hour is not published).
It covers what the currency exchange trades (currency, runes, omens, uncut gems ...), never rares or uniques.
Prices are volume-weighted averages of completed trades, converted to divines
with the same hour's chaos and exalted rate. `lo` and `hi` are the hour's
lowest and highest ratios and include odd one-off trades, so don't plan on them.
A real order can fill worse than the average: test one small batch first.
Item names come from the pinned RePoE export (vendor/repoe-poe2.lock).
Stdlib only.
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import statistics
import sys
import time
import urllib.request
from pathlib import Path

import prices

ROOT = Path(__file__).resolve().parent.parent
FEED = "https://web.poecdn.com/api/currency-exchange/poe2/"
QUOTES = {"divine": "Divine Orb", "chaos": "Chaos Orb", "exalted": "Exalted Orb"}
# output -> ([(count, input)], gold per craft if every item bought and sold pays
# poe2db's listed exchange gold; None = not read). Recipes: R-0061, S-0235.
RECIPES = {
    "Concentrated Liquid Isolation": ([(3, "Concentrated Liquid Suffering")], 3 * 920 + 1000),
    "Concentrated Liquid Suffering": ([(3, "Concentrated Liquid Fear")], 3 * 700 + 920),
    "Concentrated Liquid Fear": ([(3, "Liquid Despair")], 3 * 520 + 700),
    "Liquid Despair": ([(3, "Liquid Disgust")], 3 * 400 + 520),
    "Simulacrum": ([(300, "Simulacrum Splinter")], 300 * 3 + 1000),
    "Origin Core": ([(1, "Origin Spark"), (1, "Origin Cradle")], 3000),
}
EXTRA = ["Aldur's Legacy", "Mirror of Kalandra", "Fracturing Orb", "Hinekora's Lock"]


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "poe2-price-reader/1.0", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=90) as r:
        body = r.read()
    return gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body


def base_items() -> dict[str, dict]:
    lock = json.loads((ROOT / "vendor" / "repoe-poe2.lock").read_text(encoding="utf-8"))
    src = next(s for s in lock["sources"] if s["name"] == "repoe-poe2")
    path = src["repo"].replace("https://github.com/", "")
    return json.loads(get(f"https://raw.githubusercontent.com/{path}/{src['commit']}/data/base_items.json"))


def item_ids(wanted: set[str]) -> dict[str, list[str]]:
    base = base_items()
    out: dict[str, list[str]] = {}
    for key, item in base.items():
        if item.get("name") in wanted:
            out.setdefault(item["name"], []).append(key)
    return out


def capture(a) -> None:
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f"{out} exists; raw is immutable, choose another name")
    names = set(QUOTES.values()) | set(EXTRA) | set(RECIPES) | {n for r, _ in RECIPES.values() for _, n in r}
    ids = item_ids(names)
    missing = names - set(ids)
    if missing:
        raise SystemExit(f"no item id for {sorted(missing)}")
    now = int(time.time()) // 3600 * 3600
    rows = []
    for back in range(a.hours, 0, -1):
        hour = now - 3600 * back
        markets = {}
        for m in json.loads(get(FEED + str(hour)))["markets"]:
            if m["league"] == a.league:
                markets[frozenset(m["market_pair"])] = m
        for name in sorted(names):
            for quote, qname in QUOTES.items():
                if qname == name:
                    continue
                for i in ids[name]:
                    m = markets.get(frozenset((i, ids[qname][0])))
                    if not m or not m["volume_traded"][i]:
                        continue
                    q, v, lo, hi = ids[qname][0], m["volume_traded"], m["lowest_ratio"], m["highest_ratio"]
                    ends = sorted(x[q] / x[i] for x in (lo, hi) if x.get(i)) or [None, None]
                    rows.append({"hour": hour, "item": name, "in": quote, "units": v[i],
                                 "avg": round(v[q] / v[i], 6), "lo": ends[0], "hi": ends[-1]})
        time.sleep(0.6)
    meta = {"kind": "_meta", "source": FEED, "league": a.league, "hours": a.hours, "first_hour": now - 3600 * a.hours,
            "last_hour": now - 3600, "rows": len(rows)}
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in [meta, *rows]) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(rows)} rows)")


def rates(pairs: list[dict], names: dict[str, str]) -> tuple[dict[str, str], dict[str, float]]:
    """({orb's name: its id}, {orb's id: its divines}) for divine, chaos and exalted orbs, at one hour's own rate."""
    ids = {names[i]: i for v in pairs for i in v if names.get(i) in QUOTES.values()}
    worth = {ids["Divine Orb"]: 1.0} if "Divine Orb" in ids else {}
    for v in pairs:
        for i, other in (tuple(v), tuple(v)[::-1]):
            if other == ids.get("Divine Orb") and i in ids.values():
                worth[i] = v[other] / v[i]
    return ids, worth


def sold(markets: list[dict], names: dict[str, str], league: str) -> dict[str, tuple[float, float]]:
    """{item: (divines paid for all of it, units)} of one hour, over the pairs with divine, chaos or exalted orbs.

    The feed gives no id for a trade, so an hour is one total: what was paid over what was bought."""
    pairs = [m["volume_traded"] for m in markets if m["league"] == league and all(m["volume_traded"].values())]
    ids, worth = rates(pairs, names)
    out: dict[str, tuple[float, float]] = {}
    for v in pairs:
        for i, other in (tuple(v), tuple(v)[::-1]):
            if other in worth and i != ids.get("Divine Orb") and names.get(i) and not (i in worth and other != ids["Divine Orb"]):
                paid, units = out.get(names[i], (0.0, 0.0))
                out[names[i]] = paid + v[other] * worth[other], units + v[i]
    return out


def recent(hours: int, league: str, ago: int = 0) -> tuple[int, dict[str, tuple[float, float, int]]]:
    """(end of the last finished hour, {item: (divines each, units sold, hours with a sale)}). ago: hours before now to look from.

    The price is the middle one of the hourly averages: one absurd trade (15 Lesser Essences of Opulence for 41
    divines each, on 2026-12-23) would otherwise set the price of an item that is rarely traded."""
    names = {k: x.get("name", "") for k, x in base_items().items()}
    end, seen = (int(time.time()) // 3600 - ago) * 3600, {}
    for back in range(1, hours + 1):
        for name, (paid, units) in sold(json.loads(get(FEED + str(end - 3600 * back)))["markets"], names, league).items():
            seen.setdefault(name, []).append((paid / units, units))
        time.sleep(0.6)
    return end, {k: (statistics.median(p for p, _ in v), sum(u for _, u in v), len(v)) for k, v in seen.items()}


def now(a) -> None:
    end, items = recent(a.hours, a.league)
    hits = sorted((x for x in items.items() if a.text.lower() in x[0].lower()), key=lambda x: -x[1][0] * x[1][1])
    for name, (price, units, hours) in hits:
        print(f"{price:12.5g} div  {name}  ({units:,.0f} sold, in {hours} of {a.hours} hours)")
    print(f"{len(hits)} items, middle of the hourly averages, completed trades in the {a.hours} h to {time.strftime('%Y-%m-%d %H:%M', time.gmtime(end))} UTC (official feed)")


def one_hour(markets: list[dict], names: dict[str, str], league: str, item: str) -> dict | None:
    """One hour of one item in divines each: `each` (average), `units`, `low` and `high` (the hour's extremes), `rates`."""
    got = sold(markets, names, league).get(item)
    if not got:
        return None
    live = [m for m in markets if m["league"] == league and all(m["volume_traded"].values())]
    ids, worth = rates([m["volume_traded"] for m in live], names)
    ends = []
    for m in live:
        for i, other in (tuple(m["volume_traded"]), tuple(m["volume_traded"])[::-1]):
            if names.get(i) == item and other in worth and other != i:
                ends += [x[other] / x[i] * worth[other] for x in (m.get("lowest_ratio", {}), m.get("highest_ratio", {})) if x.get(i) and x.get(other)]
    each = got[0] / got[1]
    return {"each": each, "units": got[1], "low": min([each, *ends]), "high": max([each, *ends]), "rates": {q: worth[ids[n]] for q, n in QUOTES.items() if ids.get(n) in worth}}


def side(seen: list[dict], price: float, buying: bool) -> tuple[str, int, int]:
    """(yes, sometimes, only in lone trades, or no; hours whose average was that good; hours with any trade that good). seen: newest first.

    "yes" asks for half of the six newest hours: a price that only worked yesterday is not today's price."""
    def good(x: float) -> bool:
        return x <= price * (1 + 1e-9) if buying else x >= price * (1 - 1e-9)
    average = [good(h["each"]) for h in seen]
    any_trade = sum(good(h["low"] if buying else h["high"]) for h in seen)
    lately = average[:6]
    word = "yes" if 2 * sum(lately) >= len(lately) else "sometimes" if any(average) else "only in lone trades" if any_trade else "no"
    return word, sum(average), any_trade


def check(a) -> int:
    names = {k: x.get("name", "") for k, x in base_items().items()}
    known = {n.lower(): n for n in names.values() if n}
    item = known.get(a.item.lower())
    if not item:
        near = sorted(n for low, n in known.items() if a.item.lower() in low)[:8]
        print(f"No item is called {a.item!r}." + (f" Did you mean: {', '.join(near)}?" if near else " Rares and uniques never trade on the exchange: use tools/prices.py."))
        return 2
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(d|div|divines?|c|chaos|ex|exalted|exalts?)?\s*", a.price.lower())
    if not m or not float(m[1]):
        print(f"Can't read the price {a.price!r}: write \"1.4 div\", \"80 chaos\" or \"300 ex\".")
        return 2
    unit = {"c": "chaos", "e": "exalted"}.get((m[2] or "d")[0], "divine")
    if item == QUOTES[unit] or item == "Divine Orb":
        print("Prices are counted in divines: ask what a Chaos Orb or an Exalted Orb sells for in divines instead.")
        return 2
    end, seen = int(time.time()) // 3600 * 3600, []
    for back in range(1, a.hours + 1):
        if hour := one_hour(json.loads(get(FEED + str(end - 3600 * back)))["markets"], names, a.league, item):
            seen.append(hour)
        time.sleep(0.6)
    until = time.strftime("%Y-%m-%d %H:%M", time.gmtime(end))
    if not seen:
        print(f"{item}: nobody traded it for divine, chaos or exalted orbs in the {a.hours} h to {until} UTC (official feed). No price is proven.")
        return 1
    if unit not in seen[0]["rates"]:
        print(f"No {QUOTES[unit]} rate in the last hour it traded: give the price in divines.")
        return 2
    price = float(m[1]) * seen[0]["rates"][unit]
    each, units = statistics.median(h["each"] for h in seen[:6]), sum(h["units"] for h in seen)
    print(f"{item} at {float(m[1]):g} {unit}" + (f" ({price:.4g} div)" if unit != "divine" else "") + f": {100 * (price / each - 1):+.0f}% against {each:.4g} div, the middle hourly average of the last {len(seen[:6])} hours it traded")
    for buying in (True, False):
        word, average, any_trade = side(seen, price, buying)
        print(f"  {'Buying' if buying else 'Selling'} at that price: {word}. The average was that good in {average} of {len(seen)} hours, some trade was in {any_trade}.")
    wait = a.count / (units / a.hours)
    print(f"  Traded: {units:,.0f} in {len(seen)} of {a.hours} hours. {a.count:,} is {f'{100 * wait:.2g}% of one hour' if wait < 1 else f'{wait:.1f} hours'} of everyone's trade.")
    print(f"  Completed trades, {a.hours} h to {until} UTC (official feed). Lone trades can be mistakes: not a price to plan on.")
    return 0


def rows(a) -> None:
    """Chaos and exalted stay out: prices.py converts asks with their own snapshot rows."""
    end, items = recent(a.hours, a.league)
    pages: dict[str, list[str]] = {}
    for key, r in prices.Book().rows.items():
        if r["status"] == "poe.ninja" and not r["key"].startswith("unique-"):
            pages.setdefault(key.split("/", 1)[1], []).append(r["key"])
    stamp, out, skipped = time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(end)), [], 0
    for name, (each, units, hours) in sorted(items.items()):
        keys = pages.get(name.lower(), [])
        if len(keys) != 1 or hours < min(3, a.hours) or each * units < a.min_volume or name in QUOTES.values():
            skipped += 1
            continue
        price = f"{each:.10f}".rstrip("0").rstrip(".")
        out.append([stamp, keys[0], "sold", f"{price}d", "", "", a.league, "official exchange feed", f"middle of {hours} hourly averages, {units:.0f} sold"])
    Path(a.out).write_text("\n".join("\t".join(r) for r in [prices.COLUMNS, *out]) + "\n", encoding="utf-8")
    print(f"wrote {a.out}: {len(out)} items, {skipped} left out (little traded, no single price page, or chaos and exalted)")


def load(path: str) -> dict[int, dict]:
    """hour -> (item, paying currency) -> (average price in divines, units traded)."""
    raw: dict[int, dict] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if "item" in r:
            raw.setdefault(r["hour"], {})[(r["item"], r["in"])] = (r["avg"], r["units"])
    out = {}
    for hour, m in raw.items():
        rate = {"divine": 1.0}
        for q in ("chaos", "exalted"):
            if (QUOTES[q], "divine") in m:
                rate[q] = m[(QUOTES[q], "divine")][0]
        out[hour] = {k: (p * rate[k[1]], u) for k, (p, u) in m.items() if k[1] in rate}
    return out


def margin(data, hour, lag, recipe, buy, sell):
    """(cost, sale) in divines for one craft, or None if a side didn't trade."""
    now, later = data.get(hour, {}), data.get(hour + 3600 * lag, {})
    inputs = RECIPES[recipe][0]
    if any((n, buy) not in now for _, n in inputs) or (recipe, sell) not in later:
        return None
    return sum(k * now[(n, buy)][0] for k, n in inputs), later[(recipe, sell)][0]


def margins(a) -> None:
    data = load(a.file)
    print(f"{len(data)} hours; buy at that hour's average, sell {a.lag} h later at the average\n")
    print("| Recipe | Buy with | Sell for | Median margin | Worst 10% of hours | Loss-making hours | Units sold/h | Gold per div of profit |")
    print("|---|---|---|---|---|---|---|---|")
    for recipe, (_, gold) in RECIPES.items():
        for buy, sell in (("chaos", "divine"), ("chaos", "chaos"), ("divine", "divine")):
            got = [x for h in sorted(data) if (x := margin(data, h, a.lag, recipe, buy, sell))]
            if len(got) < 12:
                continue
            m = sorted(s / c - 1 for c, s in got)
            units = statistics.median(data[h][(recipe, sell)][1] for h in data if (recipe, sell) in data[h])
            profit = statistics.median(s - c for c, s in got)
            print(f"| {recipe} | {buy} | {sell} | {100 * statistics.median(m):+.1f}% | {100 * m[len(m) // 10]:+.1f}% | "
                  f"{sum(x < 0 for x in m)}/{len(m)} | {units:,.0f} | {f'{gold / profit:,.0f}' if profit > 0 else '-'} |")


def backtest(a) -> None:
    """Whole crafts only; every cycle puts all it can into the recipe."""
    data = load(a.file)
    hours = sorted(data)
    ends = []
    for start in range(a.lag):
        bank, cycles, low = a.bankroll, 0, a.bankroll
        for h in hours[start::a.lag]:
            got = margin(data, h, a.lag, a.recipe, "chaos", "divine")
            if not got:
                continue
            cost, sale = got[0], got[1] * (1 - a.slip / 100)
            n = int(bank // cost)
            if n == 0:
                break
            bank += n * (sale - cost)
            low = min(low, bank)
            cycles += 1
        ends.append((bank, cycles, low))
    for bank, cycles, low in ends:
        print(f"{a.recipe}: {a.bankroll:g} -> {bank:.1f} div after {cycles} cycles, lowest {low:.1f} ({a.slip:g}% worse than average prices)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("capture")
    c.add_argument("--hours", type=int, default=48)
    c.add_argument("--league", default=prices.LEAGUE)
    c.add_argument("--out", required=True)
    n = sub.add_parser("now")
    n.add_argument("text", nargs="?", default="")
    r = sub.add_parser("rows")
    r.add_argument("--out", required=True)
    r.add_argument("--min-volume", type=float, default=1, help="least divines traded in those hours")
    q = sub.add_parser("check")
    q.add_argument("item")
    q.add_argument("price", help='"1.4 div", "80 chaos", "300 ex"; a bare number is divines')
    q.add_argument("--count", type=int, default=1, help="how many you want to trade")
    q.add_argument("--hours", type=int, default=24)
    q.add_argument("--league", default=prices.LEAGUE)
    for p in (n, r):
        p.add_argument("--hours", type=int, default=6)
        p.add_argument("--league", default=prices.LEAGUE)
    m = sub.add_parser("margins")
    m.add_argument("file")
    m.add_argument("--lag", type=int, default=1)
    b = sub.add_parser("backtest")
    b.add_argument("file")
    b.add_argument("--recipe", choices=list(RECIPES), required=True)
    b.add_argument("--bankroll", type=float, default=20)
    b.add_argument("--lag", type=int, default=3)
    b.add_argument("--slip", type=float, default=3, help="percent worse than average on the sale")
    a = ap.parse_args()
    return {"capture": capture, "now": now, "check": check, "rows": rows, "margins": margins, "backtest": backtest}[a.cmd](a) or 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
