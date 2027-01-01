#!/usr/bin/env python3
"""The best set for a loadout made of nothing but gear the player already owns: stash and characters, uniques and rares.

  python tools/owned_set.py build.xml --loadout "Start (lvl 23)" -o owned.xml
  python tools/owned_set.py build.xml --loadout "Start (lvl 23)" -o owned.xml --keep "item: Weapon 1"       what is bought anyway stays
  python tools/owned_set.py build.xml --loadout "Start (lvl 23)" --level 26 -o owned26.xml                  what can go on three levels later

Run it before anything is bought: shopping_list.py only prices the set a build has. It takes every owned piece (owned.py) the character can wear at the
loadout's level, tries each in its slot and then every two slots together, until no change helps. Then it says, slot by slot, what goes on, what it does
beside the next best pieces, and which slots have nothing owned that helps. Minutes: under one for a hundred items.

It prefers damage, then movement speed and effective life, as gear_search.py does; --goal "dps * ehp" makes life count as much as damage. Resistances count through effective life, and --capped makes
75% a must. What the build can't use its gear or gems without (attributes, Spirit) is a must always, and mana a second no worse than now.
A pair of weapons is left as it is: an owned weapon is tried only where it is the kind worn now. Runes stay as they are in each piece, so an
empty socket is named. Flasks, charms and jewels aren't tried. A piece whose rolls nobody copied can't be judged: it is named at the end.
"""
from __future__ import annotations

import argparse
import itertools
import math
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aims  # noqa: E402
import gear_search as gs  # noqa: E402
import make_build  # noqa: E402
import mana_fix  # noqa: E402
import owned  # noqa: E402
from pob_headless import PobError  # noqa: E402

SLOTS = ("Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Belt", "Amulet", "Ring 1", "Ring 2")
NOTHING = {"id": "", "name": "nothing", "base": "", "pob": "", "worn_by": ""}
LITTLE = 0.002    # a change has to do more than this


def level_of(x: dict) -> int:
    """The level an owned item asks for: written on it, or its base's. One that says nothing asks for none."""
    said = re.search(r"^Requires:.*?Level (\d+)", x["text"], re.M) or re.search(r"^LevelReq: (\d+)", x["text"], re.M)
    return int(said[1]) if said else 0


def empty_sockets(x: dict) -> int:
    """Sockets without a rune, as far as the text says: a copied item lists its sockets and the lines its runes give."""
    sockets = re.search(r"^Sockets: ([S ]+)$", x["text"], re.M)
    return len(sockets[1].split()) if sockets and "(rune)" not in x["text"] and "{rune}" not in x["text"] else 0


def wearable(slots: list[str], level: int, weapons: dict[str, str]) -> tuple[dict[str, list[dict]], list[dict], list[dict]]:
    """(what can go in each slot, what needs a higher level, what has no known rolls)."""
    fits: dict[str, list[dict]] = {s: [] for s in slots}
    later, unknown = [], []
    for x in sorted(owned.everything(), key=lambda x: bool(x["worn_by"])):      # of two alike, the one nobody wears
        places = [s for s in owned.slots(x["base"], x["item_class"]) if s in fits and (s not in weapons or owned.bases().get(x["base"]) == weapons[s])]
        if not places:
            continue
        if "pob" not in x:
            unknown.append(x)
        elif level_of(x) > level:
            later.append(x)
        else:
            for s in places:
                fits[s].append(x)
    return fits, later, unknown


def worth(m: dict | None, was: dict, capped: bool, want: aims.Aims | None = None) -> float:
    """Damage (or the caller's --goal), speed and effective life, less what the character couldn't wear, reserve or pay."""
    p = gs.power(m, {"aims": want})
    if p < -1e8:
        return p
    p -= sum(0.5 + 0.02 * (m["req_" + a] - m[a]) for a in ("str", "dex", "int") if m[a] < m["req_" + a])
    p -= 1.0 if m["spirit_unreserved"] < 0 else 0
    short = min(0.0, mana_fix.mana_net(was)) - mana_fix.mana_net(m)
    p -= 0.03 * max(0.0, short - 1)
    p -= want.cost(m) if want else 0
    return p - (0.1 * sum(max(0, 75 - m[k]) for k in ("fire_res", "cold_res", "lightning_res")) if capped else 0)


class Set:
    def __init__(self, workers, fits: dict[str, list[dict]], was: dict, capped: bool, want: aims.Aims | None = None):
        self.w, self.fits, self.was, self.capped, self.want = workers, fits, was, capped, want
        self.on: dict[str, dict] = {}
        self.seen: dict[tuple, tuple[float, dict | None]] = {}

    def key(self, on: dict[str, dict]) -> tuple:
        return tuple(on.get(s, NOTHING)["id"] for s in self.fits)

    def measure(self, sets: list[dict[str, dict]]) -> list[tuple[float, dict | None]]:
        new = {self.key(x): x for x in sets if self.key(x) not in self.seen}
        got = self.w.map([{"items": [{"slot": s, "raw": x[s]["pob"]} for s in self.fits]} for x in new.values()])
        self.seen |= {k: (worth(m, self.was, self.capped, self.want), m) for k, m in zip(new, got)}
        return [self.seen[self.key(x)] for x in sets]

    def legal(self, on: dict[str, dict]) -> bool:
        used = [x["id"] for x in on.values() if x["id"]]
        return len(used) == len(set(used))      # one piece can't be in two slots

    def tries(self, slots: tuple[str, ...]) -> list[dict[str, dict]]:
        out = [self.on | dict(zip(slots, pick)) for pick in itertools.product(*([NOTHING, *self.fits[s]] for s in slots))]
        return [x for x in out if self.legal(x)]

    def best_of(self, sets: list[dict[str, dict]]) -> bool:
        if not sets:
            return False
        now = self.measure([self.on])[0][0]
        rows = self.measure(sets)
        i = max(range(len(rows)), key=lambda i: rows[i][0])
        if rows[i][0] <= now + LITTLE:
            return False
        self.on = sets[i]
        return True

    def run(self) -> None:
        self.on = {s: NOTHING for s in self.fits}
        open_slots = [s for s in self.fits if self.fits[s]]
        while any([self.best_of(self.tries((s,))) for s in open_slots]):
            pass
        while self.best_of([x for pair in itertools.combinations(open_slots, 2) for x in self.tries(pair)]):
            pass


def called(x: dict) -> str:
    return f"{x['name']}, {x['base']}" + (f" (worn by {x['worn_by']})" if x["worn_by"] else "")


def against(m: dict | None, n: dict) -> str:
    if not m or m["dps"] <= 0:
        return "the skill can't be used"
    short = [f"{m[a]:.0f} of {m['req_' + a]:.0f} {a}" for a in ("str", "dex", "int") if m[a] < m["req_" + a]] + (["too little Spirit"] if m["spirit_unreserved"] < 0 else [])
    return f"{100 * (m['dps'] / n['dps'] - 1):+.0f}% damage, {100 * (m['ehp'] / n['ehp'] - 1):+.0f}% effective life, {100 * (m['move'] - n['move']):+.0f} points speed" + (f"; can't be worn so: {', '.join(short)}" if short else "")


def line(m: dict) -> str:
    return (f"{m['dps']:,.0f} damage a second, {m['ehp']:,.0f} effective life, movement speed {100 * m['move'] - 100:.0f}%, resistances "
            f"{m['fire_res']:.0f}/{m['cold_res']:.0f}/{m['lightning_res']:.0f}/{m['chaos_res']:.0f}, mana {mana_fix.mana_net(m):+.0f} a second")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout", required=True)
    ap.add_argument("-o", "--out", type=Path, required=True)
    ap.add_argument("--level", type=int, help="the level it is worn at (default: the loadout's)")
    ap.add_argument("--capped", action="store_true", help="75%% fire, cold and lightning resistance is a must, where the gear can reach it")
    aims.option(ap)
    a = ap.parse_args()
    if a.out.exists():
        print(f"{a.out} exists already. Give another name: this never writes over a build.", file=sys.stderr)
        return 2
    try:
        w = mana_fix.Workers(min(os.cpu_count() or 2, 8), str(a.build), a.loadout, None)
    except (PobError, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    try:
        view = {i["slot"]: i for i in w.pobs[0].view()["items"]}
        raws = w.pobs[0].describe()["items"]
        want = aims.of(a)
        want.check(w.base, w.pobs[0].view().get("custom"))
        keep = want.slots(raws)
        weapons = {s: owned.bases().get((raws.get(s, "").strip().split("\n") + [""] * 3)[2].strip(), "") for s in ("Weapon 1", "Weapon 2")}
        slots = [s for s in SLOTS if s not in keep and (s not in weapons or s in view)]
        level = a.level or w.level
        fits, later, unknown = wearable(slots, level, weapons)
        stays = [s for s in weapons if s in slots and not fits[s]]      # nothing owned of that kind: what the plan has stays, and is bought
        fits = {s: x for s, x in fits.items() if s not in stays}
        was = w.base
        s = Set(w, fits, was, a.capped, want)
        s.run()
        now = s.measure([s.on])[0][1]
        print(f"As planned: {line(was)}\nAll owned:  {line(now)}\n")
        for slot in fits:
            mine = s.on[slot]
            others = sorted((r for r in s.tries((slot,)) if r[slot]["id"] != mine["id"]), key=lambda r: -s.measure([r])[0][0])[:3]
            sockets = f"; {n} empty socket{'s' * (n > 1)}" if (n := empty_sockets(mine) if mine["id"] else 0) else ""
            print(f"- {slot}: " + (f"{called(mine)} [{mine['id']}]{sockets}" if mine["id"] else "NOTHING OWNED HELPS: buy here or leave it empty"))
            for o in others:
                print(f"    {called(o[slot]) if o[slot]['id'] else 'empty'} instead: {against(s.measure([o])[0][1], now)}")
        for slot in stays:
            print(f"- {slot}: NONE OWNED of this kind ({weapons[slot] or 'unknown'}), so what the plan has stays: that is a buy")
        if later:
            print("\nFor a higher level (--level tries them): " + "; ".join(f"{called(x)}, {level_of(x)}" for x in sorted(later, key=level_of)))
        if unknown:
            print("Rolls unknown, so not tried: " + "; ".join(called(x) for x in unknown))
        seen = max((x["recorded_at"] for x in owned.everything() if x["source"] == "copied"), default="")
        print(f"The stash was last copied {seen[:16].replace('T', ' ') or 'never'} UTC. What a character wears is as old as its last reading (characters.py list).")
        plan = make_build.plan_of(a.build)
        x = next(p for p in plan["loadouts"] if p["name"] == a.loadout)
        for slot in fits:
            x["skills"] = [g for g in x["skills"] if g.get("from") != slot]
            x["items"].pop(slot, None)
            if s.on[slot]["id"]:
                x["items"][slot] = s.on[slot]["pob"]
        made = next(r for r in make_build.make(plan, a.out)[0] if r["loadout"] == a.loadout)
        if not math.isclose(made["dps"], now["dps"], rel_tol=0.01):
            print(f"WARNING: the written file shows {made['dps']:,.0f} damage a second, not {now['dps']:,.0f}")
        print(f"{w.checks:,} tries. Saved {a.out}")
    except (PobError, make_build.BadPlan) as e:
        print(e, file=sys.stderr)
        return 1
    finally:
        w.close()
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
