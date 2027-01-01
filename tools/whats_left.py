#!/usr/bin/env python3
"""What a build still lacks before the owner may be given its numbers, in the order to do it. build_check.py and quick_build.py end with it (decision 0071).

  python tools/whats_left.py "<build - dev.xml>"
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import receipt  # noqa: E402

LIST = "shopping-list.md"


def left(file: Path, names: list[str] | None = None, failed: int | None = None) -> list[str]:
    """What is missing before this build is finished, in the order to do it. names: its loadouts. failed: the check's open faults, when it has just run."""
    import build_place
    import build_stages
    import ingame_build
    import jobs
    import last_read
    import review_causes
    out = []
    if failed is None:
        out += [] if receipt.beside(file).exists() else ["the build check: python tools/build_check.py"]
    elif failed:
        out.append(f"{failed} failed checks: mend each, or give its reason with a source")
    if at := build_place.wrong(file):
        out.append(f"its place: {at}. build_place.py where says the folder and name")
    if names and len(names) < 3 and (why := review_causes.idea(base_ := ingame_build.base_name(file), (jobs.current() or {}).get("id"))):
        out.append(f"the idea, before its other stages are made ({why}): last_read.py pack concept \"{base_}\" --show \"{file.name}\" --message <the nine lines>. A fresh agent plays it second by second")
    have = {s.id for n in names or [] if (s := build_stages.named(n))}
    if names and (gone := [s.name for s in build_stages.stages() if s.id not in have]):
        out.append(f"{len(gone)} of {len(build_stages.stages())} stages ({', '.join(gone)}): make_build.py makes them from one plan. Asked for one loadout only? Say which stages it lacks")
    base = ingame_build.base_name(file)
    if not ingame_build.rivals(file.parent, base):
        out.append("the in-game .build file: " + ("quick_build.py files" if names and len(names) == 1 else "\"in_game\" in the plan, or ingame_build.py"))
    if not (file.parent / LIST).exists():
        out.append("the shopping list with its price: shopping_list.py")
    _, unread = last_read.standing("build", file, None)
    if unread:
        out.append(f"a fresh agent who reads it as the owner will ({unread}): last_read.py pack build")
    if why := receipt.problem(file):
        out.append(f"the receipt ({why}): task.py finish build")
    return out


def after_check(file: Path, r: dict, whole: bool = True) -> str:
    """What stands under a build check: whether these numbers may be given to anyone, and what is left to do."""
    bad = sum(f["level"] == "fail" and not f["reason"] for f in r["findings"])
    todo = left(file, [x["loadout"] for x in r["loadouts"]] if whole else None, bad)
    if not todo:
        return "Finished: its receipt is valid for this very file."
    warns = sum(f["level"] == "warn" and not f["reason"] for f in r["findings"])
    todo[:0] = [f"{warns} warnings: mend each, or tell the owner about it in plain words. A minimum it misses, damage nobody has proven and life that never comes back are for them to judge, so they have to hear it"] if warns else []
    return ("\nNOT FINISHED. Whoever gets a number of it before this list is empty is told that it is unchecked, and what fails:\n" + "\n".join(f"  {n}. {x}" for n, x in enumerate(todo, 1)))


def main() -> int:
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
        print(__doc__)
        return 2
    import make_build
    file = Path(sys.argv[1])
    todo = left(file, [x["name"] for x in make_build.plan_of(file)["loadouts"]] if file.suffix == ".xml" else None)
    print("\n".join(f"{n}. {x}" for n, x in enumerate(todo, 1)) or "Nothing: finished.")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
