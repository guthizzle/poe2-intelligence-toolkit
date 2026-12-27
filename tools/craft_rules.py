#!/usr/bin/env python3
"""Could a craft be made, and who would wear it? The craft lists, the craft planner and check.py ask here.

  python tools/craft_rules.py                                   every craft in projects/profit-crafting, with what is wrong with it
  python tools/craft_rules.py "Sacred Focus" --ilvl 80 --use "Scarlet Hide" [--want "+1 to Level of all Spell Skills"]
        one idea: may these materials be used on this base at this item level, and can it roll these mods?
  python tools/craft_rules.py "Dreaming Quarterstaff" --clears [--locked "increased Attack Speed"] [--as-of 2026-12-27T06:00Z]
        which Perfect essences and alloys can clear a missed bone reveal on this base, cheapest first, prefix and suffix apart
  python tools/craft_rules.py "Guardian Bow" --lords [--locked "..."]
        what each lord omen (Sovereign, Liege, Blackblooded) offers on this base, and which modifiers are always among the three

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
LORDS = {"Omen of the Sovereign": "ulaman", "Omen of the Liege": "amanamu", "Omen of the Blackblooded": "kurgal"}
CORRUPTED = {"Essence of Delirium", "Essence of Horror", "Essence of Hysteria", "Essence of Insanity"}  # they also work on a rare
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


def adds(name: str, pool: str) -> list[str]:
    """What an essence or alloy really puts on this pool: the name alone misleads (Perfect Essence of Haste gives no attack speed)."""
    page = (ROOT / f"data/item-mods/pools/{pool}.md").read_text(encoding="utf-8")
    part = re.search(r"^## essence.*?(?=^## |\Z)", page, re.M | re.S)
    rows = re.findall(r"^\| ([^|]+?) \| \d+ \| `[^`]+` \| (.+?) \|$", part[0] if part else "", re.M)
    return [text for found, text in rows if found.lower() == name.lower()]


def groups_of(base: dict, texts: list[str]) -> list[tuple[str, set[str]]]:
    """(text, mod groups) of the mods an item already has: nothing else of those groups can join them."""
    held = [(t, set(m["groups"])) for t in texts for source in ("item", "desecrated", "conquerors") for m in pool_mods(base["mod_pool"], source)
            if t.lower() in m["text"].lower()]
    for t in texts:
        if t not in {x for x, _ in held}:
            raise ValueError(f"a {base['name']} can't roll {t!r}")
    return held


def lords(base: dict, locked: list[str], ilvl: int) -> list[dict]:
    """The modifiers each lord omen can offer on this base, side by side. With three or fewer, the reveal shows them all."""
    held = [groups for _, groups in groups_of(base, locked)]
    out = []
    for omen, lord in LORDS.items():
        for side in ("prefix", "suffix"):
            mine = [m["text"].replace("\n", " / ") for m in pool_mods(base["mod_pool"], "desecrated")
                    if m["generation_type"] == side and f"{lord}_mod" in m["mod_tags"] + m["spawn_tags"] and m["ilvl"] <= ilvl
                    and not any(groups & set(m["groups"]) for groups in held)]
            if mine:
                out.append({"omen": omen, "side": side, "mods": mine})
    return sorted(out, key=lambda r: len(r["mods"]))


def print_lords(base: dict, locked: list[str], ilvl: int) -> None:
    if base["item_class"] in ARMOUR:
        print(f"lord omens don't work with ribs, so not on a {base['name']} [crafting/omens]")
        return
    for r in lords(base, locked, ilvl):
        n = len(r["mods"])
        says = "always offered" if n <= 3 else f"each offered {3 / n:.0%} of the time, {1 - (1 - 3 / n) ** 2:.0%} with Abyssal Echoes"
        print(f"{r['omen']}, {r['side']}, {says}:")
        print("\n".join(f"  {t}" for t in r["mods"]))
    print("Likely, not certain: all three options come from the named lord, and each of its modifiers is taken as equally common "
          "(no weights are published) [crafting/omens]")


def clears(base: dict, locked: list[str]) -> list[dict]:
    """What can replace a revealed bone modifier on this base: the side it works on, and which locked mod keeps it off the item.

    It has to put an ordinary crafted modifier on that side of a rare, so not Essence of the Abyss (it can't replace a desecrated
    modifier), not Essence of the Breach (its modifier can't be replaced again) and no Lesser, plain or Greater essence."""
    pool, held = base["mod_pool"], groups_of(base, locked)
    page = (ROOT / f"data/item-mods/pools/{pool}.md").read_text(encoding="utf-8")
    part = re.search(r"^## essence.*?(?=^## |\Z)", page, re.M | re.S)
    table = {m["id"]: m for m in db.rows(modlib.MODS)}
    out = {}
    for name, mod, text in re.findall(r"^\| ([^|]+?) \| \d+ \| `([^`]+)` \| (.+?) \|$", part[0] if part else "", re.M):
        alloy = name.endswith(" Alloy")
        if not (alloy or name.startswith("Perfect ") or name in CORRUPTED) or mod not in table:
            continue
        m = table[mod]
        by = next((t for t, groups in held if groups & set(m["groups"])), "")
        row = out.setdefault((name, m["generation_type"]), {"name": name, "key": f"{'verisium' if alloy else 'essences'}/{name}",
                                                            "side": m["generation_type"], "text": text, "blocked": by})
        row["blocked"] = row["blocked"] and by  # an essence with several results is only kept off when all of them are
    return list(out.values())


def print_clears(base: dict, locked: list[str], as_of: str | None) -> None:
    import prices
    book = prices.Book(prices.when(as_of) if as_of else None)

    def cost(row: dict) -> float | None:
        try:
            return book.price(row["key"])
        except KeyError:
            return None
    rows = [(cost(r), r) for r in clears(base, locked)]
    for side in ("prefix", "suffix"):
        print(f"{side}, on a {base['name']}:")
        mine = sorted((x for x in rows if x[1]["side"] == side), key=lambda x: (bool(x[1]["blocked"]), x[0] is None, x[0] or 0, x[1]["name"]))
        for price, r in mine:
            why = f"   can't be used: same group as the locked {r['blocked']!r}" if r["blocked"] else ""
            print(f"  {'no price' if price is None else f'{price:.4f} div':>12}  {r['name']}: {r['text']}{why}")
        if not mine:
            print("  none: use Omen of Light, or a sided Omen of Annulment when the others on that side are locked")
    print("Works only when that side is full and its other modifiers are locked. Then no omen is needed for the essence or alloy, and the "
          "next bone needs the Necromancy omen of that side [crafting/crafting-methods]")
    print(book.stamp())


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
    ap.add_argument("--clears", action="store_true", help="what can clear a missed bone reveal on this base")
    ap.add_argument("--locked", action="append", default=[], help="with --clears or --lords: the text, or part of it, of a mod that stays on the item")
    ap.add_argument("--lords", action="store_true", help="what each lord omen offers on this base")
    ap.add_argument("--as-of", help="with --clears: prices as saved at this UTC time")
    a = ap.parse_args()
    if a.clears or a.lords:
        if a.base not in bases() or not bases()[a.base]["mod_pool"]:
            ap.error(f"--clears and --lords need a base that rolls modifiers, not {a.base!r}")
        try:
            if a.clears:
                print_clears(bases()[a.base], a.locked, a.as_of)
            if a.lords:
                print_lords(bases()[a.base], a.locked, a.ilvl)
        except ValueError as e:
            ap.error(str(e))
        return 0
    if a.base:
        keys = {k.split("/")[1].lower(): k for k in MATERIALS} | {SECOND_CRAFTED.split("/")[1].lower(): SECOND_CRAFTED}
        for n in a.use:
            keys.setdefault(n.lower(), f"essences/{n}" if "essence" in n.lower() else f"verisium/{n}" if n.endswith(" Alloy") else n)
        for n in a.use:
            if a.base in bases() and bases()[a.base]["mod_pool"]:
                for text in adds(n, bases()[a.base]["mod_pool"]):
                    print(f"{n} adds: {text}")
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
