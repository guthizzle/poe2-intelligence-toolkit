#!/usr/bin/env python3
"""The order to give passives back and take new ones in, from the tree a character has to the tree of a loadout.

  python tools/respec_order.py <build.xml> --to "<loadout>" --from "<loadout>"            from an earlier loadout of the same file, or of --from-file <old.xml>
  python tools/respec_order.py <build.xml> --to "<loadout>" --character <name>            from the tree a saved character has (tools/characters.py)
        [--level 40]     the level the points are counted at (default: the loadout's)

At every step the tree stays joined, no more points are out than the level has, and what the character wears keeps the attributes it asks for:
where giving a passive back would take those away, the passives that bring them come first. PoB then counts the attributes after each step, with the
gear of the tree it starts from. New gear goes on after the last step, or earlier where it says so. Passives the level has no point for yet come last, as "later".
An attribute passive that
stays but gives another attribute is changed where it stands, for gold (one guide says so: mobalytics.gg, respec). Ascendancy passives are left out: they are given back and taken by themselves. `ingame_build.py` writes this order into the planner file, and
`build_check.py` fails a stage where no order keeps the gear on. Changes nothing.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, deque
from pathlib import Path
from typing import Callable, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_stages  # noqa: E402
import tree_path as tp  # noqa: E402
from pob_headless import Pob, PobError, level_in  # noqa: E402

ATTRIBUTES = {"str": "Strength", "dex": "Dexterity", "int": "Intelligence"}
GIVES = re.compile(r"^\+(\d+) to (.+)$")
MANY = 7         # turns between giving back and taking, above which a description says how to go on instead of each
MOST = 600       # steps after which there is no order: more than twice every passive a character can have

Tree = dict[int, tuple[int, str]]      # passive: (its weapon set or 0, the attribute picked or "")


class Step(NamedTuple):
    kind: str         # "refund", "take", "change" (another attribute on one that stays) or "later" (a take the level has no point for yet)
    id: int
    weapon_set: int
    pick: str


class NoOrder(ValueError):
    pass


def gives(node: dict, pick: str) -> Counter:
    """The attributes a passive gives by its own words."""
    if node.get("isAttribute"):
        return Counter({pick: 5} if pick else {})
    out: Counter = Counter()
    stats = node.get("stats") or []
    for line in stats.values() if isinstance(stats, dict) else stats:
        if m := GIVES.match(str(line)):
            for a, word in ATTRIBUTES.items():
                if word in m[2] or m[2] == "all Attributes":
                    out[a] += int(m[1])
    return out


def spent(tree: Tree) -> int:
    n = Counter(s for s, _ in tree.values())
    return n[0] + max(n[1], n[2])


def joined(graph, start: int, tree: Tree) -> bool:
    """Whether every passive joins the start: a shared one through shared ones, one of a weapon set through those and its own set's."""
    shared = {i for i, (s, _) in tree.items() if not s}
    if shared - tp.connected(graph, start, shared | {start}):
        return False
    return all(not (own := {i for i, (s, _) in tree.items() if s == n}) - tp.connected(graph, start, shared | own | {start}) for n in (1, 2))


def order(nodes: dict[int, dict], graph, start: int, was: Tree, now: Tree, points: int, spare: dict[str, float]) -> list[Step]:
    """The steps. spare: how much more of each attribute the character has than its gear asks for."""
    have, steps, spare = dict(was), [], Counter({a: spare.get(a, 0) for a in ATTRIBUTES})
    worth = lambda i, t: gives(nodes[i], t[i][1])  # noqa: E731

    def do(kind: str, i: int, at: tuple[int, str]) -> None:
        steps.append(Step(kind, i, *at))
        if kind == "refund":
            spare.subtract(gives(nodes[i], at[1]))
            del have[i]
        else:
            spare.update(gives(nodes[i], at[1]))
            have[i] = at

    def turn(i: int) -> tuple[int, int]:
        """(how much a worn thing would lack if this attribute passive were changed now, the passive)."""
        after = Counter(spare)
        after.subtract(worth(i, have))
        after.update(worth(i, now))
        return sum(max(0, min(-after[a], spare[a] - after[a])) for a in ATTRIBUTES), i

    def change(i: int) -> None:
        spare.subtract(gives(nodes[i], have[i][1]))
        do("change", i, now[i])

    def way() -> list[int]:
        """The next new passives in reach: the way to one that gives an attribute the refunds still to come take away, else to the nearest big one."""
        lost: Counter = Counter()
        for i in have:
            if have[i] != now.get(i):
                lost.update(worth(i, have))
                lost.subtract(worth(i, now) if i in now else {})
        short = {a for a in ATTRIBUTES if lost[a] > spare[a]}
        for n in (0, 1, 2):
            own = {i for i, (s, _) in have.items() if s in (0, n)} | {start}
            todo = {i for i, (s, _) in now.items() if s == n and i not in have}
            came, queue, goal, brings = dict.fromkeys(own), deque(sorted(own)), None, None
            last = None
            while queue:
                u = queue.popleft()
                for v in sorted(graph.get(u, ())):
                    if v in todo and v not in came:
                        came[v], last = u, v
                        queue.append(v)
                        if goal is None and tp.kind(nodes[v]) in tp.WHOLE:
                            goal = v
                        if brings is None and any(worth(v, now)[a] for a in short):
                            brings = v
            end = brings or goal or last
            path = []
            while end is not None and end not in own:
                path.append(end)
                end = came[end]
            if path:
                return path[::-1]
        return []

    def back(i: int) -> tuple | None:
        """How good it is to give this one back now, or None if that would cut the tree."""
        less = {k: v for k, v in have.items() if k != i}
        if not joined(graph, start, less):
            return None
        short = sum(max(0, n - spare[a]) for a, n in worth(i, have).items())
        near = steps and steps[-1].kind == "refund" and steps[-1].id in graph.get(i, ())
        return short, spent(less) >= spent(have), sum(worth(i, have).values()), not near, i

    def bridge() -> list[int]:
        """The new passives that join what stays, but now hangs on passives to be given back, to the rest of what stays."""
        stay = {i for i in have if i in now and have[i][0] == now[i][0]}
        for n in (0, 1, 2):
            mine = {i for i in stay if have[i][0] in (0, n)}
            sure = tp.connected(graph, start, mine | {start})
            came, queue = dict.fromkeys(sure), deque(sorted(sure))
            while queue:
                u = queue.popleft()
                for v in sorted(graph.get(u, ())):
                    if v in came or v not in mine and (v in have or now.get(v, (9, ""))[0] not in (0, n)):
                        continue
                    came[v] = u
                    if v in mine:
                        path = []
                        while u not in sure:
                            path.append(u)
                            u = came[u]
                        return path[::-1]
                    queue.append(v)
        return []

    while have != now:
        if len(steps) > MOST:
            raise NoOrder("no order of refunds leads from one tree to the other with these points")
        turns = sorted(turn(i) for i in have if i in now and have[i] != now[i] and have[i][0] == now[i][0])
        if turns and not turns[0][0]:
            change(turns[0][1])
            continue
        old = [i for i in have if i not in now or have[i][0] != now[i][0]]
        can = sorted(b for i in old if (b := back(i)))
        if can and not can[0][0]:      # as many as go at once, so that the player doesn't go to and fro
            do("refund", can[0][-1], have[can[0][-1]])
            continue
        path = way()
        if path and spent({**have, path[0]: now[path[0]]}) <= points:
            do("take", path[0], now[path[0]])
            continue
        if not old and turns:
            change(turns[0][1])
            continue
        if not old:
            for i in path or [i for i in now if i not in have]:     # nothing left to give back: the rest waits for levels
                do("later", i, now[i])
            continue
        if not can:   # only what stays holds the rest up: give an end of it back and take it again later
            link = bridge()
            while link and spent(have | {i: now[i] for i in link}) > points:
                if not (ends := sorted(b for i in have if i not in link and (b := back(i)))):
                    break
                do("refund", ends[0][-1], have[ends[0][-1]])
            if not link or spent(have | {i: now[i] for i in link}) > points:
                raise NoOrder("no passive can be given back without cutting the tree")
            for i in link:
                do("take", i, now[i])
            continue
        i = can[0][-1]
        do("refund", i, have[i])
    return steps


def tree_in(pob: Pob, nodes: dict[int, dict], loadout: str | None, level: int | None) -> tuple[dict, dict, Tree]:
    """(what PoB says of the loadout, its view, its tree without rewards, ascendancy and what items grant)."""
    info = pob.loadout(loadout, level) if loadout else None
    view = pob.view()
    names = {word: a for a, word in ATTRIBUTES.items()}
    tree = {}
    for n in view["nodes"]:
        real = nodes.get(n["id"], {})
        if n.get("granted") or n.get("ascendancy") or real.get("ascendancyName") or real.get("isFreeAllocate") or real.get("classesStart"):
            continue
        tree[n["id"]] = (n.get("weapon_set") or 0, names.get(n["name"], "") if n.get("attribute") else "")
    return info, view, tree


class Plan(NamedTuple):
    steps: list[Step]
    faults: list[str]        # steps after which the worn gear lacks an attribute, in words
    gear: str                # when the new gear has to be on, if the old one can't be worn to the end
    names: dict[int, str]
    later: dict[int, tuple[int, int]] = {}      # a passive the level has no point for yet: (the points it needs, the level they come)


def to_come(was: Tree, steps: list[Step], level: int, points: int) -> dict[int, tuple[int, int]]:
    """When the passives left for the next levels are bought: each weapon set's own beside the other's, after the shared ones before them."""
    tree, spare, out = {i: s for i, (s, _) in was.items()}, points - build_stages.points(level), {}
    for s in steps:
        if s.kind == "refund":
            del tree[s.id]
            continue
        tree[s.id] = s.weapon_set
        if s.kind == "later":
            n = Counter(tree.values())
            need = n[0] + (n[s.weapon_set] if s.weapon_set else max(n[1], n[2])) - spare
            out[s.id] = need, next((lv for lv in range(level, 101) if build_stages.points(lv) >= need), 100)
    return out


def plan(pob: Pob, target: Path, to: str, source: Path, was: str | None, level: int | None = None) -> Plan:
    """The order from one loadout, or a saved character, to another loadout. Leaves the source open in this PoB."""
    nodes = tp.load_tree()
    info = pob.load(target)
    info, view, new = tree_in(pob, nodes, to, level)
    level = level or info["context"]["level"]
    cls = info["context"]["class"]
    points = build_stages.points(level) + view["points"]["extra"]
    first = pob.load(source)
    got, _, old = tree_in(pob, nodes, was, None)
    base = (got or first)["base"]
    if (got or first)["context"]["class"] != cls:
        raise PobError(f"the tree to start from is a {(got or first)['context']['class']}'s, the loadout a {cls}'s")
    tp.seen_as(cls, info["context"].get("ascendancy"))
    graph = tp.main_graph(nodes, set(old) | set(new))
    start = next(i for i, n in nodes.items() if isinstance(n, dict) and cls in tp._vals(n.get("classesStart")))
    whole = lambda t: {i: x for i, x in t.items() if i in graph}  # noqa: E731
    steps = order(nodes, graph, start, whole(old), whole(new), max(points, spent(whole(old))), {a: base[a] - base["req_" + a] for a in ATTRIBUTES})
    names = {i: tp.view(nodes[i]).get("name", str(i)) for i in {*old, *new} if i in nodes}
    return Plan(steps, *proved(pob, steps, set(old), names), names, to_come(whole(old), steps, level, max(points, spent(whole(old)))))


def proved(pob: Pob, steps: list[Step], old: set[int], names: dict[int, str]) -> tuple[list[str], str]:
    """PoB's own count after each step, on the gear of the tree it starts from: (the steps that leave it without an attribute it has before and
    after, from which step that gear lacks what the new tree doesn't bring either)."""
    have, picks, rows = set(old), {}, []
    fresh: set[int] = set()     # taken, or taken again: not what the open file has there

    def short() -> dict[str, float]:
        m = pob.eval(add=sorted(i for i in fresh if i not in picks), remove=sorted(old - have | old & fresh), picks=[{"id": i, "to": ATTRIBUTES[a]} for i, a in sorted(picks.items())])
        return {a: m["req_" + a] - m[a] for a in ATTRIBUTES if m["req_" + a] > m[a]}

    first = short()
    for n, s in enumerate(steps, 1):
        if s.kind == "refund":
            have.discard(s.id)
            fresh.discard(s.id)
            picks.pop(s.id, None)
        else:
            have.add(s.id)
            fresh.add(s.id)
            if s.pick:
                picks[s.id] = s.pick
        if s.kind in ("refund", "change"):      # taking one never takes an attribute away
            rows.append((n, s, short()))
    last = short()
    most = {a: max(first.get(a, 0), last.get(a, 0)) for a in ATTRIBUTES}
    said = lambda lack: " and ".join(f"{x:.0f} {ATTRIBUTES[a]}" for a, x in lack.items())  # noqa: E731
    out = [f"after step {n}, {names.get(s.id, s.id)} {'changed' if s.kind == 'change' else 'given back'}, the worn gear lacks {said(bad)}"
           for n, s, lack in rows if (bad := {a: x for a, x in lack.items() if x > most[a]})]
    new = {a: x for a, x in last.items() if x > first.get(a, 0)}
    at = next((s for _, s, lack in rows if any(x > first.get(a, 0) for a, x in lack.items())), None)
    return out, f"the gear worn before lacks {said(new)} in the new tree: have the new gear on before {names.get(at.id, at.id)} [{at.id}] is {'changed' if at.kind == 'change' else 'given back'}" if new and at else ""


def told(p: Plan) -> list[str]:
    """The steps in words, neighbours of a kind in one line."""
    out, run = [], []
    words = {"refund": "give back", "take": "take", "change": "change the attribute of", "later": "take with the next levels"}
    for s in [*p.steps, None]:
        if run and (s is None or (s.kind, s.weapon_set) != (run[0].kind, run[0].weapon_set)):
            what = ", ".join(p.names.get(x.id, str(x.id)) + (f" ({ATTRIBUTES[x.pick]})" if x.pick and p.names.get(x.id) != ATTRIBUTES[x.pick] else "") + f" [{x.id}]" for x in run)
            out.append(f"{words[run[0].kind]} {len(run)}" + (f" in weapon set {run[0].weapon_set}" if run[0].weapon_set else "") + f": {what}")
            run = []
        if s:
            run.append(s)
    return out


def labels(p: Plan) -> dict[int, str]:
    """What the planner says at each new or changed passive: its number among the new ones."""
    last = {s.id: s for s in p.steps if s.kind == "take"}      # one that is lent on the way counts where it comes back
    own = [s for s in p.steps if last.get(s.id) is s]
    out = {s.id: f"New, number {n} of {len(own)}" + (f", weapon set {s.weapon_set}" if s.weapon_set else "") for n, s in enumerate(own, 1)}
    return out | {s.id: f"Change to {ATTRIBUTES[s.pick]}" for s in p.steps if s.kind == "change" and s.pick}


def in_short(p: Plan) -> str:
    """The order in a few sentences, for a planner file's description: what goes, by its big passives, and which numbers come between."""
    number = {i: int(re.search(r"number (\d+)", x)[1]) for i, x in labels(p).items() if x.startswith("New")}
    big, out, run = {i for i in p.names if tp.kind(tp.load_tree()[i]) in tp.WHOLE}, [], []
    for s in [*p.steps, None]:
        if run and (s is None or s.kind != run[0].kind):
            ids, few = [x.id for x in run], sorted({p.names[x.id] for x in run if x.id in big})
            if run[0].kind == "refund":
                small = len(ids) - sum(i in big for i in ids)
                out.append("give back " + (f"{len(ids)}: " if few and small else "") + " and ".join([", ".join(few)] * bool(few) + [f"{small} small" + (" ones" if small > 1 else " one") + ("" if few or small > 3 else " (" + ", ".join(p.names[i] for i in ids) + ")")] * bool(small)))
            elif run[0].kind == "take" and (n := [number[i] for i in ids if i in number]):
                out.append(f"take new number {min(n)}" + (f" to {max(n)}" if len(n) > 1 else ""))
            elif run[0].kind == "change":
                out.append(f"change {len(ids)} attribute passive{'s' * (len(ids) > 1)}")
            run = []
        if s:
            run.append(s)
    if len(out) > MANY:
        out = [*out[:2], "take the new ones by their numbers and give another old one back each time the points run out, attributes last"]
    said = ", then ".join(out)
    return said[:1].upper() + said[1:] + "." + (f" {p.gear[0].upper()}{p.gear[1:]}." if p.gear else "")


def source_of(build: Path, was: str | None, character: str | None) -> tuple[Path, str | None]:
    if character:
        import characters
        file = characters.saved(character)
        if not file.exists():
            raise PobError(f"no saved character is called {character}: python tools/characters.py")
        return file, None
    return build, was


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--to", required=True, metavar="LOADOUT")
    one = ap.add_mutually_exclusive_group(required=True)
    one.add_argument("--from", dest="was", metavar="LOADOUT")
    one.add_argument("--character", metavar="NAME")
    ap.add_argument("--from-file", type=Path, metavar="XML", help="the file --from is in, when it is another one")
    ap.add_argument("--level", type=int)
    a = ap.parse_args()
    try:
        with Pob() as pob:
            p = plan(pob, a.build, a.to, *source_of(a.from_file or a.build, a.was, a.character), a.level or level_in(a.to))
    except (PobError, NoOrder) as e:
        print(e, file=sys.stderr)
        return 1
    n = Counter(s.kind for s in p.steps)
    print(f"{n['refund']} passives given back, {n['take']} taken, {n['change']} changed" + (f", {n['later']} later" if n["later"] else ""))
    for i, line in enumerate(told(p), 1):
        print(f"{i}. {line}")
    if p.gear:
        print(f"note: {p.gear}")
    print("\n".join(f"FAIL {x}" for x in p.faults) or "The worn gear keeps its attributes at every step (PoB).")
    return 1 if p.faults else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
