#!/usr/bin/env python3
"""GGG's official hourly PoE2 currency exchange feed: traded volumes and prices.

  python tools/exchange_feed.py now ["Omen of Whittling" "Chaos Orb" ...] [--hours 6]
        what every item (or the ones with one of these in the name) really sold for in the last finished hours, and how much was traded
  python tools/exchange_feed.py history "Mirror of Kalandra" [--days 7] [--every 4]
        one item's price and trade day by day, from one hour in every so many
  python tools/exchange_feed.py moves [--days 1] [--hours 24] [--group omens] [--least 100]
        which items rose and fell since that many days before, beside the middle move of the whole market, and the divines traded per group
        (poe.ninja's price pages: fragments, omens, breach-catalyst, liquid-emotions, expedition ...) then and now
  python tools/exchange_feed.py check "Omen of Whittling" "1.4 div" [--count 20] [--hours 24]
        does this trade at that price? What buying and selling at it would have done, hour by hour, and how long the amount takes
  python tools/exchange_feed.py rows --out rows.tsv [--hours 6] [--min-volume 1]
        the same as rows for `python tools/prices.py add`, for items that already have a price page
  python tools/exchange_feed.py margins [--hours 48] [--lag 1]
        what each always-succeeding recipe made, buying in one hour and selling --lag hours later
  python tools/exchange_feed.py backtest --recipe "Concentrated Liquid Isolation" [--hours 48]
        roll a 20 div bankroll through the recorded hours

It covers what the currency exchange trades (currency, runes, omens, uncut gems ...), never rares or uniques.
Prices are volume-weighted averages of completed trades, converted to divines
with the same hour's chaos and exalted rate. The lowest and highest are the hour's
lowest and highest ratios and include odd one-off trades, so don't plan on them.
A real order can fill worse than the average: test one small batch first.
tools/exchange_store.py fetches the hours and keeps them. Stdlib only.
"""
from __future__ import annotations

import argparse
import math
import re
import statistics
import sys
import time
from pathlib import Path

import craft_rules
import exchange_store
import prices
import records
from exchange_store import DIVINE, HOUR, ORBS, Trade

QUOTES = {"divine": "Divine Orb", "chaos": "Chaos Orb", "exalted": "Exalted Orb"}


def rates(trades: list[Trade]) -> dict[str, float]:
    """{orb: its divines} for divine, chaos and exalted orbs, at one hour's own rate."""
    return {DIVINE: 1.0, **{t.item: t.paid / t.units for t in trades if t.item in ORBS and t.paid_in == DIVINE}}


def sold(trades: list[Trade]) -> dict[str, tuple[float, float]]:
    """{item: (divines paid for all of it, units)} of one hour, over the pairs with divine, chaos or exalted orbs.

    The feed gives no id for a trade, so an hour is one total: what was paid over what was bought."""
    worth, out = rates(trades), {}
    for t in trades:
        if t.paid_in in worth and t.item != DIVINE and (t.item not in worth or t.paid_in == DIVINE):
            paid, units = out.get(t.item, (0.0, 0.0))
            out[t.item] = paid + t.paid * worth[t.paid_in], units + t.units
    return out


def recent(hours: int, league: str, ago: int = 0) -> tuple[int, dict[str, tuple[float, float, int]]]:
    """(end of the last finished hour, {item: (divines each, units sold, hours with a sale)}). ago: hours before now to look from.

    The price is the middle one of the hourly averages: one absurd trade (15 Lesser Essences of Opulence for 41
    divines each, on 2026-12-23) would otherwise set the price of an item that is rarely traded."""
    end = (int(time.time()) // HOUR - ago) * HOUR
    return end, together(sold_in([end - HOUR * back for back in range(1, hours + 1)], league).values())


def together(hours) -> dict[str, tuple[float, float, int]]:
    """{item: (middle of the hourly averages, units sold, hours with a sale)} of several hours of sold()."""
    seen: dict[str, list[tuple[float, float]]] = {}
    for hour in hours:
        for name, (paid, units) in hour.items():
            seen.setdefault(name, []).append((paid / units, units))
    return {k: (statistics.median(p for p, _ in v), sum(u for _, u in v), len(v)) for k, v in seen.items()}


def sold_in(hours: list[int], league: str = prices.LEAGUE, fetch: bool = True, item: str = "") -> dict[int, dict[str, tuple[float, float]]]:
    """{hour: what sold() gives of it}, for the starts of finished hours. An hour nobody read yet is fetched and kept; without `fetch` it is left out."""
    return {hour: sold(trades) for hour, trades in exchange_store.hours(hours, league, fetch, item).items()}


# --- for agents --------------------------------------------------------------------
class Unknown(Exception):
    """An item that didn't trade in these hours, or a group that doesn't exist; the message names close ones."""


def get_exchange_prices(items: list[str], hours: int = 6, ago: int = 0, fetch: bool = True, league: str = prices.LEAGUE) -> dict:
    """What each named item sold for: {"until": time, "items": {name: {"divine": each, "units", "hours": with a sale}}, "not_traded": [names]}. All at once, from completed trades."""
    end = (int(time.time()) // HOUR - ago) * HOUR
    got = sold_in([end - HOUR * back for back in range(1, hours + 1)], league, fetch)
    found = {k.lower(): (k, v) for k, v in together(got.values()).items()}
    hits = [found[i.lower()] for i in items if i.lower() in found]
    return {"until": stamp(max(got) + HOUR) if got else None, "hours_read": len(got), "items": {k: {"divine": each, "units": units, "hours": n} for k, (each, units, n) in hits},
            "not_traded": [i for i in items if i.lower() not in found]}


def get_exchange_history(item: str, days: int = 7, every: int = 4, fetch: bool = True, league: str = prices.LEAGUE) -> list[dict]:
    """One item day by day, oldest first: {"day", "divine": middle, "low", "high": of the hours read, "units": in those hours, "hours": with a sale}."""
    end = int(time.time()) // HOUR * HOUR
    by: dict[str, list[tuple[float, float]]] = {}
    wanted = [h for h in range(end - 24 * HOUR * days, end, HOUR) if (h // HOUR) % every == 0]
    for hour, found in sorted(sold_in(wanted, league, fetch).items()):
        for name, (paid, units) in found.items():
            if name.lower() == item.lower():
                by.setdefault(time.strftime("%Y-%m-%d", time.gmtime(hour)), []).append((paid / units, units))
    return [{"day": day, "divine": statistics.median(p for p, _ in v), "low": min(p for p, _ in v), "high": max(p for p, _ in v), "units": sum(u for _, u in v), "hours": len(v)}
            for day, v in by.items()]


def _last_kept(end: int, back: int, hours: int, league: str) -> int:
    """The newest end, up to a day back, from which both sides of get_exchange_moves are saved; `end` itself when there is none."""
    kept = exchange_store.have(range(end - back - (24 + hours) * HOUR, end, HOUR), league)
    return next((e for e in range(end, end - 25 * HOUR, -HOUR)
                 if all(sum(side - HOUR * n in kept for n in range(1, hours + 1)) >= 0.75 * hours for side in (e, e - back))), end)


def groups() -> dict[str, str]:
    """{item: the price page of poe.ninja it stands on}, such as "omens" or "breach-catalyst"."""
    return {r["key"].split("/", 1)[1].lower(): r["key"].split("/", 1)[0] for r in prices.Book().rows.values() if r["status"] == "poe.ninja" and "/" in r["key"]}


def get_exchange_moves(days: float = 1, hours: int = 24, group: str = "", least: float = 100, fetch: bool = True, league: str = prices.LEAGUE) -> dict:
    """The last `hours` finished hours against the same hours `days` before. "market": the middle move of every item that traded `least` divines in both.
    "items": those items, biggest move against the market first, with "change" and "against_market" as shares. "groups": divines traded then and now.
    Without `fetch` it ends at the last hours that are saved, up to a day ago: read "until"."""
    end, back = int(time.time()) // HOUR * HOUR, round(days * 24) * HOUR
    if back < hours * HOUR:
        raise Unknown(f"{hours} hours don't fit into {days:g} days: take fewer hours")
    if not fetch:
        end = _last_kept(end, back, hours, league)
    both = []
    for until in (end - back, end):
        read = sold_in([until - HOUR * n for n in range(1, hours + 1)], league, fetch)
        if len(read) < 0.75 * hours:
            raise Unknown(f"only {len(read)} of the {hours} hours to {stamp(until)} could be read")
        both.append((len(read), together(read.values())))
    (n0, before), (n1, now_) = both
    page = groups()
    worth = lambda found, n: {k: each * units * hours / n for k, (each, units, _) in found.items()}   # noqa: E731  a missing hour counts as a usual one
    then, today = worth(before, n0), worth(now_, n1)
    traded: dict[str, list[float]] = {}
    for at, found in enumerate((then, today)):
        for k, v in found.items():
            traded.setdefault(page.get(k.lower(), "no price page"), [0.0, 0.0])[at] += v
    if group and group not in traded:
        raise Unknown(f"no group {group!r}: {', '.join(sorted(traded))}")
    steady = [k for k in then if k in today and min(then[k], today[k]) >= least]
    if not steady:
        raise Unknown(f"no item traded {least:g} divines in both: ask for less with least")
    moved = {k: now_[k][0] / before[k][0] - 1 for k in steady}
    middle = statistics.median(moved.values())
    rows = [{"item": k, "group": page.get(k.lower(), "no price page"), "before": before[k][0], "divine": now_[k][0], "change": moved[k], "against_market": (1 + moved[k]) / (1 + middle) - 1,
             "traded_before": then[k], "traded": today[k]} for k in steady]
    return {"until": stamp(end), "against": stamp(end - back), "hours": hours, "market": middle, "liquid_items": len(steady),
            "items": sorted((r for r in rows if group in ("", r["group"])), key=lambda r: -abs(math.log1p(r["against_market"]))),
            "groups": [{"group": g, "traded_before": a, "traded": b, "change": b / a - 1 if a else None} for g, (a, b) in sorted(traded.items(), key=lambda x: -x[1][1]) if group in ("", g)]}


def stamp(t: int) -> str:
    return time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(t))


def history(a) -> int:
    rows = get_exchange_history(a.item, a.days, a.every, league=a.league)
    for r in rows:
        print(f"{r['day']}  {r['divine']:10.4g} div  ({r['low']:.4g} to {r['high']:.4g}, {r['units']:,.0f} sold in {r['hours']} hours)")
    print(f"{a.item}: middle of the hourly averages, one hour in {a.every} read, completed trades (official feed)" if rows else
          f"nobody traded {a.item!r} on the exchange in the hours read: check the name with `now`, or ask for more with --every 1. Rares and uniques never trade there")
    return 0 if rows else 1


def moves(a) -> int:
    try:
        m = get_exchange_moves(a.days, a.hours, a.group, a.least, league=a.league)
    except Unknown as e:
        print(e)
        return 1
    print(f"{m['hours']} h to {m['until']} against {m['hours']} h to {m['against']} (official feed). The market's middle move: {100 * m['market']:+.1f}%, {m['liquid_items']} items\n")
    for r in m["items"][: a.show]:
        print(f"{100 * r['change']:+6.0f}%  ({100 * r['against_market']:+.0f}% against the market)  {r['before']:.4g} to {r['divine']:.4g} div  {r['item']}  [{r['group']}]  {r['traded']:,.0f} div traded")
    if len(m["items"]) > a.show:
        print(f"  and {len(m['items']) - a.show} more (--show)")
    print("\nDivines traded per group, before and now")
    for g in m["groups"]:
        print(f"{g['traded_before']:12,.0f} {g['traded']:12,.0f}  {'new' if g['change'] is None else format(100 * g['change'], '+.0f') + '%':>6}  {g['group']}")
    return 0


def now(a) -> None:
    end, items = recent(a.hours, a.league)
    hits = sorted((x for x in items.items() if any(t.lower() in x[0].lower() for t in a.text or [""])), key=lambda x: -x[1][0] * x[1][1])
    for name, (price, units, hours) in hits:
        print(f"{price:12.5g} div  {name}  ({units:,.0f} sold, in {hours} of {a.hours} hours)")
    print(f"{len(hits)} items, middle of the hourly averages, completed trades in the {a.hours} h to {time.strftime('%Y-%m-%d %H:%M', time.gmtime(end))} UTC (official feed)")


def one_hour(trades: list[Trade], item: str) -> dict | None:
    """One hour of one item in divines each: `each` (average), `units`, `low` and `high` (the hour's extremes), `rates`."""
    got, worth = sold(trades).get(item), rates(trades)
    if not got:
        return None
    each = got[0] / got[1]
    ends = [x * worth[t.paid_in] for t in trades if t.item == item and t.paid_in in worth for x in (t.low, t.high) if x is not None]
    return {"each": each, "units": got[1], "low": min([each, *ends]), "high": max([each, *ends]), "rates": worth}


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
    known = {n.lower(): n for n in exchange_store.item_names().values()}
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
    end = int(time.time()) // HOUR * HOUR
    read = exchange_store.hours(range(end - HOUR * a.hours, end, HOUR), a.league, item=item)
    seen = [found for hour in sorted(read, reverse=True) if (found := one_hour(read[hour], item))]
    until = time.strftime("%Y-%m-%d %H:%M", time.gmtime(end))
    if not seen:
        print(f"{item}: nobody traded it for divine, chaos or exalted orbs in the {a.hours} h to {until} UTC (official feed). No price is proven.")
        return 1
    if QUOTES[unit] not in seen[0]["rates"]:
        print(f"No {QUOTES[unit]} rate in the last hour it traded: give the price in divines.")
        return 2
    price = float(m[1]) * seen[0]["rates"][QUOTES[unit]]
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


def bought(hours: int, league: str) -> dict[int, dict]:
    """The last finished hours: {hour: {(item, paying currency): (average price in divines, units traded)}}."""
    end, orb, out = int(time.time()) // HOUR * HOUR, {v: k for k, v in QUOTES.items()}, {}
    for hour, trades in exchange_store.hours(range(end - HOUR * hours, end, HOUR), league).items():
        worth = rates(trades)
        out[hour] = {(t.item, orb[t.paid_in]): (t.paid / t.units * worth[t.paid_in], t.units) for t in trades if t.paid_in in worth}
    return out


def recipes() -> dict[str, list[tuple[int, str]]]:
    """{what is made: [(how many, of what)]}, from craft_recipe."""
    out: dict[str, list[tuple[int, str]]] = {}
    for makes, count, takes in craft_rules.tables().execute("select makes, count, takes from craft_recipe order by rowid"):
        out.setdefault(makes, []).append((count, takes))
    return out


def fees() -> dict[str, int]:
    """Gold the exchange takes for one of an item bought there, as last read (tools/flips.py reads it again)."""
    saved = records.rows("exchange-fees")
    newest = max((r["at"] for r in saved), default="")
    return {r["item"]: r["gold"] for r in saved if r["at"] == newest}


def margin(data, hour, lag, inputs, recipe, buy, sell):
    """(cost, sale) in divines for one craft, or None if a side didn't trade."""
    now, later = data.get(hour, {}), data.get(hour + 3600 * lag, {})
    if any((n, buy) not in now for _, n in inputs) or (recipe, sell) not in later:
        return None
    return sum(k * now[(n, buy)][0] for k, n in inputs), later[(recipe, sell)][0]


def margins(a) -> None:
    data = bought(a.hours, a.league)
    print(f"{len(data)} hours; buy at that hour's average, sell {a.lag} h later at the average\n")
    print("| Recipe | Buy with | Sell for | Median margin | Worst 10% of hours | Loss-making hours | Units sold/h | Gold per div of profit |")
    print("|---|---|---|---|---|---|---|---|")
    fee = fees()
    for recipe, inputs in recipes().items():
        paid = [fee.get(recipe), *(fee.get(x) and k * fee[x] for k, x in inputs)]
        gold = sum(paid) if all(paid) else None   # when everything bought and the result sold pays
        for buy, sell in (("chaos", "divine"), ("chaos", "chaos"), ("divine", "divine")):
            got = [x for h in sorted(data) if (x := margin(data, h, a.lag, inputs, recipe, buy, sell))]
            if len(got) < 12:
                continue
            m = sorted(s / c - 1 for c, s in got)
            units = statistics.median(data[h][(recipe, sell)][1] for h in data if (recipe, sell) in data[h])
            profit = statistics.median(s - c for c, s in got)
            print(f"| {recipe} | {buy} | {sell} | {100 * statistics.median(m):+.1f}% | {100 * m[len(m) // 10]:+.1f}% | "
                  f"{sum(x < 0 for x in m)}/{len(m)} | {units:,.0f} | {f'{gold / profit:,.0f}' if gold and profit > 0 else '-'} |")


def backtest(a) -> None:
    """Whole crafts only; every cycle puts all it can into the recipe."""
    inputs = recipes().get(a.recipe)
    if not inputs:
        raise SystemExit(f"no recipe makes {a.recipe!r}; have: {', '.join(recipes())}")
    data = bought(a.hours, a.league)
    hours = sorted(data)
    ends = []
    for start in range(a.lag):
        bank, cycles, low = a.bankroll, 0, a.bankroll
        for h in hours[start::a.lag]:
            got = margin(data, h, a.lag, inputs, a.recipe, "chaos", "divine")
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
    n = sub.add_parser("now")
    n.add_argument("text", nargs="*")
    h = sub.add_parser("history")
    h.add_argument("item")
    h.add_argument("--days", type=int, default=7)
    h.add_argument("--every", type=int, default=4, help="read one hour in this many")
    v = sub.add_parser("moves")
    v.add_argument("--days", type=float, default=1, help="how long ago to compare with")
    v.add_argument("--hours", type=int, default=24, help="how many hours on each side")
    v.add_argument("--group", default="", help="only one group, such as omens")
    v.add_argument("--least", type=float, default=100, help="divines an item must have traded on both sides")
    v.add_argument("--show", type=int, default=30)
    for p in (h, v):
        p.add_argument("--league", default=prices.LEAGUE)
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
    m.add_argument("--lag", type=int, default=1)
    b = sub.add_parser("backtest")
    b.add_argument("--recipe", required=True)
    b.add_argument("--bankroll", type=float, default=20)
    b.add_argument("--lag", type=int, default=3)
    b.add_argument("--slip", type=float, default=3, help="percent worse than average on the sale")
    for p in (m, b):
        p.add_argument("--hours", type=int, default=48, help="how many recorded hours")
        p.add_argument("--league", default=prices.LEAGUE)
    a = ap.parse_args()
    return {"now": now, "history": history, "moves": moves, "check": check, "rows": rows, "margins": margins, "backtest": backtest}[a.cmd](a) or 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
