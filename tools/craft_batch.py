"""Several items crafted at the same time: how many fit, what the usual batch makes, and whether that is worth it.

The owner works from one inventory and counts a very fast craft by the whole batch (decision 0079). The numbers are rows of craft_batch in schema/craft.sql.
Used by craft_weapon.py and craft_plan.py (a craft's batch), craft.py (the gate before its readers, and half-finished rares bought together). Stdlib only."""
from __future__ import annotations

import functools
import math
import random

import craft_rules
import craft_sim

DRAWS = 4000


@functools.cache
def rule(name: str) -> float:
    return craft_rules.tables().execute("select value from craft_batch where name = ?", (name,)).fetchone()[0]


@functools.cache
def size(base: str) -> tuple[int, int]:
    """Its cells in the inventory, wide and high. Unknown: as big as items get, so that no batch is called smaller than it is."""
    return next((tuple(b["size"]) for b in craft_sim.usable() if b["name"].lower() == base.lower() and all(b.get("size") or [0])), (2, 4))


def cells(needs: list, n: int) -> int:
    """Cells the materials take. needs: [[name, how many an item takes on average, ...]] of a page's craft: one cell a kind, more where one stack isn't enough."""
    return sum(max(1, math.ceil(n * x[1] / rule("stack"))) for x in needs)


def fits(bases: list[str], needs: list, each: int | None = None) -> bool:
    """Whether these items and what is used on them go into one inventory. Items of one size stand in rows; mixed ones are counted by the columns they fill."""
    wide, high = int(rule("wide")), int(rule("high"))
    sizes, columns = [size(b) for b in bases], 0
    for s in set(sizes):
        columns += math.ceil(sizes.count(s) / (high // s[1])) * s[0]
    return columns <= wide and sum(w * h for w, h in sizes) + cells(needs, len(bases) if each is None else each) <= wide * high


def room(base: str, needs: list) -> int:
    """How many of one base fit beside their materials."""
    n = 0
    while fits([base] * (n + 1), needs):
        n += 1
    return n


def fast(uses: float | None) -> bool:
    """Very fast: a handful of uses for each item, done for the whole inventory step by step."""
    return uses is not None and uses <= rule("fast")


def pays(batch: dict, uses: float | None, least: float) -> bool:
    """Whether a batch is worth making: a very fast one by what the usual batch makes in all, any other by what each item in it makes."""
    return min(batch["each"], batch["mean"]) >= least or fast(uses) and min(batch["total"], batch["n"] * batch["mean"]) >= rule("total")


def drawn(nets: list[list], seed: int = 1) -> list[float]:
    """What batches make, worst first. nets: for each item the profits it can have, as likely as each other, or as [chance, profit]."""
    dice, one = random.Random(seed), []
    for l in nets:
        pairs = [x if isinstance(x, (list, tuple)) else (1.0, x) for x in l]
        one.append(dice.choices([v for _, v in pairs], [p for p, _ in pairs], k=DRAWS))
    return sorted(map(sum, zip(*one)))
