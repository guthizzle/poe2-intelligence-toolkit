#!/usr/bin/env python3
"""Which finished items are worth making, read off the saved listings of every base on equal terms: nobody names an item first.

  python tools/craft_targets.py [--least 20] [--most 40] [--each 2]     the best openings on all bases, each as the options of `craft.py find`

A second kind of opening is a strength, such as 700 damage per second, that asks far more than a little less of it. An opening is a group of good lines (three quarters of the best roll or more) whose second cheapest listing asks far more than the cheapest listing that lacks one or
two of them, plus a rough cost of adding what is missing: the odds of the line among everything its side can roll. `gap` only orders the searches. It is no profit:
`craft.py find` works that out, and `craft.py sweep` does so for the best openings by itself.
"""
from __future__ import annotations

import argparse
import functools
import itertools
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import craft_market as market  # noqa: E402
import item_value  # noqa: E402
import listings  # noqa: E402
import paths  # noqa: E402

GOOD, SEEN = 0.75, 4      # share of the best roll that counts as good; listings a group needs
ROUND = 1.0               # divines a round of adding and removing one line costs, about. Assumed: it only orders the searches
SURE = {"essence": 1.0, "abyss": 0.25}   # how often a line that isn't rolled comes when asked for: an essence always, a bone's line about one reveal in four. Assumed


@functools.cache
def size(text: str) -> float:
    return statistics.fmean([a for a, _ in market.spans(text)] or [0])


def odds(mods: list[dict]) -> dict[tuple[str, str], tuple[float, float, str]]:
    """(side, line): (chance that one new line on that side is a good one of it, its best roll, the lowest roll that still is good as `craft.py find --want` takes it)."""
    whole, tiers = defaultdict(float), defaultdict(list)
    for m in mods:
        tiers[m["side"], market.shape(m["text"])].append(m)
        whole[m["side"]] += m.get("weight") or 0 if m["src"] == "roll" else 0
    out = {}
    for k, mine in tiers.items():
        top = max(statistics.fmean([b for _, b in market.spans(m["text"])] or [0]) for m in mine)
        fits = [m for m in mine if statistics.fmean([b for _, b in market.spans(m["text"])] or [0]) >= GOOD * top]
        rolled = sum(m.get("weight") or 0 for m in fits if m["src"] == "roll") / (whole[k[0]] or 1)
        low = min(fits, key=lambda m: size(m["text"]))
        out[k] = max([rolled] + [SURE.get(m["src"], 0.0) for m in fits]), top, re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", r"\1", low["text"])
    return out


def openings(base: str, rows: list[dict], mods: list[dict], share: float, least: float, bank: float) -> list[dict]:
    """The groups of three or four good lines on this base worth a search, the widest gap first."""
    pairs, chances = market.doubles(mods), odds(mods)
    items = []
    for r in rows:
        if r["base"] == base and not r["corrupted"]:
            good = {(x["side"], market.shape(x["text"])) for x in market.lines(r, pairs)
                    if (k := (x["side"], market.shape(x["text"]))) in chances and chances[k][0] and size(x["text"]) >= GOOD * chances[k][1]}
            items.append((r["div"], frozenset(good)))
    items.sort(key=lambda x: x[0])
    asks = defaultdict(list)
    for div, good in items:
        for n in (3, 4):
            for group in itertools.combinations(sorted(good), n):
                asks[group].append(div)
    first = functools.cache(lambda has: next((div for div, good in items if good >= has), None))   # what the cheapest listing with these lines asks
    out = []
    for group, found in asks.items():
        brings = found[1] * share if len(found) >= SEEN else 0
        if brings < least:
            continue
        ways = []
        for n in range(len(group) - 2, len(group)):
            for has in itertools.combinations(group, n):
                start = first(frozenset(has))
                if start is not None and start <= bank:
                    ways.append((start + sum(ROUND / chances[k][0] for k in group if k not in has), start))
        if ways and brings - (cost := min(ways)[0]) >= least:
            out.append({"base": base, "gap": brings - cost, "brings": brings, "cost": cost, "seen": len(found), "lines": [chances[k][2] for k in group]})
    return sorted(out, key=lambda r: -r["gap"] / (r["cost"] + 20))


STRONG = {"dps": "damage per second", "es": "energy shield", "ar": "armour", "ev": "evasion"}   # what an item is strong in, as `craft.py find --total` calls it


def strongest(base: str, rows: list[dict], least: float, bank: float) -> list[dict]:
    """The same for how strong an item is, whatever lines make it so: damage or defence that the third to eighth strongest listings reach, and what those ask against
    the cheapest one with six sevenths of it. Asks climb far faster than strength near the top, and no group of lines shows that."""
    out, mine = [], [r for r in rows if r["base"] == base and not r["corrupted"]]
    for key, name in STRONG.items():
        have = sorted((r for r in mine if r["features"].get(key)), key=lambda r: -r["features"][key])
        if len(have) < market.ENOUGH:
            continue
        for n in range(3, 9):
            size = have[n - 1]["features"][key]
            brings = sorted(r["div"] for r in have if r["features"][key] >= size)[1] * market.USUAL
            cost = min(r["div"] for r in have if r["features"][key] >= size * 6 / 7) + 10 * ROUND
            if brings - cost >= least and cost <= bank:
                out.append({"base": base, "gap": brings - cost, "brings": brings, "cost": cost, "seen": n, "lines": [], "total": f"{size:.0f} {name}"})
    return sorted(out, key=lambda r: -r["gap"] / (r["cost"] + 20))[:1]


def aim_of(o: dict):
    """The opening as an aim of the route finder."""
    import route_finder
    least, _, name = o.get("total", "").partition(" ")
    return route_finder.Aim(o["lines"], totals=[(route_finder.TOTALS[name][0], float(least))] if name else ())


def best(bases: list[str], least: float = 20.0, bank: float = 1000.0, each: int = 2) -> list[dict]:
    """The openings of all these bases, the widest first and at most `each` a base: two of one base that share all lines but one count as one."""
    sims, pools, out, by_base = paths.private("crafting", "sim"), defaultdict(list), [], defaultdict(list)
    for r in item_value.saved(None):   # read once for all bases: reading takes far longer than looking
        by_base[r["base"]].append(r)
    for b in bases:
        pools[listings.bases().get(b)].append(b)
    for pool, mine in pools.items():
        mods = [m for m in json.loads((sims / f"{pool}.json").read_text(encoding="utf-8"))["mods"] if (m["level"] or 0) <= 82]
        for b in mine:
            kept: list[dict] = []
            for o in openings(b, by_base[b], mods, market.USUAL, least, bank):
                if len(kept) < each and not any(len(set(o["lines"]) & set(k["lines"])) >= len(o["lines"]) - 1 for k in kept):
                    kept.append(o)
            out += kept + strongest(b, by_base[b], least, bank)
    return sorted(out, key=lambda r: -r["gap"] / (r["cost"] + 20))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--least", type=float, default=20.0, help="the least gap in divines")
    p.add_argument("--most", type=int, default=40)
    p.add_argument("--each", type=int, default=2, help="openings a base")
    p.add_argument("--bank", type=float, default=1000.0)
    a = p.parse_args()
    import craft
    found = best(craft.priced_bases(), a.least, a.bank, a.each)
    print(f"{len(found)} openings of {a.least:g} divines or more")
    for o in found[:a.most]:
        print(f"{o['gap']:6.0f}  brings {o['brings']:.0f}, about {o['cost']:.0f} to make, {o['seen']} listings: \"{o['base']}\" {aim_of(o).args()}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
