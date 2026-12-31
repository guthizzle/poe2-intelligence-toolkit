"""The two commands of tools/listings.py that say what an item asks: `value` and `backtest`. They stand above the pricing tools, which read listings.py.

`value` holds an item beside saved listings with the same lines and rolls, then beside the nearest ones that share its key lines, and says how far to trust that.
How to run them: the top of tools/listings.py. No command of its own. Stdlib only.
"""
from __future__ import annotations

import json
import statistics
import sys
from datetime import datetime
from pathlib import Path

import item_value
import listings
import mods
import price_match
import prices
import sold
import toolkit
import trade_link

CLOSE, NEAR = 0.9, 0.75  # smaller roll / larger roll: the same roll for pricing, and a similar one
APPROXIMATE = 0.6  # least share of mods and rolls in common for an approximate comparison


def closeness(a: list[float], b: list[float]) -> float:
    """1 for the same roll within 10%, 0.5 within 25%, 0 otherwise; the worst number of the mod counts."""
    if len(a) != len(b):
        return 0.0
    worst = min((1.0 if x == y else 0.0 if x * y <= 0 else min(x / y, y / x) for x, y in zip(a, b)), default=1.0)
    return 1.0 if worst >= CLOSE else 0.5 if worst >= NEAR else 0.0


def compare(target: dict, listing: dict, partial: bool, must: list[str]) -> tuple[str, float]:
    """("strong" | "approximate" | "", share in common).

    Strong: same base, every mod with a roll within 10%, and for a whole item no other mod, the same mods fractured, and
    corrupted alike. Approximate: a base with the same mod pool and most of the mods and rolls. A --must mod is never bent.
    """
    want, have = listings.rolls(target["mods"]), listings.rolls(listing["mods"].split(" | ") if listing["mods"] else [])
    near = {k: closeness(v, have[k]) if k in have else 0.0 for k, v in want.items()}
    if any(near[k] < 1 for k in want if any(mods.shape(m) in k for m in must)):
        return "", 0.0
    share = sum(near.values()) / len(want) if partial else 2 * sum(near.values()) / (len(want) + len(have))
    alike = target["base"] == listing["base"] and all(v == 1 for v in near.values())
    if alike and not partial:
        fractured = lambda texts: {mods.shape(t) for mark, t, _ in map(listings.split_mod, texts) if mark == "F"}
        alike = (len(want) == len(have) and fractured(target["mods"]) == fractured(listing["mods"].split(" | "))
                 and listings.stats_of(listing).get("corrupted", 0) == target["corrupted"])
    return ("strong" if alike else "approximate" if share >= APPROXIMATE else ""), share


def confidence(strong: list[dict], partial: bool, at: datetime) -> tuple[str, list[str]]:
    """(high | medium | low | none, what holds it back) for the median ask of the strong matches."""
    n = len(strong)
    if n < 3:
        return "none", [f"{n} strong matches; 3 are the least for any valuation"]
    asks = sorted(i["div"] for i in strong)
    spread = statistics.quantiles(asks, n=4, method="inclusive")
    spread = spread[2] / spread[0]
    middle_age = statistics.median((at - i["time"]).total_seconds() for i in strong)
    level, why = 3, []

    def hold(most: int, reason: str) -> None:
        nonlocal level
        level = min(level, most)
        why.append(reason)

    if n < 10:
        hold(2 if n >= 5 else 1, f"only {n} strong matches (10 for high, 5 for medium)")
    if spread > 1.5:
        hold(2 if spread <= 2.5 else 1, f"the middle half of the asks is {spread:.1f}x apart (1.5x for high, 2.5x for medium)")
    if middle_age > prices.STALE.total_seconds():
        hold(1, "most of the prices are over 24 hours old")
    if partial:
        hold(2, "only the named mods were compared, so other mods may explain the price")
    limits = [next(o["limits"] for o in reversed(i["looks"]) if o["limits"] is not None) for i in strong]
    if any(i["div"] < 1.5 * x["floor"] for i, x in zip(strong, limits) if "floor" in x):
        hold(1, "the searches had a lowest price close to these asks, so cheaper copies may be missing")
    if any(i["div"] > x["cap"] / 1.5 for i, x in zip(strong, limits) if "cap" in x):
        hold(1, "the searches had a highest price close to these asks, so dearer copies may be missing")
    if cut := [x["slice"] for x in limits if "slice" in x]:
        hold(1, f"CHEAPEST SLICE ONLY: a search here found {max(cut):.0f} or more and only its cheapest were read, so this is what weak ones ask, not a good one")
    elif any("cheapest" in x for x in limits):
        hold(1, "some come from a cheapest-first search, so dearer copies are missing")
    return ["none", "low", "medium", "high"][level], why


def show(rows: list[dict], most: int) -> None:
    for i in rows[:most]:
        state = "gone" if i["gone"] else "still up" if i["checked"] else "seen once"
        print(f"{i['div']:9.2f} div  {i['share']:4.0%} alike  {state:9}  {i['time']:%d %b %H:%M}  {i['base']}  {i['mods']}")
    if len(rows) > most:
        print(f"  and {len(rows) - most} more (--show)")


def summary(rows: list[dict]) -> str:
    asks = [i["div"] for i in rows]
    return f"{len(rows)} listings, asks {min(asks):.2f} to {max(asks):.2f} div, median ask {statistics.median(asks):.2f} div"


def nearest(target: dict, text: str, pool: str, a) -> float | None:
    """Print the listings a buyer would choose between, and return what they ask; None when they can't tell."""
    item = {**target, "features": price_match.features(listings.own_mods(target["mods"]), listings.shown_stats(text))}
    others = [listings.comparable(i) for i in listings.saved(a.max_age) if i["div"] and listings.bases().get(i["base"]) == pool]
    got = price_match.match(item, others, item_value.line_worth())
    print(f"\nNEAREST: same key lines, by what buyers compare ({len(others)} saved listings of this kind)")
    if item["features"].get("dps"):
        print(f"this item: {item['features']['dps']:,.0f} DPS at 20% quality")
    for o in got["near"]:
        dps = f"{o['features']['dps']:,.0f} DPS  " if "dps" in o["features"] else ""
        print(f"{o['div']:9.2f} div  {o['distance']:.1f} apart  {o['time']:%d %b %H:%M}  {dps}{o['base']}  {o['mods']}")
    if got["better"]:
        best = got["better"][0]
        after = f", then {got['better'][1]['div']:.2f}" if len(got["better"]) > 1 else ""
        print(f"cheapest that is at least as good: {best['div']:.2f} div{after} ({len(got['better'])} saved)")
    known = {mods.shape(ln.replace(" (Local)", "")) for r in trade_link.read_tsv("stats.tsv") for ln in r["text"].split("\\n")}
    unknown = [m for m in listings.own_mods(target["mods"]) if any(mods.shape(ln) not in known for ln in (m, *m.split(" / ")))
               and not any(k == mods.shape(m) for o in others for k in o["features"])]
    got["nowhere"] += [m for m in unknown if mods.shape(m) not in got["nowhere"]]
    if got["near"] and (alone := [k for k in item["features"] if not any(k in o["features"] for o in got["near"])]):
        print(f"on none of these, so judge it yourself: {'; '.join(alone)}")
    guess = None if got["nowhere"] else price_match.capped(price_match.estimate(got["near"]), got["better"])
    if guess is None:
        print("none" if not got["near"] else f"only {len(got['near'])}, {price_match.LEAST} are needed" if not got["nowhere"] else "")
        if got["nowhere"]:
            print(f"NO SAVED LISTING HAS: {'; '.join(got['nowhere'])}. {toolkit.DECIDE} The other factors: python tools/item_value.py")
        spec = listings.search_for(item, item_value.line_worth())
        print("One search would answer it: " + json.dumps(spec, ensure_ascii=False))
        if a.spec:
            Path(a.spec).write_text(json.dumps([spec], ensure_ascii=False), encoding="utf-8")
            print(f"wrote {a.spec}, for: python tools/listings.py plan {a.spec} --out queries.json")
    return guess


def cmd_backtest(a) -> None:
    pools: dict[str, list[dict]] = {}
    for i in listings.saved(None):
        if i["div"] and i["div"] >= a.least and i["base"] in listings.bases():
            pools.setdefault(listings.bases()[i["base"]], []).append({**listings.comparable(i), "look": listings.looks_like(i)})
    same, other, total, worth = [], [], 0, item_value.line_worth()
    for rows in pools.values():
        for i in rows:
            total += 1
            rest = [o for o in rows if o["look"] != i["look"]]
            for out, among in ((same, rest), (other, [o for o in rest if not o["searches"] & i["searches"]])):
                near = price_match.match(i, among, worth)["near"]
                if guess := price_match.estimate(near):
                    out.append((guess, i["div"], statistics.mean(o["distance"] for o in near)))
    print(f"{total} saved listings asking {a.least:g} div or more. Estimates against their own asks, not against sales:")
    for name, found in (("with a search for that kind of item", same), ("from other searches only", other)):
        for most in (price_match.CLOSE, price_match.NEAR):
            some = [(g, d) for g, d, apart in found if apart <= most]
            print(f"  {name}, neighbours up to {most:g} apart: " + (f"{len(some)} priced, off by {price_match.missed_by(some)}" if some else "none"))


def cmd_value(a) -> None:
    partial = not a.item
    if a.item:
        text = sys.stdin.read() if a.item == "-" else Path(a.item).read_text(encoding="utf-8-sig")
        target, notes = listings.read_item(text)
        for note in notes:
            print(f"note: {note}")
    else:
        target = {"base": a.base or "", "mods": a.mod, "corrupted": False}
    pools = {k.lower(): (k, v) for k, v in listings.bases().items()}
    if target["base"].lower() not in pools:
        sys.exit(f"no base named {target['base']!r}: give the exact base, or --item")
    target["base"], pool = pools[target["base"].lower()]
    want = listings.rolls(target["mods"])
    if not want:
        sys.exit("no mods to compare: name them with --mod, or copy the whole item for --item")
    for m in a.must:
        if not any(mods.shape(m) in k for k in want):
            sys.exit(f"--must {m!r} is not on the item")
    print(f"{target['base']}: {' | '.join(target['mods'])}{' | Corrupted' if target['corrupted'] else ''}\n")

    found: list[dict] = []
    unpriced = relisted = 0
    for i in sorted(listings.saved(a.max_age), key=lambda i: i["time"], reverse=True):
        if i["base"] != target["base"] and listings.bases().get(i["base"]) != pool:
            continue
        kind, share = compare(target, i, partial, a.must)
        if not kind:
            continue
        if i["div"] is None:
            unpriced += 1
            continue
        if any(listings.maybe_relisted(i, o) for o in found):  # newest first, so the newer listing is the one kept
            relisted += 1
            continue
        found.append({**i, "kind": kind, "share": share})
    found.sort(key=lambda i: (-i["share"], i["div"]))
    strong, loose = ([i for i in found if i["kind"] == k] for k in ("strong", "approximate"))
    level, why = confidence(strong, partial, listings.now())

    print("STRONG MATCHES: same base, " + ("every named mod" if partial else "same mods") + ", rolls within 10%")
    if strong:
        show(strong, a.show)
        print(summary(strong))
    else:
        print("none")
    print("\nAPPROXIMATE COMPARISONS: other mods, rolls or base. Context only, not used for the valuation")
    if loose:
        show(loose, a.show)
        print(summary(loose))
    else:
        print("none")
    if relisted:
        print(f"\n{relisted} older listings with an identical-looking item may be the same item relisted, so only the newer one is counted")
    if unpriced:
        print(f"\n{unpriced} alike had no price or one in a currency without a saved rate, and are left out")

    guess = None if partial else nearest(target, text, pool, a)
    if level == "none" and guess:
        print(f"\nESTIMATE {guess:.2f} div, confidence LOW, from the nearest listings above")
        if got := sold.shares(pool):
            of, whose = got
            low, middle, high = of[len(of) // 4], statistics.median(of), of[-1 - len(of) // 4]
            print(f"The owner's {len(of)} sales {whose} went at {middle:.0%} of such an estimate, half of them at {low:.0%} to {high:.0%}: "
                  f"here {guess * low:.2f} to {guess * high:.2f} div. Few sales, so a rough guide")
        else:
            print("Too few saved sales to say how that compares with what sells (tools/sold.py)")
    elif level == "none":
        print("\nNO VALUATION from matches alone: not enough evidence. python tools/item_value.py reasons one out from every factor")
    else:
        print(f"\nMEDIAN ASK {statistics.median(i['div'] for i in strong):.2f} div, confidence {level.upper()}")
    for reason in why:
        print(f"  - {reason}")
    if strong:
        oldest, latest = min(i["time"] for i in strong), max(i["time"] for i in strong)
        print(f"strong matches seen {oldest:%Y-%m-%d %H:%M} to {latest:%Y-%m-%d %H:%M} UTC. These are asking prices, not sales")


def commands(sub) -> None:
    """Adds both to the commands of tools/listings.py."""
    p = sub.add_parser("value")
    p.add_argument("base", nargs="?", help="exact base type, with --mod")
    p.add_argument("--item", help="file with the item text copied in game, or - for stdin")
    p.add_argument("--mod", action="append", default=[], help='a mod with its roll: "+90 to maximum Energy Shield"')
    p.add_argument("--must", action="append", default=[], help="text of a mod that approximate comparisons must match too")
    p.add_argument("--max-age", type=float, default=168, help="hours (default 7 days)")
    p.add_argument("--show", type=int, default=8)
    p.add_argument("--spec", help="file for the search that would answer it, when saved listings can't")
    p.set_defaults(run=cmd_value)
    p = sub.add_parser("backtest")
    p.add_argument("--least", type=float, default=1, help="lowest ask counted, in divines")
    p.set_defaults(run=cmd_backtest)
