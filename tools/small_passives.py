#!/usr/bin/env python3
"""What small passives are worth on their own, per point, beside the whole clusters in reach: measured in PoB on this build.

  python tools/small_passives.py <build.xml> --loadout "<name>" [--goal "dps * area ** 0.5"] [--ehp-weight 0.3] [--top 10] [--reach 6]

A cluster usually pays best, but not always: what strengthens small passives (Titan's Hulking Form), or one line the build multiplies, can
make a small one better than any cluster. PoB counts all of that, so the question is only what a point gives. A small passive that leads
to no notable, keystone or jewel socket is worth its point when, with the way to it counted, it gives more a point than the best whole
cluster in reach, and at least LEAST. Anything less is filler. `tree_search.py` takes them and `build_check.py` passes them by this
same `judge`; this command only lists the best of both. Changes nothing.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path
from typing import Callable, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fight_rows  # noqa: E402
import tree_path as tp  # noqa: E402
from formula import Formula  # noqa: E402

BIG = ("notable", "keystone")
LEAST = 0.5      # points of score (1 is 1% damage) a small passive has to give for its point, however poor the clusters are: our choice
CLEARLY = 1.25   # a search takes one only when it gives this many times the best cluster, so that it still wins with other settings: our choice
REACH = 18       # the most points a cluster in the comparison may cost, its way included
GOAL = "dps * area ** 0.5"   # without a goal of its own: damage, and half as much for area
LIFE = 0.3       # and what 1% effective life counts, as in the searches

Scores = Callable[[list[set[int]]], list[float]]


class Verdict(NamedTuple):
    each: dict[int, float]    # a small passive on its own: what it gives a point, the way only it needs counted
    bar: float                # the most a whole cluster in reach gives a point
    cluster: set[int]         # that cluster and its way; empty when none is in reach
    pay: set[int]             # the small passives that are worth their points


def ways(graph, have: set[int], most: int, barred: set[int] = frozenset()) -> dict[int, list[int]]:
    """Every passive within `most` points of these: its cheapest way."""
    came, order = dict.fromkeys(have), []
    edge = sorted(came)
    for _ in range(most):
        following = []
        for u in edge:
            for v in sorted(graph.get(u, ())):
                if v not in came and v not in barred:
                    came[v] = u
                    following.append(v)
        order += following
        edge = following
    paths: dict[int, list[int]] = {}
    for v in order:
        paths[v] = [*paths.get(came[v], []), v]
    return paths


def clusters(nodes: dict[int, dict], graph, start: int, barred: set[int] = frozenset()) -> list[set[int]]:
    """The groups of passives between the attribute ones, each holding a notable or keystone."""
    travel = {i for i in graph if tp.kind(nodes[i]) == "attribute"}
    groups = tp.pieces(graph, set(graph) - travel - barred - {start})
    return sorted((g for g in groups if any(tp.kind(nodes[i]) in BIG for i in g)), key=sorted)


def purchases(nodes: dict[int, dict], graph, groups: list[set[int]], tree: set[int], paths: dict[int, list[int]], most: int, closed,
              skip: set[int] = frozenset()) -> list[list[set[int]]]:
    """For every cluster in reach: what it takes to have each notable, all its notables, each ring still open in one that is begun, and all
    of it that leads somewhere, with the way there. closed: a tree less what leads nowhere in it. skip: big passives nobody wants."""
    out = []
    for group in groups:
        big = [i for i in group if tp.kind(nodes[i]) in BIG and i not in tree and i not in skip]
        sets = [set(paths[i]) for i in big if i in paths]
        if len(sets) > 1:
            sets.append(set().union(*sets))
        if group & tree:
            sets += [closed(tree | piece) - tree for piece in tp.pieces(graph, group - tree)]
        if any(i in paths for i in group):
            sets.append(closed(tree.union(*(paths[i] for i in group if i in paths))) - tree)
        sets = [set(s) for s in dict.fromkeys(frozenset(s) for s in sets) if s and len(s) <= most]
        if sets:
            out.append(sorted(sets, key=lambda s: (len(s), sorted(s))))
    return out


def best_cluster(scores: Scores, tree: set[int], offers: list[list[set[int]]]) -> tuple[float, set[int]]:
    """(the most one of these purchases gives a point, that purchase), whether the points for it are there or not."""
    sets = [s for group in offers for s in group]
    now, *after = scores([tree, *(tree | s for s in sets)])
    return max(((got - now) / len(s), s) for got, s in zip(after, sets)) if sets else (0.0, set())


def branch(graph, start: int, tree: set[int], ends: set[int], i: int) -> set[int]:
    """What goes with this passive: all that only it joins to the start, and the way that then leads to none of `ends`."""
    left = tp.connected(graph, start, tree - {i} | {start}) - {start}
    return tree - (left - tp.dead_ends(graph, start, left, ends & left)) | {i}


def judge(scores: Scores, graph, start: int, tree: set[int], alone: set[int], ends: set[int], offers: list[list[set[int]]], over: float = 1.0) -> Verdict:
    """Which of the small passives `alone` in this tree are worth their points. ends: what else the tree's ways lead to. over: how many
    times the best cluster's worth it takes."""
    alone = alone & tree
    bar, cluster = best_cluster(scores, tree, offers)
    parts = {i: branch(graph, start, tree, ends | alone, i) for i in sorted(alone)}
    now, *less = scores([tree, *(tree - b for b in parts.values())])
    each = {i: (now - got) / len(b) for (i, b), got in zip(parts.items(), less)}
    return Verdict(each, bar, cluster, {i for i, x in each.items() if x > over * max(bar, 0.0) and x >= LEAST})


def weakest(scores: Scores, graph, start: int, tree: set[int], ends: set[int], offers: list[list[set[int]]]) -> tuple[list[tuple[float, set[int], int]], list[tuple[float, set[int]]]]:
    """([(what a branch gives a point, its passives, what it ends on)], the least first; [(what a whole cluster in reach gives a point, it)], the best first and no passive twice). A branch is all that only
    this end needs, its way counted, so a jewel far away has to pay for the walk."""
    parts = {frozenset(b): i for i in sorted(ends & tree) if len(b := branch(graph, start, tree, ends, i)) > 1}
    now, *less = scores([tree, *(tree - b for b in parts)])
    sets, better = [s - tree for group in offers for s in group if s - tree], []
    _, *more = scores([tree, *(tree | s for s in sets)])
    for gain, s in sorted((((got - now) / len(s), s) for got, s in zip(more, sets)), key=lambda x: (-x[0], sorted(x[1]))):
        if gain > 0 and not any(s & t for _, t in better):
            better.append((gain, s))
    return sorted((((now - s) / len(b), set(b), i) for (b, i), s in zip(parts.items(), less)), key=lambda x: (x[0], x[2])), better


class OnBuild:
    """One open loadout, scored the way the searches do: percent of the goal, and `life` for a percent of effective life."""

    def __init__(self, pob, nodes: dict[int, dict], cls: str, alloc: set[int], goal: str = GOAL, life: float = LIFE):
        if goal == GOAL and (held := fight_rows.compound_goal(pob.view()["context"]["main_skill"])):
            goal = f"({held}) * area ** 0.5"
        self.pob, self.nodes, self.goal, self.life, self.alloc = pob, nodes, Formula(goal), life, set(alloc)
        self.graph = tp.main_graph(nodes, self.alloc)
        self.start = next(i for i, n in nodes.items() if isinstance(n, dict) and cls in tp._vals(n.get("classesStart")))
        self.barred = {i for i, n in nodes.items() if isinstance(n, dict) and n.get("classesStart")} - {self.start}
        self.tree = {i for i in self.alloc if self.graph.get(i) and i != self.start and not nodes[i].get("isFreeAllocate")}
        if self.goal.skills:
            pob.watch(self.goal.skills)
        self.base = pob.eval()
        self.seen: dict[frozenset, float] = {}

    def worth(self, m: dict) -> float:
        def more(new: float, old: float) -> float:
            return 100 * math.log(max(new, 1e-9) / old) if old > 0 else 0.0
        return more(self.goal.of(m), self.goal.of(self.base)) + self.life * more(m["ehp"], self.base["ehp"])

    def scores(self, trees: list[set[int]]) -> list[float]:
        new = [t for t in dict.fromkeys(map(frozenset, trees)) if t not in self.seen]
        for t, m in zip(new, self.pob.eval_all([{"add": sorted(t - self.alloc), "remove": sorted(self.tree - t)} for t in new]) if new else ()):
            self.seen[t] = self.worth(m)
        return [self.seen[frozenset(t)] for t in trees]

    def closed(self, tree: set[int]) -> set[int]:
        """The tree less the small passives that lead nowhere in it."""
        gone = tp.small_dead_ends(self.nodes, self.graph, self.start, tree)
        return tp.connected(self.graph, self.start, tree - gone | {self.start}) - {self.start}

    def offers(self, most: int = REACH) -> list[list[set[int]]]:
        paths = ways(self.graph, self.tree | {self.start}, most, self.barred)
        return purchases(self.nodes, self.graph, clusters(self.nodes, self.graph, self.start, self.barred), self.tree, paths, most, self.closed)

    def big(self, passives: set[int]) -> str:
        return ", ".join(str(tp.view(self.nodes[i]).get("name", i)) for i in sorted(passives) if tp.kind(self.nodes[i]) in BIG) or "the rest of one begun"

    def judge(self, alone: set[int]) -> Verdict:
        ends = {i for i in self.tree if tp.kind(self.nodes[i]) in tp.WHOLE}
        return judge(self.scores, self.graph, self.start, self.tree, alone, ends, self.offers())

    def weakest(self, offers: list[list[set[int]]] | None = None) -> tuple[list[tuple[float, set[int], int]], list[tuple[float, set[int]]]]:
        return weakest(self.scores, self.graph, self.start, self.tree, {i for i in self.tree if tp.kind(self.nodes[i]) in tp.WHOLE}, self.offers() if offers is None else offers)

    def in_reach(self, most: int) -> list[tuple[float, list[int]]]:
        """Every small passive within `most` points: (what it gives a point, its way), the best first."""
        found = [p for v, p in ways(self.graph, self.tree | {self.start}, most, self.barred).items() if tp.kind(self.nodes[v]) == "small"]
        now, *after = self.scores([self.tree, *(self.tree | set(p) for p in found)])
        return sorted((((got - now) / len(p), p) for got, p in zip(after, found)), key=lambda x: (-x[0], x[1]))


def report(pob, info: dict, goal: str = GOAL, life: float = LIFE, reach: int = 6, top: int = 10) -> dict:
    """The best small passives and the best whole clusters near the open loadout, in percent of the goal for every point."""
    nodes, cls = tp.load_tree(), info["context"]["class"]
    tp.seen_as(cls, info["context"].get("ascendancy"))
    on = OnBuild(pob, nodes, cls, {n["id"] for n in pob.view()["nodes"] if not n.get("granted")}, goal, life)
    smalls, sets = on.in_reach(reach), [s for group in on.offers() for s in group]
    now, *after = on.scores([on.tree, *(on.tree | s for s in sets)])
    rows, shown = sorted((((got - now) / len(s), s) for got, s in zip(after, sets)), key=lambda x: (-x[0], sorted(x[1]))), []
    for x, s in rows:                         # each cluster once, in its best way
        if len(shown) < top and all(not s & t for _, t in shown):
            shown.append((x, s))
    best = rows[0][0] if rows else 0.0
    lone = tp.small_dead_ends(nodes, on.graph, on.start, on.tree)
    said = on.judge(lone) if lone else None
    return {"skill": info["context"]["main_skill"], "goal": goal, "life_weight": life, "best_cluster": round(best, 2), "beat_it": sum(x > max(best, LEAST) for x, _ in smalls),
            "small": [{"passive": tp.describe(nodes, p[-1]), "a_point": round(x, 2), "points": len(p)} for x, p in smalls[:top]],
            "clusters": [{"cluster": on.big(s), "a_point": round(x, 2), "points": len(s)} for x, s in shown],
            "taken_alone": [{"passive": tp.describe(nodes, i), "a_point": round(x, 2), "worth_it": i in said.pay} for i, x in sorted(said.each.items(), key=lambda r: -r[1])] if said else []}


def main() -> None:
    from pob_headless import Pob
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--goal", default=GOAL, help="what to raise, a formula over PoB's numbers (tools/formula.py); default %(default)s")
    ap.add_argument("--ehp-weight", type=float, default=LIFE)
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--reach", type=int, default=6, help="how many points away a small passive may be (default %(default)s)")
    a = ap.parse_args()
    with Pob() as pob:
        info = pob.load(a.build)
        r = report(pob, pob.loadout(a.loadout) if a.loadout else info, a.goal, a.ehp_weight, a.reach, a.top)
    print(f"{a.build.name}, {a.loadout or 'its open loadout'}, {r['skill']}: what every point gives, the way counted, in % of {a.goal} plus {a.ehp_weight:g} for 1% effective life")
    print("Small passives on their own:")
    for x in r["small"]:
        print(f"  {x['a_point']:5.2f}  {x['passive']}" + (f", {x['points']} points with the way" if x["points"] > 1 else ""))
    print("Whole clusters, each once:")
    for x in r["clusters"]:
        print(f"  {x['a_point']:5.2f}  {x['points']} points: {x['cluster']}")
    print(f"{r['beat_it']} small passives beat every whole cluster in reach (best {r['best_cluster']:.2f} a point).")
    for x in r["taken_alone"]:
        print(f"taken now, leading nowhere: {x['passive']}: {x['a_point']:.2f} a point, " + ("worth it" if x["worth_it"] else "filler"))


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
