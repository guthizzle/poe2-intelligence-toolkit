#!/usr/bin/env python3
"""Draws a build's passive trees as one picture: every stage in its own colour, notables and keystones named as the build's class sees them.

  python tools/tree_picture.py build.xml -o tree                      every loadout with a level in its name, first to last
  python tools/tree_picture.py build.xml --loadout "Levels 40-60 (lvl 60)"   one or more loadouts by name (may repeat)
  python tools/tree_picture.py new.xml --was old.xml --loadout "..."  one tree against another: new in green, given back in red

A passive has the colour of the first stage that takes it, and a stage of tools/build_stages.py has the same colour in every picture. Writes <name>.svg, and <name>.png where Playwright's Chromium is
installed (without it the SVG opens in any browser). `tree_weights.py optimise` and `stages` draw it by themselves beside the file
they write. A passive that only counts with weapon set 1 or 2 has that number on it, in the last loadout drawn. Counts are points spent: the class's own start isn't
one, and ascendancy passives are named under the counts instead of drawn. A socket names its jewels in turn. The last loadout drawn also gives what was picked where a passive offers a choice.
"""
from __future__ import annotations

import argparse
import html
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_stages  # noqa: E402
import tree_path as tp  # noqa: E402

COLOURS = ("#ffffff", "#ff5b5b", "#ffa53a", "#ffe14d", "#6be36b", "#4dd0ff", "#6d8dff", "#d47bff", "#ff8fd0", "#9be7c4", "#c9a27a", "#a9b4c8")
KEPT, NEW, GONE = "#6f9bd8", "#5ee27a", "#ff5b5b"
BACK, LINE, RING, TEXT = "#0b0e14", "#2b3240", "#465066", "#ffffff"
WIDE = 1800            # pixels
ROOM = 700             # tree units kept free around the taken passives
SHOT = """const {chromium} = require("playwright"); (async () => { const [u, o, w, h] = process.argv.slice(1);
const b = await chromium.launch(); const p = await b.newPage({viewport: {width: +w, height: +h}, deviceScaleFactor: 1.5});
await p.goto(u); await p.screenshot({path: o}); await b.close(); })().catch(e => { console.error(String(e)); process.exit(1); });"""


@lru_cache(None)
def places() -> tuple[dict[int, dict], dict[int, set[int]], dict[int, tuple[float, float]]]:
    """The passives of the main tree, what they are linked to and where they lie."""
    tree = tp.load_all()
    nodes = tree["nodes"]
    # The choices of a multiple choice passive lie about as dots without a link: they aren't part of the tree.
    linked = {i: {c["id"] for c in tp._vals(n.get("connections"))} for i, n in nodes.items() if isinstance(n, dict) and not n.get("ascendancyName") and not n.get("isOnlyImage") and n.get("group")}
    near: dict[int, set[int]] = {}
    for i, others in linked.items():
        for j in others & linked.keys():
            near.setdefault(i, set()).add(j)
            near.setdefault(j, set()).add(i)
    at = {i: xy for i, xy in tp.positions(tree).items() if i in near}
    return nodes, near, at


def trees(path: Path, wanted: list[str] | None = None) -> list[tuple[str, set[int]]]:
    """(name, passives) of these loadouts in the file's order, or of all with a level in their name, or of all. Sets the class for names."""
    root = ET.parse(path).getroot()
    build = root.find("Build")
    tp.seen_as(build.get("className", ""), build.get("ascendClassName", ""))
    specs = [(s.get("title") or "Tree", {int(x) for x in s.get("nodes", "").split(",") if x.strip()}) for s in root.iter("Spec")]
    if wanted:
        lost = [w for w in wanted if w not in dict(specs)]
        if lost:
            raise SystemExit(f"{path.name} has no loadout {lost[0]!r}; it has {', '.join(n for n, _ in specs)}")
        return [s for s in specs if s[0] in wanted]
    return [s for s in specs if re.search(r"\blvl\.? ?\d", s[0], re.I)] or specs


def staged(stages: list[tuple[str, set[int]]]) -> tuple[dict[int, str], list[tuple[str, str]]]:
    """The colour of every passive (that of the first stage with it) and the legend."""
    at, colour, legend = places()[2], {}, []
    order, own = [s.id for s in build_stages.stages()], [build_stages.named(name) for name, _ in stages]
    paint = [COLOURS[order.index(s.id)] for s in own if s]
    if len(set(paint)) < len(stages):       # an older name, or two versions of one stage: a colour each, in turn
        paint = [COLOURS[n % len(COLOURS)] for n in range(len(stages))]
    for n, (name, taken) in enumerate(stages):
        new = [i for i in taken if i in at and i not in colour]
        colour |= dict.fromkeys(new, paint[n])
        lost = spent(stages[n - 1][1] - taken) if n else 0
        legend.append((paint[n], f"{name}: {spent(new)} new" + (f", {lost} given back" if lost else "")))
    return colour, legend


def spent(ids) -> int:
    """How many of these passives cost a point of the main tree: the class's start is free."""
    nodes, _, at = places()
    return sum(1 for i in ids if i in at and not nodes[i].get("classesStart"))


def named(path: Path, loadout: str) -> tuple[dict[int, str], list[tuple[str, str]]]:
    """What only the build file knows of a loadout: the jewel in each socket, and lines for the legend with the ascendancy passives and picked choices."""
    nodes, root = places()[0], ET.parse(path).getroot()
    spec = next(s for s in root.iter("Spec") if (s.get("title") or "Tree") == loadout)
    taken = {int(x) for x in spec.get("nodes", "").split(",") if x.strip()}
    picks = {(int(o.get("nodeId")), int(o.get("effectId") or 0)) for o in spec.iter("VariantOverride")}
    picked = {i: str(c.get("name", "?")) for i, effect in picks for c in tp._vals(nodes.get(i, {}).get("options")) if c.get("effectId") == effect}
    say = lambda i: str(tp.view(nodes[i]).get("name", "?")) + (f": {picked[i]}" if i in picked else "")
    jewels = {}
    for item in root.iter("Item"):
        lines = [x.strip() for x in (item.text or "").splitlines() if x.strip()]
        jewels[item.get("id")] = lines[2] if "RARE" in lines[0] and len(lines) > 2 else lines[1] if len(lines) > 1 else ""
    held = {int(s.get("nodeId")): jewels[s.get("itemId")] for s in spec.iter("Socket") if int(s.get("nodeId")) in taken and jewels.get(s.get("itemId"))}
    big = [i for i in sorted(taken) if i in nodes and nodes[i].get("ascendancyName") and nodes[i].get("isNotable")]
    chosen = [i for i in sorted(taken & picked.keys()) if i in nodes and not nodes[i].get("ascendancyName")]
    return held, [("", text) for head, ids in (("Ascendancy", big), ("Choices", chosen)) for text in ([f"{head}:"] + ["   " + say(i) for i in ids] if ids else [])]


def worn(path: Path, loadouts: list[str]) -> dict[int, str]:
    """{jewel socket: its jewels in turn over these loadouts}, so a socket never names only the finished version's."""
    turns: dict[int, list[str]] = {}
    for loadout in loadouts:
        for socket, name in named(path, loadout)[0].items():
            if name not in turns.setdefault(socket, [])[-1:]:
                turns[socket].append(name)
    return {socket: ", later ".join(names) for socket, names in turns.items()}


def sets_of(path: Path, loadout: str) -> dict[int, int]:
    """{passive: 1 or 2} of those this loadout has for one weapon set only."""
    spec = next(s for s in ET.parse(path).getroot().iter("Spec") if (s.get("title") or "Tree") == loadout)
    return {int(i): n for n in (1, 2) for w in spec.iter(f"WeaponSet{n}") for i in w.get("nodes", "").split(",") if i.strip()}


def compared(was: set[int], now: set[int]) -> tuple[dict[int, str], list[tuple[str, str]]]:
    """Colours and legend for one tree against the one before."""
    at = places()[2].keys()
    parts = [(KEPT, "kept", now & was), (NEW, "new", now - was), (GONE, "given back", was - now)]
    return {i: c for c, _, ids in parts for i in ids if i in at}, [(c, f"{spent(ids)} {word}") for c, word, ids in parts]


def draw(colour: dict[int, str], legend: list[tuple[str, str]], title: str = "", jewels: dict[int, str] | None = None, sets: dict[int, int] | None = None) -> tuple[str, int, int]:
    """The picture as SVG, with its width and height."""
    nodes, near, at = places()
    if not colour:
        raise SystemExit("there is no passive to draw")
    sets = {i: n for i, n in (sets or {}).items() if i in colour}
    legend = legend + [("", f"Number {n} on a passive: weapon set {n} only, {(k := spent(own))} point{'s' * (k != 1)}") for n in (1, 2) if (own := [i for i in sets if sets[i] == n])]
    xs, ys = [at[i][0] for i in colour], [at[i][1] for i in colour]
    left, top, right, bottom = min(xs) - ROOM, min(ys) - ROOM, max(xs) + ROOM, max(ys) + ROOM
    if right - left < 4000:
        left, right = (left + right) / 2 - 2000, (left + right) / 2 + 2000
    k = WIDE / (right - left)
    band = 24 + 28 * len(legend) + (34 if title else 0)      # the title and legend have a strip of their own, so they cover no passive
    high = band + max(700, int((bottom - top) * k))
    spot = {i: ((x - left) * k, band + (y - top) * k) for i, (x, y) in at.items() if left <= x <= right and top <= y <= bottom}
    order = {c: n for n, c in enumerate(dict.fromkeys(c for c, _ in legend))}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDE}" height="{high}" viewBox="0 0 {WIDE} {high}" style="background:{BACK};font-family:sans-serif">',
           f'<rect width="100%" height="100%" fill="{BACK}"/>']
    for on in (False, True):                 # what is taken lies on top of what isn't
        for i in sorted(spot):
            for j in sorted(near[i]):
                if i < j and j in spot and (i in colour and j in colour) == on:
                    (x1, y1), (x2, y2) = spot[i], spot[j]
                    paint = max(colour[i], colour[j], key=lambda c: order.get(c, 0)) if on else LINE
                    out.append(f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" stroke="{paint}" stroke-width="{5 if on else 1.5}"/>')
        for i in sorted(spot):
            if (i in colour) == on:
                (x, y), what = spot[i], tp.kind(nodes[i])
                size = {"notable": 11, "keystone": 15, "jewel socket": 10}.get(what, 6)
                paint = f'fill="{colour[i] if on and what != "jewel socket" else BACK}" stroke="{colour[i] if on else RING}" stroke-width="{4 if on and what == "jewel socket" else 2}"'
                out.append(f'<rect x="{x - size:.0f}" y="{y - size:.0f}" width="{2 * size}" height="{2 * size}" transform="rotate(45 {x:.0f} {y:.0f})" {paint}/>' if what == "keystone"
                           else f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{size}" {paint}/>')
    for i, n in sorted(sets.items()):
        x, y = spot[i]
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="10" fill="{BACK}" stroke="{colour[i]}" stroke-width="3"/>')
        out.append(f'<text x="{x:.0f}" y="{y + 5:.0f}" text-anchor="middle" fill="{TEXT}" font-size="15" font-weight="700">{n}</text>')
    used: list[tuple[float, float, float, float]] = [(0, 0, WIDE, band)]
    used += [(x - 11, y - 11, x + 11, y + 11) for x, y in (spot[i] for i in colour)]      # no name over a taken passive
    begins = [i for i in spot if nodes[i].get("classesStart") and (i in colour or near[i] & colour.keys())]
    for x, y in (spot[i] for i in begins):
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="20" fill="none" stroke="{TEXT}" stroke-width="4"/>')
        out.append(f'<text x="{x:.0f}" y="{y + 44:.0f}" text-anchor="middle" fill="{TEXT}" stroke="{BACK}" stroke-width="4" paint-order="stroke" font-size="22" font-weight="700">START</text>')
        used.append((x - 40, y - 20, x + 40, y + 48))
    for i in sorted(colour, key=lambda i: (spot[i][1], i)):
        if tp.kind(nodes[i]) not in ("notable", "keystone") and i not in (jewels or {}):
            continue
        name, (x, y) = (jewels or {}).get(i) or str(tp.view(nodes[i]).get("name", "?")), spot[i]
        w = 10.5 * len(name)
        off = 24 if tp.kind(nodes[i]) == "keystone" else 16
        options = [(x + off, y + 6), (x - off - w, y + 6), (x - w / 2, y - 18), (x - w / 2, y + 32), (x + 16, y - 12), (x + 16, y + 24), (x - 16 - w, y - 12), (x - 16 - w, y + 24),
                   (x - w / 2, y - 38), (x - w / 2, y + 52)]
        def clash(p):
            box = (p[0], p[1] - 17, p[0] + w, p[1] + 5)
            return sum(max(0, min(box[2], u[2]) - max(box[0], u[0])) * max(0, min(box[3], u[3]) - max(box[1], u[1])) for u in used) + 1e4 * (box[0] < 0 or box[2] > WIDE)
        px, py = min(options, key=clash)
        used.append((px, py - 17, px + w, py + 5))
        out.append(f'<text x="{px:.0f}" y="{py:.0f}" fill="{TEXT}" stroke="{BACK}" stroke-width="4" paint-order="stroke" font-size="19" font-weight="600">{html.escape(name)}</text>')
    y = 34
    if title:
        out.append(f'<text x="16" y="{y}" fill="{TEXT}" font-size="24" font-weight="700">{html.escape(title)}</text>')
        y += 34
    for paint, text in legend:
        out.append((f'<circle cx="26" cy="{y - 7}" r="9" fill="{paint}"/>' if paint else "") + f'<text x="44" y="{y}" fill="{TEXT}" stroke="{BACK}" stroke-width="4" paint-order="stroke" font-size="20">{html.escape(text)}</text>')
        y += 28
    return "\n".join(out) + "\n</svg>\n", WIDE, high


def save(out: Path, colour: dict[int, str], legend: list[tuple[str, str]], title: str = "", jewels: dict[int, str] | None = None, sets: dict[int, int] | None = None) -> list[Path]:
    """<out>.svg, and <out>.png where a browser is there to make it."""
    svg, png = Path(f"{out}.svg"), Path(f"{out}.png")
    text, wide, high = draw(colour, legend, title, jewels, sets)
    svg.write_text(text, encoding="utf-8", newline="\n")
    if node := shutil.which("node"):
        try:
            done = subprocess.run([node, "-e", SHOT, svg.resolve().as_uri(), str(png.resolve()), str(wide), str(high)], capture_output=True, text=True, timeout=90)
            if not done.returncode:
                return [svg, png]
        except subprocess.TimeoutExpired:
            pass
    return [svg]


def told(files: list[Path]) -> str:
    return "Picture of the tree: " + ", ".join(map(str, files)) + ("" if len(files) > 1 else " (no PNG: that needs Playwright's Chromium)")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("build", type=Path)
    p.add_argument("--loadout", action="append", help="draw this loadout; may repeat (default: every one with a level in its name)")
    p.add_argument("--was", type=Path, metavar="OLD.xml", help="compare one loadout with the same one in this file")
    p.add_argument("-o", "--out", type=Path, help="name of the picture without its ending (default: beside the build)")
    p.add_argument("--title", default="")
    a = p.parse_args()
    stages = trees(a.build, a.loadout)
    if a.was:
        if len(stages) != 1:
            sys.exit("--was compares one loadout: name it with --loadout")
        what = compared(trees(a.was, [stages[0][0]])[0][1], stages[0][1])
    else:
        what = staged(stages)
    jewels, more = worn(a.build, [s[0] for s in stages]), named(a.build, stages[-1][0])[1]
    print(told(save(a.out or a.build.with_suffix(""), what[0], what[1] + more, a.title or (stages[0][0] if a.was else ""), jewels, sets_of(a.build, stages[-1][0]))))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
