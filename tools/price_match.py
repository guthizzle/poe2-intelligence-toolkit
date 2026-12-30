"""Finds the saved listings that a buyer would choose between, for `python tools/listings.py value` and `backtest`.

Two rares almost never share every modifier, so an item is reduced to what buyers compare: damage per second and defences at
20% quality, total resistance and life, and the lines that
are worth most on such an item, which the saved listings say (tools/line_worth.py). A listing without one of the item's key lines is never its match, however alike the rest is: a staff with +4 melee levels asked 154 to 275 divines on 2026-12-25
where staves of equal damage without it asked 8 to 56. Stdlib only.
"""
from __future__ import annotations

import math
import re
import statistics

import mods
from line_worth import LEVELS, Worth

BASE_QUALITY = 20     # the trade site counts every weapon and armour at 20% quality
DEFENCES = {"es": "energy shield", "ar": "armour", "ev": "evasion"}
ALIKE = 0.75          # a key line's roll, smaller through larger, to count as the same line. Levels must be equal
GOOD = 0.97           # as good as the item, allowing for rounding
CLOSE, NEAR = 1.0, 2.5   # distances: `backtest` shows how far off an estimate at each one is
NEIGHBOURS = 5
SHARE = 5   # distance for the whole of the most damage or defence a base can roll: near the top a tenth more is most of the price. 2 to 10 did about as well
LEAST = 3


def worth() -> Worth:
    """What every line is worth by the saved listings of this copy."""
    import item_value   # it reads this module
    return item_value.line_worth()


def pool_of(item: dict) -> str:
    """The kind of item, for one that names only its base."""
    import listings   # it reads this module
    return item.get("pool") or listings.bases().get(item.get("base"), "")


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


def lacks(known: Worth, pool: str, item: dict[str, float], other: dict[str, float]) -> list[str]:
    """The item's key lines that the other listing doesn't have at a like roll."""
    return [k for k, v in item.items() if known.key(pool, k)
            and (other.get(k, 0) != v if LEVELS.search(k) else ratio(v, other.get(k, 0)) < ALIKE)]


def extra_levels(item: dict[str, float], other: dict[str, float]) -> bool:
    return any(LEVELS.search(k) and k not in item for k in other)


def distance(known: Worth, pool: str, a: dict[str, float], b: dict[str, float]) -> float:
    return sum(known.weight(pool, k) * (1 - ratio(a.get(k, 0), b.get(k, 0))) for k in a.keys() | b.keys())


def share(i: dict) -> float:
    """Damage or defence as a share of the most the base can roll (tools/value_model.py), 0 when the item doesn't say."""
    return i.get("share") or i.get("defence") or 0.0


def as_good(known: Worth, pool: str, item: dict[str, float], other: dict[str, float]) -> bool:
    """The other listing is at least as good in everything a buyer weighs."""
    return all(other.get(k, 0) >= GOOD * v for k, v in item.items() if known.pays(pool, k))


def match(item: dict, others: list[dict]) -> dict:
    """item and others hold "base", "corrupted" and "features"; others also "div". Returns "near" (the closest listings with all
    key lines, nearest first), "better" (those at least as good, cheapest first) and "nowhere" (key lines no listing has)."""
    want, pool, known = item["features"], pool_of(item), worth()
    missing = [lacks(known, pool, want, o["features"]) for o in others]
    nowhere = [k for k in want if known.key(pool, k) and all(k in m for m in missing)]
    near, better = [], []
    for o, lost in zip(others, missing):
        good = o["base"] == item["base"] and as_good(known, pool, want, o["features"])
        if lost and not good:
            continue
        d = distance(known, pool, want, o["features"]) + 0.5 * (o["base"] != item["base"]) + 0.7 * (o["corrupted"] != item["corrupted"]) + SHARE * abs(share(o) - share(item))
        if not lost and d <= NEAR and not extra_levels(want, o["features"]):
            near.append({**o, "distance": d})
        if good:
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
