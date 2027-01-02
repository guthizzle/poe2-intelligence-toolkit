#!/usr/bin/env python3
"""The pieces of the saved trade listings that do most worn together, over all slots at once and within a budget.

  python tools/listed_set.py build.xml --loadout "Levels 40-60 (lvl 60)" --budget 5 --slot "Ring 1,Ring 2,Gloves,Boots" -o new.xml

One piece alone is judged wrong: a ring that loses a resistance is the best one when the boots bring it back. So every try is a whole set,
scored as gear_search.py scores one: what it lacks costs more than any damage gains. First the best single change again and again, then two
slots at a time, until neither helps or the time is over. Attribute passives are turned where that lets a set be worn. Each piece gets the runes
of the item it replaces, as far as its sockets go, and their price is in its own.

Limits: a listing doesn't say which level its modifiers ask for, so only the base's is checked. A listing may be gone: the time it was seen is
shown. Uniques aren't in it (upgrades.py and gear_search.py try those), nor what the player owns (owned_set.py: run that first). It never searches the trade site.
Other options are upgrades.py's own: --keep, --hold and --goal (tools/aims.py), --max-divines for each piece, --minutes, --json.
"""
from __future__ import annotations

import itertools
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gear_search as gs  # noqa: E402
import listings  # noqa: E402
import mana_fix  # noqa: E402
import obtainable  # noqa: E402
import owned  # noqa: E402
import upgrades as up  # noqa: E402
from upgrades import Found, Step, Upgrades, base_of, class_of, runed, split  # noqa: E402

PLACES = ("Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Belt")
PAIRED = 14          # pieces of each slot that are tried two slots at a time
MENDED = 60          # sets a round that only an attribute keeps from being worn, and that are tried again with passives turned
NEAR = 0.01          # a cheaper piece that loses less than this is taken


def runes_of(raw: str) -> list[str]:
    return [r for r in re.findall(r"^Rune: (.+)$", raw, re.M) if r != "None"]


def as_dry(m: dict, was: dict) -> dict:
    """These numbers with the mana the build is short of already given: new gear may cost it no more, and mending that isn't what was asked."""
    return {**m, "mana_regen": m["mana_regen"] + max(0.0, -mana_fix.mana_net(was))}


def seen(i: dict) -> str:
    return f"{i['price']}, seen {i['time']:%d %b %H:%M} UTC, listing {i['id'][:8]}"


class Shop:
    def __init__(self, u: Upgrades, hours: float, budget: float | None, most: float, level: int):
        self.u, self.budget = u, budget
        self.lines: dict[tuple, list[str]] = {}
        self.asks: dict[str, float] = {}
        self.pools: dict[str, list[Step]] = {}
        asked = {x.strip().lower() for x in (u.a.replace or "").split(",")}
        u.spared = {s: lines for s, lines in u.uncounted().items() if s.lower() not in asked}     # a unique worn for what PoB can't count stays
        top = most if budget is None else min(most, budget)
        rows = [i for i in listings.saved(hours) if not i["gone"] and i["div"] is not None and i["div"] <= top and i["base"] in listings.bases()]
        for slot in PLACES:
            if u.only and slot.lower() not in u.only or slot in u.raw and slot not in u.open or slot in u.spared:
                continue
            old = u.raw.get(slot, "")
            for i in rows:
                base = u.gear.bases.get(i["base"])
                if base and slot in owned.slots(i["base"]) and base["drop_level"] <= level and (not slot.startswith("Weapon") or old and class_of(i["base"]) == class_of(base_of(old))):
                    self.pools.setdefault(slot, []).append(self.step(slot, i, old))

    def step(self, slot: str, i: dict, old: str) -> Step:
        raw = listings.typed(i)
        names = runes_of(old)[:raw.count("\nRune: None")]
        paid = [obtainable.rune_price(self.u.book, n) for n in names]
        if names:
            raw = self.with_runes(raw, i["base"], names)
        self.asks[i["id"]] = i["div"] + sum(p[0] for p in paid if p)
        says = f"{i['base']}: " + " | ".join(t for m in i["mods"].split(" | ") if m and (x := listings.split_mod(m)) and x[0] != "R" for t in [x[1]])
        return Step("listed", slot, says + (f"; with {', '.join(names)}" if names else ""), {slot: raw}, name=i["id"], price=(self.asks[i["id"]], seen(i) + (", runes included" if names else "")))

    def with_runes(self, raw: str, base: str, names: list[str]) -> str:
        """The listing with these runes in its sockets, as far as they fit this kind of item."""
        key = (base, *names)
        if key not in self.lines:
            try:
                self.lines[key] = [x for x in split(self.u.pob.item_text(base=base, runes=names)["raw"])[1] if "{rune}" in x]
            except gs.PobError:
                self.lines[key] = []
        sockets = raw.count("\nRune: None")
        return runed(raw, names + ["None"] * (sockets - len(names)), self.lines[key]) if self.lines[key] else raw

    def score(self, m: dict) -> float:
        return gs.score(as_dry(m, self.u.was), self.u.need)

    def paid(self, steps: dict[str, Step]) -> float:
        return sum(s.price[0] for s in steps.values())

    def allowed(self, steps: dict[str, Step]) -> bool:
        names = [s.name for s in steps.values()]
        return len(set(names)) == len(names) and (self.budget is None or self.paid(steps) <= self.budget + 1e-9)

    def best_of(self, sets: list[dict[str, Step]]) -> list[tuple[float, dict[str, Step], list[Step], dict]]:
        """(score, set, passives turned for it, numbers), best first."""
        sets = [s for s in sets if self.allowed(s)]
        u, out, mend = self.u, [], []
        for s, f in zip(sets, u.tried([[*s.values()] for s in sets])):
            if f:
                out.append((self.score(f.m), s, [], f.m))
                if f.m["dps"] > 0 and any(f.m[a] < f.m["req_" + a] for a in ("str", "dex", "int")) and (turn := u.level_out(f.m)):
                    mend.append((f.worth, s, turn))
        mend = sorted(mend, key=lambda r: -r[0])[:MENDED]
        for (_, s, turn), f in zip(mend, u.tried([[*s.values(), turn] for _, s, turn in mend])):
            if f:
                out.append((self.score(f.m), s, [turn], f.m))
        return sorted(out, key=lambda r: -r[0])

    def search(self) -> tuple[float, dict[str, Step], list[Step], dict]:
        """The best set found. Empty when what is worn already is."""
        u = self.u
        best = (self.score(u.was), {}, [], u.was)
        while not u.late:
            have = best[1]
            singles = self.best_of([{**have, slot: s} for slot, pool in self.pools.items() for s in pool if s is not have.get(slot)] + [{k: v for k, v in have.items() if k != slot} for slot in have])
            if singles and singles[0][0] > best[0] + gs.WORTH:
                best = singles[0]
                continue
            # what is good alone, and what would be if the other slots paid for it
            tops: dict[str, list[Step]] = {}
            for slot, pool in self.pools.items():
                mine = [(r[0], gs.power(r[3], u.need), r[1][slot]) for r in singles if slot in r[1] and r[1][slot] is not have.get(slot)]
                picked = [x[2] for k in (0, 1) for x in sorted(mine, key=lambda x: -x[k])[:PAIRED // 2]]
                tops[slot] = [*{s.name: s for s in picked + sorted(pool, key=lambda s: s.price[0])[:2]}.values()]
            pairs = self.best_of([{**have, a: x, b: y} for a, b in itertools.combinations(tops, 2) for x in tops[a] for y in tops[b]])
            if not pairs or pairs[0][0] <= best[0] + gs.WORTH:
                break
            best = pairs[0]
        for slot in list(best[1]):      # no more for a piece than it is worth here
            now = best[1][slot]
            same = [r for r in self.best_of([{**best[1], slot: s} for s in self.pools[slot] if s.price[0] < now.price[0]]) if r[0] >= best[0] - NEAR]
            if same:
                best = min(same, key=lambda r: self.paid(r[1]))
        return best


def chosen(u: Upgrades, hours: float, budget: float | None, most: float, level: int) -> tuple[list[Found], dict, int]:
    """(the pieces in the order that gains most first, each measured on top of those before; the numbers of them all; how many were looked at)."""
    shop = Shop(u, hours, budget, most, level)
    _, pieces, turns, m = shop.search()
    steps = [[s] for s in pieces.values()]
    if turns and steps:         # the passives are turned first, so that each piece can be worn when it is put on
        steps[0] = [*steps[0], *turns]
    return u.in_order([Found(s, u.was, u.was, u.need) for s in steps]) if steps else [], m, sum(map(len, shop.pools.values()))


def tell(u: Upgrades) -> int:
    a = u.a
    order, _, looked = chosen(u, a.hours, a.budget, a.max_divines, u.w.info["context"]["level"])
    last = order[-1].m if order else u.was
    made = up.write(a.build, a.loadout, [s for f in order for s in f.steps], a.out) if a.out and order else None
    lacking = gs.lacks(as_dry(last, u.was), u.need)
    if a.json:
        print(json.dumps({"loadout": a.loadout, "dps": u.was["dps"], "ehp": u.was["ehp"], "looked_at": looked, "order": [up.as_json(f, u) for f in order], "spent": round(sum(u.bill(f) for f in order), 3), "short_of": lacking}, indent=1))
        return 0
    print(f"{a.loadout}: {u.was['dps']:,.0f} Full DPS, {u.was['ehp']:,.0f} effective life" + (f". Already short of: {', '.join(x)}" if (x := gs.lacks(u.was, u.need)) else ""))
    print(f"\nThe best set from {looked:,} places for saved listings of the last {a.hours:g} hours" + (f", for {sum(u.bill(f) for f in order):.3g} div" + (f" of {a.budget:g}" if a.budget is not None else "") if order else "") + ", most gain for the money first (numbers add up from the top):")
    for i, f in enumerate(order, 1):
        print(f"{i:3}. {up.told(f, u.was, u)}")
    if not order:
        print("  nothing that beats what is worn" if looked else "  no saved listing fits: book a search first (governance/trade-access.md)")
    print(f"Still short of: {', '.join(lacking)}" if lacking else "Short of nothing that a loadout must keep.")
    for slot, lines in u.spared.items():
        print(f"Kept: {up.called(u.raw[slot])} ({slot}). PoB doesn't count \"{'; '.join(lines)}\". --replace \"{slot}\" tries others there")
    print("Asking prices when last seen: a piece may be gone. The levels that modifiers ask for aren't in a listing. Two pieces that are worth it only together may look bad in this order.")
    if a.out:
        print(f"\nSaved {a.out}: {made['dps']:,.0f} Full DPS" if made else "\nNothing to save.")
    return 0


def main() -> int:
    ap = up.parser()
    ap.description = __doc__
    ap.add_argument("--hours", type=float, default=24.0, help="listings seen in the last so many hours (default 24)")
    a = up.settled(ap.parse_args())
    if a.out and a.out.exists():
        print(f"{a.out} exists already. Give another name: this never writes over a build.", file=sys.stderr)
        return 2
    try:
        a.loadout = a.loadout or up.try_out.one_loadout(a.build, None)["loadouts"][0]["name"]
        u = Upgrades(a.build, a.loadout, a)
    except (up.make_build.BadPlan, gs.PobError, up.aims.BadFormula, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    try:
        return tell(u)
    finally:
        u.w.close()


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
