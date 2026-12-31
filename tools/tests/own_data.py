"""For tests that need data a fresh copy doesn't have: your own prices and records, or tables from the game client.

  @needs("prices", "records")
  def test_...

Where the data is missing the test is left out and named on a line "LEFT OUT ...", which tools/tests/run.py counts and
reports. With POE2_ALL_TESTS=1 (`run.py --all-data`) nothing is left out, so a copy that should have the data can't pass without it.
"""
from __future__ import annotations

import atexit
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import ledger  # noqa: E402
import mods  # noqa: E402
import paths  # noqa: E402


def filled(rel: str) -> bool:
    return (ROOT / rel).exists()


def client_items() -> bool:
    """Item tables from the game client and poe2db, not from Path of Building alone."""
    source = ROOT / "data" / "item-mods" / "_source.json"
    return source.exists() and mods.mod_weights.COE.exists() and any("repoe" in s for s in json.loads(source.read_text(encoding="utf-8"))["built_from"])


def client_uniques() -> bool:
    """Uniques with the lines only poe2db lists, such as cultivated ones. Not the same as client_items: a copy with an empty private folder has them."""
    source = ROOT / "data" / "uniques" / "_source.json"
    return source.exists() and any("poe2db" in s for s in json.loads(source.read_text(encoding="utf-8"))["built_from"])


def own_builds() -> bool:
    """The build files harness/tests/test_real_builds.py names, not just a folder for them, which setup makes empty."""
    from harness.components import builds
    root = builds.project_root()
    return (root / "builds").is_dir() and any(f.name == "Toad Stormweaver" for f in builds.project_files(root))


HAVE = {
    "prices": lambda: (paths.prices() / "2026-12-21").is_dir(),  # the saved days that tests quote; setup takes only today's
    "records": lambda: all(ledger.files(n) for n in ("verdicts", "predictions", "stat-prices")),
    "runs": lambda: bool(ledger.files("pob-deltas")),
    "client items": client_items,  # real modifier weights, tablets, 1.0 notes per unique
    "client uniques": client_uniques,
    "keywords": lambda: filled("data/keywords/keywords.jsonl"),
    "conditions": lambda: filled("data/conditions/conditions.jsonl"),     # Path of Building's reader makes them, which doesn't run on Windows
    "ladder": lambda: any((ROOT / "data" / "ladder").glob("20*")),
    "monsters": lambda: filled("data/monsters-1_0/monsters.tsv"),
    "captures": lambda: filled("research/raw/2026-12-21_official-1.0.0c-notes.txt"),  # other people's texts, never shared
    "own builds": own_builds,
    "own projects": lambda: filled("projects/chayula-poison-monk/README.md"),
}
left_out: list[str] = []


def leave_out(name: str, *what: str) -> bool:
    """True, and noted, when this copy lacks some of the data."""
    missing = [] if os.environ.get("POE2_ALL_TESTS") == "1" else [w for w in what if not HAVE[w]()]
    if missing:
        left_out.append(f"LEFT OUT {name} (needs {', '.join(missing)})")
    return bool(missing)


def needs(*what: str):
    """Mark one test, or a class for every test in it."""
    def mark(test):
        tests = [getattr(test, n) for n in dir(test) if n.startswith("test_")] if isinstance(test, type) else [test]
        return None if any([leave_out(t.__qualname__, *what) for t in tests]) else test  # unittest passes over None
    return mark


atexit.register(lambda: print("\n".join(left_out)) if left_out else None)
