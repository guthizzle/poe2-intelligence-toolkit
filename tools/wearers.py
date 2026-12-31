#!/usr/bin/env python3
"""How many ladder characters wear a rare base: the demand side of a craft.

  python tools/wearers.py "Greatsword" "Dreaming Quarterstaff"     wearers of each base, and of all rares of its kind
  python tools/wearers.py --kind Crossbow                          the most worn rare bases of one kind

Counts come from the records database (worn_look, read by tools/top_gear.py), each with its day and the least level counted. A capture names
only the most worn bases of a kind, so a base it leaves out has its count from the last capture that names it. They show who could buy, not
who is buying today, and a wearer may already own a better one. A kind's list can include the character's other weapon set, so a base counts
under the kind that wears it most. Stdlib only.
"""
from __future__ import annotations

import argparse

import records


def counts() -> list[dict]:
    """Every count of a kind of rare: {"kind", "day", "level", "total", "bases": {base: wearers}}, the newest first."""
    con = records.connect("top-gear")
    out = {(save, line): {"kind": item, "day": day, "level": level, "total": total, "bases": {}} for save, line, item, day, level, total in con.execute(
        "select save, line, item, day, level, characters from worn_look where what = 'worn' and coalesce(base, '') = '' order by day desc, save desc")}
    for save, line, base, n in con.execute("select save, line, name, characters from worn_count where kind = 'base' order by characters desc"):
        if (save, line) in out:
            out[save, line]["bases"][base] = n
    return list(out.values())


def of_base(base: str, found: list[dict] | None = None) -> dict | None:
    """The newest count that names this base, under the kind that wears it most: {"n", "kind", "total", "day", "level"}. None when none does."""
    named = [c for c in (counts() if found is None else found) if base in c["bases"]]
    named = [c for c in named if c["day"] == named[0]["day"]]
    best = max(named, key=lambda c: c["bases"][base], default=None)
    return best and {"n": best["bases"][base], **{k: best[k] for k in ("kind", "total", "day", "level")}}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", nargs="*")
    ap.add_argument("--kind")
    a = ap.parse_args()
    if not a.base and not a.kind:
        ap.error("name a base or --kind")
    found = counts()
    if not found:
        raise SystemExit("this copy has no ladder counts, so demand can't be read from it")
    if a.kind:
        if a.kind.lower().startswith("jewel"):
            raise SystemExit("jewels aren't in these counts: python tools/top_gear.py lines Jewel counts them on the top characters read")
        c = next((c for c in found if c["kind"].lower() == a.kind.lower()), None)
        if not c:
            ap.error(f"no kind {a.kind!r}; have: {', '.join(sorted({c['kind'] for c in found}))}")
        print(f"rare items worn by ladder characters of level {c['level']}+, {c['day']}\n{'all ' + c['kind']:28}{c['total']:>8,}")
        for base, n in list(c["bases"].items())[:15]:
            print(f"{base:28}{n:>8,}")
    for base in a.base:
        c = of_base(base, found)
        print(f"{base:28}{c['n']:>8,}  of {c['total']:,} rare {c['kind']}, level {c['level']}+, {c['day']}" if c else f"{base:28}  in no count: hardly worn, or misspelled")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
