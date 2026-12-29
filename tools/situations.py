#!/usr/bin/env python3
"""One build measured the way it is played: standing still, moving, and from 5 metres away, beside the numbers as saved.

  python tools/situations.py <build.xml> [--loadout "<name>"] [--json]
  python tools/situations.py <new.xml> --was <old.xml> [--loadout "<name>"]     two files side by side, with what changed in %

PoB's saved numbers hold for one situation. A passive that counts "while moving", or on enemies "within 2 metres", looks as good
there as one that always works. Here each number is asked again with those settings turned, so a gain that goes away shows. It also
gives the damage of every skill the build links supports to, also those outside Full DPS, and the attribute passives on the tree.
In code: measure(pob, info) with the loadout open. The build is left as it was. PoB only: whether you stand still is not known to it.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pob_headless import Pob, PobError  # noqa: E402

FAR = 5   # metres
SITUATIONS = {
    "standing still": {"conditionMoving": False},
    "moving": {"conditionMoving": True},
    f"{FAR} m away": {"enemyDistance": FAR * 10},
}
WORTH_A_LOOK = 0.25   # a skill outside Full DPS is shown from this share of the main skill's damage


def hurts(row: dict | None) -> float:
    """A skill's damage a second, or that of one hit where PoB shows no rate."""
    return (row["hit_dps"] + row["dot_dps"] or row["hit"]) if row else 0.0


def linked(pob: Pob, main: str) -> list[str]:
    """Skills you use yourself that have supports, the main one first."""
    with_supports = {g["name"] for group in pob.describe()["groups"] if group["enabled"] and any(g.get("support") for g in group["gems"])
                     for g in group["gems"] if not g.get("support")}
    return list(dict.fromkeys([main, *(c["name"] for c in pob.costs() if not c["triggered"] and c["name"] in with_supports)]))


def measure(pob: Pob, info: dict) -> dict:
    """{"as saved" and each situation: PoB's numbers, "main", "skills": {name: damage}, "hit": of the main skill, "attribute_passives", "passives"}."""
    main = info["context"]["main_skill"]
    names = linked(pob, main)
    pob.watch(names)
    try:
        saved = pob.with_settings()
        rows = saved.pop("skills", None) or {}
        out = {"as saved": saved, **{name: pob.with_settings(inputs) for name, inputs in SITUATIONS.items()}}
        for name in SITUATIONS:
            out[name].pop("skills", None)
    finally:
        pob.watch()
    nodes = [n for n in pob.view()["nodes"] if not n.get("granted")]
    least = WORTH_A_LOOK * hurts(rows.get(main))
    return {**out, "main": main, "hit": (rows.get(main) or {}).get("hit", 0.0),
            "skills": {n: d for n in names if n != main and (d := hurts(rows.get(n))) > least},
            "attribute_passives": sum(bool(n.get("attribute")) for n in nodes), "passives": sorted(n["id"] for n in nodes)}


def at(path: Path, loadout: str | None = None) -> dict:
    with Pob() as pob:
        info = pob.load(path)
        if loadout:
            info = pob.loadout(loadout)
        return measure(pob, info)


def table(now: dict, was: dict | None = None) -> str:
    def cell(value: float, old: float | None) -> str:
        return f"{value:,.0f}" + (f" ({100 * (value / old - 1):+.1f}%)" if old else "")
    lines = [f"{'':16}{'damage a second':>26}{'effective life':>24}"]
    for name in ("as saved", *SITUATIONS):
        lines.append(f"{name:16}" + "".join(f"{cell(now[name][k], was and was[name][k]):>{w}}" for k, w in (("dps", 26), ("ehp", 24))))
    lines.append(f"\nOne hit of {now['main']}: {cell(now['hit'], was and was['hit'])}. Attribute passives: {now['attribute_passives']}" + (f" ({was['attribute_passives']} before)" if was else ""))
    for name, d in now["skills"].items():
        lines.append(f"{name}, with its own supports: {cell(d, was and was['skills'].get(name))}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--was", type=Path, help="the file to compare with, same loadout")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    now, was = at(a.build, a.loadout), at(a.was, a.loadout) if a.was else None
    print(json.dumps({"now": now, "was": was}, indent=1) if a.json else table(now, was))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        try:
            sys.exit(main())
        except PobError as e:
            sys.exit(str(e))
