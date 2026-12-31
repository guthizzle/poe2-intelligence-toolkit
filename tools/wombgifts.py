#!/usr/bin/env python3
"""What a wombgift is worth: prices for the Genesis Tree tables, a ranking of trees, and the data of the app's Wombgifts tab.

  python tools/wombgifts.py prices            currency from the last 6 hours of the official exchange feed; rare items and gifts from saved listings
  python tools/wombgifts.py rank [--level 70] what each found tree is worth now, per gift, per 1,000 Hiveblood and against the gift's cost
  python tools/wombgifts.py missing           which items have no price here, and the searches that would give one
  python tools/wombgifts.py page [--art <folder of .webp>]    write the tab's data again from the tables (prices does it too)
  python tools/wombgifts.py map --psg <file>  draw the tab's map again, only when a patch rearranges the tree. Needs the package shapely

Rates, nodes and links are tables: `python tools/get.py wombgift_rates` and `python tools/get.py wombgift_tree` fill them (empty in a fresh copy).
A rare's price is the middle of the ten cheapest asks in the newest saved search for it. Which search that is stands in
the table wombgift_search (schema/farming.sql); an item without a saved search has no price. It never searches the trade site itself.
The tab reads app/wombgifts/ in the private folder (tools/paths.py): game.json, art.json, prices.json. Nothing goes into Git.
How a gift is valued: projects/wombgift-planner/README.md. `rank` needs node.
"""
from __future__ import annotations

import argparse
import base64
import json
import math
import statistics
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import paths  # noqa: E402
import prices as saved_prices  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PLANNER = ROOT / "projects" / "wombgift-planner"
ENGINE, MAP = PLANNER / "app" / "womb-engine.js", PLANNER / "app" / "womb-map.js"
TREES = {"Currency": "Lavish", "Amulets": "Ornate", "Rings": "Signet", "Belts": "Banded"}
MOVED = {"Currency": (-100, -1250), "Amulets": (550, -1250), "Rings": (0, 450), "Belts": (200, 450)}   # so that the four don't touch on the map
WORDS = ("attribute", "resistance", "minion", "caster", "attack", "critical", "fire", "cold", "lightning", "life", "mana", "speed", "damage", "charm", "flask")
CHEAPEST = 10   # asks that make a price
PAID_IN = {"vaal": "Vaal Orb", "alch": "Orb of Alchemy", "annul": "Orb of Annulment", "regal": "Regal Orb", "aug": "Orb of Augmentation", "transmute": "Orb of Transmutation",
           "chance": "Orb of Chance"}   # the trade site's words for what an ask is in, besides those of tools/listings.py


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


# --- the tab's data, from the tables ---
def pools(mods: list[dict]) -> dict[str, list[list]]:
    """The suffixes of each kind of jewellery: [id, family, level, weight (null for the tree's own, unpublished), what it is about, which node opens it]."""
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
    for tree, pool in (("Rings", "rings"), ("Belts", "belts"), ("Amulets", "amulets")):
        own = {} if tree == "Amulets" else {i: way.partition(": ")[2] for i, way in db.game().execute(
            "select modifier_id, way from pool_addition where pool = ? and way in ('Breach: minion', 'Breach: caster') order by way desc, n", (pool,))}
        rows = out[tree] = []
        for m in mods:
            weight = m["weight_in_pool"].get(pool) if pool in m["pools"] else None   # one that rolls anyway needs no node
            if m["generation_type"] == "suffix" and m["domain"] == "item" and (weight or m["id"] in own):
                rows.append([m["id"], m["family"], m["ilvl"], weight or None, about(m), "" if weight else own[m["id"]]])
    return out


def page_data() -> dict:
    """The tables as the tab takes them, or {} while they are empty."""
    import wombgift_tables as tables
    nodes, rates = db.rows(ROOT / "data" / tables.TREE) if (ROOT / "data" / tables.TREE).exists() else [], ROOT / "data" / tables.RATES
    if not nodes or not rates.exists():
        return {}
    tree = {g: t for t, g in TREES.items()}
    return {"nodes": {n["id"]: {"t": tree[n["gift"]], "i": n["icon"], "big": int(n["kind"] == "notable"), "n": n["name"], "d": n["text"], "s": n["effects"], "l": n["links"],
                                **({"start": 1} if n["start"] else {})} for n in nodes},
            "rates": [{**r, "level": int(r["level"]) if r["level"] else None, "value": float(r["value"])} for r in db.rows(rates)],
            "pool": pools(db.rows(ROOT / "data" / "item-mods" / "mods.jsonl")), "builds": json.loads((PLANNER / "builds.json").read_text(encoding="utf-8"))}


def write_page(art: str | None = None) -> None:
    data = page_data()
    if not data:
        raise SystemExit("the wombgift tables are still empty: python tools/get.py wombgift_rates wombgift_tree")
    print(f"wrote {paths.shown(save('game.json', data))}: {len(data['nodes'])} nodes, {len(data['rates'])} rates, {len(data['builds'])} found trees")
    if art:
        pictures = {f.stem: "data:image/webp;base64," + base64.b64encode(f.read_bytes()).decode() for f in sorted(Path(art).glob("*.webp"))}
        print(f"wrote {paths.shown(save('art.json', pictures))}: {len(pictures)} pictures")


def outlines(nodes: dict, links: set, slots: dict, first: dict) -> dict[str, dict]:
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
        line[t] = unary_union([LineString([spot[a], spot[b]]) for a, b in links if a in spot] + [LineString([spot[first[t]], (x, y)]), Point(x, y + 150)])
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


ROOM = {(0, 0): 275, (0, 1): 325, (1, 1): 375}  # least distance between two node centres, so rims stay apart and a number fits; 1 is a big node


def spread(nodes: dict, links: set, slots: dict, big: dict) -> None:
    """Move cramped nodes apart, as little as possible. The client draws some so close that their rims touch at the tab's size."""
    ids = sorted(nodes)
    at = {g: [float(nodes[g]["x"]), float(nodes[g]["y"])] for g in ids}
    home = {g: tuple(at[g]) for g in ids}
    pairs = [(a, b, ROOM[tuple(sorted((big[a], big[b])))]) for i, a in enumerate(ids) for b in ids[i + 1:] if math.dist(home[a], home[b]) < 1200]
    lines = [(g, a, b, 210 + 40 * big[g]) for a, b in sorted(links) for g in ids if g not in (a, b) and math.dist(home[g], home[a]) < 1800]
    for turn in range(900):
        for g in ids:  # drawn back to the client's place, less and less
            pull = 0.03 * max(0, 1 - turn / 600)
            at[g] = [p + (h - p) * pull for p, h in zip(at[g], home[g])]
        for a, b, need in pairs:
            dx, dy = at[b][0] - at[a][0], at[b][1] - at[a][1]
            d = math.hypot(dx, dy) or 1
            if d < need:
                m = (need - d) / d / 2
                at[a] = [at[a][0] - dx * m, at[a][1] - dy * m]
                at[b] = [at[b][0] + dx * m, at[b][1] + dy * m]
        for g, a, b, need in lines:  # off the lines that aren't its own
            (px, py), (ax, ay), (bx, by) = at[g], at[a], at[b]
            t = max(0, min(1, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / (((bx - ax) ** 2 + (by - ay) ** 2) or 1)))
            dx, dy = px - ax - t * (bx - ax), py - ay - t * (by - ay)
            d = math.hypot(dx, dy) or 1
            if d < need:
                m = (need - d) / d / 2
                at[g] = [px + dx * m, py + dy * m]
                at[a] = [ax - dx * m * (1 - t), ay - dy * m * (1 - t)]
                at[b] = [bx - dx * m * t, by - dy * m * t]
        for g in ids:  # and clear of the slot the gift lies in
            x, y = slots[nodes[g]["t"]]
            dx, dy = at[g][0] - x, at[g][1] - y
            d = math.hypot(dx, dy) or 1
            if d < 330:
                at[g] = [x + dx * 330 / d, y + dy * 330 / d]
    for g in ids:
        nodes[g]["x"], nodes[g]["y"] = round(at[g][0]), round(at[g][1])


def draw_map(a) -> None:
    """Where the tab draws each node: the client's own layout, with cramped nodes moved apart."""
    import wombgift_tables as tables
    place, links = tables.graph(Path(a.psg).read_bytes())
    game = page_data()["nodes"]
    nodes = {g: {"t": n["t"], "x": round(place[g][0] + MOVED[n["t"]][0]), "y": round(place[g][1] + MOVED[n["t"]][1])} for g, n in game.items() if g in place}
    first = {n["t"]: g for g, n in game.items() if n.get("start")}
    root = {t: next(x for link in links if g in link for x in link if x not in game) for t, g in first.items()}
    slots = {t: [round(v + m) for v, m in zip(place[r], MOVED[t])] for t, r in root.items()}
    spread(nodes, {x for x in links if x[0] in nodes and x[1] in nodes}, slots, {g: int(bool(n["big"])) for g, n in game.items()})
    shape = outlines(nodes, {x for x in links if x[0] in nodes and x[1] in nodes}, slots, first)
    spots = json.dumps({g: [n["x"], n["y"]] for g, n in nodes.items()}, separators=(",", ":"))
    MAP.write_text("/* Where the Wombgifts tab draws each Genesis Tree node, and the soft outline round each tree. Drawn by `python tools/wombgifts.py map`.\n"
                   "   Only the drawing: what a node does and what it is joined to come from the tables. A node missing here is put beside one it is joined to. */\n"
                   f"(root => {{ const map = {{ spots: {spots},\n  shapes: {json.dumps(shape, separators=(',', ':'))} }};\n"
                   '  if (typeof module !== "undefined") module.exports = map; else root.WombMap = map; })(typeof window === "undefined" ? globalThis : window);\n', encoding="utf-8", newline="\n")
    print(f"wrote {MAP.relative_to(ROOT).as_posix()}: {len(nodes)} nodes")


# --- prices ---
def sold_as() -> dict:
    """The saved searches that price each rare item, and each gift by item level."""
    out: dict = {"gear": {}, "gifts": {}}
    for kind, name, level, search in db.game().execute("select kind, name, level, search from wombgift_search order by rowid"):
        found = out["gear"] if kind == "gear" else out["gifts"].setdefault(name, {})
        found.setdefault(name if kind == "gear" else str(level), []).append(search)
    return out


def asked(searches: list[str], rows: list[dict], items: dict[str, float], mine: set[str]) -> dict | None:
    """What the newest saved search under one of these names says an item goes for, in div. None when nobody has searched."""
    from listings import CURRENCY
    found = [r for r in rows if r["search"] in searches and r["state"] != "gone" and r["id"] not in mine and r["league"] == saved_prices.LEAGUE]
    if not found:
        return None
    at = max(r["time"] for r in found)
    asks = []
    for r in found:
        amount, _, unit = r["price"].partition(" ")
        rate = 1.0 if unit == "divine" else items.get(PAID_IN.get(unit) or CURRENCY.get(unit, "").removeprefix("currency/"))
        if r["time"] == at and rate:
            asks.append(float(amount) * rate)
    asks = sorted(asks)[:CHEAPEST]
    return {"div": float(f"{statistics.median(asks):.4g}"), "from": "asks", "said": f"middle of the {len(asks)} cheapest asks" if len(asks) > 1 else "the only ask", "at": at} if asks else None


def from_listings(items: dict[str, float]) -> dict:
    import listings
    rows, mine, want = listings.saved_rows(), saved_prices.own_ids(), sold_as()
    gear = {name: p for name, searches in want["gear"].items() if (p := asked(searches, rows, items, mine))}
    tree = {g: t for t, g in TREES.items()}
    gifts = {tree[g]: [{"level": int(level), **p} for level, searches in levels.items() if (p := asked(searches, rows, items, mine))] for g, levels in want["gifts"].items()}
    return {"gear": gear, "gifts": gifts}


def prices(a) -> None:
    import exchange_feed
    end, items = exchange_feed.recent(a.hours, a.league)
    if "Chaos Orb" not in items:
        raise SystemExit("the feed shows no Chaos Orb price: nothing was changed")
    items = {k: float(f"{v[0]:.5g}") for k, v in sorted(items.items())}
    data = {"at": datetime.fromtimestamp(end, timezone.utc).isoformat().replace("+00:00", "Z"), "hours": a.hours, "items": items, **from_listings(items)}
    file = save("prices.json", data)
    print(f"wrote {paths.shown(file)}: {len(items)} exchange prices, 1 chaos is {items['Chaos Orb']:.4g} div; {len(data['gear'])} rare items and "
          f"{sum(map(len, data['gifts'].values()))} gift prices from saved listings")
    if page_data():
        write_page()


def missing(a) -> None:
    have, want = saved("prices.json"), sold_as()
    for name, searches in want["gear"].items():
        p = have.get("gear", {}).get(name)
        print(f"{name:60} " + (f"{p['div']:g} div, {p['said']}, {p['at']}" if p else f"NO PRICE. Search to save: {searches[0]}"))


RANK = """const W=require(process.argv[1]),fs=require('fs'),R=f=>JSON.parse(fs.readFileSync(f)),D=R(process.argv[2]),P=W.priced(R(process.argv[3])),E=W.make(D),L=+process.argv[4];
console.log(JSON.stringify(D.builds.map(b=>{const level=L||b.level,s=W.sums(E,P,b.tree,b.ids,level);return{...b,level,...s}}).sort((a,b)=>b.profit-a.profit)))"""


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
    x = sub.add_parser("prices", help="currency from the exchange feed, rare items and gifts from saved listings")
    x.add_argument("--hours", type=int, default=6)
    x.add_argument("--league", default=saved_prices.LEAGUE)
    x.set_defaults(go=prices)
    x = sub.add_parser("rank", help="what each found tree is worth now")
    x.add_argument("--level", type=int)
    x.set_defaults(go=rank)
    x = sub.add_parser("missing", help="items without a price, and the search each needs")
    x.set_defaults(go=missing)
    x = sub.add_parser("page", help="write the tab's data again")
    x.add_argument("--art", help="folder of .webp pictures for the nodes")
    x.set_defaults(go=lambda a: write_page(a.art))
    x = sub.add_parser("map", help="draw the tab's map again")
    x.add_argument("--psg", required=True, help="the client's tree file: tools/client_files.mjs")
    x.set_defaults(go=draw_map)
    a = p.parse_args()
    a.go(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
