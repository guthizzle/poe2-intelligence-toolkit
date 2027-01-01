#!/usr/bin/env python3
"""What the player already owns that clearly beats what a loadout wears, slot by slot, measured in PoB.

  python tools/owned_better.py <build.xml> [--loadout "<name>"] [--all]      --all: every owned piece that fits, also the worse ones

Every owned piece whose rolls are known (tools/owned.py) goes in each slot it fits, one at a time, with the rest of the build as it is. It counts as better when
nothing the build keeps breaks (resistances, attributes, Spirit, mana, rarity, chaos resistance) and damage, movement speed and effective life together,
weighed as in upgrades.py, gain CLEARLY or more. A piece that only lacks an attribute is tried again with attribute passives turned to it, and says which. A resistance already under 75% and mana that already runs dry are not kept, so they may fall. `build_check.py` fails a loadout that leaves such a piece out. Changes nothing.

For a build that is being played, `build_check.py` also says what each new piece of the next stage gives over the one worn now (worn-replaced).

Limits: one piece at a time, so a piece that only works beside another change isn't found (upgrades.py tries those). Flasks, charms and jewels are left out,
and so are weapons of a two-handed kind where another off hand is worn. What an item does that PoB can't count isn't in it.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import owned  # noqa: E402
import upgrades  # noqa: E402
import skill_test  # noqa: E402
import tree_path  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

CLEARLY = math.log(1.15)     # as much as 15% more damage: our choice, so that a near tie is no fault
NAMES = {"Strength": "str", "Dexterity": "dex", "Intelligence": "int"}
PASSIVE, BOOST = 5, 1.5      # what an attribute passive gives, and more than a build raises that by: the first guess of how many to turn is never too high
LEFT_OUT = re.compile(r"flask|charm|jewel", re.I)
SWAP = " Swap"                # the second weapon set's slots end in this
COLOUR = re.compile(r"\^(?:x[0-9A-Fa-f]{6}|\d)")     # PoB's colour codes
NEEDS_LEVEL = re.compile(r"^LevelReq: (\d+)", re.M)


class Better(NamedTuple):
    slot: str
    item: dict             # the row of owned.everything()
    worn: str
    gain: float            # weighed, as a natural logarithm
    dps: float             # as a share: 0.1 is 10% more
    life: float
    breaks: list[str]
    turned: list[dict] = []   # attribute passives that have to give another attribute for it: {"id", "from", "to"}

    def says(self) -> str:
        return (f"{self.item['name']}, {self.item['base']} ({owned.says(self.item)}) instead of {self.worn or 'nothing'} in {self.slot}: DPS {self.dps:+.0%}, effective life {self.life:+.0%}"
                + (f"; first turn {len(self.turned)} attribute passive{'s' * (len(self.turned) > 1)}: " + ", ".join(f"{t['from']} [{t['id']}] to {t['to']}" for t in self.turned) if self.turned else "")
                + (f"; breaks {', '.join(self.breaks)}" if self.breaks else ""))


@lru_cache(None)
def keystone_names() -> frozenset[str]:
    return frozenset(n["name"] for n in tree_path.load_tree().values() if isinstance(n, dict) and n.get("isKeystone") and n.get("name"))


def keystones(item: dict | None) -> set[str]:
    """The keystones a worn item gives, such as Giant's Blood on Treefingers: PoB doesn't always notice what the build can't do without them."""
    return {COLOUR.sub("", line).strip() for line in (item or {}).get("lines") or []} & keystone_names()


def both_sets(slot: str, items: dict[str, dict]) -> list[list[str]]:
    """The slots a weapon goes in together: both sets' where both wear the same one, else each set's by itself."""
    if not slot.startswith("Weapon") or slot.endswith(SWAP):
        return [] if slot.endswith(SWAP) else [[slot]]
    pair = [s for s in (slot, slot + SWAP) if s in items]
    return [pair] if len({items[s]["name"] for s in pair}) == 1 else [[s] for s in pair]


def turned(pob: Pob, change: list[dict], m: dict, view: dict) -> tuple[dict, list[dict]]:
    """(the numbers with the fewest attribute passives turned so that nothing lacks an attribute, those passives), or the same numbers where turning can't do it."""
    free = [(n["id"], n["name"]) for n in view.get("nodes", []) if n.get("attribute") and not n.get("weapon_set") and n["name"] in NAMES]
    now, out = m, []
    while free:
        lack = {a: now["req_" + k] - now[k] for a, k in NAMES.items() if now[k] < now["req_" + k]}
        if not lack:
            return now, out
        to = max(lack, key=lack.get)
        spare = {a: now[k] - now["req_" + k] for a, k in NAMES.items()}
        for _ in range(max(1, math.floor(lack[to] / PASSIVE / BOOST))):     # as many as surely needed, then one at a time
            left = [(spare[a], i, a) for i, a in free if a != to and spare[a] >= PASSIVE]
            if not left:
                return m, []
            _, i, a = max(left)
            free.remove((i, a))
            spare[a] -= PASSIVE
            out.append({"id": i, "from": a, "to": to})
        now = pob.swap(items=change, attributes=[{"id": t["id"], "to": t["to"]} for t in out])
    return m, []


def best(found: list[Better]) -> list[Better]:
    """Of these pieces, the best first, the one of each slot that clearly beats what is worn."""
    out: dict[str, Better] = {}
    for b in found:
        if b.gain >= CLEARLY and not b.breaks and not any(b.item["id"] == y.item["id"] for y in out.values()):
            out.setdefault(b.slot, b)
    return list(out.values())


def replaced(found: list[Better], who: str) -> list[Better]:
    """What this character wears and the plan replaces, each piece in the slot where it does best."""
    out: dict[str, Better] = {}
    for b in found:
        if b.item.get("worn_by") == who and b.slot not in out and not any(b.item["id"] == y.item["id"] for y in out.values()):
            out[b.slot] = b
    return list(out.values())


def find(pob: Pob, info: dict, view: dict, everything: bool = False) -> list[Better]:
    """The open loadout's slots with an owned piece that clearly beats what is worn, the best first; one piece a slot unless everything is asked for."""
    was, level = info["base"], info["context"]["level"]
    if was["dps"] <= 0:
        return []
    need = {"chaos": was["chaos_res"] if was["chaos_res"] < 50 else 50, "rarity": min(was["rarity"], 100), "recovery": 0.0}
    items = {i["slot"]: i for i in view["items"]}
    worn = {i["name"].lower() for i in items.values()}
    dry = upgrades.mana_fix.mana_net(was) < 0       # what the loadout doesn't keep itself is no loss: effective life counts the resistances
    out = []
    for x in owned.everything():
        if "pob" not in x or x["rarity"] not in ("rare", "unique") or {x["name"].lower(), f"{x['name']}, {x['base']}".lower()} & worn:
            continue
        lv = NEEDS_LEVEL.search(pob.read_item(x["pob"])["raw"])
        if lv and int(lv[1]) > level:
            continue
        two = upgrades.class_of(x["base"]) in skill_test.TWO_HANDS
        for places in [p for s in dict.fromkeys([*owned.slots(x["base"], x["item_class"]), *["Weapon 2"] * two]) for p in both_sets(s, items)]:
            slot, end = places[0], SWAP if places[0].endswith(SWAP) else ""
            hands = items.get("Weapon 1" + end, {}).get("type"), items.get("Weapon 2" + end, {}).get("type")
            kind = upgrades.class_of(x["base"]).rstrip("s")
            if LEFT_OUT.search(slot) or slot.startswith("Weapon") and slot not in items or slot.startswith("Weapon 1") and two and hands[1] and hands[1] != kind:
                continue
            if slot.startswith("Weapon 2") and hands[0] in skill_test.TWO_HANDS and hands[1] != kind:
                continue
            change, turns = [{"slot": s, "raw": x["pob"]} for s in places], []
            try:
                m = pob.swap(items=change)
            except PobError as e:
                if "out of the build" in str(e):       # the worn piece gives the main skill
                    continue
                raise
            if m["dps"] > 0 and any(m[k] < m["req_" + k] for k in NAMES.values()) and upgrades.worth(m, was) >= CLEARLY / 2:   # PoB gives the whole piece also where it can't be worn
                m, turns = turned(pob, change, m, view)
            gain = upgrades.worth(m, was)
            lost = [b for b in upgrades.broken(m, was, need) if not (any(b.startswith(n + " resistance") and was[k] < 75 for n, k in upgrades.RES) or b.startswith("mana") and dry)]
            lost += sorted(keystones(items.get(slot)) - {line.strip() for line in x["pob"].splitlines()})
            out.append(Better(" and ".join(places), x, items[slot]["name"] if slot in items else "", gain, m["dps"] / was["dps"] - 1, m["ehp"] / was["ehp"] - 1 if was["ehp"] else 0.0,
                              lost, turns))
    out.sort(key=lambda b: -b.gain)
    return out if everything else best(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    try:
        with Pob() as pob:
            info = pob.load(a.build)
            info = pob.loadout(a.loadout) if a.loadout else info
            found = find(pob, info, pob.view(), a.all)
    except PobError as e:
        print(e, file=sys.stderr)
        return 1
    print("\n".join(b.says() for b in found) or "Nothing owned clearly beats what this loadout wears.")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
