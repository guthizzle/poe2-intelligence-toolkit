#!/usr/bin/env python3
"""The stages every build is made in, and what a character has at a level: quest points, resistance penalty.

  python tools/build_stages.py            the stages, first to last, and what comes at which level
  python tools/build_stages.py 43         one level: its stage, passive points and resistance penalty

A stage is 20 levels up to 80, then maps by tier. A loadout's name begins with its stage's and holds the level it is judged at: "Levels 20-40 (lvl 40)", "Full juice
(lvl 95)". Older names ("Act 3 (lvl 40)", "Endgame (lvl 96)") still work: their level says the stage. Facts: data/build-stages/. Agents: `get_build_stages`.
"""
from __future__ import annotations

import argparse
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402
import db  # noqa: E402

MAPS = 65                # the level at which every quest reward is in and maps begin
LATE = 90                # from here on an older name means a finished build
OLD = re.compile(r"\bacts?\b|early maps|midgame|endgame", re.I)


class Stage(NamedTuple):
    id: str
    name: str
    from_level: int
    to_level: int
    level: int
    boss: str
    about: str


@lru_cache(None)
def stages() -> tuple[Stage, ...]:
    return tuple(Stage(*(int(v) if "level" in k else v for k, v in r.items())) for r in db.rows(datasets.DATA / "build-stages" / "stages.tsv"))


@lru_cache(None)
def steps() -> tuple[tuple[int, int, int], ...]:
    """(level, quest points, resistance penalty), first to last."""
    return tuple(tuple(int(v) for v in r.values()) for r in db.rows(datasets.DATA / "build-stages" / "steps.tsv"))


def _at(level: float) -> tuple[int, int, int]:
    return next(s for s in reversed(steps()) if level >= s[0] or s[0] == 1)


def quest_points(level: float) -> int:
    return _at(level)[1]


def points(level: int) -> int:
    """Passive points with every quest reward, ascendancy points left out."""
    return level - 1 + quest_points(level)


def penalty(level: float) -> int:
    return _at(level)[2]


def named(title: str) -> Stage | None:
    """The stage a loadout's name begins with, or None for an older name."""
    said = re.sub(r"\s*(?:-|–|to)\s*", "-", title.strip().lower())
    return next((s for s in stages() if re.match(re.escape(s.name.lower()) + r"(?!\w|-)", said)), None)


def of(title: str, level: int) -> Stage:
    """The stage of a loadout: what its name says, else what its level and an older name mean."""
    if s := named(title):
        return s
    if level < LATE and not re.search(r"endgame|high invest|super|bossing", title, re.I):
        return next(s for s in stages() if level <= s.to_level)
    return next(s for s in stages() if s.id == ("super" if re.search(r"super", title, re.I) else "full-juice"))


def early(title: str, level: int) -> bool:
    """Whether a loadout comes before the map tiers, where the minimums for best gear say nothing."""
    return of(title, level).to_level <= 80


def boss(title: str, level: int, preset: str = "") -> dict | None:
    """The boss a loadout is judged against, with its `preset` and whether it is the stage's `own`: that of its stage, or the one asked for. None in the campaign."""
    import juice_boss
    if level < MAPS:
        return None
    usual = of(title, level).boss or stages()[3].boss
    return {**juice_boss.build_boss(juice_boss.PRESETS[preset or usual], "expected"), "preset": preset or usual, "own": preset in ("", usual)}


def title(stage: str, level: int | None = None) -> str:
    """A loadout's name for a stage, given by id or name."""
    s = next((s for s in stages() if stage.strip().lower() in (s.id, s.name.lower())), None)
    if not s:
        raise SystemExit(f"no stage is called {stage!r}. The stages: {', '.join(s.id for s in stages())}")
    return f"{s.name} (lvl {level or s.level})"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("level", nargs="?", type=int)
    a = ap.parse_args()
    if a.level:
        if not 1 <= a.level <= 100:
            ap.error("a level is 1 to 100")
        print(f"level {a.level}: {of('', a.level).name}; {points(a.level)} passive points, {quest_points(a.level)} of them from quests; {penalty(a.level)}% to fire, cold and lightning resistance")
        return 0
    for s in stages():
        print(f"{title(s.id):28} {s.about}" + (f"; judged against the boss {s.boss}" if s.boss else ""))
    print("\nfrom level: " + "; ".join(f"{lv}: {q} quest points, {p}% resistance" for lv, q, p in steps()))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
