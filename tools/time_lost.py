#!/usr/bin/env python3
"""Time-Lost jewels on a loadout: which socket, which size and which modifiers do most there, by what the build has taken in the radius.

  python tools/time_lost.py <build.xml> [--loadout "<name>"] [--for damage|life|mana] [--most 4] [--json]
  python tools/time_lost.py <build.xml> --item <file with the jewel's text, as the game copies it>      one real jewel, in every socket

A line counts once for each passive of its kind, Small or Notable, that is TAKEN in the radius. So every modifier is measured once on this build, then multiplied by both counts of every socket at every
size: worn sockets, empty ones and the nearest new ones with the passives that pay for them. That only makes the shortlist. The best few are put in the build as they are and Path of Building counts the
whole build again: the numbers shown are those. Baryanic Leylines (Disciple of Varashta) is counted when it is taken.

Middle rolls, two prefixes and two suffixes. Medium or Large takes one prefix, and Large makes small passives in it 25% weaker. Nothing in 1.0 gives Very Large, so only `--item` can have it.
It doesn't know prices, or what Path of Building can't count. Against the Darkness and the other uniques: unique_jewels.py. Counts without a build: tree_path.py sockets.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import make_build  # noqa: E402
import tree_path  # noqa: E402
import try_out  # noqa: E402
import unique_jewels as uj  # noqa: E402
import upgrades  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

LEYLINES = "Baryanic Leylines"
ALSO = re.compile(r"^(Small|Notable) Passive Skills in Radius also grant (.+)$", re.S)
EFFECT = re.compile(r"(\S+)% (increased|reduced) Effect of (Small|Notable) Passive Skills in Radius")
SIZES = {"small": "", "medium": "JewelRadiusMediumSize", "large": "JewelRadiusLargeSize"}     # what can be had in 1.0
SAME = 2        # the most finalists from one socket


@dataclass
class Mod:
    id: str
    side: str
    family: str
    text: str
    bases: set[str]


@dataclass
class Jewel:
    room: uj.Room
    size: str
    base: str
    mods: list[Mod]
    near: dict[str, int]
    guess: float
    m: dict = field(default_factory=dict)
    short: list[str] = field(default_factory=list)
    said: list[str] = field(default_factory=list)


def middle(text: str, times: float = 1) -> str:
    """A modifier's text with its middle roll, its first number taken this many times."""
    text = re.sub(r"\((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\)", lambda n: f"{(float(n[1]) + float(n[2])) / 2:g}", text)
    return re.sub(r"\d+(?:\.\d+)?", lambda n: f"{float(n[0]) * times:g}", text, count=1)


def pool(pob: Pob) -> list[Mod]:
    """Every prefix and suffix a Time-Lost jewel can have, with the kind of passive it works on."""
    texts, found = pob.radius_mods(), {}
    for i, side, family, base in db.game().execute("select m.id, m.kind, m.family, b.name from modifier m join pool_modifier p on p.modifier_id = m.id join item_base b on b.pool = p.pool "
                                                   "where b.name like 'Time-Lost %' and m.kind in ('prefix', 'suffix') and m.obtainable = 'listed'"):
        if i in texts:
            found.setdefault(i, Mod(i, side, family, texts[i], set())).bases.add(base)
    return list(found.values())


def raw_of(base: str, size: str, lines: list[str]) -> str:
    return "\n".join(["Rarity: RARE", "Lost Idea", base, "Item Level: 82", f"Radius: {size.title()}", "Implicits: 0", *lines])


def near(tree: dict, at: dict, socket: int, size: str, wider: bool, taken: set[int]) -> dict[str, list[int]]:
    """The passives of each kind that the build has taken in this radius."""
    found = [i for i in tree_path.in_radius(tree, socket, size, wider, at) if i in taken]
    return {k: [i for i in found if tree_path.kind(tree["nodes"][i]) == k.lower()] for k in ("Small", "Notable")}


def best_mods(mods: list[Mod], worth: dict[str, float], base: str, prefixes: int) -> list[Mod]:
    """The two suffixes and the prefixes left that do most on this base, one of a family."""
    out: list[Mod] = []
    for side, room in (("prefix", prefixes), ("suffix", 2)):
        mine: list[Mod] = []
        for m in sorted((m for m in mods if m.side == side and base in m.bases and worth.get(m.id, 0) > 1e-6), key=lambda m: -worth[m.id]):
            if len(mine) < room and m.family not in {x.family for x in mine}:
                mine.append(m)
        out += mine
    return out


def measured(pob: Pob, plan: dict, r: uj.Room, raw: str, folder: str) -> tuple[dict, list[str]]:
    """PoB's numbers for the whole build with this jewel in this socket, and what it says of it."""
    p = copy.deepcopy({k: v for k, v in plan.items() if k not in ("said", "lost", "unread", "spent", "ascended")})
    x = p["loadouts"][0]
    # every passive this names is a plain one of the main tree, so it stands in the list of the plan
    for i in r.remove:
        try_out.change_passive(x, f"-{i}")
    for i in r.add:
        try_out.change_passive(x, f"+{i}")
    try_out.wear(x, r.slot, raw)
    m = try_out.measure(pob, p, folder)
    return m, [s for s in p.get("said", []) if s]


class Search:
    def __init__(self, pob: Pob, build: Path, loadout: str | None):
        info = pob.load(build)
        names = pob.loadouts()
        loadout = loadout or (names[0] if len(names) == 1 else None)
        if loadout is None:
            raise make_build.BadPlan(f"--loadout is one of: {', '.join(names)}")
        info = pob.loadout(loadout)
        self.pob, self.build, self.loadout, self.was = pob, build, loadout, info["base"]
        view = {**pob.view(), "class": info["context"]["class"]}
        tree_path.seen_as(view["class"])
        self.tree, self.need = tree_path.load_all(), {"chaos": min(self.was["chaos_res"], 50), "rarity": min(self.was["rarity"], 100), "recovery": 0.0}
        self.taken = {n["id"] for n in view["nodes"]}
        self.wider = any(tree_path.view(self.tree["nodes"][i]).get("name") == LEYLINES for i in self.taken if i in self.tree["nodes"])
        self.at = tree_path.field(self.tree, self.taken)
        worn = {i["slot"]: i["name"] for i in view["items"] if i["slot"].startswith("Jewel ")}
        rooms = uj.rooms(pob, view, self.was, self.need, pob.swap_all, info["context"]["level"] or 0)
        self.held = [f"{name.split(',')[0]} ({slot[6:]})" for slot, name in worn.items() if any(x in name for x in uj.SHAPES)]
        self.rooms = [r for r in rooms if r.add or not any(x in worn.get(r.slot, "") for x in uj.SHAPES)]
        self.worn = pob.describe()["items"] or {}
        self.plan = try_out.one_loadout(build, loadout)

    def score(self, goal: str, m: dict, base: dict | None = None) -> float:
        return uj.score(goal, m, base or self.was) if isinstance(m, dict) else 0.0

    def counts(self, r: uj.Room, size: str) -> dict[str, list[int]]:
        return near(self.tree, self.at, int(r.slot[6:]), size, self.wider, (self.taken | set(r.add)) - set(r.remove))

    def each(self, mods: list[Mod], goal: str) -> dict[str, tuple[str, float]]:
        """{modifier: (kind of passive, what it gives for one such passive)}, each measured on a plain jewel in a socket whose own jewel has no radius."""
        plain = [r for r in self.rooms if "Radius:" not in self.worn.get(r.slot, "")]
        if not plain:
            return {}
        room, out = plain[0], {}
        most = {k: max(1, max(len(self.counts(r, s)[k]) for r in self.rooms for s in SIZES)) for k in ("Small", "Notable")}
        rows = [(m.id, a[1], a[2]) for m in mods if (a := ALSO.match(m.text))]
        ask = lambda lines: {"items": [{"slot": room.slot, "raw": "\n".join(["Rarity: RARE", "Plain Idea", "Diamond", "Item Level: 82", "Implicits: 0", *lines])}], "add": room.add, "remove": room.remove}  # noqa: E731
        bare, *got = self.pob.swap_all([ask([]), *(ask([middle(t, most[k])]) for _, k, t in rows)])
        if not isinstance(bare, dict):
            raise PobError(str(bare))
        for (i, k, _), m in zip(rows, got):
            out[i] = k, self.score(goal, m, bare) / most[k]
        return out

    def own(self, goal: str) -> dict[int, float]:
        """What each passive within any radius gives by itself: an "increased Effect" line gives a part of that."""
        ids = sorted({i for r in self.rooms for s in SIZES for part in self.counts(r, s).values() for i in part} & self.taken)
        return {i: max(0.0, -self.score(goal, m)) for i, m in zip(ids, self.pob.eval_all([{"remove": [i]} for i in ids]) if ids else ())}

    def shortlist(self, mods: list[Mod], goal: str, most: int) -> list[Jewel]:
        each, own, found = self.each(mods, goal), self.own(goal), []
        bases, seen = sorted({b for m in mods for b in m.bases}), set()
        for r in self.rooms:
            for size, needs in SIZES.items():
                here = self.counts(r, size)
                n = {k: len(v) for k, v in here.items()}
                key = r.slot, n["Small"], n["Notable"]
                if not sum(n.values()) or key in seen:      # a bigger one that reaches nothing more only costs a prefix
                    continue
                seen.add(key)
                gives = {k: sum(own.get(i, 0.0) for i in v) for k, v in here.items()}
                worth = {i: n[k] * v for i, (k, v) in each.items()}
                worth |= {m.id: float(middle(e[1])) / 100 * gives[e[3]] for m in mods if (e := EFFECT.match(m.text))}
                lost = 0.25 * gives["Small"] if size == "large" else 0.0
                for base in bases:
                    picked = best_mods(mods, worth, base, 1 if needs else 2)
                    if picked:
                        found.append(Jewel(r, size, base, picked, n, sum(worth[m.id] for m in picked) - lost))
        out: list[Jewel] = []
        for j in sorted(found, key=lambda j: -(j.guess + self.room_worth(j.room, goal))):
            same = [x for x in out if x.room is j.room]
            if len(same) < SAME and all({m.id for m in x.mods} != {m.id for m in j.mods} or x.size != j.size for x in same):
                out.append(j)
            if len(out) == most:
                break
        return out

    def room_worth(self, r: uj.Room, goal: str) -> float:
        """What is lost when this socket holds an empty jewel: the one worn there goes, or passives pay the way. Unknown for a jewel with a radius, so that one isn't held against it."""
        if not hasattr(self, "bare"):
            raw = "\n".join(["Rarity: RARE", "Plain Idea", "Diamond", "Item Level: 82", "Implicits: 0"])
            self.bare = {id(x): m for x, m in zip(self.rooms, self.pob.swap_all([{"items": [{"slot": x.slot, "raw": raw}], "add": x.add, "remove": x.remove} for x in self.rooms]))}
        return self.score(goal, self.bare[id(r)])

    def lines(self, j: Jewel, mods: list[Mod]) -> list[str]:
        size = next((m.text for m in mods if m.id == SIZES[j.size]), None) if SIZES[j.size] else None
        return [*((size or "").split("\n") if size else []), *(x for m in j.mods for x in middle(m.text).split("\n"))]

    def measure(self, jewels: list[tuple[Jewel, str]]) -> list[Jewel]:
        """Each put in the whole build for real."""
        with tempfile.TemporaryDirectory() as folder:
            first = self.pob
            for j, raw in jewels:
                try:
                    j.m, j.said = measured(first, self.plan, j.room, raw, folder)
                    j.short = upgrades.broken(j.m, self.was, self.need)
                except (try_out.BadChange, make_build.BadPlan, PobError) as e:
                    j.said = [f"not measured: {e}"]
        return [j for j, _ in jewels]


def told(j: Jewel, was: dict) -> str:
    c = uj.Copy("", "", [], "", 1, j.room.slot, j.room.words, j.m, j.short, j.room.gives_back)
    back = f", given back for it: {', '.join(j.room.gives_back)}" if j.room.gives_back else ""
    return f"{j.size} {j.base} {j.room.words}{back}, over {j.near['Notable']} notables and {j.near['Small']} small passives taken: " + (c.says(was) if j.m else "") + "".join(f" ({s})" for s in j.said)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout", help="can be left out when the file has only one")
    ap.add_argument("--for", dest="goal", choices=("damage", "life", "mana"), default="damage")
    ap.add_argument("--most", type=int, default=4, help="how many are put in the build and measured (each takes some seconds)")
    ap.add_argument("--item", type=Path, help="the text of one real Time-Lost jewel: tried in every socket")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        with Pob() as pob:
            s = Search(pob, a.build, a.loadout)
            if not s.rooms:
                print("no jewel socket is worn or near")
                return 1
            mods = pool(pob)
            if a.item:
                raw = a.item.read_text(encoding="utf-8").strip()
                size = next((k for k in reversed(tree_path.RADIUS) if re.search(rf"Radius to {k}\b|^Radius: {k}\b", raw, re.I | re.M)), "small")
                raw = raw if re.search(r"^Radius:", raw, re.M) else re.sub(r"(?m)^(Time-Lost \w+)$", rf"\1\nRadius: {size.title()}", raw, count=1)
                base = re.search(r"Time-Lost \w+", raw)
                found = [(Jewel(r, size, base[0] if base else "jewel", [], {k: len(v) for k, v in s.counts(r, size).items()}, 0.0), raw) for r in s.rooms]
                found = [x for x in found if sum(x[0].near.values())]
            else:
                found = [(j, raw_of(j.base, j.size, s.lines(j, mods))) for j in s.shortlist(mods, a.goal, a.most)]
            jewels = sorted(s.measure(found), key=lambda j: -s.score(a.goal, j.m) if j.m else 99)
            texts = {id(j): raw for j, raw in found}
    except (PobError, make_build.BadPlan, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps([{"socket": int(j.room.slot[6:]), "where": j.room.words, "size": j.size, "base": j.base, "taken": j.near, "guess": j.guess, "score": s.score(a.goal, j.m) if j.m else None, "short": j.short,
                           "said": j.said, "raw": texts[id(j)], **({k: j.m[k] for k in ("dps", "ehp", "mana")} if j.m else {})} for j in jewels], ensure_ascii=False, indent=1))
        return 0
    print(f"Time-Lost jewels on {s.loadout}, for {a.goal}: {s.was['dps']:,.0f} damage, {s.was['ehp']:,.0f} effective life now" + ("; Baryanic Leylines widens them by 40%" if s.wider else ""))
    for j in jewels:
        print(f"\n{told(j, s.was)}")
        print("".join(f"  {m.side}: {middle(m.text)}\n" for m in j.mods).rstrip() or "  the jewel given")
    if s.held:
        print(f"\nLeft alone, as the tree hangs on them: {', '.join(s.held)}")
    print("\nMiddle rolls, whole build counted again by Path of Building. Every socket:")
    for r in s.rooms:
        print(f"  {r.slot[6:]:>6} {r.words}: " + ", ".join(f"{size} {len(c['Notable'])}+{len(c['Small'])}" for size in SIZES for c in [s.counts(r, size)]) + " (notables + small passives taken)")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
