#!/usr/bin/env python3
"""The way from nothing to a Mirror of Kalandra: which saved crafts to make at which amount of money, and how long it takes. Worked out by playing it many times.

  python tools/money_route.py plan [--hours 7] [--runs 300]   play the route with today's saved crafts and mirror price, and save it
  python tools/money_route.py show                                  the newest saved route: stages, crafts, days
  python tools/money_route.py drop --why "<why>"                    the newest route is wrong or not wanted: nothing shows it again
  python tools/money_route.py page                                  zero-to-mirror/route.json for the owner's app, made from the newest route

Crafts come from craft_run (tools/craft.py find), stages and tips from schema/craft.sql (route_stage, route_tip), prices in tips from the exchange. Each day the money
at hand buys the crafts worth most whose bad luck (1 try in 10) takes no more than half of it, and the hours left are farmed. A craft nobody sold yet counts for
what stays when its items sell for a third less. What can be made a day is limited by its starts, its buyers (the owner's own sales a day where there are any) and
the hours. What farming brings an hour and the gear it takes are in route_stage. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import secrets
import statistics
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone

import craft
import craft_page
import craft_rules
import metrics
import mods
import paths
import prices
import records
import value_model

SOLD = 0.6         # share of what is up that sells in a day, at a price made to sell fast: 64 of 113 of the owner's did
CUT = 0.85         # what a day unsold does to the price
RISK = 0.5         # the most of the money at hand that one try's bad luck may take
POOL_DAY = 3       # the most of one pool of buyers a day, unless the owner really sold more
BASES_DAY = 6      # different bases in a day
CRAFT_HOURS = 0.2  # one item: finding its start, making it and listing it. A judgement
CAMPAIGN = 10.0    # hours before the exchange and the maps are open: a judgement
START = 4.0        # what the campaign's spare gems, runes and bones bring: a judgement
HOURS = 7.0        # played in a day
GUESS_FROM = 300   # a craft whose price is mostly beyond what is listed waits for this much money, one a day
WORTH = 0.1        # a craft that makes less than this in a day isn't worth the clicks
ITEM = 0.5         # nor is a try that makes less than this
DAYS = 150
HIS = {"mirror": 2000.0, "share": 2.0}   # XTheFarmerX's run from nothing, 18 to 26 December 2026: what a mirror cost then, and his gloves sold to viewers at two to four times what equal ones asked
MIRROR = "Mirror of Kalandra"
SHOWN = 5          # crafts listed for a stage


def crafts() -> list[dict]:
    """The newest run of each craft worth making, with `value`, what one try counts for: craft.careful, so without own sales its items sell for a third less.
    a_day: a kind of start that three saved listings offer is on sale every day, so its buyers are the limit."""
    newest: dict[str, dict] = {}
    for r in craft.best(most=10000, state="any"):   # a craft found with two sizes of bank: the newer one
        if r["craft"] not in newest or r["at"] > newest[r["craft"]]["at"]:
            newest[r["craft"]] = r | {"value": r["careful"], "a_day": r["sells_day"]}
    return sorted((r for r in newest.values() if r["value"] >= ITEM and r["value"] * r["a_day"] >= WORTH and not (r["proof"] != "sales" and anybody(r))), key=lambda r: -r["value"])


def anybody(r: dict) -> bool:
    """Whether what mostly comes out differs from the start by a line only an essence or alloy gives. Any buyer can add that himself, so the price model's word for its worth isn't enough."""
    con, pool = records.connect("craft-runs"), r["pool"]
    of = lambda n: [t.replace("\n", " / ") for t, in con.execute("select text from craft_place_line where run = ? and n = ?", (r["id"], n))]   # noqa: E731
    end = con.execute("select n from craft_place where run = ? and use is null order by met desc limit 1", (r["id"],)).fetchone()
    before = {mods.shape(t) for t in of(1)}
    new = [k for t in of(end[0] if end else 1) if (k := mods.shape(t)) not in before]
    return any(k not in value_model.rollable(pool) and k not in value_model.special() for k in new)


def one(r: dict, dice: random.Random, share: float) -> tuple[float, float]:
    """(spent, brought) of one try, from the averages, the middle and the bad tenth of the saved run."""
    low = max(r["start_cost"], (r["spent"] - 0.1 * r["spent_bad"]) / 0.9)
    spent = r["spent_bad"] if dice.random() < 0.1 else min(low, r["spent"])
    mean = r["value"] + r["spent"]
    middle = min(max(r["typical"] + r["spent"], 0.05 * mean) * mean / max(r["profit"] + r["spent"], 1e-6), mean)
    wide = math.sqrt(2 * math.log(mean / middle)) if middle < mean else 0.3
    return spent, share * dice.lognormvariate(math.log(mean) - wide * wide / 2, wide)


def played(rows: list[dict], mirror: float, way: dict, dice: random.Random, stages: list[dict]) -> dict:
    """One account's days. way: hours a day, farm (1: farms in the hours left, 0: only until the crafts can start), rise (divines a day adds to the mirror; the orbs farmed rise as much), share (what sales bring).
    {"days": to the mirror or None, "reached": stage -> day, "made": (stage, craft) -> tries, "farmed", "crafted": divines}"""
    bank, geared, up, room, reached, made, farmed, crafted = START, 0.0, [], defaultdict(float), {}, defaultdict(int), 0.0, 0.0
    sold = {r["base"] for r in rows if r["proof"] == "sales"}   # one of an unproven base is made, and more once that one has sold
    first = 1 + int(CAMPAIGN // way["hours"])
    most = {p: max([POOL_DAY] + [r["a_day"] for r in rows if r["buyers_pool"] == p and r["proof"] == "sales"]) for p in {r["buyers_pool"] for r in rows}}
    for day in range(first, DAYS + 1):
        hours = way["hours"] - (CAMPAIGN % way["hours"] if day == first else 0)
        still = []
        for name, price in up:
            if dice.random() < SOLD:
                bank, crafted = bank + price, crafted + price
                sold.add(name)
            else:
                still.append((name, price * CUT))
        up = still
        here = max((s for s in stages if s["from_div"] <= bank), key=lambda s: s["n"])
        if way["farm"] and geared < here["gear"] and bank > here["from_div"] + here["gear"] - geared:
            bank, geared = bank - (here["gear"] - geared), here["gear"]
        ready = [s for s in stages if s["from_div"] <= bank and s["gear"] <= geared]
        rate = max(s["farm_hour"] for s in ready) if way["farm"] or bank < 12 else 0.0
        dearer = 1 + way["rise"] * (day - 1) / mirror
        for r in rows:
            room[r["craft"]] = min(room[r["craft"]] + r["a_day"], max(1.0, 2 * r["a_day"]))
        pool: dict[str, float] = defaultdict(float)
        bases, guesses, waiting = set(), 0, {name for name, _ in up} - sold
        for r in rows:
            guess, base = r["proof"] == "guess", r["base"]
            while (hours >= CRAFT_HOURS and r["value"] > CRAFT_HOURS * rate and room[r["craft"]] >= 1 and pool[r["buyers_pool"]] < min(most[r["buyers_pool"]], max(1, r["sells_day"])) and r["spent_bad"] <= RISK * bank
                   and (base in bases or len(bases) < BASES_DAY) and not (guess and (guesses or bank < GUESS_FROM)) and base not in waiting):
                spent, brings = one(r, dice, way["share"])
                stage = max(s["n"] for s in stages if s["from_div"] <= bank)
                bank, crafted, hours = bank - spent, crafted - spent, hours - CRAFT_HOURS
                up.append((base, brings))
                if base not in sold:
                    waiting.add(base)
                made[stage, r["craft"]] += 1
                room[r["craft"]] -= 1
                pool[r["buyers_pool"]] += 1
                bases.add(base)
                guesses += guess
        bank, farmed = bank + hours * rate * dearer, farmed + hours * rate * dearer
        for s in stages:
            if bank >= s["from_div"]:
                reached.setdefault(s["n"], day)
        if bank >= mirror * dearer:
            return {"days": day, "reached": reached, "made": made, "farmed": farmed, "crafted": crafted}
    return {"days": None, "reached": reached, "made": made, "farmed": farmed, "crafted": crafted}


def varied(mine: list[tuple[float, str]], by: dict[str, dict]) -> list[tuple[float, str]]:
    """One craft for each pool of buyers, the one that made most."""
    seen: set[str] = set()
    return [m for m in mine if not (by[m[1]]["buyers_pool"] in seen or seen.add(by[m[1]]["buyers_pool"]))]


def tables(name: str) -> list[dict]:
    cur = craft_rules.tables().execute(f"select * from {name} order by 1, 2")
    return [dict(zip([c[0] for c in cur.description], r)) for r in cur]


def feed() -> dict[str, float]:
    import exchange_feed
    return {k: v[0] for k, v in exchange_feed.recent(6, prices.LEAGUE)[1].items()}


def risen() -> float:
    """What the mirror gained a day over the last week, in divines, from the exchange."""
    import exchange_feed
    then = exchange_feed.recent(6, prices.LEAGUE, ago=168)[1]
    return max(0.0, (feed()[MIRROR] - then[MIRROR][0]) / 7)


def ways(hours: float, rise: float) -> list[dict]:
    """What is played out: the route, then one thing changed at a time."""
    route = {"hours": hours, "farm": 1, "rise": 0.0, "share": 1.0, "mirror": None}   # mirror: None for today's price
    return [route, route | {"share": 0.7}, route | {"rise": round(rise, 1)}, route | {"farm": 0}, route | {"hours": hours + 5}, route | {"hours": 4.0}, route | HIS]


def told(o: dict) -> str:
    if o["mirror"]:
        return f"{o['hours']:g} hours a day, with what XTheFarmerX had: a mirror at {o['mirror']:,.0f} div and viewers who paid about double"
    return (f"{o['hours']:g} hours a day" + ("" if o["farm"] else ", crafts only") + (f", the mirror {o['rise']:.0f} div dearer every day" if o["rise"] else "") + ("" if o["share"] == 1 else ", sales 30% lower"))


def cmd_plan(a) -> int:
    rows, stages = crafts(), tables("route_stage")
    if not rows:
        raise SystemExit("no saved craft makes money: python tools/craft.py find \"<base>\" first")
    mirror = a.mirror or feed()[MIRROR]
    now = datetime.now(timezone.utc)
    run = f"route@{now:%Y%m%dT%H%M%S}"
    rise = a.rise if a.rise is not None else risen()
    out = {"id": run, "at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "account": a.account, "mirror": mirror, "tries": a.runs, "game_version": "1.0.1", "outlook": [], "picks": []}
    for way in ways(a.hours, rise):
        runs = [played(rows, way["mirror"] or mirror, way, random.Random(f"{way} {n}"), stages) for n in range(a.runs)]
        days = sorted(r["days"] or DAYS + 1 for r in runs)
        out["outlook"].append(way | {"farmed": round(statistics.median(r["farmed"] for r in runs)), "crafted": round(statistics.median(r["crafted"] for r in runs)), "low": days[len(days) // 10], "middle": days[len(days) // 2], "high": days[9 * len(days) // 10], 
                               "never": sum(r["days"] is None for r in runs) / len(runs),
                               "stage_days": " ".join(str(round(statistics.median(r["reached"].get(s["n"], DAYS) for r in runs))) for s in stages)})
        if len(out["outlook"]) == 1:
            count: dict = defaultdict(int)
            for r in runs:
                for k, n in r["made"].items():
                    count[k] += n
            by = {r["craft"]: r for r in rows}
            for s in stages:
                mine = sorted(((n / a.runs, c) for (k, c), n in count.items() if k == s["n"] and n / a.runs >= 0.25), key=lambda x: -x[0] * by[x[1]]["value"])
                out["picks"] += [{"stage": s["n"], "place": i, "craft": c, "run_of_craft": by[c]["id"], "made": round(n, 2), "sure": round(by[c]["sure"], 2), "value": round(by[c]["value"], 2)} for i, (n, c) in enumerate(varied(mine, by)[:SHOWN], 1)]
    metrics.count(crafts=len(rows), days_played=sum(r["middle"] * a.runs for r in out["outlook"]))
    metrics.quality(days=out["outlook"][0]["middle"], days_weak_sales=out["outlook"][1]["middle"])
    path = paths.private("money-routes", f"{now:%Y%m%d-%H%M%S}-{secrets.token_hex(3)}.jsonl")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return cmd_show(a)


DROPPED = "money route dropped"   # the setting that holds the id of a dropped route and why


def cmd_drop(a) -> int:
    """The newest route is wrong or not wanted: nothing shows it again. It stays saved."""
    r = newest()
    records.set_setting(DROPPED, f"{r['id']} {a.why}")
    print(f"dropped the route of {r['at']}. Its crafts stay; a wrong one goes with craft.py withdraw")
    return 0


def newest() -> dict:
    records.connect("money-routes")
    found = craft.asked("select * from money_route order by at desc limit 1")
    if not found:
        raise SystemExit("no route saved yet: python tools/money_route.py plan")
    r, (gone, _, why) = found[0], (records.setting(DROPPED) or "").partition(" ")
    if gone == r["id"]:   # an older one doesn't take its place
        raise SystemExit(f"the newest route was dropped: {why}. python tools/money_route.py plan works out a new one")
    return r | {"picks": craft.asked("select p.*, c.name, c.base, c.start_rarity, c.start_cost, c.spent, c.spent_bad, c.loses, c.proof, c.item_level, c.start_seen, max(c.at) from money_route_pick p "
                                     "join craft_run c on c.id = p.run_of_craft and c.craft = p.craft where p.route = ? group by p.stage, p.place order by p.stage, p.place", (r["id"],)),
                "outlook": craft.asked("select o.*, (select group_concat(day, ' ') from (select day from money_route_day d where d.save = o.save and d.line = o.line and d.n = o.n order by stage)) stage_days "
                                       "from money_route_outlook o where route = ? order by n", (r["id"],))}


def limit(p: dict) -> str:
    """The most to pay for the start: the same number as on the craft's own page."""
    most = craft_page.asked(p["start_cost"] + craft_page.SAFE * p["sure"], prices.Book().rate("c"))
    return f"{most['amount']} {'div' if most['unit'] == 'divine' else most['unit']}"


def cmd_show(a) -> int:
    r, stages = newest(), tables("route_stage")
    print(f"From nothing to a mirror at {r['mirror']:,.0f} div, worked out {r['at']} ({r['tries']} times)")
    for s in stages:
        print(f"\n{s['name']}")
        for p in (p for p in r["picks"] if p["stage"] == s["n"]):
            print(f"  {p['name']}\n    {p['craft']}\n    {p['made']:.1f} tries in this stage, {craft.money(p['sure'])} div each, {craft.money(p['value'])} careful; start {craft.money(p['start_cost'])}, at most {limit(p)}; spends {craft.money(p['spent'])}, "
                  f"1 in 10 over {craft.money(p['spent_bad'])}; loses {p['loses']:.0%}; {craft.PROOF[p['proof']]}")
    print("\nDays to the mirror (1 in 10 faster, the middle, 1 in 10 slower; * not within " + f"{DAYS} days):")
    for o in r["outlook"]:
        star = lambda d: f"{d}" if d <= DAYS else "*"   # noqa: E731
        print(f"  {told(o)}: {star(o['low'])} / {star(o['middle'])} / {star(o['high'])}; stages reached on day {o['stage_days']}; farmed {o['farmed']:,.0f}, crafts {o['crafted']:,.0f} div")
    return 0


def says(text: str, now: dict[str, float]) -> str:
    return re.sub(r"\{([^}]+)\}", lambda m: f"{craft.money(now[m[1]])} div" if m[1] in now else "price unknown", text)


def starts(p: dict) -> str:
    """What to buy, in words, with the price it was last seen at."""
    seen = datetime.fromisoformat(p["start_seen"].replace("Z", "+00:00")) if p["start_seen"] else None
    what = f"a {p['start_rarity']} one with {' and '.join(filter(None, [', '.join(p['want'][:-1]), p['want'][-1]]))}, or better" if p["want"] and p["start_rarity"] != "normal" else "a white one, item level " + str(p["item_level"]) + " or higher"
    cost = f"{craft.money(p['start_cost'])} div"
    return f"Buy {what}. " + (f"Last seen at {cost} on {seen.day} {seen:%B}." if seen else f"We guess it costs {cost}.")


def costs(p: dict) -> str:
    loses = f"about {p['loses']:.0%} of them lose money" if p["loses"] >= 0.01 else "hardly any lose money"
    bad = f", and 1 in 10 costs over {craft.money(p['spent_bad'])}" if p["spent_bad"] > 1.05 * p["spent"] else ""
    less = "" if p["value"] >= p["sure"] else f" If the items sell for a third less than we think, one makes {craft.money(p['value'])} div."
    return f"One costs about {craft.money(p['spent'])} div with its start{bad}. After sales, {loses}.{less}"


def page(r: dict, stages: list[dict], tips: list[dict], now: dict[str, float]) -> dict:
    """What the app's view reads (projects/money-report/app/route.js)."""
    out = []
    for s, after in zip(stages, [*stages[1:], None]):
        mine = [p for p in r["picks"] if p["stage"] == s["n"]]
        bases = list(dict.fromkeys(p["base"] for p in mine))[:2]
        rows = [{"id": p["craft"], "name": p["base"], "start": starts(p), "do": costs(p), "most": limit(p), "profit": f"{craft.money(p['sure'])} div", **({} if p["proof"] == "sales" else {"unproven": True})} for p in mine]
        out.append({"at": s["from_div"], "name": s["name"], "now": f"Craft {' and '.join(bases)}" if bases and s["from_div"] else s["farm"], "plain": {"now": s["farm"]}, "stop": s["stop"],
                    "up": f"you have {after['from_div']:g} div." if after else "you have the price of a mirror.", "do": [says(t["text"], now) for t in tips if t["stage"] == s["n"]], "crafts": rows})
    long = [{"text": f"{told(o)[0].upper()}{told(o)[1:]}: " + (f"about {o['middle']} days, and 1 in 10 takes longer than {min(o['high'], DAYS)}." if o['middle'] <= DAYS else f"more than {DAYS} days.")} for o in r["outlook"]]
    notes = [{"name": "How long it takes", "craft": True, "list": [f"At {r['mirror']:,.0f} div for a mirror, played out {r['tries']} times:", *(x["text"] for x in long)]}]
    for name in dict.fromkeys(t["note"] for t in tips if t["stage"] == 0):
        notes.append({"name": name, "craft": True, "list": [says(t["text"], now) for t in tips if t["note"] == name]})
    return {"about": "Made by tools/money_route.py from the records database. Never edit it.", "made_from": r["id"], "updated": f"{datetime.fromisoformat(r['at'].replace('Z', '+00:00')):%-d %B %Y}" if sys.platform != "win32" else r["at"][:10],
            "stages": out, "notes": notes}


def cmd_page(a) -> int:
    path = paths.private("zero-to-mirror", "route.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    r = newest()
    for p in r["picks"]:   # only the lines that matter, as the craft's own page asks for them
        p["want"] = craft_page.buy(craft.route(p["craft"]) | {"sure": p["sure"]}, prices.Book().rate("c"))["want"]
    path.write_text(json.dumps(page(r, tables("route_stage"), tables("route_tip"), feed()), ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    craft_page.write()   # the page links to these crafts
    print(f"wrote {path}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="what", required=True)
    s = sub.add_parser("plan")
    s.add_argument("--hours", type=float, default=HOURS, help="played in a day")
    s.add_argument("--rise", type=float, help="divines the mirror gains a day, measured over the last week when left out")
    s.add_argument("--runs", type=int, default=300)
    s.add_argument("--mirror", type=float, help="its price in divines, read from the exchange when left out")
    s.add_argument("--account", default="main")
    s.set_defaults(run=cmd_plan)
    d = sub.add_parser("drop", help="the newest route is wrong or not wanted: show and page refuse it, until plan saves a new one")
    d.add_argument("--why", required=True)
    d.set_defaults(run=cmd_drop)
    sub.add_parser("show").set_defaults(run=cmd_show)
    sub.add_parser("page").set_defaults(run=cmd_page)
    a = p.parse_args()
    return a.run(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
