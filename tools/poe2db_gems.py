#!/usr/bin/env python3
"""Gems of the current patch that Path of Building lacks, as poe2db.tw shows them.

  python tools/poe2db_gems.py [--again]      read the pages and say what is on them; --again fetches them anew

gem_catalogue.py puts them in the gem table. Which gems: data/skill-gems-1_0/not-in-pob.tsv, one a line; add a new gem there
until PoB has it. Pages are kept in vendor/poe2db-gems/ (not in Git). Without a network the gems keep an empty row that says so.
"""
from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "data" / "skill-gems-1_0" / "not-in-pob.tsv"
KEPT = ROOT / "vendor" / "poe2db-gems"
SITE = "https://poe2db.tw/us/"
COLOURS = {"Str": "red", "Dex": "green", "Int": "blue"}


def wanted() -> list[dict[str, str]]:
    """The gems to read: name, page, kind, source."""
    head, *rows = [line.split("\t") for line in LIST.read_text(encoding="utf-8").splitlines() if line] if LIST.exists() else [[]]
    return [dict(zip(head, r)) for r in rows]


def plain(piece: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", " / ", piece)))).strip()


def at_end(text: str, last: bool) -> str:
    """A line with (12—79) ranges at the first or the twentieth level."""
    return re.sub(r"\(([\d.]+)[—–-]([\d.]+)\)", lambda m: m[2 if last else 1], text)


def read(page: str) -> dict | None:
    """What the gem's own box on a page says, or None when there is no such box."""
    start = page.find('<div class="property">')
    if start < 0:
        return None
    box = page[start:]
    box = box[:box.find("default fst-italic")]
    said = [plain(x) for x in re.findall(r'<div class="property">(.*?)</div>', box, re.S)]
    named = dict(x.split(": ", 1) for x in said if ": " in x)
    asks = plain((re.search(r'<div class="requirements">(.*?)</div>', box, re.S) or ["", ""])[1])
    body, _, better = box.partition("Additional Effects From Quality")
    lines, quality = ([plain(x) for x in re.findall(r'<div class="\w*[mM]od">(.*?)</div>', part, re.S) if "secondary" not in x] for part in (body, better))
    first = {k: at_end(v, False) for k, v in named.items()}
    tier = re.match(r"\d+", named.get("Tier", ""))
    top = 20 if any("—" in x for x in [*lines, *named.values()]) else 1
    text = re.search(r'<div class="secDescrText">(.*?)</div>', box, re.S)
    share = re.search(r"\(?([\d.]+)(?:[—–-]([\d.]+)\))?%", named.get("Attack Damage", ""))
    return {"tags": next((x for x in said if ": " not in x and "," in x), ""), "tier": tier[0] if tier else "", "family": first.get("Category", ""),
            "colour": next((c for k, c in COLOURS.items() if k in asks), "white"), "max_level": top,
            "cost": f"{named['Cost Multiplier']} cost multiplier" if "Cost Multiplier" in named else "",
            "spirit": named.get("Reservation", ""), "description": plain(text[1]) if text else "",
            "multiplier": [round(float(x) / 100, 4) for x in (share[1], share[2] or share[1])] if share else ["", ""],
            "stats": {n: [at_end(x, n > 1) for x in lines] for n in dict.fromkeys((1, top))},
            "quality": [at_end(x, True) for x in quality]}


def fetch(name: str, again: bool = False) -> str | None:
    file = KEPT / f"{name}.html"
    if again or not file.exists():
        got = subprocess.run(["curl", "-sSfL", "--max-time", "40", SITE + name], capture_output=True, text=True, encoding="utf-8")
        if got.returncode or "<html" not in got.stdout:
            return file.read_text(encoding="utf-8") if file.exists() else None
        KEPT.mkdir(parents=True, exist_ok=True)
        file.write_text(got.stdout, encoding="utf-8")
    return file.read_text(encoding="utf-8")


def gems(again: bool = False) -> list[dict]:
    """Every wanted gem with what its page says; one that couldn't be read has no `stats`."""
    out = []
    for g in wanted():
        page = fetch(g["page"], again)
        out.append(g | ((read(page) if page else None) or {}))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--again", action="store_true", help="fetch the pages anew")
    missing = 0
    for g in gems(ap.parse_args().again):
        if "stats" not in g:
            missing += 1
            print(f"{g['name']}: {SITE}{g['page']} couldn't be read", file=sys.stderr)
            continue
        print(f"{g['name']} ({g['kind']}, {g['colour']}, {g['tags']}): {g['description']}")
        for n, lines in g["stats"].items():
            print("\n".join([f"  level {n}:", *(f"    {x}" for x in lines)]))
    return 1 if missing else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
