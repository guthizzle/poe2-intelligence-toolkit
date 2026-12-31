#!/usr/bin/env python3
"""The owner's real crafts, from buying the base to selling the item: each step, its time, what it cost, what came of it, and what we had said.

  python tools/crafts.py show [--days 7]     each craft in one line: item, steps, minutes, cost, sale, profit
  python tools/crafts.py show <craft id>     one craft step by step

For tools: `crafts(days)` gives the same as rows. Nothing is entered by hand and nothing is saved here, each part is looked up where it lies:
  steps        table craft_roll, read off the screen while the owner crafts, with the omens used (craft_roll_omen). Steps of one item share an attempt_id
  bought for   the listing with the same lines that the owner looked at in the day before the first step (listing_seen)
  sold for     the sale of an item with the same lines after the last step (own_sale), once their sales page was read
  materials    what the currency exchange paid at the time of each step
  said         the saved craft it followed: the newest run of craft.py before the first step for the same base with the same lines (craft_run)

`lacks` says what is missing. Only a craft that lacks nothing counts against what we said (tools/outcomes.py): with a step or a price missing the cost is only the least it
can have been. The screen doesn't show a fracture, quality or sockets, so a craft whose plan fractures lacks that step. Stdlib only.
"""
from __future__ import annotations

import argparse
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from functools import lru_cache

import asking_prices
import db
import exchange_feed
import records
from item_lines import lines_in, same_item, shape

BOUGHT_WITHIN, PLANNED_WITHIN = timedelta(days=1), timedelta(days=14)
PRICED_OVER = 24   # hours before a step whose trades price its material
FREE = {"reveal", "reforge"}  # steps that use nothing up: a bone or a mark was paid for before
MARK = re.compile(r"forgemark|bloodmark", re.IGNORECASE)


def when(at: str) -> datetime:
    d = datetime.fromisoformat(at.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _others(con, table: str, mods: str, at: str, since: str) -> dict[str, list[dict]]:
    """Listings or sales since then by base, each with its lines, oldest first."""
    lines = defaultdict(list)
    for save, line, text in con.execute(f"select m.save, m.line, m.text from {mods} m join {table} t on t.save = m.save and t.line = m.line where t.{at} >= ?", (since,)):
        lines[save, line].append(text)
    out = defaultdict(list)
    for save, line, time, base, level, amount, unit in con.execute(
            f"select save, line, {at}, base, {'item_level' if table == 'listing_seen' else 'null'}, price_amount, price_unit from {table} where {at} >= ? order by {at}", (since,)):
        out[base].append({"at": time, "level": level, "div": asking_prices.in_divines(amount, unit, time), "said": f"{amount:g} {unit}" if amount else "", "lines": lines_in(lines[save, line])})
    return out


def material_prices(names: set[str], at: datetime) -> dict[str, float]:
    """Divines for one of each at that moment, from saved trades of the exchange. What didn't trade then is left out."""
    ago = max(0, int((datetime.now(timezone.utc) - at).total_seconds() // 3600))
    return {k: v["divine"] for k, v in exchange_feed.get_exchange_prices(sorted(names), PRICED_OVER, ago, fetch=False)["items"].items()} | {n: 1.0 for n in names if n == exchange_feed.DIVINE}


@lru_cache(1)
def _own_lines() -> dict[str, dict[str, float]]:
    """{base: {words of a line it always has: the most that line gives}}. Saved crafts leave those lines out."""
    return {b["name"]: {shape(x): max((float(n) for n in re.findall(r"\d+(?:\.\d+)?", x)), default=0) for i in b.get("implicits") or () for x in i["text"].split("\n") if x}
            for b in db.rows(db.ROOT / "data/item-bases/bases.jsonl")}


def planned(runs: list[dict], base: str, had: dict, begin: datetime) -> dict | None:
    """The newest of these runs from before a craft began that starts from the same base with the same lines, whatever they rolled. A skill level has to be the same."""
    def starts(text: str) -> dict:
        return lines_in(re.sub(r" \(locked\)$", "", x) for x in (text or "").split("; ") if not x.startswith("socketed:"))
    own = _own_lines().get(base, {})
    had = {k: v for k, v in had.items() if k not in own or max(v, default=0) > own[k]}   # more than the base gives: a modifier with the same words is on it too
    for r in sorted((r for r in runs if r["base"] == base and begin - PLANNED_WITHIN <= when(r["at"]) <= begin), key=lambda r: r["at"], reverse=True):
        start = starts(r["start"])
        if start and start.keys() == had.keys() and all(start[k] == had[k] for k in had if "tolevelof" in k):
            return r
    return None


def lacking(craft: dict) -> list[str]:
    """What keeps a craft from counting, in words. Empty: every part of its cost and its sale is known."""
    paid = [s for s in craft["steps"] if s["step"] not in FREE]
    unnamed = sum(not s["currency"] for s in paid)
    if any(s["step"] == "reforge" for s in craft["steps"]) and not any(s["step"] == "mark" for s in craft["steps"]) and not MARK.search(craft["steps"][0]["before"] or ""):
        unnamed += 1      # the mark went on unseen
    quick = sum(s["uses_how"] != "counted" and (s["uses"] > 1 or before is not None and before["currency"] == s["currency"]) for before, s in zip([None, *paid], paid, strict=False))
    return (["base price unknown"] * (not craft["bought"] or craft["bought"]["div"] is None) + [f"{unnamed} materials not seen"] * bool(unnamed)
            + [f"no price for {n}" for n in craft["unpriced"]] + [f"{quick} steps that may have used more orbs than were seen"] * bool(quick)
            + ["its plan fractures, which the screen doesn't show"] * bool(craft["plan"] and craft["plan"]["fractures"])
            + ["no sale seen yet"] * (not craft["sold"] or craft["sold"]["div"] is None))


def crafts(days: float = 7) -> list[dict]:
    """Every craft whose last step is this many days old at most: its steps with their cost, "bought", "sold", "cost", "profit", "plan" (the saved run it followed) and "lacks"."""
    con = records.connect("rolls", "roll-omens", "listings", "own-sales", "craft-runs")
    since = datetime.now(timezone.utc) - timedelta(days=days)
    names = ("id", "at", "base", "item_level", "item_name", "step", "currency", "currency_how", "uses", "uses_how", "before", "after", "attempt_id")
    tries, omens = defaultdict(list), defaultdict(list)
    for row in con.execute(f"select {', '.join(names)} from craft_roll where attempt_id != '' order by at, id"):
        tries[row[-1]].append(dict(zip(names, row, strict=True)))
    tries = {k: v for k, v in tries.items() if when(v[-1]["at"]) >= since}
    if not tries:
        return []
    for roll, omen in con.execute("select roll_id, omen from craft_roll_omen"):
        omens[roll].append(omen)
    start = min(when(v[0]["at"]) for v in tries.values()) - BOUGHT_WITHIN
    looks = _others(con, "listing_seen", "listing_mod", "time", f"{start:%Y-%m-%d}")
    sales = _others(con, "own_sale", "own_sale_mod", "sold_at", f"{start:%Y-%m-%d}")
    runs = [dict(zip(("id", "craft", "at", "base", "start", "spent", "brings", "fractures"), r, strict=True)) for r in con.execute(
        "select id, craft, at, base, start, spent, brings, exists (select 1 from craft_place p where p.save = r.save and p.line = r.line and p.use like '%Fracturing%') from craft_run r")]
    out, gone = [], set()
    for craft, steps in sorted(tries.items(), key=lambda t: t[1][0]["at"]):
        first, last = steps[0], steps[-1]
        begin, end = when(first["at"]), when(last["at"])
        price: dict[str, dict[str, float]] = {}
        for s in steps:
            s["omens"], s["uses"] = omens[s["id"]], s["uses"] or 1
            used = [n for n in [s["currency"], *s["omens"]] if n]
            if s["at"][:13] not in price:      # one hour, one price
                price[s["at"][:13]] = material_prices({n for x in steps for n in [x["currency"], *omens[x["id"]]] if n}, when(s["at"]))
            each = price[s["at"][:13]]
            s["div"] = sum(each[n] * (s["uses"] if n == s["currency"] else 1) for n in used if n in each)
            s["unpriced"] = [n for n in used if n not in each]
        had, has = lines_in((first["before"] or "").split(" / ")), lines_in((last["after"] or "").split(" / "))
        bought = next((x for x in reversed(looks[first["base"]]) if begin - BOUGHT_WITHIN <= when(x["at"]) <= begin and same_item(had, x["lines"])
                       and (not x["level"] or not last["item_level"] or x["level"] == last["item_level"])), None)
        sold = next((x for x in sales[last["base"]] if id(x) not in gone and when(x["at"]) >= end and same_item(has, x["lines"])), None)
        gone.add(id(sold))
        cost = ((bought["div"] or 0) if bought else 0) + sum(s["div"] for s in steps)
        c = {"craft": craft, "base": first["base"], "name": last["item_name"], "item_level": last["item_level"], "from": first["at"], "to": last["at"],
             "minutes": (end - when(bought["at"] if bought else first["at"])).total_seconds() / 60, "steps": steps, "bought": bought, "sold": sold, "cost": cost,
             "unpriced": sorted({n for s in steps for n in s["unpriced"]}), "plan": planned(runs, first["base"], had, begin),
             "profit": sold["div"] - cost if sold and sold["div"] is not None else None, "now": last["after"]}
        out.append(c | {"lacks": lacking(c)})
    return out


def said(c: dict) -> str:
    kinds = Counter()
    for s in c["steps"]:
        kinds[s["currency"] or s["step"]] += s["uses"]
    return (f"{c['craft']}  {c['name'] or c['base']} ({c['base']}, item level {c['item_level'] or 'unknown'})\n"
            f"  {sum(kinds.values())} uses in {c['minutes']:.0f} minutes: {', '.join(f'{n} x {k}' for k, n in kinds.most_common())}\n"
            f"  cost {'at least ' if c['lacks'] and c['lacks'] != ['no sale seen yet'] else ''}{c['cost']:.2f} div"
            + (f"; sold for {c['sold']['said']} at {c['sold']['at'][:16]}, profit {c['profit']:.2f} div" if c["profit"] is not None else "")
            + (f"\n  we had said: costs {c['plan']['spent']:.2f}, brings {c['plan']['brings']:.2f} div ({c['plan']['id']})" if c["plan"] else "\n  no saved craft starts from this item")
            + (f"\n  lacks: {', '.join(c['lacks'])}" if c["lacks"] else ""))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show")
    p.add_argument("craft", nargs="?")
    p.add_argument("--days", type=float, default=7)
    a = ap.parse_args()
    found = crafts(3650 if a.craft else a.days)
    if a.craft:
        found = [c for c in found if c["craft"] == a.craft]
        if not found:
            raise SystemExit(f"no craft {a.craft}")
    for c in found:
        print(said(c))
        if a.craft:
            print(f"  bought: {c['bought']['said']}, seen {c['bought']['at']}" if c["bought"] else "  bought: no listing with these lines was looked at before")
            print(f"  before: {c['steps'][0]['before']}")
            for s in c["steps"]:
                with_ = f"{s['uses']} x {s['currency']}" if s["uses"] > 1 and s["currency"] else s["currency"] or "(material not seen)" * (s["step"] not in FREE)
                print(f"  {s['at'][11:19]}  {s['step'] or '':<9} {' + '.join([with_, *s['omens']]):<40} {s['after']}")
    if not a.craft:
        print(f"{len(found)} crafts in {a.days:g} days. Steps come from the screen, so quick ones can be missing.")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
