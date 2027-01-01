"""What each line of a rare is worth, learned from saved listings of every kind, for `python tools/item_value.py`.

A Gaussian process on the log of the asks. An item's price is a start for its kind, times a factor for each of its lines, times a pull
towards what the listings nearest to it ask. A line has one worth everywhere and may differ by slot, so a line never seen on this kind
of item is still judged by what it does on others. What a corruption added, locked lines and open slots count too. The day doesn't:
a trend drawn on from two days made the prices of 55 new listings worse (2.0 times off, 1.6 without). The model also says how unsure
it is of each item, and that is how far off it turned out to be. A listing up for over a day asks 1.18 times what fresh ones like it do (2026-12-28), as the cheap ones are gone: that is taken out. Four things carry a line across kinds: how much damage it adds, how
near it is to the best tier this base can roll, how rare that tier is, and whether it only drops from a special source.

The top is steeper than the rest. A weapon at half of the damage the best natural one of its base has asked 26 divines in the middle on
2026-12-28, at 0.7 of it 150, at 0.8 685 and at 0.9 1,050. So a weapon also counts by that share, other gear by how many wanted lines
are near their best roll, and levels above what a base can roll (sanctified) count apart. With the dearest listings of a kind hidden,
the ones asking 300 or more came out at 0.52 of their ask in the middle instead of 0.38: still low. Nothing here ships with prices: it learns from the listings in this copy.
Which lines are worth money is learned from them too (tools/line_worth.py). Stdlib only.
"""
from __future__ import annotations

import copy
import itertools
import json
import math
import re
import secrets
import statistics
import zipfile
from array import array
from collections import Counter, defaultdict
from datetime import datetime
from functools import cached_property, lru_cache
from pathlib import Path

import db
import mods
import price_match
from line_worth import Worth, slot, usual_most
from linear import backward, cholesky, dot, forward, table_dot

# Damage for one more skill level: Path of Building 0.28.0 (b949cfcb0de8), middle of the player skills there. Attacks: base
# damage, level 20 to 24 (95 melee, 60 projectile). Spells: flat damage, level 20 to 26 (63 skills). Minions: not worked out.
GROWTH = {"melee": 1.052, "projectile": 1.067, "attack": 1.057, "spell": 1.136, "minion": 1.0}
# Settings of the model, chosen on 1,956 listings, 2026-12-25; a wide range of them does as well
PART = 0.25          # how freely one part of an item moves the price
NEAR = 2.0           # how freely the listings nearest to an item do
REACH = 3.0          # how far that carries
NOISE = 0.2          # what two identical items' asks still differ by: 1.35 times in the middle
APART = ((r"^dps$", 3.5), (r"^(es|ar|ev)$", 4), ("level of all", 2.5))   # how much these set two items apart
LINE = 0.2, 1.0, 8   # and any other line: at least, times the square of its learned worth, at most. 0.7 to 3 and 6 to 12 did as well
PHYSICAL = 2.0        # how much the share of a weapon's damage that is physical may move its price and set it apart (782 weapons from 3 div, each priced without
                      # itself, 2026-12-31: 1.45 times off in the middle without it, 1.41 with; 80% within 2.32 and 2.14 times)
ROUNDS = 400         # at most, of the solver
REST = 0.0069        # what solve() leaves over in the square of a spread (71 listings, 2026-12-29: 0.002 to 0.013). The bands in item_value.py were
                     # measured with it, so the exact answer from factorise() gets it added and an item keeps its confidence
CASTER = ("staves", "wands", "foci", "sceptres", "amulets", "rings")
ILVL = 82
PHYS, FLAT, SPEED = "#% increased physical damage", "adds # to # physical damage", "#% increased attack speed"
DEFENCE = "armour", "evasion", "energy_shield"
MAGNITUDE = re.compile(r"([\d.]+)% increased Explicit (\w+) Modifier magnitudes", re.I)
PAID = 1.4           # a line that surely multiplies the price by four (e to this) counts in full towards standing()
RISES = 0.5, 0.65, 0.8   # shares of the best natural damage from where the price climbs faster


@lru_cache(None)
def rollable(pool: str) -> dict[str, list[dict]]:
    """{shape: the modifiers of this kind of base with it}, each with "odds" per roll (None when unknown)."""
    out = defaultdict(list)
    for source in ("item", "desecrated"):
        rows = mods.load(pool, source)
        odds = mods.odds(rows, ILVL, 0, []) if source == "item" else {}
        for m in rows:
            found = re.findall(r"\d+", m["text"])
            out[mods.shape(m["text"].replace(" (Local)", ""))].append(
                {"tier": m["tier"], "ilvl": m["ilvl"], "side": m["generation_type"], "odds": odds.get(m["id"]), "top": int(found[-1]) if found else 0})
    return out


def rarity(pool: str, text: str) -> dict | None:
    """The best tier this roll can be: "side", "odds" of that tier or better per roll, and how many levels "below" the best one
    it is for a skill level line. None when this base can't roll it by itself (essences, alloys, corruption)."""
    tiers = rollable(pool).get(mods.shape(text))
    numbers = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)]
    if not tiers or not numbers:
        return None
    reach = [m for m in tiers if m["top"] >= numbers[-1]] or [max(tiers, key=lambda m: m["top"])]
    least = min(m["ilvl"] for m in reach)
    odds = [m["odds"] for m in tiers if m["ilvl"] >= least]
    return {"side": reach[0]["side"], "odds": sum(odds) if all(odds) else None, "below": max(m["top"] for m in tiers) - numbers[0]}


@lru_cache(None)
def special() -> set[str]:
    """Shapes no ordinary drop, essence or alloy gives, such as skill levels on a ring from the Genesis Tree."""
    return {mods.shape(m["text"].replace(" (Local)", "")) for m in db.rows(mods.MODS) if not m["pools"] and not m.get("essences") and m["domain"] == "item"}


@lru_cache(None)
def best_tiers() -> dict[str, tuple[float, float, int]]:
    """{shape: (lowest, highest, level needed)} of the best tier of modifiers only the Genesis Tree gives, which no pool lists."""
    out: dict = {}
    for m in db.rows(mods.MODS):
        if m["domain"] == "item" and any(t.startswith("genesis_tree") for t in m["spawn_tags"]) and (size := reach(m["text"])):
            key = mods.shape(m["text"].replace(" (Local)", ""))
            out[key] = max(out.get(key, (*size, 0)), (*size, m["ilvl"]))
    return out


def numbers(text: str) -> list[float]:
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)]


@lru_cache(None)
def tops(pool: str) -> dict[str, float]:
    """{shape: the numbers of its best natural roll, added up}, single lines only. PHYS + "+" is the physical line that comes with another."""
    out: dict[str, float] = {}
    for source in ("item", "desecrated"):
        for m in mods.load(pool, source):
            text = m["text"].replace(" (Local)", "")
            high = [float(b or c) for b, c in re.findall(r"\([\d.]+-([\d.]+)\)|(\d+(?:\.\d+)?)", text)]
            key = mods.shape(text)
            if "|" in key and PHYS in key.split("|") and re.search(r"increased Physical Damage", text.split("\n")[0]):
                key, high = PHYS + "+", high[:1]
            out[key] = max(out.get(key, 0.0), sum(high))
    return out


@lru_cache(None)
def natural_most(pool: str) -> dict[str, float]:
    """{shape of one line: the numbers of the most this base can show on it without sanctifying, added up}. One line can be several modifiers
    added together, so each family that has it counts with its best roll. That is generous on purpose: a line above it can't be natural."""
    best: dict[tuple[str, str], float] = {}
    made = slot(pool) in ("rings", "amulets", "belts")   # what only the Genesis Tree gives goes on these
    for m in db.rows(mods.MODS):
        if m["generation_type"] not in ("prefix", "suffix") or not (pool in m["pools"] or not m["pools"] and m["domain"] == "item" and (m.get("essences") or made)):
            continue
        for text in m["text"].replace(" (Local)", "").split("\n"):
            high = [float(b or c) for b, c in re.findall(r"\([\d.]+-([\d.]+)\)|(\d+(?:\.\d+)?)", text)]
            key = m["family"], mods.shape(text)
            best[key] = max(best.get(key, 0.0), sum(high))
    out: dict[str, float] = {}
    for (_, key), most in best.items():
        out[key] = out.get(key, 0.0) + most
    return out


@lru_cache(None)
def bases() -> dict[str, dict]:
    path = mods.ROOT / "data/item-bases/bases.jsonl"
    return {b["name"]: b.get("properties") or {} for b in db.rows(path)} if path.exists() else {}


@lru_cache(None)
def weapons() -> dict[str, dict]:
    return {name: has for name, has in bases().items() if has.get("attack_time")}


def natural_share(base: str, pool: str, own: list[str]) -> float | None:
    """A weapon's damage per second as a share of the best physical one its base can be without sanctifying: 1.0 is perfect. Both at 20%
    quality and without runes. None for what is no weapon."""
    w, top = weapons().get(base), tops(pool)
    if not w or FLAT not in top or PHYS not in top:
        return None
    best = 1.2 * (middle_hit(w) + top[FLAT] / 2) * (1 + (top[PHYS] + top.get(PHYS + "+", 0)) / 100) * (1 + top.get(SPEED, 0) / 100)
    physical, element, speed = hits(base, own)
    return (physical + element) * speed / best if best else None


def middle_hit(w: dict) -> float:
    return (w["physical_damage_min"] + w["physical_damage_max"]) / 2


def hits(base: str, own: list[str]) -> tuple[float, float, float]:
    """(physical damage of a middle hit, what other damage its lines add, attack speed against the plain base's) of a weapon at 20% quality, without runes."""
    flat = element = more = speed = 0.0
    for text in (line for mod in own for line in mod.split(" / ")):
        low, n = text.lower(), numbers(text)
        if re.search(r"^adds .* physical damage$", low):
            flat += sum(n) / 2
        elif re.search(r"^adds .* (?:fire|cold|lightning|chaos) damage$", low):
            element += sum(n) / 2
        elif re.search(r"^[\d.]+% increased physical damage$", low):
            more += n[0]
        elif re.search(r"^[\d.]+% (?:increased|reduced) attack speed$", low):
            speed += n[0] if "increased" in low else -n[0]
    return (middle_hit(weapons()[base]) + flat) * (1 + more / 100) * 1.2, element, 1 + speed / 100


def unshown(base: str, own: list[str]) -> dict[str, float]:
    """Damage per second and defences worked out from the base and the item's own mods, for one written down without them, under the names saved listings use.
    At 20% quality and without runes."""
    has, out = bases().get(base, {}), {}
    if base in weapons() and has.get("physical_damage_max"):
        physical, element, speed = hits(base, own)
        out = {"pdps": physical * speed * 1000 / has["attack_time"], "edps": (element + price_match.base_hit(has)["elemental"]) * speed * 1000 / has["attack_time"]}
    given = [raises(line) for mod in own for line in mod.split(" / ")]
    out |= {short: defence(base, given, (name,)) for short, name in zip(("ar", "ev", "es"), DEFENCE) if has.get(name)}
    return {k: v for k, v in out.items() if v} | ({"quality": 20} if out else {})


def raises(text: str) -> tuple[dict[str, float], dict[str, float]]:
    """({defence: flat}, {defence: percent}) a line gives this item's own armour, evasion or energy shield; both empty for any other line."""
    low = text.lower().replace(" (local)", "")
    size = r"\(?([\d.]+)(?:-([\d.]+)\))?"
    if m := re.match(rf"^\+?{size} to (?:maximum )?(armour|evasion rating|energy shield)$", low):
        return {k: float(m[2] or m[1]) for k in DEFENCE if k.replace("_", " ") in m[3]}, {}
    m = re.match(rf"^{size}% increased (.+)$", low)
    if m and all(re.fullmatch(r"armour|evasion(?: rating)?|energy shield", x.strip()) for x in re.split(r",| and ", m[3])):
        return {}, {k: float(m[2] or m[1]) for k in DEFENCE if k.replace("_", " ") in m[3]}
    return {}, {}


def defence(base: str, given: list[tuple[dict, dict]], kinds: tuple[str, ...] = DEFENCE) -> float:
    """Armour, evasion and energy shield of this base with these raises(), added up, at 20% quality and without runes."""
    has = bases()[base]
    return 1.2 * sum((has[k]["max"] + sum(flat.get(k, 0) for flat, _ in given)) * (1 + sum(more.get(k, 0) for _, more in given) / 100) for k in kinds if has.get(k))


@lru_cache(None)
def most_defence(base: str, pool: str) -> float:
    """The most defence() this base can have without sanctifying: the best three prefixes of different families. 0 for what has none."""
    if not any(bases().get(base, {}).get(k) for k in DEFENCE):
        return 0.0
    best: dict = {}
    for source in ("item", "desecrated"):
        for m in mods.load(pool, source):
            flat, more = {}, {}
            for a, b in map(raises, m["text"].split("\n")) if m["generation_type"] == "prefix" else ():
                flat, more = flat | a, more | b
            if (flat or more) and defence(base, [(flat, more)]) > defence(base, [best.get(m["family"], ({}, {}))]):
                best[m["family"]] = flat, more
    return max((defence(base, three) for three in itertools.combinations(best.values(), min(3, len(best)))), default=0.0)


def defence_share(base: str, pool: str, own: list[str]) -> float | None:
    """The same as natural_share() for armour: its defence as a share of the most its base can have."""
    most = most_defence(base, pool)
    return defence(base, [raises(line) for mod in own for line in mod.split(" / ")]) / most if most else None


def near_best(pool: str, own: list[str], total: bool) -> list[tuple[str, float]]:
    """[(line, how near its roll is to the best one this base has)] of the lines beside the item's damage or defence: 0 from three quarters of the best roll
    down, 1 for the best natural one, up to 1.5 past it (sanctified). total: the item has a damage or defence, which counts by itself. What an increase of
    the item's own modifiers adds is taken out, and rings, amulets and belts count to 1, as their quality raises rolls."""
    own = [line for mod in own for line in mod.split(" / ")]
    boosts = [(float(m[1]), m[2].lower()) for line in own if (m := MAGNITUDE.search(line))]
    most = tops(pool)
    size: dict[str, float] = defaultdict(float)
    names: dict[str, str] = {}
    for line in own:
        low, key, name = line.lower(), mods.shape(line), next(iter(price_match.features([line], {})), None)
        if name is None or MAGNITUDE.search(line) or total and (low.endswith("physical damage") and "extra" not in low or any(raises(line))):
            continue
        names[key] = name
        size[key] += sum(numbers(line)) / (1 + sum(v for v, kind in boosts if kind in low) / 100) / most[key] if most.get(key) else 1.0
    cap = 1.0 if slot(pool) in ("rings", "amulets", "belts") else 1.5
    out = [(names[k], min(nearly(q), cap)) for k, whole in size.items() for q in ([whole / 2] * 2 if whole > 1.35 else [whole])]   # a prefix and a suffix can add up
    return [(k, round(q, 4)) for k, q in out if q > 0]


def nearly(share: float) -> float:
    return min(max(0.0, share - 0.75) / 0.25, 1.5)


def paid(pool: str, line: str, worth: Worth) -> float:
    """How much buyers want a line: 0 not at all, 1 in full. Learned from the saved listings (tools/line_worth.py)."""
    return 1.0 if price_match.LEVELS.search(line) else min(1.0, max(0.0, worth.surely(pool, line) / PAID))


def standing(i: dict, worth: Worth) -> tuple[float, float]:
    """(how much of it is as good as its base can be, the part its lines beside damage or defence give). 1 for each such line at the best natural roll, less for
    a line few pay for, and 3 for damage or defence at the most its base can have, as that takes three prefixes. Six is perfect."""
    lines = sum(q * paid(i["pool"], k, worth) for k, q in i["near_best"])
    return lines + 3 * nearly(total_share(i) or 0.0), lines


def total_share(i: dict) -> float | None:
    """Its damage or defence as a share of the most its base can have. None for jewellery and the like."""
    return i["share"] if i["share"] is not None else i["defence"]


def reach(text: str) -> tuple[float, float] | None:
    """(lowest, highest) first number of a modifier as the tables write it: "(22-25)% increased ..." or "+1 to ..."."""
    found = re.search(r"\((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\)|(\d+(?:\.\d+)?)", text)
    return found and (float(found[1] or found[3]), float(found[2] or found[3]))


def top_roll(pool: str, text: str) -> tuple[float, float] | None:
    """(lowest, highest) of the best tier of a modifier only the Genesis Tree gives, when this roll is in the top fifth of that tier."""
    size, number = best_tiers().get(mods.shape(text)), re.search(r"\d+(?:\.\d+)?", text)
    if not size or not number or slot(pool) not in ("rings", "amulets", "belts") or mods.shape(text) in rollable(pool):
        return None
    low, high, _ = size
    return (low, high) if low + 0.8 * (high - low) <= float(number[0]) <= high else None


def growth(line: str) -> float:
    return next((g for kind, g in GROWTH.items() if kind in line), GROWTH["spell"])


def damage(pool: str, f: dict[str, float]) -> dict[str, float]:
    """{line: log of what it multiplies damage by}, for the lines that add damage. A caster is taken to have 300% increased
    damage and crit and 100% cast speed from the rest of the gear, so more of either adds less."""
    out = {k: v * math.log(growth(k)) for k, v in f.items() if price_match.LEVELS.search(k)}
    if "dps" in f:
        out["dps"] = math.log(f["dps"] / 1000)
    if slot(pool) in CASTER:
        for pattern, base in (("more spell damage", 100), ("increased spell damage", 400), ("^extra damage|elemental damage as extra", 150),
                              ("critical hit chance for spells", 400), ("critical spell damage", 400), ("increased cast speed", 200)):
            for k in f:
                if re.search(pattern, k):
                    out[k] = math.log(1 + f[k] / base)
    return out


def physical_share(base: str, own: list[str]) -> float | None:
    """How much of a weapon's damage per second is physical, 0 to 1. None for anything that isn't a weapon of known damage."""
    made = unshown(base, own) if base in weapons() else {}
    return made.get("pdps", 0) / whole if (whole := made.get("pdps", 0) + made.get("edps", 0)) else None


def prepared(base: str, pool: str, own: list[str], features: dict[str, float], corrupted: bool, enchants: list[str] = (), fractured: list[str] = ()) -> dict:
    """An item as the model reads it. own: its own mods as text, no runes or implicits. enchants: what a corruption added.
    fractured: those of its own mods that are locked."""
    added = {f"fractured {mods.shape(t)}": 1.0 for t in fractured}
    for t in enchants:
        size = re.search(r"\d+(?:\.\d+)?", t)
        added[f"enchant {mods.shape(t)}"] = float(size[0]) if size else 1.0
    return {"base": base, "pool": pool, "features": features, "corrupted": corrupted, "lines": len(own), "added": added,
            "open": 0 if corrupted else min(max(6 - len(own), 0), 5), "locked": sum(bool(price_match.LEVELS.search(k)) for k in added if k.startswith("fractured")),
            "rarity": {mods.shape(t): rarity(pool, t) for t in own}, "share": natural_share(base, pool, own) if "dps" in features else None,
            "physical": physical_share(base, own) if "dps" in features else None,
            "defence": (guard := defence_share(base, pool, own)), "near_best": near_best(pool, own, "dps" in features or guard is not None)}


def lacking(i: dict) -> float:
    """Skill levels short of the most this base can roll, 3 for three or more or none at all; below 0 when it has more than that."""
    return min([min(r["below"], 3) if r else 3 for k, r in i["rarity"].items() if price_match.LEVELS.search(k)], default=3)


def top_parts(i: dict, worth: Worth) -> list[tuple[str, str, float]]:
    """What an item near the best of its kind is worth on top of its lines one by one."""
    lack, share, guard = lacking(i), i["share"], i["defence"]
    full, name = (3 - max(lack, 0)) / 3, "how near it is to the best of its base"
    whole, _ = standing(i, worth)
    past = max(0.0, (total_share(i) or 0.0) - 1.0) + sum(paid(i["pool"], k, worth) * max(0.0, q - 1.08) / 4 for k, q in i["near_best"])   # 1.08: 2% over the best roll
    out = [("above natural levels", "above natural levels", -2.0 * lack)] if lack < 0 else []
    out += [(name, f"standing over {n}", 0.6 * (whole - n)) for n in (1, 2, 3, 4, 5) if whole > n] + [(name, "past the natural most", 6 * past)] * (past > 0)
    if guard is not None:
        out += [(name, "defence share", 2 * math.log(max(guard, 0.1)))] + [(name, f"defence share over {x}", 6 * (guard - x)) for x in (0.8, 0.9, 1.0) if guard > x]
    if share is None:
        return out
    over = max(0.0, share - 0.4)
    return out + [(name, "weapon", 0.3), (name, "share", 2 * math.log(max(share, 0.05))), (name, "share squared", 4 * over ** 2),
                  (name, "share with full levels", 4 * over * full)] + [(name, f"share over {x}", 6 * (share - x)) for x in RISES if share > x]


class Triangles(dict):
    """The triangles of a saved model by slot, each read when it is first asked for."""

    def __init__(self, path: Path):
        super().__init__()
        self.path = path

    def __missing__(self, name: str) -> tuple[list[list[float]], list[float]]:
        flat = array("d")
        with zipfile.ZipFile(self.path) as z:
            flat.frombytes(z.read(name if name == "parts" else f"slot {name}"))
        rows, across, at = [], [], 0
        while at < len(flat):
            end = at + len(rows)
            rows.append(flat[at:end].tolist())
            across.append(flat[end])
            at = end + 1
        self[name] = rows, across
        return self[name]


class Model:
    """A Gaussian process: the price is a weighted sum of an item's parts plus a pull towards the listings nearest to it."""

    def __init__(self, listings: list[dict], worthy: Worth | None = None):
        """listings: prepared() items that also hold "div". worthy: what their lines are worth, when that is known already."""
        self.items = [i for i in listings if i["div"]]
        self.high = usual_most(self.items, "features", "added")
        self.worthy = worthy or Worth.learned(self.items)
        self.asks = [math.log(i["div"]) for i in self.items]
        self.middle = statistics.median(self.asks) if self.asks else 0.0
        self.names: dict[str, int] = {}
        rows = [self.parts(i) for i in self.items]
        use = Counter(name for r in rows for _, name, _ in r)
        self.names = {n: j for j, n in enumerate(n for n, c in use.items() if c > 1)}
        self.at, self.size = zip(*map(self.columns, rows)) if rows else ((), ())
        self.group = defaultdict(list)
        for n, i in enumerate(self.items):
            self.group[slot(i["pool"])].append(n)
        self.factorise()
        self.pull = self.exact([y - self.middle for y in self.asks])
        self.weigh()
        self.usual: dict[str, dict[str, float]] = {}

    @cached_property
    def columns_of(self) -> list[tuple[list[int], list[float]]]:
        out: list[tuple[list[int], list[float]]] = [([], []) for _ in self.names]
        for n, (at, size) in enumerate(zip(self.at, self.size)):
            for j, x in zip(at, size):
                out[j][0].append(n)
                out[j][1].append(x)
        return out

    @cached_property
    def places(self) -> list[tuple[dict[str, float], float]]:
        return [self.place(i) for i in self.items]

    @cached_property
    def close(self) -> dict[int, tuple[list[int], list[float]]]:
        """{listing: (the listings of its slot, how near each is)}."""
        out = {}
        for ids in self.group.values():
            table = [[0.0] * len(ids) for _ in ids]
            for a, n in enumerate(ids):
                for b in range(a + 1):
                    table[a][b] = table[b][a] = self.nearness(self.items[n], self.places[n], self.items[ids[b]], self.places[ids[b]])
            out.update({n: (ids, row) for n, row in zip(ids, table)})
        return out

    @cached_property
    def scale(self) -> list[float]:
        return [PART * dot(x, x) + NEAR + NOISE for x in self.size]

    def save(self, path: Path) -> None:
        """The learned model in one file, for opened(): with the usual worth of every line and the listings it learned from."""
        for pool in {i["pool"] for i in self.items}:
            self.usually(pool)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(f"{path.name}.{secrets.token_hex(3)}.part")
        flat = lambda low: array("d", [x for row, across in zip(*low) for x in (*row, across)]).tobytes()  # noqa: E731
        with zipfile.ZipFile(part, "w") as z:
            z.writestr("model.json", json.dumps({k: getattr(self, k) for k in ("high", "middle", "asks", "names", "at", "size", "group", "pull", "weight", "usual")} | {"worthy": self.worthy.kept()}))
            z.writestr("listings.json", json.dumps(self.items, default=str), zipfile.ZIP_DEFLATED)
            z.writestr("parts", flat(self.factors[1]))
            for kind, low in self.factors[0].items():
                z.writestr(f"slot {kind}", flat(low))
        part.replace(path)

    LIGHT = "high", "middle", "asks", "names", "at", "size", "group", "pull", "weight", "usual"

    def light(self) -> dict:
        """The learned model without what spread() needs, which takes the longest to work out: for estimate() alone. Model.relit() reads it back."""
        return {k: getattr(self, k) for k in self.LIGHT} | {"worthy": self.worthy.kept()}

    @classmethod
    def relit(cls, kept: dict, listings: list[dict]) -> Model:
        out = cls.__new__(cls)
        out.items = [i for i in listings if i["div"]]
        out.__dict__.update({k: kept[k] for k in cls.LIGHT})
        out.worthy, out.group, out.factors = Worth.restored(kept["worthy"]), defaultdict(list, kept["group"]), None
        if len(out.pull) != len(out.items):
            raise ValueError(f"learned from {len(out.pull)} listings, not from these {len(out.items)}")
        return out

    @classmethod
    def opened(cls, path: Path, listings: list[dict] | None = None) -> Model:
        """A saved model. listings: the same ones, in the same order, as it learned from; without them it reads its own copy."""
        out = cls.__new__(cls)
        with zipfile.ZipFile(path) as z:
            out.items = [i for i in listings if i["div"]] if listings is not None else [{**i, "time": datetime.fromisoformat(i["time"])} for i in json.loads(z.read("listings.json"))]
            kept = json.loads(z.read("model.json"))
        out.worthy = Worth.restored(kept.pop("worthy"))
        out.__dict__.update(kept)
        if len(out.pull) != len(out.items):
            raise ValueError(f"{path.name} was learned from {len(out.pull)} listings, not from these {len(out.items)}")
        out.group = defaultdict(list, out.group)
        out.factors = Triangles(path), Triangles(path)["parts"]
        return out

    def columns(self, row: list[tuple[str, str, float]]) -> tuple[list[int], list[float]]:
        merged = defaultdict(float)
        for _, name, size in row:
            if name in self.names:
                merged[self.names[name]] += size
        return list(merged), list(merged.values())

    def weigh(self) -> None:
        self.weight = [PART * dot(map(self.pull.__getitem__, at), size) for at, size in self.columns_of]

    def place(self, i: dict) -> tuple[dict[str, float], float]:
        """Where an item stands, for how far apart two are, and its squared length."""
        out = {}
        for k, v in i["features"].items():
            much = next((m for pattern, m in APART if re.search(pattern, k)), None)
            if k == "dps" or k in price_match.DEFENCES:
                v = 3 * math.log(v / self.high.get(k, v))
            elif much is None:
                got, v = self.worthy.of(i["pool"], k), min(v / self.high.get(k, v), 1.5)
                much = min(LINE[0] + LINE[1] * got[0] ** 2, LINE[2]) if got else LINE[0]
            out[k] = math.sqrt(much) * v
        out |= {k: 1.14 * min(v / self.high.get(k, v), 1.5) for k, v in i["added"].items() if k.startswith("enchant")}
        out |= {"corrupted": 0.95 * i["corrupted"], "open": 0.26 * i["open"]}
        if i.get("physical") is not None:
            out["physical share"] = PHYSICAL * (i["physical"] - 0.6)
        return out, dot(out.values(), out.values())

    @staticmethod
    def nearness(a: dict, at: tuple, b: dict, bt: tuple) -> float:
        one, other = (at[0], bt[0]) if len(at[0]) < len(bt[0]) else (bt[0], at[0])
        far = at[1] + bt[1] - 2 * sum(v * other[k] for k, v in one.items() if k in other)
        same = 0.7 + 0.1 * (a["pool"] == b["pool"]) + 0.2 * (a["base"] == b["base"])
        return NEAR * same * math.exp(-math.sqrt(max(far, 0.0)) / REACH)

    def parts(self, i: dict) -> list[tuple[str, str, float]]:
        """(line it belongs to, factor, size) of everything the model weighs in an item."""
        pool, f, kind = i["pool"], i["features"], slot(i["pool"])
        out = [("", "start", 3.0), ("", f"pool {pool}", 1.0), ("", f"slot {kind}", 1.0), ("", f"base {i['base']}", 1.0), ("other lines", "lines", i["lines"] / 6)]
        if i.get("aged"):
            out.append(("", "unsold for a day", 0.63))   # only saved listings have it, so an item is priced as one just put up
        if i["corrupted"]:
            out.append(("corrupted", "corrupted", 1.0))
        out += [(k, k, 0.63 * min(v / self.high.get(k, v), 1.5)) for k, v in i["added"].items()]
        out += [("open slots", "open slots", 0.21 * i["open"]), ("open slots", "open slots beside a fractured skill level line", 0.21 * i["open"] * i["locked"]),
                ("fractured lines", "fractured skill level line", 0.63 * i["locked"])]
        for k, v in f.items():
            if k == "dps":
                continue   # in damage(), below
            if k in price_match.DEFENCES:
                size = math.log(v / self.high.get(k, v))
                out += [(k, k, size), (k, f"{k} on {kind}", 0.7 * size)]
            elif price_match.LEVELS.search(k):
                out += [(k, "levels", v / 4), (k, "has levels", 1.0), (k, "levels cubed", (v / 4) ** 3), (k, k, v / 4), (k, f"has {k}", 0.5),
                        (k, f"{k} on {kind}", 0.7 * v / 4)]
            else:
                size = min(v / self.high.get(k, v), 1.5)
                out += [(k, k, size), (k, f"{k} on {kind}", 0.7 * size)]
        for k, r in i["rarity"].items():
            levels = bool(price_match.LEVELS.search(k))
            if levels:
                below = r and max(0, min(r["below"], 4))
                near = 0 if below is None else max(0, 3 - below)
                out += [(k, "can't roll here" if r is None else f"{below:g} below the best", 1.0), (k, "near the best", near / 2), (k, "nearer the best", near ** 2 / 6)]
            if r and r["odds"]:
                owner = k if k in f else "other lines"
                out.append((owner, "rare levels", -math.log10(r["odds"])) if levels else (owner, "rarity", min(-math.log10(r["odds"]), 3) / 5))
            if r is None and k in special():
                owner = k if k in f else "other lines"
                out += [(owner, "special source", 1.0), (owner, f"special source, {'levels' if levels else 'other'}", 1.0)]
        for owner, name, size in top_parts(i, self.worthy):
            out += [(owner, f"top: {name}", size), (owner, f"top: {name} on {kind}", 0.7 * size)]
        if i.get("physical") is not None:   # buyers pay more for physical damage than for as much fire or cold
            size = PHYSICAL * (i["physical"] - 0.6)
            out += [("dps", "physical share", size), ("dps", f"physical share on {kind}", 0.7 * size), ("dps", f"physical share in {pool}", 0.7 * size)]
        for k, size in damage(pool, f).items():
            out += [(k, "damage", 2 * size), (k, f"damage on {kind}", 1.5 * size), (k, f"damage in {pool}", size)]
        return out

    def times(self, v: list[float]) -> list[float]:
        """How every listing bears on every other one, times v."""
        w = [PART * dot(map(v.__getitem__, at), size) for at, size in self.columns_of]
        near = {}
        for kind, ids in self.group.items():
            near[kind] = list(map(v.__getitem__, ids))
        out = []
        for n, (at, size) in enumerate(zip(self.at, self.size)):
            out.append(NOISE * v[n] + dot(map(w.__getitem__, at), size) + table_dot(self.close[n][1], near[slot(self.items[n]["pool"])]))
        return out

    def solve(self, goal: list[float], hidden: set[int] = frozenset(), start: list[float] | None = None) -> list[float]:
        """Conjugate gradients. hidden: listings to leave out, as if they weren't saved."""
        shown = [n not in hidden for n in range(len(goal))]
        x = [a * s for a, s in zip(start, shown)] if start else [0.0] * len(goal)
        r = [(g - a) * s for g, a, s in zip(goal, self.times(x), shown)] if start else [g * s for g, s in zip(goal, shown)]
        z = [a / b for a, b in zip(r, self.scale)]
        d, rz = z, dot(r, z)
        for _ in range(ROUNDS):
            if dot(r, r) < 1e-5 * len(r):
                break
            q = [a * s for a, s in zip(self.times(d), shown)]
            step = rz / dot(d, q)
            x = [a + step * b for a, b in zip(x, d)]
            r = [a - step * b for a, b in zip(r, q)]
            z = [a / b for a, b in zip(r, self.scale)]
            new = dot(r, z)
            d, rz = [a + new / rz * b for a, b in zip(z, d)], new
        return x

    def factorise(self) -> None:
        """Works out once what makes every later spread() a matter of milliseconds instead of a solve over all listings. Listings bear on each other in
        two ways: near ones of one slot (a table per slot) and through the parts all items share. So one triangle per slot and one for the parts do."""
        slots, held = {}, [[0.0] * (j + 1) for j in range(len(self.names))]
        for j, row in enumerate(held):
            row[j] = 1 / PART
        for kind, ids in self.group.items():
            low = slots[kind] = cholesky([[*self.close[n][1][:a], self.close[n][1][a] + NOISE] for a, n in enumerate(ids)])
            columns = defaultdict(lambda: [0.0] * len(ids))
            for a, n in enumerate(ids):
                for j, x in zip(self.at[n], self.size[n]):
                    columns[j][a] = x
            solved = sorted((j, forward(low, column)) for j, column in columns.items())
            for a, (j, one) in enumerate(solved):
                for k, other in solved[: a + 1]:
                    held[j][k] += table_dot(one, other)
        self.factors = slots, cholesky(held)

    def exact(self, goal: list[float]) -> list[float]:
        """What solve() closes in on, straight from the triangles of factorise(). solve() is for when listings are hidden, which these triangles don't know."""
        def alone(what: list[float]) -> list[float]:
            """As if listings bore on each other only within their slot."""
            out = [0.0] * len(what)
            for kind, ids in self.group.items():
                for n, x in zip(ids, backward(low := self.factors[0][kind], forward(low, [what[n] for n in ids]))):
                    out[n] = x
            return out
        first, parts = alone(goal), self.factors[1]
        shared = backward(parts, forward(parts, [dot(map(first.__getitem__, at), size) for at, size in self.columns_of]))
        return alone([g - dot(map(shared.__getitem__, at), size) for g, at, size in zip(goal, self.at, self.size)])

    def without(self, hidden: set[int]) -> Model:
        """The same model as if these listings weren't saved."""
        out = copy.copy(self)
        out.pull, out.usual = self.solve([y - self.middle for y in self.asks], hidden, self.pull), {}
        out.weigh()
        return out

    def near(self, i: dict) -> list[tuple[int, float]]:
        """[(listing, how near it is)] for the listings of this slot."""
        ids, at = self.group.get(slot(i["pool"]), []), self.place(i)
        return [(n, self.nearness(i, at, self.items[n], self.places[n])) for n in ids]

    @cached_property
    def where(self) -> dict[str, tuple[list[int], list[float], dict[str, list[tuple[int, float]]]]]:
        """{slot: (its listings, the squared length of each, {feature: [(which of them has it, how much)]})}: places, turned round."""
        out = {}
        for kind, ids in self.group.items():
            having = defaultdict(list)
            for a, n in enumerate(ids):
                for k, v in self.places[n][0].items():
                    if v:
                        having[k].append((a, v))
            out[kind] = ids, [self.places[n][1] for n in ids], having
        return out

    def towards(self, i: dict) -> float:
        """What the listings near an item add to its price: near() times their pull, added up in one go, as a craft search asks for thousands."""
        ids, long, having = self.where.get(slot(i["pool"]), ([], [], {}))
        at, size = self.place(i)
        both = [0.0] * len(ids)
        for k, v in at.items():
            if v:
                for a, x in having.get(k, ()):
                    both[a] += v * x
        if getattr(self, "drawn", (None,))[0] is not self.pull:
            self.drawn = self.pull, {}
        kind, like = (i["pool"], i["base"]), self.drawn[1]
        if kind not in like:
            like[kind] = [NEAR * (0.7 + 0.1 * (o["pool"] == kind[0]) + 0.2 * (o["base"] == kind[1])) * self.pull[n] for n in ids for o in (self.items[n],)]
        exp, root = math.exp, math.sqrt
        return sum([w * exp(-root(far) / REACH) if (far := size + b - 2 * c) > 0 else w for w, b, c in zip(like[kind], long, both)])

    def blind(self, n: int) -> tuple[float, float]:
        """(price, spread) of the n-th listing from all the others."""
        v = self.solve([float(n == j) for j in range(len(self.items))])
        return math.exp(self.asks[n] - self.pull[n] / v[n]), math.sqrt(max(1 / v[n] - NOISE, 0.0))

    def spread(self, i: dict) -> float:
        """How unsure the estimate is, before the noise in any single ask: small with listings like it, large without."""
        at, size = self.columns(self.parts(i))
        if self.factors:
            kind, left = slot(i["pool"]), [0.0] * len(self.names)
            for j, x in zip(at, size):
                left[j] = x
            alone, near = NEAR + REST, self.near(i)
            if near:
                first = forward(low := self.factors[0][kind], [k for _, k in near])
                alone -= table_dot(first, first)
                for (n, _), v in zip(near, backward(low, first)):
                    for j, x in zip(self.at[n], self.size[n]):
                        left[j] -= x * v
            rest = forward(self.factors[1], left)
            return math.sqrt(max(alone + table_dot(rest, rest), 0.0))
        there = defaultdict(float)
        for j, x in zip(at, size):
            for n, y in zip(*self.columns_of[j]):
                there[n] += PART * x * y
        for n, k in self.near(i):
            there[n] += k
        there = [there[n] for n in range(len(self.items))]
        own = PART * dot(size, size) + NEAR
        return math.sqrt(max(own - dot(there, self.solve(there)), 0.0))

    def worth(self, i: dict, n: int | None = None) -> dict[str, float]:
        """{line: log of what it multiplies the price by}; "" is the start for this kind of item, "nearest" what the listings closest
        to it add to that. n: its number when it is one of the listings, which is faster."""
        out = defaultdict(float)
        for owner, name, size in self.parts(i):
            if name in self.names:
                out[owner] += self.weight[self.names[name]] * size
        out[""] += self.middle
        out["nearest"] = self.towards(i) if n is None else sum(k * self.pull[m] for m, k in zip(*self.close[n]))
        return dict(out)

    def estimate(self, i: dict) -> float:
        return math.exp(sum(self.worth(i).values()))

    def against_usual(self, i: dict) -> dict[str, float]:
        """{line: what it multiplies the price by, against the middle listing of this kind}."""
        own, usual = self.worth(i), self.usually(i["pool"])
        return {k: math.exp(own.get(k, 0) - usual.get(k, 0)) for k in own if k}

    def usually(self, pool: str) -> dict[str, float]:
        """{line: the middle of what it adds to the listings of this kind}, as in worth()."""
        if pool not in self.usual:
            rows = [self.worth(o, n) for n, o in enumerate(self.items) if o["pool"] == pool] or [{}]
            self.usual[pool] = {k: statistics.median(r.get(k, 0) for r in rows) for k in {k for r in rows for k in r}}
        return self.usual[pool]

    def by_damage(self, i: dict) -> tuple[float, int] | None:
        """(what listings of this kind with equal damage ask, how many it rests on), whatever gives the damage. None when they can't tell."""
        size = lambda o: sum(damage(o["pool"], o["features"]).values())  # noqa: E731
        at = [(size(o), math.log(o["div"])) for o in self.items if o["pool"] == i["pool"] and o["div"] >= 1]
        if len(at) < 8 or not damage(i["pool"], i["features"]) or statistics.pstdev(x for x, _ in at) <= 0.05:
            return None
        mx, my = (statistics.mean(c) for c in zip(*at))
        slope = sum((x - mx) * (y - my) for x, y in at) / (sum((x - mx) ** 2 for x, _ in at) + 0.5)
        return math.exp(my + slope * (size(i) - mx)), len(at)
