#!/usr/bin/env python3
"""Turn any PoB build file into a page that shows the whole build.

One self-contained HTML page, made for a phone: a list of builds, then for
each build every named loadout in the file with its gear by slot (each item's
full mods), skills with their linked supports, jewels, ascendancy, passive
tree and key stats. The owner (2026-12-22): the whole build has to be visible and
it should work from any PoB build an agent makes.

Nothing is retyped. PoB itself (tools/pob_headless.py) loads the file, switches
to each loadout and hands over its own item tooltips, socket groups, allocated
passives and numbers, so the page shows what PoB shows.

Usage:
  python tools/pob_headless.py setup            once per container
  python tools/build_view.py <build.xml> [more.xml ...] -o page.html
  python tools/build_view.py --gallery gallery.json -o page.html

--gallery adds what a PoB file can't hold: the loop in plain words, mapping
buttons, the main catch, a picture and colours, and which files belong to one
build. --help prints the format (GALLERY below); the live file is
workspace/build-gallery/gallery.json in the workspace. What PoB said about each file is kept in the private folder
(build-views/), so adding or changing one build reads only that one again.

Pictures of items and gems come from poe2db's image host (cdn.poe2db.tw), by
the art path in the pinned RePoE files, and are cached in vendor/item-art/.
Without network the page still builds and shows names only (--no-art skips it).

Every build needs a receipt (python tools/task.py finish build "<file>"). One that is only being talked about can be shown
with --unchecked "<why>", or "unchecked" in its gallery entry; its page then opens with "Not checked".

Level: a loadout title with "(lvl 25)" or "level 25" is measured at that level,
any other at the level saved in the file. Standard library only.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import obtainable  # noqa: E402
import paths  # noqa: E402
import receipt  # noqa: E402
from pob_headless import Pob  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "tools" / "build_view.html"
GEMS = ROOT / "data" / "skill-gems-1_0"
ART = ROOT / "vendor" / "item-art"  # git-ignored cache
ASKS = (ROOT / "tools" / "pob_headless.py", ROOT / "tools" / "pob" / "server.lua", ROOT / "vendor" / "pob-poe2.lock")  # what a kept answer depends on
ART_HOST = "https://cdn.poe2db.tw/image/"

GALLERY = """
{"title": "{count} builds, in full", "intro": "...", "note": "...", "builds": [{
  "id": "storm-bell",              used in the link: letters, digits, hyphens
  "name": "Storm Bell", "cls": "Monk, Invoker", "sub": "one line",
  "art": "bell", "c": "#4a3f9f", "d": "#322a75", "ac": "#b9c8ff",
  "loop": ["step", "step"], "buttons": "One attack, plus Blink", "catch": "...",
  "files": [{"path": "Storm Bell Invoker - dev.xml",   relative to gallery.json
             "label": "",                    put before the loadout name
             "loadouts": ["..."],            optional: only these, in this order
             "names": {"loadout": "shorter name"},
             "facts": {"loadout": {"Blink every": "0.73 s"}},   "*" means every loadout in the file
             "own": {"loadout": {"loop": [], "buttons": "", "catch": ""}}}],   where one loadout plays differently
  "main": "loadout or label"       the version shown first and on the chart
  "boss": 57200000                 for the chart, when a real fight averages less than PoB's Full DPS; or words
                                   ("being rechecked") when no number can be trusted yet
  "unchecked": "why"               only for a build shown without a receipt; the page says so
  "yours": true                    the owner picked it or plays it
  "making": "Midgame is next"      still being made, and how far it is; without it a build with no version from level 90 up counts as being made
  "low": [6900000, "only one bolt hits"]   the first version's damage when what nobody has tested is false, and what that is
  "leans": {"custom-modifier:140-more-damage": {"kind": "open", "about": "What has to be true.", "without": 6900000}}
                                   a line of the final check in a player's words, by its id up to the @ (tools/build_data.py LEANS)
  "dropped": "why"                 withdrawn or rejected; listed apart
  "fault": "why"                   a fault found after the receipt passed; shown on every version until you remove it
}]}
Everything but id, name and files is optional. {count} in the page's own texts becomes the number of builds."""

SLOTS = ["Weapon 1", "Weapon 2", "Weapon 1 Swap", "Weapon 2 Swap", "Weapon 1 Set 3", "Weapon 2 Set 3",
         "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Ring 3", "Belt",
         "Flask 1", "Flask 2"]
PLAIN_TYPES = {"Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring", "Belt", "Jewel", "Flask", "Charm"}
CLASS_COLOURS = {  # band, darker band, accent, when no gallery entry sets them
    "Warrior": ("#8c3a1c", "#5f2610", "#ffc09a"), "Marauder": ("#8c3a1c", "#5f2610", "#ffc09a"),
    "Ranger": ("#3f6a2a", "#2a491b", "#c9eba0"), "Huntress": ("#3f6a2a", "#2a491b", "#c9eba0"),
    "Witch": ("#5a3a78", "#3e2656", "#dcc0ff"), "Sorceress": ("#2f55a0", "#1f3a72", "#bcd4ff"),
    "Monk": ("#1f6670", "#13474f", "#a4e6ee"), "Mercenary": ("#7a4a1c", "#543211", "#ffd29a"),
}


def stat_text(s: str) -> str:
    return re.sub(r"\^(x[0-9A-Fa-f]{6}|\d)", "", s).strip()


def line_kind(raw: str) -> str:
    """What a tooltip line is, from PoB's colour for it."""
    m = re.match(r"\^(x[0-9A-Fa-f]{6}|\d)", raw)
    c = (m.group(1) if m else "").upper()
    return {"X7F7F7F": "p", "XB8DAF1": "e", "XDD0022": "x", "XF05050": "u", "X8888FF": "m",
            "XAF6025": "f", "8": "p"}.get(c, "m")


def item_view(i: dict, bonded: bool) -> dict:
    raw = [r for r in i["lines"]]
    # the name lines are the first block
    cut = raw.index("") if "" in raw else 0
    out, unsupported = [], False
    for r in raw[cut + 1:]:
        if r == "":
            if out and out[-1] != "":
                out.append("")
            continue
        text, kind = stat_text(r), line_kind(r)
        if "(Not supported in PoB yet)" in text:
            text, kind, unsupported = text.replace("(Not supported in PoB yet)", "").strip(), "u", True
        if text.startswith("Bonded:") and not bonded:
            kind = "b"
        if text.startswith("Sockets:") and i.get("runes"):
            names = [r for r in i["runes"] if r and r != "None"]
            if names:
                out.append(["p", "Socketed: " + ", ".join(names)])
                continue
        if not out and text in PLAIN_TYPES:  # the slot already says it
            continue
        out.append([kind, text])
    while out and out[-1] == "":
        out.pop()
    title = i.get("title") or i["name"]
    return {"n": title, "b": i["base"] if i.get("title") else "", "r": i["rarity"].lower(), "t": i.get("type"),
            "l": out, **({"u": 1} if unsupported else {})}


def gem_catalogue() -> dict[str, dict]:
    return {n: r for r in db.rows(GEMS / "gems.csv") for n in {r["name"], r["name_1_0"]} if n}


def support_lines(row: dict) -> list[str]:
    """What a support does, as the gem states it at the level it is used (supports have one level)."""
    text = (GEMS / row["file"]).read_text(encoding="utf-8")
    m = re.search(r"^## Level 1\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    out = []
    for line in (m.group(1) if m else "").splitlines():
        if line.startswith("- ") and not line.startswith("- Undescribed"):
            # PoB marks the scaling in "Deal / 30% more / damage" with slashes
            out.append(re.sub(r"^Supported Skills ", "", re.sub(r"\s+/\s+|\s{2,}", " ", line[2:]).strip()))
    return [s[:1].upper() + s[1:] for s in out]


def skill_numbers(casts: list[dict], group: int, gems: list[str]) -> list[list]:
    """What one use of each skill in a socket group does: [[skill, {number}]], in the page's short keys. PoB answers with a basic
    attack for a skill of the weapon set that isn't in use, so only the group's own skills and what they trigger count."""
    out: dict[str, dict] = {}
    for c in casts:
        d = c["detail"] or {}
        if c["group"] != group or not (c["name"] in gems or (c["name"] and c["triggered"] and d.get("hit"))):
            continue
        n = {}
        held = bool(d.get("spirit"))  # a buff that stays on: PoB still gives it a time and a cost nobody pays
        used = not held and (c["spell"] or c["attack"] or c["cooldown"] or c["mana"])
        wait, use = c["cooldown"], c["cast"] or c["use_time"]
        if wait > 0.14:  # shorter is the game's own pause between triggers
            n["cd"] = wait
        if used and not c["triggered"] and use and abs(use - wait) > 0.01:
            n["channel" if d.get("channel") else "attack" if c["attack"] else "cast"] = use
        if c["triggered"]:
            n["trig"] = 1
        if d.get("hit"):
            n["hit"] = d["hit"]
            if d.get("crit"):
                n["crit"], n["multi"] = d["crit"], d.get("crit_multi", 0)
            by = {k: v for k, v in (c["damage"] or {}).items() if v}
            n["types"] = [[k, round(100 * v / sum(by.values()))] for k, v in sorted(by.items(), key=lambda x: -x[1])]
        if used and not c["triggered"]:
            n["cost"] = [[p["resource"], round(p["cost"])] for p in c["prices"] or []]
            if not c["mana"] and c["mana_ps"]:
                n["cost"].append(["Mana a second", round(c["mana_ps"])])
        n.update({k: d[k] for k in ("dot", "radius", "duration", "reload", "spirit", "minion", "minion_speed", "minion_life") if d.get(k)})
        if d.get("repeats", 1) > 1:
            n["repeats"] = d["repeats"] - 1
        if c["projectiles"] > 1:
            n["proj"] = c["projectiles"]
        n = {k: round(v, 2) if isinstance(v, float) else v for k, v in n.items() if v}
        # a skill can be listed twice, as the buff it reserves for and as what is pressed
        out[c["name"]] = {**out.get(c["name"], {}), **n}
    return [[k, v] for k, v in out.items() if v]


def unknown(gem: dict) -> bool:
    """PoB found no gem of this name (renamed or removed), so it does nothing there."""
    return gem.get("color") is None and not gem.get("description") and not gem.get("id")


class Page:
    def __init__(self, art: "Art | None"):
        self.items: list[dict] = []
        self.nodes: list[dict] = []
        self.gems: dict[str, dict] = {}
        self.trees: dict[str, dict] = {}
        self.said: list[list[str]] = []
        self.on_tree: dict[str, set[int]] = {}
        self.images: dict[str, str] = {}
        self._ids: dict[str, int] = {}
        self.catalogue = gem_catalogue()
        self.art = art

    def intern(self, store: list, value: dict) -> int:
        key = json.dumps(value, sort_keys=True)
        if key not in self._ids:
            self._ids[key] = len(store)
            store.append(value)
        return self._ids[key]

    def image(self, *names: str) -> str:
        """Embed art for the first name that has any; returns the name it is stored under."""
        for n in names if self.art else ():
            if n in self.images:
                return n
            data = self.art.get(n)
            if data:
                self.images[n] = "data:image/webp;base64," + base64.b64encode(data).decode()
                return n
        return ""

    def gem(self, g: dict) -> None:
        if g["name"] in self.gems:
            return
        row = self.catalogue.get(g["name"])
        lines = support_lines(row) if row and g["support"] else []
        self.gems[g["name"]] = {"c": g.get("color") or 0, "d": g.get("description") or "", "l": lines}
        self.image(g["name"])

    def add_tree(self, version: str, t: dict) -> None:
        # quest rewards and other hidden nodes have a position but no path: not part of the drawn tree
        linked = {o for n in t["nodes"] for o in n.get("links") or []} | {n["id"] for n in t["nodes"] if n.get("links")}
        nodes = [n for n in t["nodes"] if n["id"] in linked]
        idx = {n["id"]: k for k, n in enumerate(nodes)}
        edges = {tuple(sorted((idx[n["id"]], idx[o]))) for n in nodes for o in (n.get("links") or []) if o in idx}
        size = {"Notable": 1, "Keystone": 2, "Socket": 3, "ClassStart": 4}
        self.on_tree[version] = set(idx)
        self.trees[version] = {
            "n": [v for n in nodes for v in (n["id"], round(n["x"] / 10), round(n["y"] / 10), size.get(n["type"], 0))],
            "e": [v for e in sorted(edges) for v in e]}

    def loadout(self, base: dict, view: dict, name: str, facts: dict) -> dict:
        bonded = any("benefits of Bonded modifiers" in s for n in view["nodes"] for s in n.get("stats") or [])
        rank = {s: k for k, s in enumerate(SLOTS)}
        gear, jewels = {}, {}
        for i in view["items"]:
            # a rare's name is random and can match anything: only uniques have art of their own
            pic = self.image(*([i["title"]] if i["rarity"] in ("UNIQUE", "RELIC") and i.get("title") else []), i["base"])
            k = self.intern(self.items, {**item_view(i, bonded), "i": pic})
            if i.get("node"):
                jewels.setdefault(k, []).append(i["node"])
            else:
                gear[i["slot"]] = k
        gear = {s: gear[s] for s in sorted(gear, key=lambda s: (rank.get(s, 99), s))}
        groups = []
        spoken = {g["index"]: {x["name"]: x for x in g["gems"]} for g in view["said"]}
        for at, g in enumerate(view["groups"], 1):
            gems = [x for x in g["gems"] if x.get("name")]
            if not gems or (g.get("source") == "Default Attack" and not g["full_dps"]):
                continue
            for x in gems:
                self.gem(x)
            src = re.sub(r"^Item:\d+:", "", g["source"]) if g.get("source") else ""
            now = {}  # each skill gem's level with everything that raises it, and its own text there
            for x in gems:
                said = spoken.get(at, {}).get(x["name"])
                if said and not said["support"]:
                    lines = list(dict.fromkeys(s.replace("\n", " ") for s in said["lines"]))
                    now[x["name"]] = [said["level"], self.intern(self.said, lines)]
            numbers = skill_numbers(view["casts"], at, [x["name"] for x in gems if not x["support"]])
            groups.append({
                **({"now": now} if now else {}), **({"num": numbers} if numbers else {}),
                "g": [[x["name"], x["level"], x["quality"], 1 if x["support"] or (k and unknown(x)) else 0,
                       0 if x["enabled"] else 1, 1 if unknown(x) else 0] for k, x in enumerate(gems)],
                **({"f": 1} if g["full_dps"] else {}), **({"m": 1} if g.get("main") else {}),
                **({"off": 1} if not g["enabled"] else {}), **({"l": stat_text(g["label"])} if g.get("label") else {}),
                **({"s": "the passive tree" if src.startswith("Tree:") else "kills" if src == "Explode" else src}
                   if src else {})})
        passives, alloc, attrs, every = [], [], {}, []
        for n in view["nodes"]:
            alloc.append(n["id"])
            if n["type"] in ("ClassStart", "AscendClassStart"):
                continue
            stats = [stat_text(s) for s in n.get("stats") or []]
            asc = n.get("ascendancy")
            every.append([n["id"], self.intern(self.nodes, {"n": n["name"], "k": "", "l": stats}), n.get("weapon_set") or 0, 1 if n.get("granted") else 0])
            if n.get("attribute"):
                for s in stats:
                    m = re.match(r"\+(\d+) to (Strength|Dexterity|Intelligence)$", s)
                    if m:
                        attrs[m.group(2)] = attrs.get(m.group(2), 0) + 1
            if not asc and n["type"] not in ("Notable", "Keystone"):
                continue
            kind = "a" if asc and n["type"] != "Normal" else "s" if asc else "k" if n["type"] == "Keystone" else "n"
            k = self.intern(self.nodes, {"n": n["name"], "k": kind, "l": stats})
            passives.append([k, n["id"], n.get("weapon_set") or 0, 1 if n.get("granted") else 0])
        passives.sort(key=lambda p: ("akns".index(self.nodes[p[0]]["k"]), self.nodes[p[0]]["n"]))
        stats = {k: round(base[k], 2) for k in (
            "dps", "ehp", "life", "es", "mana", "spirit", "spirit_unreserved", "fire_res", "cold_res", "lightning_res",
            "chaos_res", "crit", "mana_regen", "mana_cost_ps", "str", "dex", "int")}
        stats["move"] = round((base["move"] - 1) * 100)
        stats["rarity"] = round(base["rarity"])
        main_points = sum(1 for n in view["nodes"] if not n.get("ascendancy") and not n.get("granted")
                          and n["type"] != "ClassStart" and n["id"] in self.on_tree[view["tree_version"]])
        c = view["context"]
        return {"name": name, "cls": c["class"], "asc": "" if c["ascendancy"] == "None" else c["ascendancy"],
                "lvl": c["level"], "st": stats, "gear": gear,
                "jewels": [[k, v] for k, v in jewels.items()], "groups": groups,
                "src": sorted(([s["name"], round(s["dps"] * (s.get("count") or 1)), s.get("count") or 1, s.get("source") or ""]
                               for s in view.get("sources") or []), key=lambda s: -s[1]),
                "pas": passives, "alloc": sorted(alloc), "every": sorted(every),
                "granted": sorted(n["id"] for n in view["nodes"] if n.get("granted")), "pts": main_points, "attrs": attrs,
                "tree": view["tree_version"], "custom": view.get("custom") or [], "facts": facts}

    def add(self, entry: dict, raw: list[tuple]) -> list[dict]:
        """The page's version of what read_file() got from PoB."""
        out, facts = [], entry.get("facts") or {}
        for title, base, view, tree in raw:
            if tree and view["tree_version"] not in self.trees:
                self.add_tree(view["tree_version"], tree)
            shown = ((entry.get("names") or {}).get(title) or re.sub(r"\s*\{[\w,]+\}\s*$", "", title)
                     or Path(entry["path"]).stem)
            label = entry.get("label") or ""
            name = f"{label}: {shown}" if label and len(raw) > 1 else label or shown
            out.append({"title": title, **self.loadout(base, view, name, facts.get(title, facts.get("*", {}))),
                        **{k: v for k, v in (entry.get("own") or {}).get(title, {}).items()
                           if k in ("loop", "buttons", "catch")}})
        return out


def read_file(entry: dict, folder: Path) -> list[tuple]:
    """Every loadout of one file: (title, numbers, view, tree when new). PoB is asked again only when the file, PoB or
    the way it is asked changed, so adding one build to a gallery takes one build's time."""
    path = Path(entry["path"])
    path = path if path.is_absolute() else folder / path
    h = hashlib.sha256(json.dumps(entry.get("loadouts") or []).encode())
    for f in (path, *ASKS):
        h.update(hashlib.sha256(f.read_bytes()).digest())
    kept = paths.private("build-views") / f"{slug(path.stem)}-{hashlib.sha256(str(entry.get('loadouts') or '').encode()).hexdigest()[:6]}.json.gz"
    try:
        saved = json.loads(gzip.decompress(kept.read_bytes()))
        if saved["key"] == h.hexdigest():
            return [tuple(x) for x in saved["raw"]]
    except (OSError, ValueError, KeyError, EOFError):
        pass  # none yet, or a half-written one: ask PoB
    raw = ask_pob(entry, path)
    try:
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_bytes(gzip.compress(json.dumps({"key": h.hexdigest(), "raw": raw}).encode(), 6))
    except OSError as e:
        print(f"note: {path.name} will be read again next time: {e}", file=sys.stderr)
    return raw


def ask_pob(entry: dict, path: Path) -> list[tuple]:
    """read_file() from PoB itself, in its own process."""
    out, seen = [], set()
    with Pob() as pob:
        first = pob.load(path)
        names = pob.loadouts()
        wanted = entry.get("loadouts") or names
        if set(wanted) - set(names):
            sys.exit(f"{path.name} has no loadout {sorted(set(wanted) - set(names))}; it has {names}")
        for title in wanted or [""]:
            base = pob.loadout(title)["base"] if title else first["base"]
            view = pob.view()
            view["said"], view["casts"] = pob.gem_text()["groups"], pob.costs()
            tree = None if view["tree_version"] in seen else pob.tree()
            seen.add(view["tree_version"])
            out.append((title, base, view, tree))
    return out


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower().replace("'", "")).strip("-")


class Art:
    """Item and gem pictures by name, downloaded once into vendor/item-art/."""

    def __init__(self):
        ART.mkdir(parents=True, exist_ok=True)
        lock = json.loads((ROOT / "vendor" / "repoe-poe2.lock").read_text(encoding="utf-8"))
        src = next(x for x in lock["sources"] if x["name"] == "repoe-poe2")
        raw = src["repo"].replace("https://github.com/", "https://raw.githubusercontent.com/") + "/" + src["commit"]
        index = ART / f"paths-{src['commit'][:12]}.json"
        self.failed: set[str] = set()
        if not index.exists():
            paths: dict[str, str] = {}
            for name in ("base_items", "uniques"):
                data = self._fetch(f"{raw}/data/{name}.json")
                if data is None:
                    self.paths = {}
                    return
                for v in json.loads(data).values():
                    art = (v.get("visual_identity") or {}).get("dds_file")
                    # a name can repeat across retired copies: the released one wins
                    if art and v.get("name") and (v["name"] not in paths or v.get("release_state") == "released"):
                        paths[v["name"]] = art.rsplit(".", 1)[0]
            index.write_text(json.dumps(paths), encoding="utf-8")
        self.paths = json.loads(index.read_text(encoding="utf-8"))

    @staticmethod
    def _fetch(url: str) -> bytes | None:
        r = subprocess.run(["curl", "-sSfL", "--max-time", "60", url], capture_output=True)
        return r.stdout if r.returncode == 0 else None

    def get(self, name: str) -> bytes | None:
        path = self.paths.get(name)
        if not path or name in self.failed:
            self.failed.add(name)
            return None
        f = ART / (slug(path) + ".webp")
        if not f.exists():
            data = self._fetch(ART_HOST + path + ".webp")
            if not data or data[8:12] != b"WEBP":
                self.failed.add(name)
                return None
            f.write_bytes(data)
        return f.read_bytes()


def one_build(b: dict, versions: list[dict]) -> dict:
    """A gallery entry with everything its page shows; "main" becomes the number of the version shown first."""
    main = b.get("main")
    first = next((k for k, v in enumerate(versions) if main in (v["title"], v["name"])), None)
    if main and first is None:
        sys.exit(f"{b['id']}: no version called {main!r}; it has {[v['name'] for v in versions]}")
    if first is None:  # the strongest one
        first = max(range(len(versions)), key=lambda k: versions[k]["st"]["dps"])
    v = versions[first]
    c, d, ac = CLASS_COLOURS.get(v["cls"], ("#4d4653", "#353039", "#ddd3e4"))
    return {"cls": f"{v['cls']}, {v['asc']}" if v["asc"] else v["cls"], "c": c, "d": d, "ac": ac,
            **{k: x for k, x in b.items() if k != "files"}, "main": first, "v": versions}


def build_page(gallery: dict, folder: Path, art: bool = True) -> tuple[str, Page]:
    page = Page(Art() if art else None)
    jobs = [(b, f) for b in gallery["builds"] for f in b["files"]]
    with ThreadPoolExecutor(3) as pool:
        raw = list(pool.map(lambda j: read_file(j[1], folder), jobs))
    results = [page.add(entry, r) for (_, entry), r in zip(jobs, raw)]
    builds = []
    for b in gallery["builds"]:
        versions = [v for (owner, _), vs in zip(jobs, results) if owner is b for v in vs]
        builds.append(one_build(b, versions))

    def words(key: str) -> str:
        return gallery.get(key, "").replace("{count}", str(len(builds)))

    data = {"title": words("title") or (builds[0]["name"] if len(builds) == 1 else f"{len(builds)} builds"),
            "intro": words("intro"), "note": words("note"), "search": words("search"),
            "builds": builds, "items": page.items, "nodes": page.nodes, "gems": page.gems, "said": page.said, "trees": page.trees,
            "img": page.images}
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")  # noqa: E731
    search = data["search"] or ("Path of Exile 2 build viewer: gear with every mod, skills with their linked supports, "
                                "jewels, ascendancy and passive tree for each version of a build.")
    html = (TEMPLATE.read_text(encoding="utf-8").replace("{{TITLE}}", esc(words("page_title") or data["title"]))
            .replace("{{SEARCH}}", esc(search)).replace("{{DATA}}", text))
    return html, page


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog="Gallery file: " + GALLERY,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*", help="PoB build XML files")
    ap.add_argument("--gallery", help="JSON file describing several builds")
    ap.add_argument("--no-art", action="store_true", help="leave out item and gem pictures")
    ap.add_argument("--unchecked", metavar="WHY", help="show the build without a receipt; the page says it is not checked")
    ap.add_argument("-o", "--out", required=True, type=Path)
    a = ap.parse_args()
    if bool(a.files) == bool(a.gallery):
        ap.error("give build files or --gallery, not both")
    if a.gallery:
        gallery, folder = json.loads(Path(a.gallery).read_text(encoding="utf-8")), Path(a.gallery).resolve().parent
    else:
        folder = Path.cwd()
        gallery = {"builds": [{"id": slug(re.sub(r" - dev$", "", Path(f).stem)), "name": re.sub(r" - dev$", "", Path(f).stem),
                               "files": [{"path": str(Path(f).resolve())}]} for f in a.files]}
    need = []
    for entry in gallery["builds"]:
        files = [folder / file["path"] for file in entry["files"]]
        for path in files:
            obtainable.warn(path)
        bad = [path for path in files if receipt.problem(path)]
        why = a.unchecked or entry.get("unchecked")
        if bad and why:
            receipt.require(bad, why)
            entry["catch"] = f"Not checked: {why}. {entry.get('catch', '')}".strip()
        else:
            need += bad
    receipt.require(need)
    html, page = build_page(gallery, folder, not a.no_art)
    a.out.write_text(html, encoding="utf-8")
    print(f"{a.out}: {len(gallery['builds'])} build(s), {len(html) // 1024} KB, {len(page.items)} items, "
          f"{len(page.gems)} gems, {len(page.images)} pictures")
    if page.art and page.art.failed:
        print("no picture for:", ", ".join(sorted(page.art.failed)))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
