"""Fills the two wombgift tables: `rates` (what a gift costs and gives) and `nodes` (the Genesis Tree). Run by tools/get.py, not by hand.

  python tools/get.py wombgift_rates     from the pinned client tables, the logged births and the estimates of library page endgame/wombgift-odds
  python tools/get.py wombgift_tree      from the newest client: nodes, effects and links. Needs node with npm, and downloads about 150 MB

They write data/wombgift-rates/rates.tsv and data/wombgift-tree/nodes.jsonl, which Git ignores; tools/db.py puts them in the tables
wombgift_rate, wombgift_node, wombgift_effect and wombgift_link (schema/game.sql). Read them with `python tools/ask.py get_wombgift_rates`
and `get_wombgift_tree`. Where a node is drawn isn't data: that is projects/wombgift-planner/app/womb-map.js.
"""
from __future__ import annotations

import csv
import html
import json
import math
import re
import shutil
import struct
import subprocess
import tempfile
import urllib.request
from collections import defaultdict
from pathlib import Path

import datasets
import db

ROOT = Path(__file__).resolve().parent.parent
RATES, TREE = "wombgift-rates/rates.tsv", "wombgift-tree/nodes.jsonl"
COLUMNS = ("kind", "gift", "item", "level", "value", "evidence", "basis")
GIFTS = {"Currency": "Lavish", "Amulets": "Ornate", "Rings": "Signet", "Belts": "Banded", "Breachstones": "Revelatory"}
LOGS = "raw/2026-12-25_genesis-tree-births-tables.md"
ODDS = "curated/endgame/wombgift-odds.md"
BASES = ("Lament Amulet", "Portent Amulet", "Absent Amulet", "Corona Amulet", "Breach Ring", "Refined Breach Ring", "Sinew Belt", "Stalking Belt",
         "Forking Belt", "Invoking Belt", "Breachlord Sac", "Altered Collarbone", "Essence of the Breach")

GRAPH = "metadata/leagueskillgraphs/chayulatreepassiveskillgraph.psg"
PAGE = "https://poe2db.tw/us/The_Genesis_Tree"
NEWEST = "https://raw.githubusercontent.com/repoe-fork/poe2/master/version.txt"   # the patch the public exports are at
AGENT = {"User-Agent": "poe2-intelligence-toolkit research script"}
RADIUS = (0, 82, 162, 335, 493, 662, 846, 248, 1086, 1322)   # of the orbits nodes sit on
SECTION = {"Genesis: Currency": "Lavish", "Genesis: Ring": "Signet", "Genesis: Amulet": "Ornate", "Genesis: Belt": "Banded"}


def read(csvs: Path, name: str) -> list[dict]:
    with (csvs / f"{name}.csv").open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


# ---------------------------------------------------------------- rates
def rates(csvs: Path, logs: list[dict], odds: list[dict], client: str) -> list[dict]:
    """Every rate with its evidence: game (client tables), log (counted births) or estimate (the library page)."""
    out = []

    def add(kind: str, gift: str, item: str, value, evidence: str, basis: str, level="") -> None:
        out.append(dict(zip(COLUMNS, (kind, gift, item, level, value, evidence, basis))))
    trees = {t["rownum"]: t for t in read(csvs, "BrequelPassiveSubTrees") if t["Id"] in GIFTS}
    percent = {r["gift"]: float(r["percent"]) for r in logs if r["kind"] == "Hiveblood percent"}
    for t in trees.values():
        add("points", GIFTS[t["Id"]], "", int(t["MaxPoints"]), "game", client)
    for r in read(csvs, "BrequelItemResourceValues"):
        if r["Reward"] in trees:
            gift = GIFTS[trees[r["Reward"]]["Id"]]
            add("hiveblood", gift, "", round(int(r["GraftbloodStorage"]) * percent[gift] / 100, 2), "game", f"{client} x the gift's {percent[gift]:g}%", int(r["FleshgraftLevel"]))
    for r in logs:
        if r["kind"] in ("birth", "refined birth"):
            add(r["kind"], r["gift"], r["item"], sum(int(v) for k, v in r.items() if k.startswith("L7") or k in ("L82", "DC")), "log", "births counted in player logs (S-0605)")
    for r in odds:
        add(r["kind"], r["gift"], r["item"], float(r["value"]), "estimate", r["basis"])
    names = {r["item"] for r in out if r["kind"] in ("birth", "refined birth", "orb share", "quality share")} | set(BASES)
    names |= {f"{q} {n}" for n in names for q in ("Greater", "Perfect")}
    for b in sorted(read(csvs, "BaseItemTypes"), key=lambda b: b["Name"]):
        if b["Name"] in names:
            names.remove(b["Name"])   # the first of a name counts
            add("lowest level", "", b["Name"], int(b["DropLevel"]), "game", client)
    return out


def build_rates(tmp: Path) -> None:
    import repoe_items_capture
    client = datasets.pin("dat-export")
    logs, odds = ([r for r in db.md_rows(ROOT / "research" / f) if r.get("kind")] for f in (LOGS, ODDS))
    file = datasets.DATA / RATES
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, COLUMNS, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None)
        w.writeheader()
        w.writerows(rates(repoe_items_capture.export(), logs, odds, client))
    datasets.stamp(file.parent, [client, LOGS, ODDS])


# ---------------------------------------------------------------- the tree
def graph(data: bytes) -> tuple[dict[str, tuple[float, float]], set[tuple[str, str]]]:
    """({node: its place in the client}, the links) of a .psg file."""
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
        raise SystemExit("the client's tree file has another layout than in patch 1.0.1: tools/wombgift_tables.py has to learn it first")
    return place, links


def words(page: str) -> list[str]:
    page = re.sub(r"(?s)<(script|style).*?</\1>", "", page)
    page = re.sub(r"</td>", " | ", re.sub(r"<(br|/div|/tr|/li|/h\d|/p)[^>]*>", "\n", page))
    return [x.strip() for x in html.unescape(re.sub(r"<[^>]+>", "", page)).split("\n") if x.strip()]


def texts(lines: list[str]) -> dict[tuple[str, str], list[list[str]]]:
    """{(gift, node's name): the lines of each node of that name}."""
    lines = lines[lines.index("The Genesis Tree"):]
    end = next((i for i, x in enumerate(lines) if x.startswith("Otherworldly Amulet") and i > 50), len(lines))
    starts = [i for i in range(1, end) if lines[i] in SECTION and not lines[i - 1].startswith("BrequelTree")]
    out = defaultdict(list)
    for i, nxt in zip(starts, [*(s - 1 for s in starts[1:]), end]):
        out[SECTION[lines[i]], lines[i - 1]].append([x for x in lines[i + 1:nxt] if not x.startswith("BrequelTree") and x not in SECTION])
    return out


def nodes(tables: dict[str, list[dict]], links: set, text: dict) -> list[dict]:
    """The four trees' nodes with their effects, text and links. The one that hangs on the tree's unnamed root is its start."""
    passives, stats = ({r["rownum"]: r for r in tables[t]} for t in ("PassiveSkills", "Stats"))
    trees, out = {r["rownum"]: r["Id"] for r in tables["BrequelPassiveSubTrees"]}, {}
    near = defaultdict(set)
    for a, b in links:
        near[a].add(b)
        near[b].add(a)
    for u in sorted(tables["BrequelTreePassiveUnlocks"], key=lambda u: int(u["Passive"])):
        p, gift = passives[u["Passive"]], GIFTS.get(trees[u["Tree"]])
        gid = p["PassiveSkillGraphId"]
        if gift not in SECTION.values() or gid not in near or p["Name"].startswith("[DNT"):
            continue
        has = [(stats[str(s)]["Id"], p[f"Stat{i}Value"]) for i, s in enumerate(json.loads(p["Stats"] or "[]"), 1)]
        same = text.get((gift, p["Name"]), [])
        shown = [v for k, v in has if not k.startswith("brequel_display") and int(v) > 1 and v != "100"]
        fit = [t for t in same if all(re.search(rf"(?<!\d){re.escape(v)}(?!\d)", " ".join(t)) for v in shown)] or same
        if not fit:
            raise SystemExit(f"poe2db has no text for the node {p['Name']} of the {gift} tree yet: try again later")
        out[gid] = {"id": gid, "gift": gift, "name": p["Name"], "kind": "notable" if p["IsNotable"] in ("1", "True", "true") else "small",
                    "icon": p["Icon_DDSFile"].split("/")[-1][:-4].replace("Keepers", ""), "text": fit[0],
                    "effects": {k.replace("brequel_reward_", "").rstrip("_="): int(v) for k, v in has}}
    for gid, n in out.items():
        n["links"] = sorted(near[gid] & out.keys(), key=int)
        n["start"] = bool(near[gid] - out.keys())
    for gift in SECTION.values():
        if sum(n["start"] for n in out.values() if n["gift"] == gift) != 1:
            raise SystemExit(f"the {gift} tree has no single first node: read the client's file again before trusting it")
    return list(out.values())


def fetch(url: str) -> str:
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
        return r.read().decode("utf-8")


def client_files(tmp: Path, files: list[str]) -> str:
    """Put files of the newest client in `tmp`, each under its last name, and say which patch they are from."""
    if not (shutil.which("npm") and shutil.which("node")):
        raise SystemExit("this needs Node.js (node and npm) to open the client's files: https://nodejs.org")
    patch = fetch(NEWEST).strip()
    for command in ([shutil.which("npm"), "install", "--ignore-scripts", "--silent", "pathofexile-dat"],
                    [shutil.which("node"), str(ROOT / "tools" / "client_files.mjs"), patch, str(tmp), *files]):
        done = subprocess.run(command, cwd=tmp, capture_output=True, encoding="utf-8", errors="replace")
        if done.returncode:
            raise SystemExit(f"{Path(command[0]).stem} failed: {(done.stderr or done.stdout).strip()[-600:]}")
    return patch


def client_graph(tmp: Path) -> tuple[bytes, str]:
    """The tree's file from the newest client, and that client's patch."""
    patch = client_files(tmp, [GRAPH])
    return (tmp / GRAPH.rpartition("/")[2]).read_bytes(), patch


def build_tree(psg: Path | None = None, page: Path | None = None) -> str:
    """Fetch and write the tree. `psg` and `page`: files that are here already."""
    import repoe_items_capture
    csvs = repoe_items_capture.export()
    with tempfile.TemporaryDirectory() as tmp:
        data, patch = (psg.read_bytes(), "file") if psg else client_graph(Path(tmp))
    lines = words(page.read_text(encoding="utf-8", errors="replace") if page else fetch(PAGE))
    tables = {t: read(csvs, t) for t in ("PassiveSkills", "Stats", "BrequelTreePassiveUnlocks", "BrequelPassiveSubTrees")}
    found = nodes(tables, graph(data)[1], texts(lines))
    file = datasets.DATA / TREE
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("".join(json.dumps(n, ensure_ascii=False) + "\n" for n in found), encoding="utf-8", newline="\n")
    datasets.stamp(file.parent, [datasets.pin("dat-export")])
    return f"built   wombgift_tree: {len(found)} nodes, links from client {patch}"
