#!/usr/bin/env python3
"""Set up a fresh copy: fetch the pinned sources, build every table, take today's prices, make the private data folder, check the result.

Usage:
  python tools/setup_toolkit.py             fetch and build whatever is missing, then check
  python tools/setup_toolkit.py --empty     only the private data folder: no download, no tables. Fill it with tools/get.py
  python tools/setup_toolkit.py --engine    also set up Path of Building's calculator (needs make and a C compiler)
  python tools/setup_toolkit.py --rebuild   build the tables again, for example after moving the pin
  python tools/setup_toolkit.py --check     change nothing, only check
  python tools/setup_toolkit.py --save-tables   pack this copy's game tables for your other copies

Your own fuller tables: when the private folder (tools/paths.py) holds tables.tar.gz, setup unpacks it first,
and again whenever that file changes; only what the pack lacks is then built. --save-tables writes it from the tables here.

Safe to run again: finished steps are skipped, tables kept in Git are never overwritten, and nothing in the private folder
is changed. Downloads: Path of Building (PoE2), RePoE and dat-export from GitHub, at the commits in vendor/*.lock, an older Path
of Building that shows what changed since 0.5, and prices from poe.ninja and the official exchange feed when none are saved.
It runs the commands of tools/get.py, which anyone can run again at any time.
Instructions and what a fresh copy can't do yet: governance/setup.md.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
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
    "item bases": ("data/item-bases/bases.jsonl", 2200),
    "modifiers": ("data/item-mods/mods.jsonl", 2900),
    "uniques": ("data/uniques/uniques.jsonl", 450),
    "affinities": ("data/affinities/affinities.jsonl", 90),
    "ascendancies": ("data/ascendancies/README.md", 25),
    "passives": ("data/passives-1_0/passives.jsonl", 1800),
    "passive tree nodes": ("data/passives-1_0/nodes.tsv", 5000),
    "gems": ("data/skill-gems-1_0/gems.csv", 1200),
    "trade mod ids": ("data/trade/stats.tsv", 4000),
    "trade item names": ("data/trade/items.tsv", 2000),
    "areas": ("data/world-areas-1_0/areas.tsv", 500),
    "monsters": ("data/monsters-1_0/monsters.tsv", 3000),
    "keywords": ("data/keywords/keywords.jsonl", 850),
    "atlas passives": ("data/atlas-passives-1_0/nodes.md", 400),
    "game constants": ("data/game-constants-1_0/constants.md", 240),
    "achievements": ("data/achievements-1_0/achievements.md", 100),
    "passive tree changes": ("data/passive-tree-diff-0_5-to-1_0/changes.csv", 1500),
    "wombgift rates": ("data/wombgift-rates/rates.tsv", 500),
    "hideout decorations": ("data/hideout-decorations/decorations.tsv", 600),
    "client stats": ("data/client-stats/stats.tsv", 25000),
    "buffs": ("data/buffs/buffs.jsonl", 3000),
    "NPC dialogue": ("data/npc-dialogue/lines.jsonl", 2000),
}


def run(*args: str) -> None:
    """One of this folder's tools, its output shown only when it fails."""
    done = subprocess.run([sys.executable, str(ROOT / "tools" / args[0]), *args[1:]], capture_output=True, encoding="utf-8", errors="replace")
    if done.returncode:
        sys.exit(f"FAILED: tools/{args[0]}\n{(done.stdout + done.stderr).strip()[-2000:]}")


def git(*args: str, cwd: Path = ROOT) -> str:
    """Git's answer, or nothing when it has none (no checkout, not a repository)."""
    try:
        return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True).stdout.strip()
    except OSError:
        return ""

NEEDED = ("item bases", "modifiers", "uniques", "passives", "gems")   # the tables nearly every tool reads


def missing_tables(root: Path = ROOT) -> str:
    """One line for a copy whose game tables aren't there yet, naming the command that brings them. Empty when they are."""
    gone = [name for name in NEEDED if not (root / TABLES[name][0]).exists()]
    return f"This copy has no game tables yet ({', '.join(gone)}). Run first: python tools/setup_toolkit.py" if gone else ""


def ensure_tables() -> str:
    """Puts your saved tables in place when some are missing, which takes seconds. missing_tables() when that isn't enough."""
    if missing_tables():
        unpack_tables()
    return missing_tables()


def pob_ready(name: str = "pob-poe2") -> bool:
    pob, pinned = VENDOR / name, json.loads((VENDOR / f"{name}.lock").read_text(encoding="utf-8"))["commit"]
    return (pob / ".git").exists() and git("rev-parse", "HEAD", cwd=pob) == pinned and (pob / "src" / "Data" / "Gems.lua").exists()


def build(rebuild: bool) -> int:
    """Every kind of game data, by the commands an agent can also run one by one (tools/get.py). How many failed."""
    import get
    return get.fetch_all(list(get.KINDS), again=rebuild, replace=rebuild)


def first_prices() -> None:
    """Today's prices when none are saved yet. Setup is run often and in many copies, so it never refreshes the ones there are."""
    import get
    if have := get.newest_prices():
        print(f"ready   prices: newest snapshot {have} (python tools/get.py prices takes a new one)")
        return
    try:
        print(get.get_prices())
    except get.Failed as e:
        print(f"SKIPPED prices: {e}\n        The toolkit works without them. Try again with: python tools/get.py prices")


def own_tables() -> list[Path]:
    """The game table files here that Git leaves out: what --save-tables packs and what unpacking replaces."""
    listed = git("ls-files", "-z", "-o", "-i", "--exclude-standard", "--", "data", cwd=ROOT).split("\0")
    return [ROOT / f for f in listed if f and not f.startswith("data/prices/")]


def unpack_tables() -> bool:
    """Put your saved tables in place. True when they are here."""
    saved, marker = paths.private("tables.tar.gz"), ROOT / "local" / "tables.json"
    if not saved.exists():
        return False
    mark = {"sha256": hashlib.sha256(saved.read_bytes()).hexdigest()}
    was = json.loads(marker.read_text(encoding="utf-8")) if marker.exists() else {}
    if was.get("sha256") == mark["sha256"] and all(any((ROOT / "data" / f).glob("[!R]*")) for f in was.get("folders", [])):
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
    marker.write_text(json.dumps({**mark, "folders": sorted(folders)}) + "\n", encoding="utf-8")
    print(f"loaded  your own game tables: {len(members)} files")
    return True


def add_own_damage() -> None:
    """Saved tables from before 2026-12-29 lack the fire, cold, lightning and chaos damage bases have of their own."""
    import datasets
    file = datasets.DATA / "item-bases" / "bases.jsonl"
    if file.exists() and not datasets.in_git(file.parent) and '"own_physical_max"' not in file.read_text(encoding="utf-8"):
        run("pob_items_capture.py", "--base-damage")
        print("added   bases' own elemental damage")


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
    if path.suffix == ".md":  # one table row a line; a heading and a rule start each table
        lines = [x for x in text.splitlines() if x.startswith("|")]
        return len(lines) - 2 * sum(x.startswith("|---") for x in lines)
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


def need_packages() -> None:
    """Install the packages of requirements.txt when one is missing, so that this one command is enough."""
    if importlib.util.find_spec("lupa"):
        return
    listed = str(ROOT / "tools" / "requirements.txt")
    done = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", listed], capture_output=True, text=True)
    if done.returncode:
        sys.exit(f"FAILED: the packages in tools/requirements.txt could not be installed. Install them yourself: pip install -r tools/requirements.txt\n{done.stderr.strip()[-600:]}")
    print("fetched Python packages of tools/requirements.txt")


def make_private() -> None:
    for name in PRIVATE:
        paths.private(name).mkdir(parents=True, exist_ok=True)
    print(f"ready   private data folder: {paths.data_dir()}")
    private_check.switch_on()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", action="store_true", help="also set up Path of Building's calculator")
    ap.add_argument("--empty", action="store_true", help="only make the private data folder; fetch and build nothing")
    ap.add_argument("--rebuild", action="store_true", help="build the tables again")
    ap.add_argument("--check", action="store_true", help="change nothing, only check")
    ap.add_argument("--save-tables", action="store_true", help="pack this copy's game tables for your other copies")
    a = ap.parse_args()
    if a.save_tables:
        save_tables()
        return 0
    failed = 0
    if a.empty:
        make_private()
        print("Empty copy: nothing was fetched. python tools/get.py lists what each command brings; python tools/get.py all brings everything.")
        return 0
    if not a.check:
        need_packages()
        for name, label, args in (("pob-poe2", "Path of Building", []), ("pob-poe2-old", "Path of Building with 0.5 numbers", ["--old"])):
            if pob_ready(name):
                print(f"ready   {label}")
            else:
                run("pob_sync.py", *args)
                print(f"fetched {label}")
        if a.rebuild:
            (ROOT / "local" / "tables.json").unlink(missing_ok=True)  # the next plain run loads your saved tables again
        else:
            unpack_tables()
        make_private()
        failed = build(a.rebuild)
        add_own_damage()
        first_prices()
        run("records.py", "sync")
        if a.engine:
            run("pob_headless.py", "setup")
            print("ready   Path of Building's calculator")
    bad = check() + ([f"{failed} kinds of data could not be fetched: see FAILED above"] if failed else [])
    print("\n".join(["", "NOT READY:", *(f"- {b}" for b in bad)]) if bad else "\nReady. Next: python tools/check.py")
    return 1 if bad else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
