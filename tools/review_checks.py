"""Faults that reviewers found by hand once, as checks of build_check.py, so that they can't come back.

  weapon-sets     two weapon sets in use, one with fewer passives of its own than the other: those points are free and left unspent
  full-dps-sets   Full DPS adds up skills that are tied to different weapon sets, so they are never used at once
  owned-better    gear the player owns that clearly beats what is worn (owned_better.py)
  respec-order    a campaign stage that gives passives back in no order that keeps the worn gear's attributes (respec_order.py)
  detour          its price in points, which a reason for keeping it has to state

Each function adds to the findings it is given, and works from PoB's view of a loadout or from the tools above.
"""
from __future__ import annotations

from pathlib import Path

import owned_better
import respec_order
import small_passives
from pob_headless import Pob, PobError


def weapon_sets(name: str, view: dict, out) -> None:
    p, worn = view["points"], {i["slot"] for i in view["items"]}
    one, two = p["set1"], p["set2"]
    if one != two and "Weapon 1 Swap" in worn and "Weapon 1" in worn:
        few, n = (1, two - one) if one < two else (2, one - two)
        out.add("weapon-sets", "fail", name, f"weapon set {few} has {n} passive{'s' * (n > 1)} fewer of its own than the other set. What one set takes of its own, the other may take too at no cost, "
                f"so {n} point{'s are' if n > 1 else ' is'} unspent there", "PoB result")


def full_dps(name: str, view: dict, use: dict, lasting, out) -> None:
    """use: Pob.skill_use(). lasting(skill): whether it goes on working while the other set is out, such as a minion or a persistent skill."""
    works: dict[str, set[int]] = {}
    for s in use["skills"]:
        ticked = use["groups"][s["group"] - 1]
        works.setdefault(s["name"], set()).update(n for n in (1, 2) if ticked[f"set{n}"])
    rows = [(s["name"], s["dps"] * (s.get("count") or 1), min(works[s["name"]])) for s in view["sources"] if len(works.get(s["name"], ())) == 1 and s["dps"] > 0 and not lasting(s["name"])]
    if len({n for *_, n in rows}) == 2:
        sums = {n: sum(d for _, d, m in rows if m == n) for n in (1, 2)}
        rest = sum(s["dps"] * (s.get("count") or 1) for s in view["sources"]) - sum(sums.values())
        out.add("full-dps-sets", "fail", name, "Full DPS adds up skills of both weapon sets, and only one set is out at a time: "
                + "; ".join(f"set {n}: {', '.join(x for x, _, m in rows if m == n)}, {sums[n]:,.0f}" for n in (1, 2))
                + f". The number to quote is {max(sums.values()) + rest:,.0f}: tick one set's skills only, or say how long each is used", "PoB result and the file")


def owned(pob: Pob, name: str, info: dict, view: dict, out) -> None:
    for b in owned_better.find(pob, info, view):
        out.add("owned-better", "fail", name, f"the player owns {b.says()}", "PoB result with the owned item in (tools/owned_better.py)", b.slot)


def respecs(pob: Pob, path: Path, pairs: list[tuple[str, str]], level_of, out) -> None:
    """pairs: (stage, the stage after it that gives passives back)."""
    for was, to in pairs:
        try:
            p = respec_order.plan(pob, path, to, path, was, level_of(to))
        except respec_order.NoOrder as e:
            out.add("respec-order", "fail", to, f"from '{was}': {e}", "tools/respec_order.py")
            continue
        except PobError as e:
            out.add("respec-order", "warn", to, f"from '{was}', the order can't be worked out: {e}", "tools/respec_order.py")
            continue
        if p.faults:
            out.add("respec-order", "fail", to, f"from '{was}', no order keeps the worn gear's attributes: " + "; ".join(p.faults[:3]), "PoB result after each step (tools/respec_order.py)")
        elif p.gear:
            out.add("respec-order", "info", to, f"from '{was}', {p.gear}", "PoB result after each step (tools/respec_order.py)")


def detour_price(on: small_passives.OnBuild, spared: int) -> tuple[str, str]:
    """(what the spared points would buy, in words, what a reason for keeping the longer way has to say)."""
    bar, cluster = small_passives.best_cluster(on.scores, on.tree, on.offers())
    said = f"costs {spared} point{'s' * (spared != 1)}"
    return f"keeping it {said}" + (f", worth about {spared * bar:.1f}% damage at the {bar:.1f} a point the best cluster in reach gives ({on.big(cluster)})" if cluster and bar > 0 else ""), said
