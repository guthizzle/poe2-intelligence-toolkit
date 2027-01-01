#!/usr/bin/env python3
"""Where a build's files go, in the private folder, in the player's Path of Building and in the game, and which of ours lie in the wrong place.

  python tools/build_place.py where "<build, or its file>"      the folder and name for each of its files, from its class and status
  python tools/build_place.py check [--pc <list>] [--moves]     files in the wrong place. Private folder only, or with --pc also the player's computer

<list> is a text file, one line a file, made on the computer in the folder that holds both (the md5 tells our untouched copies from files the player changed):
  (cd "<Builds>"; find . -type f -exec md5sum {} +) | sed 's#  \\./#  Builds/#'
  (cd "<Path of Exile 2>"; find . -path './BuildPlanner*' -type f -exec md5sum {} +) | sed 's#  \\./#  Game/#'
--moves prints the moves as mv commands for those two names. It moves nothing itself, nothing is ever deleted, and a file that isn't ours, or that the player changed, is only named.

The player's Path of Building, in Builds/<version>/:
  <Class>/                            their own files, and the one "<build name> - dev.xml" of a build they picked or play
  Waiting for your verdict/<Class>/   every other build we made, one file each: a newer copy replaces the older one
  zz Archive (old and rejected)/      rejected and withdrawn builds, and older copies
In the game: BuildPlanner/ holds one "<build name>.build" for each build; those of rejected and withdrawn ones go in "BuildPlanner withdrawn builds/".
In the private folder: builds/<Class>/<Build>/ for a build with its guide and lists, archive/<topic>/ for scripts and trial files.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shlex
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import builds  # noqa: E402
import paths  # noqa: E402

CLASSES = ("Druid", "Duelist", "Huntress", "Mercenary", "Monk", "Ranger", "Shadow", "Sorceress", "Warrior", "Witch")
VERSION = "1.0"
WAITING, ARCHIVE = "Waiting for your verdict", "zz Archive (old and rejected)"
PLANNER, OFF = "BuildPlanner", "BuildPlanner withdrawn builds"
THEIRS = ("playing", "picked", "paused")      # builds the player chose: these stand beside their own files
GONE = ("rejected", "withdrawn")
BAD = "DO NOT USE"
KINDS = (".xml", ".build")
LINE = re.compile(r"^(?:([0-9a-f]{32}) [ *])?(.+)$")


def folder_of(path: str) -> tuple[str, str] | None:
    """(class, build folder) of a path in the private folder, when it lies as it should."""
    parts = PurePosixPath(path).parts
    return (parts[1], parts[2]) if len(parts) > 3 and parts[0] == "builds" and parts[1] in CLASSES else None


def wrong(file: Path) -> str:
    """Why this build file lies in the wrong place, or ''. One outside the private folder is a copy or a trial: nobody looks for it there."""
    try:
        path = file.resolve().relative_to(paths.data_dir().resolve()).as_posix()
    except ValueError:
        return ""
    return "" if folder_of(path) else f"{path} isn't in builds/<Class>/<Build>/ (classes: {', '.join(CLASSES)})"


def on_pc(name: str, cls: str, status: str) -> tuple[str, str]:
    """(Path of Building file, in-game file) on the player's computer."""
    top = f"{ARCHIVE}/" if status in GONE else f"{cls}/" if status in THEIRS else f"{WAITING}/{cls}/"
    return f"Builds/{VERSION}/{top}{name} - dev.xml", f"{OFF if status in GONE else PLANNER}/{name}.build"


def where(what: str) -> str:
    """Said for a build or its file: each place, and what it replaces."""
    states = builds.standing()
    if Path(what).suffix.lower() in KINDS:
        file = Path(what).expanduser()
        ident = builds.of(file)
        mine = next((x for x in builds.entries() if x["id"] == ident), None)
    else:
        file, mine = None, builds.find(what)
    path = next((f["path"] for f in (mine or {}).get("files", []) if folder_of(f["path"])), None)
    if not path and file:
        import xml.etree.ElementTree as ET
        root = ET.parse(file).getroot().find("Build") if file.suffix.lower() == ".xml" else None
        cls, name = root.get("className", "<Class>") if root is not None else "<Class>", re.sub(r" - dev$", "", file.stem)
    elif path:
        cls, name = PurePosixPath(path).parts[1], re.sub(r" - dev$", "", PurePosixPath(path).stem)
    else:
        cls, name = "<Class>", mine["name"]
    status = (states.get(path) or {}).get("status", "waiting") if path else "waiting"
    pob, game = on_pc(name, cls, status)
    return (f"{name} ({status}):\n  private folder: {f'{PurePosixPath(path).parent}/' if path else f'builds/{cls}/{name}/'}\n  Path of Building: {pob}\n  in the game: {game}\n"
            "One file of each kind: a part of the build (some levels, a cheaper set) is a loadout in it, not a file beside it. A copy that the player changed is never overwritten: compare md5 first.")


def ours() -> tuple[dict[str, str], dict[str, dict]]:
    """(md5 -> path, file name -> {"path", "status"}) of every build file in the private folder's builds/."""
    sums, names, states = {}, {}, builds.standing()
    homes: dict[str, set[str]] = {}
    for p, x in states.items():
        homes.setdefault(str(PurePosixPath(p).parent), set()).add(x["status"])
    found = lambda top: sorted(p for p in paths.private(top).rglob("*") if p.suffix.lower() in KINDS and p.is_file())  # noqa: E731
    for f in found("archive"):      # an older copy that the player still has is ours as well
        sums[hashlib.md5(f.read_bytes()).hexdigest()] = f.relative_to(paths.data_dir()).as_posix()
    for f in found("builds"):
        path = PurePosixPath(f.relative_to(paths.data_dir()).as_posix())
        beside = states.get(str(path)) or states.get(str(path.with_name(f"{path.stem} - dev.xml")))
        near = next((str(d) for d in path.parents if str(d) in homes), "")
        alone = homes.get(near, set())     # two builds in one folder: the status of one says nothing about a file of the other
        status = beside["status"] if beside else next(iter(alone)) if len(alone) == 1 else None
        sums[hashlib.md5(f.read_bytes()).hexdigest()] = str(path)
        names.setdefault(f.name, {"path": str(path), "status": status})
    return sums, names


def misplaced(lines: list[str], sums: dict[str, str], names: dict[str, dict]) -> tuple[list[tuple[str, str, str]], list[str]]:
    """((from, to, why) of our files to move, what to leave and name) for a list of the files on the player's computer."""
    moves, leave, taken = [], [], {m[2] for x in lines if (m := LINE.match(x.strip()))}
    for line in lines:
        m = LINE.match(line.strip())
        if not m or Path(m[2]).suffix.lower() not in KINDS:
            continue
        md5, at = m[1], m[2]
        parts = PurePosixPath(at).parts
        path = sums.get(md5) if md5 else None
        known = next((x for x in names.values() if x["path"] == path), None) or names.get(parts[-1]) or names.get(PurePosixPath(path or "").name)
        if parts[0] == "Builds" and (len(parts) < 3 or parts[1] != VERSION) or ARCHIVE in parts or parts[0] not in ("Builds", "Game") or OFF in parts:
            continue
        if BAD in at and path:      # a withdrawn copy marked by hand
            known = {"path": path, "status": "withdrawn"}
        if not known or not known["status"]:
            continue
        cls, status, name = PurePosixPath(known["path"]).parts[1], known["status"], parts[-1]
        to, why = None, f"{status}"
        if parts[0] == "Game":
            if parts[1] == PLANNER and status in GONE:
                to = f"Game/{OFF}/{name}"
        elif name.endswith(".build"):
            to, why = (f"Builds/{VERSION}/{ARCHIVE}/{name}", "an older in-game file") if (path or "").startswith("archive/") else (f"Game/{OFF if status in GONE else PLANNER}/{name}", "an in-game file, no Path of Building file")
        elif status in GONE:
            to = f"Builds/{VERSION}/{ARCHIVE}/{name}"
        elif status not in THEIRS and WAITING not in parts:
            to = f"Builds/{VERSION}/{WAITING}/{cls}/{name}"
        elif WAITING in parts and parts[-2] != cls:
            to, why = f"Builds/{VERSION}/{WAITING}/{cls}/{name}", f"a {cls} build"
        if not to or to == at:
            if path and parts[0] == "Builds" and not name.endswith(" - dev.xml") and any(y.endswith(" - dev.xml") and folder_of(x["path"]) == folder_of(path) for y, x in names.items()) \
                    and f"{str(PurePosixPath(at).parent)}/{PurePosixPath(path).parts[2]} - dev.xml" in taken:
                leave.append(f"{at}: a second file of a build that has a dev file beside it. Make it a loadout in that one")
            continue
        if not path:
            leave.append(f"{at}: it has the name of ours, but the player or a newer version changed it ({status}; its place would be {to})")
        elif to in taken:
            leave.append(f"{at}: {to} is there already")
        else:
            moves.append((at, to, why))
            taken.add(to)
    return moves, leave


def strays() -> list[str]:
    """Files of known builds, and folders in builds/, that don't lie in builds/<Class>/<Build>/."""
    top = paths.private("builds")
    out = [f"{p}: a build's file outside builds/<Class>/<Build>/" for p in builds.standing() if not folder_of(p)]
    return out + [f"builds/{d.name}/: no class. A finished build goes in its class, a trial in archive/" for d in sorted(top.iterdir()) if d.is_dir() and d.name not in CLASSES] if top.is_dir() else out


def cmd_check(a) -> int:
    lost, moves, leave = strays(), [], []
    if a.pc:
        moves, leave = misplaced(a.pc.read_text(encoding="utf-8").splitlines(), *ours())
    if a.moves:
        print("\n".join(f"mv -n {shlex.quote(x)} {shlex.quote(y)}" for x, y, _ in moves))
        return 0
    for title, rows in (("In the private folder", lost), ("On the computer, to move", [f"{x} -> {y} ({why})" for x, y, why in moves]), ("Left alone", leave)):
        if rows:
            print(f"{title} ({len(rows)}):\n" + "\n".join(f"  {r}" for r in rows))
    if not lost + moves + leave:
        print("Every build file lies in its place.")
    return 1 if lost or moves else 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    x = sub.add_parser("where")
    x.add_argument("build")
    x = sub.add_parser("check")
    x.add_argument("--pc", type=Path, metavar="LIST")
    x.add_argument("--moves", action="store_true")
    a = p.parse_args()
    if a.cmd == "where":
        print(where(a.build))
        return 0
    return cmd_check(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
