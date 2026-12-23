#!/usr/bin/env python3
"""Scan every item-class modifier list on poe2db.tw for mods matching a regex.

Usage:
  python tools/poe2db_modscan.py SLUG REGEX [--date YYYY-MM-DD] [--refetch]

Example:
  python tools/poe2db_modscan.py poison '(?i)poison'

Reads https://poe2db.tw/us/Modifiers, follows every "<class>#ModifiersCalc"
link (weapons, armour by attribute, jewellery, jewels, flasks, charms,
relics, tablets, waystones...), and pulls the `new ModsView({...})` JSON
each page embeds. That JSON holds only the mods that can roll on that class,
grouped by source: normal (regular prefixes/suffixes), essence,
perfect_essence, desecrated, corrupted, corruption_upgrade, socketable
(runes, soul cores, idols), bonded, decay/marksman/... (league crafts).

Writes research/raw/<date>_poe2db-mods-<SLUG>.jsonl: one object per
(mod text, group, name), listing every class page it appears on. A mod that
is absent from every page cannot roll on any item class in poe2db's data.
HTML is cached in vendor/poe2db/<date>/mods/ (git-ignored).

Needs network access to poe2db.tw. Stdlib only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from poe2db_uniques import ROOT, Fetcher  # noqa: E402


def clean(s: str) -> str:
    s = re.sub(r"<[^>]+>", " ", str(s))
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def mods_view(page_html: str) -> dict:
    i = page_html.find("new ModsView(")
    if i < 0:
        return {}
    obj, _ = json.JSONDecoder().raw_decode(page_html[i + len("new ModsView("):])
    return obj


def main() -> int:
    ap = argparse.ArgumentParser(description="Scan poe2db item-class modifier lists for a regex.")
    ap.add_argument("slug")
    ap.add_argument("regex")
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--refetch", action="store_true")
    a = ap.parse_args()
    slug, rx, date = a.slug, re.compile(a.regex), a.date
    f = Fetcher(ROOT / "vendor" / "poe2db" / date / "mods", a.refetch)

    index = f.get("Modifiers") or ""
    pages = sorted(set(re.findall(r'href="(?:/us/)?([^"#]+)#ModifiersCalc"', index)))
    print(f"{len(pages)} modifier pages", file=sys.stderr)

    found: dict[tuple, dict] = {}
    scanned = 0
    for page in pages:
        obj = mods_view(f.get(page) or "")
        if not obj:
            print(f"  no ModsView: {page}", file=sys.stderr)
            continue
        scanned += 1
        for group, mods in obj.items():
            if not isinstance(mods, list):
                continue
            for m in mods:
                if not isinstance(m, dict):
                    continue
                text = clean(m.get("str", ""))
                if not rx.search(text):
                    continue
                key = (group, clean(m.get("Name", "")), text)
                row = found.setdefault(key, {
                    "group": group, "name": key[1], "text": text,
                    "level": m.get("Level"), "drop_chance": m.get("DropChance"),
                    "spawn_tags": m.get("spawn_no") or [], "families": m.get("ModFamilyList") or [],
                    "pages": [],
                })
                row["pages"].append(page)

    out = ROOT / "research" / "raw" / f"{date}_poe2db-mods-{slug}.jsonl"
    with out.open("w", encoding="utf-8") as fh:
        for key in sorted(found):
            fh.write(json.dumps(found[key], ensure_ascii=False) + "\n")
    print(f"scanned {scanned}/{len(pages)} pages, {len(found)} matching mods -> {out.relative_to(ROOT)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
