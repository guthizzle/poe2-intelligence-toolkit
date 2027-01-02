#!/usr/bin/env python3
"""Every unique jewel tried on a loadout: which lines do most there, in whose place, or in a jewel socket it doesn't have yet, and whether such a copy is for sale.

  python tools/unique_jewels.py <build.xml> [--loadout "<name>"] [--json] [--most 8]

Megalomaniac (any two or three notables), Pale Sovereign's Demand (three affinities), Heart of the Well, Prism of Belief, Against the Darkness and Flesh Crucible differ from copy to copy, so a
name says nothing: this tries every line each can have, then builds the best copies with one, two and all lines, once for damage, once for effective life and, on a build that lives on mana, once for mana.
Each of those copies goes in the place of every jewel worn, and in the jewel sockets in reach: there it pays for its path with the passives that do least.

What a copy is worth is Path of Building's count: a notable whose effect it can't count shows as nothing, and it doesn't know that one makes the skill clumsier (a longer fuse, more Mana per use). Read what the lines do
before you take one. Passives given back are named, as PoB doesn't count all they did (a stun threshold, say).
Jewels that reshape the tree are named with what they do, not measured. For sale: only what saved listings show (listings.py); the link is for the owner to open.

Used by engine_pieces.py (each is then in or out before a search starts) and by build_check.py at the last stage (finding `unique-jewels`).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import affix_check  # noqa: E402
import build_stages  # noqa: E402
import db  # noqa: E402
import make_build  # noqa: E402
import obtainable  # noqa: E402
import small_passives  # noqa: E402
import tree_path  # noqa: E402
import unique_copies  # noqa: E402
import upgrades  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

CHOSEN = {"Megalomaniac": 0, "Pale Sovereign's Demand": 0, "Heart of the Well": 0, "Prism of Belief": 0, "Against the Darkness": 0, "Grand Spectrum": 0, "Flesh Crucible": 2}     # and how many lines a copy can't be without
SHAPES = {     # what PoB can't be asked with a swap: the jewel changes what the tree can take
    "From Nothing": "passives around one keystone can be taken without a path: tree_path.py reach shows what is there",
    "Controlled Metamorphosis": "passives in a ring around it can be taken without a path, for less elemental and chaos resistance: tree_path.py reach shows what is there",
    "Split Personality": "the tree may also grow from another class's start: try it with a plan whose tree starts there too",
    "Voices": "gives two to four more jewel sockets: worth that many of this build's good jewels, for their price and its own",
    "The Adorned": "strengthens corrupted magic jewels: only for a tree with several of them",
    "Heroic Tragedy": "remakes the passives around it by the number on the copy: only one number's copy can be judged",
    "Undying Hate": "remakes the passives around it by the number on the copy: only one number's copy can be judged",
}
AGAIN = 40          # lines tried again beside the best one: the first round has tried each alone
NEW_SOCKETS = 3     # jewel sockets the tree doesn't have, the nearest first
FAR = 6             # points to one of them, its own counted: a further one has never paid on our builds
FELT = 0.01         # less than this is no change
SAID = {"damage": 0.05, "life": 0.10, "mana": 0.15}      # what a copy has to add before a build owes it an answer: our choice
MORE = 0.015        # what one more rare jewel has to add in all before it is worth a word: our choice
KEEPS = 0.5         # and the most it may lose of the other two, as a share of what it gives


@dataclass
class Copy:
    name: str
    goal: str
    lines: list[str]
    raw: str
    odds: float                     # one dropped copy in so many has these lines, were all alike
    slot: str = ""                  # "Jewel <node>"
    place: str = ""                 # in words
    m: dict = field(default_factory=dict)
    short: list[str] = field(default_factory=list)      # what the build then lacks
    gives_back: list[str] = field(default_factory=list)
    div: float | None = None
    sale: str = ""

    def gain(self, was: dict) -> dict[str, float]:
        return {"damage": self.m["dps"] / max(was["dps"], 1e-9) - 1, "life": self.m["ehp"] / max(was["ehp"], 1) - 1, "mana": self.m["mana"] / max(was["mana"], 1) - 1, "area": self.m["area"] / max(was["area"], 1e-9) - 1}

    def says(self, was: dict) -> str:
        g = self.gain(was)
        out = [f"{g['damage']:+.0%} damage", f"{g['life']:+.0%} effective life"] + ([f"{self.m['mana'] - was['mana']:+,.0f} mana"] if abs(g["mana"]) >= FELT else []) + ([f"{g['area']:+.0%} area"] if abs(g["area"]) >= FELT else [])
        return ", ".join(out) + (f"; then short of {', '.join(self.short)}" if self.short else "")


def told(line: str) -> str:
    return " / ".join(re.sub(r"^Grants (.+) Affinity$", r"\1", unique_copies.untagged(x).removeprefix("Allocates ")) for x in line.split("\n")[:1])


def score(goal: str, m: dict, was: dict) -> float:
    """What a copy made for this goal is chosen by: the goal first, the others a little, so that a tie goes to the better build."""
    ln = lambda k: math.log(max(m[k], 1e-6) / max(was[k], 1e-6)) if was[k] > 0 else 0.0  # noqa: E731
    parts = {"damage": ln("dps"), "life": ln("ehp"), "mana": ln("mana")}
    return parts[goal] + 0.25 * sum(v for k, v in parts.items() if k != goal and k != "mana")


def overall(m: dict, was: dict) -> float:
    """Damage, area, speed and life together, as the tree searches weigh them."""
    return upgrades.worth(m, was) + 0.5 * math.log(max(m["area"], 1e-6) / max(was["area"], 1e-6))


def goals(was: dict) -> list[str]:
    return ["damage", "life", *["mana"] * (was["mana"] > was["life"])]


def rarity(places: list[list[str]], picks: list[tuple[int, str]]) -> float:
    """One copy in so many has these lines, if each line is as likely as any other: nobody has published the real odds."""
    one, pools = 1.0, {}
    for k, _ in picks:
        pools.setdefault(tuple(places[k]), []).append(k)
    for pool, used in pools.items():
        rooms = sum(tuple(p) == pool for p in places)
        one *= math.perm(rooms, len(used)) / math.perm(len(pool), min(len(used), len(pool)))
    return 1 / one if one else math.inf


def relevant(name: str, place: list[str], skills: set[str]) -> list[str]:
    """Without the lines for skills this build doesn't have."""
    return [x for x in place if not (m := re.search(r"Level of all (.+) Skills", x)) or m[1].lower() in skills] if name == "Prism of Belief" else place


def best_copies(name: str, raw: str, places: list[list[str]], slot: str, was: dict, run: Callable, least: int = 0) -> list[Copy]:
    """The best copy for each goal with one line named, two, and so on. places: for each line the jewel has, what can stand there."""
    def tried(sets: list[list[tuple[int, str]]]) -> list[dict | None]:
        rows = run([{"items": [{"slot": slot, "raw": unique_copies.with_lines(raw, [x for _, x in s])}]} for s in sets])
        return [m if isinstance(m, dict) and m["dps"] > 0 else None for m in rows]
    out, singles, known = [], [], {}
    for k, place in enumerate(places):
        twin = next((j for j in range(k) if places[j] == place), None)
        singles += [(k, x) for x in place] if twin is None else []
    if least:       # a copy always has one of each, so a line alone says nothing
        singles = [(k, x) for k, x in singles if k == least - 1]
        floor = [(k, places[k]) for k in range(least - 1)]
        sets = [[(k, x) for (k, _), x in zip(floor, combo)] + [s] for s in singles for combo in zip(*(p for _, p in floor))]
        rows = [(s, m) for s, m in zip(sets, tried(sets)) if m]
        for goal in goals(was):
            if rows:
                s, m = max(rows, key=lambda x: score(goal, x[1], was))
                out.append(Copy(name, goal, [x for _, x in s], unique_copies.with_lines(raw, [x for _, x in s]), rarity(places, s), m=m))
        return out
    for s, m in zip(singles, tried([[s] for s in singles])):
        known[s] = m
    for goal in goals(was):
        ranked = sorted((s for s in singles if known[s]), key=lambda s: -score(goal, known[s], was))
        if not ranked:
            continue
        picks, m = [ranked[0]], known[ranked[0]]
        out.append(Copy(name, goal, [picks[0][1]], "", rarity(places, picks), m=m))
        while len(picks) < len(places):
            free = [k for k in range(len(places)) if k not in {k for k, _ in picks}]
            sets = list(dict.fromkeys((next(j for j in free if places[j] == places[k]), x) for k, x in ranked[:AGAIN * len(places)] if any(places[j] == places[k] for j in free) and all(x != y for _, y in picks)))
            rows = [(s, m2) for s, m2 in zip(sets[:AGAIN], tried([[*picks, s] for s in sets[:AGAIN]])) if m2]
            s, m2 = max(rows, key=lambda x: score(goal, x[1], was), default=(None, None))
            if s is None or score(goal, m2, was) <= score(goal, m, was) + FELT / 4:
                break
            picks, m = [*picks, s], m2
            out.append(Copy(name, goal, [x for _, x in picks], "", rarity(places, picks), m=m))
    for c in out:
        c.raw = c.raw or unique_copies.with_lines(raw, c.lines)
    return out


@dataclass
class Room:
    slot: str
    words: str
    add: list[int] = field(default_factory=list)
    remove: list[int] = field(default_factory=list)
    gives_back: list[str] = field(default_factory=list)


def rooms(pob, view: dict, was: dict, need: dict, run: Callable, level: int) -> list[Room]:
    """The places for one more jewel: in place of each worn, and the nearest sockets with the passives that pay for them."""
    worn = {i["slot"]: i["name"] for i in view["items"] if i["slot"].startswith("Jewel ")}
    out = [Room(slot, f"in place of {name.split(',')[0]} (socket {slot[6:]})") for slot, name in worn.items()]
    nodes, taken = tree_path.load_tree(), {n["id"] for n in view["nodes"]}
    on = small_passives.OnBuild(pob, nodes, view["class"], taken)
    for i in sorted(i for i in on.tree if nodes[i].get("isJewelSocket") and f"Jewel {i}" not in worn):
        out.append(Room(f"Jewel {i}", f"in the empty socket {i}"))
    ways = small_passives.ways(on.graph, on.tree | {on.start}, FAR, on.barred)
    near = sorted((i for i in ways if nodes[i].get("isJewelSocket")), key=lambda i: len(ways[i]))[:NEW_SOCKETS]
    if not near:
        return out
    spare = max(0, build_stages.points(level) - len([n for n in view["nodes"] if n["id"] in on.tree and not n.get("granted") and not n.get("weapon_set")])) if level else 0
    order, so_far = [], 0.0
    stay = {n["id"] for n in view["nodes"] if n.get("weapon_set")} | {i for i in on.tree if nodes[i].get("isJewelSocket") or nodes[i].get("isKeystone")}
    left, most = set(on.tree), max(len(ways[i]) for i in near) - spare
    while len(order) < most:
        ends = [i for i in left - stay if len(on.graph[i] & (left | {on.start})) == 1]
        rows = [(overall(m, was), i) for i, m in zip(ends, run([{"remove": [*order, i]} for i in ends])) if isinstance(m, dict) and not upgrades.broken(m, was, need)]
        if not rows:
            break
        # PoB sees no loss at all in some: that says it can't count what they do (a stun threshold), not that they do nothing.
        dead = {i for gain, i in rows if abs(gain - so_far) < 1e-9 and tree_path.kind(nodes[i]) != "attribute"}
        stay |= dead
        rows = [x for x in rows if x[1] not in dead]
        if not rows:
            break
        so_far = max(rows)[0]
        order.append(max(rows)[1])
        left.discard(order[-1])
    for i in near:
        # what is given back can't be what the new path hangs on
        pay: list[int] = []
        for j in order:
            if len(pay) < len(ways[i]) - spare and len(on.graph[j] & (on.tree - set(pay) | set(ways[i]) | {on.start})) == 1:
                pay.append(j)
        if len(pay) < len(ways[i]) - spare:
            continue
        names = [str(tree_path.view(nodes[j]).get("name", j)) for j in pay]
        out.append(Room(f"Jewel {i}", f"in a new socket, {len(ways[i])} points away (socket {i})", ways[i], pay, names))
    return out


def around(name: str, raw: str, places: list[list[str]], r: Room, view: dict, was: dict, need: dict, run: Callable) -> list[Copy]:
    """The best copies of a jewel that gives the passives around it more, in this socket. PoB can't swap one, so what those passives get together stands on a jewel without a radius."""
    tree, size = tree_path.load_all(), re.search(r"^Radius: (.+)$", raw, re.M)[1]
    nodes = tree["nodes"]
    taken = ({n["id"] for n in view["nodes"]} | set(r.add)) - set(r.remove)
    near = [tree_path.kind(nodes[i]) for i in tree_path.in_radius(tree, int(r.slot[6:]), size, at=tree_path.field(tree, taken)) if i in taken]
    of, sums = {"Notable": near.count("notable"), "Small": near.count("small")}, {}

    def summed(x: str) -> str | None:
        m = re.match(r"(Notable|Small) Passive Skills in Radius also grant (.+)$", unique_copies.untagged(x))
        if not m or not of[m[1]]:
            return None
        middle = re.sub(r"\((\d+)-(\d+)\)", lambda n: f"{(int(n[1]) + int(n[2])) / 2:g}", m[2])
        return re.sub(r"\d+(?:\.\d+)?", lambda n: f"{float(n[0]) * of[m[1]]:g}", middle, count=1)
    for place in places:
        sums |= {y: x for x in place if (y := summed(x))}
    here = [[y for x in place if (y := summed(x))] for place in places]
    if not all(here):
        return []
    got = best_copies(name, re.sub(r"(?m)^Radius: .+\n", "", raw), here, r.slot, was, lambda sets: run([{**s, "add": r.add, "remove": r.remove} for s in sets]))
    return [Copy(c.name, c.goal, [sums[x] for x in c.lines], unique_copies.with_lines(raw, [sums[x] for x in c.lines]), c.odds, r.slot, r.words, c.m, upgrades.broken(c.m, was, need), r.gives_back) for c in got]


def means(line: str) -> str:
    """What a notable or an Affinity does, in the game's words; '' for a line that says so itself."""
    if name := re.match(r"Allocates (.+)", x := unique_copies.untagged(line.split("\n")[0])):
        node = next((n for n in map(tree_path.view, tree_path.load_tree().values()) if n.get("name") == name[1]), None)
        return f"{name[1]}: {' / '.join(tree_path.stats(node))}" if node else ""
    if name := re.match(r"Grants (.+)", x):
        rows = [t for t, in db.game().execute("select b.text from affinity_bonus b join affinity a on a.id = b.affinity_id where a.name = ? order by b.n", (name[1],))]
        return f"{name[1]}, a line for each worn item with such a modifier: {' / '.join(rows)}" if rows else ""
    return ""


def sale_link(c: Copy) -> str:
    """A trade site link for this copy, for the owner to open; '' when the site has no filter for one of its lines."""
    import trade_link
    args = trade_link.parser().parse_args([c.name, "--any-roll", *(x for line in c.lines for x in ("--mod", unique_copies.untagged(line.split("\n")[0])))])
    try:
        return trade_link.link(trade_link.build(args)[0], args.league or trade_link.default_league())
    except (trade_link.NotFound, SystemExit, ValueError, KeyError):
        return ""


def find(pob: Pob, info: dict, view: dict, names: list[str] | None = None) -> tuple[list[Copy], dict[str, str]]:
    """(every copy worth a look, each in its best place, those with the fewest named lines first; {jewel: why it wasn't measured}) for the open loadout, which is left as it was."""
    texts = pob.describe()["items"] or {}
    new = affix_check.tagged(texts)
    if new:
        pob.apply(items=[{"slot": s, "raw": raw} for s, raw in new.items()])
    try:
        return _find(pob, info, view, names)
    finally:
        if new:
            pob.apply(items=[{"slot": s, "raw": texts[s]} for s in new])


def _find(pob: Pob, info: dict, view: dict, names: list[str] | None) -> tuple[list[Copy], dict[str, str]]:
    was, out, missed = info["base"], [], dict(SHAPES)
    need = {"chaos": min(was["chaos_res"], 50), "rarity": min(was["rarity"], 100), "recovery": 0.0}
    run, gone = pob.swap_all, obtainable.uniques()[1]
    view = {**view, "class": info["context"]["class"]}
    all_rooms = rooms(pob, view, was, need, run, info["context"]["level"] or 0)
    if was["dps"] <= 0 or not all_rooms:
        return [], {"all of them": "the build does no damage" if was["dps"] <= 0 else f"no jewel socket is worn or within {FAR} points"}
    worn = {i["slot"]: i["name"] for i in view["items"] if i["slot"].startswith("Jewel ")}
    skills = {g["name"].lower() for group in view["groups"] for g in group["gems"]}
    for name, least in CHOSEN.items():
        if name.lower() in gone or names and name not in names:
            continue
        at = [r for r in all_rooms if name in worn.get(r.slot, "")]        # worn already: another copy goes in its place, as it is limited to one
        free = at or all_rooms
        try:
            raw = unique_copies.of_today(pob.item_text(unique=name)["raw"])
        except PobError as e:
            missed[name] = str(e)
            continue
        places = [p for place in unique_copies.choices(raw) if (p := relevant(name, place, skills))]
        if not places:
            continue
        if "Radius:" in raw:
            here: dict[tuple, Copy] = {}
            for c in (c for r in free for c in around(name, raw, places, r, view, was, need, run)):
                key = c.goal, len(c.lines), "new socket" in c.place
                if key not in here or score(c.goal, c.m, was) > score(c.goal, here[key].m, was):
                    here[key] = c
            out += here.values()
            continue
        # a jewel without a radius gives the same lines everywhere, so they are judged where least is lost
        bare = run([{"items": [{"slot": r.slot, "raw": unique_copies.with_lines(raw, [])}], "add": r.add, "remove": r.remove} for r in free])
        by = sorted(((upgrades.worth(m, was), n) for n, m in enumerate(bare) if isinstance(m, dict)), reverse=True)
        if not by:
            continue
        room = next((free[n] for _, n in by if not free[n].add), free[by[0][1]])
        got = best_copies(name, raw, places, room.slot, was, lambda sets, room=room: run([{**s, "add": room.add, "remove": room.remove} for s in sets]), least)
        seen = {(c.goal, c.raw): c for c in got}
        sets = [(c, r) for c in seen.values() for r in free]
        best: dict[tuple, tuple[float, Copy]] = {}        # of each copy the best swap, and the best socket it doesn't have yet
        for (c, r), m in zip(sets, run([{"items": [{"slot": r.slot, "raw": c.raw}], "add": r.add, "remove": r.remove} for c, r in sets])):
            if not isinstance(m, dict) or m["dps"] <= 0:
                continue
            short = upgrades.broken(m, was, need)
            new = Copy(c.name, c.goal, c.lines, c.raw, c.odds, r.slot, r.words, m, short, r.gives_back)
            value, key = score(c.goal, m, was) + 0.5 * overall(m, was) - 10 * bool(short), (id(c), bool(r.add))
            if key not in best or value > best[key][0]:
                best[key] = value, new
        out += [c for _, c in best.values()]
    once: dict[tuple, Copy] = {}
    for c in out:
        once.setdefault((c.name, c.raw, c.slot), c)
    import listings   # only here are they read
    saved = listings.saved(None)
    for c in once.values():
        c.div, c.sale = unique_copies.ask_lines(c.raw, saved)
    return list(once.values()), missed


def one_more(pob: Pob, info: dict, view: dict) -> tuple[str, dict] | None:
    """(in words, PoB's numbers) of the best worn rare jewel worn once more in a near socket the tree doesn't have, its path paid with the passives that do least; None when that adds nothing worth a word."""
    was, run = info["base"], pob.swap_all
    need = {"chaos": min(was["chaos_res"], 50), "rarity": min(was["rarity"], 100), "recovery": 0.0}
    texts = {slot: raw for slot, raw in (pob.describe()["items"] or {}).items() if slot.startswith("Jewel ") and re.search(r"^Rarity: (RARE|MAGIC)", raw, re.M) and "Radius:" not in raw}
    new = [r for r in rooms(pob, {**view, "class": info["context"]["class"]}, was, need, run, info["context"]["level"] or 0) if r.add] if texts and was["dps"] > 0 else []
    tries = [(r, slot, raw) for r in new for slot, raw in dict((raw, (slot, raw)) for slot, raw in texts.items()).values()]
    done = run([{"items": [{"slot": r.slot, "raw": raw}], "add": r.add, "remove": r.remove} for r, _, raw in tries]) if tries else []
    good = [(upgrades.worth(m, was), r, slot, m) for (r, slot, _), m in zip(tries, done) if isinstance(m, dict) and m["dps"] > 0 and not upgrades.broken(m, was, need)]
    if not good or (best := max(good, key=lambda x: x[0]))[0] < MORE:
        return None
    _, r, slot, m = best
    back = f", given back for it: {', '.join(r.gives_back)}" if r.gives_back else ""
    return f"a jewel like the one in socket {slot[6:]} {r.words}{back}: {m['dps'] / was['dps'] - 1:+.1%} damage, {m['ehp'] / was['ehp'] - 1:+.1%} effective life, {m['move'] / was['move'] - 1:+.1%} movement speed", m


def pays(c: Copy, was: dict) -> str:
    """The goal this copy serves well enough to owe it an answer, '' for none: it adds clearly, loses at most half as much elsewhere and breaks nothing."""
    g = c.gain(was)
    for goal, least in SAID.items():
        if g[goal] >= least and not c.short and all(g[k] >= -KEEPS * g[goal] for k in ("damage", "life", "area") if k != goal):
            return goal
    return ""


def likely(c: Copy) -> bool:
    """Whether such a copy can be looked for: one is saved, or one drop in fewer than a million has it. Our choice."""
    return c.div is not None or c.odds < 1e6


def worth_saying(found: list[Copy], was: dict) -> dict[str, list[Copy]]:
    """{jewel: its copies that a build owes an answer, the best that can be had first}."""
    out: dict[str, list[Copy]] = {}
    for c in found:
        if pays(c, was) and likely(c):
            out.setdefault(c.name, []).append(c)
    return {n: sorted(cs, key=lambda c: -overall(c.m, was)) for n, cs in out.items()}


def answer_for(pob: Pob, info: dict, view: dict) -> dict[str, tuple[str, Copy]]:
    """{jewel: (what it would do here, its best copy)} for the jewels this loadout owes an answer: for each goal the copy that serves it best, the best with one line named, the best for sale, and what the lines do."""
    was, out = info["base"], {}
    found = find(pob, info, view)[0]
    much = lambda c: max(c.gain(was)[goal] / least for goal, least in SAID.items())  # noqa: E731
    for name, copies in worth_saying(found, was).items():
        best = {goal: max(mine, key=lambda c: score(goal, c.m, was)) for goal in SAID if (mine := [c for c in copies if pays(c, was) == goal])}
        shown = list({id(c): c for c in [*best.values(), *sorted((c for c in copies if len(c.lines) == 1), key=much)[-1:], *sorted((c for c in found if c.name == name and c.div is not None and not c.short), key=much)[-1:]]}.values())
        does = [x for x in dict.fromkeys(means(y) for c in shown for y in c.lines) if x and name == "Megalomaniac"]
        out[name] = "; or ".join(line(c, was) for c in shown) + (f". What these do, as Path of Building may miss a part: {'; '.join(does)}" if does else ""), copies[0]
    return out


def line(c: Copy, was: dict) -> str:
    back = f", given back for it: {', '.join(c.gives_back)}" if c.gives_back else ""
    odds = "" if c.div is not None or c.odds < 100 else f"; about one drop in {c.odds:,.0f} has {'it' if len(c.lines) == 1 else 'these'}"
    return f"{' + '.join(map(told, c.lines))} {c.place}{back}: {c.says(was)}. {c.sale}{odds}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout", help="can be left out when the file has only one")
    ap.add_argument("--jewel", action="append", help="only this one; can be given more than once")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if odd := [x for x in a.jewel or () if x not in CHOSEN]:
        ap.error(f"{odd[0]!r} isn't one this can measure: {', '.join(CHOSEN)}")
    try:
        with Pob() as pob:
            info = pob.load(a.build)
            if a.loadout:
                info = pob.loadout(a.loadout)
            elif len(names := pob.loadouts()) > 1:
                print(f"--loadout is one of: {', '.join(names)}", file=sys.stderr)
                return 2
            found, missed = find(pob, info, pob.view(), a.jewel)
            more = None if a.jewel else one_more(pob, info, pob.view())
    except (PobError, make_build.BadPlan, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    was = info["base"]
    if a.json:
        print(json.dumps({"now": {k: was[k] for k in ("dps", "ehp", "mana")}, "copies": [{"jewel": c.name, "for": c.goal, "lines": list(map(told, c.lines)), "where": c.place, "gives_back": c.gives_back, **c.gain(was), "short": c.short,
                                                                                         "div": c.div, "sale": c.sale, "one_in": round(c.odds), "raw": c.raw, "link": sale_link(c)} for c in found], "not_measured": missed}, ensure_ascii=False, indent=1))
        return 0
    print(f"Unique jewels on {a.loadout or a.build.stem}: {was['dps']:,.0f} damage, {was['ehp']:,.0f} effective life, {was['mana']:,.0f} mana now")
    if more:
        print(f"\nONE MORE of the rare jewels it wears: {more[0]}")
    owed = worth_saying(found, was)
    for name in dict.fromkeys(c.name for c in found):
        mine = [c for c in found if c.name == name]
        print(f"\n{name}{'' if name in owed else ': nothing it does here is worth a jewel'}")
        for c in sorted(mine, key=lambda c: (c.goal, len(c.lines), bool(c.gives_back))):
            print(f"  for {c.goal}, {len(c.lines)} named: {line(c, was)}")
        if said := [x for x in dict.fromkeys(means(y) for c in mine for y in c.lines) if x]:
            print("  what these do, as Path of Building may miss a part: " + "; ".join(said))
        if name in owed and (url := sale_link(owed[name][0])):
            print(f"  the owner can look for {' + '.join(map(told, owed[name][0].lines))}: {url}")
    if missed:
        print("\nNOT MEASURED, which is no verdict:", *(f"  {n}: {why}" for n, why in missed.items()), sep="\n")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
