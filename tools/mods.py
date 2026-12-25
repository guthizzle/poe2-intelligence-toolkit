#!/usr/bin/env python3
"""Look up the modifiers an item can roll, with tiers, weights, odds and where each weight came from.

  python tools/mods.py quarterstaves                      every rollable mod type, best tier first
  python tools/mods.py "Dreaming Quarterstaff" physical   only mods whose text contains "physical"
  python tools/mods.py amulets rarity --ilvl 75 --floor 44
  python tools/mods.py wands-fire --side suffix --source desecrated
  python tools/mods.py --pools ["text"]                   pool names, with where their weights come from

The first argument is a base type or a pool name (data/item-mods/pools/). "odds" is the chance that
one random roll on an empty prefix or suffix slot is that tier, after --ilvl (item level) and --floor
(the orb's minimum modifier level: Greater Transmute/Augment 44, Perfect 70, Greater
Regal/Exalt/Chaos 35, Perfect 50) have removed tiers. A mod whose group is already on the item
can't roll: name it with --has to leave it out of the odds.

Weight sources:
  poe2db       data/item-mods weight (R-0650)
  coe          Craft of Exile (R-0374), used only where poe2db has none
  coe (equal)  Craft of Exile gives every mod of the pool the same weight: treat odds as an estimate
  ... x notes  that weight times what the patch notes published, until the site shows a new one (PATCHED)
  assumed      new in the patch and not weighted by either site: the middle weight of its side (NEW). A guess
  unknown      neither site has it (Craft of Exile's placeholder 1 counts as unknown); no odds shown
Desecrated, corrupted and essence mods have no published weights.
Stdlib only.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import paths  # noqa: E402
import toolkit  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MODS = ROOT / "data/item-mods/mods.jsonl"
NAMES = ROOT / "data/item-bases/names.md"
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


SOURCES = ["item", "desecrated", "conquerors", "corrupted"]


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


def load(pool: str, source: str = "item") -> list[dict]:
    """Every mod of the pool from one source, each with weight (or None) and weight_source."""
    table, kind = coe_weights()
    base = COE_BASE.get(pool)
    out = []
    for m in db.rows(MODS, part=("pool_modifier", "pool", pool)):
        if pool not in m["pools"]:
            continue
        side = m["generation_type"]
        if source == "corrupted":
            if side != "corrupted":
                continue
        elif side not in ("prefix", "suffix") or (m["domain"] in ("desecrated", "conquerors")) != (source != "item") \
                or (source != "item" and m["domain"] != source):
            continue
        m["weight"], m["weight_source"] = m["weight_in_pool"].get(pool), "poe2db"
        if m["weight"] is None:
            w = table.get(base, {}).get((side, shape(m["text"]), m["ilvl"])) if base and source == "item" else None
            if w is None or kind.get(base) == "placeholder":
                m["weight_source"] = "unknown"
            else:
                m["weight"], m["weight_source"] = w, "coe (equal)" if kind[base] == "equal" else "coe"
        old, times = PATCHED.get((pool, m["family"]), (None, 1))
        if source == "item" and times != 1 and m["weight"] == old:
            m["weight"], m["weight_source"] = old * times, m["weight_source"] + " x notes"
        m["tier"] = m["tier_in_pool"].get(pool, 1)
        out.append(m)
    for m in out:
        if m["weight"] is None and m["family"] in NEW and source == "item":
            known = sorted(o["weight"] for o in out if o["weight"] and o["generation_type"] == m["generation_type"] and o["family"] not in NEW)
            if known:
                m["weight"], m["weight_source"] = known[len(known) // 2], "assumed"
    return out


def odds(mods: list[dict], ilvl: int, floor: int, has: list[str]) -> dict[str, float]:
    """Chance per roll of each mod id on its own side; {} for a side with an unknown weight."""
    live = [m for m in mods if m["ilvl"] <= ilvl]
    top = defaultdict(int)
    for m in live:
        top[m["family"], m["generation_type"]] = max(top[m["family"], m["generation_type"]], m["ilvl"])
    taken = {g for m in mods for g in m["groups"] if any(h.lower() in m["text"].lower() for h in has)}
    out = {}
    for side in ("prefix", "suffix"):
        # The floor never removes a mod's best available tier.
        pool = [m for m in live if m["generation_type"] == side and not taken & set(m["groups"])
                and (m["ilvl"] >= floor or m["ilvl"] == top[m["family"], side])]
        if any(m["weight"] is None for m in pool):
            continue
        total = sum(m["weight"] for m in pool)
        out.update({m["id"]: m["weight"] / total for m in pool if total})
    return out


def find_pool(name: str) -> str:
    pools = {p.stem for p in (ROOT / "data/item-mods/pools").glob("*.md")} - {"INDEX"}
    key = name.lower().replace(" ", "-")
    if key in pools:
        return key
    for line in NAMES.read_text(encoding="utf-8").splitlines():
        if re.search(rf"\b{re.escape(name)}\b", line, re.I):
            hit = re.search(r"pools/([a-z0-9-]+)\.md", line)
            if hit:
                return hit[1]
    near = sorted(p for p in pools if any(w[:5] in p for w in key.split("-")))
    sys.exit(f"no base or pool {name!r}." + (f" Close pools: {', '.join(near)}" if near else " See --pools."))


def nothing(base: str, pool: str, mods: list[dict], a: argparse.Namespace) -> list[str]:
    """What to say when no row is left: which filter hid the matches, and which other sources have some."""
    def named(rows: list[dict]) -> list[dict]:
        return [m for m in rows if a.text.lower() in m["text"].lower() and (not a.side or m["generation_type"] in (a.side, "corrupted"))]
    out = [f"no {a.source} mod matches"]
    hidden = named(mods)
    if hidden and min(m["ilvl"] for m in hidden) > a.ilvl:
        out.append(f"  {len(hidden)} need a higher item level: --ilvl {min(m['ilvl'] for m in hidden)} shows the first")
    elif hidden:
        out.append(f"  {len(hidden)} are left out by --floor or --has")
    for source in SOURCES:
        found = named(load(pool, source)) if source != a.source else []
        if found:
            text = f' "{a.text}"' if a.text else ""
            out.append(f'  {len(found)} {source}: python tools/mods.py "{base}"{text} --source {source}')
    return [*out, toolkit.DECIDE]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", nargs="?", help="base type or pool name")
    ap.add_argument("text", nargs="?", default="", help="only mods whose text contains this")
    ap.add_argument("--ilvl", type=int, default=82, help="item level (default 82)")
    ap.add_argument("--floor", type=int, default=0, help="the orb's minimum modifier level")
    ap.add_argument("--has", action="append", default=[], help="text of a mod already on the item (repeatable)")
    ap.add_argument("--side", choices=["prefix", "suffix"])
    ap.add_argument("--source", default="item", choices=SOURCES)
    ap.add_argument("--pools", action="store_true", help="list pools and their weight sources")
    a = ap.parse_args()

    if a.pools:
        _, kind = coe_weights()
        for p in sorted(x.stem for x in (ROOT / "data/item-mods/pools").glob("*.md") if x.stem != "INDEX"):
            if (a.base or "") in p:
                count = defaultdict(int)
                for m in load(p):
                    count[m["weight_source"]] += 1
                print(f"{p:34}" + ", ".join(f"{v} {k}" for k, v in sorted(count.items(), key=lambda x: -x[1])))
        return
    if not a.base:
        ap.error("name a base or pool, or use --pools")

    pool = find_pool(a.base)
    mods = load(pool, a.source)
    chance = odds(mods, a.ilvl, a.floor, a.has) if a.source == "item" else {}
    counted = {m["generation_type"] for m in mods if m["id"] in chance}  # a side with an unknown weight has no odds, but is still listed
    rows = [m for m in mods if a.text.lower() in m["text"].lower() and m["ilvl"] <= a.ilvl
            and (not a.side or m["generation_type"] == a.side) and (m["generation_type"] not in counted or m["id"] in chance)]
    print(f"{pool} (item level {a.ilvl}, floor {a.floor}) · {a.source} mods · full page: data/item-mods/pools/{pool}.md")
    print(f"{'side':7}{'tier':6}{'ilvl':>4}  {'weight':>7}  {'odds':>7}  {'weight from':12} mod (group)")
    for m in sorted(rows, key=lambda m: (m["generation_type"], m["family"], m["tier"])):
        w = "?" if m["weight"] is None else f"{m['weight']:g}"
        o = f"{chance[m['id']]:.2%}" if m["id"] in chance else "?"
        print(f"{m['generation_type']:7}T{m['tier']:<5}{m['ilvl']:>4}  {w:>7}  {o:>7}  {m['weight_source']:12} "
              f"{m['text'].replace(chr(10), ' / ')} ({', '.join(m['groups'])})")
    if a.source == "item" and any(m["id"] not in chance for m in rows):
        print(f"?: no odds, because some weights are unknown here. {toolkit.DECIDE}")
    if not rows:
        print("\n".join(nothing(a.base, pool, mods, a)))
    elif chance:
        for side in ("prefix", "suffix"):
            total = sum(chance.get(m["id"], 0) for m in rows if m["generation_type"] == side)
            if total and a.text:
                print(f"any of the {side}es above: {total:.2%} per roll")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
