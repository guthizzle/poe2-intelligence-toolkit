#!/usr/bin/env python3
"""Read uniques from the pinned Path of Building checkout, in the shape tools/uniques_build.py reads.

Usage:
  python tools/pob_uniques_capture.py <out.jsonl>     then: python tools/uniques_build.py <out.jsonl>

Path of Building holds each unique's current mods with their ranges and marks the league it came with. It has no flavour
text here, no tablets or relics, and builds a few jewels in code, so those few get a name and base but no mods
(`stats: partial`). Run tools/pob_sync.py first. Stdlib only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pob_items_capture as items  # noqa: E402

UNIQUES = items.POB / "src" / "Data" / "Uniques"
LEAGUE_1_0 = "Conquerors of Wraeclast"  # Path of Building tags what came with 1.0 with its league
HEADER = re.compile(r"^(Variant|Version|Selected|Has Alt|League|Source|Limited to|Radius|Sockets|LevelReq|Crafted|Allow Duplicate"
                    r"|Right ring|Left ring|Base Type Id|Requires)\b.*:?")
RANGE = re.compile(r"\((-?[\d.]+)-(-?[\d.]+)\)")


def page(block: str, bases: dict) -> dict:
    """One `[[ ... ]]` block: what it is, its current mods, and whether 1.0 brought or changed it."""
    lines = [line.strip() for line in block.split("\n") if line.strip()]
    labels = {kind: re.findall(rf"^{kind.title()}: ?(.*)$", block, re.M) for kind in ("variant", "version")}
    out = {"name": lines[0], "base_type": "", "league": "", "level": None, "implicit": [], "explicit": []}
    left = 0
    for line in lines[1:]:
        head = re.match(r"^(League|LevelReq|Implicits|Requires Level):? ?(.*)$", line)
        text = re.sub(r"\{[^}]*\}", "", line)
        if head and head[1] == "League":
            out["league"] = head[2]
        elif head and head[1] in ("LevelReq", "Requires Level"):  # its own level, often above its base's
            out["level"] = int(re.match(r"\d+", head[2])[0])
        elif head:
            left = int(head[2])
        elif text in bases:  # an item whose base changed lists each one, tagged with its version
            if current(line, labels):
                out["base_type"] = out["base_type"] or text
        elif not HEADER.match(line):
            kind, left = ("implicit", left - 1) if left > 0 else ("explicit", 0)
            if current(line, labels):
                out[kind].append({"text": RANGE.sub("(\\1—\\2)", text), "keywords": []})
    if not out["base_type"]:
        raise SystemExit(f"no base found for {lines[0]}: tools/pob_uniques_capture.py needs an update")
    out["changed_in_1_0"] = any(v.startswith("Pre 1.0") for v in labels["version"] + labels["variant"])
    return out


def current(line: str, labels: dict[str, list[str]]) -> bool:
    """Does the item as it drops now have this line? Lines of older versions are left out."""
    for kind, names in labels.items():
        tag = re.search(r"\{" + kind + r":([\d,]+)\}", line)
        if tag and names and not any(not names[int(i) - 1].startswith("Pre ") for i in tag[1].split(",") if 0 < int(i) <= len(names)):
            return False
    return True


def generated() -> list[dict]:
    """Uniques Path of Building assembles in code: only the name and base can be read."""
    text = (UNIQUES / "Special" / "Generated.lua").read_text(encoding="utf-8")
    return [{"name": n, "base_type": b, "league": "", "level": None, "implicit": [], "explicit": [], "changed_in_1_0": False}
            for n, b in re.findall(r'=\s*\{\s*"([^"\n]+)",\s*"([^":\n]+)",', text)]


def rows() -> list[dict]:
    bases = {}
    for path in sorted((UNIQUES.parent / "Bases").glob("*.lua")):
        for b in items.item_bases(path.read_text(encoding="utf-8")).values():
            cls = items.class_of(b) if b.get("type") and b.get("tags") else None
            if cls:
                bases.setdefault(b["name"], (cls[1], b.get("req") or {}))
    pages = {}
    for path in sorted(UNIQUES.glob("*.lua")):
        for block in re.findall(r"\[\[\n(.*?)\]\]", path.read_text(encoding="utf-8"), re.S):
            p = page(block, bases)
            pages.setdefault(p["name"], p)
    for p in generated():
        if p["base_type"] in bases:
            pages.setdefault(p["name"], p)
    lock = json.loads(items.LOCK.read_text(encoding="utf-8"))
    source = f"{lock['repo'].removesuffix('.git')}/tree/{lock['commit']}/src/Data/Uniques"
    notes, out = [], []
    for name, p in sorted(pages.items()):
        cls, req = bases.get(p["base_type"], ("", {}))
        level = p["level"] or req.get("level")
        need = [f"Level {level}"] * bool(level) + [f"{req[k]} {k.title()}" for k in ("str", "dex", "int") if req.get(k)]
        if p["league"] == LEAGUE_1_0 or p["changed_in_1_0"]:
            notes.append({"kind": "new" if p["league"] == LEAGUE_1_0 else "reworked", "name": name, "previously": "", "lines": []})
        out.append({"slug": re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_"), "url": source, "list_section": "Path of Building", "name": name,
                    "base_type": p["base_type"], "properties": [cls], "requirements": ", ".join(need), "implicit": p["implicit"],
                    "explicit": p["explicit"], "other_lines": [], "flavour": "", "versions": [], "info": {}})
    return [{"_meta": {"source": source, "retrieved": lock["pinned"], "uniques": len(out), "patch_note_entries": notes}}] + out


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    if not UNIQUES.exists():
        sys.exit(f"{UNIQUES} missing: run python tools/pob_sync.py")
    data = rows()
    Path(sys.argv[1]).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in data), encoding="utf-8")
    print(f"{len(data) - 1} uniques")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
