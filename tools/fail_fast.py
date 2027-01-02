#!/usr/bin/env python3
"""Can this draft still become a build? The checks in the order of what they cost, stopping at the first group that fails.

  python tools/fail_fast.py <draft.xml> [--loadout "<name>"]      about a minute; run it on the first draft, before any long search
  python tools/fail_fast.py <draft.xml> --all                     every group, also after one that failed

  exists   a gem, item, passive or anoint this character can't have (obtainable.py, affix_check.py): seconds
  legal    points, requirements, weapons, supports that can't work (build_check.py)
  fight    mana, charges, states and rules the damage rests on, played out with the boss hitting back
  plays    clear, travel, buttons, flasks, standing still, and the owner's minimums
  rest     everything else that stops a first read of a draft (review_checks.DRAFT)

It has no rules of its own: each finding is another tool's, sorted here (GROUPS). The minimums of a draft may still be out of reach before its
search: read them as the distance to go, and ask whether anything known closes it. A pass only says that nothing known rules the draft out.
Exit code 0: nothing stops it. 1: a group failed.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import affix_check
import obtainable
import review_checks

GROUPS = {   # group -> the checks of build_check.py in it, by the first part of their id; what no group names is in "rest"
    "legal": {"class", "level", "attribute", "hands", "locked", "disconnected", "not-in-build", "reward-twice", "not-in-game", "not-to-be-had", "item", "points", "spirit", "weapon", "blocked-support",
              "doubled-gem", "cost", "unknown-passive", "no-choice", "charm-slots", "banner-set"},
    "fight": {"mana", "shield-fuel", "shield-mana", "life", "charges", "condition", "on-a-guess", "no-recovery", "rests-on", "short-aura", "ailment-trigger", "ailment-wait", "hit-rate", "fires-too-fast", "hidden-cooldown",
              "full-dps-sets", "mark-crit", "custom-modifier", "boss-time", "flask-pressed"},
    "plays": {"clear", "travel-speed", "slow-while-using", "swap-key", "button", "owner-bar", "resistance", "chaos-resistance", "rarity", "set-defence"}}
ORDER = ("exists", "legal", "fight", "plays", "rest")


def group_of(ident: str) -> str:
    check = ident.split("@")[0].split(":")[0]
    return next((g for g, checks in GROUPS.items() if check in checks), "rest")


def sort_out(findings: list[dict]) -> dict[str, list[str]]:
    """{group: what stops a draft there}, from build_check.py's findings."""
    out: dict[str, list[str]] = {g: [] for g in ORDER}
    for f in review_checks.unsettled(findings, review_checks.DRAFT | {"mana"}):
        out[group_of(f["id"])].append(f"{f['id'].split('@')[0]}: {f['what']}")
    return out


def exists(path: Path) -> list[str]:
    """What no character, or not this one, can have. Needs no Path of Building."""
    found = [": ".join(k[1:]) for k in obtainable.check_file(path) if k[0] == "FAIL"]
    found += [f"{thing}: {why}" for thing, why in obtainable.wrong_class(path)]
    return found + [f"{name}: {why}" for level, name, why in affix_check.check_xml(path) if level == "FAIL"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--all", action="store_true", help="go on after a group that fails")
    a = ap.parse_args()
    failed: list[str] = []

    def told(group: str, what: list[str]) -> bool:
        """Says how this group went. Whether to stop here."""
        print(f"{group:8}{'FAILS, ' + str(len(what)) if what else 'nothing found'}", flush=True)
        for line in what:
            print("    " + (line if len(line) <= 300 else line[:297] + "..."))
        if what:
            failed.append(group)
        return bool(what) and not a.all

    stop = told("exists", exists(a.build))
    if not stop:
        import build_check   # slow to read, and a draft that can't exist needs none of it
        groups = sort_out(build_check.check(a.build, a.loadout)["findings"])
        for group in ORDER[1:]:
            if stop := told(group, groups[group]):
                break
    print(f"STOPS AT {failed[0]}: change the idea or mend that before any search" + ("" if a.all else "; what comes after it wasn't shown (--all)") if failed
          else "Nothing known rules this draft out. That isn't a pass: build_check.py and the readers come later")
    return 1 if failed else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
