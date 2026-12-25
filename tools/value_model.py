"""What each line of a rare is worth, learned from saved listings of every kind, for `python tools/item_value.py`.

An item's price is taken as a start for its kind times a factor for each of its lines. The factors come from a ridge regression on the
log of the asks: a line has one worth everywhere and may differ by slot, so a line never seen on this kind of item is still
judged by what it does on others. Four things carry a line across kinds: how much damage it adds, how near it is to the best
tier this base can roll, how rare that tier is, and whether it only drops from a special source. Nothing here ships with prices: it learns from the listings in this copy.
Stdlib only.
"""
from __future__ import annotations

import math
import re
import statistics
from collections import Counter, defaultdict
from functools import lru_cache

import db
import mods
import price_match

# Damage for one more skill level: Path of Building 0.28.0 (b949cfcb0de8), middle of the player skills there. Attacks: base
# damage, level 20 to 24 (95 melee, 60 projectile). Spells: flat damage, level 20 to 26 (63 skills). Minions: not worked out.
GROWTH = {"melee": 1.052, "projectile": 1.067, "attack": 1.057, "spell": 1.136, "minion": 1.0}
PULL = 2.0           # how hard a factor is held at 1 until listings say otherwise
ROUNDS = 3           # each counts far-off asks less (Huber)
CASTER = ("staves", "wands", "foci", "sceptres", "amulets", "rings")
ILVL = 82


def slot(pool: str) -> str:
    return pool if pool.startswith("two-hand") else pool.split("-")[0]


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


def prepared(base: str, pool: str, own: list[str], features: dict[str, float], corrupted: bool) -> dict:
    """An item as the model reads it. own: its own mods as text, no runes or implicits."""
    return {"base": base, "pool": pool, "features": features, "corrupted": corrupted, "lines": len(own),
            "rarity": {mods.shape(t): rarity(pool, t) for t in own}}


class Model:
    def __init__(self, listings: list[dict]):
        """listings: prepared() items that also hold "div"."""
        self.items = [i for i in listings if i["div"]]
        seen = defaultdict(list)
        for i in self.items:
            for k, v in i["features"].items():
                seen[k].append(v)
        self.high = {k: sorted(v)[int(0.9 * (len(v) - 1))] or 1 for k, v in seen.items()}
        self.count = Counter((i["pool"], k) for i in self.items for k in i["features"])
        rows = [self.parts(i) for i in self.items]
        use = Counter(name for r in rows for _, name, _ in r)
        self.names = {n: j for j, n in enumerate(n for n, c in use.items() if c > 1)}
        self.solve(rows, [math.log(i["div"]) for i in self.items])
        self.usual: dict[str, dict[str, float]] = {}

    def parts(self, i: dict) -> list[tuple[str, str, float]]:
        """(line it belongs to, factor, size) of everything the model weighs in an item."""
        pool, f, kind = i["pool"], i["features"], slot(i["pool"])
        out = [("", "start", 3.0), ("", f"pool {pool}", 1.0), ("", f"slot {kind}", 1.0), ("other lines", "lines", i["lines"] / 6)]
        if i["corrupted"]:
            out.append(("corrupted", "corrupted", 1.0))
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
                if price_match.KEY.search(k):
                    out.append((k, "key line", size))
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
                out += [(owner, "special source", 1.0), (owner, f"special source, {'key line' if price_match.KEY.search(k) else 'other'}", 1.0)]
        for k, size in damage(pool, f).items():
            out += [(k, "damage", 2 * size), (k, f"damage on {kind}", 1.5 * size), (k, f"damage in {pool}", size)]
        return out

    def solve(self, rows: list[list], y: list[float]) -> None:
        """Ridge regression by conjugate gradients."""
        X = []
        for r in rows:
            merged = defaultdict(float)
            for _, name, size in r:
                if name in self.names:
                    merged[self.names[name]] += size
            X.append((list(merged), list(merged.values())))
        n, w = len(self.names), [0.0] * len(self.names)
        trust = [1.0] * len(y)

        def times(v: list[float]) -> list[float]:
            out = [PULL * a for a in v]
            for (at, size), t in zip(X, trust):
                s = t * sum(map(lambda j, x: v[j] * x, at, size))
                for j, x in zip(at, size):
                    out[j] += s * x
            return out

        for _ in range(ROUNDS):
            goal = [0.0] * n
            for (at, size), t, a in zip(X, trust, y):
                for j, x in zip(at, size):
                    goal[j] += t * a * x
            r = [g - a for g, a in zip(goal, times(w))]
            d, rr = r[:], sum(a * a for a in r)
            for _ in range(80):
                if rr < 1e-3 * len(y):
                    break
                q = times(d)
                step = rr / sum(a * b for a, b in zip(d, q))
                w = [a + step * b for a, b in zip(w, d)]
                r = [a - step * b for a, b in zip(r, q)]
                new = sum(a * a for a in r)
                d, rr = [a + new / rr * b for a, b in zip(r, d)], new
            trust = [1 / max(1.0, abs(a - sum(w[j] * x for j, x in zip(at, size)))) for (at, size), a in zip(X, y)]
        self.weight = w

    def worth(self, i: dict) -> dict[str, float]:
        """{line: log of what it multiplies the price by}; "" is the start for this kind of item."""
        out = defaultdict(float)
        for owner, name, size in self.parts(i):
            if name in self.names:
                out[owner] += self.weight[self.names[name]] * size
        return dict(out)

    def estimate(self, i: dict) -> float:
        return math.exp(sum(self.worth(i).values()))

    def against_usual(self, i: dict) -> dict[str, float]:
        """{line: what it multiplies the price by, against the middle listing of this kind}."""
        pool = i["pool"]
        if pool not in self.usual:
            rows = [self.worth(o) for o in self.items if o["pool"] == pool] or [{}]
            self.usual[pool] = {k: statistics.median(r.get(k, 0) for r in rows) for k in {k for r in rows for k in r}}
        own = self.worth(i)
        return {k: math.exp(own.get(k, 0) - self.usual[pool].get(k, 0)) for k in own if k}

    def by_damage(self, i: dict) -> tuple[float, int] | None:
        """(what listings of this kind with equal damage ask, how many it rests on), whatever gives the damage. None when they can't tell."""
        size = lambda o: sum(damage(o["pool"], o["features"]).values())  # noqa: E731
        at = [(size(o), math.log(o["div"])) for o in self.items if o["pool"] == i["pool"] and o["div"] >= 1]
        if len(at) < 8 or not damage(i["pool"], i["features"]) or statistics.pstdev(x for x, _ in at) <= 0.05:
            return None
        mx, my = (statistics.mean(c) for c in zip(*at))
        slope = sum((x - mx) * (y - my) for x, y in at) / (sum((x - mx) ** 2 for x, _ in at) + 0.5)
        return math.exp(my + slope * (size(i) - mx)), len(at)
