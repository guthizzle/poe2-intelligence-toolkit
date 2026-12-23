"""Build passive-tree usage pages (and heatmap PNGs) for a ladder snapshot.

Usage: python tools/ladder_tree_build.py research/raw/<date>_poeninja-tree.jsonl

Input lines (after a `_meta` line): {"kind": "heatmap", "params": {...},
"total": N, "passives": [[node_id, characters], ...]} or {"kind":
"character", ...} (see the raw entry). Node ids are PoB tree node keys
(src/TreeData/1_0/tree.lua), so names and positions come from the pinned
PoB checkout (python tools/pob_sync.py). Writes data/ladder/<date>/tree/.
PNG heatmaps need Pillow; without it only the markdown is written.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402
import lua_table  # noqa: E402
import pob_sync  # noqa: E402
import tree_diff  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def load_tree(ver: str = "1_0") -> dict:
    path = pob_sync.folder() / "src" / "TreeData" / ver / "tree.lua"
    if not path.exists():
        sys.exit(f"{path} missing: run python tools/pob_sync.py")
    return lua_table.loads(path.read_text(encoding="utf-8"))


def kind(n: dict) -> str:
    if n.get("isKeystone"):
        return "keystone"
    if n.get("isNotable"):
        return "notable"
    if n.get("isJewelSocket"):
        return "jewel socket"
    return "small"


def positions(tree: dict) -> dict[int, tuple[float, float]]:
    c = tree["constants"]
    radii, per = c["orbitRadii"], c["skillsPerOrbit"]
    out = {}
    for nid, n in tree["nodes"].items():
        if not isinstance(n, dict) or n.get("group") is None or n.get("ascendancyName") or n.get("isQuestReward"):
            continue  # campaign rewards are drawn beside the tree, not on it
        g = tree["groups"].get(n["group"])
        if not g:
            continue
        orbit = (n.get("orbit") or 0) + 1  # Lua tables are 1-based
        idx = n.get("orbitIndex") or 0
        angles = c["orbitAnglesByOrbit"].get(orbit)
        a = angles.get(idx + 1, 0) if angles else 2 * math.pi * idx / per.get(orbit, 1)
        r = radii.get(orbit, 0)
        out[nid] = (g["x"] + r * math.sin(a), g["y"] - r * math.cos(a))
    return out


def stat_line(n: dict) -> str:
    return "; ".join(tree_diff.stats(n))


def share_table(rec: dict, nodes: dict, base: dict[int, float] | None, kinds: set[str], n: int) -> list[str]:
    t = rec["total"]
    rows = []
    for nid, c in rec["passives"]:
        node = nodes.get(int(nid))
        if not node or node.get("ascendancyName") or kind(node) not in kinds:
            continue
        sh = c / t
        lift = (sh / base[int(nid)]) if base and base.get(int(nid)) else None
        rows.append((sh, lift, node, nid))
    rows.sort(key=lambda r: -r[0])
    head = "| Node | Type | Share | Lift vs ladder | Text |" if base else "| Node | Type | Share | Text |"
    out = [head, "|---|---|---|---|---|" if base else "|---|---|---|---|"]
    for sh, lift, node, nid in rows[:n]:
        txt = stat_line(node)[:160]
        name = node.get("name") or nid
        if base:
            out.append(f"| {name} | {kind(node)} | {sh:.0%} | {lift:.1f}x | {txt} |" if lift else f"| {name} | {kind(node)} | {sh:.0%} | - | {txt} |")
        else:
            out.append(f"| {name} | {kind(node)} | {sh:.0%} | {txt} |")
    return out


def heatmap_png(rec: dict, pos: dict, path: Path, title: str) -> bool:
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return False
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    W = 2000
    s = (W - 40) / (maxx - minx)
    H = int((maxy - miny) * s) + 80
    img = Image.new("RGB", (W, H), (14, 14, 18))
    d = ImageDraw.Draw(img)
    shares = {int(nid): c / rec["total"] for nid, c in rec["passives"]}
    for nid, (x, y) in pos.items():
        px, py = 20 + (x - minx) * s, 60 + (y - miny) * s
        d.ellipse([px - 1, py - 1, px + 1, py + 1], fill=(70, 70, 80))
    ramp = [(40, 40, 120), (120, 40, 160), (220, 60, 90), (255, 160, 40), (255, 250, 180)]
    for nid, (x, y) in sorted(pos.items(), key=lambda kv: shares.get(kv[0], 0)):
        sh = shares.get(nid)
        if not sh or sh < 0.01:
            continue
        px, py = 20 + (x - minx) * s, 60 + (y - miny) * s
        v = math.log1p(100 * min(sh, 1.0)) / math.log1p(100)  # 1% -> 0.15, 10% -> 0.52, 100% -> 1
        f = v * (len(ramp) - 1)
        i = min(int(f), len(ramp) - 2)
        t = f - i
        col = tuple(int(ramp[i][k] + (ramp[i + 1][k] - ramp[i][k]) * t) for k in range(3))
        r = 1.5 + 5 * v
        d.ellipse([px - r, py - r, px + r, py + r], fill=col)
    d.text((20, 20), f"{title}  (colour and size = share of {rec['total']} characters allocating the node; blue 1%, red ~10%, orange ~30%, pale yellow ~100%; grey = under 1%)", fill=(230, 230, 230))
    img.save(path)
    return True


def num(v) -> float | None:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    m = re.fullmatch(r"([\d.]+)([kMB]?)", str(v))
    return float(m.group(1)) * {"": 1, "k": 1e3, "M": 1e6, "B": 1e9}[m.group(2)] if m else None


def fmt(n) -> str:
    if n is None:
        return "-"
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "k")):
        if abs(n) >= div:
            return f"{n / div:.1f}{suf}".replace(".0", "")
    return f"{n:.0f}"


def ceiling(rec: dict, key: str) -> dict:
    """#1, #10, #50 of a list sorted by `key`, and how many rows sit above 3x #10 (likely gamed)."""
    vals = [num(v) for v in (rec["rows"].get(key) or [])]
    vals = sorted((v for v in vals if v is not None), reverse=True)
    if not vals:
        return {}
    at = lambda i: vals[i] if len(vals) > i else None  # noqa: E731
    ten = at(9)
    out = {"top": at(0), "p10": ten, "p50": at(49), "outliers": sum(1 for v in vals if ten and v > 3 * ten)}
    rows = rec["rows"]
    if key == "dps" and rows.get("skill"):
        best = max(range(len(rows["dps"])), key=lambda i: num(rows["dps"][i]) or 0)
        out["top_skill"] = rows["skill"][best]
    return out


def ceilings_page(sorted_recs: list[dict], snap: str, raw_id: str, fm) -> list[str]:
    p = fm(f"D-ladder/{snap}/ceilings", f"Highest DPS and eHP per build {snap}",
           "Top-end DPS and eHP per ascendancy and archetype (#1, #10, #50 of poe.ninja's top 100), with gamed-calc flags.")
    p += [f"# Highest DPS and eHP per build, {snap}", "",
          f"Source: {raw_id} (poe.ninja search sorted by `dps` or `ehp`, top 100 rows).", "",
          "**Read with care.** poe.ninja shows its own calculation of each character, and some players",
          "game it (configs, swaps, conditions that never happen together) to post absurd numbers.",
          "The #1 value is often such a character, so use **#10** as the realistic ceiling and **#50**",
          "as a strong-but-normal build. 'Gamed?' counts rows above 3x the #10 value. A higher number",
          "does not make a build better: clear speed, safety and cost are not in these numbers.", ""]
    for key, label in (("dps", "DPS"), ("ehp", "eHP")):
        p += [f"## {label} by ascendancy", "", f"| Ascendancy | #1 | #10 | #50 | Gamed? |" + (" #1 skill |" if key == "dps" else ""),
              "|---|---|---|---|---|" + ("---|" if key == "dps" else "")]
        rows = [r for r in sorted_recs if r["params"].get("sort") == key and "skills" not in r["params"]]
        rows.sort(key=lambda r: -(ceiling(r, key).get("p10") or 0))
        for r in rows:
            c = ceiling(r, key)
            name = r["params"].get("class", "Whole ladder")
            extra = f" {c.get('top_skill', '-')} |" if key == "dps" else ""
            p.append(f"| {name} | {fmt(c.get('top'))} | {fmt(c.get('p10'))} | {fmt(c.get('p50'))} | {c.get('outliers', 0)} |{extra}")
        p.append("")
    p += ["## DPS by archetype (ascendancy + main skill)", "", "| Archetype | Characters | #1 | #10 | #50 | Gamed? |", "|---|---|---|---|---|---|"]
    rows = [r for r in sorted_recs if r["params"].get("sort") == "dps" and "skills" in r["params"]]
    rows.sort(key=lambda r: -(ceiling(r, "dps").get("p10") or 0))
    for r in rows:
        c = ceiling(r, "dps")
        p.append(f"| {r['params']['class']}: {r['params']['skills']} | {r['total']} | {fmt(c.get('top'))} | {fmt(c.get('p10'))} | {fmt(c.get('p50'))} | {c.get('outliers', 0)} |")
    return p


def main(src: Path) -> None:
    lines = [json.loads(x) for x in src.read_text(encoding="utf-8").splitlines() if x.strip()]
    meta = lines[0]
    date, raw_id = meta["date"], meta["raw_id"]
    snap = meta.get("snapshot", date)  # folder name: date, or date-league for other leagues
    heat = [r for r in lines[1:] if r.get("kind") == "heatmap"]
    chars = [r for r in lines[1:] if r.get("kind") == "character"]
    sorted_recs = [r for r in lines[1:] if r.get("kind") == "sorted"]
    tree_ver = meta.get("tree", "1_0")
    tree = load_tree(tree_ver)
    nodes = tree["nodes"]
    pos = positions(tree)
    out = ROOT / "data" / "ladder" / snap / "tree"
    (out / "pob").mkdir(parents=True, exist_ok=True)
    overall = next(r for r in heat if not r["params"])
    base = {int(nid): c / overall["total"] for nid, c in overall["passives"]}
    unmapped = sum(1 for nid, _ in overall["passives"] if int(nid) not in nodes)
    src_line = (f"Source: {raw_id} (poe.ninja builds search with heatmap=true, {meta['league']}, {snap}). "
                f"Share = characters allocating the node / characters in the search. Lift = share here / share on the whole ladder. "
                f"Node text from PoB {tree_ver.replace('_', '.')} tree (pin {datasets.pins()['pob-poe2']}).")

    def fm(id_, title, summary):
        return ["---", f"id: {id_}", f"title: {title}", f"summary: {summary}", f"game_version: {meta.get('game_version', '1.0.0')}", f"snapshot: {date}", "---", ""]

    pngs = []
    o = fm(f"D-ladder/{snap}/tree/overall", f"Passive tree usage, whole ladder {snap}",
           f"Most allocated keystones, notables and jewel sockets of all {overall['total']} characters.")
    o += [f"# Passive tree usage, whole ladder, {snap}", "", src_line, ""]
    if heatmap_png(overall, pos, out / "heatmap-overall.png", f"Whole ladder {snap}"):
        o += ["Heatmap: [heatmap-overall.png](heatmap-overall.png)", ""]
        pngs.append("heatmap-overall.png")
    o += ["## Keystones", ""] + share_table(overall, nodes, None, {"keystone"}, 40) + [""]
    o += ["## Notables (top 80)", ""] + share_table(overall, nodes, None, {"notable"}, 80) + [""]
    o += ["## Jewel sockets (top 20)", ""] + share_table(overall, nodes, None, {"jewel socket"}, 20) + [""]
    o += [f"{unmapped} of {len(overall['passives'])} node ids poe.ninja reported are not in the PoB {tree_ver.replace('_', '.')} tree (class starts or nodes PoB lacks).", ""]
    (out / "overall.md").write_text("\n".join(o) + "\n", encoding="utf-8")

    idx_rows = []
    by_asc = [r for r in heat if list(r["params"]) == ["class"]]
    combos = [r for r in heat if set(r["params"]) == {"class", "skills"}]
    for r in by_asc:
        a = r["params"]["class"]
        p = fm(f"D-ladder/{snap}/tree/{slug(a)}", f"{a} passive tree usage {snap}",
               f"{a} ({r['total']} characters): keystones and notables by share, with lift vs the whole ladder.")
        p += [f"# {a}: passive tree usage, {snap}", "", src_line, ""]
        if len(pngs) < 12 and heatmap_png(r, pos, out / f"heatmap-{slug(a)}.png", f"{a} {snap}"):
            p += [f"Heatmap: [heatmap-{slug(a)}.png](heatmap-{slug(a)}.png)", ""]
            pngs.append(f"heatmap-{slug(a)}.png")
        p += ["## Keystones", ""] + share_table(r, nodes, base, {"keystone"}, 15) + [""]
        p += ["## Notables (top 50)", ""] + share_table(r, nodes, base, {"notable"}, 50) + [""]
        mine = [x for x in combos if x["params"]["class"] == a]
        for x in mine:
            sk = x["params"]["skills"]
            p += [f"## Archetype: {sk} ({x['total']} characters)", "", "Top 25 notables and keystones:", ""]
            p += share_table(x, nodes, base, {"notable", "keystone"}, 25) + [""]
        (out / f"{slug(a)}.md").write_text("\n".join(p) + "\n", encoding="utf-8")
        idx_rows.append(f"| [{slug(a)}.md]({slug(a)}.md) | {a}: {r['total']} characters; " + ", ".join(x["params"]["skills"] for x in mine) + " |")

    # sample characters
    c = fm(f"D-ladder/{snap}/tree/characters", f"Sample characters {snap}",
           f"{len(chars)} example characters, one per big archetype: tree notables, skills, uniques, defences, PoB code.")
    c += [f"# Sample characters, {snap}", "",
          f"Source: {raw_id}. One character per archetype (the first poe.ninja lists for the ascendancy + skill search). "
          "A sample of one, not the meta: use the heatmap pages for shares. PoB codes are in `pob/` (import into PoB, or unpack with tools/share_code.py read).", ""]
    for ch in chars:
        sl = slug(ch["archetype"])
        names = []
        for nid in ch.get("passives") or []:
            n = nodes.get(int(nid))
            if n and (n.get("isNotable") or n.get("isKeystone")) and not n.get("ascendancyName"):
                names.append(n.get("name"))
        asc = [nodes[int(i)].get("name") for i in ch.get("passives") or [] if int(i) in nodes and nodes[int(i)].get("ascendancyName") and nodes[int(i)].get("isNotable")]
        d = ch.get("defensiveStats") or {}
        uniq = [f"{i.get('name')} ({i.get('slot')})" for i in (ch.get("items") or []) + (ch.get("jewels") or []) + (ch.get("flasks") or []) if i.get("rarity") == "Unique"]
        groups = [" + ".join(g) for g in ch.get("skills") or [] if g]
        c += [f"## {ch['archetype']}", "",
              f"- Level {ch.get('level')}; life {d.get('life')}, ES {d.get('energyShield')}, armour {d.get('armour')}, evasion {d.get('evasionRating')}, spirit {d.get('spirit')}, movement {d.get('movementSpeed')}%",
              f"- Keystones: {', '.join(ch.get('keystones') or []) or '-'}",
              f"- Ascendancy notables: {', '.join(asc) or '-'}",
              f"- Main-tree notables ({len(names)}): {', '.join(sorted(names))}",
              f"- Uniques: {', '.join(uniq) or '-'}",
              f"- Skill groups: " + " | ".join(groups),
              f"- PoB code: [pob/{sl}.txt](pob/{sl}.txt)", ""]
        if ch.get("pob"):
            (out / "pob" / f"{sl}.txt").write_text(ch["pob"] + "\n", encoding="utf-8")
    (out / "characters.md").write_text("\n".join(c) + "\n", encoding="utf-8")

    if sorted_recs:
        page = ceilings_page(sorted_recs, snap, raw_id, fm)
        (out.parent / "ceilings.md").write_text("\n".join(page) + "\n", encoding="utf-8")
    ix = [f"# Passive tree usage, {snap}", "", src_line, "", "| File | Holds |", "|---|---|",
          "| [overall.md](overall.md) | Whole ladder: keystones, top 80 notables, jewel sockets." + (" Heatmap PNG." if pngs else "") + " |",
          f"| [characters.md](characters.md) | {len(chars)} sample characters (one per big archetype) with notables, uniques, skills; PoB codes in pob/. |"]
    ix += idx_rows
    if pngs:
        ix += ["", "Heatmap images: " + ", ".join(f"[{p}]({p})" for p in pngs)]
    (out / "INDEX.md").write_text("\n".join(ix) + "\n", encoding="utf-8")
    datasets.stamp("ladder", [src, datasets.pin("pob-poe2")], add=True)
    print(f"built {out.relative_to(ROOT)}: {len(by_asc)} ascendancies, {len(combos)} archetypes, {len(chars)} characters, {len(pngs)} PNGs, {unmapped} unmapped ids")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main(Path(sys.argv[1]))
