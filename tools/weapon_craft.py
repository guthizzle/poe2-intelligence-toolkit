#!/usr/bin/env python3
"""Score a physical weapon craft from a magic base: damage odds, cost and profit.

  python tools/weapon_craft.py list [--haircut 0.675] [--sold 0.7]
        every craft in projects/profit-crafting/weapon-crafts.json, best profit first
  python tools/weapon_craft.py show <craft id>            steps, costs, damage bands and prices
  python tools/weapon_craft.py batch <craft id>=10 <craft id>=5 [--haircut 0.675] [--sold 0.7]
        what a mixed batch makes: average, bad run (1 in 20), good run, chance of a loss

--haircut is what a sale brings compared with the ask (default sale_pace.SOLD_AT, the same in every craft tool), --sold the
share of items that ever sell, --start overrides the price paid for the magic base. All money is in divines.

Steps: haste, abrasion (Greater essences), exalt-prefix/-suffix (Greater Exalt + omen), fill-suffixes (plain
Exalts until all three are full), desecrate-prefix, desecrate-attack-speed, and forge: a Greater Forgemark
(Sanguine Iron, floor 35) on every exalted prefix that adds no physical damage, then one reforge (last step only,
since an item with a fractured mod can't be marked again; fill the suffixes first so each mark keeps its side).
forge-half-done does it only when one of the exalted prefixes is already useful. Basic Forgemarks (Crimson Iron)
stop at item level 64, below every base here, so they are never used.
The model rolls real weights (tools/mods.py), Greater Exalts with a floor of 35, and a Well of Souls
reveal as the best of its ordinary options: one of the three is always a bone-only line (counted as worth nothing here), each
other one with the chance abyss_share, counted on real reveals (crafting/desecration-and-forgemarks). attack_speed_reveal is an estimate, as is any craft with "weights_from" (its own pool has no known weights): change them in the JSON to see how much they matter. Physical DPS is
(base + added) x (1 + (% physical + runes) / 100) x 1.2 quality x attacks per second, checked against
listed items. The trade site shows every weapon at 20% quality (R-0586), so quality is not a cost here; runes are. Asks are not sales. Prices come from the newest snapshot in data/prices (tools/prices.py);
the JSON only names which price to use, and an old one prints a warning.
Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mods as modlib  # noqa: E402
from prices import Book  # noqa: E402
import craft_rules  # noqa: E402
import sale_pace  # noqa: E402
import wearers  # noqa: E402
import toolkit  # noqa: E402

CRAFTS = modlib.ROOT / "projects/profit-crafting/weapon-crafts.json"
FLOOR = 35  # Greater Exalted Orb
WEAK_PHYS = 25  # a hybrid physical roll under this is worth a second roll
EXALT = {"prefix": "sinistral-exaltation", "suffix": "dextral-exaltation"}


class Item:
    def __init__(self, craft: dict, rng: random.Random):
        self.c, self.rng = craft, rng
        self.phys = rng.randint(*craft["start"]["phys"])
        self.flat = self.speed = 0.0
        self.levels, self.slots = 0, []  # +levels; exalted (mod, values), the ones a Forgemark can replace
        self.groups = {"LocalPhysicalDamagePercent"}

    def dps(self, phys: float = 0, flat: float = 0) -> float:
        c = self.c
        return ((c["damage"] + self.flat + flat) * (1 + (self.phys + phys + c["rune"]) / 100)
                * 1.2 * c["aps"] * (1 + self.speed / 100))

    def roll(self, side: str, floor: int) -> dict:
        pool = [m for m in self.c["mods"] if m["side"] == side and not self.groups & m["groups"]
                and (m["ilvl"] >= floor or m["top"])]
        return self.rng.choices(pool, [m["weight"] for m in pool])[0]

    def values(self, m: dict) -> tuple[float, float, float]:
        r = self.rng.randint
        return (r(*m["phys"]) if m["phys"] else 0,
                (r(*m["flat"][0]) + r(*m["flat"][1])) / 2 if m["flat"] else 0,
                r(*m["speed"]) if m["speed"] else 0)

    def add(self, m: dict, values: tuple) -> None:
        self.groups |= m["groups"]
        self.phys, self.flat, self.speed = self.phys + values[0], self.flat + values[1], self.speed + values[2]
        self.levels = max(self.levels, m["levels"])

    def exalt(self, side: str, floor: int) -> None:
        m = self.roll(side, floor)
        v = self.values(m)
        self.add(m, v)
        self.slots.append((m, v))

    def forge(self, need: int = 0) -> int:
        """Greater Forgemark on every useless exalted prefix, then one reforge; returns the marks used.

        With need, an item that has fewer useful exalted prefixes than that is left alone.
        """
        exalted = [x for x in self.slots if x[0]["side"] == "prefix"]
        junk = [x for x in exalted if x[1][0] < WEAK_PHYS and not x[1][1]]
        if len(exalted) - len(junk) < need:
            return 0
        for m, v in junk:
            self.groups -= m["groups"]
            self.phys -= v[0]
        for _ in junk:
            new = self.roll("prefix", FLOOR)
            self.add(new, self.values(new))
        return len(junk)


def parse(m: dict, top: set) -> dict:
    """The parts of a mod that change physical DPS."""
    t = m["text"]
    phys = re.match(r"\((\d+)-(\d+)\)% increased Physical Damage", t)
    flat = re.match(r"Adds \((\d+)-(\d+)\) to \((\d+)-(\d+)\) Physical Damage", t)
    speed = re.match(r"\((\d+)-(\d+)\)% increased Attack Speed", t)
    level = re.match(r"\+(\d) to Level of all (?:Melee|Projectile|Attack) Skills", t)
    pair = lambda x, i=1: (int(x[i]), int(x[i + 1]))
    return {"side": m["generation_type"], "groups": set(m["groups"]), "ilvl": m["ilvl"], "weight": m["weight"],
            "top": m["id"] in top, "levels": int(level[1]) if level else 0, "phys": phys and pair(phys), "speed": speed and pair(speed),
            "flat": flat and (pair(flat), pair(flat, 3))}


def borrow(live: list[dict], pool: str) -> list[dict]:
    """Weights from a similar pool, by mod family and item level (an estimate)."""
    known: dict = {}
    for m in modlib.load(pool):
        known[m["family"], m["ilvl"]] = m["weight"]
        known.setdefault(m["family"], []).append(m["weight"])
    typical = 500  # families the other pool lacks; none of them add damage
    return [{**m, "weight": known.get((m["family"], m["ilvl"])) or sum(known.get(m["family"], [typical]))
             / len(known.get(m["family"], [typical]))} for m in live]


def prepare(craft: dict) -> dict:
    live = [m for m in modlib.load(craft["pool"]) if m["ilvl"] <= 81]
    if craft.get("weights_from"):
        live = borrow(live, craft["weights_from"])
    if any(m["weight"] is None for m in live):
        sys.exit(f"{craft['pool']}: some weights are unknown, so there are no odds. {toolkit.DECIDE}")
    best = {}
    for m in live:
        key = m["family"], m["generation_type"]
        if key not in best or m["ilvl"] > best[key]["ilvl"]:
            best[key] = m
    top = {m["id"] for m in best.values()}
    page = (modlib.ROOT / f"data/item-mods/pools/{craft['pool']}.md").read_text(encoding="utf-8")
    essence = {}
    for key, name, pattern in (("haste", "Greater Essence of Haste", r"\((\d+)-(\d+)\)% increased Attack Speed"),
                               ("abrasion", "Greater Essence of Abrasion", r"Adds \((\d+)-(\d+)\) to \((\d+)-(\d+)\)")):
        hit = re.search(rf"\| {name} \|.*?{pattern}", page)
        essence[key] = [int(x) for x in hit.groups()] if hit else None
    return {**craft, "mods": [parse(m, top) for m in live], "essence": essence}


def make(craft: dict, prices: dict, rng: random.Random) -> tuple[float, float, int]:
    """One try: (cost, physical DPS, +levels)."""
    it, cost = Item(craft, rng), craft["start"]["div"] + prices["runes"]
    for step in craft["steps"]:
        if step == "haste":
            it.speed, cost = rng.randint(*craft["essence"]["haste"]), cost + prices["greater-haste"]
            it.groups.add("IncreasedAttackSpeed")
        elif step == "abrasion":
            a, b, c, d = craft["essence"]["abrasion"]
            it.flat, cost = (rng.randint(a, b) + rng.randint(c, d)) / 2, cost + prices["greater-abrasion"]
            it.groups.add("PhysicalDamage")
        elif step.startswith("exalt-"):
            side = step[6:]
            it.exalt(side, FLOOR)
            cost += prices["greater-exalt"] + prices[EXALT[side]]
        elif step == "fill-suffixes":
            for _ in range(3 - ("haste" in craft["steps"]) - sum(m["side"] == "suffix" for m, _ in it.slots)):
                it.exalt("suffix", 0)
                cost += prices["exalt"]
        elif step in ("forge", "forge-half-done"):
            cost += it.forge(need=step == "forge-half-done") * prices["greater-forgemark"]
        elif step == "desecrate-prefix":
            cost += prices["jawbone"] + prices["sinistral-necromancy"]
            options = [m for m in (it.roll("prefix", 0) for _ in range(2)) if rng.random() >= craft["abyss_share"]]
            rolled = [(m, it.values(m)) for m in options]
            if rolled:
                it.add(*max(rolled, key=lambda o: it.dps(o[1][0], o[1][1])))
        elif step == "desecrate-attack-speed":
            if "IncreasedAttackSpeed" in it.groups:
                continue  # already has attack speed: don't pay for the reveal
            cost += prices["jawbone"] + prices["dextral-necromancy"] + prices["liege"]
            if rng.random() < craft["attack_speed_reveal"]:
                it.speed += rng.randint(12, 18)
        else:
            sys.exit(f"unknown step {step!r}")
    return cost, it.dps(), it.levels


def ask(craft: dict, dps: float, levels: int = 0) -> float:
    best = [div for need, div in craft["asks"] if dps >= need][-1]
    if levels >= 3:
        best = max([best] + [div for need, div in craft.get("asks_levels", []) if dps >= need])
    return best


def tries(craft: dict, prices: dict, a, n: int, rng: random.Random) -> list[tuple[float, float, float]]:
    """(profit, cost, dps) for n tries."""
    out = []
    for _ in range(n):
        cost, dps, levels = make(craft, prices, rng)
        sold = rng.random() < a.sold
        out.append(((ask(craft, dps, levels) * a.haircut if sold else 0) - cost, cost, dps))
    return out


def load(book: Book | None = None, skip: bool = False) -> dict:
    """The craft file with every price filled in from the newest snapshot (or from book)."""
    data = json.loads(CRAFTS.read_text(encoding="utf-8"))
    book = data["book"] = book or Book()
    for cid, c in list(data["crafts"].items()):
        c["materials"] = materials(c, data["costs"])
        if craft_rules.problems(c, c["materials"]):
            data.setdefault("refused", {})[cid] = craft_rules.problems(c, c["materials"])
            del data["crafts"][cid]
    data["costs"] = {k: sum(book.ref(x) * x.get("n", 1) for x in v) for k, v in data["costs"].items()}
    for cid, c in list(data["crafts"].items()):
        try:
            c["start"]["div"] = book.ref(c["start"])
            c["keys"] = {need: key for need, key, _ in c["asks"]}
            for field in ("asks", "asks_levels"):
                c[field] = [[need, book.ref({"price": key, "factor": factor})] for need, key, factor in c.get(field, [])]
        except KeyError as e:
            if not skip:
                raise
            data.setdefault("missing", {})[cid] = e.args[0]
            del data["crafts"][cid]
    return data


USES = {"haste": ["greater-haste"], "abrasion": ["greater-abrasion"], "exalt-prefix": ["greater-exalt", "sinistral-exaltation"],
        "exalt-suffix": ["greater-exalt", "dextral-exaltation"], "fill-suffixes": ["exalt"], "forge": ["greater-forgemark"],
        "forge-half-done": ["greater-forgemark"], "desecrate-prefix": ["jawbone", "sinistral-necromancy"],
        "desecrate-attack-speed": ["jawbone", "dextral-necromancy", "liege"]}  # the costs each step pays, as in make()


def materials(c: dict, costs: dict) -> list[str]:
    """The price keys of what a craft uses. costs: the file's own "costs", before load() turns them into divines."""
    return [x["price"] for name in ["runes", *(u for step in c["steps"] for u in USES[step])] for x in costs[name]]


def market(c: dict, data: dict, t: list[tuple[float, float, float]]) -> str:
    """The columns of sale_pace.HEAD for a craft and its tries."""
    bands = [(need, div) for need, div in c["asks"]]
    share = {need: 0 for need, _ in bands}
    for _, _, dps in t:
        share[[need for need, _ in bands if dps >= need][-1]] += 1
    return sale_pace.market(data["book"], [(share[need] * div, c["keys"][need]) for need, div in bands], c["materials"])


def profits(book: Book, n: int = 3000) -> dict[str, float]:
    """Profit a try for every craft that can be priced at this moment."""
    try:
        data = load(book, skip=True)
    except KeyError:  # a currency every craft needs has no price yet
        return {}
    a = argparse.Namespace(sold=1.0, haircut=sale_pace.SOLD_AT)
    return {cid: sum(x[0] for x in tries(prepare(c), data["costs"], a, n, random.Random(1))) / n
            for cid, c in data["crafts"].items()}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["list", "show", "batch"])
    ap.add_argument("craft", nargs="*")
    ap.add_argument("--haircut", type=float, default=sale_pace.SOLD_AT)
    ap.add_argument("--sold", type=float, default=1.0)
    ap.add_argument("--start", type=float, help="price paid for the magic base")
    ap.add_argument("--tries", type=int, default=10000)
    a = ap.parse_args()
    book = Book()
    if not book.rows:
        sys.exit(book.empty())
    data = load(book, skip=True)
    prices, rng = data["costs"], random.Random(1)

    def get(cid: str) -> dict:
        if cid in data.get("missing", {}):
            sys.exit(f"{cid} can't be priced: {data['missing'][cid]}. Add what you know with python tools/prices.py add. {toolkit.DECIDE}")
        if cid not in data["crafts"]:
            sys.exit(f"no craft {cid!r}; have: {', '.join(data['crafts'])}")
        c = prepare(data["crafts"][cid])
        if a.start is not None:
            c["start"] = {**c["start"], "div": a.start}
        return c

    print(f"{data['book'].stamp()}\n{sale_pace.assumption(a.haircut, a.sold)}")
    if a.command == "list":
        rows = []
        for cid in data["crafts"]:
            c = get(cid)
            t = tries(c, prices, a, a.tries, rng)
            rows.append((sum(x[0] for x in t) / len(t), sum(x[1] for x in t) / len(t),
                         sum(x[0] > 0 for x in t) / len(t), cid, statistics.median(x[0] for x in t), market(c, data, t)))
        day, worn = wearers.load()
        print(f"worn = ladder characters wearing a rare of the craft's bases / of its kind, {day} (tools/wearers.py)" if worn
              else "worn: no ladder counts in this copy")
        print(sale_pace.LEGEND)
        print(f"{'craft':32}{'cost':>7}{'profit':>9}{'typical':>9}{'win':>7}{sale_pace.HEAD}{'worn':>15}")
        for profit, cost, win, cid, middle, supply in sorted(rows, reverse=True):
            print(f"{cid:32}{cost:7.2f}{profit:+9.2f}{middle:+9.2f}{win:7.0%}{supply}{wearers.column(worn, data['crafts'][cid]):>15}")
        for cid, bad in data.get("refused", {}).items():
            print(f"{cid}: REFUSED, {'; '.join(bad)}")
        for cid, why in data.get("missing", {}).items():
            print(f"{cid}: left out, {why}")
    elif a.command == "show":
        if len(a.craft) != 1:
            ap.error("show takes one craft id")
        c = get(a.craft[0])
        t = tries(c, prices, a, a.tries, rng)
        print(f"{c['name']} on {c['base']}, starting at {c['start']['phys'][0]}-{c['start']['phys'][1]}% physical")
        print(f"start {c['start']['div']:.4g} div ({c['start']['price']}); steps: {', '.join(c['steps'])}")
        print(f"cost {sum(x[1] for x in t) / len(t):.2f}, profit {sum(x[0] for x in t) / len(t):+.2f} a try")
        need = [x[0] for x in c["asks"]] + [1e9]
        for (low, div), high in zip(c["asks"], need[1:]):
            share = sum(low <= x[2] < high for x in t) / len(t)
            print(f"  {low:>4}+ physical DPS  {share:6.1%}  ask {div:.3g}")
    else:
        parts = [(get(x.split("=")[0]), int(x.split("=")[1])) for x in a.craft if "=" in x]
        if not parts:
            ap.error("batch takes <craft id>=<count>")
        drawn = [(tries(c, prices, a, a.tries, rng), n) for c, n in parts]
        totals = sorted(sum(x[0] for t, n in drawn for x in rng.choices(t, k=n)) for _ in range(5000))
        stake = sum(n * sum(x[1] for x in t) / len(t) for t, n in drawn)
        print(f"stake {stake:.1f}, average {sum(totals) / 5000:+.1f}, bad run {totals[250]:+.1f}, "
              f"typical {totals[2500]:+.1f}, good run {totals[4750]:+.1f}, "
              f"chance of a loss {sum(x < 0 for x in totals) / 5000:.0%}")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
