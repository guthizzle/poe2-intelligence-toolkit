#!/usr/bin/env python3
"""Campaign .build order check: every passive must connect when it unlocks.

The owner (2026-12-21): the Frenzy Spiral campaign .build looks frozen:
the in-game planner showed a planned node with no highlighted route to it.
The act trees had been rebuilt, but the unlock order (level_interval start
of each passive) still came from the old trees, so some passives unlocked
before the nodes that join them to the tree. The planner can't route to
them and stops.

This reads a GGG .build file (JSON), sorts its passives by the level they
unlock, and checks that each one touches the class start or a passive that
unlocked at the same level or earlier. Free quest passives and ascendancy
nodes are skipped (they don't connect to the main tree).

Usage:
  python tools/build_order_check.py "<campaign>.build" [--class Ranger]

Exit code 1 when any passive is disconnected at its unlock level.
"""
import argparse
import json
import os
import sys
from itertools import groupby

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tree_path as tp  # noqa: E402

CLASS_OF = {"Ranger": "Ranger", "Warrior": "Warrior", "Witch": "Witch", "Sorceress": "Sorceress",
            "Monk": "Monk", "Mercenary": "Mercenary", "Huntress": "Huntress", "Druid": "Druid",
            "Duelist": "Duelist", "Shadow": "Shadow"}


def check(build: dict, cls: str):
    nodes = tp.load_tree()
    by_sid = {n["stringId"]: i for i, n in nodes.items() if isinstance(n, dict) and n.get("stringId")}
    g = tp.main_graph(nodes, {by_sid.get(p["id"]) for p in build["passives"]})
    free = {i for i, n in nodes.items() if isinstance(n, dict) and n.get("isFreeAllocate")}
    starts = [i for i, n in nodes.items() if isinstance(n, dict) and cls in tp._vals(n.get("classesStart"))]
    if not starts:
        sys.exit(f"no class start for {cls}")
    have = set(starts)
    unknown, bad = [], []

    def unlocks(p: dict) -> int:
        return p.get("level_interval", [0])[0]  # an endgame file gives no levels: everything shows from the start

    passives = sorted(build["passives"], key=unlocks)
    for level, group in groupby(passives, key=unlocks):
        pend = []
        for p in group:
            i = by_sid.get(p["id"])
            if i is None:
                unknown.append(p["id"])
            elif not nodes[i].get("ascendancyName") and i not in free:
                pend.append(i)
        moved = True
        while moved:  # same-level passives may join in any order
            moved = False
            for i in list(pend):
                if g.get(i, set()) & have:
                    have.add(i); pend.remove(i); moved = True
        bad += [(level, nodes[i].get("name"), nodes[i]["stringId"]) for i in pend]
        have |= set(pend)
    return len(passives), bad, unknown


def cut_off(build: dict, cls: str) -> list[tuple[int, str, str]]:
    """Passives that a respec leaves on their own: (level, name, stringId) for each still shown when the ones that joined it have ended."""
    nodes = tp.load_tree()
    by_sid = {n["stringId"]: i for i, n in nodes.items() if isinstance(n, dict) and n.get("stringId")}
    rows = [(by_sid[p["id"]], *(p.get("level_interval") or (0, 100))) for p in build["passives"] if p["id"] in by_sid]
    rows = [r for r in rows if not nodes[r[0]].get("ascendancyName") and not nodes[r[0]].get("isFreeAllocate")]
    start = {i for i, n in nodes.items() if isinstance(n, dict) and cls in tp._vals(n.get("classesStart"))}
    out = []
    for level in sorted({hi + 1 for _, _, hi in rows if hi < 100}):
        shown = {i for i, lo, hi in rows if lo <= level <= hi}
        joined = tp.walk(tp.main_graph(nodes, shown | {by_sid.get(p["id"]) for p in build["passives"]}), start, shown)
        out += [(level, nodes[i].get("name", "?"), nodes[i]["stringId"]) for i in sorted(shown - joined)]
    return out


def astray(build: dict, cls: str) -> list[tuple[int, list[str], list[str]]]:
    """Small passives the planner shows without the notable, keystone or jewel socket they are for: (first level, names, stringIds) of each group.
    The cluster being taken at a level may be unfinished, one for each weapon set."""
    nodes = tp.load_tree()
    by_sid = {n["stringId"]: i for i, n in nodes.items() if isinstance(n, dict) and n.get("stringId")}
    rows = [(by_sid[p["id"]], *(p.get("level_interval") or (0, 100))) for p in build["passives"] if p["id"] in by_sid]
    graph = tp.main_graph(nodes, {i for i, _, _ in rows})
    start = next(i for i, n in nodes.items() if isinstance(n, dict) and cls in tp._vals(n.get("classesStart")))
    rows = [r for r in rows if graph.get(r[0]) and not nodes[r[0]].get("isFreeAllocate")]
    levels = sorted({lo for _, lo, _ in rows} | {hi + 1 for _, _, hi in rows if hi < 100})
    shown = [{i for i, lo, hi in rows if lo <= level <= hi} for level in levels]
    branches, said, out = 1 + any(p.get("weapon_set") for p in build["passives"]), {}, []
    for n, level in enumerate(levels):
        loose, _ = tp.on_the_way(nodes, graph, start, shown[n], shown[n + 1:], branches)
        for i in loose:
            said.setdefault(i, level)
    for piece in tp.pieces(graph, set(said)):
        out.append((min(said[i] for i in piece), [f"{tp.view(nodes[i]).get('name', '?')} ({i})" for i in sorted(piece)], [nodes[i]["stringId"] for i in sorted(piece)]))
    return sorted(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("build")
    ap.add_argument("--class", dest="cls", default=None, help="class name; default from the file's ascendancy")
    a = ap.parse_args()
    try:
        with open(a.build, encoding="utf-8") as f:
            b = json.load(f)
    except ValueError:
        sys.exit(f"{a.build} isn't an in-game planner file. This reads the .build file; for a Path of Building .xml use build_check.py, or make the .build with ingame_build.py.")
    cls = a.cls or next((c for c in CLASS_OF if str(b.get("ascendancy", "")).startswith(c)), None)
    if not cls:
        sys.exit("can't tell the class from the file; pass --class")
    n, bad, unknown = check(b, cls)
    for level, name, sid in bad:
        print(f"level {level}: {name} ({sid}) unlocks before anything joins it to the tree")
    if unknown:
        print(f"note: {len(unknown)} passive id(s) not in the pinned tree: {', '.join(unknown[:5])}")
    for level, name, sid in cut_off(b, cls):
        print(f"WARNING: level {level}: {name} ({sid}) loses the passives that joined it to the tree, by a respec")
    loose = astray(b, cls)
    for level, names, _ in loose:
        print(f"level {level}: small passives that lead to no notable, keystone or jewel socket: {', '.join(names)}")
    print(f"OK: all {n} passives connect when they unlock, and every small one leads somewhere" if not bad + loose else f"FAIL: {len(bad)} disconnected, {len(loose)} groups of small passives that lead nowhere")
    sys.exit(1 if bad or loose else 0)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
