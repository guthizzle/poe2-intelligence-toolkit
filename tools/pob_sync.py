#!/usr/bin/env python3
"""Fetch the pinned Path of Building (PoE2) data into vendor/pob-poe2/.

Usage:
  python tools/pob_sync.py           check out the commit pinned in vendor/pob-poe2.lock
  python tools/pob_sync.py --update  move the pin to upstream's newest commit, then check it out
  python tools/pob_sync.py --old     check out the last version with 0.5 numbers into vendor/pob-poe2-old/,
                                     which the 0.5 to 1.0 comparisons need (vendor/pob-poe2-old.lock, never moved)

Only the paths in the lock's sparse_paths are checked out (game data, no art),
so the checkout is about 40 MB instead of 800 MB. Needs git 2.27 or newer.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor"


def folder() -> Path:
    """Where Path of Building's files are: the calculator's full checkout when it is there, else the data-only one.
    Only a copy at the pinned commit counts, so no tool reads one version and names another."""
    pinned = json.loads((VENDOR / "pob-poe2.lock").read_text(encoding="utf-8"))["commit"]
    for name in ("pob-poe2-full", "pob-poe2"):
        head = VENDOR / name / ".git" / "HEAD"
        if head.exists() and head.read_text(encoding="utf-8").strip() == pinned:
            return VENDOR / name
    return VENDOR / "pob-poe2"


def ready(name: str = "pob-poe2") -> bool:
    """Whether Path of Building's data is here at the pinned commit."""
    at = json.loads((VENDOR / f"{name}.lock").read_text(encoding="utf-8"))["commit"]
    pob = VENDOR / name
    return (pob / ".git").exists() and subprocess.run(["git", "rev-parse", "HEAD"], cwd=pob, text=True, capture_output=True).stdout.strip() == at and (pob / "src" / "Data" / "Gems.lua").exists()


def old_checkout() -> tuple[Path, str]:
    """(folder, version) of the pinned 0.5 Path of Building. Stops when it isn't fetched at that commit: a comparison
    built without it would lose its "before" side."""
    lock = json.loads((VENDOR / "pob-poe2-old.lock").read_text(encoding="utf-8"))
    folder = VENDOR / "pob-poe2-old"
    at = ""
    if (folder / ".git").exists():
        at = subprocess.run(["git", "rev-parse", "HEAD"], cwd=folder, text=True, capture_output=True).stdout.strip()
    if at != lock["commit"]:
        sys.exit(f"The comparison with 0.5 needs Path of Building {lock['pob_version']} in vendor/pob-poe2-old/. "
                 "Fetch it with: python tools/pob_sync.py --old")
    return folder, lock["pob_version"]


def main() -> int:
    update, old = "--update" in sys.argv[1:], "--old" in sys.argv[1:]
    if update and old:
        sys.exit("the 0.5 version never moves: use --old without --update")
    name = "pob-poe2-old" if old else "pob-poe2"
    lock_file, dest = VENDOR / f"{name}.lock", VENDOR / name
    lock = json.loads(lock_file.read_text(encoding="utf-8"))

    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=dest, check=True, text=True, capture_output=True).stdout.strip()

    if not (dest / ".git").exists():
        dest.mkdir(parents=True, exist_ok=True)
        git("init", "-q")
        git("remote", "add", "origin", lock["repo"])
    git("sparse-checkout", "set", "--no-cone", *lock["sparse_paths"])

    target = "HEAD" if update else lock["commit"]
    git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", target)
    git("checkout", "-q", "--detach", "FETCH_HEAD")
    commit = git("rev-parse", "HEAD")

    manifest = (dest / "manifest.xml").read_text(encoding="utf-8")
    m = re.search(r'<Version number="([^"]+)"', manifest)
    pob_version = m.group(1) if m else "unknown"

    if update and commit != lock["commit"]:
        lock.update(commit=commit, pob_version=pob_version, pinned=dt.date.today().isoformat())
        lock_file.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")
        print(f"Pin moved to {commit[:12]} (PoB {pob_version}). Check game_version in the lock, "
              "commit vendor/pob-poe2.lock, and note it in status.md.")
    else:
        print(f"vendor/{name} at {commit[:12]} (PoB {pob_version}), matches the lock.")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
