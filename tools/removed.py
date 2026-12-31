"""What 1.0 took out of the game: gems, bases and uniques that a list still names. tools/db.py asks this while it builds the game database,
and keeps the answer in the columns obtainable and why_not. Stdlib only.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import pob_sync

# Named one by one in the 1.0.0 notes; the client export still lists them.
REMOVED_BASES = {"Stout Crossbow", "Legacy of Kingsguard"}
REMOVED_BASE_PATTERN = re.compile(r"\bVision Rune$")


def gem_gone(row):
    """Why this gem can't be had in 1.0, or None."""
    if row["notes_1_0"] == "unobtainable":
        return "can no longer be obtained (1.0.0 notes)"
    if row["data_status"].startswith("legacy"):
        return "marked legacy in PoB"
    if "marked unused" in row["data_status"]:
        return "marked unused in the client"
    return None


def gem_known(row):
    """False for a row that is only a name: an old name, or a gem whose text nobody has published."""
    return not row["data_status"].startswith(("unknown", "old name"))


def removed_base(name):
    return name in REMOVED_BASES or bool(REMOVED_BASE_PATTERN.search(name))


@lru_cache(None)
def uniques(pob: Path | None = None) -> set[str]:
    """Names, in small letters, of the uniques Path of Building marks as no longer obtainable."""
    out, pob = set(), pob or pob_sync.folder() / "src"
    for path in (pob / "Data" / "Uniques").rglob("*.lua"):
        for block in re.split(r"\[\[", path.read_text(encoding="utf-8"))[1:]:
            block = block.split("]]")[0].strip()
            if "Source: No longer obtainable" in block:
                out.add(block.split("\n")[0].strip().lower())
    return out
