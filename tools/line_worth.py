"""Which lines of a rare are worth money, read off the saved listings and never from a list somebody wrote. For item_value.py, price_match.py and others.

One ridge regression on the log of the asks: an item is a start for its kind and base, its damage or defences, and its lines, each with one worth everywhere and
a part of its own per kind of item. So a line seen only on other kinds is judged by those, and a line nobody has saved has no worth either way: it is reported as
missing, not called worthless. Saved searches ask for good items, so a line often searched for beside other good ones looks somewhat dearer than it is.

How it did, 2026-12-30, on 9,475 listings each priced by a model that hadn't seen it or its worth (five parts): 1.48 times off in the middle and 8 in 10 within
2.49, against 1.50 and 2.61 with the lists it replaced. Amulets with % increased Strength, Dexterity or Intelligence, which those lists left out: 1.65 instead of
1.98 times off. Against the owner's 120 sales no different in the middle (1.54 times). Stdlib only.
"""
from __future__ import annotations

import math
import re
import statistics
from collections import Counter, defaultdict

LEVELS = re.compile(r"level of all")   # skill levels are compared as whole numbers, so they stand apart from other lines
STATS = ("dps", "es", "ar", "ev")      # totals of the whole item, not lines
FREE = 0.25          # how freely one part moves the price, as in value_model.py
NOISE = 0.6          # what these parts leave unexplained in the log of an ask
KEY = math.log(2)    # a key line at least doubles the price, even at the low end of what the listings allow
PAYS = 0.3           # a line somebody pays for: 1.35 times by the same measure. 0.5 to 1.2 for KEY did as well


def slot(pool: str) -> str:
    return pool if pool.startswith("two-hand") else pool.split("-")[0]


def usual_most(items: list[dict], *where: str) -> dict[str, float]:
    """{line: the size nine in ten listings with it stay under}, so that every line is counted from 0 to about 1."""
    seen = defaultdict(list)
    for i in items:
        for part in where:
            for k, v in i[part].items():
                seen[k].append(v)
    return {k: sorted(v)[int(0.9 * (len(v) - 1))] or 1 for k, v in seen.items()}


class Worth:
    """rows: {(kind of item, line): (log of what a high roll multiplies the price by, how unsure that is, listings)}; kind "" is every kind together."""

    def __init__(self, rows: dict[tuple[str, str], tuple[float, float, int]]):
        self.rows = rows

    @classmethod
    def learned(cls, items: list[dict]) -> Worth:
        """items: prepared() listings with "div"."""
        from value_model import cholesky, dot, forward, table_dot   # it reads this module
        items = [i for i in items if i["div"]]
        if not items:
            return cls({})
        high, table = usual_most(items, "features"), defaultdict(dict)
        parts = [{n: x for n, x in cls._parts(i, high).items() if x} for i in items]
        names = {n: a for a, (n, _) in enumerate(Counter(n for p in parts for n in p).most_common())}   # rare ones last: the sums below start at them
        asks = [math.log(i["div"]) for i in items]
        middle, goal = statistics.median(asks), defaultdict(float)
        for part, ask in zip(parts, asks):
            row = [(names[n], x) for n, x in part.items()]
            for a, x in row:
                goal[a] += x * (ask - middle) / NOISE
                line = table[a]
                for b, z in row:
                    if b <= a:
                        line[b] = line.get(b, 0.0) + x * z / NOISE
        low = cholesky([[table[a].get(b, 0.0) + (a == b) / FREE for b in range(a + 1)] for a in range(len(names))])
        half = forward(low, [goal[a] for a in range(len(names))])
        seen = Counter((kind, k) for i in items for k in i["features"] if k not in STATS for kind in ("", slot(i["pool"])))
        rows = {}
        for (kind, k), n in seen.items():
            ask = {names.get(f"line {k}"): 1.0} | ({names.get(f"line {k} on {kind}"): 0.7} if kind else {})
            if None in ask:   # only ever a roll of 0
                continue
            first, part = min(ask), []
            for a in range(first, len(names)):
                part.append((ask.get(a, 0.0) - table_dot(low[0][a][first:], part)) / low[1][a])
            rows[kind, k] = table_dot(part, half[first:]), math.sqrt(dot(part, part)), n
        return cls(rows)

    def kept(self) -> list[list]:
        """The rows as JSON can hold them, for restored()."""
        return [[*k, *v] for k, v in self.rows.items()]

    @classmethod
    def restored(cls, rows: list[list]) -> Worth:
        return cls({(kind, line): (size, unsure, n) for kind, line, size, unsure, n in rows})

    @staticmethod
    def _parts(i: dict, high: dict[str, float]) -> dict[str, float]:
        kind = slot(i["pool"])
        out = {"start": 3.0, f"pool {i['pool']}": 1.0, f"slot {kind}": 1.0, f"base {i['base']}": 1.0, "lines": i["lines"] / 6, "corrupted": float(i["corrupted"])}
        for k, v in i["features"].items():
            if k in STATS:
                size = math.log(v / (1000 if k == "dps" else high[k]))
                out |= {k: size, f"{k} on {kind}": size, f"{k} squared on {kind}": size * size}
                continue
            size = v / 4 if LEVELS.search(k) else min(v / high[k], 1.5)
            out |= {f"line {k}": size, f"line {k} on {kind}": 0.7 * size}
            if LEVELS.search(k):
                out["levels"], out["levels cubed"] = size, size ** 3
        return out

    def of(self, pool: str, line: str) -> tuple[float, float, int] | None:
        """What is known of a line on this kind of item, else on all kinds. None when no saved listing has it."""
        return self.rows.get((slot(pool), line)) or self.rows.get(("", line))

    def surely(self, pool: str, line: str) -> float:
        """The low end of its worth, as a log. 0 for a line nobody saved."""
        got = self.of(pool, line)
        return got[0] - got[1] if got else 0.0

    def key(self, pool: str, line: str) -> bool:
        """An item is only like another one that has this line too. Skill levels always count, as an item is searched by them."""
        return line not in STATS and (bool(LEVELS.search(line)) or self.surely(pool, line) > KEY)

    def pays(self, pool: str, line: str) -> bool:
        return line in STATS or bool(LEVELS.search(line)) or self.surely(pool, line) > PAYS

    def wasted(self, pool: str, line: str) -> bool:
        """The listings show that nobody pays for it. False for a line nobody saved, as that shows nothing."""
        got = self.of(pool, line)
        return bool(got) and not self.pays(pool, line) and got[0] + got[1] < PAYS

    def weight(self, pool: str, line: str) -> float:
        """How much a line sets two items apart when a buyer compares them."""
        if line in STATS:
            return 3
        got = self.of(pool, line)
        return 2 if LEVELS.search(line) else min(max(0.35, got[0]), 3) if got else 0.35
