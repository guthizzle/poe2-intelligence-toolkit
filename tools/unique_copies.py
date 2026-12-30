#!/usr/bin/env python3
"""Uniques of which no two copies are alike: a Mageblood drops with four Legacies out of fourteen, so the cheapest one on the market says little
about the one a build asks for. Here is which Legacies a copy has, the copies in the saved listings, and what this very one asks.

Imported by obtainable.py (prices) and gear_search.py (which copies to try). Stdlib only.
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from functools import lru_cache
from math import factorial, prod
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import db  # noqa: E402

LEGACY = re.compile(r"Legacy of \w+")
EFFECT = re.compile(r"(All Mage's Legacies have )(\(?\d+[-\d)]*)(% increased effect)")
SHOWN = 20           # copies tried by a search, the cheapest first


def untagged(line: str) -> str:
    return re.sub(r"\{[^}]*\}", "", line).strip()


@lru_cache(None)
def every_legacy() -> tuple[str, ...]:
    """The Legacies there are. A table built from Path of Building alone has them among the item's own lines."""
    u = next(u for u in db.rows(ROOT / "data/uniques/uniques.jsonl") if u["name"] == "Mageblood")
    return tuple(sorted({x for x in [*u["some_copies"], *u["explicit"]] if LEGACY.fullmatch(x)}))


def legacies(raw: str) -> tuple[str, ...]:
    """The Legacies on this Mageblood, () for any other item."""
    lines = [x.strip() for x in raw.strip().split("\n")]
    if len(lines) < 2 or lines[1] != "Mageblood":
        return ()
    picked = [m[1] for x in lines if (m := re.fullmatch(r"Selected (?:Alt )?Variant(?: \w+)?: (\d+)", x))]
    named = [x.split(": ")[1] for x in lines if x.startswith("Variant: ")]
    if named:
        return tuple(sorted(named[int(i) - 1] for i in picked if LEGACY.fullmatch(named[int(i) - 1])))
    return tuple(sorted(t for x in lines if LEGACY.fullmatch(t := untagged(x))))


def with_legacies(raw: str, picks: tuple[str, ...]) -> str:
    """This Mageblood with other Legacies, written as a dropped one has them."""
    lines = [x.strip() for x in raw.strip().split("\n")]
    kept = [x for x in lines if not LEGACY.fullmatch(untagged(x)) and not re.match(r"(Variant|Selected (Alt )?Variant( \w+)?|Has Alt Variant( \w+)?|Allow Duplicate Variants|Unique ID):", x)]
    end = kept.index("Corrupted") if "Corrupted" in kept else len(kept)
    return "\n".join([*kept[:end], *picks, *kept[end:]])


def odds(picks: tuple[str, ...]) -> float:
    """How many copies in one have exactly these Legacies, each picked alike."""
    return factorial(len(picks)) / prod(map(factorial, Counter(picks).values())) / len(every_legacy()) ** len(picks)


def effect(raw: str) -> float:
    """The increased effect for each duplicate on this copy; the middle of a range."""
    m = EFFECT.search(raw)
    numbers = [float(x) for x in re.findall(r"\d+", m[2])] if m else []
    return sum(numbers) / len(numbers) if numbers else 0.0


@lru_cache(None)
def listed() -> tuple[dict, ...]:
    """The Magebloods in the saved listings, cheapest first: {"div", "legacies", "effect", "seen"}."""
    import listings
    out = []
    for r in listings.saved(None):
        picks = tuple(sorted(x.strip() for x in r["mods"].split(" | ") if LEGACY.fullmatch(x.strip())))
        if picks and r["div"] and not r["gone"]:
            out.append({"div": r["div"], "legacies": picks, "effect": effect(r["mods"]), "seen": r["time"]})
    return tuple(sorted(out, key=lambda r: r["div"]))


def copies(raw: str) -> list[str]:
    """This Mageblood as each of the cheapest saved listings has it."""
    return list(dict.fromkeys(EFFECT.sub(rf"\g<1>{r['effect']:.0f}\g<3>", with_legacies(raw, r["legacies"])) for r in listed()[:SHOWN]))


def ask(raw: str) -> tuple[float | None, str]:
    """(what the cheapest saved copy at least this good asks, in words); None when none is saved, with how rare it is."""
    picks, much = legacies(raw), effect(raw) if len(set(legacies(raw))) < len(legacies(raw)) else 0.0   # without a duplicate the effect does nothing
    if fits := [r for r in listed() if r["legacies"] == picks and r["effect"] >= much - 0.5]:
        return fits[0]["div"], f"a saved listing with these Legacies, {fits[0]['seen']:%Y-%m-%d}"
    return None, f"no saved listing has {', '.join(x.removeprefix('Legacy of ') for x in picks)}: one copy in {1 / odds(picks):,.0f} does, and the cheapest of any kind says nothing about it"
