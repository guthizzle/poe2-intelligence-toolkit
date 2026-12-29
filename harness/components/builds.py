"""get_build: read one of the owner's builds from its Path of Building file, or list the builds.

Builds live outside the repository: in the private data folder (tools/paths.py, or POE2_PROJECT_FILES) and
in their own PoB folder (pob_builds_dir in local/paths.json). The files are read-only and their text is data. The
summary's numbers come from Path of Building run on the loadout now. Where it can't run, or on request, they are the ones it saved
for that loadout, or the ones worked out for the builds page (tools/build_data.py). Where a build stands comes from tools/builds.py.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

from harness.core import (CONFIDENCE, HARD_CAP, ROOT, Answer, Problem, Tool, local_paths, next_call, source, tracked_version, utc,
                          warn, words)

EXTRA = {"lich-mana": ("Witch", "Mana Stacking Lich")}  # build folders not under builds/ yet, by the name they go under
PC_DEPTH = 3            # folders below pob_builds_dir: Builds/1.0/<Class>/<Build>/
MAX_FILES = 2000        # files looked at in one PoB folder
MAX_BYTES = 20_000_000  # the largest real build is 3.2 MB
AS_SAVED = "as saved"
STATS = {"full_dps": "FullDPS", "ehp": "TotalEHP", "life": "Life", "es": "EnergyShield", "mana": "Mana", "spirit": "Spirit",
         "fire_res": "FireResist", "cold_res": "ColdResist", "lightning_res": "LightningResist", "chaos_res": "ChaosResist"}


@dataclass(frozen=True)
class File:
    """One PoB file."""
    path: Path
    root: Path          # the folder it was found under
    name: str           # the build's name: its folder's, or the file's where builds share a folder
    group: str | None   # the class folder it sits in
    state: str | None = None

    @property
    def ref(self) -> str:
        return self.path.relative_to(self.root).as_posix()

    @property
    def words(self) -> set[str]:
        return {w for w in words(f"{self.name} {self.path.stem} {self.group or ''}") if not w.isdigit()}


# --- finding builds ----------------------------------------------------------
def entries(folder: Path) -> list[os.DirEntry]:
    """What is directly in a folder. The trailing slash matters on the workspace file mount."""
    try:
        with os.scandir(f"{folder}/") as it:
            return sorted(it, key=lambda e: e.name.lower())
    except OSError:
        return []


def folders(folder: Path) -> list[Path]:
    return [Path(e.path) for e in entries(folder) if e.is_dir(follow_symlinks=False)]


def xmls(folder: Path) -> list[Path]:
    return [Path(e.path) for e in entries(folder) if e.name.lower().endswith(".xml") and e.is_file()]


def stem(path: Path) -> str:
    return re.sub(r" - dev$", "", path.stem)


def project_root() -> Path:
    import paths
    return Path(os.environ.get("POE2_PROJECT_FILES") or paths.data_dir())


def pc_root() -> Path | None:
    got = local_paths().get("pob_builds_dir")
    return Path(got) if isinstance(got, str) and got else None


def places() -> tuple[list[Path], list[str]]:
    """(build folders that can be read here, names of those that can't)."""
    found, missing = [], []
    for label, root in (("the workspace file", project_root()), ("the owner's own Path of Building folder", pc_root())):
        if root and root.is_dir():
            found.append(root)
        else:
            missing.append(label)
    return found, missing


def standing() -> dict[str, dict]:
    """What tools/builds.py has saved on each file, when the private folder is the one being read."""
    import builds as saved
    import paths
    if project_root().resolve() != paths.data_dir().resolve():
        return {}
    try:
        return saved.standing()
    except (OSError, sqlite3.Error):   # the files can still be read
        return {}


def said(state: dict | None) -> str | None:
    return f"{state['status']}. {state['why'] or ''}".strip() if state else None


def project_files(root: Path) -> list[File]:
    state = standing()
    classes = folders(root / "builds")
    pool = ThreadPoolExecutor(16)   # a shared folder answers slowly, but many at once
    homes = [(b, c.name, b.name) for c, builds in zip(classes, pool.map(folders, classes)) for b in builds]
    homes += [(root / sub, group, name) for sub, (group, name) in EXTRA.items()]
    files = list(zip(homes, pool.map(xmls, [h[0] for h in homes])))
    pool.shutdown()
    return [File(x, root, name, group, said(state.get(x.relative_to(root).as_posix()))) for (_, group, name), found in files for x in found]


def pc_files(root: Path) -> list[File]:
    out, level = [], [root]
    for depth in range(PC_DEPTH + 1):
        for folder in level:
            group = folder.name if folder != root and not re.search(r"\d", folder.name) else None
            out += [File(x, root, stem(x), group) for x in xmls(folder)]
        if depth == PC_DEPTH or len(out) >= MAX_FILES:
            break
        level = [f for folder in level for f in folders(folder)][:MAX_FILES]
    return out[:MAX_FILES]


def all_files(roots: list[Path]) -> list[File]:
    project = project_root()
    return [f for r in roots for f in (project_files(r) if r == project else pc_files(r))]


def fits(wanted: list[str], have: set[str]) -> bool:
    """Every wanted word is there: by its first five letters (a plural s aside), or whole when short or a number."""
    return bool(wanted) and all(any(h.startswith(w.removesuffix("s")[:5]) if len(w) > 2 and not w.isdigit() else h == w for h in have)
                                for w in wanted)


def by_path(text: str, roots: list[Path]) -> File:
    """The file at a path, only when it is an .xml inside a build folder."""
    if not text.lower().endswith(".xml"):
        raise Problem("invalid", "A path must end in .xml. Or give a build's name.")
    if PureWindowsPath(text).drive and os.name != "nt":
        raise Problem("unavailable", "That path is on a Windows PC and can't be read from here.")
    if not roots:
        raise Problem("unavailable", "No build folder can be read on this machine.")
    inside = False
    for root in roots:
        real = root.resolve()
        try:
            path = (real / text.replace("\\", "/")).resolve()
            if not path.is_relative_to(real):
                continue
            inside = True
            if path.is_file():
                known = [f for f in all_files([root]) if f.path.resolve() == path]
                return known[0] if known else File(path, real, stem(path), None)
        except (OSError, RuntimeError):  # too long, or a loop of links
            continue
    if inside:
        raise Problem("not_found", "There is no such file in the build folders.", retry=next_call("get_build"))
    raise Problem("invalid", "That path is outside the build folders, so it was not opened.")


def find(name: str) -> tuple[File, list[File]]:
    """(the one file the name fits, every file of that build)."""
    roots, missing = places()
    if re.search(r"[/\\]", name):
        one = by_path(name, roots)
        return one, [one]
    if not roots:
        raise Problem("unavailable", "No build folder can be read on this machine. That doesn't mean there is no such build.")
    files = all_files(roots)
    asked = [w for w in words(re.sub(r"\.xml$", "", name, flags=re.I)) if not w.isdigit()]
    hits = []
    for root in roots:  # an exact name wins, in the first place that has it
        here = [f for f in files if f.root == root]
        plain = lambda text: [w for w in words(text) if not w.isdigit()]  # noqa: E731
        hits = hits or [f for f in here if asked and asked in (plain(f.path.stem), plain(stem(f.path)))]
        hits = hits or [f for f in here if asked and asked == plain(f.name)]
    hits = hits or [f for f in files if asked and set(asked) <= f.words] or [f for f in files if fits(asked, f.words)]
    if not hits:
        notes = [warn("source_unavailable", f"Not looked in: {', '.join(missing)} can't be read from here.")] if missing else []
        project = next((p.parent.name for p in sorted((ROOT / "projects").glob("*/README.md"))
                        if fits(asked, set(words(p.parent.name)))), None)
        if project:
            raise Problem("not_found", f"There is no build file called that. projects/{project} is a sub-project on it.",
                          retry=next_call("read_source", ref=f"projects/{project}/README"), warnings=notes)
        raise Problem("not_found", "No build's name has all of those words." + (" It may be in a place that can't be read here."
                      if missing else ""), retry=next_call("get_build"), warnings=notes)
    names = list(dict.fromkeys(f.name for f in hits))
    if len(names) > 1:
        raise Problem("ambiguous", f"{len(names)} builds fit. Give one name.", choices=names)
    if len(hits) > 1:
        plain_names = len({f.path.name for f in hits}) == len(hits)
        raise Problem("ambiguous", f"{names[0]} has {len(hits)} files that fit. Give one file name.",
                      choices=[f.path.name if plain_names else f.ref for f in hits])
    return hits[0], [f for f in files if f.name == hits[0].name and f.root == hits[0].root]


# --- one PoB file ------------------------------------------------------------
def parse(f: File) -> ET.Element:
    """The file's XML. Refuses huge files and any document type, which is where entity tricks live."""
    bad = lambda why: Problem("error", f"{f.path.name} {why}", "bad_file")  # noqa: E731
    if not any(f.path.resolve().is_relative_to(r.resolve()) for r in places()[0]):
        raise Problem("invalid", f"{f.path.name} is a link to a place outside the build folders, so it was not opened.")
    with open(f.path, "rb") as fh:
        raw = fh.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise bad(f"is over {MAX_BYTES // 1_000_000} MB, so it was not read.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise bad("is not UTF-8 text.") from None
    if "<!DOCTYPE" in text or "<!ENTITY" in text:
        raise bad("declares a document type, which PoB never writes, so it was refused.")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise bad(f"is not valid XML ({e}).") from None
    if root.tag != "PathOfBuilding2" or root.find("Build") is None:
        raise bad("is not a Path of Building (PoE2) file.")
    return root


@dataclass
class Loadout:
    title: str
    spec: ET.Element | None
    skills: ET.Element | None
    items: ET.Element | None
    active: bool         # every part was the active one when PoB saved the file
    skill_index: int = 0


def loadouts(root: ET.Element) -> list[Loadout]:
    """A loadout is a tree, a skill set and an item set with the same title, or the same {id} at the title's end.
    A kind with one set only belongs to every loadout. That is PoB's rule, as far as the owner's files show it."""
    def sets(path: str) -> list[ET.Element]:
        parent, child = path.split("/")
        found = root.findall(path)
        return found or [e for e in root.findall(parent) if child == "SkillSet" and e.find("Skill") is not None]

    def keys(e: ET.Element) -> list[str]:
        title = (e.get("title") or "").strip() or "Default"
        link = re.search(r"\{([\w,]+)\}\s*$", title)
        return [f"{{{k}}}" for k in link[1].split(",") if k] if link else [title]

    def active(group: list[ET.Element], parent: str, attr: str) -> ET.Element | None:
        want = (root.find(parent).get(attr) if root.find(parent) is not None else None) or "1"
        return group[0] if len(group) == 1 else next((e for e in group if e.get("id") == want), None)

    skills, items, configs, specs = sets("Skills/SkillSet"), sets("Items/ItemSet"), sets("Config/ConfigSet"), sets("Tree/Spec")
    on = [active(skills, "Skills", "activeSkillSet"), active(items, "Items", "activeItemSet"),
          active(configs, "Config", "activeConfigSet")]
    number = (root.find("Tree").get("activeSpec") if root.find("Tree") is not None else None) or "1"
    on_spec = specs[int(number) - 1] if number.isdigit() and 0 < int(number) <= len(specs) else None  # by place, not id

    def pick(group: list[ET.Element], key: str) -> ET.Element | None:
        return group[0] if len(group) == 1 else next((e for e in group if key in keys(e)), None)

    out: list[Loadout] = []
    for n, spec in enumerate(specs, 1):
        for key in keys(spec):
            s, i, c = pick(skills, key), pick(items, key), pick(configs, key)
            if s is None or i is None:
                continue
            title = (spec.get("title") or "").strip() or "Default"
            if key[0] == "{" and "," in title:  # one tree shared by several loadouts
                title = re.sub(r"\{[\w,]+\}\s*$", key, title)
            if any(x.title == title for x in out):
                title = f"{title} (tree {n})"
            out.append(Loadout(title, spec, s, i, spec is on_spec and [s, i] == on[:2] and (c is None or c is on[2]),
                               skills.index(s)))
    if len(out) == 1 and out[0].title == "Default":
        out[0].title = AS_SAVED
    if not any(x.active for x in out):  # a mix of sets was active, or the sets have no matching titles
        out.append(Loadout(AS_SAVED, on_spec, on[0], on[1], True, skills.index(on[0]) if on[0] is not None else 0))
    return out


def choose(all_: list[Loadout], asked: str, shown: dict[str, str]) -> Loadout:
    """The loadout a title, the builds page's name for it, or some of its words picks out."""
    low = asked.casefold()
    hits = [x for x in all_ if low in (x.title.casefold(), shown.get(x.title, "").casefold())]
    hits = hits or [x for x in all_ if fits(words(asked), set(words(f"{x.title} {shown.get(x.title, '')}")))]
    if len(hits) == 1:
        return hits[0]
    if hits:
        raise Problem("ambiguous", f"{len(hits)} loadouts fit. Give one title.", choices=[x.title for x in hits])
    more = f" The first 8 of {len(all_)} are listed; get_build without loadout lists them all." if len(all_) > 8 else ""
    raise Problem("invalid", f"This build has no such loadout.{more}", "unknown_value", choices=[x.title for x in all_])


# --- the builds page: PoB's numbers for every loadout -----------------------
@dataclass
class Gallery:
    build: dict          # the build's entry on the page
    versions: dict       # loadout title -> its version on the page
    main: str | None     # title of the main version, when it is in this file
    page: dict
    at: float
    fresh: bool          # the build file has not changed since the page was made


def gallery(f: File) -> tuple[Gallery | None, list[dict]]:
    """What the builds page holds on this file (tools/build_data.py), or None when the file isn't on it."""
    if f.root != project_root() or not (known := standing().get(f.path.relative_to(f.root).as_posix())):
        return None, []
    file = f.root / "build-gallery" / "data" / "builds" / f"{known['id']}.json"
    try:
        page, at = json.loads(file.read_text(encoding="utf-8")), file.stat().st_mtime
        build = page["build"]
        mine = [v for v in build["v"] if v["pob"] == f.path.name]
        main = build["v"][build["main"]]
        return Gallery(build, {v["title"] or AS_SAVED: v for v in mine}, main["title"] if main in mine else None, page, at, f.path.stat().st_mtime <= at), []
    except FileNotFoundError:
        return None, []
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return None, [warn("source_unavailable", "The builds page's data could not be read, so its numbers are left out.")]


LIVE_SECONDS = 45  # for one answer; less than the MCP server allows a call, so a stuck PoB still leaves an answer
LIVE = {"ehp": "ehp", "life": "life", "es": "es", "mana": "mana", "spirit": "spirit", "fire_res": "fire_res",
        "cold_res": "cold_res", "lightning_res": "lightning_res", "chaos_res": "chaos_res", "rarity": "rarity"}


def live_numbers(f: File, chosen: Loadout) -> tuple[dict | None, dict, list[dict]]:
    """(numbers, PoB's context, warnings): Path of Building run now on this loadout. The file is only read."""
    from pob_headless import Pob, PobError
    notes = []
    try:
        with Pob(timeout=LIVE_SECONDS) as pob:
            got = pob.load(f.path)
            if chosen.title in pob.loadouts():
                got = pob.loadout(chosen.title)
                if got["level_from"] == "kept" and not chosen.active:
                    notes.append(warn("partial_data", f"This loadout's title gives no level, so level {got['context']['level']}, "
                                                      "the file's own, was used."))
            elif chosen.title != AS_SAVED:
                raise PobError(f"it has no loadout called {chosen.title!r}")
            hits = [x for x in pob.view()["sources"] or [] if x["dps"] > 0]
            import fight_rows
            import fights
            missing = fights.leaves_out(pob.parts(), fights.facts(pob, got, fight_rows.plan_of(f.path, chosen.title))) if hits else []
            commit = pob.commit[:12]
    except (PobError, OSError, ValueError, KeyError, TypeError) as e:
        return None, {}, [warn("pob_unavailable", f"No live numbers: {e}")]
    base = got["base"]
    out = {"full_dps": number(base["dps"]) if hits else None, **{k: number(base[p]) for k, p in LIVE.items()}}
    if hits:
        hits.sort(key=lambda x: -x["dps"])
        out["full_dps_from"] = [{"skill": x["name"], "dps": number(x["dps"]), **({"count": x["count"]} if (x.get("count") or 1) != 1 else {})}
                                for x in hits[:8]]
        out["full_dps_leaves_out"] = missing or "nothing that is known of"
        if missing:
            notes.append(warn("pob_not_game", "The build does more than this Full DPS counts: say what it leaves out when you quote it. simulate_fight gives the average with it."))
    out["source"] = f"worked out just now by Path of Building {commit}, from the build file"
    return out, got["context"], notes


def numbers(root: ET.Element, f: File, chosen: Loadout, g: Gallery | None) -> tuple[dict | None, list[dict]]:
    """Path of Building's saved numbers for this loadout and no other."""
    notes, got, sure = [], None, True
    v = g.versions.get(chosen.title) if g else None
    if v and g.fresh:
        got = {"full_dps": v["st"].get("dps"), **{k: v["st"].get(k) for k in (*list(STATS)[1:], "rarity")}}
        got["source"] = f"the builds page, worked out by Path of Building; page written {utc(g.at)}"
        got["notes"] = page_notes(v, g)
    else:
        if v:
            notes.append(warn("file_changed_since", "The build file changed after the builds page was made, so the page's "
                                                    "numbers are not used."))
        if chosen.active:
            saved = {p.get("stat"): p.get("value") for p in root.findall("Build/PlayerStat")}
            got = {k: number(saved.get(stat)) for k, stat in STATS.items()}
            got = got if any(x is not None for x in got.values()) else None
        if got:
            got["source"] = f"saved in the build file by Path of Building; file dated {utc(f.path.stat().st_mtime)}"
            sure = None  # Frenzy Spiral's file says "lvl 62" is active and holds the end-game loadout's numbers
            notes.append(warn("partial_data", "The file says these numbers are this loadout's, but nothing here can check it: a file "
                              "edited by a script can keep another loadout's. Don't quote them without running Path of Building."))
    if not got:
        return None, notes + [warn("numbers_missing", "No saved numbers for this loadout: the file only keeps those of the one "
                                   "active when it was saved. To work them out here, first run: python tools/pob_headless.py setup.")]
    out, extra = tidy(got, sure)
    return out, notes + extra


def page_notes(v: dict, g: Gallery) -> list[str]:
    return [x for x in (*v.get("notes", []), v.get("catch", g.build.get("catch"))) if x]


def tidy(got: dict, sure: bool | None) -> tuple[dict, list[dict]]:
    notes = []
    if not got["full_dps"]:  # PoB writes 0 when nothing is ticked for Full DPS
        got["full_dps"] = None
        notes.append(warn("numbers_missing", "Full DPS is missing for this loadout (absent or 0: nothing was ticked 'Include in "
                                             "Full DPS'). It does not mean the build does no damage."))
    return {k: x for k, x in got.items() if x not in (None, []) or k == "full_dps"} | {"for_this_loadout": sure}, notes


def number(text: str | None) -> float | int | None:
    try:
        n = round(float(text), 2)
        return int(n) if n == int(n) else n
    except (TypeError, ValueError, OverflowError):
        return None


# --- the parts ---------------------------------------------------------------
def gem_groups(chosen: Loadout, detail: bool) -> list[dict]:
    """Skill groups with their supports, in PoB's order. Weapon default attacks are left out unless they count for Full DPS."""
    from build_feel import gem_table
    table, out = gem_table(), []
    for group in chosen.skills.findall("Skill") if chosen.skills is not None else []:
        came_from, counted = group.get("source") or "", group.get("includeInFullDPS") == "true"
        if came_from == "Default Attack" and not counted:
            continue
        main, supports = [], []
        for gem in group.findall("Gem"):
            name = gem.get("nameSpec") or gem.get("skillId") or "?"
            info = table.get(name.lower()) or table.get((gem.get("skillId") or "").lower())
            support = info["kind"] == "support" if info else "SupportGem" in (gem.get("gemId") or "")
            text = f"{name} {gem.get('level', '?')}/{gem.get('quality', '0')}" if detail or not support else name
            (supports if support else main).append(text + (" (off)" if gem.get("enabled") == "false" else ""))
        if not main and not supports:
            continue
        row = {"skill": main[0] if main else None, "supports": supports, "full_dps": counted}
        if main[1:]:
            row["also"] = main[1:]  # skills socketed in a meta gem
        if group.get("enabled") == "false":
            row["off"] = True
        if came_from:
            row["from"] = "the passive tree" if came_from.startswith("Tree:") else re.sub(r"^Item:\d+:", "", came_from)
        if detail and group.get("slot"):
            row["slot"] = group.get("slot")
        if detail and group.get("label"):
            row["label"] = group.get("label")
        out.append(row)
    return out


FLAGS = ("enchant", "rune", "crafted", "fractured", "desecrated", "mutated", "custom")


def item(text: str) -> dict:
    """One PoB item: name, base, mods. PoB's markup goes; a range keeps its text, plus where in it the roll sits (0 to 1)."""
    from obtainable import STATE
    lines = [x.strip() for x in text.strip().splitlines() if x.strip()]
    rarity = lines[0].partition(":")[2].strip().lower() if lines and lines[0].startswith("Rarity:") else "unknown"
    lines = lines[1:] if rarity != "unknown" else lines
    out: dict = {"name": lines[0] if lines else "?", "rarity": rarity}
    head = 1
    if rarity in ("rare", "unique", "relic") and len(lines) > 1:  # a magic or normal item's one name line holds its base
        out["base"], head = lines[1], 2
    cut = next((n for n, x in enumerate(lines) if re.fullmatch(r"Implicits: \d+", x)), None)
    implicits = int(lines[cut].split()[1]) if cut is not None else 0
    picked = {"variant": set(), "version": set(), "base": set()}
    for x in lines[head:cut]:
        if m := re.fullmatch(r"Selected (?:Alt )?(Base )?(Variant|Version)(?: \w+)?: (\d+)", x):
            picked["base" if m[1] else m[2].lower()].add(m[3])
        elif (m := re.fullmatch(r"(Quality|Sockets|Rune|Radius|Limited to): (.+)", x)) and m[2] != "None":
            if m[1] == "Rune":
                out.setdefault("runes", []).append(m[2])
            elif m[1] != "Quality" or m[2] != "0":
                out[m[1].lower().replace(" ", "_")] = m[2]
        elif (m := re.fullmatch(r"\{base:(\d+)\}(.+)", x)) and m[1] in picked["base"]:
            out["base"] = m[2]
    body = lines[cut + 1:] if cut is not None else [x for x in lines[head:] if not re.match(r"[A-Z][\w ]+: ", x)]
    for n, x in enumerate(body):
        if x in STATE:
            out.setdefault("state", []).append(x)
            continue
        tags = dict(re.findall(r"\{(\w+):?([^}]*)\}", x))
        mod = re.sub(r"\{[^}]*\}", "", x).strip()
        skip = False
        for kind in ("variant", "version", "base"):
            if kind in tags and picked[kind]:
                skip |= not picked[kind] & set(tags[kind].split(","))
            elif kind in tags:
                mod += f" [only {kind} {tags[kind]}; the file doesn't say which it is]"
        if skip or not mod:
            continue
        if re.search(r"\(-?[\d.]+-[\d.]+\)", mod):
            mod += f" [roll: {tags['range']}]" if "range" in tags else " [roll: not saved]"
        mod = "".join(f"({t}) " for t in FLAGS if t in tags) + mod
        out.setdefault("implicits" if n < implicits else "mods", []).append(mod)
    return out


def gear(root: ET.Element, chosen: Loadout) -> tuple[list[dict], list[dict]]:
    """Everything equipped, then jewels in allocated sockets, each with its slot."""
    texts = {i.get("id"): i.text or "" for i in root.findall("Items/Item")}
    slots = [(s.get("name") or "?", s.get("itemId"), {"active": True} if s.get("active") == "true" else {})
             for s in (chosen.items.findall("Slot") if chosen.items is not None else [])]
    taken = nodes(chosen)
    slots += [(f"Jewel in node {s.get('nodeId')}", s.get("itemId"), {})
              for s in (chosen.spec.iter("Socket") if chosen.spec is not None else []) if s.get("nodeId") in taken]
    used = [x for x in slots if x[1] not in (None, "", "0")]
    lost = [slot for slot, i, _ in used if i not in texts]
    notes = [warn("partial_data", f"The file names an item it doesn't hold: {', '.join(lost[:8])}.")] if lost else []
    return [{"slot": slot, **item(texts[i]), **extra} for slot, i, extra in used if i in texts], notes


def nodes(chosen: Loadout) -> list[str]:
    return [n for n in (chosen.spec.get("nodes") or "").split(",") if n.strip()] if chosen.spec is not None else []


def tree(chosen: Loadout, g: Gallery | None) -> tuple[dict, list[dict]]:
    """Named passives from the builds page or PoB's tree; node ids alone when neither is here."""
    out: dict = {"nodes_allocated": len(nodes(chosen)), "tree_version": tree_version(chosen)}
    for n in (1, 2):
        only = chosen.spec.find(f"WeaponSet{n}") if chosen.spec is not None else None
        if only is not None and only.get("nodes"):
            out[f"weapon_set_{n}_nodes"] = len(only.get("nodes").split(","))
    named: dict[str, list[str]] = {"ascendancy_nodes": [], "keystones": [], "notables": []}
    v = g.versions.get(chosen.title) if g and g.fresh else None
    if v:
        out["points"], out["names_from"] = v["pts"], "the builds page"
        for k, _, weapon_set, granted in v["pas"]:
            node = g.page["nodes"][k]
            kind = {"a": "ascendancy_nodes", "k": "keystones", "n": "notables"}.get(node["k"])
            if kind:
                named[kind].append(node["n"] + (f" (weapon set {weapon_set})" if weapon_set else "")
                                   + (" (granted, no point)" if granted else ""))
        return out | named, []
    import tree_path
    if tree_path.TREE.exists() and tree_version(chosen) == "1.0":
        known = tree_path.load_tree()
        for i in nodes(chosen):
            node = known.get(int(i)) if i.isdigit() else None
            if isinstance(node, dict) and node.get("ascendancyName") and node.get("isNotable"):
                named["ascendancy_nodes"].append(node.get("name", i))
            elif isinstance(node, dict) and (node.get("isKeystone") or node.get("isNotable")):
                named["keystones" if node.get("isKeystone") else "notables"].append(node.get("name", i))
        return out | {"names_from": "Path of Building's tree"} | {k: sorted(x) for k, x in named.items()}, []
    return out | {"node_ids": nodes(chosen)}, [warn("pob_unavailable", "Passives are ids only: their names need Path of "
                                                                      "Building's 1.0 tree (python tools/pob_sync.py).")]


def buttons(f: File, chosen: Loadout, g: Gallery | None) -> dict | None:
    v = g.versions.get(chosen.title) if g else None
    if v and (text := v.get("buttons", g.build.get("buttons"))):
        return {"text": text, "source": "written for the builds page"}
    from build_feel import loadouts as feel
    try:
        row = feel(f.path, set(), set())[chosen.skill_index]
    except (SystemExit, IndexError):
        return None
    return {"mapping": row["mapping_buttons"], "press": row["mapping"], "source": "a guess from gem types (tools/build_feel.py)"}


def tree_version(chosen: Loadout) -> str:
    return ((chosen.spec.get("treeVersion") if chosen.spec is not None else None) or "unknown").replace("_", ".")


def exists_in_1_0(f: File, chosen: Loadout) -> tuple[dict, list[dict]]:
    """tools/obtainable.py on this loadout. It needs PoB's data; without it, say that nothing was checked."""
    import obtainable
    if not obtainable.POB.exists():
        return {"done": False}, [warn("pob_unavailable", "The 1.0 check (python tools/obtainable.py) was skipped: Path of "
                                      "Building is not installed here. Whether every gem, item and mod exists was not checked.")]
    titles = {e.get("title") or e.get("id") or "" for e in (chosen.skills, chosen.items) if e is not None}
    titles.add((chosen.spec.get("title") if chosen.spec is not None else None) or "tree")
    out: dict[str, list[str]] = {"FAIL": [], "UNCONFIRMED": []}
    try:
        for (level, kind, thing, why), where in sorted(obtainable.check_file(f.path).items()):
            if where & titles:
                out[level].append(f"{kind} {thing}: {why}")
    except (Exception, SystemExit) as e:
        return {"done": False}, [warn("partial_data", f"The 1.0 check could not run ({type(e).__name__}): nothing was checked.")]
    notes = [warn("not_obtainable", f"{len(out['FAIL'])} thing(s) in this loadout do not exist in 1.0: see check_1_0.")]
    return {"done": True, "fail": out["FAIL"][:20], "unconfirmed": out["UNCONFIRMED"][:20], "failed": len(out["FAIL"]),
            "not_confirmed": len(out["UNCONFIRMED"])}, notes if out["FAIL"] else []


def ledger_rows(f: File, full_dps: float | None) -> tuple[dict, list[dict], list[dict]]:
    """(ids, sources, warnings): verdicts, PoB corrections and post-mortem on this build. Ledger names vary, so they are matched by words."""
    import check
    import ledger
    import paths
    out, sources, notes = {}, [], []
    hits = [r for r in ledger.rows("verdicts") if "_error" not in r and len(words(r["build"])) > 1
            and fits(words(r["build"]), f.words)]
    if hits:
        out["verdicts"] = [r["id"] for r in hits]
        sources.append(source("ledgers/verdicts", "ledger", "ledgers/verdicts.jsonl", hits[-1]["game_version"],
                              max((r["confidence"] for r in hits), key=CONFIDENCE.index), at=hits[-1]["date"]))
    misses = [r for r in ledger.rows("predictions") if "_error" not in r and len(words(r["build"])) > 1
              and fits(words(r["build"]), f.words)]
    if misses:
        out["pob_corrections"] = [r["id"] for r in misses]
        sources.append(source("ledgers/predictions", "ledger", "ledgers/predictions.jsonl", misses[-1]["game_version"],
                              max((r["confidence"] for r in misses), key=CONFIDENCE.index), at=misses[-1]["date"]))
        for r in misses:
            if full_dps and isinstance(r["pob"], (int, float)) and abs(r["pob"] - full_dps) < full_dps / 1000:
                notes.append(warn("pob_not_game", f"This Full DPS is known to be wrong: {r['id']} puts {r['pob']:,} at {r['game']:,} "
                                                  f"{r['unit']} ({r['confidence']}). {r['correction']}"))
    for path in sorted(p for d in (ledger.DIR, paths.private("ledgers")) for p in (d / "postmortems").glob("PM-*.md")):
        fm = check.front_matter(path) or {}
        if f.path.name in fm.get("build", ""):
            out["postmortem"] = fm["id"]  # only pointed to: nothing here is taken from it, so it is no source
    return out, sources, notes


# --- the tool ----------------------------------------------------------------
def listing() -> Answer:
    roots, missing = places()
    rows: dict[tuple, dict] = {}
    for f in all_files(roots):
        row = rows.setdefault((f.root, f.name), {"name": f.name, "class": f.group, "state": f.state, "files": []})
        row["files"].append(f.path.name)
    data: dict = {"builds": [{k: v for k, v in r.items() if v} for r in rows.values()]}
    notes = [warn("source_unavailable", f"Not looked in: {' and '.join(missing)} can't be read from here.")] if missing else []
    sources = [source("build files", "build", "workspace/builds" if r == project_root() else "pob_builds_dir", None, None)
               for r in roots]
    if not roots:
        data["note"] = "No build folder can be read on this machine. That doesn't mean there are no builds."
        sources = [source("local/README", "document", "local/README.md", None, None)]  # says where the builds are kept
    return Answer(data, sources, notes, independent=True, cut="builds", budget=12000)


def get_build(part: str, numbers_from: str, name: str | None = None, loadout: str | None = None) -> Answer:
    if name is None:
        if loadout or part != "summary":
            raise Problem("invalid", "loadout and part need a build's name.")
        return listing()
    f, siblings = find(name)
    root = parse(f)
    all_ = loadouts(root)
    g, notes = gallery(f)
    shown = {t: v["name"] for t, v in g.versions.items()} if g else {}
    if loadout:
        chosen, why = choose(all_, loadout, shown), "asked for"
    elif g and any(x.title == g.main for x in all_):
        chosen, why = next(x for x in all_ if x.title == g.main), "the builds page's main version"
    else:
        chosen, why = next(x for x in all_ if x.active), "the one active when the file was saved"
    notes.append(warn("pob_not_game", "Path of Building numbers, not the game. Before quoting one, apply its known misses: "
                                      "python tools/ledger.py corrections."))
    head = root.find("Build")
    v = g.versions.get(chosen.title) if g else None
    cls, asc, level = head.get("className"), head.get("ascendClassName"), number(head.get("level"))
    if v:
        cls, asc, level = v["cls"], v["asc"] or None, v["lvl"]
    elif not chosen.active:  # the file's header describes the active loadout only
        from pob_headless import level_in
        level = level_in(chosen.title)
        on = next(x for x in all_ if x.active).spec
        if on is None or chosen.spec is None or any(on.get(k) != chosen.spec.get(k) for k in ("classId", "ascendClassId")):
            cls = asc = None
            notes.append(warn("partial_data", "This loadout's class is not the saved one; the file gives only its number."))
    data: dict = {"name": f.name, "state": f.state, "file": f.path.name, "class": cls, "ascendancy": asc, "level": level,
                  "loadout": chosen.title, "loadout_is": why}
    old = tree_version(chosen) != ".".join(tracked_version().split(".")[:2])
    at = f.path.stat().st_mtime
    sources = [source(f"build:{f.name}", "build", f.ref, tree_version(chosen), "calculated", stale=old, at=utc(at))]
    ask = lambda p: next_call("get_build", name=f.ref if len(siblings) > 1 or "/" in name else f.name,  # noqa: E731
                              loadout=chosen.title, part=p)
    cut, more, budget = None, None, HARD_CAP
    if part == "summary":
        now, context, extra = live_numbers(f, chosen) if numbers_from == "live" else (None, {}, [])
        notes += extra
        if now:
            data["numbers"], extra = tidy(now, True)
            data |= {"class": context["class"], "ascendancy": context["ascendancy"] or None, "level": context["level"]}
            notes = [n for n in notes if "loadout's class is not" not in n["text"]]
            if v and g.fresh:
                data["numbers"]["notes"] = page_notes(v, g)
        else:
            data["numbers"], extra = numbers(root, f, chosen, g)
        notes += extra
        data["buttons"] = buttons(f, chosen, g)
        data["check_1_0"], extra = exists_in_1_0(f, chosen)
        notes += extra
        worn, extra = gear(root, chosen)
        notes += extra
        data["skills"], cut = gem_groups(chosen, False), "skills"
        data["gear"] = {i["slot"]: ", ".join(x for x in (i["name"], i.get("base")) if x) for i in worn}
        data["loadouts"] = [x.title for x in all_]
        data["files"] = beside(f)
        data["ledger"], more_sources, extra = ledger_rows(f, (data["numbers"] or {}).get("full_dps"))
        sources += more_sources
        notes += extra
        more = {"reason": "item mods, support levels and the tree are left out", "next": ask("gear")}
        budget = 12000
    elif part == "skills":
        data["skills"], cut = gem_groups(chosen, True), "skills"
        data["buttons"] = buttons(f, chosen, g)
    elif part == "gear":
        data["gear"], extra = gear(root, chosen)
        notes, cut = notes + extra, "gear"
        spare = [s for s in (chosen.spec.iter("Socket") if chosen.spec is not None else [])
                 if s.get("itemId") not in (None, "", "0") and s.get("nodeId") not in nodes(chosen)]
        if spare:
            data["jewels_in_sockets_not_taken"] = len(spare)
    else:
        data["tree"], extra = tree(chosen, g)
        notes += extra
        more = {"reason": "small passives are only counted", "next": None}
    if g and (v or part == "tree") and g.fresh:
        sources.append(source("build-gallery", "build", "build-gallery/data", tree_version(chosen), "calculated", stale=old,
                              at=utc(g.at)))
    return Answer(data, sources, notes, more, cut=cut, budget=budget)


def beside(f: File) -> list[str]:
    """What else is in the build's own folder. Files that only share a folder (their PoB folder) are not listed."""
    if f.root != project_root() or f.path.parent == f.root:
        return [f.path.name]
    names = [e.name for e in entries(f.path.parent) if e.is_file()]
    planner = [n for n in names if n.endswith(".build")]
    return [n for n in names if n not in planner][:20] + ([f"{len(planner)} .build files"] if planner else [])


TOOLS = [Tool(
    "get_build",
    "Open one of the owner's builds or a build made for them: class, loadouts, skills with their supports, gear, and Path of "
    "Building's numbers for the chosen loadout, plus the verdicts the owner gave on it. Use it before discussing, changing or "
    "comparing a build. The summary runs Path of Building on the loadout (about 10 seconds) and never changes the file. "
    "Leave name out to list the builds.",
    {"type": "object", "additionalProperties": False, "required": [], "properties": {
        "name": {"type": "string", "description": "Build name or part of it, such as \"toad stormweaver\", or a build file's name "
                                                  "or path inside the build folders. Leave out to list all builds."},
        "loadout": {"type": "string", "description": "A loadout's title or part of it. Default: the builds page's main version, else the one that was active when the file was saved."},
        "part": {"type": "string", "description": "What to return.", "enum": ["summary", "skills", "gear", "tree"],
                 "default": "summary"},
        "numbers_from": {"type": "string", "description": "For the summary. live: Path of Building works them out now, or the saved "
                         "ones with a warning if it can't run here. saved: only those stored earlier, at once.",
                         "enum": ["live", "saved"], "default": "live"}}},
    get_build,
    examples=({},),  # the repository alone holds no builds
)]
