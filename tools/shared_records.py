#!/usr/bin/env python3
"""The owner's rules, minimums, verdicts and builds, carried between copies of the toolkit that don't share a private folder.

  python tools/shared_records.py                 what of it this copy has, and what is missing
  python tools/shared_records.py take <folder>   copies in what this copy lacks, and remembers the folder: every task.py start then takes what is new
  python tools/shared_records.py give <folder>   copies out what the folder lacks, such as what this copy's agents saved

<folder>: another private folder, or a copy of one in a private repository of the owner. task.py start finds such a repository by itself when it lies beside
this one and this copy has no rules. Each save is a file with a name of its own (tools/records.py), so copying never mixes two up. Nothing is overwritten,
deleted or sent anywhere: what differs is named. Prices, listings and logs stay out. Stdlib only.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
import records  # noqa: E402

KINDS = ("owner-rules", "owner-bars", "owner-tests", "owner-questions", "verdicts", "combos", "predictions", "stat-prices", "builds", "build-status", "build-withdrawn",
         "build-game", "build-receipts", "fight-plans", "fight-runs", "package-tries", "package-looks", "old-ids")
NEEDED = {"owner-rules": "rules", "owner-bars": "minimums", "verdicts": "verdicts", "build-status": "builds they picked or refused"}
SETTING = paths.ROOT / "local" / "paths.json"
WAIT = 20        # seconds for the repository's own update


def missing() -> list[str]:
    """What of the owner's word this copy doesn't hold, in words."""
    with records.ONE_AT_A_TIME:
        return [said for kind, said in NEEDED.items() if not records.rows(kind, own=True)]


def warning(gone: list[str] | None = None) -> str:
    """What to tell an agent whose copy doesn't hold them, or ''."""
    gone = missing() if gone is None else gone
    return (f"WARNING: this copy holds none of the owner's {', '.join(gone)}. So no tool here can hold work against them, and \"nothing found\" means nothing. Before you build or pitch: "
            "python tools/shared_records.py take <their private folder, or a copy of it>. There is none? Ask the owner for them once and save them (builds.py bar, owner_rules.py add). "
            "Until then say with every result that it wasn't held against what they want.") if gone else ""


def holds(folder: Path) -> Path | None:
    """Where in this folder the saves are: itself, or its library/."""
    return next((p for p in (folder, folder / "library") if (p / "owner-records" / "rules").is_dir()), None)


def beside() -> Path | None:
    """A private copy that lies beside this toolkit."""
    try:
        return next((p for d in sorted(paths.ROOT.parent.iterdir()) if d != paths.ROOT and (p := holds(d))), None)
    except OSError:      # a folder this account may not look into
        return None


def saves(folder: Path) -> dict[str, Path]:
    return {p.relative_to(folder).as_posix(): p for kind in KINDS for pattern in records.KINDS[kind].files for p in folder.glob(pattern)}


def copy(source: Path, to: Path) -> tuple[int, list[str]]:
    """(files copied, names of those that both have and that differ)."""
    there, here = saves(source), saves(to)
    new = {n: p for n, p in there.items() if n not in here}
    for name, p in new.items():
        at = to / name
        at.parent.mkdir(parents=True, exist_ok=True)
        part = at.with_name(at.name + ".part")
        shutil.copyfile(p, part)
        part.replace(at)
    return len(new), sorted(n for n in there.keys() & here.keys() if there[n].stat().st_size != here[n].stat().st_size)


def settings() -> dict:
    return json.loads(SETTING.read_text(encoding="utf-8")) if SETTING.exists() else {}


def take(folder: Path, remember: bool = True) -> str:
    source = holds(folder)
    if not source:
        raise SystemExit(f"{folder} holds no rules of the owner (owner-records/rules)")
    if source.resolve() == paths.data_dir().resolve():
        return "That is this copy's own private folder: nothing to take."
    new, differ = copy(source, paths.data_dir())
    records.forget()
    if remember and settings().get("shared_dir") != str(folder):
        paths.write_json(SETTING, {**settings(), "shared_dir": str(folder)}, 2)
    return f"Took {new} saves of the owner's rules, minimums, verdicts and builds from {folder}." + (f" {len(differ)} are different here and stayed: {', '.join(differ[:5])}" if differ else "")


def at_start() -> str:
    """What task.py start does: from the folder it was told, else, in a copy without rules, from one beside this toolkit."""
    told = settings().get("shared_dir")
    folder = Path(told) if told else beside() if "rules" in missing() else None
    if not folder or not holds(folder):
        return f"note: {told}, where the owner's rules came from, can't be read now: they may be old here" if told else ""
    old = ""
    if (repo := next((p for p in (folder, folder.parent) if (p / ".git").exists()), None)) and repo != paths.ROOT:
        try:
            if subprocess.run(["git", "-C", str(repo), "pull", "--ff-only", "-q"], capture_output=True, timeout=WAIT).returncode:
                old = f" {repo.name} itself couldn't be updated first, so newer ones may be missing."
        except (OSError, subprocess.TimeoutExpired):
            old = f" {repo.name} itself couldn't be updated first, so newer ones may be missing."
    return take(folder) + old


def main() -> int:
    a = sys.argv[1:]
    if len(a) == 2 and a[0] in ("take", "give"):
        folder = Path(a[1]).expanduser().resolve()
        if not folder.is_dir():
            raise SystemExit(f"no folder at {folder}")
        if a[0] == "take":
            print(take(folder))
        else:
            new, differ = copy(paths.data_dir(), holds(folder) or folder)
            print(f"Gave {new} saves to {holds(folder) or folder}." + (f" {len(differ)} are different there and stayed: {', '.join(differ[:5])}" if differ else ""))
    elif a:
        print(__doc__)
        return 2
    print(warning() or "This copy holds the owner's rules, minimums, verdicts and builds.")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
