#!/usr/bin/env python3
"""Uniques of which no two copies are alike: a Mageblood drops with four Legacies out of fourteen, so the cheapest one on the market says little
about the one a build asks for. Here is which Legacies a copy has, the copies in the saved listings, and what this very one asks. beside() does it for any
other unique: its rolls against the range they are made with, and the saved copies at least as good.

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
SLOTS = re.compile(r"Has (\d) Charm Slots?")      # one or two on a belt that dropped
NUMBER = re.compile(r"-?\d+(?:\.\d+)?")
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


def slots(text: str) -> int:
    """How many charms this copy holds; 0 when it isn't said."""
    m = SLOTS.search(text)
    return int(m[1]) if m else 0


@lru_cache(None)
def listed() -> tuple[dict, ...]:
    """The Magebloods in the saved listings, cheapest first: {"div", "legacies", "effect", "slots", "seen"}."""
    import listings
    out = []
    for r in listings.saved(None):
        picks = tuple(sorted(x.strip() for x in r["mods"].split(" | ") if LEGACY.fullmatch(x.strip())))
        if picks and r["div"] and not r["gone"]:
            out.append({"div": r["div"], "legacies": picks, "effect": effect(r["mods"]), "slots": slots(r["mods"]), "seen": r["time"]})
    return tuple(sorted(out, key=lambda r: r["div"]))


def copies(raw: str) -> list[str]:
    """This Mageblood as each of the cheapest saved listings has it."""
    def worn(r: dict) -> str:
        text = EFFECT.sub(rf"\g<1>{r['effect']:.0f}\g<3>", with_legacies(raw, r["legacies"]))
        if not r["slots"]:
            return text
        return re.sub(r"(?m)^Charm Slots: \d", f"Charm Slots: {r['slots']}", SLOTS.sub(f"Has {r['slots']} Charm Slot{'s' * (r['slots'] > 1)}", text))
    return list(dict.fromkeys(map(worn, listed()[:SHOWN])))


def fewer_charms(raw: str) -> float | None:
    """What the cheapest saved copy with these Legacies asks when each holds fewer charms than this one: the least this one costs."""
    alike = [r for r in listed() if legacies(raw) and r["legacies"] == legacies(raw)]
    return alike[0]["div"] if alike and ask(raw)[0] is None else None


def ask(raw: str) -> tuple[float | None, str]:
    """(what the cheapest saved copy at least this good asks, in words); None when none is saved, with how rare it is."""
    picks, much = legacies(raw), effect(raw) if len(set(legacies(raw))) < len(legacies(raw)) else 0.0   # without a duplicate the effect does nothing
    alike = [r for r in listed() if r["legacies"] == picks and r["effect"] >= much - 0.5]
    held = slots(raw)
    if fits := [r for r in alike if not r["slots"] or r["slots"] >= held]:
        return fits[0]["div"], f"a saved listing with these Legacies, {fits[0]['seen']:%Y-%m-%d}" + ("" if fits[0]["slots"] or not held else f"; how many charm slots it has isn't saved, yours has {held}")
    if alike:
        return None, f"yours holds {held} charms, and every saved copy with these Legacies holds {max(r['slots'] for r in alike)}: the cheapest asks {alike[0]['div']:.3g} div, {alike[0]['seen']:%Y-%m-%d}. Wear it with that many, or find one with {held}"
    return None, f"no saved listing has {', '.join(x.removeprefix('Legacy of ') for x in picks)}: one copy in {1 / odds(picks):,.0f} does, and the cheapest of any kind says nothing about it"


PICKED = ("Heart of the Well", "Prism of Belief", "Megalomaniac", "Pale Sovereign's Demand")    # jewels whose every line differs from copy to copy
OF_VARIANT = re.compile(r"^(?:\{variant:([\d,]+)\}|\{group:([\d,]+)\})+")


def of_today(raw: str) -> str:
    """Path of Building's text of a unique without the lines of older versions."""
    lines = [x.strip() for x in raw.strip().split("\n")]
    now = next((m[1] for x in lines if (m := re.fullmatch(r"Selected Version: (\d+)", x))), "")
    kept = [x for x in lines if not re.match(r"(Selected )?Version: ", x) and not ((m := re.match(r"\{version:([\d,]+)\}", x)) and now not in m[1].split(","))]
    return "\n".join(re.sub(r"^\{version:[\d,]+\}", "", x) for x in kept)


def ask_lines(raw: str, saved: list[dict] | None = None) -> tuple[float | None, str]:
    """saved: listings.saved(None), for who asks often. (what the cheapest saved copy with all lines of this jewel asks, in words); None when none is saved. Rolls count: one at least as good."""
    import listings
    shape = lambda x: NUMBER.sub("#", re.sub(r"\(.*?\)", "#", untagged(x))).replace("+", "")  # noqa: E731
    size = lambda x: [float(n) for n in NUMBER.findall(re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", lambda m: f"{(float(m[1]) + float(m[2])) / 2:g}", untagged(x)))]  # noqa: E731
    head, _, body = raw.strip().partition("\nImplicits: ")
    name, want = head.split("\n")[1].strip(), [x for x in body.split("\n")[1:] if x and x != "Corrupted"]
    rows = [r for r in (listings.saved(None) if saved is None else saved) if r["base"].startswith(name) and r["div"] and not r["gone"]]
    def has(r: dict) -> bool:
        there = {shape(x): size(x) for x in re.sub(r" \{\w+\}", "", r["mods"]).split(" | ")}
        return all(shape(x) in there and all(a >= b - 0.01 for a, b in zip(there[shape(x)], size(x))) for x in want)
    fits = sorted((r for r in rows if has(r)), key=lambda r: r["div"])
    if fits:
        return float(fits[0]["div"]), f"{len(fits)} saved {'copy' if len(fits) == 1 else 'copies'} for sale, from {float(fits[0]['div']):.3g} div ({fits[0]['time']:%Y-%m-%d})"
    return None, f"no copy like it among the {len(rows)} saved listings of it" if rows else "no listing of it was ever saved, so whether one is for sale is unknown"


def choices(raw: str) -> list[list[str]]:
    """For each line such a jewel has: the lines that can stand there. raw: Path of Building's own text, which names them all as variants."""
    lines = [x.strip() for x in raw.strip().split("\n")]
    names = [x.split(": ", 1)[1] for x in lines if x.startswith("Variant: ")]
    of: dict[int, list[str]] = {}
    groups: dict[str, list[int]] = {}
    for x in lines:
        if not (m := OF_VARIANT.match(x)) or not m[1]:
            continue
        for v in map(int, m[1].split(",")):
            of.setdefault(v, []).append(x[m.end():])
            for g in (m[2] or "").split(",") if m[2] else ():
                if v not in groups.setdefault(g, []):
                    groups[g].append(v)
    if groups:
        places = list(groups.values())
    else:
        kind = [n.split()[0] if n.split()[0] in ("Prefix", "Suffix") else "" for n in names]
        picked = [int(m[1]) for x in lines if (m := re.fullmatch(r"Selected (?:Alt )?Variant(?: \w+)?: (\d+)", x))]
        places = [[v for v in of if kind[v - 1] == kind[p - 1]] for p in picked]
    return [[line for v in place if (line := "\n".join(of[v]).strip())] for place in places]     # "none of them" is a variant too


def with_lines(raw: str, picks: list[str]) -> str:
    """This jewel with only these lines, as a copy that dropped has them; the lines nobody chose are left out."""
    kept = [x for x in (y.strip() for y in raw.strip().split("\n"))
            if not OF_VARIANT.match(x) and not re.match(r"(Variant|Selected (Alt )?Variant.*|Has Alt Variant.*|Allow Duplicate Variants|Unique ID|Implicits):|Corrupted$", x)]
    own = [x for p in picks for x in p.split("\n")]
    above = [x for x in own if "{enchant}" in x]
    return "\n".join([*kept, f"Implicits: {len(above)}", *above, *(x for x in own if x not in above), *["Corrupted"] * ("\nCorrupted" in raw)])


def lines_of(name: str, own: list[str]) -> list[dict]:
    """The lines of this unique that roll, as this copy has them: {"line", "shape", "value", "low", "high", "up": a bigger number is better}. A line that isn't its own is left out."""
    import trade_link
    out = []
    for text, _ in trade_link.unique_rolls(name):
        worst, best = (float(NUMBER.search(x)[0]) for x in trade_link.worst_best(text))
        if (mine := next((x for x in own if trade_link.shape(x) == trade_link.shape(text)), None)) and (size := NUMBER.search(mine)):
            out.append({"line": mine, "shape": trade_link.shape(text), "value": float(size[0]), "low": min(worst, best), "high": max(worst, best), "up": best >= worst})
    return out


def beside(name: str, base: str, own: list[str], market: float | None) -> list[str]:
    """What this copy of a unique is worth, in lines to print. market: what the cheapest copy with any roll asks."""
    import listings
    import trade_link
    rolls = lines_of(name, own)
    past = [r for r in rolls if (r["value"] > r["high"] if r["up"] else r["value"] < r["low"])]
    said = [f"{r['line']}: made with {r['low']:g} to {r['high']:g}" + (", so this is past the best a copy drops with" if r in past else "") for r in rolls]
    found = []
    for r in listings.saved(None):
        if r["base"] != base or not r["div"] or r["gone"]:
            continue
        has = {trade_link.shape(x): float(n[0]) for x in listings.own_mods(r["mods"].split(" | ")) if (n := NUMBER.search(x))}
        if rolls and all(x["shape"] in has for x in rolls):
            found.append((r["div"], r["time"], all(has[x["shape"]] >= x["value"] if x["up"] else has[x["shape"]] <= x["value"] for x in rolls), has))
    good = sorted((f for f in found if f[2]), key=lambda f: f[0])
    if found:
        said.append(f"{len(found)} saved copies ask {min(f[0] for f in found):.3g} to {max(f[0] for f in found):.3g} div; {len(good)} of them have every roll at least as good")
    floor = f"{market:.3g} div for the cheapest copy with any roll" if market else "no market price saved for it"
    if good:
        return [*said, f"Worth: about {max(good[0][0], market or 0):.3g} div. The cheapest saved copy at least as good asked {good[0][0]:.3g} on {good[0][1]:%Y-%m-%d}; now {floor}. "
                       "An added socket or another corruption isn't compared: look at those yourself"]
    if past:
        return [*said, f"NO ESTIMATE from saved copies: none is as good, and {floor} is only the least it is worth. Search for copies with that line from {past[0]['high']:g}, or decide yourself: "
                       "how much more the line does for the build that wears it, and call it an estimate"]
    return [*said, f"Worth: {floor}" + (". No saved copy has every roll as good, so a high roll of the line builds want asks more: search for it before you sell" if rolls else "")]
