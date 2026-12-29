#!/usr/bin/env python3
"""Read item bases, modifiers, essences and socketables from the pinned Path of Building checkout.

Usage:
  python tools/pob_items_capture.py <out.jsonl>
  python tools/pob_items_capture.py --base-damage    adds the fire, cold, lightning and chaos damage bases have to the item bases already in this copy

Writes the same row kinds as tools/repoe_items_capture.py, so tools/item_catalogue_build.py can build data/item-bases and
data/item-mods from Path of Building alone. What Path of Building does not hold is absent, never guessed: real spawn
weights (it only says whether a mod can roll), waystones, tablets, relics and their mods, and mod stat ids.
Run tools/pob_sync.py first. Stdlib only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lua_table  # noqa: E402
import pob_sync  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
POB = pob_sync.folder()
LOCK = ROOT / "vendor" / "pob-poe2.lock"

CLASSES = {  # Path of Building type -> (client class id, plural name)
    "Amulet": ("Amulet", "Amulets"), "Belt": ("Belt", "Belts"), "Body Armour": ("Body Armour", "Body Armours"),
    "Boots": ("Boots", "Boots"), "Bow": ("Bow", "Bows"), "Charm": ("UtilityFlask", "Charms"), "Claw": ("Claw", "Claws"),
    "Crossbow": ("Crossbow", "Crossbows"), "Dagger": ("Dagger", "Daggers"), "Fishing Rod": ("FishingRod", "Fishing Rods"),
    "Flail": ("Flail", "Flails"), "Focus": ("Focus", "Foci"), "Gloves": ("Gloves", "Gloves"), "Helmet": ("Helmet", "Helmets"),
    "Jewel": ("Jewel", "Jewels"), "One Hand Axe": ("One Hand Axe", "One Hand Axes"),
    "One Hand Mace": ("One Hand Mace", "One Hand Maces"), "One Hand Sword": ("One Hand Sword", "One Hand Swords"),
    "Quiver": ("Quiver", "Quivers"), "Ring": ("Ring", "Rings"), "Sceptre": ("Sceptre", "Sceptres"), "Spear": ("Spear", "Spears"),
    "Staff": ("Staff", "Staves"), "Talisman": ("Talisman", "Talismans"), "Trap": ("TrapTool", "Traps"),
    "Two Hand Axe": ("Two Hand Axe", "Two Hand Axes"), "Two Hand Mace": ("Two Hand Mace", "Two Hand Maces"),
    "Two Hand Sword": ("Two Hand Sword", "Two Hand Swords"), "Wand": ("Wand", "Wands"),
    # types of their own since Path of Building 0.28.0; before that a Shield told apart by its tags and a Staff by its subType
    "Buckler": ("Buckler", "Bucklers"), "Targe": ("Targe", "Targes"), "Crest Shield": ("CrestShield", "Crest Shields"),
    "Tower Shield": ("TowerShield", "Tower Shields"), "Quarterstaff": ("Warstaff", "Quarterstaves"),
}
SHIELDS = {"buckler": ("Buckler", "Bucklers"), "targe": ("Targe", "Targes"), "crest": ("CrestShield", "Crest Shields")}
SPECIAL = {"Warstaff": ("Warstaff", "Quarterstaves"), "Life": ("LifeFlask", "Life Flasks"), "Mana": ("ManaFlask", "Mana Flasks")}
MOD_FILES = {  # file -> client domain
    "ModItem": "item", "ModCorrupted": "item", "ModFlask": "flask", "ModCharm": "flask", "ModJewel": "misc",
    "ModVeiled": "desecrated", "ModBloodmarked": "conquerors",
}
GENERATION = {"Prefix": "prefix", "Suffix": "suffix", "Corrupted": "corrupted", "SpecialCorrupted": "unique"}


def text_lines(row: dict) -> str:
    return "\n".join(row[k] for k in sorted(k for k in row if isinstance(k, int)) if isinstance(row[k], str))


def seq(t) -> list:
    return [t[k] for k in sorted(k for k in t if isinstance(k, int))] if isinstance(t, dict) else []


def read(name: str) -> dict:
    return lua_table.loads((POB / "src" / "Data" / f"{name}.lua").read_text(encoding="utf-8"))


def item_bases(text: str) -> dict:
    """`itemBases["id"] = { ... }` statements as one table."""
    rows = re.findall(r'^itemBases\["([^"]+)"\] = (\{.*?^\})', text, re.S | re.M)
    if len(rows) != len(re.findall(r"^itemBases\[", text, re.M)):
        raise SystemExit("Path of Building's base files changed shape: tools/pob_items_capture.py needs an update")
    return {k: lua_table.loads(v) for k, v in rows}


def class_of(b: dict) -> tuple[str, str] | None:
    if b["type"] == "Shield":
        return next((v for t, v in SHIELDS.items() if t in b["tags"]), ("TowerShield", "Tower Shields"))
    return SPECIAL.get(b.get("subType", "")) or CLASSES.get(b["type"])


def own_damage(w: dict) -> dict:
    """What a base with fire, cold, lightning or chaos damage of its own shows of each kind; empty for the others. The client's physical_damage_min and
    _max can hold it all (Temple Spear 34-135), so its physical part stands here too (17-67)."""
    kinds = [k for k in ("Fire", "Cold", "Lightning", "Chaos") if w.get(f"{k}Max")]
    return {f"{'own_physical' if k == 'Physical' else k.lower() + '_damage'}_{end.lower()}": w.get(k + end, 0) for k in ("Physical", *kinds) for end in ("Min", "Max")} if kinds else {}


def add_own_damage(bases: list[dict]) -> int:
    """Puts own_damage() into the properties of these bases, by their client ids. How many got some."""
    found = {}
    for path in sorted((POB / "src" / "Data" / "Bases").glob("*.lua")):
        found |= {i: d for i, b in item_bases(path.read_text(encoding="utf-8")).items() if (d := own_damage(b.get("weapon") or {}))}
    for b in bases:
        b["properties"] = {**(b.get("properties") or {}), **found.get(b["id"], {})}
    return sum(b["id"] in found for b in bases)


def add_to_table() -> str:
    import datasets
    file = datasets.DATA / "item-bases" / "bases.jsonl"
    rows_ = [json.loads(x) for x in file.read_text(encoding="utf-8").splitlines()]
    n = add_own_damage(rows_)
    file.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows_), encoding="utf-8", newline="\n")
    datasets.stamp("item-bases")
    return f"{n} of {len(rows_)} bases have fire, cold, lightning or chaos damage of their own"


def properties(b: dict) -> dict:
    out = {}
    w, a, f = b.get("weapon"), b.get("armour"), b.get("flask") or b.get("charm")
    if w and "PhysicalMin" in w:
        out = {"physical_damage_min": w["PhysicalMin"], "physical_damage_max": w["PhysicalMax"], "range": w["Range"],
               "critical_strike_chance": round(w["CritChanceBase"] * 100), "attack_time": round(1000 / w["AttackRateBase"]), **own_damage(w)}
    if a:
        for key, name in (("Armour", "armour"), ("Evasion", "evasion"), ("EnergyShield", "energy_shield"), ("Ward", "ward")):
            if a.get(key):
                out[name] = {"min": a[key], "max": a[key]}
        if a.get("BlockChance"):
            out["block"] = a["BlockChance"]
        if a.get("MovementPenalty"):
            out["movement_speed"] = -round(a["MovementPenalty"] * 10000)
    if f:
        out = {"charges_max": f.get("chargesMax"), "charges_per_use": f.get("chargesUsed"),
               "duration": round(f["duration"] * 10) if f.get("duration") else None,
               "life_per_use": f.get("life"), "mana_per_use": f.get("mana")}
        out = {k: v for k, v in out.items() if v is not None}
    return out


def fits(target: str, b: dict) -> bool:
    """Is this base what a rune calls "boots", "weapon", "caster" or "body armour"?"""
    if target == "caster":
        return b["type"] in ("Wand", "Staff") and b.get("subType") != "Warstaff"
    if target == "weapon":
        return bool(b.get("weapon")) and not fits("caster", b)
    if target == "shield":
        return b["type"] in ("Shield", "Buckler", "Targe", "Crest Shield", "Tower Shield")
    return target == b["type"].lower()


def special_lists(pob_bases: dict, mods: dict) -> list[dict]:
    """Modifiers a base only rolls with something extra: a rune that unlocks them, the Genesis Tree, or a liquid emotion."""
    bases_of: dict[str, set] = {}
    for targets in read("ModRunes").values():
        for target, t in targets.items():
            unlocks = re.search(r"Can roll (\w+) modifiers", text_lines(t if "type" in t else next(iter(t.values()))))
            if unlocks:
                bases_of.setdefault(unlocks[1].lower(), set()).update(i for i, b in pob_bases.items() if fits(target, b))
    for key, tag in (("breach_caster", "genesis_tree_caster"), ("breach_minion", "genesis_tree_minion")):
        bases_of[key] = {i for i, b in pob_bases.items() if tag in b["tags"]}
    out = []
    for key, ids in bases_of.items():
        tag = {"breach_caster": "genesis_tree_caster", "breach_minion": "genesis_tree_minion"}.get(key, key)
        found = [mid for mid, m in mods.items() if any(s["tag"] == tag and s["weight"] for s in m["spawn_weights"])]
        out.append({"kind": "special", "list": key, "mods": found, "bases": sorted(ids)})
    for slot in ("Ring", "Amulet", "Belt"):
        found = [mid for mid, m in mods.items() if mid.startswith(f"GenesisTree{slot}") and m["domain"] == "item"]
        out.append({"kind": "special", "list": "breach_otherworldly", "mods": found, "bases": [i for i, b in pob_bases.items() if b["type"] == slot]})
    liquid: dict[str, set] = {}
    for e in read("LiquidEmotions").values():
        for jewel, sides in e["mods"].items():
            liquid.setdefault(f"Time-Lost {jewel}" if e["radiusJewel"] else jewel, set()).update(sides.values())
    for jewel, ids in liquid.items():
        out.append({"kind": "special", "list": "liquid", "mods": sorted(ids & mods.keys()),
                    "bases": [i for i, b in pob_bases.items() if b["name"] == jewel]})
    return [r for r in out if r["mods"] and r["bases"]]


def rows() -> list[dict]:
    """All rows. The genesis_tree tags on bases are Path of Building's own, for mods only that crafting tree gives: left out."""
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    out = [{"kind": "_meta", "game_version": lock["game_version"], "client_version": f"Path of Building {lock['pob_version']}",
            "sources": [{"name": "pob-poe2", "repo": lock["repo"], "commit": lock["commit"]}]}]
    classes, bases, mods, pob_bases = {}, [], {}, {}
    for path in sorted((POB / "src" / "Data" / "Bases").glob("*.lua")):
        for bid, b in item_bases(path.read_text(encoding="utf-8")).items():
            cls = class_of(b) if b.get("type") and b.get("tags") else None
            if not cls:
                continue  # coins, limbs and placeholders: no class the tools use
            classes[cls[0]] = cls[1]
            pob_bases[bid] = b
            implicits = []
            for line in (b.get("implicit") or "").split("\n"):
                if line:
                    mid = f"implicit/{line}"
                    implicits.append(mid)
                    mods[mid] = {"kind": "mod", "id": mid, "domain": "implicit", "generation_type": "implicit", "groups": [],
                                 "implicit_tags": [], "name": "", "required_level": 0, "spawn_weights": [], "stats": [], "text": line, "type": ""}
            req = b.get("req") or {}
            need = {k: v for k, v in (("level", req.get("level", 1)), ("strength", req.get("str", 0)),
                                      ("dexterity", req.get("dex", 0)), ("intelligence", req.get("int", 0)))}
            bases.append({"kind": "base", "id": bid, "name": b["name"], "item_class": cls[0], "drop_level": req.get("level", 1),
                          "domain": {"Flask": "flask", "Charm": "flask", "Jewel": "misc"}.get(b["type"], "item"),
                          "release_state": "unique_only" if "demigods" in b["tags"] else "released",
                          "requirements": need, "properties": properties(b), "implicits": implicits,
                          "tags": sorted((t for t in b["tags"] if not t.startswith("genesis_tree")), key=lambda t: (t == "default", t)), "inventory_width": None, "inventory_height": None})
    exclusive = read("ModItemExclusive")
    upgrades = {mid: {**m, "type": "SpecialCorrupted"} for mid, m in exclusive.items() if "upgraded_corruption_mod" in seq(m.get("modTags"))}
    for name, domain in MOD_FILES.items():
        for mid, m in (read(name) | (upgrades if name == "ModCorrupted" else {})).items():
            gen = GENERATION.get(m.get("type", ""))
            if not gen:
                continue
            tags = seq(m.get("modTags"))
            if gen == "unique" and "upgraded_corruption_mod" not in tags:
                tags = tags + ["upgraded_corruption_mod"]
            jewel = any("jewel" in t for t in seq(m.get("weightKey"))) and name == "ModCorrupted"
            mods[mid] = {"kind": "mod", "id": mid, "domain": "misc" if jewel else domain, "generation_type": gen,
                         "groups": [m["group"]], "type": m["group"], "implicit_tags": tags, "name": m.get("affix", ""),
                         "required_level": m.get("level", 0), "stats": [], "text": text_lines(m),
                         "spawn_weights": [{"tag": t, "weight": w} for t, w in zip(seq(m.get("weightKey")), seq(m.get("weightVal")))]}
    essences = []
    for eid, e in read("Essence").items():
        for target, mid in e["mods"].items():
            known = mods.get(mid) or exclusive.get(mid)
            essences.append({"kind": "essence", "essence": e["name"], "essence_base_id": eid, "tier": e.get("tierLevel"),
                             "target_category": target, "target_text": target,
                             "target_classes": [{"Quarterstaff": "Warstaff"}.get(target, target)], "mod": mid,
                             "text": "" if mid in mods else (text_lines(known) if known else ""), "outcome_mods": []})
    augments = []
    for name, targets in read("ModRunes").items():
        first = next(iter(targets.values()))
        first = first if "type" in first else next(iter(first.values()))
        cats = {}
        for target, t in targets.items():
            t = t if "type" in t else next(iter(t.values()))
            cats[target.title()] = {"stat_text": [text_lines(t)], "target": [target.title()], "bonded_stat_text": []}
        augments.append({"kind": "augment", "id": name, "name": name, "categories": cats, "limit": str(first.get("limit") or ""),
                         "required_level": first.get("levelReq", 0), "type_name": first["type"]})
        bases.append({"kind": "base", "id": f"Augment/{name}", "name": name, "item_class": "SoulCore", "drop_level": first.get("levelReq", 0),
                      "domain": "undefined", "release_state": "released", "requirements": {}, "properties": {}, "implicits": [],
                      "tags": ["default"], "inventory_width": 1, "inventory_height": 1})
    classes["SoulCore"] = "Augment"
    out += [{"kind": "item_class", "id": k, "name": v} for k, v in sorted(classes.items())]
    return out + bases + list(mods.values()) + essences + augments + special_lists(pob_bases, mods)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    if not (POB / "src" / "Data").exists():
        sys.exit(f"{POB} missing: run python tools/pob_sync.py")
    if sys.argv[1] == "--base-damage":
        print(add_to_table())
        return 0
    data = rows()
    Path(sys.argv[1]).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in data), encoding="utf-8")
    counts: dict[str, int] = {}
    for r in data:
        counts[r["kind"]] = counts.get(r["kind"], 0) + 1
    print(json.dumps(counts))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
