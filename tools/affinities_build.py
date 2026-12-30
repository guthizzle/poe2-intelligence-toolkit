#!/usr/bin/env python3
"""Build data/affinities/ (what each Affinity grants, bonus by bonus) from the pinned Path of Building.

  python tools/get.py affinities        build it, or bring it to the pin

Read it with `python tools/find.py "Greater Menace Affinity"` or the tables `affinity` and `affinity_bonus`. Stdlib only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402

FILE = "affinities/affinities.jsonl"
RANKS = ("Lesser", "Moderate", "Greater")
ENTRY = re.compile(r'^\t\["([^"]+) affinity"\] = \{\n(.*?)^\t\},', re.M | re.S)
LINE = re.compile(r'^\t\t"((?:[^"\\]|\\.)*)",', re.M)
TAG = re.compile(r'\["tag"\] = "(\w+)"')


def read(lua: str) -> list[dict]:
    """One row per Affinity. `bonuses` are in the order they are granted, one more per equipped item with a modifier of `tag`."""
    rows = []
    for m in ENTRY.finditer(lua):
        name, tag = m[1].title() + " Affinity", TAG.search(m[2])
        rank = name.split()[0]
        bonuses = [json.loads(f'"{x}"').replace("\n", " / ") for x in LINE.findall(m[2])]
        if not tag or not bonuses:
            raise SystemExit(f"{name}: no tag or no bonus could be read, so Path of Building's file changed")
        rows.append({"id": name.lower().replace(" ", "-"), "name": name, "rank": rank if rank in RANKS else "", "tag": tag[1], "bonuses": bonuses})
    if len(rows) != lua.count(' affinity"] = {'):
        raise SystemExit("not every Affinity could be read: Path of Building's file changed")
    return rows


def build() -> None:
    rows = read((datasets.VENDOR / "pob-poe2" / "src" / "Data" / "Affinities.lua").read_text(encoding="utf-8"))
    out = datasets.DATA / FILE
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    datasets.stamp("affinities", [datasets.pin("pob-poe2")])
