#!/usr/bin/env python3
"""How many ladder characters wear a rare base: the demand side of a craft.

  python tools/wearers.py "Greatsword" "Dreaming Quarterstaff"     wearers of each base, and of all rares of its kind
  python tools/wearers.py --kind Crossbow                          the most worn rare bases of one kind

Counts come from the newest research/raw/*_poe-ninja-base-usage.json (R-0043: level 90+ characters, softcore).
They show who could buy, not who is buying today, and a wearer may already own a better one. A kind's list
can include the character's other weapon set, so a base is only counted under its own kind. Stdlib only.
"""
from __future__ import annotations

import argparse
import json

import paths

RAW = (paths.ROOT / "research" / "raw", paths.private("raw"))


def load() -> tuple[str, dict]:
    """(day, counts) of the newest capture; blank when this copy has none."""
    path = max((p for folder in RAW for p in folder.glob("*_poe-ninja-base-usage.json")), key=lambda p: p.name, default=None)
    if path is None:
        return "", {}
    return path.name[:10], json.loads(path.read_text(encoding="utf-8"))


def worn(data: dict, kind: str, bases: list[str]) -> tuple[int, int]:
    """Wearers of these rare bases together, and of every rare of the kind."""
    d = data[f"Rare {kind}"]
    return sum(d["m"].get(b, 0) for b in bases), d["tot"]


def column(data: dict, craft: dict) -> str:
    """'base/kind' wearers for a craft's "worn" field, or '-' when it has none."""
    w = craft.get("worn") if data else None
    return "{:,}/{:,}".format(*worn(data, w["kind"], w["bases"])) if w else "-"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", nargs="*")
    ap.add_argument("--kind")
    a = ap.parse_args()
    if not a.base and not a.kind:
        ap.error("name a base or --kind")
    day, data = load()
    if not data:
        raise SystemExit("this copy has no ladder counts, so demand can't be read from it")
    kinds = [k[5:] for k in data if k.startswith("Rare ")]
    print(f"rare items worn by ladder characters, {day}")
    if a.kind:
        if a.kind.lower().startswith("jewel"):
            raise SystemExit("jewels aren't in these counts: python tools/top_gear.py lines Jewel counts them on the top characters read")
        if a.kind not in kinds:
            ap.error(f"no kind {a.kind!r}; have: {', '.join(kinds)}")
        d = data[f"Rare {a.kind}"]
        print(f"{'all ' + a.kind:28}{d['tot']:>8,}")
        for base, n in sorted(d["m"].items(), key=lambda x: -x[1])[:15]:
            print(f"{base:28}{n:>8,}")
    for base in a.base:
        n, kind = max((data[f"Rare {k}"]["m"].get(base, 0), k) for k in kinds)
        print(f"{base:28}{n:>8,}  of {data[f'Rare {kind}']['tot']:,} rare {kind}" if n else f"{base:28}  not worn, or misspelled")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
