#!/usr/bin/env python3
"""How fast a crafted base is likely to sell, and the batch size that supports.

Not a command: `python tools/craft_profit.py pace` uses it for every craft. All of it is an estimate, because nobody
publishes sales of rare gear. The steps:

1. Buyers a day for finished items asking 5 divines or more = ladder wearers of the base x turnover. Turnover is inferred
   sales over wearers on the seven bases in projects/profit-crafting/sale-pace.json: the median for the expected pace,
   the lowest but one for the batch limit. A base in that file uses its own count.
2. One item suits one buyer in ten (one page of results), or 1 in (competing listings + 1) when fewer than nine compete,
   and no more than FASTEST a day. The seller's own sales then correct that: they count for as much as they have seen.
3. You get at most half the buyers. The batch is what that limit clears in the days given, at the slow turnover.
   A craft with "from": 1 in its file aims at 1 divine or more: its buyers then include the inferred sales from 1 to 5.
4. Items asking under the floor count as unsold, and so does anything still listed when the days are over.
Stdlib only.
"""
from __future__ import annotations

import json
import math
import random
import statistics
from pathlib import Path

import wearers

FILE = Path(__file__).resolve().parent.parent / "projects/profit-crafting/sale-pace.json"
FLOOR = 5.0  # divines; the counts behind the turnover start there
PAGE = 10  # results a buyer sees first
SHARE = 0.5  # the most of a base's buyers one seller gets
FASTEST = 1.0  # sales a day of one item before the seller's own sales say more
MOST = 50  # tries in one batch, whatever the demand


SOLD_AT = 0.675  # of the ask: list 25% under today's cheap listings, then lose 10% more to haggling and falling prices. A
# judgement, not a measurement, and the same for every craft tool so that their profits can be compared.
HEAD = f"{'listed':>9}{'volume':>8}"
LEGEND = ("listed = copies of its best-paying result for sale when that was priced: supply, not demand; 10000 is the site's cap\n"
          "volume = divines traded of its least traded material (poe.ninja). Nobody publishes sales of the results\n"
          "typical = profit of the middle try, where profit is the average")


def assumption(share: float, sell: float = 1.0) -> str:
    """The selling assumption in words, printed above every profit."""
    return (f"ASSUMED: {'every result' if sell == 1 else format(sell, '.0%') + ' of results'} sell{'s' * (sell == 1)}, at {share:.3g} of its ask"
            + ("" if share == SOLD_AT else f" (the usual assumption is {SOLD_AT})"))


def market(book, results: list[tuple[float, str]], materials: list[str]) -> str:
    """The two columns under HEAD. results: (chance x price, price key)."""
    best = max(results, default=(0, ""))[1]
    listed, traded = book.for_sale(best), book.volume(materials)
    return f"{'?' if listed is None else f'{listed:,}':>9}{'-' if traded is None else '<1' if traded < 1 else f'{traded:,.0f}':>8}"


def middle(results: list[tuple[float, float]]) -> float:
    """The middle of (chance, value) pairs."""
    seen, half = 0.0, sum(p for p, _ in results) / 2
    for p, v in sorted(results, key=lambda x: x[1]):
        seen += p
        if seen >= half - 1e-9:
            return v
    raise ValueError("no results")


def floor(craft: dict) -> float:
    """The lowest ask this craft counts as a sale: 5 divines, or 1 when its file says "from": 1."""
    return float(craft.get("from", FLOOR))


def sales(row: dict, low: float = FLOOR) -> int:
    """Inferred sales a day of a counted base at `low` divines or more."""
    return row["sold5"] + (row["sold1"] if low < FLOOR else 0)


def turnover(worn: dict, rows: list[dict], low: float = FLOOR) -> tuple[float, float]:
    """(slow, middle) sales a day per wearer, over the bases with a count."""
    rates = sorted(sales(r, low) / wearers.worn(worn, r["kind"], [r["base"]])[0] for r in rows)
    return rates[1], statistics.median(rates)


def buyers(craft: dict, worn: dict, rows: list[dict]) -> tuple[float, float] | None:
    """(slow, middle) buyers a day at the craft's floor or more, or None when nobody counted the base."""
    w = craft.get("worn")
    if not w or not worn:
        return None
    slow, middle = turnover(worn, rows, floor(craft))
    counted = {(r["kind"], r["base"]): sales(r, floor(craft)) for r in rows}
    low = mid = 0.0
    for base in w["bases"]:
        n = wearers.worn(worn, w["kind"], [base])[0]
        known = counted.get((w["kind"], base))
        low += min(known, n * slow) if known else n * slow
        mid += known or n * middle
    return low, mid


def item_rate(middle: float, rivals: int | None = None, sold: int = 0, item_days: float = 0.0) -> float:
    """Sales a day of one item. Own sales: how many sold, and for how many days all items were listed together."""
    fit = 1 / PAGE if rivals is None else 1 / (min(rivals, PAGE - 1) + 1)
    prior = min(middle * fit, FASTEST)
    if not prior:
        return 0.0
    return (1 + sold) / (1 / prior + item_days)


def batch(slow: float, p_good: float, cost: float, days: float, bank: float | None = None, stake: float = 0.25) -> int:
    """Tries whose good items the slow pace clears in these days, spending at most `stake` of the bank."""
    n = SHARE * slow * days / p_good if p_good else 0
    if bank is not None and cost:
        n = min(n, bank * stake / cost)
    return min(MOST, int(n + 1e-9))


def poisson(rng: random.Random, mean: float) -> int:
    if mean > 50:
        return max(0, round(rng.gauss(mean, math.sqrt(mean))))
    limit, k, p = math.exp(-mean), 0, rng.random()
    while p > limit:
        k, p = k + 1, p * rng.random()
    return k


def after(samples: list[tuple[float, float]], n: int, middle: float, rate: float, days: float, brings: float,
          low: float = FLOOR, runs: int = 4000, seed: int = 1) -> dict:
    """Where a batch of n tries stands after `days`. samples: (cost, ask) of single tries."""
    rng, ends = random.Random(seed), []
    gone = 1 - math.exp(-rate * days)
    for _ in range(runs):
        tries = rng.choices(samples, k=n)
        sold = [ask for _, ask in tries if ask >= low and rng.random() < gone]
        rng.shuffle(sold)
        most = poisson(rng, SHARE * middle * days)
        ends.append(sum(sold[:most]) * brings - sum(c for c, _ in tries))
    ends.sort()
    return {"mean": sum(ends) / runs, "bad": ends[runs // 20], "typical": ends[runs // 2],
            "loss": sum(x < 0 for x in ends) / runs}


def rows() -> list[dict]:
    return json.loads(FILE.read_text(encoding="utf-8"))["bases"]
