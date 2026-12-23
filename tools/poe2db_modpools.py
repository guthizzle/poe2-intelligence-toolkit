#!/usr/bin/env python3
"""Snapshot poe2db's per-item-class modifier pools (the `#ModifiersCalc` view),
mainly for the spawn weights ("DropChance") that the RePoE export lacks.

Usage: python tools/poe2db_modpools.py [YYYY-MM-DD]

Reads https://poe2db.tw/us/Modifiers for every `<page>#ModifiersCalc` link, fetches
each page once (HTML cached, git-ignored, in vendor/poe2db/<date>/modcalc/), pulls
the `new ModsView({...})` JSON, and writes research/raw/<date>_poe2db-modpools.jsonl:
  line 1  _meta (date, source, page list)
  then    one line per page: page, opt (poe2db item class + tags), and per mod list
          (normal, corrupted, desecrated, essence, ...) the mods as poe2db shows them,
          with HTML stripped from the text.
Stdlib only. Sleeps 1 s between requests.
"""
from __future__ import annotations

import datetime as dt
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://poe2db.tw/us/"
KEEP = ("Name", "Code", "Level", "ModGenerationTypeID", "ModFamilyList", "DropChance", "type",
        "spawn_no", "fossil_no", "reqlvl")


def get(url: str, cache: Path) -> str:
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    req = urllib.request.Request(url, headers={"User-Agent": "poe2-intelligence-toolkit research script"})
    with urllib.request.urlopen(req, timeout=60) as r:
        text = r.read().decode("utf-8")
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(text, encoding="utf-8")
    time.sleep(1)
    return text


def plain(s) -> str:
    s = str(s).replace("<br/>", "\n").replace("<br>", "\n")
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s).replace("—", "-")


def modsview(page_html: str) -> dict | None:
    i = page_html.find("new ModsView(")
    if i < 0:
        return None
    obj, _ = json.JSONDecoder().raw_decode(page_html[i + len("new ModsView("):])
    return obj


def main() -> int:
    date = sys.argv[1] if len(sys.argv) > 1 else dt.date.today().isoformat()
    cache = ROOT / "vendor" / "poe2db" / date / "modcalc"
    index = get(BASE + "Modifiers", cache / "_Modifiers.html")
    pages = sorted({m.split("/")[-1] for m in re.findall(r'href="((?:/us/)?[^"#]+)#ModifiersCalc"', index)})
    out = ROOT / "research" / "raw" / f"{date}_poe2db-modpools.jsonl"
    rows = []
    for p in pages:
        mv = modsview(get(BASE + p, cache / f"{p}.html"))
        if not mv:
            print(f"no ModsView on {p}", file=sys.stderr)
            continue
        lists = {}
        for key, val in mv.items():
            if key in ("baseitem", "config", "gen", "opt") or not isinstance(val, list):
                continue
            mods = []
            for m in val:
                if not isinstance(m, dict):
                    continue
                rec = {k: m[k] for k in KEEP if k in m and m[k] not in ("", [], None)}
                rec["Name"] = plain(rec.get("Name", ""))
                rec["text"] = plain(m.get("str", ""))
                mods.append(rec)
            if mods:
                lists[key] = mods
        rows.append({"page": p, "url": BASE + p, "opt": mv.get("opt"), "gen": mv.get("gen"),
                     "base_tags": (mv.get("baseitem") or {}).get("tags"), "lists": lists})
    with out.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({"kind": "_meta", "retrieved": date, "source": BASE + "Modifiers",
                             "pages": [r["page"] for r in rows]}, ensure_ascii=False) + "\n")
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"wrote {out.relative_to(ROOT)}: {len(rows)} pages")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
