"""Whole trees tried on a rough model of a build: the wide look around inside `tree_search.py`.

PoB needs about 10 ms for one tree, too slow to compare the many thousands of whole trees that differ in several places
at once. So `tree_search` lets PoB measure what each passive does alone, and this module adds those effects up instead:
it cuts parts out of the tree, fills the points again and keeps what scores better (now and then something worse, less
often as time runs out). Adding up is only roughly right, so nothing found here counts until PoB has measured it.

No command line: `search` is called with plain numbers, so it can run in processes of its own.
"""
from __future__ import annotations

import math
import random
import time

DPS, EHP = 0, 1        # places in a passive's effects: natural logarithms; the ones after these are amounts that add up
APART = 12             # passives taken plus given back that make a tree a different one
FAR = 14               # the longest way to something new that is looked at


class Model:
    """near: the neighbours of each passive (0 is the start). effects: per passive ln DPS, ln effective life, then one amount per limit.
    sums: the same for an empty tree. limits: (least allowed, points of score a missing unit costs). any_attribute: what a new
    attribute passive gives to whichever attribute is short; attributes: the places in `effects` that hold attributes. logs: score
    the logarithms themselves instead of percentages."""

    def __init__(self, near, effects, sums, limits, points, ehp_weight, keep, fresh, attributes, any_attribute, extra, logs=False):
        self.near, self.effects, self.sums, self.limits, self.points = near, effects, sums, limits, points
        self.ehp_weight, self.keep, self.fresh, self.attributes, self.any_attribute, self.extra, self.logs = ehp_weight, set(keep), set(fresh), attributes, any_attribute, extra, logs

    def score(self, tree: set[int]) -> float:
        total = [a + sum(c) for a, c in zip(self.sums, zip(*(self.effects[i] for i in tree)))] if tree else self.sums
        gain = float if self.logs else math.expm1
        out = 100 * gain(total[DPS]) + 100 * self.ehp_weight * gain(total[EHP]) + sum(self.extra[i] for i in tree)
        spare = self.any_attribute * len(tree & self.fresh)
        for k, (least, costs) in enumerate(self.limits, 2):
            lack = least - total[k]
            if lack <= 0:
                continue
            if k in self.attributes:
                lack = self.any_attribute * math.ceil(lack / self.any_attribute)
                used = min(spare, lack)
                spare, lack = spare - used, lack - used
            out -= costs * lack
        return out

    def joined(self, tree: set[int]) -> set[int]:
        """The part of a tree that hangs together with the start."""
        seen, edge = {0}, [0]
        while edge:
            edge = [v for u in edge for v in self.near[u] if v in tree and v not in seen and not seen.add(v)]
        return seen - {0}

    def fill(self, tree: set[int], rng: random.Random, noise: float) -> set[int]:
        """Spend the points left on the best ways, by worths drawn anew each time so that different trees come out."""
        worth = [1.0, self.ehp_weight + rng.random() ** 2] + [costs * rng.random() ** 3 for _, costs in self.limits]
        worth[0], worth[1] = 100 * worth[0], 100 * worth[1]
        shaken = [(sum(map(float.__mul__, worth, e)) + x) * (1 + noise * (2 * rng.random() - 1)) for e, x in zip(self.effects, self.extra)]
        far = rng.choice((4, 6, 9, FAR))
        while len(tree) < self.points:
            left = min(far, self.points - len(tree))
            lost = self.keep - tree
            came, gain, order = dict.fromkeys(tree | {0}), dict.fromkeys(tree | {0}, 0.0), []
            edge = list(came)
            for depth in range(1, (self.points if lost else left) + 1):
                following = {}
                for u in edge:
                    so_far = gain[u]
                    for v in self.near[u]:
                        if v not in came:
                            g = so_far + shaken[v]
                            if v not in following or g > following[v][0]:
                                following[v] = (g, u)
                if not following:
                    break
                for v, (g, u) in following.items():
                    came[v], gain[v] = u, g
                    order.append((g / depth ** 0.9 * (1 + noise * (rng.random() - 0.5)), v))
                edge = list(following)
                if lost and not lost.isdisjoint(following):
                    break
            if lost:
                goal = next((v for v in edge if v in lost), None)
                if goal is None:
                    return tree
            else:
                best, goal = max(order, default=(0.0, None))
                if best <= 1e-7:
                    return tree
            while goal is not None and goal not in tree and goal != 0:
                tree.add(goal)
                goal = came[goal]
        return tree


def search(model: Model, tree: set[int], seconds: float, seed: int, heat: float) -> tuple[list[tuple[float, set[int]]], int]:
    """The best tree found and the best that differs in at least APART passives, with their rough scores, and how many were tried.
    The second is there because the sums are off by more than close trees differ. heat: the loss in score still taken now and then at first."""
    rng, start = random.Random(seed), time.time()
    here = best = set(tree)
    now = top = model.score(here)
    tried, other, second = 0, None, -math.inf
    while (gone := (time.time() - start) / seconds) < 1:
        warmth = heat * 0.02 ** gone
        taken = sorted(here - model.keep)
        if not taken:
            break
        cut = set(here)
        if rng.random() < 0.2:  # everything around one passive
            around, edge = set(), [rng.choice(taken)]
            for _ in range(rng.randint(2, 8)):
                around |= set(edge)
                edge = [v for u in edge for v in model.near[u] if v not in around]
            cut -= around - model.keep
        else:
            cut -= set(rng.sample(taken, min(len(taken), 1 + int(rng.random() * rng.random() * 7))))
        cut = model.joined(cut)
        trial = model.fill(cut, rng, rng.choice((0.15, 0.6)))
        tried += 1
        if len(trial) > model.points or not model.keep <= trial:
            continue
        got = model.score(trial)
        if got > second and len(trial ^ tree) >= APART:
            other, second = set(trial), got
        if got > now or rng.random() < math.exp((got - now) / warmth):
            here, now = trial, got
            if got > top:
                best, top = set(trial), got
    return [(top, best)] + ([(second, other)] if other and other != best else []), tried
