#!/usr/bin/env python3
"""Plan one craft: the chance that a recipe gives the item you want, what it costs, and what the finished item costs to buy.

  python tools/craft_plan.py "Gelid Staff" --ilvl 81 --start magic --has "+5 to Level of all Cold Spell Skills" \\
      --do "Greater Essence of Seeking" --do "Greater Exalted Orb + Omen of Sinistral Exaltation x2" \\
      --do "stop unless of Damage as Extra >= 43 x2" --do "Exalted Orb x2" --want "of Damage as Extra >= 43 x2" \\
      --start-price "caster staff magic, +5 cold levels @8" --buy "<price key of the finished item>"

Steps (--do), in order; "x2" repeats one:
  Transmutation, Augmentation, Regal, Exalted, Chaos, Annulment, Alchemy orbs (Greater, Perfect), with "+ Omen of ..." for the
  omens that choose a side; essences; alloys; Fracturing Orb; "Astrid's Creativity" (paid for, allows a second crafted modifier);
  "Sanguine Iron on prefixes" or "on suffixes": that Forgemark on every rolled mod of the side that you don't want, one reforge;
  "Chaos Orb until <mod>", also "until <mod> and <mod> max 150": repeat until the item has them, at most 150 times (without a number 500);
  "stop unless <mod>": give up here, and spend nothing more, when the item doesn't have it.
A mod (--has, --want, stop unless) is part of its text in tools/mods.py, then ">= 43" for its first number, "x2" for two such
mods, "fractured" when it must be locked. --others 3: the bought item also has three mods that don't matter.
An omen that chooses a side is paid for only in tries where the game had a choice: a new suffix on an item with three suffixes can
only replace a suffix, so no Crystallisation omen; with an open suffix a prefix could go too [crafting/essences].
A price is a key of tools/prices.py, "@4" for the 4th cheapest listing (default the 2nd).
--worth "<mod> and <mod> = <price>": what a try that misses still sells for when it has these mods, "= <price>" alone for any
other miss. A price here may also be a number in divines. The dearest one that fits counts, and the output adds the profit of a try.

Limits: a roll with an unknown weight gives chance "unknown", never a guess (also in a copy without the weights). Desecration,
corruption, bloodmarks and quality aren't planned. A miss counts as worth nothing unless --worth says what it sells for: price the near misses before calling a craft a loss. An alloy or Perfect essence removes a random mod whose going makes room for its own; when the
item already has a mod of the same group, which one goes isn't published, so all count alike and the output says how often it matters.
A craft that can't be made is refused (tools/craft_rules.py). Chances come from up to 20,000 seeded tries. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import craft_rules  # noqa: E402
import mods as modlib  # noqa: E402
from prices import Book  # noqa: E402
from sale_pace import SOLD_AT  # noqa: E402
import toolkit  # noqa: E402

TRIES = 20_000
ROOM = {"magic": 1, "rare": 3}
# orb: (rarity it works on, floor of the Greater and Perfect versions) [crafting/currency]
ORBS = {"Orb of Transmutation": ("normal", 44, 70), "Orb of Augmentation": ("magic", 44, 70), "Regal Orb": ("magic", 35, 50),
        "Exalted Orb": ("rare", 35, 50), "Chaos Orb": ("rare", 35, 50), "Orb of Annulment": ("magic rare", 0, 0),
        "Orb of Alchemy": ("normal magic", 0, 0), "Fracturing Orb": ("rare", 0, 0)}
OMENS = {"Exalted Orb": "Exaltation", "Regal Orb": "Coronation", "Chaos Orb": "Erasure", "Orb of Annulment": "Annulment",
         "crafted": "Crystallisation"}  # Omen of Sinistral (prefix) or Dextral (suffix) ... [crafting/omens]
FORGE = {"Crimson Iron": 0, "Scarlet Hide": 0, "Vermilion Gold": 0, "Sanguine Iron": 35, "Incurable Hide": 35, "Auric Gold": 35,
         "Sovereign Iron": 50, "Undying Hide": 50, "Eternal Gold": 50}
ON_RARE = re.compile(r"Perfect Essence|Alloy$|Essence of (the )?(Hysteria|Delirium|Horror|Insanity|Abyss|Breach)$")
PAGES = ("currency", "omens", "essences", "verisium", "runes", "forgemarks-and-bloodmarks")
ASTRID = "Astrid's Creativity"


class Refused(Exception):
    """The recipe can't be followed, or isn't one this plans."""


class Unknown(Exception):
    """The recipe can be followed, but nobody has published the odds."""


UNTIL = 500          # how often an "until" step repeats when it names no limit
STEPS = 200_000      # a recipe that repeats a step stops trying after this many steps, for time

# --- reading the recipe -----------------------------------------------------------
def times(text: str) -> tuple[str, int]:
    m = re.fullmatch(r"(.*\S)\s+x(\d+)", text.strip())
    return (m[1], int(m[2])) if m else (text.strip(), 1)


def want(text: str) -> dict:
    """{"text", "least", "n", "locked"} of a wanted mod."""
    body, n = times(text)
    locked = body.endswith(" fractured")
    m = re.fullmatch(r"(.*\S)\s*>=\s*([\d.]+)", body.removesuffix(" fractured"))
    return {"text": (m[1] if m else body.removesuffix(" fractured")).lower(), "least": float(m[2]) if m else None, "n": n, "locked": locked}


def step(text: str) -> tuple[dict, int]:
    if " until " in text:
        what, _, goal = text.partition(" until ")
        goals, _, most = goal.partition(" max ")
        return step(what)[0] | {"until": [want(g) for g in goals.split(" and ")], "most": int(most or UNTIL)}, 1
    if text.startswith("stop unless "):
        return {"kind": "stop", "want": want(text.removeprefix("stop unless "))}, 1
    body, n = times(text)
    name, _, omen = (x.strip() for x in body.partition(" + "))
    forge = re.fullmatch(r"(.+) on (prefix|suffix)es", name)
    if forge:
        if forge[1] not in FORGE:
            raise Refused(f"{forge[1]} isn't a Forgemark material: {', '.join(FORGE)}")
        return {"kind": "forge", "name": forge[1], "side": forge[2], "floor": FORGE[forge[1]], "uses": [forge[1]]}, n
    if name == ASTRID:
        return {"kind": "rune", "name": name, "uses": [name]}, n
    grade = next((g for g in ("Greater", "Perfect") if name.startswith(g + " ")), "")
    orb = name.removeprefix(grade + " ") if grade else name
    out = {"name": name, "uses": [name] + ([omen] if omen else []), "side": None, "floor": 0}
    if orb in ORBS:
        out |= {"kind": orb, "on": ORBS[orb][0].split(), "floor": ORBS[orb][1 if grade == "Greater" else 2] if grade else 0}
        if grade and not out["floor"]:
            raise Refused(f"there is no {name}")
    elif "Essence" in name or name.endswith("Alloy"):
        out |= {"kind": "crafted", "on": ["rare"] if ON_RARE.search(name) else ["magic"]}
    else:
        raise Refused(f"{name!r} isn't a step this plans (python tools/craft_plan.py --help lists them)")
    if omen:
        sides = {f"Omen of {side} {OMENS.get(out['kind'])}": s for side, s in (("Sinistral", "prefix"), ("Dextral", "suffix"))}
        if omen not in sides or out["kind"] == "crafted" and out["on"] == ["magic"]:
            raise Refused(f"{omen} with {name} isn't a pair this plans")
        out["side"] = sides[omen]
    return out, n


def essence_mod(pool: str, name: str) -> dict:
    """The modifier an essence or alloy puts on this pool's bases."""
    page = (modlib.ROOT / f"data/item-mods/pools/{pool}.md").read_text(encoding="utf-8")
    row = re.search(rf"^\| {re.escape(name)} \| \d+ \| `([^`]+)`", page, re.M)
    if not row:
        raise Refused(f"{name} has no modifier for this base")
    with modlib.MODS.open(encoding="utf-8") as fh:
        m = next(m for line in fh if f'"{row[1]}"' in line and (m := json.loads(line))["id"] == row[1])
    return m


# --- the item ---------------------------------------------------------------------
class Item:
    def __init__(self, plan: Plan, rng: random.Random):
        self.p, self.rng, self.rarity, self.mods = plan, rng, plan.start, []
        for m, locked in plan.has:
            self.put(m, locked=locked)
        for _ in range(plan.others):
            if plan.rolls:
                self.roll(None, 0)
            else:
                self.mods.append({"text": "a mod that doesn't matter", "side": None, "groups": frozenset(), "rolled": False, "locked": False})

    def put(self, m: dict, rolled: bool = False, locked: bool = False) -> None:
        first = re.search(r"\((-?[\d.]+)-(-?[\d.]+)\)|\d+(?:\.\d+)?", m["text"])
        value = None
        if first:
            low, high = (float(first[1]), float(first[2])) if first[1] else (float(first[0]),) * 2
            value = self.rng.uniform(low, high) if low % 1 or high % 1 else self.rng.randint(int(low), int(high))
        self.mods.append({"text": m["text"].lower(), "value": value, "side": m["generation_type"], "groups": frozenset(m["groups"]),
                          "rolled": rolled, "locked": locked})

    def room(self, side: str) -> bool:
        return sum(m["side"] == side for m in self.mods) < ROOM[self.rarity]

    def roll(self, side: str | None, floor: int) -> bool:
        """One random mod on that side, or on any side with room. False when nothing fits."""
        taken = {g for m in self.mods for g in m["groups"]}
        pool = [m for s in ("prefix", "suffix") if side in (None, s) and self.room(s) for m in self.p.pool(s, floor) if not taken & set(m["groups"])]
        if not pool:
            return False
        self.put(self.rng.choices(pool, [m["weight"] for m in pool])[0], rolled=True)
        return True

    def matching(self, w: dict) -> list[dict]:
        return [m for m in self.mods if w["text"] in m["text"] and (w["least"] is None or (m["value"] or 0) >= w["least"])
                and (m["locked"] or not w["locked"])]

    def has(self, w: dict) -> bool:
        return len(self.matching(w)) >= w["n"]

    def remove(self, options: list[dict]) -> bool:
        if options:
            gone = self.rng.choice(options)
            self.mods = [m for m in self.mods if m is not gone]
        return bool(options)

    def fits(self, gone: dict, new: dict) -> bool:
        """Whether an alloy's or essence's modifier has room once this one is gone."""
        return sum(m["side"] == new["generation_type"] for m in self.mods if m is not gone) < 3

    def omen_matters(self, s: dict) -> bool:
        """Whether an omen that chooses a side changes what this step can do to the item as it is now."""
        other = "suffix" if s["side"] == "prefix" else "prefix"
        if s["kind"] in ("Exalted Orb", "Regal Orb"):
            return s["kind"] == "Regal Orb" or self.room(other)
        gone = [m for m in self.mods if m["side"] == other and not m["locked"]]
        if s["kind"] == "crafted":
            gone = [m for m in gone if self.fits(m, self.p.crafted[s["name"]])]
        return bool(gone)

    def follow(self, s: dict) -> int:
        """Do one step; how many of its materials were used."""
        kind = s["kind"]
        if kind == "rune":
            return 1
        if kind == "forge":
            if any(m["locked"] for m in self.mods):
                raise Refused("an item with a fractured mod can't be Forgemarked")
            wanted = {id(m) for w in self.p.want for m in self.matching(w)}
            junk = [m for m in self.mods if m["side"] == s["side"] and m["rolled"] and id(m) not in wanted]
            self.mods = [m for m in self.mods if not any(m is j for j in junk)]
            for _ in junk:
                self.roll(s["side"], s["floor"])
                self.mods[-1]["locked"] = True
            return len(junk)
        if self.rarity not in s["on"]:
            raise Refused(f"{s['name']} works on a {' or '.join(s['on'])} item, and this one is {self.rarity} by then")
        loose = [m for m in self.mods if not m["locked"] and (s["side"] in (None, m["side"]))]
        if kind == "Orb of Alchemy":
            self.rarity, self.mods = "rare", []
            for _ in range(4):
                self.roll(None, 0)
            return 1
        if kind == "Orb of Transmutation":
            self.rarity = "magic"
        if kind == "Regal Orb":
            self.rarity = "rare"
        if kind == "Fracturing Orb":
            if len(self.mods) < 4 or any(m["locked"] for m in self.mods):
                raise Refused(f"a Fracturing Orb needs at least 4 mods and none fractured, and the item has {len(self.mods)}")
            self.rng.choice(self.mods)["locked"] = True
            return 1
        if kind == "crafted":
            new = self.p.crafted[s["name"]]
            if s["on"] == ["rare"]:
                if not self.remove([m for m in loose if self.fits(m, new)]):
                    return 0
                self.p.same_group += any(m["groups"] & set(new["groups"]) for m in self.mods)
            elif any(m["groups"] & set(new["groups"]) for m in self.mods):
                raise Refused(f"{s['name']} can't add its mod: the item already has one of that group")
            self.rarity = "rare"
            self.put(new)
            return 1
        if kind == "Orb of Annulment":
            return int(self.remove(loose))
        if kind == "Chaos Orb":
            if not self.remove(loose):
                return 0
            self.roll(None, s["floor"])
            return 1
        return int(self.roll(s["side"], s["floor"]))


class Plan:
    def __init__(self, base: str, ilvl: int, start: str, do: list[str], want_: list[str], has: list[str] = (), others: int = 0,
                 worth: list[tuple[list[str], float]] = ()):
        self.ilvl, self.start, self.others = ilvl, start, others
        self.worth = sorted((([want(t) for t in texts], ask) for texts, ask in worth), key=lambda w: -w[1])
        self.missed: list[int] = []  # tries that missed, by the --worth row they meet
        found = craft_rules.bases().get(base)
        if not found or not found["mod_pool"]:
            raise Refused(f"no craftable base is called {base!r}")
        self.name = found["mod_pool"]
        self.steps = [s for text in do for s, n in [step(text)] for _ in range(n)]
        self.want = [want(w) for w in want_]
        self.keys = {u: key(u) for s in self.steps for u in s.get("uses", [])}
        wrong = craft_rules.impossible([base], ilvl, list(self.keys.values()), [])
        self.crafted = {s["name"]: essence_mod(self.name, s["name"]) for s in self.steps if s["kind"] == "crafted" and not wrong}
        given = " / ".join(m["text"].lower() for m in self.crafted.values())
        texts = [w["text"] for w in self.want] + [s["want"]["text"] for s in self.steps if s["kind"] == "stop"] + [w["text"] for s in self.steps for w in s.get("until", [])]
        texts += [w["text"] for wants, _ in self.worth for w in wants]
        owned = [(w["text"], w["locked"]) for w in map(want, has)]
        wrong += craft_rules.impossible([base], ilvl, [], [t for t in texts if t not in given] + [text for text, _ in owned])
        if wrong:
            raise Refused("; ".join(dict.fromkeys(wrong)))
        every = modlib.load(self.name)
        self.live = [m for m in every if m["ilvl"] <= ilvl]
        self.has = []
        for text, locked in owned:
            hits = [m for m in self.live if text in m["text"].lower()]
            if not hits:
                raise Refused(f"{text!r} is no ordinary mod of this base")
            if len({(m["generation_type"], *m["groups"]) for m in hits}) > 1:
                raise Refused(f"{text!r} fits several mods; write more of it: {'; '.join(m['text'] for m in hits[:4])}")
            self.has.append((max(hits, key=lambda m: m["ilvl"]), locked))
        self.rolls = any(s["kind"] in ORBS and s["kind"] not in ("Fracturing Orb", "Orb of Annulment") or s["kind"] == "forge" for s in self.steps)
        self.weights: set[str] = set()
        self.same_group = 0  # tries in which an alloy or Perfect essence left a mod of its own group on the item
        self._pools: dict[tuple, list[dict]] = {}

    def pool(self, side: str, floor: int) -> list[dict]:
        if (side, floor) not in self._pools:
            top: dict[str, int] = {}
            mine = [m for m in self.live if m["generation_type"] == side]
            for m in mine:
                top[m["family"]] = max(top.get(m["family"], 0), m["ilvl"])
            # The floor never removes a mod's best available tier, as in tools/mods.py.
            out = [m for m in mine if m["ilvl"] >= floor or m["ilvl"] == top[m["family"]]]
            blank = [m for m in out if m["weight"] is None]
            if blank:
                raise Unknown(f"{len(blank)} of the {len(out)} {side} mods that could roll have no published weight here (e.g. {blank[0]['text']})")
            self.weights |= {m["weight_source"] for m in out}
            self._pools[side, floor] = [m for m in out if m["weight"]]
        return self._pools[side, floor]

    def run(self, tries: int = TRIES, seed: int = 1) -> tuple[float, dict[str, float]]:
        """(chance of the wanted item, average number of each material used)."""
        rng, hits, used, self.same_group, taken, self.tries = random.Random(seed), 0, Counter(), 0, 0, 0
        self.missed = [0] * len(self.worth)
        while self.tries < tries and taken < STEPS:
            self.tries += 1
            item = Item(self, rng)
            for s in self.steps:
                if s["kind"] == "stop":
                    if not item.has(s["want"]):
                        break
                    continue
                for _ in range(s.get("most", 1)):
                    if "until" in s and all(item.has(w) for w in s["until"]):
                        break
                    taken += "until" in s
                    spare = s["uses"][1:] if s.get("side") and s["kind"] != "forge" and not item.omen_matters(s) else []
                    if n := item.follow(s):
                        used.update({u: n for u in s["uses"] if u not in spare})
            else:
                if all(item.has(w) for w in self.want):
                    hits += 1
                    continue
            for i, (wants, _) in enumerate(self.worth):
                if all(item.has(w) for w in wants):
                    self.missed[i] += 1
                    break
        return hits / self.tries, {u: used[u] / self.tries for u in self.keys}


# --- money ------------------------------------------------------------------------
def key(name: str) -> str:
    """The price key of a material."""
    page = ("omens" if name.startswith("Omen") else "essences" if "Essence" in name else "verisium" if name.endswith("Alloy")
            else "runes" if name == ASTRID else "forgemarks-and-bloodmarks" if name in FORGE else "currency")
    return f"{page}/{name}"


def price(book: Book, text: str | None) -> float | None:
    if not text:
        return None
    name, _, rank = text.partition(" @")
    try:
        return book.price(name, int(rank or 2))
    except KeyError as e:
        print(f"no price: {e.args[0]}")
        return None


def money(x: float | None) -> str:
    return "unknown" if x is None else f"{x:.4g} div"


def worth(book: Book, text: str) -> tuple[list[str], float]:
    """'<mod> and <mod> = <price>' as (mods, price)."""
    mods, sign, ask = text.rpartition("=")
    if not sign or mods.rstrip().endswith(">"):
        raise Refused(f"--worth needs '= <price>' at the end: {text!r}")
    try:
        value = float(ask)
    except ValueError:
        value = price(book, ask.strip())
    if value is None:
        raise Refused(f"--worth has no price: {text!r}")
    return [m.strip() for m in mods.split(" and ") if m.strip()], value


def report(plan: Plan, book: Book, start_price: str | None, buy: str | None) -> None:
    try:
        chance, used = plan.run()
    except Unknown as e:
        chance, used = None, {}
        print(f"chance: unknown. {e}. {toolkit.DECIDE}")
    for u in plan.keys:
        if u.startswith("Omen") and chance is not None and not used[u]:
            print(f"NOTE: leave out the {u}: the item is always full on the side where it matters, so the game has no other choice")
    costs = {"the item you start from": (1.0, price(book, start_price))}
    costs |= {u: (used.get(u), price(book, k)) for u, k in plan.keys.items()}
    for name, (n, each) in costs.items():
        print(f"  {'?' if n is None else format(n, '.3g'):>6} x {name:<34} {money(each)}")
    whole = all(n is not None and each is not None for n, each in costs.values())
    cost = sum(n * each for n, each in costs.values()) if whole else None
    print(f"cost of a try: {money(cost)}" + ("" if whole else " (a part of it is unknown, above)"))
    bought = price(book, buy)
    if chance is not None:
        error = 2 * math.sqrt(chance * (1 - chance) / plan.tries)
        print(f"chance: {chance:.1%}" + (f" (give or take {error:.1%} from {plan.tries:,} tries)" if error else ""))
        if plan.weights - {"poe2db"}:
            print("ESTIMATE: some of the weights are not poe2db's own (" + ", ".join(sorted(plan.weights - {"poe2db"})) + "; what each means: tools/mods.py)")
        if plan.same_group:
            print(f"NOTE: in {plan.same_group / plan.tries:.0%} of tries the item kept a mod of the same group as the alloy's or essence's. "
                  "If the game removes that one first, the chance is higher")
        if not chance:
            print("the wanted item never came out")
        elif cost is not None:
            each = cost / chance
            many = 1 if chance == 1 else math.ceil(math.log(0.1) / math.log(1 - chance))
            print(f"cost of one finished item: {money(each)} on average, {'before what misses sell for' if plan.worth else 'misses counted as worth nothing'}; {many} tries give one 9 times in 10")
            if bought:
                print(f"to buy it: {money(bought)}, so {'making it is cheaper' if each < bought else 'buying it is cheaper'} on average")
    if plan.worth and chance is not None and cost is not None:
        asks = 0.0
        for (wants, ask), n in zip(plan.worth, plan.missed):
            asks += n / plan.tries * ask
            print(f"  a miss with {' and '.join(w['text'] for w in wants) or 'anything else'}: {n / plan.tries:.1%}, asks {money(ask)}")
        if bought:
            asks += chance * bought
            print(f"profit of a try: {asks * SOLD_AT - cost:+.4g} div if everything sells at {SOLD_AT} of its ask (assumed)")
    if chance is None or cost is None or not bought:
        print(f"to buy it: {money(bought)}" + ("" if buy else " (name its price key with --buy)"))
    print(book.stamp())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base")
    ap.add_argument("--ilvl", type=int, required=True)
    ap.add_argument("--start", choices=("normal", "magic", "rare"), default="normal")
    ap.add_argument("--has", action="append", default=[])
    ap.add_argument("--others", type=int, default=0)
    ap.add_argument("--do", action="append", required=True)
    ap.add_argument("--want", action="append", required=True)
    ap.add_argument("--start-price")
    ap.add_argument("--buy")
    ap.add_argument("--worth", action="append", default=[])
    a = ap.parse_args()
    try:
        book = Book()
        report(Plan(a.base, a.ilvl, a.start, a.do, a.want, a.has, a.others, [worth(book, w) for w in a.worth]), book, a.start_price, a.buy)
    except Refused as e:
        print(f"REFUSED: {e}")
        return 1
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
