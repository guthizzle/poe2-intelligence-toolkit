#!/usr/bin/env python3
"""Do the notes, the reply and the gem labels of a build tell the numbers the build has?

  python tools/text_numbers.py <build.xml> [--reply <message.md>]

They are written one by one, and one is forgotten when the build changes. Each loadout is measured in PoB, then:
  table   a row of a table in the notes or the reply that names a loadout (its name, level or map tier), under a heading this tool knows
          (PoB, Effective life, Mana, Biggest physical hit): the number has to be PoB's, rounded as it is written
  label   a gem label that says how much Spirit is left: it has to be the Spirit that is free
  tables  the same row under the same heading in both the notes and the reply: the same words
last_read.py packs no build for its reader while one of these differs. Numbers inside sentences aren't read: reread those yourself. Stdlib only.
"""
from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pob_headless import Pob, level_in  # noqa: E402

HEADINGS = (("dps", r"\bpob\b|path of building"), ("ehp", r"effective life"), ("phys_max_hit", r"physical hit"), ("mana", r"^(maximum )?mana$"))
UNIT = {"": 1, "k": 1e3, "m": 1e6, "b": 1e9}
NUMBER = re.compile(r"^(?:about )?([\d,]+(?:\.\d+)?) ?([KMB]?)$", re.I)
SPIRIT = re.compile(r"(\d+) Spirit (?:is )?left\b", re.I)
COLOUR = re.compile(r"\^(?:x[0-9A-Fa-f]{6}|\d)")


def cells(line: str) -> list[str]:
    line = COLOUR.sub("", line).strip()
    return [x.strip(" *") for x in (line.strip("|").split("|") if "|" in line else re.split(r"\s{2,}", line))]


def tables(text: str) -> list[tuple[str, dict[str, str]]]:
    """(row, {heading: cell}) of every table, drawn with bars or with spaces."""
    out, head = [], []
    for line in text.splitlines():
        row = cells(line)
        if len(row) < 3 or len(row) != len(head) and not any(re.search(w, x, re.I) for x in row for _, w in HEADINGS):
            head = []
        elif not head:
            head = row
        elif not set("".join(row)) <= set("-: "):
            out.append((row[0], dict(zip(head[1:], row[1:]))))
    return out


def loadout_of(row: str, names: list[str]) -> str | None:
    """The loadout a row speaks of: its level, the end of its map tiers, or the shortest name that holds all its words."""
    if re.fullmatch(r"(?:level |lvl )?\d+", row, re.I):
        found = [n for n in names if level_in(n) == int(re.search(r"\d+", row)[0])]
        return found[0] if len(found) == 1 else None
    if tier := re.fullmatch(r"tiers? (?:\d+(?:-| to ))?(\d+)", row, re.I):
        return next((n for n in names if re.match(rf"tiers \d+-{tier[1]}\b", n, re.I)), None)
    words = set(re.findall(r"[a-z]+", row.lower()))
    found = [n for n in names if words and words <= set(re.findall(r"[a-z]+", n.lower()))]
    return min(found, key=len) if found else None


def same(told: str, real: float) -> bool | None:
    """Whether a cell tells this number as far as it is written out. None: it is no single number."""
    m = NUMBER.match(told)
    if not m:
        return None
    digits, unit = m[1].replace(",", ""), UNIT[m[2].lower()]
    step = unit / 10 ** len(digits.partition(".")[2])
    if step == 1:       # 32,700 is rounded to hundreds
        step = 10 ** min(len(digits) - len(digits.rstrip("0")), max(len(digits) - 2, 0))
    return abs(float(digits) * unit - real) <= step * 0.51


def differ(measured: dict[str, dict], notes: str, reply: str, labels: dict[str, list[str]]) -> list[str]:
    out, told = [], {}
    for where, text in (("notes", notes), ("reply", reply)):
        for row, line in tables(text):
            name = loadout_of(row, list(measured))
            for heading, cell in line.items():
                key = next((k for k, w in HEADINGS if re.search(w, heading, re.I)), None)
                if name and key and same(cell, measured[name].get(key) or 0) is False:
                    out.append(f"table: the {where} give {name} {cell} under \"{heading}\", PoB gives {measured[name].get(key) or 0:,.0f}")
                before = told.setdefault((name or row.lower(), heading.lower()), (where, cell))
                if before[0] != where and before[1] != cell:
                    out.append(f"tables: {name or row}, \"{heading}\": {before[1]} in the {before[0]}, {cell} in the {where}")
    for name, texts in labels.items():
        for text in texts:
            for m in SPIRIT.finditer(text):
                if abs(int(m[1]) - (free := measured[name].get("spirit_unreserved") or 0)) >= 1:
                    out.append(f"label: {name}: \"{m[0]}\", and {free:.0f} is free")
    return list(dict.fromkeys(out))


def check(build: Path, reply: str = "") -> list[str]:
    measured, labels = {}, {}
    with Pob() as pob:
        pob.load(build)
        for name in pob.loadouts():
            measured[name] = pob.loadout(name)["base"]
            labels[name] = [g["label"] for g in pob.view()["groups"] if g.get("label") and g.get("enabled", True)]
    return differ(measured, ET.parse(build).getroot().findtext("Notes") or "", reply, labels)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("build", type=Path)
    p.add_argument("--reply", type=Path)
    a = p.parse_args()
    found = check(a.build, a.reply.read_text(encoding="utf-8") if a.reply else "")
    print("\n".join(found) or "the tables and labels tell the build's own numbers")
    return bool(found)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
