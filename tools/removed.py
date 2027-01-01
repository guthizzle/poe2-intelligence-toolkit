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
REMOVED_BASE_PATTERN = re.compile(r"\b(Vision|Tempered) Rune$")     # Tempered: in no note, but no combination makes one and nobody has ever sold one on the exchange
# A white support is a runic one, made by a runeshape combination. Lineage supports that Path of Building doesn't mark as such: each is sold under its own name.
SOLD = {"Bhatair's Vengeance", "Lundara's Gale", "Zarokh's Revolt"}
# Skills that no uncut gem, item, passive or runeshape combination gives (items/gem-sources). Shield Throw and Sulphite Grenade never came out.
NO_SOURCE = {"Cast on Melee Kill", "Cast on Melee Stun", "Curse on Block", "Shield Throw", "Sulphite Grenade"}


def gem_gone(row):
    """Why this gem can't be had in 1.0, or None."""
    if row["notes_1_0"] == "unobtainable":
        return "can no longer be obtained (1.0.0 notes)"
    if row["data_status"].startswith("legacy"):
        return "marked legacy in PoB"
    if "marked unused" in row["data_status"]:
        return "marked unused in the client"
    if row["kind"] == "support" and row["source"] == "other" and row["colour"] != "white" and gem_known(row) and row["name"] not in SOLD:
        return "no longer in the game: no uncut gem or runeshape combination makes it, and no item or passive gives it. Path of Building still lists it"
    if row["name"] in NO_SOURCE:
        return "nothing in the game gives it. Path of Building still lists it"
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
