#!/usr/bin/env python3
"""Read a build's passive tree and price tree changes in points.

Every tree suggestion must name the node, its stats, what it replaces and the
points it costs (governance/how-to-build.md). This tool
gives those numbers from the pinned PoB tree (vendor/pob-poe2, TreeData/1_0).

Usage:
  python tools/tree_path.py node "<name or id>"
      stats of a node (every node with that name).
  python tools/tree_path.py list <build.xml> [--all]
      allocated keystones, notables and jewel sockets with stats (--all adds
      small nodes); attribute picks shown as Str/Dex/Int.
  python tools/tree_path.py add <build.xml> "<node>"
      cheapest path from the allocated tree: points and each node on the way.
  python tools/tree_path.py remove <build.xml> "<node>"
      points refunded: the node plus every node that would no longer connect
      to the class start.
  python tools/tree_path.py swap <build.xml> --drop "<node>" --add "<node>"
      refund the drop, then path the add from what is left; net points.
  python tools/tree_path.py reach <build.xml> [--radius small|medium|large|"very large"] [--keystones]
      what a radius jewel (Time-Lost and the like) reaches in every socket: notables taken and not, small passives, and the points
      to get there and to take them. Small unless the jewel says otherwise.
      --keystones: what From Nothing reaches around every keystone, whichever socket holds it.
  python tools/tree_path.py sockets [--radius small|medium|large|"very large"] [--wider] [--oracle] [--keystones] [--by notables|small] [--json]
      no build needed: how many notables and how many small passives lie within every jewel socket's radius, the most first. Without
      --radius: all four, side by side. --wider: with Baryanic Leylines, which only widens Time-Lost jewels that aren't unique.
      --oracle: with the passives only an Oracle with The Unseen Path can take. --keystones: around every keystone in place of a socket,
      for the Oracle's Entwined Realities, which reaches very large.

Every command that reads a build takes --loadout "<name>"; without it the last tree in the file counts.
Ascendancy nodes are left out of main-tree point counts. Weapon-set passive
points and the game's own respec rules are not modelled. Run
`python tools/pob_sync.py` first. No third-party dependencies.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import pob_facts  # noqa: E402



def options(node: dict) -> dict[int, str]:
    """{PoB's id: what a plan calls it} for each choice of a passive. Choices of one name (Goddess of Justice: life or mana) are told apart by their text."""
    rows = [o for o in node["options"].values() if o.get("name")] if isinstance(node.get("options"), dict) else []
    names = [o["name"] for o in rows]
    return {o["effectId"]: o["name"] if names.count(o["name"]) == 1 else f"{o['name']}: {'; '.join(o['stats'].values())}" for o in rows if o.get("effectId")}


def load_all() -> dict:
    """The whole tree file: nodes, groups, orbits and classes."""
    return pob_facts.tree_file() or sys.exit("the passive tree is missing: run python tools/pob_sync.py")


def here() -> bool:
    """Whether this copy has the tree. A new one lacks it until setup has run."""
    return bool(pob_facts.rows("tree"))


def load_tree() -> dict[int, dict]:
    return load_all()["nodes"]


def _vals(x) -> list:
    if isinstance(x, dict):
        return [x[k] for k in sorted(x)]
    return list(x or [])


CLASS = ""  # set from the build: switchable nodes show this class's option
ASCENDANCY = ""  # or this ascendancy's, where the class has none


def seen_as(cls: str, ascendancy: str = "") -> None:
    """From here on every passive has the name and lines this class (and ascendancy) gets: 56910 is Untouchable on a Duelist."""
    global CLASS, ASCENDANCY
    CLASS, ASCENDANCY = cls or "", ascendancy or ""


def view(n: dict, cls: str | None = None, ascendancy: str | None = None) -> dict:
    """The node as this class and ascendancy see it, or as the build's do when none is named (switchable nodes have an option for each)."""
    options = n.get("options")
    options = options if isinstance(options, dict) else {}
    opt = options.get(CLASS if cls is None else cls) or options.get(ASCENDANCY if ascendancy is None else ascendancy)
    return {**n, **opt} if isinstance(opt, dict) else n


def ascendancy_nodes(nodes: dict[int, dict], ascendancy: str | None) -> dict[int, dict]:
    """{id: passive} of everything this ascendancy can take, as it sees them. An Abyssal Lich uses the Lich's passives by the same ids, with
    its own in place of some: Umbral Well is 26085, a Lich's Necromantic Conduit."""
    seen = {i: view(n, "", ascendancy) for i, n in nodes.items() if isinstance(n, dict) and ascendancy and n.get("ascendancyName") and not n.get("isOnlyImage")}
    return {i: n for i, n in seen.items() if n["ascendancyName"] == ascendancy}


def stats(n: dict) -> list[str]:
    return [str(s) for s in _vals(view(n).get("stats"))]


CONSTANT = "applies its effect constantly"                 # Lavianga's Spirits: nobody presses it
REVERIE = "life flasks apply their effects constantly"     # the keystone that does the same for plain life flasks
SPENDS_CHARGES = re.compile(r"consumes? [^.\n]*flask charges", re.I)


def needs_pressed_flask(line: str, constant: tuple[bool, bool] = (False, False), spends: bool = False) -> bool:
    """Whether this line of a passive only pays when somebody presses a flask.

    constant: whether a mana flask, and a life flask, runs by itself here. spends: something else uses up flask charges."""
    t = line.lower()
    if "flask" not in t or re.search(r"charm charges|no life flask uses left|companions|consuming", t):
        return False
    if "charge" in t:
        return not spends
    if re.search(r"recovery|recovered|recover ", t) and not re.search(r"\bused?\b|\busing\b", t):
        mana, life = "mana" in t, "life" in t
        return not (constant[0] and (mana or not life) or constant[1] and (life or not mana))
    return True


def flask_only(nodes: dict[int, dict], gear: str) -> dict[int, str]:
    """The passives that give nothing unless a flask is pressed, with their text. gear: all the text of items, gems and passives taken.

    The owner presses no flask, so no tree takes these, not even on the way to something else."""
    low = gear.lower()
    # A constant flask is one whose own text says so; which kind it is stands in its base's name.
    constant = (CONSTANT in low, REVERIE in low)
    out = {}
    for i, n in nodes.items():
        if not isinstance(i, int) or not isinstance(n, dict) or n.get("isKeystone"):
            continue
        lines: list[str] = []
        for s in "\n".join(stats(n)).split("\n"):
            if lines and s[:1].islower():   # the second half of a line the game breaks in two
                lines[-1] += " " + s
            elif s.strip():
                lines.append(s)
        if lines and all(needs_pressed_flask(s, constant, bool(SPENDS_CHARGES.search(gear))) for s in lines):
            out[i] = "; ".join(lines)
    return out


DEFENCE = re.compile(r"^[+-]?[\d.]+%? (?:increased |more |to |of |reduced |less |additional )?(?:Global |maximum |Maximum |all |All |Total )*"
                     r"(?:Life\b|Armour|Evasion|Energy Shield|Defences|Deflection|Stun Threshold|Elemental Ailment Threshold|(?:\w+ |and )*Resistances?\b|(?:\w+ )*Damage taken\b)"
                     r"|^Gain (?:Deflection Rating|Armour|Stun Threshold|Ailment Threshold) equal|^Regenerate .* maximum Life per second|^Defend with|faster start of Energy Shield Recharge"
                     r"|to your (?:Stun|Ailment|Freeze) Threshold$|increased Freeze Threshold|as extra Armour$", re.I)
NOT_YOURS = re.compile(r"\b(?:enem(?:y|ies)|minions?|allies|companions?|totems?|break|penetrate|leech|cost|on kill|flasks?|equipped (?:shield|focus)|shapeshifted|parrying|totem)\b", re.I)


def defensive(n: dict) -> bool:
    """A passive all of whose lines keep the character alive: life, armour, evasion, energy shield, resistances, thresholds, damage taken.
    One that also helps damage, area or speed isn't, and neither is what belongs to one set's shield, focus or form."""
    lines = [s for s in "\n".join(stats(n)).split("\n") if s.strip()]
    return bool(lines) and all(DEFENCE.search(s.strip()) and not NOT_YOURS.search(s) for s in lines)


def kind(n: dict) -> str:
    if n.get("isKeystone"):
        return "keystone"
    if n.get("isNotable"):
        return "notable"
    if n.get("isJewelSocket"):
        return "jewel socket"
    if n.get("isAttribute"):
        return "attribute"
    if n.get("classesStart"):
        return "class start"
    return "small"


def locked(nodes: dict[int, dict], have=()) -> set[int]:
    """Passives that need others taken first, and `have` lacks them: 197 of the 213 are the Oracle's."""
    have = set(have)
    return {i for i, n in nodes.items() if isinstance(n, dict) and n.get("unlockConstraint")
            and not have.issuperset(_vals(n["unlockConstraint"].get("nodes")))}


SECOND_START = re.compile(r"can allocate passive skills from the (\w+)'s starting point", re.I)


def second_starts(nodes: dict[int, dict], have=()) -> list[int]:
    """Class starts the build may also begin from: Pathfinder's Path of the Warrior and Path of the Sorceress."""
    names = {m.group(1).title() for i in have if isinstance(nodes.get(i), dict)
             for m in map(SECOND_START.search, stats(nodes[i])) if m}
    if not names:   # nearly every build, and asked for every passive that joins the tree
        return []
    return [i for i, n in nodes.items() if isinstance(n, dict) and names & set(_vals(n.get("classesStart")))]


def main_graph(nodes: dict[int, dict], have=()) -> dict[int, set[int]]:
    """Undirected main-tree graph (no ascendancy or image-only nodes, and none that `have` leaves locked).
    With a second class start in `have`, that start's first passives also join the build's other starts, at no cost."""
    shut = locked(nodes, have)
    ok = {i for i, n in nodes.items() if isinstance(n, dict) and i not in shut
          and not n.get("ascendancyName") and not n.get("isOnlyImage")}
    g: dict[int, set[int]] = {i: set() for i in ok}
    for i in ok:
        for c in _vals(nodes[i].get("connections")):
            j = c.get("id") if isinstance(c, dict) else c
            if j in ok and j != i:
                g[i].add(j)
                g[j].add(i)
    for second in second_starts(nodes, have):
        for start in [i for i in ok if nodes[i].get("classesStart") and i != second]:
            for i in list(g[second]):
                g[start].add(i)
                g[i].add(start)
    return g


def find(nodes: dict[int, dict], key: str) -> list[int]:
    if key.isdigit() and int(key) in nodes:
        return [int(key)]
    k = key.lower()
    out = []
    for i, n in nodes.items():
        if not isinstance(n, dict):
            continue
        names = [n.get("name", "")] + [o.get("name", "") for o in (n.get("options") or {}).values()
                                       if isinstance(o, dict)]
        if k in (str(x).lower() for x in names):
            out.append(i)
    return sorted(out)


class Build:
    def __init__(self, path: str, nodes: dict[int, dict], loadout: str | None = None):
        root = ET.parse(path).getroot()
        self.cls = root.find("Build").attrib.get("className", "")
        spec = [s for s in root.iter("Spec") if s.attrib.get("treeVersion") == "1_0"]
        if not spec:
            sys.exit("no 1_0 tree spec in this build (old trees are not supported)")
        spec = next((s for s in spec if s.get("title") == loadout), None) if loadout else spec[-1]
        if spec is None:
            sys.exit(f"no loadout {loadout!r}; there are: {', '.join(s.get('title') or 'one without a name' for s in root.iter('Spec'))}")
        self.alloc = {int(x) for x in spec.attrib.get("nodes", "").split(",") if x.strip()}
        self.attr: dict[int, str] = {}
        for o in spec.iter("AttributeOverride"):
            for key, label in (("strNodes", "Str"), ("dexNodes", "Dex"), ("intNodes", "Int")):
                for x in o.attrib.get(key, "").split(","):
                    if x.strip():
                        self.attr[int(x)] = label
        starts = [i for i, n in nodes.items() if isinstance(n, dict)
                  and self.cls in _vals(n.get("classesStart"))]
        if not starts:
            sys.exit(f"no class start for {self.cls!r}")
        self.start = starts[0]
        self.main = {i for i in self.alloc
                     if not nodes.get(i, {}).get("ascendancyName") and i != self.start}
        seen_as(self.cls, root.find("Build").get("ascendClassName", ""))
        # Nodes allocated without a connection (From Nothing and similar
        # jewels): kept on any change, never counted as refunds.
        self.loose: set[int] = set()


def describe(nodes: dict[int, dict], i: int, attr: dict[int, str] | None = None) -> str:
    n = nodes[i]
    pick = f" [{attr[i]}]" if attr and i in attr else ""
    s = "; ".join(stats(n)) or "-"
    return f"{view(n).get('name', '?')} ({i}, {kind(n)}){pick}: {s}"


def connected(g: dict[int, set[int]], start: int, have: set[int]) -> set[int]:
    seen, q = {start}, deque([start])
    while q:
        u = q.popleft()
        for v in g.get(u, ()):
            if v in have and v not in seen:
                seen.add(v)
                q.append(v)
    return seen


RADIUS = {"small": 1000, "medium": 1150, "large": 1300, "very large": 1500}   # what a jewel says; PoB's data.jewelRadii
SHRINK = 0.84   # PoB's PassiveTreeJewelDistanceMultiplier
WIDER = 1.4     # Baryanic Leylines: "Non-Unique Time-Lost Jewels have 40% increased radius"
UNSEEN_PATH = 5571


def positions(tree: dict) -> dict[int, tuple[float, float]]:
    """Where each passive lies. tree: the whole file, with its groups and orbits. The choices of a passive aren't part of it."""
    orbits = tree["constants"]
    radii, angles, at = _vals(orbits["orbitRadii"]), [_vals(a) for a in _vals(orbits["orbitAnglesByOrbit"])], {}
    for i, n in tree["nodes"].items():
        if isinstance(n, dict) and n.get("group") and not n.get("isOnlyImage"):
            group, orbit = tree["groups"][n["group"]], n.get("orbit", 0)
            angle = angles[orbit][n.get("orbitIndex", 0)]
            at[i] = group["x"] + math.sin(angle) * radii[orbit], group["y"] - math.cos(angle) * radii[orbit]
    return at


def unjoined(nodes: dict[int, dict]) -> set[int]:
    """Passives nothing leads to, such as Kaom's Blessing: no point can take them. A link stands under one of its two ends only, so a passive without links of its own may still be joined."""
    own = {i for i, n in nodes.items() if isinstance(n, dict) and _vals(n.get("connections"))}
    named = {c["id"] if isinstance(c, dict) else c for i in own for c in _vals(nodes[i]["connections"])}
    return {i for i, n in nodes.items() if isinstance(n, dict)} - own - named


def field(tree: dict, taken=()) -> dict[int, tuple[float, float]]:
    """Where everything lies that a jewel's radius can hold: the main tree without starts and without what nothing leads to, unless the build has `taken` that by an anoint."""
    nodes, alone = tree["nodes"], unjoined(tree["nodes"]) - set(taken)
    return {i: xy for i, xy in positions(tree).items() if i not in alone and not nodes[i].get("ascendancyName") and kind(nodes[i]) != "class start"}


def in_radius(tree: dict, centre: int, radius: str = "small", wider: bool = False, at: dict | None = None) -> list[int]:
    """The main-tree passives within a jewel's radius of a socket or a keystone, as PoB counts them. radius: a key of RADIUS. wider: with Baryanic Leylines.
    at: what `field` gave, for somebody who asks often."""
    at = at or field(tree)
    far = (RADIUS[radius.lower()] * (WIDER if wider else 1) * SHRINK) ** 2
    x, y = at[centre] if centre in at else positions(tree)[centre]
    return sorted(i for i, (a, b) in at.items() if i != centre and (a - x) ** 2 + (b - y) ** 2 <= far)


def unseen(nodes: dict[int, dict]) -> set[int]:
    """The passives only an Oracle with The Unseen Path can take."""
    return {i for i, n in nodes.items() if isinstance(n, dict) and n.get("unlockConstraint") and UNSEEN_PATH in _vals(n["unlockConstraint"].get("nodes"))}


def socket_counts(tree: dict, radius: str = "small", wider: bool = False, oracle: bool = False, keystones: bool = False) -> list[dict]:
    """How many passives of each kind lie within the radius of every jewel socket, or of every keystone, whoever takes them. The most notables first.

    A row: {"id", "name", "notables": [names], "small", "anoint": notables only an anoint gives, in no count, "near": the two nearest notables, which say where it is}.
    Small ones are those the game calls so: no attribute passives.
    oracle: with the passives only an Oracle sees. Those that another passive opens are counted, as anybody can open them."""
    nodes, at, rows = tree["nodes"], field(tree), []
    extra = {i: xy for i, xy in field(tree, nodes).items() if i not in at and kind(nodes[i]) == "notable"}
    shut, closed = set() if oracle else unseen(nodes), locked(nodes)
    plain = [i for i in at if kind(nodes[i]) == "notable" and i not in closed]
    for i in at:
        if kind(nodes[i]) != ("keystone" if keystones else "jewel socket") or nodes[i].get("sinister"):
            continue
        near = [j for j in in_radius(tree, i, radius, wider, at) if j not in shut]
        closest = sorted(plain, key=lambda j: math.dist(at[i], at[j]))[:2]
        rows.append({"id": i, "name": view(nodes[i]).get("name"), "notables": [view(nodes[j])["name"] for j in near if kind(nodes[j]) == "notable"],
                     "small": sum(kind(nodes[j]) == "small" for j in near),
                     "anoint": [view(nodes[j])["name"] for j in in_radius(tree, i, radius, wider, {i: at[i], **extra})], "near": [view(nodes[j])["name"] for j in closest]})
    return sorted(rows, key=lambda r: (-len(r["notables"]), -r["small"], r["id"]))


def jewel_reach(tree: dict, have: set[int], start: int, radius: str = "small", keystones: bool = False) -> list[dict]:
    """What a radius jewel reaches in every socket, cheapest first; or, with keystones, what From Nothing reaches around every keystone.

    A row: {"id", "name", "points" (to reach the socket), "notables": [{"id", "name", "taken", "points"}], "small", "small_taken", "all_points"}.
    points of a notable: from the tree with the socket in it. all_points: socket and every notable together, one after another by the
    cheapest way, so a cleverer route may cost a little less. Around a keystone each passive costs its own point only, and the socket is up to you."""
    nodes, at, rows = tree["nodes"], field(tree), []
    have = set(have) | {start}
    graph = main_graph(nodes, have)
    joined = connected(graph, start, have)   # what From Nothing gave without a way there leads nowhere
    new = lambda way: len(set(way) - have)  # noqa: E731
    for i in graph:
        if kind(nodes[i]) != ("keystone" if keystones else "jewel socket"):
            continue
        near = [j for j in in_radius(tree, i, radius, at=at) if j in graph]
        big = [j for j in near if kind(nodes[j]) == "notable"]
        way = [] if keystones else cheapest_path(graph, joined, i)
        if way is None:
            continue
        own, notables = joined | set(way), []
        for j in big:
            alone = [] if j in own | have else [j] if keystones else cheapest_path(graph, own, j)
            if alone is not None:
                notables.append({"id": j, "name": view(nodes[j])["name"], "taken": j in have, "points": new(alone)})
        if keystones:
            total = sum(n["points"] for n in notables)
        else:
            taken, left = set(own), {n["id"] for n in notables} - have
            while left := left - taken:
                taken |= set(min((cheapest_path(graph, taken, j) for j in left), key=len))
            total = len(taken - have)
        small = [j for j in near if kind(nodes[j]) == "small"]
        rows.append({"id": i, "name": view(nodes[i]).get("name"), "points": new(way), "notables": notables, "small": len(small), "small_taken": len(have & set(small)), "all_points": total})
    return sorted(rows, key=lambda r: (r["points"], -len(r["notables"]), r["id"]))


def cheapest_path(g: dict[int, set[int]], have: set[int], target: int) -> list[int] | None:
    """Fewest new nodes from any allocated node (or the start) to target."""
    if target in have:
        return []
    prev: dict[int, int | None] = {s: None for s in have}
    q = deque(have)
    while q:
        u = q.popleft()
        for v in g.get(u, ()):
            if v not in prev:
                prev[v] = u
                if v == target:
                    path = [v]
                    while prev[path[-1]] not in have:
                        path.append(prev[path[-1]])
                    return list(reversed(path))
                q.append(v)
    return None


def walk(graph: dict[int, set[int]], start: set[int], inside: set[int]) -> set[int]:
    seen, queue = set(start), deque(start)
    while queue:
        for v in graph.get(queue.popleft(), ()):
            if v in inside and v not in seen:
                seen.add(v)
                queue.append(v)
    return seen


def pieces(graph, nodes: set[int]) -> list[set[int]]:
    left, out = set(nodes), []
    while left:
        part = walk(graph, {next(iter(left))}, left)
        out.append(part)
        left -= part
    return out


def dead_ends(graph, start: int, tree: set[int], ends: set[int]) -> set[int]:
    """The passives of a tree that lie on no way from the start to one of its `ends` (notables, keystones, jewel sockets and what else is
    wanted for itself). Both ways round a ring to an end count as ways. What doesn't join the start isn't judged."""
    order, low, came, block, alive = {start: 0}, {start: 0}, {start: None}, [], set()
    stack = [(start, iter(sorted(v for v in graph.get(start, ()) if v in tree)))]
    leads = {start: False}   # whether an end hangs on this passive, itself included
    while stack:             # Tarjan's blocks: every passive of a ring lies on a way to all that hangs on the ring
        u, near = stack[-1]
        for v in near:
            if v not in order:
                order[v] = low[v] = len(order)
                came[v], leads[v] = u, v in ends
                block.append(v)
                stack.append((v, iter(sorted(w for w in graph.get(v, ()) if w in tree and w != start or w == start and w != u))))
                break
            if v != came[u]:
                low[u] = min(low[u], order[v])
        else:
            stack.pop()
            p = came[u]
            if p is None:
                continue
            low[p] = min(low[p], low[u])
            if low[u] >= order[p]:   # p cuts this block off
                part = block[block.index(u):]
                del block[block.index(u):]
                if any(leads[v] for v in part):
                    alive |= set(part)
                    leads[p] = True
    return set(order) - {start} - alive


WHOLE = ("notable", "keystone", "jewel socket")   # what a way through small passives is taken for


def small_dead_ends(nodes: dict[int, dict], graph, start: int, tree: set[int], wanted: set[int] = frozenset()) -> set[int]:
    """The small passives of a tree that lead to no notable, keystone or jewel socket it has taken, nor to a `wanted` passive."""
    ends = {i for i in tree if i in wanted or kind(nodes[i]) in WHOLE}
    return {i for i in dead_ends(graph, start, tree, ends) if kind(nodes[i]) == "small"}


def on_the_way(nodes: dict[int, dict], graph, start: int, tree: set[int], later: list[set[int]] = (), branches: int = 1,
               wanted: set[int] = frozenset()) -> tuple[set[int], list[tuple[set[int], int]]]:
    """(small passives that lead nowhere, [(those of a cluster begun, the notable it is for)]).

    later: the trees that follow this one. A cluster that a later tree finishes, with every tree in between keeping it, is only begun,
    not a dead end; at most `branches` of them may be open at once, the longest first."""
    dead = small_dead_ends(nodes, graph, start, tree, wanted)
    if not dead:
        return set(), []
    begun = []
    for piece in pieces(graph, dead_ends(graph, start, tree, {i for i in tree if i in wanted or kind(nodes[i]) in WHOLE})):
        smalls = piece & dead
        for new in later:
            if not smalls or not smalls <= new:
                break
            if not smalls & small_dead_ends(nodes, graph, start, new, wanted):
                came, queue = set(piece), deque(sorted(piece))
                while queue:
                    u = queue.popleft()
                    if u not in tree and kind(nodes[u]) in WHOLE:
                        begun.append((smalls, u))
                        break
                    for v in sorted(graph[u]):
                        if v in new and v not in tree and v not in came:
                            came.add(v)
                            queue.append(v)
                break
    begun = sorted(begun, key=lambda x: (-len(x[0]), sorted(x[0])))[:branches]
    return dead - set().union(*(s for s, _ in begun)), begun


def rejoin(graph, parts: list[set[int]], barred: set[int]) -> set[int] | None:
    """New passives that join these parts again, nearest first. Not always the fewest, so never an overstatement."""
    have, rest, new = set(parts[0]), [set(p) for p in parts[1:]], set()
    while rest:
        came, queue, hit = {i: None for i in have}, deque(have), None
        goal = set().union(*rest)
        while queue and hit is None:
            u = queue.popleft()
            for v in graph.get(u, ()):
                if v not in came and v not in barred:
                    came[v] = u
                    if v in goal:
                        hit = v
                        break
                    queue.append(v)
        if hit is None:
            return None
        step = came[hit]
        while step is not None and step not in have:
            new.add(step)
            step = came[step]
        joined = next(p for p in rest if hit in p)
        rest.remove(joined)
        have |= joined | new
    return new


def cuts(graph, travel: set[int], inside: set[int]) -> list[set[int]]:
    """Stretches of travel worth lifting out: whole runs, single branches, and each fork with its branches."""
    forks = {i for i in travel if len(graph[i] & inside) > 2}
    branches = pieces(graph, travel - forks)
    stars = [{f}.union(*(b for b in branches if any(graph[f] & {n} for n in b))) for f in sorted(forks)]
    out = branches + stars + pieces(graph, travel)
    return sorted(out, key=lambda c: (len(c), min(c)))


def shortest_route(graph, start: int, alloc: set[int], travel: set[int], barred: set[int]) -> set[int]:
    """The travel passives of a cheaper tree that keeps every other passive, or `travel` itself if none was found.

    Lifts stretches out one at a time and joins what is left again the nearest way, until nothing gets shorter.
    What it returns always works; a still shorter route could exist.
    """
    main = walk(graph, {start}, alloc | {start})
    keep, route = main - travel, travel & main
    better = True
    while better:
        better = False
        for cut in cuts(graph, route, keep | route):
            left = [p for p in pieces(graph, (keep | route) - cut) if p & keep]  # travel that joins nothing goes too
            left.sort(key=lambda p: start not in p)
            way = rejoin(graph, left, barred)
            if way is None:
                continue
            new = (set().union(*left) - keep) | way
            if len(new) < len(route):
                route, better = new, True
                break
    return route


def one(nodes, key: str) -> int:
    ids = find(nodes, key)
    if not ids:
        sys.exit(f"no node named {key!r}")
    if len(ids) > 1:
        print(f"note: {len(ids)} nodes named {key!r} ({', '.join(map(str, ids))}); pass an id to choose")
    return ids[0]


def cmd_remove(nodes, g, b: Build, drop: int, show=True) -> set[int]:
    if drop not in b.main:
        sys.exit(f"{view(nodes[drop]).get('name')} ({drop}) is not allocated on the main tree")
    left = (b.main | {b.start}) - {drop}
    keep = connected(g, b.start, left) | (b.loose - {drop})
    lost = (b.main - keep)
    if show:
        print(f"Remove {view(nodes[drop]).get('name')}: refunds {len(lost)} point(s)")
        for i in sorted(lost, key=lambda x: (x != drop, x)):
            print("  -", describe(nodes, i, b.attr))
    return keep - {b.start}


def cmd_add(nodes, g, b: Build, have: set[int], add: int) -> int:
    path = cheapest_path(g, have | {b.start}, add)
    if path is None:
        sys.exit(f"no path to {add}")
    print(f"Add {view(nodes[add]).get('name')}: costs {len(path)} point(s)")
    for i in path:
        print("  +", describe(nodes, i))
    return len(path)


def tell_sockets(tree: dict, a: argparse.Namespace) -> int:
    """What `sockets` prints: every socket (or keystone) with both counts, for one radius or for all four."""
    sizes = [a.radius] if a.radius else ["very large"] if a.keystones else list(RADIUS)
    got = {size: {r["id"]: r for r in socket_counts(tree, size, a.wider, a.oracle, a.keystones)} for size in sizes}
    if a.json:
        print(json.dumps({size: list(rows.values()) for size, rows in got.items()}, ensure_ascii=False))
        return 0
    both = lambda r: (len(r["notables"]), r["small"]) if a.by == "notables" else (r["small"], len(r["notables"]))  # noqa: E731
    print(f"Passives around every {'keystone' if a.keystones else 'jewel socket'}{', with what only an Oracle sees' if a.oracle else ''}{', with Baryanic Leylines' if a.wider else ''}: notables + small ones, whether a build takes them or not")
    for i in sorted(got[sizes[0]], key=lambda i: (tuple(-n for n in both(got[sizes[0]][i])), i)):
        r = got[sizes[0]][i]
        where = r["name"] if a.keystones else f"by {' and '.join(r['near'])}"
        print(f"{i:>6}  " + ", ".join(f"{size} {len(got[size][i]['notables'])}+{got[size][i]['small']}" for size in sizes) + f"  {where}" + (f" (and by an anoint only: {', '.join(r['anoint'])})" if r["anoint"] else "") + (f": {', '.join(r['notables'])}" if a.radius or a.keystones else ""))
    print("Against the Darkness is always small: no passive widens a unique. A line counts once for each passive of its kind that the build has TAKEN in the radius; attribute passives count as neither."
          if not a.keystones else "With Entwined Realities each of these costs its own point only, once the keystone is taken: no way there is needed.")
    print("For a build: `reach <build.xml>` says what it has taken around each socket, and what the rest costs.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("node"); p.add_argument("name")
    p = sub.add_parser("list"); p.add_argument("build"); p.add_argument("--all", action="store_true")
    p = sub.add_parser("add"); p.add_argument("build"); p.add_argument("name")
    p = sub.add_parser("remove"); p.add_argument("build"); p.add_argument("name")
    p = sub.add_parser("swap"); p.add_argument("build"); p.add_argument("--drop", required=True); p.add_argument("--add", required=True)
    p = sub.add_parser("reach"); p.add_argument("build"); p.add_argument("--radius", choices=RADIUS); p.add_argument("--keystones", action="store_true"); p.add_argument("--json", action="store_true")
    p = sub.add_parser("sockets"); p.add_argument("--radius", choices=RADIUS); p.add_argument("--wider", action="store_true"); p.add_argument("--oracle", action="store_true")
    p.add_argument("--keystones", action="store_true"); p.add_argument("--by", choices=("notables", "small"), default="notables"); p.add_argument("--json", action="store_true")
    for name in ("list", "add", "remove", "swap", "reach"):
        sub.choices[name].add_argument("--loadout", help="this loadout's tree; the file's last one when left out")
    a = ap.parse_args()

    tree = load_all()
    nodes = tree["nodes"]
    if a.cmd == "node":
        ids = find(nodes, a.name)
        if not ids:
            print(f"no node named {a.name!r}")
            return 1
        for i in ids:
            print(describe(nodes, i))
            for cls, o in sorted((nodes[i].get("options") or {}).items()):
                if isinstance(o, dict):
                    print(f"    as {cls}: {o.get('name')}: " + "; ".join(map(str, _vals(o.get('stats')))))
        return 0

    if a.cmd == "sockets":
        return tell_sockets(tree, a)

    b = Build(a.build, nodes, a.loadout)
    if a.cmd == "reach":
        size = a.radius or "small"
        rows = jewel_reach(tree, b.main, b.start, size, a.keystones)
        if a.json:
            print(json.dumps(rows, ensure_ascii=False))
            return 0
        print(f"{size} radius, from this build's {len(b.main)} passives" + ("; each passive around a keystone costs one point, the socket for the jewel comes on top" if a.keystones else ""))
        for r in rows:
            got = [n["name"] for n in r["notables"] if n["taken"]]
            more = [f"{n['name']} +{n['points']}" for n in r["notables"] if not n["taken"]]
            print(f"- {r['name']} {r['id']}" + ("" if a.keystones else f", {r['points']} points away" if r["points"] else ", taken") + f": {len(r['notables'])} notables"
                  + (f", all of them for {r['all_points']} points" if r["notables"] else "") + f", {r['small']} small ({r['small_taken']} taken)"
                  + (f". Taken: {', '.join(got)}" if got else "") + (f". Not yet: {', '.join(more)}" if more else ""))
        return 0
    g = main_graph(nodes, b.alloc)
    b.loose = b.main - connected(g, b.start, b.main | {b.start})
    if b.loose:
        print(f"note: {len(b.loose)} allocated node(s) are not connected to the tree "
              f"(a jewel such as From Nothing allows this): "
              + ", ".join(view(nodes[i]).get('name', '?') for i in sorted(b.loose)))
    if a.cmd == "list":
        print(f"{b.cls}: {len(b.main)} main-tree points, {len(b.alloc) - len(b.main)} ascendancy nodes")
        for i in sorted(b.alloc, key=lambda x: (kind(nodes.get(x, {})), str(view(nodes.get(x, {})).get('name')))):
            if i not in nodes:
                continue
            if a.all or kind(nodes[i]) in ("keystone", "notable", "jewel socket") or nodes[i].get("ascendancyName"):
                asc = " [ascendancy]" if nodes[i].get("ascendancyName") else ""
                print("-", describe(nodes, i, b.attr) + asc)
        return 0
    if a.cmd == "add":
        cmd_add(nodes, g, b, b.main, one(nodes, a.name))
        return 0
    if a.cmd == "remove":
        cmd_remove(nodes, g, b, one(nodes, a.name))
        return 0
    if a.cmd == "swap":
        drop, add = one(nodes, a.drop), one(nodes, a.add)
        keep = cmd_remove(nodes, g, b, drop)
        refund = len(b.main) - len(keep)
        cost = cmd_add(nodes, g, b, keep, add)
        print(f"Net: {cost - refund:+d} point(s) ({refund} refunded, {cost} spent)")
        return 0
    return 1


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
