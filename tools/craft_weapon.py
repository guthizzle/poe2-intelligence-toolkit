#!/usr/bin/env python3
"""A weapon craft by one sum: what any item of it is worth, which step pays most on it, and what playing it brings. The page in the app, the printed plan and the figures all come from
projects/craft-planner/app/weapon.js, which works each item out from its own lines.

    python tools/craft_weapon.py <craft id>                 what it brings, its steps and every result, in words
    python tools/craft_weapon.py scan [--hours 24] [--kind spears]   every weapon with +levels on sale, and what the best way on from it brings over its price
    python tools/craft_weapon.py <craft id> --item <file>   the same for one item, copied with Ctrl+Alt+C: what it sells for, the next step, what each result is worth

The prices: the finder's own curve of what its finished weapons sell for by damage, and never above the cheapest weapon on sale with as much damage and the same +levels."""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import craft_batch
import craft_market as market
import craft_rules
import craft_sim
import line_worth
import listings
import prices
import sales
import trade_link

RUN = Path(__file__).resolve().parents[1] / "projects" / "craft-planner" / "weapon_run.js"
DAYS = 5          # an ask older than this says nothing of what a buyer can have today
NEAR = 0.08      # own sales within so much of a damage say what a weak one brings
FULL, TIMES = 90.0, 1.4   # % of Elemental Damage with Attacks that counts whole, and the most it makes a weapon worth: 23 staves of 650 damage and more asked 1.4 times what others with the same damage and levels did, in the middle (2027-01-02). The finder allows more where no rival has it
BESIDE = 0.05     # listings within so much of a damage say what one of that damage sells for
MANY = 12         # listings with the same +levels, for a price by asks alone
WIDE = 2          # node runs at a time
LATELY = 3        # hours: a start seen longer before the newest one is taken for sold
SELLS_IN = 2      # days a batch may take to sell at the owner's own pace: more at once of one kind would stand against each other
SHARE = 250       # div: the most one batch may cost, a quarter of the 1,000 he crafts with, as four to six crafts run beside each other
SHARES_ = 4000    # batches played
PAYS = 3          # a weaker start is named only where it brings this much on average at the most to pay
MELEE = "to Level of"
ECHO = "Omen of Abyssal Echoes"   # the three lines of a reveal once more
# Every step that changes the damage lines, all weighed on every item: [material, kind, the omen that keeps it to the prefixes, or to the weakest line].
STEPS = [("Exalted Orb", "add", "Omen of Sinistral Exaltation"), ("Greater Exalted Orb", "add", "Omen of Sinistral Exaltation"), ("Perfect Exalted Orb", "add", "Omen of Sinistral Exaltation"),
         ("Preserved Jawbone", "bone", "Omen of Sinistral Necromancy"), ("Ancient Jawbone", "bone", "Omen of Sinistral Necromancy"), ("Sanguine Iron", "forge", None), ("Sovereign Iron", "forge", None),
         ("Greater Chaos Orb", "whittle", "Omen of Whittling"), ("Perfect Chaos Orb", "whittle", "Omen of Whittling")]


def levels(lines: list[dict]) -> str:
    return ",".join(sorted(x["text"] for x in lines if MELEE in x["text"]))


def asks(r: dict) -> list[list]:
    """[[damage per second, div, base]] of what is on sale now of its class with the very same +levels, weakest first and only those nothing stronger undercuts.
    One that has stood for days counts too: its buyer can still have it (two readers found a 475 at 5 div where the list began at 7, 2027-01-01)."""
    return asked(r["base"], r["pool"], levels(r["places"][0]["lines"]))[0]


@lru_cache(None)
def on_sale(pool: str) -> list[dict]:
    return market.kept(pool)


def finished(x: dict) -> bool:
    """With one place free at most. Half-made ones with +levels are bought to craft on, for more than a finished weapon as weak brings: counted as rivals, they made a weak miss look worth twice what the owner got for such."""
    return x["open"] < 2


@lru_cache(None)
def asked(base: str, pool: str, lines: str) -> tuple[list[list], int]:
    """asks(), and how many listings it was picked from."""
    kinds, now = {b["name"]: b["class"] for b in craft_sim.bases().values()}, datetime.now(timezone.utc)
    r, need = {"base": base}, {market.shape(t).lstrip("+"): float(re.search(r"\d+", t)[0]) for t in lines.split(",") if t}
    rows = [x for x in on_sale(pool) if x["features"].get("dps") and not x["corrupted"] and finished(x) and kinds.get(x["base"]) == kinds[r["base"]] and (now - x["time"]).total_seconds() < DAYS * 86400
            and all(x["features"].get(k) == v for k, v in need.items())]
    return cheapest(rows), len(rows)


def cheapest(rows: list[dict]) -> list[list]:
    """[[damage per second, div, base]] of those nothing stronger undercuts, weakest first."""
    out: list[list] = []
    for x in sorted(rows, key=lambda x: (x["div"], -x["features"]["dps"])):
        if not out or x["features"]["dps"] > out[-1][0]:
            out.append([round(x["features"]["dps"]), round(x["div"], 2), x["base"]])
    return out


def line(asks: list[list], dps: float) -> float:
    """What the cheapest ones about as strong ask, as the page's weapon.js reads it: one line that always rises, over 3% of damage either way, no ask counted at more than twice the one below it."""
    points: list[list[float]] = []
    for d, v, *_ in asks:
        was = points[-1][1] if points else 0
        points.append([d, max(was, min(v, 2 * was) if was >= 5 else v, 0.01)])

    def at(d: float) -> float:
        i = next((i for i, p in enumerate(points) if p[0] >= d), None)
        if i is None:
            return points[-1][1] * d / points[-1][0]
        if not i:
            return points[0][1]
        (a, u), (b, v) = points[i - 1], points[i]
        return u * (v / u) ** ((d - a) / (b - a)) if b > a else v
    return math.exp(sum(math.log(at(dps * (1 + k / 100))) for k in range(-3, 4)) / 7)


def finished_like(base: str, pool: str, lines: str) -> list[dict]:
    """Listings of the class with the very same +levels, as if they were of this base: what the finder's prices are asked for."""
    kinds, now = {b["name"]: b["class"] for b in craft_sim.bases().values()}, datetime.now(timezone.utc)
    need = {market.shape(t).lstrip("+"): float(re.search(r"\d+", t)[0]) for t in lines.split(",") if t}
    return [x | {"base": base, "aged": False} for x in on_sale(pool) if x["features"].get("dps") and not x["corrupted"] and finished(x) and kinds.get(x["base"]) == kinds[base] and (now - x["time"]).total_seconds() < DAYS * 86400
            and all(x["features"].get(k) == v for k, v in need.items())]


@lru_cache(None)
def counted(base: str, pool: str, lines: str) -> tuple[list[list[float]], str]:
    """The share of an ask that is counted, so that the page's price for a weapon is the finder's (craft_market.Pricer): ([[ask, its share]], how sure that is, in words). The page reads the asks of today's cheapest,
    which it also shows, and these shares turn them into what one sells for. Never above market.UNDER of the ask. Until 2027-01-02 the page had a rule of its own, from other sales, and the two disagreed."""
    like, asks = finished_like(base, pool, lines), asked(base, pool, lines)[0]
    how = market.sure(base)["words"]
    if not asks or not like:
        return [[1, market.paid(base)["counted"]]], how
    pricer = market.Pricer(base, on_sale(pool))
    worth = sorted((x["features"]["dps"], pricer.item(x)[0]) for x in like)
    points: dict[float, float] = {}
    for dps, *_ in asks:
        near = [v for d, v in worth if abs(d / dps - 1) <= BESIDE] or [min(worth, key=lambda p: abs(p[0] - dps))[1]]
        ask = line(asks, dps)
        points[round(ask, 2)] = round(min(statistics.median(near) / ask, market.UNDER), 4)
    return [[a, s] for a, s in sorted(points.items())], how


def can(r: dict) -> bool:
    """Whether a craft is one of these: a weapon that sells by its damage, from a rare start or one an essence makes rare. Every step is chosen anew, so steps of the finder's that aren't weighed here don't matter."""
    return any(p.get("dps") for p in r["places"]) and (r["start_rarity"] == "rare" or "Essence" in (r["places"][0]["use"] or ""))


def work_out(made: dict, r: dict, tries: int = 4000, **more) -> dict:
    """{"calc", "sums", "needs", "ends"} and, asked for with more, "plan" or "said": from r as the finder saved it and the page's craft as craft_page.page() began it."""
    cost, first = craft_sim.material_prices()["div"], r["places"][0]
    begin, want = None, {market.shape(w): w for w in made["buy"]["want"]}   # the weakest one the page lets the owner buy, not the example the finder had
    if r["start_rarity"] == "magic":
        pool = craft_sim.pool(craft_sim.bases()[r["base"].lower()]["pool"])
        line = pool["mods"][pool["essences"][first["use"]][0]]
        begin = {"use": first["use"], "cost": cost[first["use"]], "text": line["text"], "side": int(line["side"] == "suffix")}
    ends = sorted((p["rolled"] and [[d, v] for d, v in p["rolled"]] or [[p["dps"], p["sells"]]] if p.get("rolled") else [[p["dps"], p["sells"]]]) for p in r["places"] if not p.get("use") and p.get("dps"))
    curve: list[list[float]] = []
    for d, v in sorted(x for l in ends for x in l):
        curve.append([round(d), round(max(v, curve[-1][1] if curve else 0), 2)])
    calc = {"steps": steps(), "lords": lords(), "curve": curve, "asks": asks(r), "under": counted(r["base"], r["pool"], levels(first["lines"]))[0], **beyond_asks(r["base"], r["pool"], levels(first["lines"])),
            "levels": levels(first["lines"]), "start": [[want.get(market.shape(x["text"]), x["text"]).replace("\n", " / "), int(x["side"] == "suffix"), int(bool(x["locked"]))] for x in first["lines"]], "first": begin}
    done = subprocess.run(["node", str(RUN)], input=json.dumps({"craft": made, "sim": str(craft_sim.exported(craft_sim.bases()[r["base"].lower()]["pool"])), "calc": calc, "tries": tries, **more}), capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise SystemExit(f"{r['craft']} couldn't be worked out: {done.stderr[-1500:]}")
    return json.loads(done.stdout)


def worth_paying(r: dict, sums: dict, weaker: list[list[float]], main: float, limit: float) -> list[list[float]]:
    """[[average damage the start's line adds, the most to pay, average profit at that price, how many lose money at it, what it costs in all 9 times out of 10]], best first. Most starts on sale have a weaker line than the example's, and pay too, for less: the limit leaves half of
    what an ordinary one brings, as the page's own does."""
    main = math.floor(main)
    loses = lambda nets, most: round(sum(x < most for x in nets) / len(nets), 2)  # noqa: E731
    top, rows = 0.0, [[main, round(limit, 1), round(sums["sure"] + r["start_cost"] - limit, 1), loses(sums["nets"], limit), round(sums["bad"] - r["start_cost"] + limit, 1)]]
    for a, mean, middle, nets, paid in weaker:
        most = math.floor(10 * min(limit, 0.5 * (middle + min(r["start_cost"], middle)))) / 10
        if most < max(0.3, 0.15 * limit) or mean - most < PAYS:
            break
        if main - a < 5:
            continue
        most = min(most, rows[-1][1])
        if len(rows) > 1 and most >= 0.8 * top:   # as good as the row's best: one row, at the lower of the two. Held beside the row before it alone, they crept together, and one of 129 was told 3.5 where the check said 5.5 (2027-01-01)
            rows.pop()
        else:
            top = most
        rows.append([a, most, round(min(mean - most, rows[-1][2]), 1), loses(nets, most), round(most + paid, 1)])
    return rows


def by_one_rule(rows: list[list[float]], others: list[list[float]], rule: tuple[float, float] | None = None) -> list[list[float]]:
    """The table with every price by the rule of its first row: as much as leaves the same profit for each div paid, and loses money no more often. A rule for each row made the page refuse one of 146 at 9 div
    and take one of 117 at 7, which earned half, while 116 was worth 5 (2027-01-02)."""
    first, paid0, left, loses, _ = rows[0]
    share, loses = rule or (left / paid0, loses)   # rule: another table's, as (profit for each div paid, how often one may lose)
    def row(a: float, mean: float, nets: list[float], paid: float) -> list[float]:
        most = math.floor(10 * min(mean / (1 + share), sorted(nets)[int(loses * (len(nets) - 1))])) / 10
        return [a, most, round(mean - most, 1), round(sum(x < most for x in nets) / len(nets), 2), round(most + paid, 1)]
    if rule and (same := min(others, key=lambda x: abs(x[0] - first), default=None)):   # the row it starts from goes by that rule too
        first, rows = same[0], [row(same[0], same[1], same[3], same[4])]
        paid0 = rows[0][1]
    up, down = [rows[0]], []
    for a, mean, _, nets, paid in sorted(x for x in others if x[0] > first):   # upwards
        x = row(a, mean, nets, paid)
        if a - up[0][0] >= 5 and x[1] >= 1.05 * up[0][1]:   # a row for each ten: with wide ones 139 was worth 7 and 140 was worth 11
            up.insert(0, x)
    top = paid0
    for a, mean, _, nets, paid in sorted((x for x in others if x[0] < first), reverse=True):   # downwards
        x = row(a, mean, nets, paid)
        if first - a < 5:
            continue
        if x[1] < max(0.3, 0.15 * paid0) or x[2] < PAYS:
            break
        x[1] = min(x[1], (down or up)[-1][1])
        if down and x[1] >= 0.9 * top:   # nearly as good as the row's best: one row, at the lower of the two
            down.pop()
        else:
            top = x[1]
        down.append(x)
    return up + down


def for_batch(rows: list[list[float]], others: list[list[float]], batch: dict) -> list[list[float]]:
    """The table with a row that lets the player buy the bases the batch counts. Without it the page said make six, and refused three of them for their price: for one alone the most to pay leaves half of
    what an ordinary one brings, and a batch counts by what it makes together. others: bases weaker and stronger than the example. By the weaker ones alone a batch of 91 was worked out as one of 50, and the table took a loss for its rule (2027-01-02)."""
    least, most = batch["lines"][-1] - 1, batch["start"]   # the lines are rounded
    near = max((x for x in others if x[0] <= least), key=lambda x: x[0], default=None)
    if not near or any(a <= least and m >= most for a, m, *_ in rows):
        return rows
    _, mean, _, nets, paid = near
    return [x for x in rows if x[0] > least and x[1] > most] + [[least, most, round(mean - most, 1), round(sum(v < most for v in nets) / len(nets), 2), round(most + paid, 1)]] + [x for x in rows if x[0] < least and x[1] < most]


def started(r: dict, text: str) -> dict:
    """r with this line for the damage line of its start."""
    first = r["places"][0]
    return r | {"places": [first | {"lines": [x | {"text": text} if average([x]) else x for x in first["lines"]]}, *r["places"][1:]]}


def bought(made: dict, text: str) -> dict:
    return made | {"buy": made["buy"] | {"want": [text if average([{"text": w}]) else w for w in made["buy"]["want"]]}}


def starts(r: dict) -> list[tuple[float, float, str, str]]:
    """Magic ones of the base with its +levels and one line of an element, on sale in the hours before the newest was seen: (average damage, div, when seen, its line). One seen the day before and not since has most often been bought."""
    want, out = levels(r["places"][0]["lines"]), []
    for x in on_sale(r["pool"]):
        if x["base"] == r["base"] and not x.get("gone") and int(x["ilvl"]) >= r["item_level"] and not x["corrupted"]:
            lines = own_lines(x, r["pool"])
            if len(lines) == 2 and levels(lines) == want and (a := average(lines)):
                out.append((a, x["div"], x["time"].strftime("%Y-%m-%dT%H:%MZ"), next(y["text"] for y in lines if average([y]))))
    newest = max((prices.when(x[2]) for x in out), default=None)
    return [x for x in out if (newest - prices.when(x[2])).total_seconds() < LATELY * 3600]


def average(lines: list[dict]) -> float:
    """The average damage of an element that the lines add."""
    return sum((float(m[1]) + float(m[2])) / 2 for x in lines if (m := re.match(r"Adds ([\d.]+) to ([\d.]+) (?:Fire|Cold|Lightning) Damage$", x["text"])))


def search(r: dict, least: float, most: dict) -> str | None:
    """The trade search for all of worth_paying's rows at once: cheapest first, and the page's table says what to pay for each."""
    lines = " | ".join(f"Adds {least:.0f} to {least:.0f} {k} Damage" for k in ("Fire", "Cold", "Lightning"))
    a = trade_link.parser().parse_args([r["base"], "--rarity", r["start_rarity"], "--max-price", f"{most['amount']} {most['unit']}", "--change", "--filter", f"ilvl={r['item_level']}:", "--mod", levels(r["places"][0]["lines"]), "--group", f"1 of {lines}"])
    a.league = trade_link.default_league()
    try:
        return trade_link.link(trade_link.build(a)[0], a.league)
    except (trade_link.NotFound, OSError):
        return None


def spaced(rows: list[list[float]], by: int = 20) -> set[float]:
    """The rows of a table that stand at least so far apart: between two of them the page takes what lies between."""
    out = [rows[0][0]]
    for x in rows[1:]:
        if out[-1] - x[0] >= by:
            out.append(x[0])
    return set(out)


def allowed(rows: list[list[float]], a: float) -> float:
    """The most to pay for one of this average damage, as the page's own along() in lookup.js reads it off the table."""
    i = next((i for i, x in enumerate(rows) if a >= x[0]), None)
    if i is None:
        return 0.0
    if not i:
        return rows[0][1]
    low, high = rows[i], rows[i - 1]
    return math.floor(10 * (low[1] + max(high[1] - low[1], 0) * (a - low[0]) / (high[0] - low[0])) + 1e-6) / 10


def one_more(r: dict) -> tuple[str, dict]:
    """(its +levels with the first one higher, r with them)."""
    first, lv = r["places"][0], levels(r["places"][0]["lines"])
    up = re.sub(r"\+(\d+)", lambda m: f"+{int(m[1]) + 1}", lv, count=1)
    return up, r | {"places": [first | {"lines": [x | {"text": up} if x["text"] == lv else x for x in first["lines"]]}, *r["places"][1:]]}


def one_level_more(made: dict, r: dict, table: list[list[float]] = ()) -> dict | None:
    """The same craft from a base with one +level more, which the page follows at prices of its own: {"levels", "calc", "table", "cost", "link", "said", "rests": a row for what the craft rests on}, or None where none on sale
    makes more. Every reader found such bases on sale, and a page that only named them was no use (2027-01-02)."""
    lv, other = levels(r["places"][0]["lines"]), one_more(r)[1]
    up = one_more(r)[0]
    some = starts(other) if up != lv else []
    if not some or not asks(other):
        return None
    better = sorted({min((x for x in some if x[1] <= y[1]), key=lambda x: -x[0]) for y in some}, key=lambda x: x[1])[:3]   # nothing cheaper is as strong
    want = lambda x: bought(made, x[3]) | {"buy": made["buy"] | {"want": [x[3], up]}, "cost": x[1]}  # noqa: E731
    with ThreadPoolExecutor(WIDE) as pool:
        outs = list(pool.map(lambda x: work_out(want(x), started(other, x[3]) | {"start_cost": x[1]}, 1000), better))
    x, out = max(zip(better, outs, strict=True), key=lambda p: p[1]["sums"]["sure"])
    s = out["sums"]
    if s["sure"] <= made["sure"]:
        return None
    half = s["middle"] + x[1]   # what an ordinary one brings before the base's own price: the limit leaves half of it, as for the craft itself
    limit = round(max(x[1], 0.5 * (half + min(x[1], half))), 1)
    # Its prices go by the same rule as those of the craft itself: by one of its own, a base that brought twice as much had nearly the same limit (2027-01-02).
    rule = (min(x[2] / x[1] for x in table), max(x[3] for x in table)) if table else None
    rows = by_one_rule(worth_paying(other | {"start_cost": x[1]}, s, out["weaker"] or [], x[0], limit), (out["weaker"] or []) + (out["stronger"] or []), rule)
    rows = [x for i, x in enumerate(rows) if not i or i == len(rows) - 1 or x[0] in spaced(rows)]
    pay = [y for y in some if y[1] <= allowed(rows, y[0])]
    said = f"{len(pay)} of the {len(some)} seen on sale {'is' if len(pay) == 1 else 'are'} cheap enough" + (f", such as {x[3]} at {x[1]:.3g} div." if x in pay else ".")
    return {"levels": up, "line": x[3], "sure": round(s["sure"], 4), "calc": out["calc"], "table": rows, "cost": x[1], "said": said, "link": search(other, rows[-1][0], {"amount": math.ceil(rows[0][1]), "unit": "divine"}),
            "rests": ["one level more", "worked out", f"{len(some)} with {up} on sale. The best of them, {x[3]} at {x[1]:.3g} div: {s['sure']:+.1f} div on average, {s['middle']:+.1f} usually, and {s['loses']:.0%} lose."]}


def onto(made: dict, r: dict, buy) -> dict:
    """The page's craft with every figure from here. Its places go: the page works out the item in hand."""
    out, cost = work_out(made, r), craft_sim.material_prices()["div"]
    s, first = out["sums"], made["places"][0]
    limit = buy(r | {"sure": s["sure"], "typical": s["middle"]}, cost["Chaos Orb"])
    listed, batch = {}, None
    if out["weaker"]:
        limit["table"] = rows = worth_paying(r, s, out["weaker"], average([{"text": x} for x in limit["want"]]), limit["most"]["amount"] * {"divine": 1, "chaos": cost["Chaos Orb"]}.get(limit["most"]["unit"], cost["Exalted Orb"]))
        some = [x for x in starts(r) if x[1] <= allowed(rows, x[0])]
        listed = {"listed": len(some), "seen": max(x[2] for x in some)} if some else {"listed": 0}
        brings = sorted([[a, m] for a, m, *_ in out["weaker"] + out["stronger"]] + [[average([{"text": x} for x in limit["want"]]), s["sure"] + made["cost"]]])
        if batch := together(r, made, brings, made["sells"]):
            limit["table"] = rows = for_batch(rows, out["weaker"] + out["stronger"], batch)
            limit["most"] = max(limit["most"], {"amount": math.ceil(batch["start"]), "unit": "divine"}, key=lambda m: m["amount"] * {"divine": 1, "chaos": cost["Chaos Orb"]}.get(m["unit"], cost["Exalted Orb"]))
            some = [x for x in starts(r) if x[1] <= allowed(rows, x[0])]
            listed = {"listed": len(some), "seen": max(x[2] for x in some)}
        limit["table"] = rows = by_one_rule(rows, out["weaker"] + out["stronger"])
        if rows[0][1] > limit["most"]["amount"] * {"divine": 1, "chaos": cost["Chaos Orb"]}.get(limit["most"]["unit"], cost["Exalted Orb"]):   # the search has to show the strongest ones too
            limit["most"] = {"amount": math.ceil(rows[0][1]), "unit": "divine"}
        some = [x for x in starts(r) if x[1] <= allowed(rows, x[0])]
        listed = {"listed": len(some), "seen": max(x[2] for x in some)} if some else {"listed": 0}
        if some:   # every figure is for one that can be bought: the middle one of them by what it brings, not the finder's example, which may be better than any on sale
            mid = sorted(some, key=lambda x: line(brings, x[0]) - x[1])[len(some) // 2]
            own, out_best = started(r, mid[3]) | {"start_cost": mid[1]}, out
            made = made | {"cost": round(mid[1], 4), "example": [round(mid[0]), round(mid[1], 2)]}
            out = work_out(bought(made, mid[3]), own)
            out["needs"] += [[n, 0.0, 0, 0] for n, *_ in out_best["needs"] if n not in {x[0] for x in out["needs"]}]   # what only a better start asks for is named too
            s = out["sums"]
        limit["link"] = search(r, rows[-1][0], limit["most"]) or limit["link"]
    many = asked(r["base"], r["pool"], levels(r["places"][0]["lines"]))[1]
    mine = [["start price", "market", f"the middle one of the {listed.get('listed', 0)} on sale that pay, by what each makes over its price"] if made.get("example") else ["start price", "market", "what the cheapest as good asks"],
            ["sale price", "market", f"from {many} with the same +levels seen on sale in the last {DAYS} days. {counted(r['base'], r['pool'], levels(r['places'][0]['lines']))[1]}"],
            *([["a lord’s omen", "assumed", "all three lines it offers are that lord’s: the omen’s text promises one of them"]] if out["calc"]["lords"] else []),
            ["the profit", "worked out", f"{len(out['ends']):,} crafts played by the steps this page gives, give or take {2 * s['error']:.1f} div. {s['top']:.0%} of the income comes from ones sold at 50 div or more" + (f", {s['beyond']:.0%} from ones stronger than any on sale" if s["beyond"] > 0.005 else "")]]
    keep = [b for b in made["rests"] if b[0] not in ("sale price", "dearer than anything listed", "start price", "why it stops with room left") and not b[0].startswith(("a last step", "sanctifying", "going on"))]
    row = one_level_more(made | {"sure": s["sure"]}, r, (limit.get("table") or [])[:3]) if r["start_rarity"] == "magic" else None
    if row:
        mine.append(row.pop("rests"))
    if batch:   # what to have ready and what comes out are for the bases that are really bought: better ones than the middle one get other steps (a bone's second look for 15% of them, and for nearly all of the best: seen by a reader who made four, 2027-01-01)
        rare = [x for x in out["needs"] if x[0] not in {y[0] for y in batch["needs"]}]
        out |= {"needs": batch.pop("needs") + [[x[0], 0.0, 0, 0] for x in rare], "ends": batch.pop("ends")}
        s = s | {"uses": batch.pop("uses")}
    day = s["sure"] * min(made["sells"], 10, listed.get("listed") or 10)
    return made | {k: round(s[k], 4) for k in ("sure", "middle", "loses", "lost", "spent", "bad", "worst", "brings")} | {"profit": round(s["sure"], 4), "day": round(min(day, s["sure"] * made["day"] / max(made["sure"], 0.01) if made["day"] else day), 4), "uses": round(s["uses"]), "third": None if made["third"] is None else round(s["third"], 2),
                   "backed": round(1 - s["beyond"], 4), "needs": made["needs"] | {"orb": cost.get("Artificer's Orb"), "list": [[n, a, b, cost.get(n), c] for n, a, b, c in out["needs"] if a >= 0.05], "rare": [[n, cost.get(n)] for n, a, _, _ in out["needs"] if a < 0.05], "rounds": None},
                   "rests": mine + keep, **listed, "priced": listed.get("seen") or made["priced"], "batch": batch, "buy": limit, "places": [first | {"to": [], "beside": ""}], "ends": out["ends"], "calc": out["calc"], "up": row}


@lru_cache(None)
def beyond_asks(base: str, pool: str, lines: str) -> dict:
    """What the asks alone don't say, {"low": [[damage per second, what it sells for]] of those weaker than any on sale: what three own ones or more of about that damage brought in the middle, or else the finder's price, "beside": {"full", "times": [[damage per second, so many times as
    much]]} for a line of damage that the site's number leaves out}. Without the first, every weak staff stood at the weakest ask; without the second, the page told the owner to reroll a line that doubled a sale (2027-01-02)."""
    like, asks = finished_like(base, pool, lines), asked(base, pool, lines)[0]
    if not like or not asks:
        return {"low": [], "beside": None}
    pricer, one = market.Pricer(base, on_sale(pool)), like[0] | {"marks": ()}
    need = {market.shape(t).lstrip("+"): float(re.search(r"\d+", t)[0]) for t in lines.split(",") if t}
    worth = lambda dps, more=(): pricer.item(one | {"features": need | {"dps": float(dps)} | dict(more)})[0]  # noqa: E731
    own = [(x["features"]["dps"], x["div"]) for x in sales.rated() if x["div"] and x["features"].get("dps") and sales.classes().get(x["base"]) == sales.classes().get(base) and all(x["features"].get(k) == v for k, v in need.items())]
    low, steps = [], [asks[0][0] * (0.5 + k / 20) for k in range(10)]
    for d in steps:
        near = [v for x, v in own if abs(x / d - 1) <= NEAR]
        low.append([round(d), round(max(statistics.median(near) if len(near) >= 3 else worth(d), low[-1][1] if low else 0.0), 2)])
    strong = range(50 * round(asks[0][0] / 50), 1301, 50)
    times = [[d, round(min(TIMES, max(1.0, worth(d, [(line_worth.BESIDE, FULL)]) / (worth(d) or 1))), 2)] for d in strong]
    return {"low": low, "beside": {"full": FULL, "times": times} if any(t > 1 for _, t in times) else None}


@lru_cache(None)
def doubles(pool: str) -> list[dict]:
    return market.doubles(craft_sim.pool(pool)["mods"])


def needs_of(best: list, played: dict) -> dict[str, list]:
    """What an item of these bases takes: {name: [name, on average, 9 times out of 10, at most]}."""
    used: dict[str, list[list[float]]] = {}
    for x in best:
        for name, *row in played[round(x[0] / 5)]["needs"]:
            used.setdefault(name, []).append(row)
    return {name: [name, round(sum(x[0] for x in l) / len(best), 2), max(x[1] for x in l), max(x[2] for x in l)] for name, l in used.items()}


def together(r: dict, made: dict, brings: list[list[float]], day: float) -> dict | None:
    """Several made at the same time, as the owner makes them: {"n", "cost", "start": the dearest base's price, which counts for every one, "total", "each": the usual batch's profit, for all and for each, "mean": the average for each, "bad": the total that 1 batch in 10
    stays under, "one": what the usual single one makes, "best": the share of all gains that the best fifth of them brings, "loses": how often a single one loses, "third": the average for each if all sell for a third less, "lines": [the bases' damage], "fewer": [[how many, cost, usual total, bad total]] for less money, and "needs", "ends", "uses" of these bases, which onto() gives the page}. As many as are on sale, as sell in SELLS_IN days and as SHARE pays for. None where that isn't two."""
    some, most = starts(r), min(int(day * SELLS_IN), craft_batch.room(r["base"], []))
    found: list[tuple[float, float, list]] = []
    for price in sorted({x[1] for x in some}):
        best = sorted((x for x in some if x[1] <= price and line(brings, x[0]) - price > 0), key=lambda x: x[1] - line(brings, x[0]))[:most]   # by what each costs itself: one at 0.8 was passed over for a hardly better one at 7 (2027-01-02)
        if len(best) > 1:
            found.append((sum(line(brings, x[0]) - price for x in best), price, best))
    if not found:
        return None
    _, price, best = max(found, key=lambda x: x[0])
    with ThreadPoolExecutor(WIDE) as pool:
        near = {round(x[0] / 5): x[3] for x in best}   # lines within a few points of each other bring about the same: one of them is played for all
        sums = dict(pool.map(lambda k: (k, work_out(bought(made, near[k]), started(r, near[k]) | {"start_cost": price}, 1000)), near))
    played, sums = sums, {k: v["sums"] for k, v in sums.items()}
    while len(best) > 1 and (sum(sums[round(x[0] / 5)]["spent"] - made["cost"] + price for x in best) > SHARE or not craft_batch.fits([r["base"]] * len(best), list(needs_of(best, played).values()))):
        best.pop()
    if len(best) < 2:
        return None
    dice, n = random.Random(1), len(best)
    all_ = sorted(sum(dice.choice(sums[round(x[0] / 5)]["nets"]) for x in best) - n * price for _ in range(SHARES_))
    fewer, other = [], random.Random(2)   # the best few of them, for an owner whose money doesn't pay for all
    for k in range(1, n):
        some_ = sorted(sum(other.choice(sums[round(x[0] / 5)]["nets"]) for x in best[:k]) - k * price for _ in range(SHARES_))
        fewer.append([k, round(sum(sums[round(x[0] / 5)]["spent"] - made["cost"] + price for x in best[:k]), 1), round(some_[SHARES_ // 2], 1), round(some_[SHARES_ // 10], 1)])
    ones = sorted(dice.choice(sums[round(x[0] / 5)]["nets"]) - price for x in best for _ in range(SHARES_ // n))
    gains = [max(x, 0) for x in ones]
    mean = lambda k: sum(sums[round(x[0] / 5)][k] for x in best) / n  # noqa: E731
    needs = list(needs_of(best, played).values())
    ends = [dice.choice(played[round(x[0] / 5)]["ends"]) for x in best for _ in range(SHARES_ // n)]
    return {"needs": needs, "ends": ends, "uses": mean("uses"), "n": n, "start": round(price, 2), "cost": round(n * (mean("spent") - made["cost"] + price), 1), "total": round(all_[SHARES_ // 2], 1), "each": round(all_[SHARES_ // 2] / n, 1), "mean": round(mean("sure") + made["cost"] - price, 1),
            "bad": round(all_[SHARES_ // 10], 1), "one": round(ones[len(ones) // 2], 1), "best": round(sum(gains[-len(gains) // 5:]) / (sum(gains) or 1), 2), "loses": round(sum(sum(v < price for v in sums[round(x[0] / 5)]["nets"]) / len(sums[round(x[0] / 5)]["nets"]) for x in best) / n, 2), "third": round(mean("third") + made["cost"] - price, 1), "lines": sorted((round(x[0]) for x in best), reverse=True), "fewer": fewer}


def batch_words(r: dict, b: dict, uses: float | None = None) -> str:
    """A batch in the order the owner needs it: how many, what it all costs, what it usually makes, the bad case, and that a single one isn't safe."""
    return (f"{r['name']}: make {b['n']} together.\n    All {b['n']} cost about {b['cost']:.0f} div, bases included, each base counted at {b['start']:g}, the dearest of them.\n    The usual batch makes {b['total']:.0f} div, {b['each']:.1f} for each. "
            f"1 batch in 10 makes less than {b['bad']:.0f}.\n    A few good ones carry it: the best fifth bring {b['best']:.0%} of all that is gained. The usual single one makes {b['one']:.1f}, and {b['loses']:.0%} lose money. If all sell for a third less, each makes {b['third']:.1f} on average.\n    The bases' lines average {', '.join(map(str, b['lines']))} damage. All {b['n']} and what they take fit in one inventory."
            + (f"\n    Very fast: it counts as a whole, and {craft_batch.rule('total'):.0f} div for the usual batch is enough." if craft_batch.fast(uses) else ""))


def own_lines(x: dict, pool: str) -> list[dict]:
    """A listing's own lines for the page's sums. The site shows a line of two parts as two: market.lines() puts most together, and an item holds one line of a bone, so two of those go together too."""
    out: list[dict] = []
    for y in market.lines(x, doubles(pool)):
        bone = y["made"] == market.MARKS["D"]
        same = next((z for z in out if z["side"] == y["side"] and bone and z["bone"]), None)
        if same:
            same["text"] += " / " + y["text"].replace("\n", " / ")
        else:
            out.append({"text": y["text"].replace("\n", " / "), "side": y["side"], "locked": bool(y["locked"]), "bone": bone})
    return out


def steps() -> list[dict]:
    cost = craft_sim.material_prices()["div"]
    return [{"use": u, "kind": k, "cost": round(cost[u], 5), "omen": o, "omenCost": round(cost[o], 5) if o else 0, "echoCost": round(cost.get(ECHO, 0), 5) if k == "bone" else 0} for u, k, o in STEPS if u in cost and (not o or o in cost)]


def lords() -> list[list]:
    """[[omen, its lord, div]]: with one, a reveal offers that lord's lines only."""
    cost = craft_sim.material_prices()["div"]
    return [[o, lord, round(cost[o], 5)] for o, lord in craft_rules.LORDS.items() if o in cost]


def scan(hours: float, kinds: list[str]) -> list[dict]:
    """Every weapon with +levels or a damage line seen on sale in the last hours, magic or rare, and what the best way on from it makes of it: [{"gain", "middle", "loses", "price", "worth", "now", "go"}],
    best first by the lower of average and usual result.
    A magic one gets its attack speed by essence first. Prices: only what asks allow, so a slot with few listings of its +levels isn't looked at."""
    import craft_page
    now, by, out = datetime.now(timezone.utc), {}, []
    bases = {b["name"]: b for b in craft_sim.bases().values() if b.get("rate")}
    for x in listings.saved(None):
        b = bases.get(x["base"])
        if not b or x["gone"] or not x["div"] or (now - x["time"]).total_seconds() > hours * 3600 or kinds and b["pool"] not in kinds or listings.stats_of(x).get("corrupted"):
            continue
        if "{P" not in x["mods"] and "{S" not in x["mods"]:
            continue
        lines = own_lines(x, b["pool"])
        lv = ",".join(sorted(y["text"] for y in lines if MELEE in y["text"]))
        found, many = asked(b["name"], b["pool"], lv)
        if many >= MANY:
            if max(sum(y["side"] == s for y in lines) for s in ("prefix", "suffix")) > 3:
                continue
            if not lv and not any(y.get("flat") or re.search("increased Physical Damage|Adds .* Damage", y["text"]) for y in lines):   # without +levels it sells by its damage alone
                continue
            rarity = "magic" if len(lines) < 3 and all(sum(y["side"] == s for y in lines) < 2 for s in ("prefix", "suffix")) else "rare"
            by.setdefault((b["name"], lv, min(int(x["ilvl"]), 82)), []).append({"lines": lines, "rarity": rarity, "price": x["div"], "seen": x["time"].strftime("%Y-%m-%dT%H:%MZ")})
    tasks = []
    for (base, lv, ilvl), items in by.items():
        b = bases[base]
        tasks.append({"base": base, "level": ilvl, "levels": lv, "weapon": craft_page.weapon({"base": base, "places": [{"dps": 1}]}), "asks": asked(base, b["pool"], lv)[0], "under": counted(base, b["pool"], lv)[0], **beyond_asks(base, b["pool"], lv), "items": items, "sim": str(craft_sim.exported(b["pool"]))})
    haste = craft_sim.material_prices()["div"]["Greater Essence of Haste"]
    run = lambda part: json.loads(subprocess.run(["node", str(RUN)], input=json.dumps({"scan": part, "steps": steps(), "lords": lords(), "haste": haste}), capture_output=True, text=True, encoding="utf-8", check=True).stdout)  # noqa: E731
    with ThreadPoolExecutor(WIDE) as pool:
        for got in pool.map(run, [tasks[i::WIDE] for i in range(WIDE)]):
            out += got
    return sorted(out, key=lambda x: (-min(x["gain"], x.get("middle", x["gain"])), -x["gain"]))


def told(r: dict) -> str:
    """The whole craft in words, from the same sums as its page."""
    import craft_page
    import prices
    c = craft_page.page([r | {"sure": min(r["profit"], r["promised"] or 0), "sure_day": r["sells_day"] * min(r["profit"], r["promised"] or 0)}], [], prices.Book().rate("c"))["crafts"][0]
    now = next((t for t, *_ in c["calc"]["start"] if average([{"text": t}])), None) if c.get("example") else None
    got, n = work_out(json.loads(json.dumps(bought(c, now) if now else c)), started(r, now) if now else r, 0, plan=True), lambda x: f"{x:.0f}" if abs(x) >= 10 else f"{x:.1f}"
    shown, out = c["calc"]["asks"], [c["name"], f"    {c['id']}"]
    bad = f"; 1 in 10 loses {n(-c['lost'])} or more" if c["lost"] < 0 else ""
    out.append(f"    {c['length'].capitalize()}, {c['uses']} materials used on average. {n(c['sure'])} div profit a craft on average, {n(c['middle'])} in the middle. {c['loses']:.0%} lose money{bad}. It costs {n(c['spent'])} on average with the base, {n(c['bad'])} or less 9 times out of 10, and sells for {n(c['brings'])} on average.")
    if c["third"] is not None:
        out.append(f"    Unproven: the prices come from listings. If all of them sell for a third less, each craft makes {n(c['third'])} div.")
    out += [f"    {c['buyer']}", "", f"Buy: {c['rarity']} {c['base']}, item level {c['level']} or higher, not corrupted, with " + (", ".join(w for w in c["buy"]["want"] if "Level of" in w) + f" and added Fire, Cold or Lightning Damage. Every figure here is for one that averages {c['example'][0]} at {n(c['example'][1])} div, the middle one of the {c['listed']} on sale that pay, last seen {c['seen']}." if c.get("example") else "; ".join(w if "Level of" in w else w + " or better" for w in c["buy"]["want"]) + f". About {n(c['cost'])} div, never more than {c['buy']['most']['amount']} {c['buy']['most']['unit']}. {c['listed']} like it listed, last seen {c['seen']}."),
            *(["     What to pay, by what the added damage averages: " + "; ".join(f"{x:.0f} or more, at most {most:g} div, then {left:+g} div on average and {lose:.0%} lose money, all costs {all_:g} div or less 9 times out of 10" for x, most, left, lose, all_ in c["buy"]["table"]) + "."] if c["buy"].get("table") else []),
            "", (f"Have ready for all {k}: " if (k := (c["batch"] or {}).get("n", 1)) > 1 else "Have ready: ") + "; ".join(f"{max(b, 1) if k == 1 else max(1, math.ceil(k * a + ((1 if each < 0.3 else 0.4) * math.sqrt(k * a) if a != most else 0)))} {name} ({each:.3g} div each)" for name, a, b, each, most in c["needs"]["list"] if each is not None)
            + (". That is enough 9 times out of 10." if k == 1 else ".") + (" Only when a step asks for it: " + "; ".join(f"{name} ({each:.3g} div)" for name, each in c["needs"]["rare"] if each is not None) + "." if c["needs"].get("rare") else ""),
            "", "What it ends as:"]
    marks = [0, 1, 5, 10, 20, 50, 100, 200, 500, 1e9]
    for low, high in zip(marks[-2::-1], marks[:0:-1]):
        part = [e for e in c["ends"] if low <= e[1] < high]
        if part:
            out.append(f"    {len(part) / len(c['ends']):6.1%}  sells for {n(sum(v for _, v in part) / len(part))} div on average, about {sum(d for d, _ in part) / len(part):.0f} damage per second")
    out += ["", f"How a finished one is priced: by its damage per second at 20% quality with an iron rune in every socket, with {c['calc']['levels']}. It goes by what the cheapest ones about as strong ask: {counted(r['base'], r['pool'], levels(r['places'][0]['lines']))[1]}. Those cheapest ones now (damage per second, div, base):",
            "    " + "; ".join(f"{d} {v:g} {b}" for d, v, b in shown), "", "The steps, on an example. The page works out every step again from the lines the player's own item has, so each item gets its own.", got["plan"], "", "Where the numbers come from:"]
    out += [f"    {a} ({b}): {w}" for a, b, w in c["rests"]]
    return "\n".join(out)


def main() -> int:
    import craft
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("craft")
    p.add_argument("--item", type=Path, help="a file with the copied item")
    p.add_argument("--hours", type=float, default=24, help="with scan: seen on sale in so many hours")
    p.add_argument("--kind", nargs="+", default=[], help="with scan: only these pools, such as spears")
    p.add_argument("--most", type=int, default=25)
    a = p.parse_args()
    if a.craft == "scan":
        for x in scan(a.hours, a.kind)[:a.most]:
            print(f"{x['gain']:6.1f} div on average, {x.get('middle', x['gain']):.1f} usually, loses {x.get('loses', 0):.0%}, on a {x['rarity']} {x['base']} (level {x['level']}) at {x['price']:.3g}: worth {x['worth']:.1f}, sold now {x['now']:.1f}. {x['go']}\n        {'; '.join(y['text'] + (' (fractured)' if y['locked'] else '') + (' (bone)' if y['bone'] else '') for y in x['lines'])}. Seen {x['seen']}")
        return 0
    r = craft.route(a.craft)
    if not can(r):
        raise SystemExit("this isn't a weapon that sells by its damage: python tools/craft.py show " + a.craft)
    if a.item:
        import craft_page
        made = craft_page.page([r | {"sure": 1.0, "sure_day": 1.0}], [], 1.0)["crafts"][0]
        print(work_out(made, r, 0, item=a.item.read_text(encoding="utf-8"))["said"])
    else:
        print(told(r))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
