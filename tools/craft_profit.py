#!/usr/bin/env python3
"""What a craft is worth: odds, cost per try, expected profit and the risk of going broke.

  python tools/craft_profit.py list
        every craft in projects/profit-crafting/crafts.json with cost, hit chance and profit
  python tools/craft_profit.py ev <craft id> [--tries 100] [--haircut 0.675]
        full breakdown of one craft: each cost, each result, and where every number comes from
  python tools/craft_profit.py risk <craft id> --bank 20 --goal 60 --tries 100 [--per-step 10] [--unsure]
        Monte Carlo: chance to reach the goal, to run out, and the typical number of tries;
        --unsure also varies the measured odds, sale prices and how many duds sell
  python tools/craft_profit.py pace [<craft id> ...] [--bank 40] [--days 2] [--own-sold 2 --own-days 0.7] [--rivals 69]
        every craft here and in weapon-crafts.json ranked by profit a day at the speed it is likely to sell, with the
        batch size that speed supports. Use it before recommending a craft. How it is estimated: tools/sale_pace.py.
        --own-sold and --own-days: how many of the seller's own sold, and the days they were listed added together
  python tools/craft_profit.py tablet [--u 0.0153] [--e 0.06] ...
        the Irradiated Tablet methods side by side (straight Alchemy, or Transmute + Augment first)
  python tools/craft_profit.py odds <pool> "<mod text>" [--ilvl 82] [--floor 70]
        chance that Transmute + Augment on a normal base gives a mod whose text contains <mod text>;
        --floor is the orb's minimum modifier level (Greater 44, Perfect 70)

All money is in divines. The craft file holds no prices, only which price to look up; they come from
the newest snapshot in data/prices (tools/prices.py), and an old one prints a warning. Every cost, chance and price carries a basis:
  measured   read from the exchange feed, a trade search, sales history or a count
  sourced    published by the game or a weight table
  estimated  worked out or assumed; the note says how
Prices tagged measured are asking prices unless the note says sold. --haircut
is what a sale really brings compared with the ask (default sale_pace.SOLD_AT, the same in every craft tool; estimated).
Mod weights are Craft of Exile's (R-0374), which match poe2db's wherever both
have one, except "+N to Level of all Melee/Projectile Skills" on martial weapons:
there poe2db's lower 1.0 weights are used (S-0262). Weight 1 on every mod of a
pool is a placeholder, so the tool refuses it.
Stdlib only.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prices import Book  # noqa: E402
import paths  # noqa: E402
import craft_rules  # noqa: E402
import sale_pace  # noqa: E402
import wearers  # noqa: E402
import toolkit  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CRAFTS = ROOT / "projects/profit-crafting/crafts.json"
WEIGHTS = paths.raw("2026-12-22_craftofexile-weights.tsv")
BASES = {"measured", "sourced", "estimated"}
# poe2db's 1.0 weights by item level where Craft of Exile still has higher ones.
MARTIAL_LEVELS = {18: 750, 36: 500, 55: 250, 81: 100}


def load(book: Book | None = None) -> dict:
    """The craft file with every price filled in from the newest snapshot (or from book)."""
    data = json.loads(CRAFTS.read_text(encoding="utf-8"))
    book = data["book"] = book or Book()
    missing = []
    for c in data["crafts"]:
        try:
            for x in c["costs"]:
                x["div"] = book.ref(x)
            for o in c.get("outcomes", []):
                o["key"], o["price"] = o["price"], book.ref(o)
        except KeyError as e:
            missing.append((c["id"], e.args[0]))
    data["missing"] = missing
    data["refused"] = {c["id"]: bad for c in data["crafts"] if (bad := craft_rules.problems(c, [x["price"] for x in c["costs"]]))}
    data["crafts"] = [c for c in data["crafts"] if c["id"] not in {**dict(missing), **data["refused"]}]
    for x in data["tablet_shared"]["prices"].values():
        try:
            x["div"] = book.ref(x)
        except KeyError as e:
            missing += [(c["id"], e.args[0]) for c in data["crafts"] if c.get("model") == "tablet"]
            data["crafts"] = [c for c in data["crafts"] if c.get("model") != "tablet"]
            break
    for c in data["crafts"]:
        if c.get("model") == "tablet":
            c["tablet"] = data["tablet_shared"]
            c["outcomes"] = tablet_outcomes(c["tablet"], c["method"])
        total = sum(o["p"] for o in c["outcomes"])
        if abs(total - 1) > 1e-6:
            sys.exit(f"{c['id']}: chances add up to {total}, not 1")
        for row in c["costs"] + c["outcomes"]:
            for key in ("basis", "p_basis", "price_basis"):
                if key in row and row[key] not in BASES:
                    sys.exit(f"{c['id']}: unknown basis {row[key]!r}")
    return data


def tablet_outcomes(t: dict, method: str) -> list[dict]:
    """Results of one normal tablet. u, e, g are chances per affix roll.

    u: a suffix is "1 additional random Modifier"; e: a prefix is Monster
    Effectiveness; r and g: the prefix next to Effectiveness is Rare Monsters
    (r) or Monster / Item Rarity (g); pair: a rare without Effectiveness has both
    Rare Monsters and Monster Rarity. A magic tablet has 1 prefix + 1 suffix, a
    rare one 2 + 2. A 3-to-1 reforge rolls a fresh rare, like Alchemy.
    """
    u, e, r, g = t["u"], t["e"], t["r"], t["g"]
    price = t["prices"]
    out: dict[str, float] = {}

    def add(name: str, p: float) -> None:
        out[name] = out.get(name, 0.0) + p

    def rare(p: float) -> None:
        # Two different prefixes and two different suffixes at once.
        pu, pe = 2 * u, 2 * e
        add("rare: modifier + effectiveness", p * pu * pe)
        add("rare: modifier", p * pu * (1 - pe))
        partner(p * (1 - pu) * pe)
        rest = p * (1 - pu) * (1 - pe)
        add("rare: rare monsters + monster rarity", rest * t["pair"])
        add("rare: dud", rest * (1 - t["pair"]))

    def partner(p: float) -> None:
        add("rare: effectiveness + rare monsters", p * r)
        add("rare: effectiveness + a rarity prefix", p * g)
        add("rare: dud", p * (1 - r - g))

    def finish(p: float) -> None:  # Regal + Exalt adds 1 prefix and 1 suffix next to Effectiveness
        add("rare: modifier + effectiveness", p * u)
        partner(p * (1 - u))

    if method in ("alchemy", "reforge"):
        rare(1.0)
    elif method == "finish-effectiveness":
        finish(1.0)
    elif method == "transmute":
        add("magic: modifier + effectiveness", u * e)
        add("magic: modifier", u * (1 - e))
        finish((1 - u) * e)
        rare((1 - u) * (1 - e))
    else:
        sys.exit(f"unknown tablet method {method!r}")
    return [{"name": k, "p": p, "p_basis": "measured", "key": price[k]["price"], "price": price[k]["div"],
             "price_basis": price[k]["basis"], "note": price[k].get("note", "")} for k, p in out.items()]


def profits(book: Book) -> dict[str, float]:
    """Profit a try for every craft these prices cover (sales at sale_pace.SOLD_AT of the ask)."""
    return {c["id"]: value(c, sale_pace.SOLD_AT) - cost(c) for c in load(book)["crafts"]}


def cost(c: dict) -> float:
    return sum(x["div"] * x.get("n", 1) for x in c["costs"])


def value(c: dict, haircut: float) -> float:
    return sum(o["p"] * o["price"] for o in c["outcomes"]) * haircut


def typical(c: dict, haircut: float) -> float:
    """Profit of the middle try."""
    return sale_pace.middle([(o["p"], o["price"]) for o in c["outcomes"]]) * haircut - cost(c)


def market(c: dict, book: Book) -> str:
    return sale_pace.market(book, [(o["p"] * o["price"], o["key"]) for o in c["outcomes"]], [x["price"] for x in c["costs"]])


def pick(data: dict, cid: str) -> dict:
    for c in data["crafts"]:
        if c["id"] == cid:
            return c
    sys.exit(f"no craft {cid!r}; have: " + ", ".join(c["id"] for c in data["crafts"]))


def hit_chance(c: dict) -> float:
    """Chance that one try sells for more than it cost."""
    k = cost(c)
    return sum(o["p"] for o in c["outcomes"] if o["price"] > k)


def cmd_list(a) -> None:
    data = load()
    day, worn = wearers.load()
    print(f"{data['book'].stamp()}\n{sale_pace.assumption(a.haircut)}\nworn = ladder characters wearing the base / the kind, {day}\n{sale_pace.LEGEND}")
    print(f"{'craft':34}{'cost':>8}{'hit':>8}{'profit':>9}{'typical':>9}{'return':>8}{sale_pace.HEAD}{'worn':>15}  bankroll")
    for c in data["crafts"]:
        k, v = cost(c), value(c, a.haircut)
        print(f"{c['id']:34}{k:8.2f}{hit_chance(c):8.1%}{v - k:+9.3f}{typical(c, a.haircut):+9.3f}{(v - k) / k:+8.0%}{market(c, data['book'])}{wearers.column(worn, c):>15}  {c.get('bankroll', '')}")
    for why in dict.fromkeys(c["not_worn"] for c in data["crafts"] if c.get("not_worn")):
        print(f"no wearers for {', '.join(c['id'] for c in data['crafts'] if c.get('not_worn') == why)}: {why}")
    for cid, why in data["missing"]:
        print(f"{cid}: left out, {why}")
    for cid, bad in data["refused"].items():
        print(f"{cid}: REFUSED, {'; '.join(bad)}")


def cmd_ev(a) -> None:
    data = load()
    c = pick(data, a.craft)
    k, v = cost(c), value(c, a.haircut)
    print(f"{c['name']}  ({c['id']})\n{data['book'].stamp()}\n{sale_pace.assumption(a.haircut)}")
    for i, s in enumerate(c.get("steps", []), 1):
        print(f"  {i}. {s}")
    print("costs per try")
    for x in c["costs"]:
        print(f"  {x['item']:44}{x['div'] * x.get('n', 1):9.4f}  {x['basis']}  {x.get('note', '')}")
    print("results")
    for o in c["outcomes"]:
        print(f"  {o['name']:36}{o['p']:9.3%} ({o['p_basis']}){o['price']:9.2f} ({o['price_basis']})  {o.get('note', '')}")
    print(f"typical try {typical(c, a.haircut):+.3f}; {' listed, volume '.join(market(c, data['book']).split())}\n{sale_pace.LEGEND}")
    print(f"cost {k:.3f}, average sale {v:.3f}, profit {v - k:+.3f} a try ({(v - k) / k:+.0%}); "
          f"{a.tries} tries: spend {k * a.tries:.1f}, profit {(v - k) * a.tries:+.1f}; "
          f"breaks even when results sell at {k / value(c, 1):.0%} of the ask")
    miss = 1 - hit_chance(c)
    print(f"chance of no hit in {a.tries} tries: {miss ** a.tries:.1%}")


def simulate(c: dict, bank: float, goal: float, tries: int, per_step: int, haircut: float,
             runs: int, seed: int, unsure: bool = False) -> dict:
    rng = random.Random(seed)
    k = cost(c)
    names = range(len(c["outcomes"]))
    p = [o["p"] for o in c["outcomes"]]
    price = [o["price"] * haircut for o in c["outcomes"]]
    won, broke, used, ends = 0, 0, [], []
    for _ in range(runs):
        b, n = bank, 0
        if unsure:
            # Each run plays in its own market: sales at 70-100% of the ask, half to
            # all of the duds sold, and for tablets the odds redrawn from their counts.
            cut, sold = rng.uniform(0.7, 1.0), rng.uniform(0.5, 1.0)
            outs = c["outcomes"]
            if c.get("model") == "tablet":
                t = c["tablet"]
                hits, rolls = t["u_count"]
                outs = tablet_outcomes(dict(t, u=rng.betavariate(hits + 0.5, rolls - hits + 0.5)), c["method"])
            p = [o["p"] for o in outs]
            price = [o["price"] * cut * (sold if o["name"] == "rare: dud" else 1) for o in outs]
            names = range(len(outs))
        while n < tries and b < goal:
            m = min(per_step, int(b / k), tries - n)
            if m < 1:
                break
            b += sum(price[i] for i in rng.choices(names, p, k=m)) - m * k
            n += m
        won += b >= goal
        broke += b < k
        if b >= goal:
            used.append(n)
        ends.append(b)
    ends.sort()
    return {"goal": won / runs, "broke": broke / runs, "median_tries": statistics.median(used) if used else None,
            "p10": ends[runs // 10], "p50": ends[runs // 2], "p90": ends[runs * 9 // 10]}


def cmd_risk(a) -> None:
    c = pick(load(), a.craft)
    r = simulate(c, a.bank, a.goal, a.tries, a.per_step, a.haircut, a.runs, a.seed, a.unsure)
    how = "odds, prices and dud sales redrawn each run" if a.unsure else sale_pace.assumption(a.haircut)
    print(f"{c['id']}: {a.bank:g} div, up to {a.tries} tries, {a.per_step} at a time, {how}")
    print(f"  reach {a.goal:g} div: {r['goal']:.1%}" + (f" (median {r['median_tries']:g} tries)" if r["median_tries"] else ""))
    print(f"  can't afford another try: {r['broke']:.1%}")
    print(f"  end bankroll: worst tenth {r['p10']:.1f}, middle {r['p50']:.1f}, best tenth {r['p90']:.1f}")
    print("  prices don't fall over time in this model" + ("" if a.unsure else "; it tests luck only, use --unsure for the rest"))


def every_craft(a, book: Book) -> list[tuple[dict, list[tuple[float, float]]]]:
    """(craft, single tries as (cost, ask)) for the crafts here and the simulated weapon crafts."""
    import weapon_craft  # it is slow to prepare, so only when asked for
    rng, out = random.Random(1), []
    for c in load(book)["crafts"]:
        if not a.craft or c["id"] in a.craft:
            k = cost(c)
            asks = rng.choices([o["price"] for o in c["outcomes"]], [o["p"] for o in c["outcomes"]], k=a.samples)
            out.append((c, [(k, x) for x in asks]))
    data = weapon_craft.load(book, skip=True)
    for cid, c in data["crafts"].items():
        if not a.craft or cid in a.craft:
            ready, tries = weapon_craft.prepare(c), []
            for _ in range(a.samples):
                spent, dps, levels = weapon_craft.make(ready, data["costs"], rng)
                tries.append((spent, weapon_craft.ask(ready, dps, levels)))
            out.append((dict(c, id=cid), tries))
    return out


def cmd_pace(a) -> None:
    day, worn = wearers.load()
    counts, table, unknown = sale_pace.rows(), [], []
    if a.own_sold and not a.own_days:
        sys.exit("--own-sold needs --own-days: how long those items were listed, added together")
    if len(a.craft) != 1 and (a.own_sold or a.own_days or a.rivals is not None):
        sys.exit("--own-sold, --own-days and --rivals describe one craft: name it")
    book = Book()
    found = every_craft(a, book)
    missing = set(a.craft) - {c["id"] for c, _ in found}
    if missing:
        sys.exit("no craft, or no price for it: " + ", ".join(sorted(missing)))
    for c, tries in found:
        pace = sale_pace.buyers(c, worn, counts)
        if pace is None:
            unknown.append(c["id"])
            continue
        slow, middle = pace
        spent = sum(x for x, _ in tries) / len(tries)
        good = sum(x >= sale_pace.floor(c) for _, x in tries) / len(tries)
        rate = sale_pace.item_rate(middle, a.rivals, a.own_sold, a.own_days)
        n = sale_pace.batch(slow, good, spent, a.days, a.bank)
        end = sale_pace.after(tries, n, middle, rate, a.days, a.haircut, sale_pace.floor(c)) if n else None
        table.append((end["mean"] / a.days if end else float("-inf"), c, spent, good, slow, middle, rate, n, end))
    print(f"{book.stamp()}\nESTIMATE: nobody publishes sales of rare gear (tools/sale_pace.py). Wearers {day}\n"
          f"{sale_pace.assumption(a.haircut)}; but what asks under {sale_pace.FLOOR:g} div (under 1 for the cheap crafts) or is unsold after {a.days:g} days brings nothing")
    print(f"{'craft':34}{'cost':>7}{'good':>8}{'buyers/day':>12}{'most':>7}{'stake':>7}{'profit/day':>12}{'behind':>8}{'worn':>15}")
    for per_day, c, spent, good, slow, middle, rate, n, end in sorted(table, key=lambda r: -r[0]):
        tail = f"{per_day:+12.2f}{end['loss']:8.0%}" if end else f"{'none':>12}{'':8}"
        print(f"{c['id']:34}{spent:7.2f}{good:8.1%}{f'{slow:.1f}-{middle:.1f}':>12}{n:7}{n * spent:7.1f}{tail}{wearers.column(worn, c):>15}")
        if a.craft and end:
            print(f"  one good item sells {rate:.2f} times a day; after {a.days:g} days: average {end['mean']:+.1f}, "
                  f"typical {end['typical']:+.1f}, bad run {end['bad']:+.1f} div")
    if unknown:
        print("sale speed unknown, not ranked: " + ", ".join(unknown))
    print("most: the largest batch the slow pace clears. 0: too few buyers, too few good results, or too dear for the bankroll. behind: chance of being down when the days are over")


def cmd_tablet(a) -> None:
    data = load()
    print(sale_pace.assumption(a.haircut))
    for c in data["crafts"]:
        if c.get("model") != "tablet":
            continue
        t = dict(c["tablet"])
        for key in ("u", "e", "r", "g"):
            if getattr(a, key) is not None:
                t[key] = getattr(a, key)
        c = dict(c, outcomes=tablet_outcomes(t, c["method"]))
        v, k = value(c, a.haircut), cost(c)
        duds = sum(o["p"] * o["price"] for o in c["outcomes"] if o["name"] == "rare: dud") * a.haircut
        print(f"{c['id']:34} per 100: cost {100 * k:5.1f}  profit {100 * (v - k):+6.1f}  "
              f"if no dud sells {100 * (v - k - duds):+6.1f}")


def cmd_odds(a) -> None:
    if not WEIGHTS.exists():
        sys.exit("this copy has no modifier weights, so the odds are unknown. " + toolkit.DECIDE)
    rows = [r for r in csv.DictReader(WEIGHTS.open(encoding="utf-8"), delimiter="\t")
            if r["base"].lower() == a.pool.lower() and r["group"] == "Base" and int(r["ilvl"]) <= a.ilvl
            and r["affix"] in ("prefix", "suffix")]  # corrupted mods share the list, but currency never rolls them
    for r in rows:
        if "Level of all" in r["mod"] and int(r["ilvl"]) in MARTIAL_LEVELS and r["base"] not in ("Amulet", "Sceptre"):
            if "Melee" in r["mod"] or "Projectile" in r["mod"]:
                half = 2 if r["base"] == "Spear" else 1
                r["weight"] = str(MARTIAL_LEVELS[int(r["ilvl"])] // half)
    if not rows:
        names = sorted({r["base"] for r in csv.DictReader(WEIGHTS.open(encoding="utf-8"), delimiter="\t")})
        sys.exit(f"no pool {a.pool!r}; have: " + ", ".join(names))
    if all(r["weight"] == "1" for r in rows):
        sys.exit(f"{a.pool}: every weight is the placeholder 1, so the real odds are unknown. {toolkit.DECIDE}")
    # A floor never empties a mod family: its best tier stays when all tiers are below the floor.
    top: dict[str, int] = {}
    for r in rows:
        top[r["mod"]] = max(top.get(r["mod"], 0), int(r["ilvl"]))
    rows = [r for r in rows if int(r["ilvl"]) >= a.floor or int(r["ilvl"]) == top[r["mod"]]]
    side = {s: sum(int(r["weight"]) for r in rows if r["affix"] == s) for s in ("prefix", "suffix")}
    total = sum(side.values())
    want = [r for r in rows if a.text.lower() in f"{r['mod']} {r['values']}".lower()
            and (a.min is None or any(x >= a.min for x in numbers(r["values"])))]
    if not want:
        sys.exit(f"no such mod at that item level and floor. {toolkit.DECIDE}")
    p = 0.0
    for r in want:
        w = int(r["weight"])
        mine, other = side[r["affix"]], total - side[r["affix"]]
        one = w / total + other / total * w / mine
        p += one
        print(f"  {r['affix']} {r['mod']} {r['values']} ilvl {r['ilvl']} weight {w}/{mine}: {one:.3%}")
    print(f"Transmute + Augment, item level {a.ilvl}, floor {a.floor}: {p:.3%} (1 in {1 / p:.0f})")


def numbers(text: str) -> list[float]:
    flat = json.loads(text) if text else []
    out: list[float] = []
    for v in flat:
        out += v if isinstance(v, list) else [v]
    return [float(x) for x in out]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.set_defaults(f=cmd_list)
    q = sub.add_parser("ev"); q.add_argument("craft"); q.add_argument("--tries", type=int, default=100); q.set_defaults(f=cmd_ev)
    r = sub.add_parser("risk"); r.add_argument("craft"); r.set_defaults(f=cmd_risk)
    r.add_argument("--bank", type=float, required=True); r.add_argument("--goal", type=float, required=True)
    r.add_argument("--tries", type=int, default=100); r.add_argument("--per-step", type=int, default=1)
    r.add_argument("--runs", type=int, default=10000); r.add_argument("--seed", type=int, default=1)
    r.add_argument("--unsure", action="store_true", help="also vary the measured odds, sale prices and dud sales")
    w = sub.add_parser("pace"); w.add_argument("craft", nargs="*"); w.set_defaults(f=cmd_pace)
    w.add_argument("--bank", type=float, help="divines you have; a batch uses at most a quarter")
    w.add_argument("--days", type=float, default=2); w.add_argument("--samples", type=int, default=4000)
    w.add_argument("--own-sold", type=int, default=0); w.add_argument("--own-days", type=float, default=0.0)
    w.add_argument("--rivals", type=int, help="similar listings at or under your price")
    w.add_argument("--haircut", type=float, default=sale_pace.SOLD_AT)
    t = sub.add_parser("tablet"); t.set_defaults(f=cmd_tablet)
    for key in ("u", "e", "r", "g"):
        t.add_argument(f"--{key}", type=float)
    for x in (p, q, r, t):
        x.add_argument("--haircut", type=float, default=sale_pace.SOLD_AT)
    o = sub.add_parser("odds"); o.add_argument("pool"); o.add_argument("text"); o.set_defaults(f=cmd_odds)
    o.add_argument("--ilvl", type=int, default=82); o.add_argument("--floor", type=int, default=1)
    o.add_argument("--min", type=float, help="keep tiers that can roll at least this value")
    a = ap.parse_args()
    if a.cmd != "odds" and not (book := Book()).rows:
        sys.exit(book.empty())
    a.f(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
