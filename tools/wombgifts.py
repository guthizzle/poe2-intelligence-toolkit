#!/usr/bin/env python3
"""The Wombgifts tab of the owner's app: the Genesis Tree's data, and the prices that value each node.

  python tools/wombgifts.py prices                    currency from the last 6 hours of the official exchange feed; asks saved by hand stay
  python tools/wombgifts.py set "Absent Amulet" 17 div --from "4 asks" --how asks     an item the exchange doesn't sell (--how sales, asks or guess)
  python tools/wombgifts.py set-gift Lavish 2 chaos --from "cheapest asks"            what a gift costs. --level 82: from that level on
  python tools/wombgifts.py rank [--level 70]         what each found tree is worth now, per gift, per 1,000 Hiveblood and against the gift's cost
  python tools/wombgifts.py tree --psg <file> --page <file> [--art <folder>]         the tree itself, again after a patch that changes it

`tree` needs two downloads. The graph: tools/client_files.mjs with metadata/leagueskillgraphs/chayulatreepassiveskillgraph.psg. The
node texts: poe2db's page The_Genesis_Tree, saved as it is. Node effects, Hiveblood and point limits come from the pinned client tables,
modifier weights from data/item-mods. It also needs the package shapely, for the outline around each tree.
Everything goes to app/wombgifts/ in the private folder (tools/paths.py): game.json, art.json and prices.json. Nothing goes into Git.
How a gift is valued, and every guess in it: projects/wombgift-planner/README.md. `rank` needs node.
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import math
import re
import struct
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
import prices as saved_prices  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "projects" / "wombgift-planner" / "app" / "womb-engine.js"
TREES = {"Currency": "Lavish", "Amulets": "Ornate", "Rings": "Signet", "Belts": "Banded"}
SECTION = {"Currency": "Genesis: Currency", "Rings": "Genesis: Ring", "Amulets": "Genesis: Amulet", "Belts": "Genesis: Belt"}
# Each tree's two unnamed roots, its first real node, and how far it is moved so that the four don't touch on the page.
ROOTS = {"Currency": ("36599", "11051"), "Amulets": ("57086", "32459"), "Rings": ("18050", "37651"), "Belts": ("45302", "57610")}
FIRST = {"Currency": "21000", "Amulets": "8289", "Rings": "64869", "Belts": "9827"}
MOVED = {"Currency": (-100, -1250), "Amulets": (550, -1250), "Rings": (0, 450), "Belts": (200, 450)}
RADIUS = (0, 82, 162, 335, 493, 662, 846, 248, 1086, 1322)  # of the orbits nodes sit on
LEVELS = (65, 70, 75, 79, 80, 81, 82)
CHEAPER = {"Currency": 75, "Belts": 80, "Rings": 90, "Amulets": 120}  # percent of the table's Hiveblood, from the gifts' own item text
WORDS = ("attribute", "resistance", "minion", "caster", "attack", "critical", "fire", "cold", "lightning", "life", "mana", "speed", "damage", "charm", "flask")


def folder() -> Path:
    return paths.private("app", "wombgifts")


def save(name: str, data: dict) -> Path:
    file = folder() / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), indent=1 if name == "prices.json" else None) + "\n", encoding="utf-8")
    return file


def saved(name: str) -> dict:
    file = folder() / name
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


# --- the tree ---
def graph(data: bytes) -> tuple[dict[str, tuple[float, float]], set[tuple[str, str]]]:
    """({node: its place}, the links) of a .psg file."""
    at = 0

    def take(form: str):
        nonlocal at
        got = struct.unpack_from("<" + form, data, at)
        at += struct.calcsize("<" + form)
        return got
    _, _, orbits = take("BBB")
    per = take(f"{orbits}B")
    take(f"{take('I')[0]}Q")
    place, links = {}, set()
    for _ in range(take("I")[0]):
        x, y = take("ff9x")
        for _ in range(take("I")[0]):
            node, orbit, slot, n = take("IiiI")
            turn = 2 * math.pi * slot / per[orbit]
            place[str(node)] = (x + RADIUS[orbit] * math.sin(turn), y - RADIUS[orbit] * math.cos(turn))
            for _ in range(n):
                links.add(tuple(sorted((str(node), str(take("Ii")[0])))))
    if at != len(data):
        raise SystemExit("the graph file has another layout than in patch 1.0.1: read it again before trusting a tree")
    return place, links


def words(page: str) -> list[str]:
    page = re.sub(r"(?s)<(script|style).*?</\1>", "", page)
    page = re.sub(r"</td>", " | ", re.sub(r"<(br|/div|/tr|/li|/h\d|/p)[^>]*>", "\n", page))
    return [x.strip() for x in html.unescape(re.sub(r"<[^>]+>", "", page)).split("\n") if x.strip()]


def texts(lines: list[str]) -> dict[tuple[str, str], list[list[str]]]:
    """{(tree's heading, node's name): the lines of each node of that name}."""
    lines = lines[lines.index("The Genesis Tree"):]
    end = next((i for i, x in enumerate(lines) if x.startswith("Otherworldly Amulet") and i > 50), len(lines))
    heads = set(SECTION.values())
    starts = [i for i in range(1, end) if lines[i] in heads and not lines[i - 1].startswith("BrequelTree")]
    out = defaultdict(list)
    for i, nxt in zip(starts, [*(s - 1 for s in starts[1:]), end]):
        out[lines[i], lines[i - 1]].append([x for x in lines[i + 1:nxt] if not x.startswith("BrequelTree") and x not in heads])
    return out


def tree_nodes(tables: dict[str, list[dict]], place: dict, text: dict) -> dict[str, dict]:
    passives, stats = ({r["rownum"]: r for r in tables[t]} for t in ("PassiveSkills", "Stats"))
    trees, out = [r["Id"] for r in tables["BrequelPassiveSubTrees"]], {}
    for u in sorted(tables["BrequelTreePassiveUnlocks"], key=lambda u: int(u["Passive"])):
        p, tree = passives[u["Passive"]], trees[int(u["Tree"])]
        gid = p["PassiveSkillGraphId"]
        if tree not in TREES or gid not in place or p["Name"].startswith("[DNT"):
            continue
        has = [(stats[str(s)]["Id"], p[f"Stat{i}Value"]) for i, s in enumerate(json.loads(p["Stats"] or "[]"), 1)]
        same = text.get((SECTION[tree], p["Name"]), [])
        shown = [v for k, v in has if not k.startswith("brequel_display") and int(v) > 1 and v != "100"]
        fit = [t for t in same if all(re.search(rf"(?<!\d){re.escape(v)}(?!\d)", " ".join(t)) for v in shown)] or same
        if not fit:
            raise SystemExit(f"the page has no text for {p['Name']} ({tree}): save it again")
        x, y = (round(a + b) for a, b in zip(place[gid], MOVED[tree]))
        out[gid] = {"t": tree, "x": x, "y": y, "i": p["Icon_DDSFile"].split("/")[-1][:-4].replace("Keepers", ""), "big": int(p["IsNotable"] in ("1", "True", "true")),
                    "n": p["Name"], "d": fit[0], "s": {k.replace("brequel_reward_", "").rstrip("_="): int(v) for k, v in has}}
    return out


def pools(mods: list[dict], lines: list[str]) -> dict[str, list[list]]:
    """The suffixes of each kind of jewellery: [id, family, level, weight (null for the tree's own, unpublished), what it is about, which node opens it]."""
    never = {k: {m[1] for x in lines if (m := re.match(rf"(.+?) \| (?:Prefix|Suffix) \| .*\| {k} 0", x))} for k in ("ring", "belt")}

    def about(m: dict) -> list[str]:
        tags, text = set(m["mod_tags"] or []), m["text"].lower()
        out = {k for k in WORDS if k in tags} | {k for k in ("strength", "dexterity", "intelligence", "charm", "flask") if k in text}
        if "maximum life" in text or "life regen" in text:
            out.add("life")
        if "minion" in text or "offering" in text:
            out.add("minion")
        if "genesis_tree_caster" in m["spawn_tags"]:
            out.add("caster")
        return sorted(out)
    out = {}
    for tree, pool, base in (("Rings", "rings", "ring"), ("Belts", "belts", "belt"), ("Amulets", "amulets", "amulet")):
        rows = out[tree] = []
        for m in mods:
            if m["generation_type"] != "suffix" or m["domain"] != "item":
                continue
            weight, own = m["weight_in_pool"].get(pool) if pool in m["pools"] else None, [t[13:] for t in m["spawn_tags"] if t.startswith("genesis_tree")]
            if weight:
                rows.append([m["id"], m["family"], m["ilvl"], weight, about(m), ""])
            elif own and tree != "Amulets" and m["affix"] not in never[base]:
                rows.append([m["id"], m["family"], m["ilvl"], None, about(m), own[0]])
    return out


def outlines(nodes: dict, links: list, slots: dict) -> dict[str, dict]:
    """The soft shape around each tree that glows, and its box. Shapes never overlap."""
    try:
        from shapely.geometry import LineString, Point
        from shapely.ops import unary_union
    except ImportError:
        raise SystemExit("this step needs shapely: pip install shapely") from None
    line = {}
    for t in TREES:
        spot = {g: (n["x"], n["y"]) for g, n in nodes.items() if n["t"] == t}
        x, y = slots[t]
        line[t] = unary_union([LineString([spot[a], spot[b]]) for a, b in links if a in spot] + [LineString([spot[FIRST[t]], (x, y)]), Point(x, y + 150)])
    out = {}
    for t in TREES:
        shape = line[t].buffer(430)
        for other in TREES:
            if other != t:
                shape = shape.difference(line[other].buffer(230))
        shape = shape.buffer(-140).buffer(140).buffer(200).buffer(-200)
        if shape.geom_type != "Polygon":
            shape = max(shape.geoms, key=lambda s: s.area)
        out[t] = {"o": "M" + "L".join(f"{x:.0f} {y:.0f}" for x, y in shape.exterior.simplify(12).coords) + "Z", "box": [round(v) for v in shape.bounds], "slot": slots[t]}
    return out


def build_tree(a) -> None:
    import datasets
    import get
    import repoe_items_capture as capture
    csvs = Path(a.csv) if a.csv else get.export()
    tables = {t: capture.read_csv(csvs / f"{t}.csv") for t in ("PassiveSkills", "Stats", "BrequelTreePassiveUnlocks", "BrequelPassiveSubTrees", "BrequelItemResourceValues")}
    place, links = graph(Path(a.psg).read_bytes())
    lines = words(Path(a.page).read_text(encoding="utf-8", errors="replace"))
    nodes = tree_nodes(tables, place, texts(lines))
    links = sorted(x for x in links if x[0] in nodes and x[1] in nodes)
    slots = {t: [round(v + m) for v, m in zip(place[ROOTS[t][1]], MOVED[t])] for t in TREES}
    reward = {r["Id"]: r["rownum"] for r in tables["BrequelPassiveSubTrees"]}
    cost = {(r["Reward"], int(r["FleshgraftLevel"])): int(r["GraftbloodStorage"]) for r in tables["BrequelItemResourceValues"]}
    mods = [json.loads(x) for x in (ROOT / "data" / "item-mods" / "mods.jsonl").read_text(encoding="utf-8").splitlines()]
    file = save("game.json", {
        "version": datasets.pin("dat-export"), "nodes": nodes, "edges": links, "first": FIRST, "shape": outlines(nodes, links, slots), "pool": pools(mods, lines),
        "points": {r["Id"]: int(r["MaxPoints"]) for r in tables["BrequelPassiveSubTrees"] if r["Id"] in TREES},
        "blood": {t: {lv: cost[reward[t], lv] * CHEAPER[t] / 100 for lv in LEVELS} for t in TREES}})
    print(f"wrote {paths.shown(file)}: " + ", ".join(f"{TREES[t]} {sum(n['t'] == t for n in nodes.values())} nodes" for t in TREES))
    if a.art:
        art = {f.stem: "data:image/webp;base64," + base64.b64encode(f.read_bytes()).decode() for f in sorted(Path(a.art).glob("*.webp"))}
        print(f"wrote {paths.shown(save('art.json', art))}: {len(art)} pictures")


# --- prices ---
def prices(a) -> None:
    import exchange_feed
    end, items = exchange_feed.recent(a.hours, a.league)
    if "Chaos Orb" not in items:
        raise SystemExit("the feed shows no Chaos Orb price: nothing was changed")
    old = saved("prices.json")
    file = save("prices.json", {"at": datetime.fromtimestamp(end, timezone.utc).isoformat().replace("+00:00", "Z"), "hours": a.hours,
                                "items": {k: float(f"{v[0]:.5g}") for k, v in sorted(items.items())}, "gear": old.get("gear", {}), "gifts": old.get("gifts", {})})
    print(f"wrote {paths.shown(file)}: {len(items)} exchange prices, 1 chaos is {items['Chaos Orb'][0]:.4g} div")


def in_div(amount: float, unit: str, data: dict) -> float:
    if unit == "div":
        return amount
    chaos = data.get("items", {}).get("Chaos Orb")
    if not chaos:
        raise SystemExit("no chaos price yet: run `python tools/wombgifts.py prices` first, or give the price in div")
    return amount * chaos


def set_price(a) -> None:
    data = saved("prices.json")
    data.setdefault("gear", {})[a.name] = {"div": float(f"{in_div(a.amount, a.unit, data):.5g}"), "from": a.how, "said": a.source, "at": now()}
    print(f"{a.name}: {a.amount:g} {a.unit}, saved in {paths.shown(save('prices.json', data))}")


def set_gift(a) -> None:
    tree, data = next(t for t, g in TREES.items() if g == a.gift), saved("prices.json")
    rows = [r for r in data.setdefault("gifts", {}).get(tree, []) if r["level"] != a.level]
    unit = {"chaos": a.amount} if a.unit == "chaos" else {"div": a.amount}
    data["gifts"][tree] = sorted([*rows, {"level": a.level, **unit, "said": a.source, "at": now()}], key=lambda r: r["level"])
    print(f"{a.gift} Wombgift from level {a.level}: {a.amount:g} {a.unit}, saved in {paths.shown(save('prices.json', data))}")


RANK = """const W=require(process.argv[1]),fs=require('fs'),R=f=>JSON.parse(fs.readFileSync(f)),D=R(process.argv[2]),P=W.priced(R(process.argv[3])),E=W.make(D),L=+process.argv[4];
console.log(JSON.stringify(W.FOUND.map(b=>{const level=L||b.level,s=W.sums(E,P,b.tree,b.ids,level);return{...b,level,...s}}).sort((a,b)=>b.profit-a.profit)))"""


def rank(a) -> None:
    files = [folder() / "game.json", folder() / "prices.json"]
    for f in files:
        if not f.exists():
            raise SystemExit(f"{paths.shown(f)} isn't here yet: see `python tools/wombgifts.py --help`")
    done = subprocess.run(["node", "-e", RANK, str(ENGINE), *map(str, files), str(a.level or 0)], capture_output=True, encoding="utf-8")
    if done.returncode:
        raise SystemExit(done.stderr[-800:])
    print(f"In chaos. Currency prices from {saved('prices.json').get('at', 'unknown')}. Evidence: how much of the value rests on guessed odds or prices.")
    print(f"{'gift':8}{'level':>6}{'worth':>8}{'cost':>7}{'profit':>8}{'per 1,000 blood':>17}{'guessed':>9}  tree")
    for r in json.loads(done.stdout):
        print(f"{TREES[r['tree']]:8}{r['level']:6}{r['worth']:8.1f}{r['cost']:7.1f}{r['profit']:8.1f}{r['perBlood']:17.0f}{r['guessed']:9.0%}  {r['name']}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="do", required=True)
    x = sub.add_parser("prices", help="currency from the exchange feed")
    x.add_argument("--hours", type=int, default=6)
    x.add_argument("--league", default=saved_prices.LEAGUE)
    x.set_defaults(go=prices)
    x = sub.add_parser("set", help="the price of an item the exchange doesn't sell")
    x.add_argument("name")
    x.add_argument("amount", type=float)
    x.add_argument("unit", choices=["div", "chaos"])
    x.add_argument("--from", dest="source", required=True, help="where the price comes from, in words")
    x.add_argument("--how", required=True, choices=["asks", "sales", "guess"])
    x.set_defaults(go=set_price)
    x = sub.add_parser("set-gift", help="what a gift costs")
    x.add_argument("gift", choices=list(TREES.values()))
    x.add_argument("amount", type=float)
    x.add_argument("unit", choices=["div", "chaos"])
    x.add_argument("--level", type=int, default=65)
    x.add_argument("--from", dest="source", required=True)
    x.set_defaults(go=set_gift)
    x = sub.add_parser("rank", help="what each found tree is worth now")
    x.add_argument("--level", type=int, choices=LEVELS)
    x.set_defaults(go=rank)
    x = sub.add_parser("tree", help="build the tree's data")
    x.add_argument("--psg", required=True)
    x.add_argument("--page", required=True)
    x.add_argument("--csv", help="folder of client tables instead of the pinned ones")
    x.add_argument("--art", help="folder of .webp pictures for the nodes")
    x.set_defaults(go=build_tree)
    a = p.parse_args()
    a.go(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
