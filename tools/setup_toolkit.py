#!/usr/bin/env python3
"""Set up a fresh copy: fetch Path of Building, build the game tables, make the private data folder, check the result.

Usage:
  pip install -r tools/requirements.txt
  python tools/setup_toolkit.py             fetch and build whatever is missing, then check
  python tools/setup_toolkit.py --engine    also set up Path of Building's calculator (needs make and a C compiler)
  python tools/setup_toolkit.py --rebuild   build the tables again, for example after moving the pin
  python tools/setup_toolkit.py --check     change nothing, only check
  python tools/setup_toolkit.py --save-tables   pack this copy's game tables for your other copies

Your own fuller tables: when the private folder (tools/paths.py) holds tables.tar.gz, setup unpacks it instead of building
from Path of Building alone, and again whenever that file changes. --save-tables writes it from the tables here.

Safe to run again: finished steps are skipped, tables kept in Git are never overwritten, and nothing in the private folder
is changed. The only download is Path of Building (PoE2) from GitHub: the version in vendor/pob-poe2.lock, and an older
one (vendor/pob-poe2-old.lock) that shows what changed since 0.5.
Instructions and what a fresh copy can't do yet: governance/setup.md.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
import private_check  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor"
PRIVATE = ("prices", "ledgers", "builds", "tests", "sales", "gamedata", "trade")
# table: (file that shows it is built, fewest rows a good build has)
TABLES = {
    "item bases": ("data/item-bases/bases.jsonl", 1800),
    "modifiers": ("data/item-mods/mods.jsonl", 2000),
    "uniques": ("data/uniques/uniques.jsonl", 450),
    "ascendancies": ("data/ascendancies/README.md", 25),
    "passives": ("data/passives-1_0/passives.jsonl", 1800),
    "gems": ("data/skill-gems-1_0/gems.csv", 1200),
    "trade mod ids": ("data/trade/stats.tsv", 4000),
    "trade item names": ("data/trade/items.tsv", 2000),
    "areas": ("data/world-areas-1_0/areas.tsv", 500),
}


def run(*args: str) -> None:
    """One of this folder's tools, its output shown only when it fails."""
    done = subprocess.run([sys.executable, str(ROOT / "tools" / args[0]), *args[1:]], capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"FAILED: tools/{args[0]}\n{(done.stdout + done.stderr).strip()[-2000:]}")


def git(*args: str, cwd: Path = ROOT) -> str:
    """Git's answer, or nothing when it has none (no checkout, not a repository)."""
    try:
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""


def pob_ready(name: str = "pob-poe2") -> bool:
    pob, pinned = VENDOR / name, json.loads((VENDOR / f"{name}.lock").read_text(encoding="utf-8"))["commit"]
    return (pob / ".git").exists() and git("rev-parse", "HEAD", cwd=pob) == pinned and (pob / "src" / "Data" / "Gems.lua").exists()


def build_items(tmp: Path) -> None:
    run("pob_items_capture.py", str(tmp / "items.jsonl"))
    (tmp / "no-weights.jsonl").write_text("{}\n", encoding="utf-8")
    run("item_catalogue_build.py", str(tmp / "items.jsonl"), str(tmp / "no-weights.jsonl"))


def build_uniques(tmp: Path) -> None:
    run("pob_uniques_capture.py", str(tmp / "uniques.jsonl"))
    run("uniques_build.py", str(tmp / "uniques.jsonl"))


STEPS = [  # in order: the trade names are read from the bases and uniques
    (("item bases", "modifiers"), build_items),
    (("uniques",), build_uniques),
    (("ascendancies",), lambda tmp: run("ascendancy_build.py")),
    (("passives",), lambda tmp: run("passives_build.py")),
    (("gems",), lambda tmp: run("gem_catalogue.py")),
    (("trade mod ids", "trade item names", "areas"), lambda tmp: run("pob_names_build.py")),
]


def build(rebuild: bool) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        for names, step in STEPS:
            files = [TABLES[n][0] for n in names]
            label = ", ".join(names)
            if git("ls-files", "--", *files):
                print(f"kept    {label}: in Git here, so not built over")
            elif not rebuild and all((ROOT / f).exists() for f in files):
                print(f"ready   {label}")
            else:
                step(Path(tmp))
                print(f"built   {label}")


def own_tables() -> list[Path]:
    """The game table files here that Git leaves out: what --save-tables packs and what unpacking replaces."""
    listed = git("ls-files", "-z", "-o", "-i", "--exclude-standard", "--", "data", cwd=ROOT).split("\0")
    return [ROOT / f for f in listed if f and not f.startswith("data/prices/")]


def unpack_tables() -> bool:
    """Put your saved tables in place. True when they are here, so nothing has to be built."""
    saved, marker = paths.private("tables.tar.gz"), ROOT / "local" / "tables.json"
    if not saved.exists():
        return False
    mark = {"sha256": hashlib.sha256(saved.read_bytes()).hexdigest()}
    if marker.exists() and json.loads(marker.read_text(encoding="utf-8")) == mark and all((ROOT / f).exists() for f, _ in TABLES.values()):
        print("ready   your own game tables")
        return True
    in_git = set(git("ls-files", "-z", "--", "data", cwd=ROOT).split("\0"))
    with tempfile.TemporaryDirectory() as tmp, tarfile.open(saved) as box:
        members = [m for m in box.getmembers() if m.isfile() and m.name not in in_git]
        wrong = [m.name for m in members if not m.name.startswith("data/")]
        if wrong:
            sys.exit(f"FAILED: {saved.name} in your private folder holds more than tables, such as {wrong[0]}. Nothing was unpacked")
        box.extractall(tmp, members, filter="data")
        folders = {Path(m.name).parts[1] for m in members}
        for old in own_tables():
            if old.relative_to(ROOT).parts[1] in folders:
                old.unlink()  # built earlier by this script; the saved table replaces it whole
        for m in members:
            (ROOT / m.name).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(Path(tmp) / m.name, ROOT / m.name)
    marker.parent.mkdir(exist_ok=True)
    marker.write_text(json.dumps(mark) + "\n", encoding="utf-8")
    print(f"loaded  your own game tables: {len(members)} files")
    return True


def save_tables() -> None:
    """Pack the tables here into the private folder. The one before is kept beside it."""
    saved, files = paths.private("tables.tar.gz"), own_tables()
    if not files:
        sys.exit("nothing to save: every table here is kept in Git, or none is built yet")
    saved.parent.mkdir(parents=True, exist_ok=True)
    part = saved.with_name(f"tables.{os.getpid()}.part")
    with tarfile.open(part, "w:gz") as box:
        for f in sorted(files):
            box.add(f, f.relative_to(ROOT).as_posix())
    if saved.exists():
        os.replace(saved, saved.with_name("tables-before.tar.gz"))
    os.replace(part, saved)
    print(f"saved   {len(files)} table files to {saved}. Other copies load them the next time they run setup")


def rows(path: Path) -> int:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".jsonl":
        return sum(1 for line in text.splitlines() if json.loads(line))
    if path.suffix == ".md":
        return sum("](" in line for line in text.splitlines() if line.startswith("|"))
    with open(path, encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.reader(f, delimiter="\t" if path.suffix == ".tsv" else ",")) - 1


def check() -> list[str]:
    """What is missing or looks wrong, in words. Empty means the copy is ready."""
    bad = [] if pob_ready() else ["Path of Building is not fetched at the pinned commit"]
    for name, (rel, least) in TABLES.items():
        path = ROOT / rel
        if not path.exists():
            bad.append(f"{name}: {rel} is missing")
            continue
        n = rows(path)
        print(f"{'ok' if n >= least else 'SHORT':7} {name}: {n} rows")
        if n < least:
            bad.append(f"{name}: {n} rows, expected at least {least}")
    if not (ROOT / "data" / "trade" / "filters.json").exists():
        bad.append("data/trade/filters.json is missing: it ships with the toolkit, so restore it from Git")
    missing = [p for p in PRIVATE if not paths.private(p).is_dir()]
    if missing:
        bad.append(f"private data folder {paths.data_dir()} lacks {', '.join(missing)}")
    return bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", action="store_true", help="also set up Path of Building's calculator")
    ap.add_argument("--rebuild", action="store_true", help="build the tables again")
    ap.add_argument("--check", action="store_true", help="change nothing, only check")
    ap.add_argument("--save-tables", action="store_true", help="pack this copy's game tables for your other copies")
    a = ap.parse_args()
    if a.save_tables:
        save_tables()
        return 0
    if not a.check:
        for name, label, args in (("pob-poe2", "Path of Building", []), ("pob-poe2-old", "Path of Building with 0.5 numbers", ["--old"])):
            if pob_ready(name):
                print(f"ready   {label}")
            else:
                run("pob_sync.py", *args)
                print(f"fetched {label}")
        if a.rebuild:
            (ROOT / "local" / "tables.json").unlink(missing_ok=True)  # the next plain run loads your saved tables again
        if a.rebuild or not unpack_tables():
            build(a.rebuild)
        for name in PRIVATE:
            paths.private(name).mkdir(parents=True, exist_ok=True)
        print(f"ready   private data folder: {paths.data_dir()}")
        private_check.switch_on()
        if a.engine:
            run("pob_headless.py", "setup")
            print("ready   Path of Building's calculator")
    bad = check()
    print("\n".join(["", "NOT READY:", *(f"- {b}" for b in bad)]) if bad else "\nReady. Next: python tools/check.py")
    return 1 if bad else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
