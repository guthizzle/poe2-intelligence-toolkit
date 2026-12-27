#!/usr/bin/env python3
"""Could a craft be made, and who would wear it? The craft lists, the craft planner and check.py ask here.

  python tools/craft_rules.py                                   every craft in projects/profit-crafting, with what is wrong with it
  python tools/craft_rules.py "Sacred Focus" --ilvl 80 --use "Scarlet Hide" [--want "+1 to Level of all Spell Skills"]
        one idea: may these materials be used on this base at this item level, and can it roll these mods?

What it checks: the base exists; each material works on that kind of item and at that item level; an essence or alloy has a
modifier for the base; each wanted mod is in the base's pool and its level is not above the item level; at most one crafted
modifier, or two with Astrid's Creativity; Essence of the Abyss isn't used on a desecrated modifier. Every craft must also say who wears the item ("worn"), or why nobody does
("not_worn"). It doesn't check odds (tools/mods.py) or prices. Limits: research/curated/crafting/desecration-and-forgemarks.md.
Stdlib only.
"""
from __future__ import annotations

import argparse
import functools
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import mods as modlib  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CRAFTS = ROOT / "projects/profit-crafting/crafts.json"
WEAPONS = ROOT / "projects/profit-crafting/weapon-crafts.json"

JEWELLERY = {"Amulet", "Ring"}
ARMOUR = {"Body Armour", "Boots", "Gloves", "Helmet", "Focus", "Buckler", "CrestShield", "Targe", "TowerShield"}
WEAPON = {"Bow", "Claw", "Crossbow", "Dagger", "Flail", "One Hand Axe", "One Hand Mace", "One Hand Sword", "Warstaff", "Sceptre",
          "Spear", "Staff", "Talisman", "Two Hand Axe", "Two Hand Mace", "Two Hand Sword", "Wand"}
BASIC = 64  # the basic Forgemarks and the Gnawed bones stop at this item level
FORGE = "forgemarks-and-bloodmarks/"
BONES = "abyssal-bones/"
# material: (kinds of item, highest item level). None is no known limit. [crafting/desecration-and-forgemarks]
MATERIALS = {
    **{FORGE + n: (WEAPON | {"Quiver"}, top) for n, top in (("Crimson Iron", BASIC), ("Sanguine Iron", None), ("Sovereign Iron", None), ("Sanguar Resin", 35))},
    **{FORGE + n: (ARMOUR | {"Belt"}, top) for n, top in (("Scarlet Hide", BASIC), ("Incurable Hide", None), ("Undying Hide", None), ("Sanguar Thread", 35))},
    **{FORGE + n: (JEWELLERY, top) for n, top in (("Vermilion Gold", BASIC), ("Auric Gold", None), ("Eternal Gold", None))},
    FORGE + "Raw Bloodstone": ({"Jewel"}, None), FORGE + "Bloodvial of Komaki": (WEAPON, None), FORGE + "Bloodvial of Eldra": (ARMOUR, None),
    FORGE + "Bloodvial of Rithva": (JEWELLERY, None), FORGE + "Bloodvial of Sevira": ({"Amulet", "Belt"}, None),
    **{f"{BONES}{size} {part}": (kinds, BASIC if size == "Gnawed" else None) for size in ("Gnawed", "Preserved", "Ancient")
       for part, kinds in (("Jawbone", WEAPON | {"Quiver"}), ("Rib", ARMOUR), ("Collarbone", JEWELLERY | {"Belt"}))},
    BONES + "Altered Collarbone": (JEWELLERY | {"Belt"}, None), BONES + "Preserved Cranium": ({"Jewel"}, None),
}
SECOND_CRAFTED = "runes/Astrid's Creativity"
ABYSS = "essences/Essence of the Abyss"
ABYSS_AND_BONE = ("Essence of the Abyss can't replace a desecrated modifier, so it can't clear a missed reveal: use an alloy or a Perfect essence "
                  "[crafting/desecration-and-forgemarks]. If it is only used before the first bone, say so (--abyss-first, or \"abyss_first\": true)")


@functools.cache
def bases() -> dict[str, dict]:
    return {b["name"]: b for b in db.rows(ROOT / "data/item-bases/bases.jsonl")}


@functools.cache
def essences(pool: str) -> frozenset[str]:
    """Essences and alloys that have a modifier for this pool."""
    page = (ROOT / f"data/item-mods/pools/{pool}.md").read_text(encoding="utf-8")
    part = re.search(r"^## essence.*?(?=^## |\Z)", page, re.M | re.S)
    return frozenset(x.strip() for x in re.findall(r"^\| ([^|]+?) \| \d", part[0], re.M)) if part else frozenset()


@functools.cache
def essences_known() -> bool:
    """Whether this copy has poe2db's essence lists. Path of Building alone names only some of the items an essence works on."""
    source = ROOT / "data/item-mods/_source.json"
    return source.exists() and "poe2db-modpools" in source.read_text(encoding="utf-8")


pool_mods = functools.cache(modlib.load)


def material(key: str, base: dict, ilvl: int) -> str:
    """Why this material can't be used on the base at this item level; blank when it can, or when nothing is known against it."""
    page, _, name = key.partition("/")
    if page == "essences" or page == "verisium" and name.endswith(" Alloy"):
        return "" if name in essences(base["mod_pool"]) or not essences_known() else f"{name} has no modifier for a {base['name']}"
    if key not in MATERIALS:
        return "" if page + "/" not in (FORGE, BONES) else f"{name} isn't in MATERIALS (tools/craft_rules.py), so its limits are unknown"
    kinds, top = MATERIALS[key]
    if base["item_class"] not in kinds:
        return f"{name} doesn't work on a {base['name']} ({base['item_class']})"
    return f"{name} stops at item level {top}, and this {base['name']} is {ilvl}" if top and ilvl > top else ""


def wanted(text: str, base: dict, ilvl: int) -> str:
    """Why the base can't roll this mod at this item level; blank when it can. Numbers must match, ranges as the data writes them."""
    hits = [m for source in ("item", "desecrated", "conquerors") for m in pool_mods(base["mod_pool"], source) if text.lower() in m["text"].lower()]
    if not hits:
        return f"a {base['name']} can't roll {text!r}"
    least = min(m["ilvl"] for m in hits)
    return f"{text!r} needs item level {least}, and this {base['name']} is {ilvl}" if least > ilvl else ""


def abyss_after_bone(materials: list[str], abyss_first: bool = False) -> bool:
    """Whether the craft may use Essence of the Abyss on what a bone made. Takes names or price keys."""
    names = {k.split("/")[-1] for k in materials}
    return not abyss_first and ABYSS.split("/")[1] in names and any(k.startswith(BONES) and k.split("/")[1] in names for k in MATERIALS)


def impossible(names: list[str], ilvl: int, materials: list[str], want: list[str], abyss_first: bool = False) -> list[str]:
    """Every reason why the craft can't be made on these bases."""
    out = [f"no base is called {n!r}" for n in names if n not in bases()]
    crafted = [k for k in dict.fromkeys(materials) if k.startswith("essences/") or k.endswith(" Alloy")]
    if len(crafted) > (2 if SECOND_CRAFTED in materials else 1):
        out.append(f"{len(crafted)} crafted modifiers ({', '.join(k.split('/')[1] for k in crafted)}), and an item holds one, or two with Astrid's Creativity")
    if abyss_after_bone(materials, abyss_first):
        out.append(ABYSS_AND_BONE)
    for base in (bases()[n] for n in names if n in bases()):
        if not base["mod_pool"]:
            out.append(f"{base['name']} has no modifier pool")
            continue
        out += [x for x in [*(material(k, base, ilvl) for k in dict.fromkeys(materials)), *(wanted(t, base, ilvl) for t in want)] if x]
    return list(dict.fromkeys(out))


def problems(craft: dict, materials: list[str]) -> list[str]:
    """What is wrong with one craft of the two files. materials: the price keys of what it uses."""
    worn, why = craft.get("worn"), craft.get("not_worn")
    if bool(worn) == bool(why):
        return ["say who wears the item (worn) or why nobody does (not_worn), one of the two"]
    if why:
        return []
    made = craft.get("made") or {}
    if not isinstance(made.get("ilvl"), int):
        return ["say the item level it is made at: made {ilvl, mods}"]
    return impossible(worn["bases"], made["ilvl"], materials, made.get("mods", []), craft.get("abyss_first", False))


def every() -> dict[str, list[str]]:
    """{craft id: what is wrong} for both files, without any price."""
    import weapon_craft
    out = {c["id"]: problems(c, [x["price"] for x in c["costs"]]) for c in json.loads(CRAFTS.read_text(encoding="utf-8"))["crafts"]}
    data = json.loads(WEAPONS.read_text(encoding="utf-8"))
    for cid, c in data["crafts"].items():
        out[cid] = problems(c, weapon_craft.materials(c, data["costs"]))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", nargs="?")
    ap.add_argument("--ilvl", type=int, default=82)
    ap.add_argument("--use", action="append", default=[], help="a material by name")
    ap.add_argument("--want", action="append", default=[], help="a mod's text as tools/mods.py prints it, or part of it")
    ap.add_argument("--abyss-first", action="store_true", help="Essence of the Abyss is only used before the first bone")
    a = ap.parse_args()
    if a.base:
        keys = {k.split("/")[1].lower(): k for k in MATERIALS} | {SECOND_CRAFTED.split("/")[1].lower(): SECOND_CRAFTED}
        for n in a.use:
            keys.setdefault(n.lower(), f"essences/{n}" if "essence" in n.lower() else f"verisium/{n}" if n.endswith(" Alloy") else n)
        bad = impossible([a.base], a.ilvl, [keys[n.lower()] for n in a.use], a.want, a.abyss_first)
        print("\n".join(f"REFUSED: {b}" for b in bad) or "nothing known against it")
        return bool(bad)
    found = every()
    for cid, bad in found.items():
        print(f"{'ok' if not bad else 'REFUSED':8} {cid}{': ' + '; '.join(bad) if bad else ''}")
    return any(found.values())


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
