#!/usr/bin/env python3
"""What the player already owns that clearly beats what a loadout wears, slot by slot, measured in PoB.

  python tools/owned_better.py <build.xml> [--loadout "<name>"] [--all]      --all: every owned piece that fits, also the worse ones

Every owned piece whose rolls are known (tools/owned.py) goes in each slot it fits, one at a time, with the rest of the build as it is. It counts as better when
nothing the build keeps breaks (resistances, attributes, Spirit, mana, rarity, chaos resistance) and damage, movement speed and effective life together,
weighed as in upgrades.py, gain CLEARLY or more. A resistance already under 75% and mana that already runs dry are not kept, so they may fall. `build_check.py` fails a loadout that leaves such a piece out. Changes nothing.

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
LEFT_OUT = re.compile(r"flask|charm|jewel|swap", re.I)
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

    def says(self) -> str:
        return (f"{self.item['name']}, {self.item['base']} ({owned.says(self.item)}) instead of {self.worn or 'nothing'} in {self.slot}: DPS {self.dps:+.0%}, effective life {self.life:+.0%}"
                + (f"; breaks {', '.join(self.breaks)}" if self.breaks else ""))


@lru_cache(None)
def keystone_names() -> frozenset[str]:
    return frozenset(n["name"] for n in tree_path.load_tree().values() if isinstance(n, dict) and n.get("isKeystone") and n.get("name"))


def keystones(item: dict | None) -> set[str]:
    """The keystones a worn item gives, such as Giant's Blood on Treefingers: PoB doesn't always notice what the build can't do without them."""
    return {COLOUR.sub("", line).strip() for line in (item or {}).get("lines") or []} & keystone_names()


def find(pob: Pob, info: dict, view: dict, everything: bool = False) -> list[Better]:
    """The open loadout's slots with an owned piece that clearly beats what is worn, the best first; one piece a slot unless everything is asked for."""
    was, level = info["base"], info["context"]["level"]
    if was["dps"] <= 0:
        return []
    need = {"chaos": was["chaos_res"] if was["chaos_res"] < 50 else 50, "rarity": min(was["rarity"], 100), "recovery": 0.0}
    items = {i["slot"]: i for i in view["items"]}
    worn = {i["name"].split(",")[0].lower() for i in items.values()}
    dry = upgrades.mana_fix.mana_net(was) < 0       # what the loadout doesn't keep itself is no loss: effective life counts the resistances
    out = []
    for x in owned.everything():
        if "pob" not in x or x["rarity"] not in ("rare", "unique") or x["name"].lower() in worn:
            continue
        lv = NEEDS_LEVEL.search(pob.read_item(x["pob"])["raw"])
        if lv and int(lv[1]) > level:
            continue
        two = upgrades.class_of(x["base"]) in skill_test.TWO_HANDS
        for slot in owned.slots(x["base"], x["item_class"]):
            if LEFT_OUT.search(slot) or slot not in items and slot.startswith("Weapon") or slot == "Weapon 1" and two and "Weapon 2" in items:
                continue
            if slot == "Weapon 2" and items.get("Weapon 1", {}).get("type") in skill_test.TWO_HANDS and items["Weapon 2"]["type"] != upgrades.class_of(x["base"]).rstrip("s"):
                continue
            m = pob.swap(items=[{"slot": slot, "raw": x["pob"]}])
            gain = upgrades.worth(m, was)
            lost = [b for b in upgrades.broken(m, was, need) if not (any(b.startswith(n + " resistance") and was[k] < 75 for n, k in upgrades.RES) or b.startswith("mana") and dry)]
            lost += sorted(keystones(items.get(slot)) - {line.strip() for line in x["pob"].splitlines()})
            out.append(Better(slot, x, items[slot]["name"] if slot in items else "", gain, m["dps"] / was["dps"] - 1, m["ehp"] / was["ehp"] - 1 if was["ehp"] else 0.0,
                              lost))
    out.sort(key=lambda b: -b.gain)
    if everything:
        return out
    best: dict[str, Better] = {}
    for b in out:
        if b.gain >= CLEARLY and not b.breaks and not any(b.item["id"] == y.item["id"] for y in best.values()):
            best.setdefault(b.slot, b)
    return list(best.values())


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
