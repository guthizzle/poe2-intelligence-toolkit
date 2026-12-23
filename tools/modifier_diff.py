#!/usr/bin/env python3
"""Where Path of Building and the game client disagree on a modifier's text, numbers, item level or where it can roll.

Usage:
  python tools/modifier_diff.py                    # the harness's client data against the pinned Path of Building
  python tools/modifier_diff.py --data <folder>    # another copy of data/item-mods, such as one from an older commit
  python tools/modifier_diff.py --json

Path of Building's numbers come from its own copy of these modifiers, so a difference here is a wrong number there, or an
outdated capture here. The tool can't tell which: it lists both sides, and a difference somebody looked into is explained
in modifier_diff_known.json. It exits 1 while a difference has no explanation, and names explanations nothing needs any more.
Run it after `python tools/pob_sync.py` moves Path of Building or the item data moves to a new client.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
DATA = HERE.parent / "data" / "item-mods"
KNOWN = HERE / "modifier_diff_known.json"
NUMBER = r"\d+(?:\.\d+)?"
OPPOSITE = {"reduced": "increased", "less": "more", "fewer": "more", "slower": "faster"}


def lines(text: str) -> list[str]:
    """The text's lines in one spelling: a range low to high, no trailing zeros, no thousands comma."""
    out = []
    for line in text.split("\n"):
        line = re.sub(r"\s+", " ", line.replace("—", "-").replace("–", "-")).strip().lower()
        line = re.sub(r"(\d+\.\d*?)0+(?=\D|$)", lambda m: m[1].rstrip("."), line)
        line = re.sub(rf"\(({NUMBER})-({NUMBER})\)", lambda m: "({}-{})".format(*sorted((m[1], m[2]), key=float)), line)
        if line:
            out.append(line)
    return sorted(out)


def meaning(text: str) -> list[tuple]:
    """What decides the modifier's worth: its numbers with their signs, and whether it adds or takes away."""
    return sorted((tuple(re.findall(rf"[-+]?\(?-?{NUMBER}(?:-{NUMBER}\))?", line)),
                   tuple(w for w in re.findall(r"[a-z]+", line) if w in OPPOSITE or w in OPPOSITE.values())) for line in lines(text))


def client(folder: Path) -> dict[str, dict]:
    with open(folder / "mods.jsonl", encoding="utf-8") as f:
        return {m["id"]: {"text": m["text"], "ilvl": m["ilvl"], "affix": m["affix"], "tags": sorted(m["spawn_tags"]), "domain": m["domain"]}
                for m in map(json.loads, f)}


def path_of_building() -> dict[str, dict]:
    import pob_items_capture
    return {m["id"]: {"text": m["text"], "ilvl": m["required_level"], "affix": m["name"], "domain": m["domain"],
                      "tags": sorted(w["tag"] for w in m["spawn_weights"] if w["weight"] > 0)}
            for m in pob_items_capture.rows() if m["kind"] == "mod" and m["generation_type"] != "implicit"}


def compare(ours: dict[str, dict], pob: dict[str, dict]) -> dict:
    out: dict = {"compared": 0, "differences": [], "wording": [], "only_pob": [], "only_client": {}}
    for i in sorted(set(ours) | set(pob)):
        a, b = ours.get(i), pob.get(i)
        if a and b:
            out["compared"] += 1
            if lines(a["text"]) != lines(b["text"]):
                row = {"id": i, "what": "text", "client": a["text"], "pob": b["text"]}
                out["wording" if meaning(a["text"]) == meaning(b["text"]) else "differences"].append(row)
            for key, name in (("ilvl", "item level"), ("affix", "name"), ("tags", "where it rolls")):
                if a[key] != b[key]:
                    out["differences"].append({"id": i, "what": name, "client": a[key], "pob": b[key]})
        elif b and b["tags"]:
            out["only_pob"].append({"id": i, "what": "only in Path of Building", "client": None, "pob": f"{b['text']} [{', '.join(b['tags'])}]"})
        elif a:
            out["only_client"][a["domain"]] = out["only_client"].get(a["domain"], 0) + 1
    return out


def explain(found: dict, known: dict[str, dict]) -> tuple[list[dict], list[str]]:
    """Give each difference its recorded reason; returns those without one, and the records nothing matched."""
    used = set()
    rows = found["differences"] + found["only_pob"]
    for row in rows:
        for key, entry in known.items():
            if re.fullmatch(key.replace("*", ".*"), row["id"]) and entry["what"] == row["what"]:
                row.update(right=entry["right"], why=entry["why"])
                used.add(key)
    return [r for r in rows if "why" not in r], sorted(set(known) - used)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", type=Path, default=DATA, help="folder with mods.jsonl (default data/item-mods)")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    found = compare(client(a.data), path_of_building())
    new, unused = explain(found, json.loads(KNOWN.read_text(encoding="utf-8")))
    if a.json:
        print(json.dumps({**found, "unexplained": [r["id"] for r in new], "unused_explanations": unused}, ensure_ascii=False, indent=1))
        return 1 if new else 0
    for row in new:
        print(f"UNEXPLAINED {row['id']}: {row['what']}\n  client: {row['client']}\n  PoB:    {row['pob']}")
    groups: dict[tuple, list[str]] = {}
    for row in found["differences"] + found["only_pob"]:
        if "why" in row:
            groups.setdefault((row["what"], row["right"], row["why"]), []).append(row["id"])
    for (what, right, why), ids in groups.items():
        print(f"known, {what}, right: {right}. {why}\n  {', '.join(ids[:4])}{f' and {len(ids) - 4} more' if len(ids) > 4 else ''}")
    for key in unused:
        print(f"explained in {KNOWN.name} but no longer different: {key}")
    print(f"{found['compared']} modifiers compared by id: {len(found['differences'])} differ, {len(found['wording'])} only in wording, "
          f"{len(found['only_pob'])} that can roll are only in Path of Building, {len(new)} of these unexplained. "
          f"Not in Path of Building: {', '.join(f'{n} {d}' for d, n in sorted(found['only_client'].items())) or 'none'}")
    return 1 if new else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
