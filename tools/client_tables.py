"""Land client tables raw and build the world-area, game-constant, achievement
and atlas-passive datasets from them.

Usage:
  python tools/client_tables.py capture --csv <dat-export>/poe2/heuristics/csv --date YYYY-MM-DD
      Writes four raw companions research/raw/<date>_dat-export-client-{areas,constants,
      achievements,atlas}.tsv from WorldAreas, MonsterVarieties, GameConstants, Achievements,
      AchievementItems, AchievementSetsDisplay, PassiveSkills, AtlasPassiveSkillSubTrees and
      Stats. Refuses to overwrite (raw is immutable).
  python tools/client_tables.py build [--date YYYY-MM-DD]
      Builds data/world-areas-1_0/, data/game-constants-1_0/, data/achievements-1_0/ and
      data/atlas-passives-1_0/ from the raw companions (plus R-0521's reach table and
      R-0271's atlas node dump).
  python tools/get.py areas | constants | achievements | atlas
      The same datasets straight from the pinned dat-export, without a capture.

Stdlib only. Run Python with -I when the csv folder is an untrusted download.
"""
from __future__ import annotations

import argparse
import ast
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "research" / "raw"
DATA = ROOT / "data"
REACH_TSV = RAW / "2026-12-22_dat-export-hidden-areas-reach.tsv"  # R-0521
ATLAS_TSV = RAW / "2026-12-21_dat-export-atlas-passives-1.0.tsv"  # R-0271
RAW_ID = "R-0560"
VERSION = "1.0.0c"
TABLES = ("areas", "constants", "achievements", "atlas")
TODAY = "2026-12-22"

csv.field_size_limit(2**31 - 1)  # sys.maxsize is too large on Windows


def read_csv(folder: Path, table: str) -> list[dict]:
    with open(folder / f"{table}.csv", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def keys(cell: str) -> list[int]:
    cell = (cell or "").strip()
    if not cell or cell == "[]":
        return []
    try:
        v = ast.literal_eval(cell)
    except (ValueError, SyntaxError):
        return []
    return [int(x) for x in (v if isinstance(v, (list, tuple)) else [v]) if str(x).lstrip("-").isdigit()]


def write_tsv(path: Path, header: list[str], rows: list[list]) -> None:
    clean = lambda v: str(v).replace("\t", " ").replace("\n", " ").replace("\r", " ")
    lines = ["\t".join(header)] + ["\t".join(clean(v) for v in r) for r in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def read_tsv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))


# ---------------------------------------------------------------- capture

def capture(folder: Path, date: str, into: Path = RAW) -> dict[str, Path]:
    out = {k: into / f"{date}_dat-export-client-{k}.tsv" for k in TABLES}
    for p in out.values():
        if p.exists():
            sys.exit(f"{p} exists; raw files are immutable. Use a new date.")
    areas = read_csv(folder, "WorldAreas")
    mv = read_csv(folder, "MonsterVarieties")
    aid = {int(a["rownum"]): a["Id"] for a in areas}
    rows = []
    for a in areas:
        bosses = []
        for i in keys(a["Bosses_MonsterVarietiesKeys"]):
            name = mv[i]["Name"] if 0 <= i < len(mv) else f"#{i}"
            if name not in bosses:
                bosses.append(name)
        conns = []
        for i in keys(a["Connections"]):
            if aid.get(i) and aid[i] not in conns:
                conns.append(aid[i])
        pt = keys(a["ParentTown"])
        rows.append([a["rownum"], a["Id"], a["Name"], a["Act"], a["AreaLevel"], int(bool(a["IsTown"])),
                     int(bool(a["HasWaypoint"])), int(bool(a["IsMapArea"])), int(bool(a["IsHideout"])),
                     aid.get(pt[0], "") if pt else "", ";".join(conns), "; ".join(bosses)])
    write_tsv(out["areas"], ["row", "id", "name", "act", "level", "town", "waypoint", "map_area",
                             "hideout", "parent_town", "connections", "bosses"], rows)

    gc = read_csv(folder, "GameConstants")
    write_tsv(out["constants"], ["row", "id", "value", "divisor"],
              [[g["rownum"], g["Id"].strip(), g["Value"], g["Divisor"]] for g in gc])

    ach = read_csv(folder, "Achievements")
    items = read_csv(folder, "AchievementItems")
    sets = {s["Id"]: (s["Title"], s["Description"]) for s in read_csv(folder, "AchievementSetsDisplay")}
    by_ach: dict[int, list[str]] = defaultdict(list)
    for it in items:
        k = keys(it["AchievementsKey"])
        if not k:
            continue
        label = it["Name"] or it["Id"]
        need = it["CompletionsRequired"]
        by_ach[k[0]].append(label + (f" x{need}" if need not in ("", "0", "1") else ""))
    rows = []
    for a in ach:
        title, desc = sets.get(a["SetId"], ("", ""))
        rows.append([a["rownum"], a["Id"], a["SetId"], title, desc, a["Description"], a["Objective"],
                     a["MinCompletedItems"], int(bool(a["SoftcoreOnly"])), int(bool(a["HardcoreOnly"])),
                     int(bool(a["HideAchievementItems"])), len(by_ach[int(a["rownum"])]),
                     "; ".join(by_ach[int(a["rownum"])])])
    write_tsv(out["achievements"], ["row", "id", "set", "set_title", "set_description", "name", "objective",
                                    "min_items", "softcore_only", "hardcore_only", "items_hidden",
                                    "item_count", "items"], rows)
    write_tsv(out["atlas"], ["tree", "section", "id", "name", "kind", "stats"], atlas_nodes(folder))
    return out


def atlas_nodes(folder: Path) -> list[list]:
    """[tree, section, id, name, kind, stats] of every atlas passive in the 1.0 trees. PassiveSkills also holds the 0.5 atlas
    (AtlasGeneric..., AtlasUniqueMonster...), start nodes without a name and [DNT-UNUSED] rows: those are left out."""
    trees = {r["rownum"]: r["Id"] for r in read_csv(folder, "AtlasPassiveSkillSubTrees")}
    stats = [s["Id"] for s in read_csv(folder, "Stats")]
    rows = []
    for p in read_csv(folder, "PassiveSkills"):
        core = re.match(r"(Red|Yellow|White)[A-Z]|Atlas(Unique)Notable\d", p["Id"])
        if not p["Name"] or p["Name"].startswith("[DNT") or not (core or p["AtlasSubTree"]):
            continue
        kind = "keystone" if p["IsKeystone"] else "notable" if p["IsNotable"] else "small"
        if re.search(r"Multichoice\d*[A-Z]_*$", p["Id"]):
            kind += "/choice-option"
        elif p["VariantType"]:  # you pick one of several effects
            kind += "/choice"
        values = [p[f"Stat{n}Value"] for n in range(1, 8)]
        ids = keys(p["Stats"])
        rows.append([trees[p["AtlasSubTree"]] if p["AtlasSubTree"] else "Core", "" if p["AtlasSubTree"] else core[1] or "UniqueMap", p["Id"],
                     p["Name"], kind, "; ".join(f"{stats[i]}={v}" for i, v in zip(ids, values))])
    return sorted(rows, key=lambda r: (r[0] != "Core", r[0], r[2]))


# ---------------------------------------------------------------- build helpers

def page(path: Path, fm: dict, body: list[str]) -> None:
    lines = ["---"] + [f"{k}: {v}" for k, v in fm.items()] + ["---", ""] + body
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def origin(src: Path) -> str:
    """Where a page's rows came from: its landed capture, or the pinned export tools/get.py read them from."""
    return f"{RAW_ID} ({src.name})" if src.parent == RAW else datasets.pin("dat-export")


def cell(s: str) -> str:
    return (s or "").replace("|", "/")


ACT_NAMES = {"1": "Act 1", "2": "Act 2", "3": "Act 3", "4": "Act 4", "5": "Act 5", "6": "Act 6",
             "10": "Endgame (maps and league areas)"}


DEV = {"NULL", "CharacterSelect", "PersonalHideout", "GuildHideout__", "CurrentTown", "Design", "Design_Lite",
       "BlackTest", "Programming", "Programming_Lite", "G_login"}


def kind(a: dict) -> str:
    i = a["id"]
    if i in DEV or "[DNT" in a["name"] or "Filming" in i or i.endswith("WorldMap"):
        return "dev"
    if a["hideout"] == "1" or i.startswith("Hideout"):
        return "hideout"
    if a["town"] == "1":
        return "town"
    if re.match(r"^G\d", i):
        return "campaign"
    if i.startswith("Conquerors"):
        return "conquerors"
    if i.startswith("Map") or a["map_area"] == "1":
        return "map"
    if i.startswith("Sanctum"):
        return "trial"
    if i.startswith("Expedition"):
        return "expedition"
    return "other"


def build_areas(src: Path) -> int:
    areas = read_tsv(src)
    reach = {r["id"]: r["reach"] for r in read_tsv(REACH_TSV)} if REACH_TSV.exists() else {}
    names = {a["id"]: a["name"] for a in areas}
    out = DATA / "world-areas-1_0"
    (out / "by-act").mkdir(parents=True, exist_ok=True)
    full = []
    for a in areas:
        a["kind"] = kind(a)
        a["reach"] = reach.get(a["id"], "")
        full.append([a[k] for k in ("row", "id", "name", "act", "level", "kind", "waypoint", "parent_town",
                                    "connections", "bosses", "reach")])
    write_tsv(out / "areas.tsv", ["row", "id", "name", "act", "level", "kind", "waypoint", "parent_town",
                                  "connections", "bosses", "reach"], full)
    idx_rows = []
    for act in ("1", "2", "3", "4", "5", "6", "10"):
        sel = [a for a in areas if a["act"] == act and a["kind"] not in ("hideout", "dev") and a["id"] != "NULL"]
        if act == "10":
            sel = [a for a in sel if a["kind"] in ("map", "town", "other", "trial", "expedition", "conquerors")]
        sel.sort(key=lambda a: (int(a["level"] or 0), a["id"]))
        lv = [int(a["level"]) for a in sel if a["kind"] in ("campaign", "map") and a["level"]]
        rng = f"{min(lv)}-{max(lv)}" if lv else "-"
        fname = f"act-{act}.md" if act != "10" else "endgame.md"
        body = [f"# {ACT_NAMES[act]}", "",
                f"{len(sel)} areas; campaign/map area levels {rng}. Kinds: "
                + ", ".join(f"{k} {n}" for k, n in sorted(Counter(a['kind'] for a in sel).items())) + ".", "",
                "| Level | Area | Id | Kind | WP | Bosses | Connects to | Reach note |", "|---|---|---|---|---|---|---|---|"]
        for a in sel:
            conns = ", ".join(names.get(c, c) for c in a["connections"].split(";") if c)
            body.append(f"| {a['level']} | {cell(a['name'])} | {a['id']} | {a['kind']} | {'y' if a['waypoint']=='1' else ''} "
                        f"| {cell(a['bosses'])} | {cell(conns)} | {cell(a['reach'])} |")
        page(out / "by-act" / fname, {"id": f"D-world-areas-1_0/{fname[:-3]}", "title": f"{ACT_NAMES[act]} areas, {VERSION}",
                                      "summary": f"{len(sel)} areas, levels {rng}, with waypoints, bosses and connections.",
                                      "game_version": VERSION, "source": origin(src)}, body)
        idx_rows.append(f"| {ACT_NAMES[act]} | [{fname}]({fname}) | {len(sel)} | {rng} |")
    hide = [a for a in areas if a["kind"] == "hideout"]
    (out / "by-act" / "INDEX.md").write_text(
        "# World areas by act\n\nOne file per act; hideouts (" + str(len(hide)) + ") and dev/test or [DNT] rows ("
        + str(sum(a["kind"] == "dev" for a in areas)) + ") are only in areas.tsv.\n\n"
        "| Act | File | Areas | Levels |\n|---|---|---|---|\n" + "\n".join(idx_rows) + "\n", encoding="utf-8")
    return len(areas)


def build_constants(src: Path) -> int:
    rows = read_tsv(src)
    out = DATA / "game-constants-1_0"
    out.mkdir(parents=True, exist_ok=True)
    body = ["# Game constants, " + VERSION, "",
            "Effective = value / divisor. Names are the client's; meanings are not given by the client.", "",
            "| Id | Value | Divisor | Effective |", "|---|---|---|---|"]
    for r in rows:
        try:
            v, d = float(r["value"]), float(r["divisor"] or 1)
            eff = v / d if d else v
            eff_s = f"{eff:g}"
        except ValueError:
            eff_s = ""
        body.append(f"| {r['id']} | {r['value']} | {r['divisor']} | {eff_s} |")
    page(out / "constants.md", {"id": "D-game-constants-1_0/constants", "title": f"GameConstants table, {VERSION}",
                                "summary": f"All {len(rows)} client GameConstants rows with value, divisor and effective value.",
                                "game_version": VERSION, "source": origin(src)}, body)
    return len(rows)


def build_achievements(src: Path) -> int:
    rows = read_tsv(src)
    out = DATA / "achievements-1_0"
    out.mkdir(parents=True, exist_ok=True)
    by_set: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_set[r["set"]].append(r)
    body = ["# Achievements and challenges, " + VERSION, "",
            "Grouped by client achievement set. `Items` lists every sub-item the client holds "
            "(the checklist, shown or hidden in game).", ""]
    for s in sorted(by_set, key=int):
        rs = by_set[s]
        title, desc = rs[0]["set_title"], rs[0]["set_description"]
        body += [f"## Set {s}: {title} ({len(rs)})", ""]
        if desc:
            body += [desc, ""]
        body += ["| Id | Name | Objective | Needs | Items |", "|---|---|---|---|---|"]
        for r in rs:
            flags = [f for f, k in (("softcore only", "softcore_only"), ("hardcore only", "hardcore_only"),
                                    ("items hidden", "items_hidden")) if r[k] == "1"]
            need = r["min_items"] if r["min_items"] not in ("", "0") else ("all" if r["item_count"] != "0" else "")
            items = r["items"].replace(r["id"] + "_", "")  # unnamed items carry the achievement id as prefix
            body.append(f"| {r['id']} | {cell(r['name'])} | {cell(r['objective'])}{' (' + ', '.join(flags) + ')' if flags else ''} "
                        f"| {need} | {cell(items)} |")
        body.append("")
    page(out / "achievements.md", {"id": "D-achievements-1_0/achievements", "title": f"Achievements, {VERSION}",
                                   "summary": f"All {len(rows)} achievements and challenges by set, objective and sub-items.",
                                   "game_version": VERSION, "source": origin(src)}, body)
    return len(rows)


def build_atlas(src: Path = ATLAS_TSV) -> int:
    rows = read_tsv(src)
    out = DATA / "atlas-passives-1_0"
    out.mkdir(parents=True, exist_ok=True)
    by_tree: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_tree[r["tree"]].append(r)
    body = ["# Atlas passive nodes, 1.0.0", "",
            "Stat ids as the client has them (`stat=value`). Grep a tree heading or a node name.", ""]
    for t in sorted(by_tree, key=lambda t: (t != "Core", t)):
        rs = by_tree[t]
        body += [f"## {t} ({len(rs)} nodes)", "", "| Section | Name | Kind | Stats | Id |", "|---|---|---|---|---|"]
        for r in rs:
            body.append(f"| {cell(r['section'])} | {cell(r['name'])} | {r['kind']} | {cell(r['stats'])} | {r['id']} |")
        body.append("")
    page(out / "nodes.md", {"id": "D-atlas-passives-1_0/nodes", "title": "Atlas passive nodes, 1.0.0",
                            "summary": f"All {len(rows)} atlas passive nodes (core and league trees) with stat ids.",
                            "game_version": "1.0.0", "source": f"R-0271 ({src.name})" if src == ATLAS_TSV else origin(src)}, body)
    return len(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("capture")
    c.add_argument("--csv", required=True, type=Path)
    c.add_argument("--date", default=TODAY)
    b = sub.add_parser("build")
    b.add_argument("--date", default=TODAY)
    a = ap.parse_args()
    if a.cmd == "capture":
        for p in capture(a.csv, a.date).values():
            print("wrote", p.relative_to(ROOT))
        return
    tables = {k: RAW / f"{a.date}_dat-export-client-{k}.tsv" for k in TABLES}
    if not tables["atlas"].exists():
        tables["atlas"] = ATLAS_TSV  # captures before 2026-12-23 had no atlas file of their own
    build(tables)


BUILD = {"areas": ("world-areas-1_0", build_areas), "constants": ("game-constants-1_0", build_constants),
         "achievements": ("achievements-1_0", build_achievements), "atlas": ("atlas-passives-1_0", build_atlas)}


def build(tables: dict[str, Path], sources: tuple[str, ...] = ()) -> None:
    """Build the dataset of each table named and record where it came from."""
    for name, src in tables.items():
        dataset, make = BUILD[name]
        print(f"{dataset}: {make(src)} rows")
        datasets.stamp(dataset, [src, *sources, *([REACH_TSV] if name == "areas" and REACH_TSV.exists() else [])])


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
