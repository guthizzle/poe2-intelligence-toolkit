"""Whole trees tried on a rough model of a build: the wide look around inside `tree_search.py`.

PoB needs about 10 ms for one tree, too slow to compare the many thousands of whole trees that differ in several places
at once. So `tree_search` lets PoB measure what each passive does alone, and this module adds those effects up instead:
it cuts parts out of the tree, fills the points again and keeps what scores better (now and then something worse, less
often as time runs out). Adding up is only roughly right, so nothing found here counts until PoB has measured it.

The trying is done by `pob/tree_rough.lua` in the LuaJIT that PoB runs on, one process a core: fifty times faster than Python.
`Model.score` is the same sum in Python, to compare and to test. No command line.
"""
from __future__ import annotations

import math
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REST, EHP, ACCURACY, CRIT, MULTI, SPEED, APARTLY = range(7)   # places in a passive's effects; the ones after these are plain amounts
FIRST = 7              # the first place that is only a limit
LEAST = 0.02           # adding up can fall below nothing, which no tree does
APART = 5              # passives taken plus given back that make a tree a different one
LUA = Path(__file__).resolve().parent / "pob" / "tree_rough.lua"


class Model:
    """near: the neighbours of each passive (0 is the start). effects: what each passive adds to accuracy, critical hit chance (0 to 1),
    the critical damage factor, speed, the rest of the damage and effective life (the last two as shares of the build's own), what
    multiplies that rest instead of adding to its "increased" lines (penetration, damage gained as extra: 1 for the tree at hand), then
    one amount per limit. Within a place the effects add up, as "increased" lines of one sum do; the places multiply as in `dps`, so
    critical chance is worth more beside critical damage, and accuracy nothing past a sure hit. half: the accuracy that hits 62.5% of
    the time, 0 when every hit lands. sums: the same for an empty tree. limits: (least allowed, points of score a missing unit costs). any_attribute: what a new
    attribute passive gives to whichever attribute is short; attributes: the places in `effects` that hold attributes. counted: the places
    that hold another number as a share of the build's own, scored like damage; the limit there is (unused, weight).
    life: (least share of effective life, points of score a missing percent costs), any number of them. ends: the passives a branch may
    end on (all of them when None): the others are only taken on the way to one of these, or to join two parts of the tree in a ring."""

    def __init__(self, near, effects, sums, limits, points, ehp_weight, keep, fresh, attributes, any_attribute, extra, life=(), half=0.0, counted=frozenset(), ends=None):
        self.near, self.effects, self.sums, self.limits, self.points = near, effects, sums, limits, points
        self.ehp_weight, self.keep, self.fresh, self.attributes, self.any_attribute, self.extra, self.life, self.half, self.counted = ehp_weight, set(keep), set(fresh), attributes, any_attribute, extra, life, half, set(counted)
        self.ends = set(range(len(near))) if ends is None else set(ends) | set(keep)

    def dps(self, total: list[float]) -> float:
        hit = min(1.0, 1.25 * max(total[ACCURACY], 0) / (max(total[ACCURACY], 0) + self.half)) if self.half else 1.0
        return total[REST] * max(total[APARTLY], LEAST) * max(total[SPEED], LEAST) * hit * (1 + min(max(total[CRIT], 0), 1) * hit * max(total[MULTI] - 1, 0))

    def score(self, tree: set[int]) -> float:
        total = [a + sum(c) for a, c in zip(self.sums, zip(*(self.effects[i] for i in tree)))] if tree else self.sums
        life = math.log(max(total[EHP], LEAST))
        out = 100 * math.log(max(self.dps(total), LEAST)) + 100 * self.ehp_weight * life + sum(self.extra[i] for i in tree)
        out -= sum(100 * costs * max(0.0, math.log(least) - life) for least, costs in self.life)
        spare = self.any_attribute * len(tree & self.fresh)
        for k, (least, costs) in enumerate(self.limits, FIRST):
            if k in self.counted:
                out += 100 * costs * math.log(max(total[k], LEAST))
                continue
            lack = least - total[k]
            if lack <= 0:
                continue
            if k in self.attributes:
                lack = self.any_attribute * math.ceil(lack / self.any_attribute)
                used = min(spare, lack)
                spare, lack = spare - used, lack - used
            out -= costs * lack
        return out

    def text(self, tree: set[int], seconds: float, seed: int, heat: float, keepers: int) -> str:
        """The model as tree_rough.lua reads it: plain numbers, passives counted from 1."""
        out = [len(self.near), len(self.sums), self.points, self.any_attribute, seconds, seed, heat, APART, keepers, self.ehp_weight, self.half, *self.sums]
        for k, (least, costs) in enumerate(self.limits, FIRST):
            out += [least, costs, 2 if k in self.counted else int(k in self.attributes)]
        out.append(len(self.life))
        for pair in self.life:
            out += pair
        for near in self.near:
            out += [len(near), *(j + 1 for j in near)]
        for i, effects in enumerate(self.effects):
            some = [(k, e) for k, e in enumerate(effects, 1) if e]
            out += [self.extra[i], int(i in self.fresh), int(i in self.keep), int(i in self.ends), len(some)]
            for pair in some:
                out += pair
        return " ".join(map(repr, [*out, len(tree), *(i + 1 for i in sorted(tree))]))


def search(model: Model, starts: list[tuple[set[int], int, float]], seconds: float, keepers: int = 24) -> tuple[list[tuple[float, set[int]]], int]:
    """The best trees found from these starts, one process each, and how many were tried. A start: (tree, seed, heat), the heat
    being the loss in score still taken now and then at first. An empty tree starts from nothing. The trees of one process
    differ in at least APART passives, because the sums are off by more than close trees differ."""
    from pob_headless import LUAJIT
    running = [subprocess.Popen([str(LUAJIT), str(LUA)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in starts]
    with ThreadPoolExecutor(max(1, len(starts))) as pool:
        said = list(pool.map(lambda p, s: p.communicate(model.text(s[0], seconds, s[1], s[2], keepers), timeout=60 + 3 * seconds), running, starts))
    found, tried = [], 0
    for p, (out, err) in zip(running, said):
        if p.returncode:
            raise RuntimeError(f"tree_rough.lua: {err.strip()[-300:]}")
        first, *lines = out.splitlines()
        tried += int(first)
        for line in lines:
            got, *ids = line.split()
            found.append((float(got), {int(i) - 1 for i in ids}))
    return sorted(found, key=lambda x: (-x[0], sorted(x[1]))), tried
