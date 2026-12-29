#!/usr/bin/env python3
"""The way from nothing to a Mirror of Kalandra: which saved crafts to make at which amount of money, and how long it takes. Worked out by playing it many times.

  python tools/money_route.py plan [--farm 0 50 100] [--runs 300]   play the route with today's saved crafts and mirror price, and save it
  python tools/money_route.py show                                  the newest saved route: stages, crafts, days
  python tools/money_route.py page                                  zero-to-mirror/route.json for the owner's app, made from the newest route

Crafts come from craft_run (tools/craft.py find), stages and tips from schema/craft.sql (route_stage, route_tip), prices in tips from the exchange. Each day the money
at hand buys the crafts worth most whose bad luck (1 try in 10) takes no more than half of it. A craft nobody sold yet counts for
what stays when its items sell for a third less. What can be
made a day is limited by the starts on sale and the buyers of its pool. How fast things sell is a judgement (SOLD). Stdlib only.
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
import paths
import prices
import records

SOLD = 0.6         # share of what is up that sells in a day, at a price made to sell fast: a judgement
CUT = 0.85         # what a day unsold does to the price
RISK = 0.5         # the most of the money at hand that one try's bad luck may take
POOL_DAY = 3       # the most of one pool of buyers a day
KINDS_DAY = 5      # different crafts in a day
ITEMS_DAY = 8      # items made in a day
GUESS_FROM = 300   # a craft whose price is mostly beyond what is listed waits for this much money, one a day
WORTH = 0.1        # a craft that makes less than this in a day isn't worth the clicks
SINCE = "2026-12-29T07:24:21"   # runs before this priced weak items like strong ones (commit 2574ab9)
DAYS = 150
MIRROR = "Mirror of Kalandra"
SHOWN = 5          # crafts listed for a stage


def crafts() -> list[dict]:
    """The newest run of each craft worth making, with `value`, what one try counts for: craft.careful, so without own sales its items sell for a third less."""
    newest: dict[str, dict] = {}
    for r in craft.best(most=10000):   # a craft found with two sizes of bank: the newer one
        if r["at"] >= SINCE and (r["craft"] not in newest or r["at"] > newest[r["craft"]]["at"]):
            newest[r["craft"]] = r | {"value": r["careful"], "a_day": min(r["sells_day"], POOL_DAY, r["start_listed"] / 7 if r["start_listed"] else POOL_DAY)}
    return sorted((r for r in newest.values() if r["value"] * r["a_day"] >= WORTH), key=lambda r: -r["value"])


def one(r: dict, dice: random.Random, share: float) -> tuple[float, float]:
    """(spent, brought) of one try, from the averages, the middle and the bad tenth of the saved run."""
    low = max(r["start_cost"], (r["spent"] - 0.1 * r["spent_bad"]) / 0.9)
    spent = r["spent_bad"] if dice.random() < 0.1 else min(low, r["spent"])
    mean = r["value"] + r["spent"]
    middle = min(max(r["typical"] + r["spent"], 0.05 * mean) * mean / max(r["profit"] + r["spent"], 1e-6), mean)
    wide = math.sqrt(2 * math.log(mean / middle)) if middle < mean else 0.3
    return spent, share * dice.lognormvariate(math.log(mean) - wide * wide / 2, wide)


def played(rows: list[dict], mirror: float, farm: float, share: float, dice: random.Random, stages: list[dict]) -> dict:
    """One account's days. {"days": to the mirror or None, "reached": stage -> day, "made": (stage, craft) -> tries}"""
    bank, up, room, reached, made = 0.0, [], defaultdict(float), {}, defaultdict(int)
    sold = {r["craft"] for r in rows if r["proof"] == "sales"}   # an unproven craft is made once and repeated when that one has sold
    for day in range(1, DAYS + 1):
        bank += farm if bank >= 50 else min(farm, 4.0) if bank >= 1 else 1.0
        still = []
        for name, price in up:
            if dice.random() < SOLD:
                bank += price
                sold.add(name)
            else:
                still.append((name, price * CUT))
        up = still
        for r in rows:
            room[r["craft"]] = min(room[r["craft"]] + r["a_day"], max(1.0, 2 * r["a_day"]))
        pool: dict[str, float] = defaultdict(float)
        kinds, items, guesses, waiting = set(), 0, 0, {name for name, _ in up} - sold
        for r in rows:
            guess = r["proof"] == "guess"
            while (items < ITEMS_DAY and room[r["craft"]] >= 1 and pool[r["buyers_pool"]] < min(POOL_DAY, max(1, r["sells_day"])) and r["spent_bad"] <= RISK * bank
                   and (r["craft"] in kinds or len(kinds) < KINDS_DAY) and not (guess and (guesses or bank < GUESS_FROM)) and r["craft"] not in waiting):
                spent, brings = one(r, dice, share)
                stage = max(s["n"] for s in stages if s["from_div"] <= bank)
                bank -= spent
                up.append((r["craft"], brings))
                if r["craft"] not in sold:
                    waiting.add(r["craft"])
                made[stage, r["craft"]] += 1
                room[r["craft"]] -= 1
                pool[r["buyers_pool"]] += 1
                kinds.add(r["craft"])
                items, guesses = items + 1, guesses + guess
        for s in stages:
            if bank >= s["from_div"]:
                reached.setdefault(s["n"], day)
        if bank >= mirror:
            return {"days": day, "reached": reached, "made": made}
    return {"days": None, "reached": reached, "made": made}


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


def cmd_plan(a) -> int:
    rows, stages = crafts(), tables("route_stage")
    if not rows:
        raise SystemExit("no saved craft makes money: python tools/craft.py find \"<base>\" first")
    mirror = a.mirror or feed()[MIRROR]
    now = datetime.now(timezone.utc)
    run = f"route@{now:%Y%m%dT%H%M%S}"
    out = {"id": run, "at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "account": a.account, "mirror": mirror, "tries": a.runs, "game_version": "1.0.1", "outlook": [], "picks": []}
    for farm in a.farm:
        for share in (1.0, 0.7):
            runs = [played(rows, mirror, farm, share, random.Random(f"{farm} {share} {n}"), stages) for n in range(a.runs)]
            days = sorted(r["days"] or DAYS + 1 for r in runs)
            out["outlook"].append({"farm": farm, "share": share, "low": days[len(days) // 10], "middle": days[len(days) // 2], "high": days[9 * len(days) // 10], "never": sum(r["days"] is None for r in runs) / len(runs),
                                   "stage_days": " ".join(str(round(statistics.median(r["reached"].get(s["n"], DAYS) for r in runs))) for s in stages)})
            if farm == a.farm[0] and share == 1.0:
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


def newest() -> dict:
    records.connect("money-routes")
    found = craft.asked("select * from money_route order by at desc limit 1")
    if not found:
        raise SystemExit("no route saved yet: python tools/money_route.py plan")
    r = found[0]
    return r | {"picks": craft.asked("select p.*, c.name, c.base, c.start_rarity, c.start_cost, c.spent, c.spent_bad, c.loses, c.proof, c.item_level, c.start_seen, max(c.at) from money_route_pick p "
                                     "join craft_run c on c.id = p.run_of_craft and c.craft = p.craft where p.route = ? group by p.stage, p.place order by p.stage, p.place", (r["id"],)),
                "outlook": craft.asked("select * from money_route_outlook where route = ? order by farm, share desc", (r["id"],))}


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
        print(f"  farming {o['farm']:g} div a day, sales at {o['share']:.0%}: {star(o['low'])} / {star(o['middle'])} / {star(o['high'])}; stages reached on day {o['stage_days']}")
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
    less = "" if p["proof"] == "sales" else f" If the items sell for a third less than we think, one makes {craft.money(p['value'])} div."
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
    long = [{"farm": o["farm"], "share": o["share"], "text": f"{'Crafts alone' if not o['farm'] else 'With ' + format(o['farm'], 'g') + ' div farmed a day'}{'' if o['share'] == 1 else ', if sales bring 30% less'}: "
             + (f"about {o['middle']} days, and 1 in 10 takes longer than {min(o['high'], DAYS)}." if o['middle'] <= DAYS else f"more than {DAYS} days.")} for o in r["outlook"]]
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
    print(f"wrote {path}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="what", required=True)
    s = sub.add_parser("plan")
    s.add_argument("--farm", type=float, nargs="+", default=[0, 50, 100])
    s.add_argument("--runs", type=int, default=300)
    s.add_argument("--mirror", type=float, help="its price in divines, read from the exchange when left out")
    s.add_argument("--account", default="crafting-alt")
    s.set_defaults(run=cmd_plan)
    sub.add_parser("show").set_defaults(run=cmd_show)
    sub.add_parser("page").set_defaults(run=cmd_page)
    a = p.parse_args()
    return a.run(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
