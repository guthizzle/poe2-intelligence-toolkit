#!/usr/bin/env python3
"""Build the trade mod list, the item name list and the area list from the pinned Path of Building checkout.

Usage:
  python tools/pob_names_build.py        (after tools/item_catalogue_build.py and tools/uniques_build.py)

Writes data/trade/stats.tsv and items.tsv (what tools/trade_link.py turns item text into a link with) and
data/world-areas-1_0/areas.tsv. Nothing is requested from the trade site: Path of Building ships the mod ids. Currency,
gems, waystones, tablets and relics are not in items.tsv. Stdlib only.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402
import lua_table  # noqa: E402
import pob_sync  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
POB = pob_sync.folder() / "src" / "Data"
GROUPS = {"Amulet": "accessory", "Belt": "accessory", "Ring": "accessory", "LifeFlask": "flask", "ManaFlask": "flask",
          "UtilityFlask": "flask", "Jewel": "jewel", "Helmet": "armour", "Body Armour": "armour", "Gloves": "armour",
          "Boots": "armour", "Buckler": "armour", "Targe": "armour", "CrestShield": "armour", "TowerShield": "armour",
          "Focus": "armour", "Quiver": "armour"}  # every other class is a weapon


def write(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_NONE, quotechar=None)
        w.writerow(header)
        w.writerows(rows)
    print(f"{path.relative_to(ROOT).as_posix()}: {len(rows)} rows")


def stats() -> list[list[str]]:
    """[mod id, its text, the kinds it exists as], one row per id and wording."""
    found: dict[tuple[str, str], list[str]] = {}
    tree = lua_table.loads((POB / "TradeSiteStats.lua").read_text(encoding="utf-8").split("return", 1)[1])
    for group in (tree.values() if isinstance(tree, dict) else tree):
        entries = group["entries"]
        for e in (entries.values() if isinstance(entries, dict) else entries):
            kind, _, mod = e["id"].partition(".")
            kinds = found.setdefault((mod, e["text"].replace("\n", "\\n")), [])
            if kind not in kinds:
                kinds.append(kind)
    return [[mod, text, ",".join(kinds)] for (mod, text), kinds in found.items()]


def items() -> list[list[str]]:
    def read(rel: str) -> list[dict]:
        return [json.loads(line) for line in (DATA / rel).read_text(encoding="utf-8").splitlines()]

    bases = {b["name"]: GROUPS.get(b["item_class"], "weapon") for b in read("item-bases/bases.jsonl") if b["release_state"] == "released"}
    out = [[group, "", name, ""] for name, group in bases.items()]
    out += [[bases[u["base_type"]], u["name"], u["base_type"], ""] for u in read("uniques/uniques.jsonl") if u["base_type"] in bases]
    return sorted(out)


def areas() -> list[list]:
    text = (POB / "WorldAreas.lua").read_text(encoding="utf-8")
    out = []
    for aid, body in re.findall(r'^worldAreas\["([^"]+)"\] = (\{.*?^\})', text, re.S | re.M):
        a = lua_table.loads(body)
        out.append([aid, a["baseName"], a.get("act", ""), a.get("level", ""), "map" if a.get("isMap") else "hideout" if a.get("isHideout") else ""])
    return out


def main() -> int:
    if not POB.exists():
        sys.exit(f"{POB} missing: run python tools/pob_sync.py")
    write(DATA / "trade" / "stats.tsv", ["stat", "text", "kinds"], stats())
    write(DATA / "trade" / "items.tsv", ["group", "unique", "type", "variant"], items())
    write(DATA / "world-areas-1_0" / "areas.tsv", ["id", "name", "act", "level", "kind"], areas())
    for name in ("trade", "world-areas-1_0"):
        datasets.stamp(name, [datasets.pin("pob-poe2")])
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
