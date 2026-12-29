"""Finds the saved listings that a buyer would choose between, for `python tools/listings.py value` and `backtest`.

Two rares almost never share every modifier, so an item is reduced to what buyers compare: damage per second and defences at
20% quality, total resistance and life, and the lines they search for by name (KEY). A listing without one of the item's key
lines is never its match, however alike the rest is: a staff with +4 melee levels asked 154 to 275 divines on 2026-12-25
where staves of equal damage without it asked 8 to 56. Stdlib only.
"""
from __future__ import annotations

import math
import re
import statistics
from functools import lru_cache

import mods

BASE_QUALITY = 20     # the trade site counts every weapon and armour at 20% quality
DEFENCES = {"es": "energy shield", "ar": "armour", "ev": "evasion"}
KEY = re.compile(r"level of all|movement speed|\bspirit\b|rarity of items|maximum (?:frenzy|power|endurance) charges"
                 r"|additional (?:arrow|projectile)|extra projectile|extra damage|spell damage")
LEVELS = re.compile(r"level of all")
WANTED = re.compile(r"cast speed|critical")   # raise the price, but aren't what the item is searched by
SEARCHED = {"res", "life"}
ALIKE = 0.75          # a key line's roll, smaller through larger, to count as the same line. Levels must be equal
GOOD = 0.97           # as good as the item, allowing for rounding
CLOSE, NEAR = 1.0, 2.5   # distances: `backtest` shows how far off an estimate at each one is
NEIGHBOURS = 5
LEAST = 3


@lru_cache(None)
def weight(line: str) -> float:
    if line == "dps" or line in DEFENCES:
        return 3
    if KEY.search(line) or WANTED.search(line):
        return 2
    return 1 if line in SEARCHED or line.endswith("increased attack speed") else 0.35


def features(own: list[str], stats: dict[str, float]) -> dict[str, float]:
    """{line: total} of an item's own mods (no runes, enchants or implicits) and its damage or defences at 20% quality.
    Mods already inside the damage or defence total are left out."""
    up = (100 + BASE_QUALITY) / (100 + min(stats.get("quality", 0), BASE_QUALITY))
    out: dict[str, float] = {}
    if stats.get("pdps") or stats.get("edps"):
        out["dps"] = stats.get("pdps", 0) * up + stats.get("edps", 0)
    out |= {k: stats[k] * up for k in DEFENCES if stats.get(k)}
    for text in (line for mod in own for line in mod.split(" / ")):
        low = text.lower()
        numbers = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", low)]
        if not numbers:
            continue
        if "dps" in out and re.search(r"^adds .*(?:physical|fire|cold|lightning) damage$|increased physical damage$", low):
            continue
        if any(k in out for k in DEFENCES) and re.search(r"^(?:\+?[\d.]+%? (?:to|increased) )(?:maximum )?(?:armour|evasion|energy shield)", low):
            continue
        value, line = sum(numbers[:2]) / 2 if low.startswith("adds") else numbers[0], mods.shape(text)
        if (res := re.search(r"^\+.* to (.*?) resistances?$", low)):
            line, value = "res", value * (3 if "all elemental" in low else res[1].count(" and ") + 1)
        elif re.search(r"^gain [\d.]+% of damage as extra ", low):   # the elements are worth about the same
            line = "extra damage"
        elif re.search(r"^\+.* to maximum life$", low):
            line = "life"
        out[line] = out.get(line, 0) + value
    return out


def base_hit(p: dict) -> dict[str, float]:
    """{"physical", "elemental", "chaos": middle of one hit} of a base without any modifier, from its properties in the item-base table."""
    middle = lambda kind: (p.get(f"{kind}_min", 0) + p.get(f"{kind}_max", 0)) / 2  # noqa: E731
    return {"physical": middle("own_physical" if "own_physical_max" in p else "physical_damage"), "elemental": sum(middle(f"{k}_damage") for k in ("fire", "cold", "lightning")),
            "chaos": middle("chaos_damage")}


def ratio(a: float, b: float) -> float:
    return min(a, b) / max(a, b) if max(a, b) else 1.0


def lacks(item: dict[str, float], other: dict[str, float]) -> list[str]:
    """The item's key lines that the other listing doesn't have at a like roll."""
    return [k for k, v in item.items() if KEY.search(k)
            and (other.get(k, 0) != v if LEVELS.search(k) else ratio(v, other.get(k, 0)) < ALIKE)]


def extra_levels(item: dict[str, float], other: dict[str, float]) -> bool:
    return any(LEVELS.search(k) and k not in item for k in other)


def distance(a: dict[str, float], b: dict[str, float]) -> float:
    return sum(weight(k) * (1 - ratio(a.get(k, 0), b.get(k, 0))) for k in a.keys() | b.keys())


def as_good(item: dict[str, float], other: dict[str, float]) -> bool:
    """The other listing is at least as good in everything a buyer weighs."""
    return all(other.get(k, 0) >= GOOD * v for k, v in item.items() if weight(k) >= 1)


def match(item: dict, others: list[dict]) -> dict:
    """item and others hold "base", "corrupted" and "features"; others also "div". Returns "near" (the closest listings with all
    key lines, nearest first), "better" (those at least as good, cheapest first) and "nowhere" (key lines no listing has)."""
    want = item["features"]
    missing = [lacks(want, o["features"]) for o in others]
    nowhere = [k for k in want if KEY.search(k) and all(k in m for m in missing)]
    near, better = [], []
    for o, lost in zip(others, missing):
        if lost and not (as_good(want, o["features"]) and o["base"] == item["base"]):
            continue
        d = distance(want, o["features"]) + 0.5 * (o["base"] != item["base"]) + 0.7 * (o["corrupted"] != item["corrupted"])
        if not lost and d <= NEAR and not extra_levels(want, o["features"]):
            near.append({**o, "distance": d})
        if as_good(want, o["features"]) and o["base"] == item["base"]:
            better.append({**o, "distance": d})
    return {"near": sorted(near, key=lambda o: o["distance"])[:NEIGHBOURS], "better": sorted(better, key=lambda o: o["div"]),
            "nowhere": nowhere}


def estimate(near: list[dict]) -> float | None:
    """What the nearest listings ask, the closest counting most. None with fewer than three."""
    if len(near) < LEAST:
        return None
    by = [1 / (0.3 + o["distance"]) for o in near]
    return math.exp(sum(w * math.log(o["div"]) for w, o in zip(by, near)) / sum(by))


def capped(guess: float | None, better: list[dict]) -> float | None:
    """Never above the second cheapest listing that is at least as good, or the only one: a single bargain isn't the market."""
    return min(guess, better[:2][-1]["div"]) if guess and better else guess


def missed_by(pairs: list[tuple[float, float]]) -> str:
    """How far estimates were from the asks: '1.3x in the middle, 80% within 2.2x'."""
    off = sorted(math.exp(abs(math.log(a / b))) for a, b in pairs)
    return f"{statistics.median(off):.2f}x in the middle, 80% within {off[int(0.8 * (len(off) - 1))]:.2f}x"
