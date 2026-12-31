"""The weight of every ordinary modifier in every pool: which site gives it, what the patch notes changed since, and what is only assumed.

tools/db.py asks this once, while it builds the game database, and keeps the answer in craft_weight; everything else reads that table (tools/mods.py).
It also holds shape(), the words by which a modifier line is recognised whatever its numbers. Stdlib only.
"""
from __future__ import annotations

import csv
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import paths

COE = paths.raw("2026-12-22_craftofexile-weights.tsv")

# Harness pool -> Craft of Exile base, for the pools whose poe2db weights have holes.
COE_BASE = {
    "amulets": "Amulet", "rings": "Ring", "belts": "Belt", "quivers": "Quiver", "foci": "Focus",
    "bows": "Bow", "crossbows-plain": "Crossbow", "crossbows-cannon": "Crossbow", "spears": "Spear",
    "quarterstaves": "Warstaff", "talismans": "Talisman", "sceptres": "Sceptre",
    "one-hand-maces": "One Hand Mace", "two-hand-maces": "Two Hand Mace",
    "one-hand-swords": "One Hand Sword", "two-hand-swords": "Two Hand Sword",
    "one-hand-axes": "One Hand Axe", "two-hand-axes": "Two Hand Axe", "claws": "Claw",
    "daggers-plain": "Dagger", "flails": "Flail", "bucklers": "Shield (DEX)",
    "tower-shields-plain": "Shield (STR)", "tower-shields-str-str-shield": "Shield (STR)",
    "targes": "Shield (STR/DEX)", "crest-shields": "Shield (STR/INT)", "charms": "Charm",
    "life-flasks": "Life Flask", "mana-flasks": "Mana Flask",
    "jewels-ruby": "Ruby", "jewels-emerald": "Emerald", "jewels-sapphire": "Sapphire",
    "staves-plain": "Staff", "wands-plain": "Wand",
}
for _el, _coe in {"fire": "Fire", "cold": "Ice", "lightning": "Lightning", "physical": "Physical", "chaos": "Chaos"}.items():
    COE_BASE[f"staves-{_el}"] = f"{_coe} Staff"
    COE_BASE[f"wands-{_el}"] = f"{_coe} Wand"
for _slot, _coe in {"body-armours": "Body Armour", "boots": "Boots", "gloves": "Gloves", "helmets": "Helmet"}.items():
    for _a in ("str", "dex", "int", "str-dex", "str-int", "dex-int"):
        COE_BASE[f"{_slot}-{_a}"] = f"{_coe} ({_a.upper().replace('-', '/')})"

# Patch notes that say how much more often a modifier appears, while the sites still show the older weight:
# (pool, family) -> (the older weight, times). A site's own new weight wins. From the 1.0.1 notes (R-0665).
PATCHED = {("rings", f): (500, 1.5) for f in ("FireDamagePercentage", "ColdDamagePercentage", "LightningDamagePercentage", "IncreasedChaosDamage")}
PATCHED |= {("rings", "IncreasedCastSpeed"): (1000, 1.25), ("amulets", "IncreasedCastSpeed"): (800, 1.25),
            ("rings", "LifeRegeneration"): (1000, 0.8), ("amulets", "LifeRegeneration"): (1000, 0.8)}

NEW = {"MinionGainPuppetMasterOnCommand"}   # families the 1.0.1 notes added to the sceptres (R-0665); without a weight the whole side has no odds


@lru_cache(None)
def shape(text: str) -> str:
    """Mod text with every number or range turned into #, for matching the two sources."""
    text = re.sub(r"\(-?[\d.]+--?[\d.]+\)|\d+(?:\.\d+)?", "#", text)
    parts = re.split(r"\s*(?:/|,|\n)\s*", text.lower())
    return "|".join(sorted(re.sub(r"[^a-z#%]+", " ", p).replace("+", "").strip() for p in parts))


def coe_weights() -> tuple[dict, dict]:
    """{base: {(side, shape, item level): weight}} and {base: "ok" | "equal" | "placeholder"}."""
    return read_coe(COE)


@lru_cache(2)
def read_coe(path: Path) -> tuple[dict, dict]:
    table, seen = defaultdict(dict), defaultdict(set)
    if not path.exists():  # a fresh copy doesn't have this capture: those weights are unknown
        return {}, {}
    with path.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["group"] != "Base" or r["affix"] not in ("prefix", "suffix"):
                continue
            w = float(r["weight"])
            table[r["base"]][(r["affix"], shape(r["mod"]), int(r["ilvl"]))] = w
            if w:
                seen[r["base"]].add(w)
    kind = {b: "placeholder" if v == {1.0} else "equal" if len(v) == 1 else "ok" for b, v in seen.items()}
    return dict(table), kind


def weigh(pool: str, rows: list[dict]) -> dict[str, tuple[float | None, str]]:
    """{modifier id: (weight or None, where it comes from)} for the ordinary modifiers of a pool, given their rows."""
    table, kind = coe_weights()
    base, out = COE_BASE.get(pool), {}
    rows = [m for m in rows if pool in m["pools"] and ordinary(m)]
    for m in rows:
        weight, said = m["weight_in_pool"].get(pool), "poe2db"
        if weight is None:
            weight, said = table.get(base, {}).get((m["generation_type"], shape(m["text"]), m["ilvl"])) if base else None, "unknown"
            if weight is not None:
                weight, said = (None, said) if kind.get(base) == "placeholder" else (weight, "coe (equal)" if kind[base] == "equal" else "coe")
        old, times = PATCHED.get((pool, m["family"]), (None, 1))
        if times != 1 and weight == old:
            weight, said = old * times, said + " x notes"
        out[m["id"]] = weight, said
    for m in rows:
        if out[m["id"]][0] is None and m["family"] in NEW:
            known = sorted(w for o in rows if (w := out[o["id"]][0]) and o["generation_type"] == m["generation_type"] and o["family"] not in NEW)
            if known:
                out[m["id"]] = known[len(known) // 2], "assumed"
    return out


def ordinary(m: dict) -> bool:
    """A prefix or suffix that currency rolls, not one from a bone or a corruption."""
    return m["generation_type"] in ("prefix", "suffix") and m["domain"] not in ("desecrated", "conquerors")
