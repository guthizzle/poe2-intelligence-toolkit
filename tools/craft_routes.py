#!/usr/bin/env python3
"""Cost the standard ways to make one item, side by side, and say what a pre-fractured base may cost at most.

  python tools/craft_routes.py "Gelid Staff" --ilvl 82 --key "+5 to Level of all Cold Spell Skills" \\
      --want "Critical Hit Chance for Spells >= 70" --want "of Damage as Extra >= 43" --then "Exalted Orb x2" \\
      --white 0.003 --magic "caster staff magic, +5 cold levels" --fractured 12 --ask "<price key of the finished item>"
  python tools/craft_routes.py "Gelid Staff" --ilvl 82 --key "+5 to Level of all Cold Spell Skills" --magic-only
        only the magic item with the key mod (and one --want, on the other side), sold as it is

The routes, each at every orb tier (plain, Greater, Perfect) and with the cheapest tiers shown:
  fracture     get the key mod, Regal and Exalt to four mods, Fracturing Orb (1 in 4), then Chaos until every --want is there.
               The key mod comes from the cheapest of: Chaos on an Alchemy rare; Transmute and Augment on normal bases;
               Annul and Augment on the same magic item; a bought magic item (--magic)
  bought       buy the base with the key mod already fractured (--fractured), then Chaos
  chaos        no fracture: Chaos only as long as the key mod survives, start again when it is hit
  straight     no Chaos: Regal and Exalts on the magic item, start again when a --want is missing
A --want may also be "physical DPS >= 700" (with --weapon 114 1.4 36: average base damage, attacks per second, runes; 20% quality
is counted) or "total fire resistance|cold resistance|lightning resistance >= 120", the sum of those mods.
--then: craft_plan.py steps done at the end of each route, the same cost everywhere; it must not be able to miss.
A price is a number in divines or a key of tools/prices.py ("@4": the 4th cheapest).

Every cost is per FINISHED item, so failed fractures and lost bases are inside it. "9 in 10" is what must be in the bank to
have one with 90% chance. --miss: what an item with the wrong mod fractured still sells for.

Rules used: an Orb of Annulment leaves a magic item magic, so Augmentation works on it even with no mods left; Transmutation
needs a normal item. The second part is read from the orbs' own text, not tested (crafting/currency).
Limits: the Chaos route to the key mod is worked out, not simulated (a few percent off). No omens, essences, desecration or
Forgemarks inside the routes. Finish an essence or alloy step in craft_plan.py, which
charges for an omen only when it changes something. A bought magic item is taken to have a second, unwanted mod. Unknown weights give "unknown".
"""
from __future__ import annotations

import argparse
import math
import random
import sys

import craft_plan as cp
import toolkit
from craft_profit import Book
from sale_pace import SOLD_AT
from weapon_craft import borrow

SIDES = ("prefix", "suffix")
TIERS = ("", "Greater ", "Perfect ")
SHARES = (1, 0.7, 0.5)
DPS, TOTAL = "physical dps", "total "
FLAT = 1.35   # an "Adds (a-b) to (c-d)" roll averages about 1.35 times its first number: d is about 1.7 times b
MOST = 3000   # Chaos Orbs on one item before a simulated try counts as failed


class Item(cp.Item):
    """An item that also knows its physical DPS and the sum of several mods. Jewels hold two of each side."""

    def room(self, side: str) -> bool:
        return sum(m["side"] == side for m in self.mods) < self.p.most

    def has(self, w: dict) -> bool:
        if w["text"] == DPS:
            damage, speed, runes = self.p.weapon
            phys = flat = fast = 0.0
            for m in self.mods:
                t = m["text"]
                if t.startswith("adds ") and t.endswith(" physical damage"):
                    flat += m["value"] * FLAT
                elif cp.re.match(r"\(\d+-\d+\)% increased physical damage", t):
                    phys += m["value"]
                elif "% increased attack speed" in t:
                    fast += m["value"]
            return (damage + flat) * (1 + (phys + runes) / 100) * 1.2 * speed * (1 + fast / 100) >= w["least"]
        if w["text"].startswith(TOTAL):
            words = w["text"].removeprefix(TOTAL).split("|")
            return sum((m["value"] or 0) * (3 if "all elemental" in m["text"] and "resist" in words[0] else 1)
                       for m in self.mods if any(x in m["text"] for x in words) or "all elemental resist" in m["text"] and "resist" in words[0]) >= w["least"]
        return super().has(w)


def loose(w: dict) -> bool:
    """A goal that no single mod decides."""
    return w["text"] == DPS or w["text"].startswith(TOTAL)


class Routes:
    def __init__(self, base: str, ilvl: int, key: str, wants: list[str], then: list[str], cost, tries: int = 400, seed: int = 1,
                 weapon: tuple[float, float, float] | None = None, weights_from: str | None = None, extra: float = 0.0,
                 scale: list[str] | None = None):
        self.base, self.ilvl, self.cost, self.tries, self.seed = base, ilvl, cost, tries, seed
        self.key, self.wants, self.then, self.extra = key, wants, then, extra
        self.goal = [cp.want(w) for w in (key, *wants)]
        self.plan = cp.Plan(base, ilvl, "rare", ["Exalted Orb"], [w for w, g in zip((key, *wants), self.goal) if not loose(g)])
        self.plan.weapon, self.plan.most = weapon, 2 if self.plan.name.startswith("jewels") else 3
        if weights_from:
            self.plan.live = [m | {"weight_source": "borrowed"} for m in borrow(self.plan.live, weights_from)]
        for change in scale or []:
            text, _, times = change.rpartition("=")
            hit = [m for m in self.plan.live if text and text.lower() in m["text"].lower()]
            if not hit:
                raise cp.Refused(f"--scale: no mod here contains '{text}'")
            self.plan.live = [m | {"weight": m["weight"] and m["weight"] * float(times)} if m in hit else m for m in self.plan.live]
        if any(g["text"] == DPS for g in self.goal) and not weapon:
            raise cp.Refused("physical DPS needs --weapon <average base damage> <attacks per second> <runes, % increased>")
        self.side = [self._side(w) for w in self.goal]

    def _side(self, w: dict) -> str | None:
        if loose(w):
            return None
        sides = {m["generation_type"] for m in self.plan.live if w["text"] in m["text"].lower()}
        if len(sides) != 1:
            raise cp.Refused(f"{w['text']!r} is a prefix and a suffix here; write more of it" if sides else f"{w['text']!r} isn't on this base")
        return sides.pop()

    def share(self, w: dict, side: str, floor: int) -> tuple[float, float]:
        """(weight of the rolls that meet the wanted mod, weight of the side)."""
        good = total = 0.0
        for m in self.plan.pool(side, floor):
            total += m["weight"]
            if w["text"] in m["text"].lower():
                good += m["weight"] * reaches(m["text"], w["least"])
        return good, total

    # --- the magic item: transmute, augment, annul ---------------------------------
    def magic(self, white: float | None, bought: float | None, second: int | None = None) -> tuple[float, str]:
        """(cost, how) of a magic item with the key mod, and with goal `second` on the other side when given."""
        key, other = self.side[0], SIDES[self.side[0] == "prefix"]
        if second is not None and self.side[second] != other:
            raise cp.Refused("both mods are on one side, and a magic item has one of each")
        floors = {t: cp.ORBS["Orb of Augmentation"][TIERS.index(t)] if t else 0 for t in TIERS}
        odds = {}
        for t, floor in floors.items():
            gk, tk = self.share(self.goal[0], key, floor)
            go, to = self.share(self.goal[second], other, floor) if second is not None else (0.0, sum(m["weight"] for m in self.plan.pool(other, floor)))
            odds[t] = (tk / (tk + to), gk / tk, go / to)
        # A state is (key side, other side), each 0 empty, 1 junk, 2 wanted.
        states = [(a, b) for a in range(3) for b in range(3)]
        done = [s for s in states if s[0] == 2 and (second is None or s[1] == 2)]

        def filled(s, t):
            first, pk, po = odds[t]
            a, b = s
            on_key = [(pk, (2, b)), (1 - pk, (1, b))]
            on_other = [(po, (a, 2)), (1 - po, (a, 1))]
            if a and b:
                return None
            if a:
                return on_other
            if b:
                return on_key
            return [(first * p, n) for p, n in on_key] + [((1 - first) * p, n) for p, n in on_other]
        moves = {}
        for s in states:
            if s in done:
                continue
            out = []
            for t in TIERS:
                if (after := filled(s, t)) and (c := self.cost(f"{t}Orb of Augmentation")) is not None:
                    out.append((f"{t}Augment", c, after))
            if any(s) and (c := self.cost("Orb of Annulment")) is not None:
                left = [(0, s[1])] * bool(s[0]) + [(s[0], 0)] * bool(s[1])
                out.append(("Annul", c, [(1 / len(left), n) for n in left]))
            for t in TIERS:
                if white is not None and (c := self.cost(f"{t}Orb of Transmutation")) is not None:
                    out.append((f"new base, {t}Transmute", white + c, filled((0, 0), t)))
            if bought is not None:
                out.append(("buy", bought, [(1.0, (2, 1))]))
            moves[s] = out
        start = (1, 1)  # nothing useful in hand
        begin = [m for m in moves[start] if m[0] == "buy" or m[0].startswith("new base")]
        if not begin:
            return math.inf, "no price for a base"
        value = {s: 0.0 if s in done else 1e4 for s in states}
        for _ in range(200_000):
            new = {s: 0.0 if s in done else min(c + sum(p * value[n] for p, n in after) for _, c, after in moves[s]) for s in states}
            gap = max(abs(new[s] - value[s]) for s in states)
            value = new
            if gap < 1e-7:
                break

        def best(s, options):
            return min(options, key=lambda m: m[1] + sum(p * value[n] for p, n in m[2]))
        first = best(start, begin)
        total = first[1] + sum(p * value[n] for p, n in first[2])
        used, seen, todo = [first[0]], set(done), [n for p, n in first[2] if p]
        while todo:
            s = todo.pop()
            if s in seen:
                continue
            seen.add(s)
            move = best(s, moves[s])
            if move[0] not in used:
                used.append(move[0])
            todo += [n for p, n in move[2] if p]
        return total, "; ".join(used)

    # --- the rare item --------------------------------------------------------------
    def chaos_to_key(self, white: float | None) -> tuple[float, str]:
        """Cost of a four-mod rare with the key mod, by Chaos on an Alchemy rare."""
        best = (math.inf, "")
        if white is None:
            return best
        for t in TIERS:
            floor = cp.ORBS["Chaos Orb"][TIERS.index(t)] if t else 0
            good, mine = self.share(self.goal[0], self.side[0], floor)
            rest = sum(m["weight"] for m in self.plan.pool(SIDES[self.side[0] == "prefix"], floor))
            c = self.cost(f"{t}Chaos Orb")
            if good and c is not None:
                best = min(best, (white + self.cost("Orb of Alchemy") + c * (mine + rest) / good, f"{t}Chaos on an Alchemy rare"))
        return best

    def item(self, rng: random.Random, locked: bool, mods: int) -> cp.Item:
        """A rare with the key mod and random others, `mods` in all."""
        it = Item(self.plan, rng)
        w = self.goal[0]
        fit = [(m, m["weight"] * r) for m in self.plan.pool(self.side[0], 0)
               if w["text"] in m["text"].lower() and (r := reaches(m["text"], w["least"]))]
        while not it.matching(w):
            it.mods = []
            it.put(rng.choices([m for m, _ in fit], [x for _, x in fit])[0], rolled=True, locked=locked)
        for _ in range(mods - 1):
            it.roll(None, 0)
        return it

    def chaos(self, locked: bool, mods: int = 4) -> tuple[float, float, str]:
        """(chance per try, cost of the orbs per try, tier) of Chaos until every wanted mod is there; the cheapest tier."""
        if not self.wants:
            return 1.0, 0.0, "none needed"
        best = None
        for t in TIERS:
            c = self.cost(f"{t}Chaos Orb")
            if c is None:
                continue
            step, _ = cp.step(f"{t}Chaos Orb")
            rng, hits, used = random.Random(self.seed), 0, 0
            tries = self.tries if locked else self.tries * 50
            done = 0
            while done < tries and used < 400_000:
                done += 1
                it = self.item(rng, locked, mods)
                for _ in range(MOST):
                    if not locked and not it.has(self.goal[0]):
                        break
                    if all(it.has(w) for w in self.goal[1:]):
                        hits += 1
                        break
                    used += it.follow(step)
            if hits and (best is None or used * c / hits < best[1] / best[0]):
                best = (hits / done, used * c / done, f"{t}Chaos, about {used / hits:.0f} per finished item")
        return best or (0.0, math.inf, "never came out in the simulation")

    def straight(self, pay: float) -> tuple[float, str]:
        """Regal and four Exalts on a magic item that cost `pay`; stop as soon as the wanted mods no longer fit."""
        best = (math.inf, "")
        for t in TIERS:
            regal, exalt = self.cost(f"{t}Regal Orb"), self.cost(f"{t}Exalted Orb")
            if regal is None or exalt is None:
                continue
            step, _ = cp.step(f"{t}Exalted Orb")
            rng, hits, spent, n = random.Random(self.seed), 0, 0.0, self.tries * 50
            for _ in range(n):
                it = self.item(rng, False, 2)
                spent += pay + regal
                it.roll(None, step["floor"])
                for _ in range(4):
                    missing = [s for w, s in zip(self.goal[1:], self.side[1:]) if s for _ in range(w["n"] - len(it.matching(w)))]
                    if all(it.has(w) for w in self.goal[1:]) or any(sum(m["side"] == s for m in it.mods) + missing.count(s) > self.plan.most for s in SIDES):
                        break
                    if not it.follow(step):
                        break
                    spent += exalt
                hits += all(it.has(w) for w in self.goal[1:])
            if hits:
                best = min(best, (spent / hits, f"{t}Regal and {t}Exalts, 1 in {n / hits:.0f}"))
        return best

    def all(self, white: float | None, magic: float | None, fractured: float | None, miss: float = 0.0) -> list[dict]:
        end = sum(n * (self.cost(cp.step(s)[0]["name"]) or 0) for s in self.then for n in [cp.step(s)[1]]) + self.extra
        fill = self.cost("Regal Orb") + self.cost("Exalted Orb")
        made = self.magic(white, magic)
        key4 = min(self.chaos_to_key(white), (made[0] + fill, made[1]))
        p, orbs, how = self.chaos(True)
        after = orbs / p if p else math.inf
        rows = []
        one = key4[0] + self.cost("Fracturing Orb")
        rows.append({"route": "fracture", "cost": 4 * one - 3 * miss + after + end, "bank": 8 * one + 2.3 * after + end, "parts": (one, 0.25, after + end),
                     "how": f"key mod: {key4[1]} ({key4[0]:.2f}); fracture {one:.2f} a try, 1 in 4; {how}"})
        rows.append({"route": "bought", "cost": None if fractured is None else fractured + after + end, "after": after + end,
                     "bank": None if fractured is None else fractured + 2.3 * after + end, "how": how})
        q, orbs, how = self.chaos(False)
        each = (key4[0] + orbs) / q if q else math.inf
        rows.append({"route": "chaos", "cost": each + end, "bank": 2.3 * each + end, "how": f"key mod {key4[0]:.2f}; {how}" + (f"; 1 try in {1 / q:.0f}" if q else "")})
        each, how = self.straight(made[0])
        rows.append({"route": "straight", "cost": each + end, "bank": 2.3 * each + end, "how": f"key mod: {made[1]} ({made[0]:.2f}); {how or 'never came out'}"})
        return rows


def reaches(text: str, least: float | None) -> float:
    """The part of a mod's first range that is at least `least`."""
    if least is None:
        return 1.0
    m = cp.re.search(r"\((-?[\d.]+)-(-?[\d.]+)\)|\d+(?:\.\d+)?", text)
    if not m:
        return 0.0
    low, high = (float(m[1]), float(m[2])) if m[1] else (float(m[0]),) * 2
    if low % 1 or high % 1:
        return min(1.0, max(0.0, (high - least) / (high - low))) if high > low else float(low >= least)
    return min(1.0, max(0.0, (high - max(low, math.ceil(least)) + 1) / (high - low + 1)))


def broke(row: dict, bank: float, tries: int = 4000) -> float:
    """Chance that the bank runs out before the first finished item. Chaos and restarts are taken as memoryless."""
    if math.isinf(row["cost"]):
        return 1.0
    one, p, after = row.get("parts") or (0.0, 1.0, row.get("after", row["cost"]))
    bank -= row["cost"] - after if row["route"] == "bought" else 0
    rng, lost = random.Random(1), 0
    for _ in range(tries):
        spent = one * (1 if p == 1 else math.ceil(math.log(1 - rng.random()) / math.log(1 - p)))
        lost += spent + rng.expovariate(1 / after if after else math.inf) > bank if after else spent > bank
    return lost / tries


def amount(book: Book, text: str | None) -> float | None:
    if text is None:
        return None
    try:
        return float(text)
    except ValueError:
        return cp.price(book, text)


def costs(book: Book):
    known: dict[str, float | None] = {}

    def cost(name: str) -> float | None:
        if name not in known:
            known[name] = cp.price(book, cp.key(name))
        return known[name]
    return cost


def show(x: float | None) -> str:
    return "unknown" if x is None else "never" if math.isinf(x) else f"{x:.2f}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base")
    ap.add_argument("--ilvl", type=int, required=True)
    ap.add_argument("--key", required=True)
    ap.add_argument("--want", action="append", default=[])
    ap.add_argument("--then", action="append", default=[])
    ap.add_argument("--weapon", type=float, nargs=3)
    ap.add_argument("--weights-from", metavar="POOL", help="mod weights of a similar pool, when this base has none published")
    ap.add_argument("--scale", action="append", metavar="MOD=TIMES", help="a patch made this mod more or less common and the tables don't have it yet")
    ap.add_argument("--extra", type=float, default=0.0, help="fixed cost of finishing one item, in divines (catalysts, runes)")
    ap.add_argument("--bank", type=float, help="show the chance that this much money runs out before the first finished item")
    ap.add_argument("--white", help="price of a normal base")
    ap.add_argument("--magic", help="price of a magic base with the key mod")
    ap.add_argument("--fractured", help="price of a rare with the key mod fractured")
    ap.add_argument("--miss", type=float, default=0.0)
    ap.add_argument("--ask", help="what the finished item asks")
    ap.add_argument("--magic-only", action="store_true")
    ap.add_argument("--tries", type=int, default=400)
    a = ap.parse_args()
    book = Book()
    try:
        r = Routes(a.base, a.ilvl, a.key, a.want, a.then, costs(book), a.tries, weapon=a.weapon, weights_from=a.weights_from, extra=a.extra, scale=a.scale)
        white, magic, fractured, ask = (amount(book, x) for x in (a.white, a.magic, a.fractured, a.ask))
        if a.magic_only:
            c, how = r.magic(white, magic, 1 if a.want else None)
            rows = [{"route": "magic", "cost": c, "bank": 2.3 * c, "how": how}]
        else:
            rows = r.all(white, magic, fractured, a.miss)
    except (cp.Refused, cp.Unknown) as e:
        print(f"{'unknown' if isinstance(e, cp.Unknown) else 'REFUSED'}: {e}" + (f". {toolkit.DECIDE}" if isinstance(e, cp.Unknown) else ""))
        return 1
    print(f"{'route':<9}{'a finished one':>15}{'9 in 10':>9}  how")
    for x in sorted(rows, key=lambda x: math.inf if x["cost"] is None else x["cost"]):
        print(f"{x['route']:<9}{show(x['cost']):>15}{show(x['bank']):>9}  {x['how']}")
    cheapest = min((x["cost"] for x in rows if x["cost"] is not None), default=math.inf)
    if ask is not None:
        print(f"finished item asks {ask:.4g}; a sale is counted at {SOLD_AT} of that. Profit each from the cheapest route if "
              + ", ".join(f"{s:.0%} sell {ask * SOLD_AT * s - cheapest:+.2f}" for s in SHARES))
        after = next((x["after"] for x in rows if x["route"] == "bought"), None)
        if after is not None:
            print("most a fractured base may cost: " + ", ".join(f"{max(0, ask * SOLD_AT * s - after):.2f} if {s:.0%} sell" for s in SHARES))
    if a.bank:
        print(f"chance that {a.bank:g} div is gone before one is finished: " + ", ".join(f"{x['route']} {broke(x, a.bank):.0%}" for x in rows if x["cost"] is not None))
    if a.scale:
        print("ASSUMED: weights changed by hand: " + ", ".join(a.scale))
    if "borrowed" in r.plan.weights:
        print(f"ASSUMED: the mod weights are those of {a.weights_from}")
    if r.plan.weights - {"poe2db", "borrowed"}:
        print("ESTIMATE: some of the weights are not poe2db's own (" + ", ".join(sorted(r.plan.weights - {"poe2db", "borrowed"})) + "; what each means: tools/mods.py)")
    print(book.stamp())
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
