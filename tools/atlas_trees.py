#!/usr/bin/env python3
"""The atlas trees: which points to take first for each farm, and the data and pictures of the app's Atlas tab.

  python tools/atlas_trees.py plan [temple]     the order to take points in, with what each node says, needs and which option to pick
  python tools/atlas_trees.py page              write the tab's data again: after a change to the tables
  python tools/atlas_trees.py art               fetch the game's pictures and pack them, once and after a patch. Needs Node.js and the package pillow

Nodes, links, options and what opens a node are tables: `python tools/get.py atlas_tree` fills them from the newest client and poe2db (empty in a
fresh copy), `python tools/ask.py get_atlas_tree` reads them. The farms are the tables atlas_farm to atlas_farm_pick (schema/farming.sql): the nodes to head
for, in order, and the option to pick. The way there is worked out here: always the fewest points to the next goal, then the rest, open nodes before locked ones.
The tab reads app/atlas/ in the private folder (tools/paths.py), which projects/app/gather.py publishes with the app. Pictures are the game
maker's: they never go into Git. The game can't import an atlas tree (library page endgame/atlas-tree), so points are taken by hand.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402
import db  # noqa: E402
import paths  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TREE = "atlas-tree/nodes.jsonl"
GRAPH = "metadata/atlasskillgraphs/atlasskillgraph.psg"
STRINGS = "data/balance/clientstrings.datc64"
WORDS = [f"data/statdescriptions/{n}_stat_descriptions.csd" for n in ("atlas_variant", "atlas", "map")]
TEXTS = "https://poe2db.tw/data/atlas-skill-tree/1.0/data_us.json"
CORE = "Core"
SCREEN = "art/textures/interface/2d/2dart/uiimages/ingame/atlasscreen/"
FRAMES = {"small": "passiveskillscreenpassiveframe", "notable": "atlaspassiveskillscreennotableframe", "keystone": "atlaspassiveskillscreenkeystoneframe"}
STATES = ("normal", "canallocate", "active")
# Where the client draws the paintings, in its own units: the main tree's round (0, -2880), a league tree's round its first node, moved by the table's IllustrationY.
CORE_PICTURE, LEAGUE_WIDE = ("precursortheme/atlasmaintreebg2", 0, -2880, 5885), 2736


# ---------------------------------------------------------------- the table
def plain(line: str) -> str:
    """The game's markup out of a line: [Hit|Hits] reads Hits. A break stays a break, also where the source glued two words over it."""
    line = re.sub(r"\s*<br\s*/?>\s*", "\n", line)
    line = re.sub(r"<[^>]+>", "", re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", line)).replace("\\n", "\n")
    return re.sub(r" {2,}", " ", re.sub(r"\bto(?=drop\b)", "to ", line)).strip()


def descriptions(files: list[str]) -> dict[str, tuple[str, float]]:
    """{stat: (the game's English line with {0} for the number, what the number is divided by)} of stats described alone. The first file that names a
    stat counts, as in the client; one it gives no description has an empty line: the game shows nothing for it."""
    out: dict[str, tuple[str, float]] = {}
    for text in files:
        for block in re.split(r"(?m)^\s*(?=(?:no_)?description\b)", text):
            if m := re.match(r"no_description\s+(\S+)", block):
                out.setdefault(m[1], ("", 1))
            elif m := re.match(r"description[^\n]*\n\s*1 (\S+)\s*\n([\s\S]*)", block):
                english = re.split(r"(?m)^\s*lang ", m[2])[0]
                if line := next((x for x in re.finditer(r'"([^"]*\{0\}[^"]*)"([^\n]*)', english) if "negate" not in x[2]), None):
                    out.setdefault(m[1], (line[1], 100 if "divide_by_one_hundred" in line[2] else 1))
    return out


def readable(lines: list[str], said: dict[str, tuple[str, float]]) -> list[str]:
    """poe2db shows a stat it has no words for as its bare name and number. The game's own words for it, or no line when the game has none either."""
    out = []
    for line in lines:
        if raw := re.fullmatch(r"([a-z][a-z0-9 +%\-]*?) (-?\d+)", line):
            words, by = said.get(raw[1].replace(" ", "_"), ("", 1))
            line = plain(words.replace("{0}", f"{int(raw[2]) / by:g}"))
        if line:
            out.append(line)
    return out


def nodes(passives: list[dict], subtrees: list[dict], graph: tuple[dict, set], texts: dict, string, said: dict) -> list[dict]:
    """Every node of the client's atlas graph. `texts`: poe2db's nodes by id. `string(row)`: the (name, text) of a row of the client's
    strings. `said`: descriptions()."""
    by_id, trees = {p["PassiveSkillGraphId"]: p for p in passives}, {t["rownum"]: t["Id"] for t in subtrees}
    place, links = graph
    near = defaultdict(set)
    for a, b in links:
        near[a].add(b)
        near[b].add(a)
    out = []
    for gid in sorted(place, key=int):
        p, shown = by_id.get(gid), texts.get(gid)
        if not p or shown is None:
            raise SystemExit(f"node {gid} is in the client's tree but not in the pinned tables or on poe2db yet: move the pin (governance/new-patch.md) or try again later")
        need = ""
        if p["Requirement"]:
            name, need = string(int(p["Requirement"]))
            if not name.startswith("Atlas"):
                raise SystemExit(f"the pinned tables and the newest client number their texts differently ({name}): move the pin first (governance/new-patch.md)")
        options = []
        for v in shown.get("variantEffects") or []:
            own = by_id[str(v["effect"])]["Name"]
            options.append({"name": own.rpartition(": ")[2] or own, "text": readable([plain(s) for s in v["stats"]], said)})
        out.append({"id": gid, "tree": trees[p["AtlasSubTree"]] if p["AtlasSubTree"] else CORE, "name": p["Name"],
                    "kind": "start" if p["IsRootOfAtlasTree"] else "keystone" if p["IsKeystone"] else "notable" if p["IsNotable"] else "small",
                    "free": bool(p["IsFree"]), "needs": need, "x": round(place[gid][0]), "y": round(place[gid][1]), "icon": p["Icon_DDSFile"].lower(),
                    "text": readable([plain(s) for s in shown.get("stats") or []], said), "options": options, "links": sorted(near[gid], key=int)})
    for t in {n["tree"] for n in out}:
        if sum(n["kind"] == "start" for n in out if n["tree"] == t) != 1:
            raise SystemExit(f"the {t} tree has no single first node: read the client's file again before trusting it")
    return out


def csvs(*names: str) -> list[list[dict]]:
    import repoe_items_capture
    import wombgift_tables
    folder = repoe_items_capture.export()
    return [wombgift_tables.read(folder, n) for n in names]


def build_tree(files: Path | None = None) -> str:
    """Fetch and write the tree. `files`: a folder that has the client's files already."""
    import wombgift_tables as client
    from monsters import Table
    with tempfile.TemporaryDirectory() as tmp:
        folder = files or Path(tmp)
        patch = "file" if files else client.client_files(folder, [GRAPH, STRINGS, *WORDS])
        graph, table = client.graph((folder / Path(GRAPH).name).read_bytes()), Table(folder / Path(STRINGS).name)
        found = nodes(*csvs("PassiveSkills", "AtlasPassiveSkillSubTrees"), graph, json.loads(client.fetch(TEXTS))["nodes"], lambda row: (table.text(row, 0), table.text(row, 8)),
                      descriptions([(folder / Path(w).name).read_text(encoding="utf-16") for w in WORDS]))
    file = datasets.DATA / TREE
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("".join(json.dumps(n, ensure_ascii=False) + "\n" for n in found), encoding="utf-8", newline="\n")
    datasets.stamp(file.parent, [datasets.pin("dat-export")])
    return f"built   atlas_tree: {len(found)} nodes, {sum(len(n['links']) for n in found) // 2} links, from client {patch}"


# ---------------------------------------------------------------- the order of points
def table() -> dict[str, dict]:
    file = datasets.DATA / TREE
    if not file.exists():
        raise SystemExit("the atlas tree's table is still empty: python tools/get.py atlas_tree")
    return {n["id"]: n for n in db.rows(file)}


def farms() -> list[dict]:
    """Each farm with its trees: the nodes to head for, those to skip, and the option to pick on a node (None: any)."""
    ask = db.game().execute
    out = []
    for f, *words in ask("select farm, name, short, why, tablets, maps, master from atlas_farm order by place"):
        out.append({"id": f, **dict(zip(("name", "short", "why", "tablets", "maps", "master"), words)), "plans": [
            {"tree": t, **{key: [n for n, in ask("select node from atlas_farm_node where farm = ? and tree = ? and use = ? order by place", (f, t, use))]
                           for key, use in (("goals", "goal"), ("skip", "skip"))},
             "pick": dict(ask("select node, option from atlas_farm_pick where farm = ? and tree = ? order by rowid", (f, t)).fetchall()), "basis": basis, "skip_why": why or ""}
            for t, basis, why in ask("select tree, basis, why_skip from atlas_farm_tree where farm = ? order by place", (f,)).fetchall()]})
    return out


def order(all_nodes: dict[str, dict], tree: str, goals: list[str], skip: list[str] = ()) -> tuple[list[str], int]:
    """(the nodes in the order to take them, how many of them the goals need). Free nodes cost no point, so they aren't in it."""
    own = {g: n for g, n in all_nodes.items() if n["tree"] == tree and not n["free"]}
    named: dict[str, str] = {}
    for g, n in own.items():
        named.setdefault(n["name"], g)
    if missing := [x for x in (*goals, *skip) if x not in named]:
        raise SystemExit(f"a farm names nodes the {tree} tree doesn't have: {', '.join(missing)}")
    got = [next(g for g, n in own.items() if n["kind"] == "start")]
    never = {named[x] for x in skip}

    def way(targets: set[str], closed: set[str]) -> list[str]:
        queue, seen = [[g] for g in got], set(got)
        for path in queue:   # grows while it is read: the shortest way comes first
            if path[-1] in targets:
                return path[1:]
            for b in all_nodes[path[-1]]["links"]:
                if b in own and b not in seen and b not in closed:
                    seen.add(b)
                    queue.append([*path, b])
        return []
    for x in goals:
        if named[x] not in got:
            step = way({named[x]}, never)
            if not step:
                raise SystemExit(f"nothing leads to {x} without a node the farm skips")
            got += step
    main = len(got) - 1
    for closed in (never | {g for g, n in own.items() if n["needs"]}, never):   # open nodes first, then those that need something done
        while step := way(own.keys() - set(got) - never, closed):
            got += step
    return got[1:], main


def planned(all_nodes: dict[str, dict], all_farms: list[dict]) -> list[dict]:
    """The farms with their orders worked out, the options checked against the game's."""
    out = []
    for f in all_farms:
        f = {**f, "trees": []}
        for t in f.pop("plans"):
            ids, main = order(all_nodes, t["tree"], t["goals"], t.get("skip", []))
            named = {all_nodes[g]["name"]: g for g in reversed(ids)}
            pick, open_ = {}, {g for g in ids if all_nodes[g]["options"]}
            for name, option in t.get("pick", {}).items():
                open_.discard(named.get(name))
                if option is None and name in named:   # no option is better than another
                    continue
                have = [o["name"] for o in all_nodes[named[name]]["options"]] if name in named else []
                if option not in have:
                    raise SystemExit(f"a farm picks {option!r} on {name!r}, which offers {have}")
                pick[named[name]] = have.index(option)
            if open_:
                raise SystemExit(f"no pick for {', '.join(sorted(all_nodes[g]['name'] for g in open_))} ({f['id']}); an empty option means any")
            skipped = [next(g for g, n in all_nodes.items() if n["tree"] == t["tree"] and n["name"] == x) for x in t.get("skip", [])]
            f["trees"].append({"tree": t["tree"], "order": ids, "main": main, "pick": pick, "skip": skipped, "basis": t["basis"], "why_skip": t.get("skip_why", "")})
        out.append(f)
    return out


def plan(which: str | None) -> int:
    all_nodes = table()
    found = [f for f in planned(all_nodes, farms()) if which in (None, f["id"])]
    if not found:
        print(f"no farm is called {which}. Farms: {', '.join(f['id'] for f in farms())}", file=sys.stderr)
        return 1
    for f in found:
        print(f"\n# {f['name']}\n{f['why']} Tablets: {f['tablets']} Maps: {f['maps']} Master: {f['master']}")
        for t in f["trees"]:
            print(f"\n## {t['tree']} tree, {len(t['order'])} points")
            for i, g in enumerate(t["order"], 1):
                n = all_nodes[g]
                if i == t["main"] + 1:
                    print("-- the rest, in any order")
                option = f" [pick {n['options'][t['pick'][g]]['name']}]" if g in t["pick"] else ""
                need = f" ({n['needs']})" if n["needs"] else ""
                print(f"{i:3} {n['name']}{option}: {'; '.join(n['text'])}{need}".replace("\n", " "))
            for g in t["skip"]:
                print(f"  - leave out {all_nodes[g]['name']}: {'; '.join(all_nodes[g]['text'])}")
    return 0


# ---------------------------------------------------------------- the tab
def page_data(all_nodes: dict[str, dict], subtrees: list[dict], all_farms: list[dict]) -> dict:
    start = {n["tree"]: n for n in all_nodes.values() if n["kind"] == "start"}
    art = {CORE: list(CORE_PICTURE[1:]), **{t["Id"]: [start[t["Id"]]["x"] + int(t["IllustrationX"]), start[t["Id"]]["y"] + int(t["IllustrationY"]), LEAGUE_WIDE] for t in subtrees}}
    kinds = ("small", "notable", "keystone", "start")
    return {"nodes": {g: {"t": n["tree"], "x": n["x"], "y": n["y"], "k": kinds.index(n["kind"]), "n": n["name"], "d": n["text"], "i": Path(n["icon"]).stem,
                          **({"free": 1} if n["free"] else {}), **({"need": n["needs"]} if n["needs"] else {}),
                          **({"o": [[o["name"], *o["text"]] for o in n["options"]]} if n["options"] else {})} for g, n in all_nodes.items()},
            "links": sorted({tuple(sorted((g, b))) for g, n in all_nodes.items() for b in n["links"]}),
            "trees": {t: {"start": start[t]["id"], "art": art[t]} for t in start}, "farms": planned(all_nodes, all_farms)}


def folder() -> Path:
    return paths.private("app", "atlas")


def write_page() -> None:
    data = page_data(table(), csvs("AtlasPassiveSkillSubTrees")[0], farms())
    file = folder() / "atlas.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {paths.shown(file)}: {len(data['nodes'])} nodes, {len(data['farms'])} farms. Publish it with the app: projects/app/gather.py")


def art_files(all_nodes: dict[str, dict], subtrees: list[dict]) -> dict[str, str]:
    """{short name: the client's file} of every picture the tab shows."""
    where = lambda s: SCREEN + s.lower().rpartition("atlasscreen/")[2] + ".dds"
    out = {Path(n["icon"]).stem: n["icon"] for n in all_nodes.values() if n["kind"] != "start"}
    out |= {f"{kind} {s}": f"{SCREEN}{name}{s}.dds" for kind, name in FRAMES.items() for s in STATES}
    out |= {f"start {t['Id']}": where(t["UI_Image"]) for t in subtrees} | {f"start {CORE}": f"{SCREEN}startingpointgeneralactive.dds"}
    out |= {f"bg {t['Id']}": where(t["UI_Background"]) for t in subtrees} | {f"bg {CORE}": f"{SCREEN}{CORE_PICTURE[0]}.dds", "tile": f"{SCREEN}precursortheme/atlasbgtile.dds"}
    return out


def cut(image, grey: bool):
    """An icon cut round, as it shows inside its frame. `grey`: for a node without its point."""
    from PIL import Image, ImageChops, ImageDraw, ImageEnhance
    mask = Image.new("L", (image.width * 4, image.height * 4))
    ImageDraw.Draw(mask).ellipse((4, 4, mask.width - 5, mask.height - 5), fill=255)
    if grey:
        image = ImageEnhance.Brightness(ImageEnhance.Color(image).enhance(.25)).enhance(.75)
    image = image.copy()
    image.putalpha(ImageChops.multiply(image.getchannel("A"), mask.resize(image.size, Image.LANCZOS)))
    return image


def pack(sources: Path, files: dict[str, str], out: Path) -> dict:
    """Icons and frames in one picture, the paintings each in their own."""
    from PIL import Image, ImageEnhance
    from tree_art import Sheet, fit, halo
    sheet = Sheet(1024)
    out.mkdir(parents=True, exist_ok=True)
    for name, file in files.items():
        image = Image.open(sources / Path(file).name).convert("RGBA")
        if name == "tile" or name.startswith("bg "):
            wide = 512 if name == "tile" else 1900 if name.endswith(CORE) else 1024
            image = fit(image, wide)
            if name != "tile":   # they are very dark: the game lights them from behind
                alpha = image.getchannel("A")
                image = ImageEnhance.Brightness(image).enhance(1.45)
                image.putalpha(alpha)
            image.save(out / f"{name.replace(' ', '-').lower()}.webp", "WEBP", quality=80, alpha_quality=85, method=4)
        elif name.startswith("start "):
            sheet.add(name, fit(image, 400))
        elif name.split()[0] in FRAMES:
            sheet.add(name, image)
            if name.endswith(STATES[-1]):
                sheet.add(f"{name.split()[0]} halo", halo(image))
        else:
            sheet.add(name, cut(fit(image, 128), False))
            sheet.add(f"{name} grey", cut(fit(image, 128), True))
    boxes = sheet.save(out / "icons.webp", 88)
    data = {"size": boxes["size"], "at": {name: boxes["at"][i] for name, i in sheet.names.items()}}
    (out / "icons.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    return data


def write_art(have: Path | None) -> None:
    import wombgift_tables as client
    files = art_files(table(), csvs("AtlasPassiveSkillSubTrees")[0])
    with tempfile.TemporaryDirectory() as tmp:
        if not have:
            client.client_files(Path(tmp), sorted(set(files.values())))
        data = pack(have or Path(tmp), files, folder())
    size = sum(f.stat().st_size for f in folder().glob("*.webp"))
    print(f"wrote {len(data['at'])} pictures, {size / 1e6:.1f} MB, to {paths.shown(folder())}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="do", required=True)
    sub.add_parser("plan", help="the order to take points in").add_argument("farm", nargs="?")
    sub.add_parser("page", help="write the tab's data again")
    sub.add_parser("art", help="fetch and pack the pictures").add_argument("--from", dest="have", type=Path, help="a folder that has the client's files already")
    a = p.parse_args()
    if a.do == "plan":
        return plan(a.farm)
    if a.do == "page":
        write_page()
    else:
        try:
            import PIL  # noqa: F401
        except ImportError:
            raise SystemExit("this needs: pip install pillow") from None
        write_art(a.have)
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
