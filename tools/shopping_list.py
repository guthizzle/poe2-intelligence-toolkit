#!/usr/bin/env python3
"""Turn a PoB file into a shopping list: a trade link for every item of every stage.

  python tools/shopping_list.py <build.xml> --out <list.md> [--loadout "Levels 1-20 (lvl 20)" ...]
      [--timeline <campaign.build>]

It makes no trade searches: the links are right by construction (owner, 2026-12-21).
Reads each loadout (default: every one with "(lvl N)" in its name) and asks PoB
which mods and rolls the build really uses. Then, per item:

- Level: capped at the level the item is first worn (--timeline), or the stage
  starts (the stage before + 1). No mod is asked at more than an item for that
  level can roll.
- Defence and base: the plan's kind of defence (evasion, energy shield, armour),
  weapon DPS, and the base where the base's own mod matters.
- Resistances and attributes: each rare gets a minimum, so that the poorest
  copies the links allow still cap fire, cold and lightning together with cheap
  resistance runes. PoB checks that with those copies on.
- Other mods: some of them, at 70% of the best roll; the "looser" link asks less.
  Kalandra's Touch counts the other ring twice, and an item kept for a later stage
  gets that stage's runes, which the list then names. What a jewel's corruption
  gives has to be on the one you buy.
- From maps on: what each item and the whole set cost by the saved asks (tools/set_price.py), and
  the catalysts and gems to buy.
- Uniques: a good roll on the mod that matters most, fair rolls on the rest;
  the second link takes any roll.

Every name, category, filter and stat id is checked against data/trade. It can't
know how many copies are listed or what they cost. Workflow: data/trade/README.md.
The build needs a receipt first (python tools/task.py finish build), or --unchecked "<why>", which the list then shows.
Needs tools/pob_headless.py setup. Exit code 1 means something needs fixing.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import affix_check  # noqa: E402
import build_stages  # noqa: E402
import db  # noqa: E402
import obtainable  # noqa: E402
import owned  # noqa: E402
import price_match  # noqa: E402
import receipt  # noqa: E402
import tree_path  # noqa: E402
import trade_link as tl  # noqa: E402
import unique_copies  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402
from prices import snapshots  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RANGE = re.compile(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)")
GEAR = ("Weapon 1", "Weapon 2", "Weapon 1 Swap", "Weapon 2 Swap", "Helmet", "Body Armour", "Gloves", "Boots",
        "Amulet", "Ring 1", "Ring 2", "Ring 3", "Belt", "Charm 1", "Charm 2", "Charm 3", "Charm 4", "Flask 1", "Flask 2")
CATEGORY = {
    "Body Armour": "chest", "Helmet": "helmet", "Gloves": "gloves", "Boots": "boots", "Quiver": "quiver",
    "TowerShield": "towershield", "Buckler": "buckler", "Focus": "focus", "Targe": "targe", "CrestShield": "crestshield",
    "One Hand Mace": "onemace", "Two Hand Mace": "twomace", "One Hand Sword": "onesword", "Two Hand Sword": "twosword",
    "One Hand Axe": "oneaxe", "Two Hand Axe": "twoaxe", "Warstaff": "warstaff", "Crossbow": "crossbow", "Bow": "bow",
    "Spear": "spear", "Talisman": "talisman", "Dagger": "dagger", "Claw": "claw", "Flail": "flail", "Staff": "staff",
    "Wand": "wand", "Sceptre": "sceptre", "TrapTool": "trap", "Ring": "ring", "Amulet": "amulet", "Belt": "belt",
    "Jewel": "jewel", "LifeFlask": "life", "ManaFlask": "mana", "UtilityFlask": "charm",
}
RES = ("fire_res", "cold_res", "lightning_res")
ATTR = ("str", "dex", "int")
NEEDS = (*RES, *ATTR, "spirit", "rarity", "chaos_res")
CHAOS = 50  # the chaos resistance every link together keeps above level 65, where the plan has it
NAMES = {"fire_res": "Fire Resistance", "cold_res": "Cold Resistance", "lightning_res": "Lightning Resistance",
         "str": "Strength", "dex": "Dexterity", "int": "Intelligence", "spirit": "Spirit", "rarity": "Rarity of Items found", "chaos_res": "Chaos Resistance"}
WORDS = {"fire_res": r"\bfire\b.*resistance", "cold_res": r"\bcold\b.*resistance", "lightning_res": r"\blightning\b.*resistance",
         "str": r"\bstrength\b", "dex": r"\bdexterity\b", "int": r"\bintelligence\b", "spirit": r"^spirit$", "chaos_res": r"^chaos resistance$"}
# Totals over the whole item, base mod included. On armour the plain mod is asked instead: a rune in it would count too.
PSEUDO = {k: "pseudo.pseudo_total_" + n.lower().replace(" ", "_") for k, n in NAMES.items()}
PSEUDO |= {"spirit": "explicit.stat_3981240776", "rarity": "explicit.stat_3917489142", "chaos_res": "explicit.stat_2923486259"}
EXPLICIT = {"fire_res": "3372524247", "cold_res": "4220027924", "lightning_res": "1671376347"}
SINGLE = {**{v: k for k, v in EXPLICIT.items()}, "4080418644": "str", "3261801346": "dex", "328541901": "int", "3981240776": "spirit", "3917489142": "rarity", "2923486259": "chaos_res"}
ALL_RES, ALL_ATTR = ["2901986750"], ["1379411836", "2897413282"]
CARRIES = 0.15  # our choice: a modifier worth this share of the damage is asked for by name, never as one of several
SOCKETS = {"Helmet": 1, "Body Armour": 2, "Gloves": 1, "Boots": 1}  # normal limits, crafting/currency
RUNES = ((30, 18, "Greater * Rune"), (15, 14, "* Rune"), (1, 10, "Lesser * Rune"))  # level, resistance, name (D-item-mods); Perfect ones cost far more
RUNE_NAMES = {"fire_res": "Desert", "cold_res": "Glacial", "lightning_res": "Storm"}


# --- prices -----------------------------------------------------------------

def price_table() -> dict[str, float]:
    """Exalted by item name, from this league's newest saved snapshot; empty when there is none."""
    saved = snapshots()
    if not saved:
        return {}
    with open(saved[-1] / "prices.tsv", encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f, delimiter="\t") if r["divine"]]
    ex = next(float(r["divine"]) for r in rows if r["name"] == "Exalted Orb")
    return {r["name"]: float(r["divine"]) / ex for r in reversed(rows)}



# --- items ------------------------------------------------------------------

def bases() -> dict[str, dict]:
    out = {}
    for b in db.rows(ROOT / "data" / "item-bases" / "bases.jsonl"):
        if b["item_class"] in CATEGORY:
            out.setdefault(b["name"], b)
    return out


def resolve(line: str) -> str:
    """PoB item line to plain text: tags off, "(20-30)" replaced by the roll PoB uses."""
    roll = re.search(r"\{range:([\d.,]+)\}", line)
    at = [float(x) for x in roll[1].split(",") if x] if roll else [0.5]
    text, n = re.sub(r"\{[^}]*\}", "", line), [0]

    def one(m: re.Match) -> str:
        t = at[min(n[0], len(at) - 1)]
        n[0] += 1
        lo, hi = float(m[1]), float(m[2])
        value = lo + t * (hi - lo)
        return str(tl.number(value if "." in m[1] + m[2] else math.floor(value + 0.5)))
    return RANGE.sub(one, text).strip()


def parse(raw: str, base_names: dict[str, dict]) -> dict:
    lines = [x.strip() for x in raw.strip().splitlines() if x.strip()]
    item = {"rarity": lines[0].split(":")[1].strip(), "name": lines[1], "quality": 0, "ilvl": 0, "req": 0,
            "sockets": "", "runes": [], "rune_lines": [], "implicit": [], "explicit": [], "corrupted": False}
    rest = lines[2:]
    if item["rarity"] in ("UNIQUE", "RARE") and rest:
        item["base"] = re.sub(r"\{[^}]*\}", "", rest.pop(0))
    else:  # magic and normal: the base name sits inside the item name
        item["base"] = max((b for b in base_names if b in item["name"]), key=len, default=item["name"])
    chosen = {}
    for kind in ("Variant", "Version"):  # PoB defaults to the last one
        count = sum(x.startswith(kind + ": ") for x in rest)
        if count:
            chosen[kind.lower()] = next((x.split(":")[1].strip() for x in rest if x.startswith(f"Selected {kind}:")), str(count))
    left = None if any(x.startswith("Implicits: ") for x in rest) else 0
    if left == 0:
        rest = [x for x in rest if not re.match(r"[A-Z][\w ]*: ", x)]
    for x in rest:
        tag = re.search(r"\{(variant|version):([\d,]+)\}", x)
        if tag and tag[1] in chosen and chosen[tag[1]] not in tag[2].split(","):
            if left is not None:
                left -= 1
            continue
        if left is None:
            key, _, value = x.partition(": ")
            if key == "Implicits":
                left = int(value)
            elif key == "Quality":
                item["quality"] = int(value)
            elif key == "Item Level":
                item["ilvl"] = int(value)
            elif key == "LevelReq":
                item["req"] = int(value)
            elif key == "Sockets":
                item["sockets"] = value
            elif key == "Rune" and value != "None":
                item["runes"].append(value)
            continue
        if x in ("Corrupted", "Twice Corrupted", "Mirrored", "Sanctified"):
            item["corrupted"] = item["corrupted"] or "Corrupted" in x
        elif "{rune}" in x or "{enchant}" in x:
            item["rune_lines"].append(resolve(x))
        else:
            item["implicit" if left > 0 else "explicit"].append(resolve(x))
        left -= 1
    if item["base"] in base_names and base_names[item["base"]]["item_class"] != "Amulet":   # only an amulet is anointed: elsewhere, as on Megalomaniac, an allocated passive is the item's own line
        own = [x for x in item["rune_lines"] if x.startswith("Allocates ")]
        item["explicit"] += own
        item["rune_lines"] = [x for x in item["rune_lines"] if x not in own]
    return item


def raw_text(item: dict, explicit: list[str] | None = None) -> str:
    head = [f"Rarity: {item['rarity']}", item["name"]]
    if item["rarity"] in ("UNIQUE", "RARE"):
        head.append(item["base"])
    if item["ilvl"]:
        head.append(f"Item Level: {item['ilvl']}")
    head.append(f"Quality: {item['quality']}")
    if item["sockets"]:
        head += [f"Sockets: {item['sockets']}"] + [f"Rune: {r}" for r in item["runes"]]
    imp = ["{enchant}{rune}" + x for x in item["rune_lines"]] + item["implicit"]
    return "\n".join(head + [f"Implicits: {len(imp)}"] + imp + (item["explicit"] if explicit is None else explicit)
                     + (["Corrupted"] if item["corrupted"] else []))


# --- what the build uses ----------------------------------------------------

def changed(before: dict, after: dict) -> bool:
    """Does going from one item text to the other move anything the build cares about?"""
    def rel(key: str, share: float) -> bool:
        return abs(after[key] - before[key]) > share * max(abs(before[key]), 1e-9)
    if rel("dps", 0.004) or rel("ehp", 0.004) or rel("life", 0.01) or rel("mana_regen", 0.04) or rel("mana_leech", 0.05):
        return True
    if any(abs(after[r + "_total"] - before[r + "_total"]) >= 1 for r in RES) or abs(after["chaos_res"] - before["chaos_res"]) >= 3:
        return True
    if abs(after["rarity"] - before["rarity"]) >= 1 or abs(after["move"] - before["move"]) >= 0.01:
        return True
    if abs(after["spirit"] - before["spirit"]) >= 1:
        return True
    return any(min(before[a], after[a]) < max(before["req_" + a], after["req_" + a]) and before[a] != after[a]
               for a in ("str", "dex", "int"))


def stat(text: str, scope: str, stats: list[dict]) -> tuple[list[str], float | None] | None:
    try:
        ids, value, _ = tl.find_stat(text, stats, scope)
    except tl.NotFound:
        return None
    return [i.removeprefix("explicit.stat_") for i in ids], value.get("min", value.get("max"))


def best_at(cap: int, pool: str, shape: str, mods: list[dict]) -> float | None:
    """Highest average roll of a mod whose level requirement (80% of its item level) fits the cap."""
    found = [m for m in mods if pool in m["pools"] and m["generation_type"] in ("prefix", "suffix")
             and int(m["ilvl"] * 0.8) <= cap and m["shape"] == shape]
    rolls = [[float(x) for x in tl.NUM.findall(re.sub(r"\((-?[\d.]+)[-—–](-?[\d.]+)\)", r"\2", m["text"]))] for m in found]
    return max((sum(r) / len(r) for r in rolls if r), default=None)


def top(base: dict, prop: str) -> float:
    value = base["properties"].get(prop) or 0
    return value["max"] if isinstance(value, dict) else value


def weapon_dps(base: dict, item: dict) -> float:
    p = base["properties"]
    own = price_match.base_hit(p)
    phys, ele, inc, speed = own["physical"], own["elemental"] + own["chaos"], 0.0, 0.0
    for line in item["explicit"]:
        if m := re.fullmatch(r"Adds ([\d.]+) to ([\d.]+) (\w+) Damage", line, re.I):
            avg = (float(m[1]) + float(m[2])) / 2
            phys, ele = (phys + avg, ele) if m[3].lower() == "physical" else (phys, ele + avg)
        elif m := re.fullmatch(r"([\d.]+)% increased (Physical Damage|Attack Speed)", line, re.I):
            inc, speed = (inc + float(m[1]), speed) if m[2].lower().startswith("phys") else (inc, speed + float(m[1]))
    return (phys * (1 + inc / 100) * (1 + item["quality"] / 100) + ele) * 1000 / p["attack_time"] * (1 + speed / 100)


class Planner:
    def __init__(self) -> None:
        self.bases = bases()
        self.stats = [r for r in tl.read_tsv("stats.tsv") if r["kinds"] not in ("sanctum", "skill")]
        self.items = tl.item_list()
        self.filters, self.leagues = tl.filters(), tl.leagues()
        self.categories = {c.rpartition(".")[2]: c for c in self.filters["category"]["options"]}
        self.mods = db.rows(ROOT / "data" / "item-mods" / "mods.jsonl")
        for m in self.mods:
            m["shape"] = tl.shape(m["text"])

    def reach(self, item: dict, key: str, level: int) -> float:
        """Most of a resistance, attribute, Spirit or rarity a rare wearable at this level can roll."""
        pool = self.bases[item["base"]].get("mod_pool") or ""
        lines = [mod_line(key, 1)] + (["+1% to all Elemental Resistances"] if key in RES else ["+1 to all Attributes"] if key in ATTR else [])
        # Rarity can roll as a prefix and as a suffix on one item.
        return sum(best_at(level, pool, tl.shape(x), self.mods) or 0 for x in lines) * (2 if key == "rarity" else 1)

    def category(self, base: str) -> str:
        if base not in self.bases:
            raise PobError(f"base {base} is not in data/item-bases")
        return self.categories[CATEGORY[self.bases[base]["item_class"]]]

    def merge(self, lines: list[str], scope: str) -> tuple[list[dict], list[str]]:
        """Item lines as trade mods; lines with one trade id add up, as they do on the site."""
        out: dict[str, dict] = {}
        lost = []
        for text in lines:
            hit = stat(text, scope, self.stats)
            if not hit:
                lost.append(text)
                continue
            ids, value = hit
            row = out.setdefault(ids[0], {"ids": ids, "value": 0 if value is not None else None, "text": []})
            row["text"].append(text)
            if value is not None:
                row["value"] += value
        return list(out.values()), lost

    def used_lines(self, pob: Pob | None, slot: str, item: dict) -> list[str]:
        if pob is None or slot not in GEAR:
            return list(item["explicit"])
        full = pob.swap(items=[{"slot": slot, "raw": raw_text(item)}])
        used = []
        for i, line in enumerate(item["explicit"]):
            less = pob.swap(items=[{"slot": slot, "raw": raw_text(item, item["explicit"][:i] + item["explicit"][i + 1:])}])
            if changed(full, less):
                used.append(line)
        return used

    def rare(self, pob: Pob | None, slot: str, item: dict, cap: int) -> dict:
        category = self.category(item["base"])
        used = self.used_lines(pob, slot, item)
        rows, lost = self.merge(used if len(used) >= 2 else item["explicit"], category.split(".")[0])
        pool = self.bases[item["base"]].get("mod_pool") or ""
        mods = []
        for r in rows:
            value = r["value"]
            if value is not None and value > 0 and cap < 80 and len(r["text"]) == 1:
                reach = best_at(cap, pool, tl.shape(r["text"][0]), self.mods)
                value = min(value, reach) if reach else value
            mods.append([r["ids"], [] if value is None else [tl.number(round(value, 1))]])
        if not mods:
            raise PobError("none of its mods are on the trade site")
        spec = {"how": "rare", "f": {"category": category, **({"lvl": cap} if cap < 80 else {})}, "m": mods}
        if (holes := len(item["sockets"].split())) > affix_check.base_sockets().get(item["base"], holes):
            spec["sockets"] = holes
        guards = self.guards(item, cap)
        if "dps" in guards and pob is not None and not self.weapon_damage_used(pob, slot, item):
            del guards["dps"]  # its own damage does nothing here: asking for it only makes it dearer
        if guards:
            spec["g"] = guards
        if category in ("jewel", "flask.charm"):  # the base decides what these do
            spec["type"] = item["base"]
        elif any(x.startswith("Grants Skill") for x in item["implicit"]) and self.implicit_used(pob, slot, item):
            spec["type"] = item["base"]   # the skill comes with the base
        elif item["base"].startswith("Runeforged"):  # only these have Runic Ward, which skills can cost
            spec["type"] = item["base"]
        elif category.startswith("accessory") or category == "armour.quiver":
            # Their base is its implicit. Ask for it while the search is strict, if the build uses it and can wear it.
            if self.base_level(item["base"]) <= cap and self.implicit_used(pob, slot, item):
                spec["base"] = item["base"]
        asks = self.base_level(spec["type"]) if "type" in spec else 0     # a link that names a base has to let it be worn: at level 21 a base for level 33 finds nothing
        if "lvl" in spec["f"]:
            spec["f"]["lvl"] = max(cap, asks)
        return {"job": spec, "need": asks, "want": [" / ".join(r["text"]) for r in rows], "texts": [(r["text"][0], r["ids"][0]) for r in rows], "lost": lost,
                "carries": self.carrying(pob, slot, item, rows),
                "ignored": [x for x in item["explicit"] if x not in used] if len(used) >= 2 else []}

    @staticmethod
    def carrying(pob: Pob | None, slot: str, item: dict, rows: list[dict]) -> list[str]:
        """The first id of each modifier the damage hangs on: without it the build loses CARRIES of its damage or more. Every link asks for it."""
        if pob is None or slot not in GEAR or not (full := pob.swap(items=[{"slot": slot, "raw": raw_text(item)}])["dps"]):
            return []
        left = {r["ids"][0]: pob.swap(items=[{"slot": slot, "raw": raw_text(item, [x for x in item["explicit"] if x not in r["text"]])}])["dps"] for r in rows}
        return [i for i, dps in left.items() if dps <= (1 - CARRIES) * full]

    def counted_on(self, item: dict) -> list[list]:
        """What the check of the set takes from an item it doesn't put its poorest copy on for (a jewel, a unique): resistances, attributes and
        Spirit from its corruption, and on a rare from its own modifiers. The link has to ask for all of it, as [ids, least]."""
        own = {tl.shape(x["text"]) for x in self.bases.get(item["base"], {}).get("implicits") or []}
        lines = [("enchant:" + x, x) for x in item["implicit"] + item["rune_lines"] if tl.shape(x) not in own] if item["corrupted"] and not item["runes"] else []
        lines += [(x, x) for x in item["explicit"]] if item["rarity"] == "RARE" else []
        hits = [stat(asked, "jewel" if item["base"] in self.bases and CATEGORY[self.bases[item["base"]]["item_class"]] == "jewel" else "", self.stats)
                for asked, x in lines if any(v > 0 for k, v in gives([x]).items() if k != "rarity")]
        return [[ids, tl.number(value)] for ids, value in filter(None, hits)]

    def base_level(self, base: str) -> int:
        return self.bases.get(base, {}).get("requirements", {}).get("level", 0) or 0

    def implicit_used(self, pob: Pob | None, slot: str, item: dict) -> bool:
        if pob is None or not item["implicit"]:
            return False
        full, less = (pob.swap(items=[{"slot": slot, "raw": raw_text(x)}]) for x in (item, {**item, "implicit": []}))
        return changed(full, less)

    @staticmethod
    def weapon_damage_used(pob: Pob, slot: str, item: dict) -> bool:
        """Does twice the weapon's own physical damage raise the build's damage by more than 2%?"""
        bare, twice = (pob.swap(items=[{"slot": slot, "raw": raw_text(item, item["explicit"] + more)}])["dps"] for more in ([], ["100% increased Physical Damage"]))
        return twice > bare * 1.02

    def guards(self, item: dict, cap: int) -> dict:
        """The planned item's defences (evasion, energy shield, armour) or weapon DPS.

        Scaled down when the planned base can't be worn yet: to the best base
        of the same kind (same attributes) that can.
        """
        base = self.bases[item["base"]]
        same = [b for b in self.bases.values() if b.get("mod_pool") == base.get("mod_pool") and self.base_level(b["name"]) <= cap]
        out = {}
        for fid, prop, words in (("ar", "armour", "Armour"), ("ev", "evasion", "Evasion"), ("es", "energy_shield", "Energy Shield")):
            planned = top(base, prop)
            if not planned:
                continue
            flat = inc = 0.0
            for line in item["explicit"]:
                m = re.match(r"\+?([\d.]+)(%? increased | to (?:maximum )?)(.*)$", line)
                if m and words.lower() in m[3].lower() and "stun" not in m[3].lower():
                    if "%" in m[2]:
                        inc += float(m[1])
                    else:
                        flat += float(m[1])
            reach = min(1, max((top(b, prop) for b in same), default=planned) / planned)
            value = (planned * reach + flat * reach) * (1 + inc * reach / 100)
            out[fid] = round(value)
        if CATEGORY[base["item_class"]] not in ("quiver", "focus") and base["properties"].get("physical_damage_max") and item["explicit"]:
            reach = min(1, cap / max(self.base_level(item["base"]), 1))
            value = weapon_dps(base, item)
            out["dps"] = round(value * reach)
        return out

    def unique(self, pob: Pob | None, slot: str, item: dict, cap: int) -> dict:
        found, group, _ = tl.find_item(item["name"], self.items, item["base"])
        scope = {"weapon": "weapon", "armour": "armour", "accessory": "accessory", "jewel": "jewel", "flask": "flask"}.get(group, group)
        rolls = tl.unique_rolls(item["name"])
        fixed = self.fixed_shapes(item["name"])
        # A mod the page has but this copy doesn't show was replaced by a random one ("[Custom prefix]", a skill name)
        shown = {f for f in fixed or () for x in item["explicit"] if tl.shape(x) in f}  # "in": the page joins multi-line mods
        open_slot = fixed is None or any(f not in shown and "hidden" not in f for f in self.fixed_shapes(item["name"], False))
        drawn = self.drawn_shapes(item["name"])
        want, quiet, loose, lost, ignored = [], [], [], [], []
        for i, line in enumerate(item["explicit"]):
            shape = tl.shape(line)
            ranged = next((r[0] for r in rolls if tl.shape(r[0]) == shape), None)
            if ranged is None:
                some_copies = shape in drawn
                if not some_copies and fixed is not None and any(shape in f for f in fixed):
                    continue  # every copy has it
                if not some_copies and not open_slot and item["corrupted"]:
                    ignored.append(line)  # corruption or enchant on the copied item
                    continue
                hit = stat(line, scope, self.stats)  # a mod that differs from copy to copy (Heart of the Well)
                if hit is None:
                    lost.append(line)
                    continue
                want.append([hit[0], [] if hit[1] is None else [tl.number(round(hit[1] * f, 1)) for f in (0.8, 0.5)], line])
                loose.append(line)
                continue
            low, high = tl.worst_best(ranged)
            unfelt, weight = False, 0.0
            if pob is not None and slot in GEAR:
                try:
                    a, b = (pob.swap(items=[{"slot": slot, "raw": raw_text(item, item["explicit"][:i] + [x] + item["explicit"][i + 1:])}])
                            for x in (low, high))
                    unfelt = not changed(a, b)
                    weight = sum(k * abs(math.log(max(b[x], 1) / max(a[x], 1))) for x, k in (("dps", 1), ("ehp", 0.5), ("mana_regen", 0.1)))
                except PobError:
                    pass
            hits = [stat(x, scope, self.stats) for x in (low, high)]
            if None in hits or None in (hits[0][1], hits[1][1]):
                lost.append(line)
                continue
            lo, hi = hits[0][1], hits[1][1]
            digits = 1 if abs(hi - lo) < 5 and (hi % 1 or lo % 1) else 0
            side = "min" if hi >= lo else "max"  # "(80-70)% reduced Recovery": -70 is the good roll, so at least -72
            has = (stat(line, scope, self.stats) or (None, None))[1]
            best = lambda v: v if has is None or side == "max" else min(v, has)  # never more than the plan's own copy has  # noqa: E731
            floors = [{side: tl.number(best(round(lo + t * (hi - lo), digits)))} for t in (0.75, 0.4)]
            if has and "to level of" in line.lower():   # there is no half level, and the plan counts on each
                floors = [{side: tl.number(has)}] * 2
            (quiet if unfelt else want).append([hits[0][0], floors, line, weight])
        twice = [w for i, w in enumerate(want) if w[:1] in [x[:1] for x in want[:i]]]   # one filter can't ask for two of the same (a Mageblood's Legacies)
        want = [w for w in want if not any(w is t for t in twice)]
        if want:
            ignored += [q[2] for q in quiet]
        else:  # PoB sees no difference (flask recovery, a swap weapon): still ask for a good copy
            want = quiet
        want.sort(key=lambda w: -(w[3] if len(w) > 3 else 0))  # the roll that matters most first
        # The last step drops every roll, but keeps mods that make the item what it is.
        spec = {"how": "named" if loose else "unique", "f": {}, **found, "m": [w[:2] for w in want]}
        need = max(self.unique_level(item["name"], item["base"]), 0)
        if cap < 80:
            spec["f"]["lvl"] = max(cap, need)
        elif item["ilvl"] and any(x.startswith("Grants Skill: Level") for x in item["implicit"]):
            spec["f"]["ilvl"] = item["ilvl"]  # the level of a skill an item grants follows its item level
        return {"job": spec, "want": [w[2] for w in want], "lost": lost, "ignored": ignored, "need": need,
                "told": [f"it has to have {w[2]} twice" for w in twice] + [f"the plan's copy has {q[2]}" for q in quiet if want is not quiet]}

    def fixed_shapes(self, name: str, implicits: bool = True) -> set[str] | None:
        """Mods every copy of a unique has (D-uniques), numbers replaced by #."""
        u = next(iter(tl.unique(name)), None)
        if u is None:
            return None
        lines = [x for x in (*(u["implicit"] if implicits else ()), *u["explicit"]) if not unique_copies.LEGACY.fullmatch(x)]   # a table built from Path of Building alone names all of a Mageblood's Legacies here
        return {tl.shape(x) for x in lines}

    def drawn_shapes(self, name: str) -> set[str]:
        """Mods only some copies of a unique have, such as a Mageblood's Legacies."""
        return {tl.shape(x) for u in tl.unique(name) for x in (*u["some_copies"], *filter(unique_copies.LEGACY.fullmatch, u["explicit"]))}

    def unique_level(self, name: str, base: str) -> int:
        own = next((u["level"] or 0 for u in tl.unique(name)), 0)
        return max(own, self.bases.get(base, {}).get("requirements", {}).get("level", 0) or 0)

    def plain(self, item: dict, cap: int) -> dict:
        """Normal or magic flask or charm."""
        rows, lost = self.merge(item["explicit"], "flask")
        mods = [[r["ids"], [] if r["value"] is None else [tl.number(round(r["value"] * f, 1)) for f in (0.9, 0.7)]] for r in rows]
        need = self.base_level(item["base"]) or self.bases.get(item["base"], {}).get("drop_level", 0)  # flasks have no level in the data; the drop level is the safe reading
        spec = {"how": "plain", "type": item["base"], "m": mods, "f": {}}
        if cap < 80:
            spec["f"]["lvl"] = max(cap, need)
        return {"job": spec, "want": item["explicit"], "lost": lost, "ignored": [], "need": need}


def stages(root: ET.Element, wanted: list[str]) -> list[dict]:
    found = []
    for spec in root.find("Tree").findall("Spec"):
        title = spec.get("title") or "Default"
        m = re.search(r"lvl\s*(\d+)", title, re.I)
        if m:
            found.append({"title": title, "level": int(m[1])})
    if wanted:
        missing = [w for w in wanted if w not in [f["title"] for f in found]]
        if missing:
            raise SystemExit(f"no loadout with a level called {missing}. Loadouts: {[f['title'] for f in found]}")
    found.sort(key=lambda s: s["level"])
    levels = sorted({s["level"] for s in found})
    for s in found:
        i = levels.index(s["level"])
        # The first stage has no start gear: rares carry too few mods before its end.
        s["start"] = levels[i - 1] + 1 if i else s["level"]
    return [s for s in found if not wanted or s["title"] in wanted]


def slot_items(root: ET.Element, title: str) -> list[tuple[str, str]]:
    raw = {i.get("id"): i.text for i in root.find("Items").findall("Item")}
    item_set = next((s for s in root.find("Items").findall("ItemSet") if s.get("title") == title), None)
    if item_set is None:
        raise SystemExit(f'loadout "{title}" has no item set of the same name')
    worn = {s.get("name"): s.get("itemId") for s in item_set.findall("Slot")}
    out = [(slot, raw[worn[slot]]) for slot in GEAR if worn.get(slot, "0") in raw]
    spec = next(s for s in root.find("Tree").findall("Spec") if s.get("title") == title)
    nodes = set((spec.get("nodes") or "").split(","))
    return out + [("Jewel " + s.get("nodeId"), raw[s.get("itemId")]) for s in spec.iter("Socket")
                  if s.get("itemId") in raw and s.get("nodeId") in nodes]


# --- requirements the whole set has to meet ---------------------------------

def gives(lines: list[str]) -> dict[str, float]:
    """What a list of mods adds up to on the things a whole set has to reach."""
    out = dict.fromkeys(NEEDS, 0.0)
    for line in lines:
        if m := re.fullmatch(r"([\d.]+)% increased Rarity of Items found", line, re.I):
            out["rarity"] += float(m[1])
        m = re.fullmatch(r"\+?(-?[\d.]+)%? to (.*)", line)
        if not m or m[2].lower().startswith("maximum "):  # "+1% to Maximum Fire Resistance" is no fire resistance
            continue
        what = m[2].lower()
        for key, words in WORDS.items():
            if re.search(words, what) or (what == "all elemental resistances" and key in RES) or (what == "all attributes" and key in ATTR):
                out[key] += float(m[1])
    return out


def mod_line(key: str, value: float) -> str:
    return f"{value}% increased {NAMES[key]}" if key == "rarity" else f"+{value}{'%' if key.endswith('_res') else ''} to {NAMES[key]}"


def rune(level: int) -> tuple[int, str]:
    """The best cheap resistance rune at a level: its size and its name with * for the element."""
    return next((size, name) for need, size, name in RUNES if level >= need or need == 1)


LEVELS = re.compile(r"to Level of all ")
DEFENCE = re.compile(r"(?:increased|to) (?:maximum )?(?:Armour|Evasion|Energy Shield)\b(?!.*(?:Stun|Recharge))")     # a modifier that raises the item's own defences


def worst_copy(e: dict) -> str:
    """The poorest item the link lets through: the planned base with only the required minimums, and our runes."""
    lines = [mod_line(k, v) for k, v in e["floor"].items()]
    lines += [mod_line(k, n * rune(e["cap"])[0]) for k, n in e["runes"].items()]
    if e.get("whole"):   # the build gets Spirit from its defences: the link asks for all of them
        return raw_text({**e["item"], "implicit": []}, [x for x in e["item"]["explicit"] if DEFENCE.search(x)] + lines)
    return raw_text({**e["item"], "implicit": [], "quality": 0}, lines)


def worn(e: dict, point: tuple[int, int]) -> bool:
    """Is it worn at (stage number, character level)?"""
    return point[0] in e["stages"] if "stages" in e else any(a <= point[1] <= b for a, b in e["windows"])


def text_at(e: dict, point: tuple[int, int]) -> str:
    """The planned item as worn at that point: a copy kept for a later stage may have other runes there."""
    return next((x["raw"] for x in e.get("later", ()) if worn(x, point)), e["raw"])


class Checks:
    """Totals of the set worn at a character level, measured in PoB with that level's items and passives."""

    def __init__(self, pob: Pob, todo: list[dict], entries: list[dict], late: dict[int, int]) -> None:
        self.pob, self.todo, self.late = pob, todo, late
        self.entries = [e for e in entries if e["slot"] in GEAR]
        self.ends = [(i, s["level"]) for i, s in enumerate(todo)]
        self.points = list(self.ends)
        if late:  # a .build file: every level, from the first one with rare armour in every slot
            # An item worn again later has no windows of its own: the first entry carries them.
            first = max(e["windows"][0][0] for e in self.entries if e["slot"] in SOCKETS and e["windows"] and e["windows"][0][0] <= todo[0]["level"])
            self.points = [(i, n) for i, s in enumerate(todo) for n in range(max(first, s["start"] if i else 0), s["level"] + 1)]

    def counts(self, e: dict, point: tuple[int, int]) -> int:
        """How often its modifiers count there: twice for a ring beside Kalandra's Touch, which copies it."""
        other = {"Ring 1": "Ring 2", "Ring 2": "Ring 1"}.get(e["slot"])
        return 1 + any(x["slot"] == other and x["item"]["name"] == "Kalandra's Touch" and worn(x, point) for x in self.entries if other)

    def all(self, text) -> dict[tuple[int, int], dict]:
        """text(entry, point): what each entry looks like there."""
        out = {}
        slots = {e["slot"] for e in self.entries}
        for i, s in enumerate(self.todo):  # a loadout switch is the slow part, so level by level inside each stage
            self.pob.loadout(s["title"], level=s["level"])
            for p in (p for p in self.points if p[0] == i):
                on = {e["slot"]: text(e, p) for e in self.entries if worn(e, p)}
                items = [{"slot": x, "raw": on.get(x, "")} for x in sorted(slots)] if self.late else [{"slot": k, "raw": v} for k, v in on.items()]
                m = self.pob.swap(items=items, remove=[x for x in s["alloc"] if self.late.get(x, 0) > p[1]])
                # The loadout has one penalty for the whole stage; earlier levels have less.
                eased = max(0, build_stages.penalty(p[1]) - s["penalty"]) if self.late else 0
                out[p] = {**m, **{k: m[k + "_total"] + eased for k in RES}}
        return out


def share_out(check: Checks, rares: list[dict], plan: dict[int, dict], bare: dict[int, dict], extra: dict, planner: Planner) -> None:
    """Set each rare's minimums, so that copies at the minimum still cap every level the plan caps.

    Attributes, Spirit and rarity stay on the items that have them in the plan.
    Resistances go where they are easiest to find, not where the plan has them:
    an item with three of them is rarely listed, one or two on every piece are
    common. Runes take their part first.
    """
    for e in rares:
        e["floor"], e["runes"] = {}, {}
    have = {id(e): gives(e["item"]["explicit"] + e["item"]["implicit"]) for e in rares}
    times = {(id(e), n): check.counts(e, n) for e in rares for n in plan}
    # Requirements are judged at each stage's end, or an item's last level if it is gone by then
    gone = {next(p for p in reversed(check.points) if worn(e, p)) for e in rares
            if not any(worn(e, p) for p in check.ends) and any(worn(e, p) for p in check.points)}
    for n in sorted({*check.ends, *gone}):
        on = [e for e in rares if worn(e, n)]
        for key in NEEDS[3:]:
            total = plan[n][key]
            goal = min(total, plan[n]["req_" + key] if key in ATTR else total - max(0, plan[n]["spirit_unreserved"]) if key == "spirit"
                       else (CHAOS if key == "chaos_res" else 100) if n[1] > 65 else 0)
            left = goal - (total - sum(have[id(e)][key] * times[id(e), n] for e in on)) + extra.get((n, key), 0)
            givers = sorted((e for e in on if have[id(e)][key] > 0), key=lambda e: have[id(e)][key])
            while len(givers) > 1 and 0 < left <= 0.8 * sum(have[id(e)][key] * times[id(e), n] for e in givers[1:]) and have[id(givers[0])][key] < 10:
                givers.pop(0)  # a small roll isn't worth a filter
            total = sum(have[id(e)][key] * times[id(e), n] for e in givers)
            for e in givers if left > 0 else []:
                floor = min(math.ceil(have[id(e)][key]), math.ceil(have[id(e)][key] * left / total))
                e["floor"][key] = max(floor, e["floor"].get(key, 0))
    lack = {(n, k): min(75, plan[n][k]) - bare[n][k] + extra.get((n, k), 0) for n in plan for k in RES}

    def give(e: dict, key: str, amount: float) -> None:
        for n in plan:
            if worn(e, n):
                lack[n, key] -= amount * times[id(e), n]
    while max(lack.values()) > 0:  # runes first, where the items would have to work hardest
        n, key = max(((n, k) for n, k in lack if lack[n, k] > 0 and any(free(e) and worn(e, n) for e in rares)), key=lack.get, default=(0, ""))
        if not key:
            break
        e = max((e for e in rares if free(e) and worn(e, n)), key=lambda e: rune(e["cap"])[0])
        e["runes"][key] = e["runes"].get(key, 0) + 1
        give(e, key, rune(e["cap"])[0])
    others, start = {id(e): dict(e["floor"]) for e in rares}, dict(lack)
    for share in (0.7, 0.85, 1.0):  # how much of the best roll to count on
        lack.update(start)
        for e in rares:
            e["floor"] = dict(others[id(e)])
        stuck: set = set()
        while open_ := {x: v for x, v in lack.items() if v > 0 and x not in stuck}:
            n, key = max(open_, key=open_.get)
            able = [(e, r) for e in rares if worn(e, n) and key not in e["floor"] and len(e["floor"]) < 3 and (r := planner.reach(e["item"], key, e["cap"]))]
            if not able:
                stuck.add((n, key))
                continue
            # two on each armour piece first (its other mods matter least), then one on jewellery, a third last; on a tie pieces that have the resistance in the plan
            e, r = min(able, key=lambda x: (len(x[0]["floor"]) + (len(x[0]["floor"]) > 1) + 1.2 * (x[0]["slot"] not in SOCKETS), have[id(x[0])][key] == 0))
            e["floor"][key] = max(1, math.floor(r * share))
            give(e, key, e["floor"][key])
        if not stuck:
            break
    for e in rares:  # still not enough: ask for what the plan's own copy has, as far as an item of its first stage can
        if any(worn(e, n) for n, _ in stuck):
            for key in RES:
                most = min(planned(e, key), planner.reach(e["item"], key, last_level(e, check.todo)) + (0 if e["slot"] in SOCKETS else gives(e["item"]["implicit"])[key]))
                more = math.floor(most) - e["floor"].get(key, 0)
                if more > 0:
                    e["floor"][key] = math.floor(most)
                    give(e, key, more)
    busy = True
    while busy:  # take back what is more than needed, a point at a time from the highest
        busy = False
        for e, key in sorted(((e, k) for e in rares for k in RES if k in e["floor"]), key=lambda x: -x[0]["floor"][x[1]]):
            if all(lack[n, key] <= -times[id(e), n] for n in plan if worn(e, n)):
                e["floor"][key] -= 1
                give(e, key, -1)
                busy = True
                if not e["floor"][key]:
                    del e["floor"][key]


def planned(e: dict, key: str) -> float:
    """What the planned copy has of a resistance, as its link counts it: on armour only the modifier for that one element."""
    lines = e["item"]["explicit"]
    return gives([x for x in lines if "to all " not in x.lower()] if e["slot"] in SOCKETS else lines + e["item"]["implicit"])[key]


def last_level(e: dict, todo: list[dict]) -> int:
    """The last character level of the stage, or stretch of levels, it is bought for."""
    return e["windows"][0][1] if "windows" in e else next(s["level"] for s in todo if s["title"] == e["stage"])


def free(e: dict) -> bool:
    """Has this rare an augment socket left for a resistance rune?"""
    return not e["item"]["runes"] and sum(e["runes"].values()) < SOCKETS.get(e["slot"], 0)


def prove(check: Checks, rares: list[dict], planner: Planner) -> None:
    """Put the poorest allowed copies on together in PoB, level by level; tighten until the set holds."""
    plan = check.all(text_at)
    for e in rares:
        e["floor"], e["runes"] = {}, {}
    mine = {id(e) for e in rares}
    poor = lambda e, p: worst_copy(e) if id(e) in mine else text_at(e, p)  # noqa: E731
    bare = check.all(poor)
    extra: dict = {}
    for _ in range(5):
        share_out(check, rares, plan, bare, extra, planner)
        got = check.all(poor)
        short = {(n, k): min(75, plan[n][k]) - got[n][k] for n in plan for k in RES if got[n][k] < min(75, plan[n][k]) - 0.01}
        for n in check.ends:
            m, p = got[n], plan[n]
            short |= {(n, a): m["req_" + a] - m[a] for a in ATTR if m[a] < min(m["req_" + a], p[a])}
            if m["spirit_unreserved"] < min(0, p["spirit_unreserved"]):
                short[n, "spirit"] = -m["spirit_unreserved"]
            if n[1] > 65 and m["rarity"] < min(100, p["rarity"]) - 0.5:
                short[n, "rarity"] = min(100, p["rarity"]) - m["rarity"]
            if n[1] > 65 and m["chaos_res"] < min(CHAOS, p["chaos_res"]) - 0.5:
                short[n, "chaos_res"] = min(CHAOS, p["chaos_res"]) - m["chaos_res"]
        if not short:
            break
        # Spirit from the body armour's own evasion and energy shield (Lead me through Grace): only an armour with all of them is enough
        hungry = {n for n, k in short if k == "spirit"}
        if grace := [e for e in rares if e["slot"] == "Body Armour" and not e.get("whole") and any(worn(e, n) for n in hungry) and any(DEFENCE.search(x) for x in e["item"]["explicit"])]:
            for e in grace:
                e["whole"] = True
            bare = check.all(poor)
            short = {x: v for x, v in short.items() if x[1] != "spirit"}
        for x, v in short.items():
            extra[x] = extra.get(x, 0) + v
    for i, s in enumerate(check.todo):
        s["got"] = {p[1]: got[p] for p in got if p[0] == i}
        s["weak"] = sorted({(p[1], k) for p in plan if p[0] == i for k in RES if plan[p][k] < 75})
        s["short"] = {(p[1], k): v for (p, k), v in short.items() if p[0] == i}


# --- the levels each item is worn at (.build file) --------------------------

BUILD_SLOTS = {"Weapon1": "Weapon 1", "Offhand1": "Weapon 2", "Weapon2": "Weapon 1 Swap", "Offhand2": "Weapon 2 Swap", "Helm1": "Helmet",
               "BodyArmour1": "Body Armour", "Gloves1": "Gloves", "Boots1": "Boots", "Amulet1": "Amulet", "Ring1": "Ring 1", "Ring2": "Ring 2", "Belt1": "Belt"}


def timeline(path: Path, todo: list[dict], base_names: dict[str, dict]) -> tuple[list[dict], dict[int, int]]:
    """Items with the levels they are worn at, and the level each passive is taken, from an in-game .build file."""
    build = json.loads(path.read_text(encoding="utf-8"))
    items: dict[tuple, dict] = {}
    for x in build["inventory_slots"]:
        slot = BUILD_SLOTS.get(x["inventory_id"]) or (f"{x['inventory_id'][:-1]} {x['slot_x'] + 1}" if x["inventory_id"] in ("Flask1", "Charm1") else None)
        if slot is None:
            raise SystemExit(f"unknown slot {x['inventory_id']} in {path.name}")
        text = [t for t in re.sub(r"<rgb\([^)]*\)>|<b>|[{}]", "", x["additional_text"]).strip().split("\n") if t]
        since = x["level_interval"][0]
        s = next((s for s in todo if since <= s["level"]), None)
        if s is None:
            continue  # belongs to a stage that wasn't asked for
        # The PoB item of that stage if it is the same one: the .build text rounds its rolls.
        raw = next((raw for where, raw in s["items"] if where == slot and [t for t in (parse(raw, base_names)[k] for k in ("name", "base"))][:len(text[:2])] == text[:2]), None)
        if raw is None:
            count = len(base_names[text[1]].get("implicits") or []) if len(text) > 1 and text[1] in base_names else 0
            raw = (f"Rarity: NORMAL\n{text[0]}" if len(text) == 1 else
                   "\n".join([f"Rarity: {'UNIQUE' if '(175, 96, 37)' in x['additional_text'] else 'RARE'}", *text[:2], f"Implicits: {count}", *text[2:]]))
        items.setdefault((slot, raw), {"slot": slot, "raw": raw, "windows": []})["windows"].append(tuple(x["level_interval"]))
    ids = {n["stringId"]: i for i, n in tree_path.load_tree().items() if "stringId" in n}
    for e in items.values():
        e["windows"].sort()
    return list(items.values()), {ids[p["id"]]: p["level_interval"][0] for p in build["passives"] if p["id"] in ids}


# --- links ------------------------------------------------------------------

def search(job: dict, category: dict, *, defence: float, must: list, some: list, at_least: int, base: bool) -> dict:
    """Trade query. must/some hold [ids, minimum or None]; a mod with several ids matches any of them."""
    query: dict = {"status": {"option": "securable"}}
    filters: dict = {}

    def put(fid: str, value: dict) -> None:
        filters.setdefault(category[fid]["group"], {"filters": {}})["filters"][fid] = value
    for key in ("name", "type"):
        if key in job:
            query[key] = job[key]
    if base and "base" in job:
        query["type"] = job["base"]
    if "category" in job["f"]:
        put("category", {"option": job["f"]["category"]})
    if job["how"] in ("rare", "plain"):
        put("rarity", {"option": "nonunique"})
    if "lvl" in job["f"]:
        put("lvl", {"max": job["f"]["lvl"]})
    if "ilvl" in job["f"]:
        put("ilvl", {"min": job["f"]["ilvl"]})
    if job.get("sockets"):  # for the runes the build needs: a corrupted copy takes runes, but no new socket
        put("rune_sockets", {"min": job["sockets"]})
    for fid, value in job.get("g", {}).items():
        put(fid, {"min": max(1, round(value * defence))})

    def entries(mod: list) -> list[dict]:
        ids, low = mod
        value = {} if low is None else {"value": low if isinstance(low, dict) else {"min": low}}
        return [{"id": i if "." in i else "explicit.stat_" + i, **value} for i in ids]
    stats = []
    if single := [x for m in must if len(m[0]) == 1 for x in entries(m)]:
        stats.append({"type": "and", "filters": single})
    stats += [{"type": "count", "value": {"min": 1}, "filters": entries(m)} for m in must if len(m[0]) > 1]
    if some and at_least > 0:
        stats.append({"type": "count", "value": {"min": at_least}, "filters": [x for m in some for x in entries(m)]})
    if stats:
        query["stats"] = stats
    if filters:
        query["filters"] = filters
    made = {"query": query, "sort": {"price": "asc"}}
    return tl.to_change(made) if job.get("change") and not tl.stuck(query) else made


def needed(e: dict, planner: Planner) -> list[list]:
    """A rune that asks for more of an attribute (Legacy of Mjölner) can only be worn with the item's own "reduced Attribute Requirements"."""
    if not any(re.search(r"^\+\d+ \w+ Requirement$", x) for x in e["item"]["rune_lines"]):
        return []
    hits = [stat(x, "weapon", planner.stats) for x in e["item"]["explicit"] if x.endswith("reduced Attribute Requirements")]
    return [[ids, {"max": tl.number(-abs(value))}] for ids, value in filter(None, hits)]


MOVES = re.compile(r"increased Movement Speed$")


def rare_links(e: dict, planner: Planner) -> None:
    """Two searches: a good copy, and the loosest one that still keeps the stage capped."""
    job, cap = e["job"], e["cap"]
    pool = planner.bases[e["item"]["base"]].get("mod_pool") or ""
    socketed = e["slot"] in SOCKETS  # armour: a rune in the listed item must not count, ours replaces it
    of_base = "spirit" in e["floor"] and not gives(e["item"]["explicit"])["spirit"]   # the base's own Spirit (Conjurer Mantle) is another line than the modifier
    must = [[["implicit.stat_3981240776" if k == "spirit" and of_base else EXPLICIT[k] if socketed and k in EXPLICIT else PSEUDO[k]], v] for k, v in e["floor"].items()]
    must += e.get("counted", [])
    must += needed(e, planner)
    moving = [[ids, tl.number(max(10, value[0] - 5))] for ids, value in e["job"]["m"] if e["slot"] == "Boots" and value and any(i == ids[0] and MOVES.search(t) for t, i in e["texts"])]   # never one of several: a tier less at most
    asked = {i for ids, _ in (*must, *moving) for i in ids}
    some, kinds = [], []
    for ids, value in job["m"]:
        if asked & {ids[0], "explicit.stat_" + ids[0]}:
            continue
        if SINGLE.get(ids[0]) in (*RES, *e["floor"]) or ids[0] in ALL_RES or (ids[0] in ALL_ATTR and e["floor"]):  # dealt with by the minimums
            continue
        if cap >= 80 and value and any(i == ids[0] and t.endswith("to Chaos Resistance") for t, i in e["texts"]):
            must.append([ids, tl.number(round(value[0] * 0.9))])  # the owner asks for a least chaos resistance in endgame, which nothing else here checks
            continue
        if ids[0] in e.get("carries", ()):  # the poorest one still allowed gives half of it
            level = "to level of" in next(t for t, i in e["texts"] if i == ids[0]).lower()   # a gem level can't be half, and each is worth a tenth of the damage
            must.append([ids, tl.number(math.floor(value[0]) if level else round(value[0] * 0.5, 1 if value[0] < 20 else 0)) if value else None])
            continue
        some.append([ids, value[0] if value else None])
        text = next(t for t, i in e["texts"] if i == ids[0])
        kinds.append({m["generation_type"] for m in planner.mods if pool in m["pools"] and m["shape"] == tl.shape(text)})
    suffixes = sum(k in (*RES, *ATTR, "chaos_res") for k in e["floor"])
    room = 3 - min(3, suffixes)  # resistances and attributes are suffixes, and an item has three
    prefixes = sum("prefix" in k for k in kinds)
    possible = min(3, prefixes) + min(room, len(some) - prefixes)
    if suffixes > 3 and socketed:  # jewellery can roll several of them as one mod
        e["short"] = "the plan asks this item for more suffixes than an item has"
    for key, low in e["floor"].items():
        level = next((n for n in range(cap, max(cap, e["last"]) + 1) if gives(e["item"]["implicit"])[key] + planner.reach(e["item"], key, n) >= low), None)
        if level is None:
            e["short"] = f"{low} {NAMES[key]} is more than an item for level {e['last']} can roll"
        elif level > job["f"].get("lvl", 100):
            job["f"]["lvl"] = level
            e["warn"].append(f"an item with this much {NAMES[key]} needs about level {level}; keep the last stage's until then")

    def take(count: int, share: float, defence: float, base: bool) -> dict:
        mods = [[ids, None if v is None else tl.number(round(v * share, 1 if v < 20 else 0))] for ids, v in some]
        return search(job, planner.filters, defence=1 if e.get("whole") else defence, must=must + moving, some=mods, at_least=min(count, possible), base=base)
    half = math.ceil(len(some) / 2)
    # a weapon's other lines are its damage: half of them, also beside two that every copy needs
    count = half if e["slot"].startswith("Weapon") and some else 1 if len(must) >= 2 else max(1, half - 1) if must else max(min(2, len(some)), half)
    e["links"] = [("", take(count, 0.7, 0.6, True)), ("looser", take(0 if len(must) >= 2 else max(1, count - 1), 0.5, 0.4, False))]


def item_links(e: dict, planner: Planner) -> None:
    """Uniques, flasks and charms: a good copy first, then any copy."""
    job, mods = e["job"], e["job"]["m"]
    # All good rolls at once are rare past two mods, so only the most important one keeps the high bar.
    good = [[ids, (v[0] if i == 0 or len(mods) <= 2 else v[-1]) if v else None] for i, (ids, v) in enumerate(mods)]
    loose = [[ids, None] for ids, _ in mods] if job["how"] == "named" else []
    e["links"] = [(label, search(job, planner.filters, defence=1, must=m + e.get("counted", []), some=[], at_least=0, base=True))
                  for label, m in (("", good), ("any roll", loose))]


def check(query: dict, planner: Planner, league: str) -> None:
    """Everything the site would refuse or silently ignore: names, categories, filter and stat ids."""
    q = query["query"]
    known = {r["stat"] for r in planner.stats}
    for group, body in q.get("filters", {}).items():
        for fid, value in body["filters"].items():
            spec = planner.filters.get(fid)
            if not spec or spec["group"] != group or ("option" in value and value["option"] not in spec["options"]):
                raise tl.NotFound(f"bad filter {fid}={value}")
    for group in q.get("stats", []):
        if len(group["filters"]) < group.get("value", {}).get("min", 0):
            raise tl.NotFound("asks for more mods than it lists")
        for s in group["filters"]:
            kind, _, ident = s["id"].partition(".")
            if not {ident, ident.removeprefix("stat_")} & known:
                raise tl.NotFound(f"unknown stat {s['id']}")
    if "name" in q or "type" in q:
        rows = [r for r in planner.items if q.get("name") in (None, r["unique"]) and q.get("type") in (None, r["type"])]
        if not rows:
            raise tl.NotFound(f"the site has no item {q.get('name')} {q.get('type')}")
    url = tl.link(query, league)
    if json.loads(unquote(url.split("?q=", 1)[1])) != tl.switched_on(query):
        raise tl.NotFound("link doesn't read back")


# --- the list ---------------------------------------------------------------

def say(e: dict, planner: Planner, query: dict) -> str:
    """What the link asks for, in words."""
    q, out = query["query"], []
    for body in q.get("filters", {}).values():
        for fid, v in body["filters"].items():
            if fid in ("ar", "ev", "es", "dps"):
                out.append(f"{v['min']}+ {({'ar': 'armour', 'ev': 'evasion', 'es': 'energy shield', 'dps': 'DPS'})[fid]}")
            elif fid == "lvl":
                out.append(f"level {v['max']} or lower")
            elif fid == "ilvl":
                out.append(f"item level {v['min']}+ (the skill it grants is weaker below that)")
            elif fid == "rune_sockets":
                out.append(f"{v['min']} sockets")
    texts = {r["stat"].removeprefix("stat_"): r["text"] for r in planner.stats}
    for group in q.get("stats", []):
        names = []
        for x in group["filters"]:
            text, value = tl.bare(texts[x["id"].partition(".")[2].removeprefix("stat_")]), x.get("value", {})
            low, bound = value.get("min", value.get("max")), "+" if "min" in value else " or less"
            if value and low < 0:  # a reduction is searched as a negative increase
                text, low, bound = text.replace("increased", "reduced"), -low, " or less" if "min" in value else "+"
            said = text.replace("#%", f"{low}%{bound}" if value else "any", 1).replace("#", f"{low}{bound}" if value else "any", 1).lstrip("+")
            names.append(re.sub(r"^adds (\S+) to # (.*)$", r"adds \1 \2 on average", said) + " as an enchantment" * x["id"].startswith("enchant."))
        names = list(dict.fromkeys(names))
        out.append(", ".join(names) if group["type"] == "and" or len(names) == 1 else f"{group['value']['min']} of: " + ", ".join(names))
    return "; ".join(out)


def rune_names(e: dict) -> dict[str, int]:
    return {rune(e["cap"])[1].replace("*", RUNE_NAMES[k]): n for k, n in e.get("runes", {}).items()}


def new_runes(e: dict, entries: list[dict]) -> str:
    """What to do to a kept item in this stage, when its runes or enchantments aren't the ones it had; blank without a change."""
    earlier = [x for x in entries[:next(n for n, x in enumerate(entries) if x is e)] if id(x) == e["first"] or x.get("first") == e["first"]]
    before, now = ([x for x in earlier if x["slot"] == e["slot"]] or earlier)[-1]["item"], e["item"]
    if sorted(now["runes"]) != sorted(before["runes"]) and now["runes"]:
        return "put in " + in_it(now)
    if sorted(now["rune_lines"]) != sorted(before["rune_lines"]) and now["rune_lines"] and not now["runes"]:
        return "give it " + "; ".join(now["rune_lines"])
    return ""


def in_it(item: dict) -> str:
    return " and ".join(f"{n}x {r}" for r, n in Counter(item["runes"]).items())


def is_changed(e: dict) -> bool:
    """Whether the build still changes the item after buying, which a corrupted or sanctified one doesn't allow: an anointment or a catalyst. Runes go into it all the same."""
    return not e["item"]["corrupted"] and (any(x.startswith("Allocates ") for x in e["item"]["rune_lines"]) or bool(affix_check.catalyst_of(e["raw"])))


def quality_note(e: dict) -> str:
    """What a copy that can't be changed has to have already."""
    much = e["item"]["quality"]
    return f". A corrupted or sanctified copy needs its {much}% quality already" if much and not e["item"]["corrupted"] and not is_changed(e) and (e["slot"] in GEAR and e["slot"].startswith(("Weapon", *SOCKETS))) else ""


def by_hand(item: dict, slot: str = "") -> str:
    """What the plan has on the item that no link brings: its anointment and its corruption; blank without any."""
    own = [x for x in item["rune_lines"] if not item["runes"]]
    anoint = [x.removeprefix("Allocates ") for x in item["rune_lines"] if x.startswith("Allocates ")]
    corrupted = [x for x in own if not x.startswith("Allocates ")] if item["corrupted"] else []
    more = f". Needs {len(item['runes'])} sockets, which only a corruption gives it" if item["corrupted"] and slot in SOCKETS and len(item["runes"]) > SOCKETS[slot] else ""
    return more + ("" if not anoint else (". It must already be anointed with " if item["corrupted"] else ". Anoint it with ") + " and ".join(anoint)) \
        + ("" if not corrupted else ". The plan counts this corruption on it: " + "; ".join(corrupted))


def has_all(mine: dict, item: dict) -> bool:
    """Whether the owner's copy carries the corruption the plan counts. An anointment can be put on it, a corruption can't be chosen."""
    if not item["corrupted"] or item["runes"]:
        return True
    have = {tl.shape(x) for x in mine["mods"]}
    return all(tl.shape(x) in have for x in item["rune_lines"] if not x.startswith("Allocates "))


def when(e: dict) -> str:
    """The levels a .build file wears it at."""
    if "windows" not in e:
        return ""
    joined: list[list[int]] = []
    for a, b in e["windows"]:
        if joined and a <= joined[-1][1] + 1:
            joined[-1][1] = b
        else:
            joined.append([a, b])
    return "wear at level " + ", ".join(str(a) if a == b else f"{a}+" if b >= 100 else f"{a}-{b}" for a, b in joined) + "; "


def entry_line(e: dict, planner: Planner, league: str) -> str:
    item = e["item"]
    slot = "Jewel" if e["slot"].startswith("Jewel") else e["slot"]
    name = item["name"] if item["rarity"] == "UNIQUE" else item["base"] if e["kind"] == "plain" or slot == "Jewel" else "rare"
    if name == "rare":
        name += f" {planner.filters['category']['options'][e['job']['f']['category']].lower()}" if slot.startswith("Weapon") else ""
        name += f" {item['base']}" if e["job"].get("type") and slot != "Jewel" else ""
    label = f"{slot}: {name}" + (f" x{e['copies']}" if e.get("copies", 1) > 1 else "")
    seen, links = [], []
    for text, query in e["links"]:
        check(query, planner, league)
        if query not in seen:
            links.append(f"[{text or label}]({tl.link(query, league)})")
            seen.append(query)
    return f"**{links[0]}**" + (f" ({', '.join(links[1:])})" if links[1:] else "") + f": {when(e)}{say(e, planner, seen[0]) or 'any copy will do'}" \
        + (". Socket " + " and ".join(f"{n}x {r}" for r, n in rune_names(e).items()) if e.get("runes") else f". Runes the plan has in it: {in_it(item)}" if item["runes"] else "") + by_hand(item, e["slot"]) + quality_note(e) + "".join(f". Read the item: {t}" for t in e.get("told", ())) + "".join(f". Note: {w}" for w in e["warn"])


def in_words(gem) -> str:
    """A gem of a plan as a buyer reads it: "Spark 20/20", and only the name for a support, which has no level to choose."""
    if isinstance(gem, str):
        return gem
    return gem["name"] + (f" {gem['level']}" + (f"/{gem['quality']}" if gem.get("quality") else "") if gem.get("level", 1) > 1 else "") + (" (corrupted)" if gem.get("corrupted") else "")


def the_rest(x: dict, rows: list[dict]) -> list[str]:
    """What the links leave out of a loadout: its cost, its catalysts and its gems. x: as make_build.plan_of() has it. rows: set_price.whole(x)."""
    known = [r for r in rows if r["div"] is not None]
    low, high = (sum(r.get(k, r["div"]) for r in known) for k in ("low", "high"))
    unknown = list(dict.fromkeys(r["what"] for r in rows if r["div"] is None and not r.get("plain")))
    out = [f"Cost of the whole set, by saved asks: about {sum(r['div'] for r in known):,.0f} div ({low:,.0f} to {high:,.0f})" + (f", and no price is saved for {', '.join(unknown)}" if unknown else "")
           + ". What is owned counts as nothing, and skill gems aren't in it."]
    if quality := [f"{found[0]} on {slot}" + (f" ({found[1]}%)" if found[1] else "") for slot, raw in x["items"].items() if isinstance(raw, str) and (found := affix_check.catalyst_of(raw))]:
        out.append(f"Catalysts: {', '.join(quality)}.")
    cost = {r["what"]: r["div"] for r in known}
    groups = []
    for g in x["skills"]:
        main, *supports = g["gems"]
        named = [in_words(s) + (f" ({cost[n]:.3g} div)" if (cost.get(n := s if isinstance(s, str) else s["name"]) or 0) >= 1 else "") for s in supports]
        if supports or not g.get("from"):
            groups.append((f"for {in_words(main)}, which {g['from']} gives" if g.get("from") else in_words(main)) + (": " + ", ".join(named) if named else ""))
    if groups:
        out += ["Gems:", *(f"- {g}" for g in groups)]
    return out


RENAMED = re.compile(r"Rune(forged|mastered) ")     # a unique on such a base is another copy than the plain one


def in_stock(item: dict) -> dict | None:
    """The owned item the plan means, rares too."""
    return owned.piece(item["name"], item["base"], item["rarity"], item["explicit"]) if item["rarity"] in ("UNIQUE", "RARE") else None


def second_copy(name: str, league: str) -> str:
    """A link to any copy of a unique that is owned, but worn by another character."""
    return tl.link(tl.build(tl.parser().parse_args([name, "--any-roll", "--league", league]))[0], league)


UNCHECKED = "**This build has not been checked:"


def now_checked(folder: Path) -> list[str]:
    """Takes that line out of the lists beside a build that has its receipt now, and names them."""
    done = []
    for file in folder.glob("*.md"):
        text = file.read_text(encoding="utf-8")
        if text.startswith("# Shopping list: ") and UNCHECKED in text:
            file.write_text("\n".join(x for x in text.split("\n") if not x.startswith(UNCHECKED)).replace("\n\n\n", "\n\n", 1), encoding="utf-8")
            done.append(file.name)
    return done


def write_list(path: Path, build: Path, league: str, todo: list[dict], entries: list[dict], planner: Planner,
               unchecked: str | None = None, sets: dict[str, tuple[dict, list[dict]]] | None = None) -> int:
    """sets: {loadout: (it as a plan, set_price.whole() of it)} of those whose cost and gems the list names."""
    import set_price
    prices = price_table()
    by_id = {id(e): e for e in entries}
    bad = 0
    out = [f"# Shopping list: {build.stem}", "",
           f"{league}, instant buyout, cheapest first. Links are built from the game's item and mod data; no searches were made: a price is what copies like the plan's asked when last saved, and the poorer ones a link allows ask less.",
           "If a link shows nothing worth buying, use its looser version."
           + ("" if any(s.get("weak") for s in todo) else " Every rare link, the looser one too, keeps resistances capped with the runes named. A unique with any roll can be a few points short."),
           "The links ask for about two thirds of the plan's damage rolls, so a set of the cheapest copies does less damage than the plan. Put what you find in Path of Building before you buy it.",
           "A link can ask a rare for a resistance the plan has on another piece: that is what keeps the poorest set at the resistance named below.", ""]
    if unchecked:
        out[2:2] = [f"{UNCHECKED} {unchecked}.**", ""]
    for s in todo:
        out += [f"## {s['title']}", ""]
        if s.get("got"):
            low = {k: min(m[k] for m in s["got"].values()) for k in RES}
            levels = f"every level from {min(s['got'])} to {max(s['got'])}" if len(s["got"]) > 1 else f"level {s['level']}"
            out += [f"With the poorest copies the links allow and their runes, at {levels}: at least " + ", ".join(f"{low[k]:.0f} {k.removesuffix('_res')}" for k in RES)
                    + " resistance" + (f", {s['got'][s['level']]['chaos_res']:.0f} chaos resistance, {s['got'][s['level']]['rarity']:.0f}% increased item rarity" if s["level"] > 65 else "") + ".", ""]
            for (n, k), v in s["short"].items():
                out += [f"**Short of {v:.0f} {NAMES[k]} at level {n}.**", ""]
            weak = [(k, sorted(n for n, x in s["weak"] if x == k)) for k in RES]
            for levels in dict.fromkeys(tuple(n) for _, n in weak if n):
                names = ", ".join(k.removesuffix("_res") for k, n in weak if tuple(n) == levels)
                out += [f"The plan itself has less than 75% {names} resistance at level {', '.join(map(str, levels))}, whatever you buy.", ""]
            bad += bool(s["short"])
        kept = []
        x, rows = (sets or {}).get(s["title"], ({}, []))
        cost = {r["slot"]: f". The plan's copy: about {set_price.words(r)}" for r in reversed(rows) if r["div"] and not r.get("least")}   # the item stands before its runes
        for e in entries:
            if e["stage"] != s["title"]:
                continue
            if "first" in e:
                first = by_id[e["first"]]
                if put := new_runes(e, entries):
                    out.append(f"- {e['slot']}: {e['item']['name'] if e['item']['rarity'] == 'UNIQUE' else e['item']['base']}: keep it, and {put}")
                if first["stage"] != s["title"]:
                    kept.append(f"{e['item']['name'] if e['item']['rarity'] == 'UNIQUE' else e['item']['base']} ({first['stage']})")
                continue
            if (mine := in_stock(e["item"])) and not other_lines(mine, e["item"]) and has_all(mine, e["item"]):
                rare = e["item"]["rarity"] != "UNIQUE"
                out.append(f"- {e['slot']}: {e['item']['name']}{', ' + mine['base'] if rare or RENAMED.match(mine['base']) else ''}"
                           + (f" x{e['copies']}" if e.get("copies", 1) > 1 else "") + f": {when(e)}nothing to buy, {owned.says(mine)}"
                           + (f" ([a second one]({second_copy(e['item']['name'], league)}), so that character keeps it)" if mine["worn_by"] and not rare else "")
                           + (f" ({'; '.join(mine['mods'][:4])})" if mine["mods"] else "")
                           + (f". Runes the plan has in it: {in_it(e['item'])}" if e["item"]["runes"] else "") + ("" if set(e["item"]["rune_lines"]) <= set(mine["mods"]) else by_hand(e["item"], e["slot"])))
                continue
            try:
                if "links" not in e or "short" in e:
                    raise tl.NotFound(e.get("short") or "; ".join(e["warn"]))
                out.append("- " + entry_line(e, planner, league) + cost.get(e["slot"], ""))
                if mine:
                    out.append(f"  - A copy is {owned.says(mine)}, but without what the plan wants: {'; '.join(other_lines(mine, e['item'])) or 'its corruption'}")
            except tl.NotFound as x:
                bad += 1
                out.append(f"- {e['slot']}: {e['item']['name']}: **no link**, {x}")
        runes: dict[str, int] = {}
        for e in entries:
            if e["stage"] == s["title"] and "first" not in e:
                for r, n in rune_names(e).items():
                    runes[r] = runes.get(r, 0) + n
        if runes:
            out += ["", "Runes to buy (add missing sockets with an Artificer's Orb): "
                    + ", ".join(f"{n}x {r}" + (f" ({prices[r]:.2g} ex each)" if r in prices else "") for r, n in runes.items()) + "."]
        if rows:
            out += ["", *the_rest(x, rows)]
        if kept:
            out += ["", "Already bought: " + ", ".join(dict.fromkeys(kept)) + "."]
        out.append("")
    path.write_text("\n".join(out), encoding="utf-8")
    return bad


def other_lines(mine: dict, wanted: dict) -> list[str]:
    """The planned lines the owned copy of a unique doesn't have at all (its rolls aside): Heart of the Well, Mageblood and others draw theirs from a pool."""
    have = {tl.shape(m) for m in mine["mods"]}
    return [m for m in wanted["explicit"] if tl.shape(m) not in have] if have else []


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("build")
    p.add_argument("--out", required=True, help="Markdown file to write")
    p.add_argument("--loadout", action="append", default=[])
    p.add_argument("--league")
    p.add_argument("--from", dest="start", action="append", default=[], metavar="LOADOUT=LEVEL",
                   help="level the stage's gear must be wearable at, instead of the level after the last stage")
    p.add_argument("--timeline", help="in-game .build file: takes each item's levels from it and checks resistances at every level")
    p.add_argument("--unchecked", metavar="WHY", help="make the list for a build without a receipt; the list says so")
    args = p.parse_args()
    build = Path(args.build).resolve()
    receipt.require([build], args.unchecked)
    obtainable.warn(build)
    root = ET.parse(build).getroot()
    planner = Planner()
    todo = stages(root, args.loadout)
    if not todo:
        raise SystemExit('no loadouts with "lvl N" in the name')
    for title, level in (x.rsplit("=", 1) for x in args.start):
        if title not in [s["title"] for s in todo]:
            raise SystemExit(f'--from: no planned loadout called "{title}"')
        next(s for s in todo if s["title"] == title)["start"] = int(level)
    specs = {x.get("title"): x for x in root.find("Tree").findall("Spec")}
    configs = {x.get("title"): x for x in root.find("Config").findall("ConfigSet")}
    for s in todo:
        chosen = configs.get(s["title"])
        s["penalty"] = next((float(x.get("number")) for x in (chosen if chosen is not None else ()) if x.get("name") == "resistancePenalty"), -60.0)
        s["items"] = slot_items(root, s["title"])
        s["alloc"] = [int(x) for x in (specs[s["title"]].get("nodes") or "").split(",") if x]
    entries: list[dict] = []
    seen: dict[str, dict] = {}
    late: dict[int, int] = {}

    def enter(s: dict, slot: str, raw: str, copies: dict[str, int], **more) -> None:
        """Add an item; one that repeats an earlier item points to it, so each gets one link. A unique with other random lines
        (Morior Invictus) is another copy to buy; one with other rolls of the same lines isn't, save a whole skill level
        more (Prism of Belief +3 after +2), which is the dear part."""
        item = parse(raw, planner.bases)
        entry = {"stage": s["title"], "slot": slot, "item": item, "raw": raw, "cap": s["start"], "warn": [], "floor": {}, "runes": {}, **more}
        entries.append(entry)
        fixed = (planner.fixed_shapes(item["name"]) or set()) if item["rarity"] == "UNIQUE" and tl.unique_rolls(item["name"]) else set()
        key = json.dumps([item["rarity"], slot if item["rarity"] == "RARE" else "", item["name"] if item["rarity"] == "UNIQUE" else "", item["base"],
                          sorted(y for x in item["explicit"] if (y := x if LEVELS.search(x) else tl.shape(x)) not in fixed) if fixed else sorted(item["explicit"])])
        copies[key] = copies.get(key, 0) + 1
        first = seen.get(key)
        if first and (first["stage"] != s["title"] or item["rarity"] != "RARE"):
            first["copies"] = max(first["copies"], copies[key])
            entry["first"] = id(first)
            for k in ("stages", "windows"):  # worn again later: the first one carries it
                if k in more and first["slot"] == slot:
                    first.setdefault("later", []).append({k: more[k], "raw": raw})
                    first[k] = sorted([*first[k], *more[k]])
                    entry[k] = []
        else:
            entry["copies"] = 1
            seen[key] = entry
    if args.timeline:
        worn_items, late = timeline(Path(args.timeline), todo, planner.bases)
        copies: dict[str, dict[str, int]] = {}
        order = {x: i for i, x in enumerate(GEAR)}
        for x in sorted(worn_items, key=lambda x: (order.get(x["slot"], 99), x["windows"])):
            since = x["windows"][0][0]
            s = next(s for s in todo if since <= s["level"])
            enter(s, x["slot"], x["raw"], copies.setdefault(s["title"], {}), cap=since, windows=x["windows"])
        for s in todo:  # tree jewels aren't in the .build's slots
            for slot, raw in s["items"]:
                if slot not in GEAR:
                    enter(s, slot, raw, copies.setdefault(s["title"], {}), windows=[(s["start"], s["level"])])
    else:
        for i, s in enumerate(todo):
            count: dict[str, int] = {}
            for slot, raw in s["items"]:
                enter(s, slot, raw, count, stages=[i])

    def study(s: dict) -> None:
        with Pob() as pob:
            pob.load(build)
            pob.loadout(s["title"], level=s["level"])
            for e in entries:
                if e["stage"] != s["title"] or "first" in e:
                    continue
                item = e["item"]
                e["kind"] = kind = {"UNIQUE": "unique", "RARE": "rare"}.get(item["rarity"], "plain")
                try:
                    # A weapon sets most of the damage, so it is an upgrade within the stage: the last stage's lasts until it can be worn.
                    if kind == "rare" and not late and planner.category(item["base"]).startswith("weapon.") and item["req"] > s["start"]:
                        e["cap"] = s["level"]
                        e["warn"].append(f"an upgrade for later in the stage; keep your current {item['base'].split()[-1].lower()} until you can wear it")
                    e.update(planner.plain(item, e["cap"]) if kind == "plain" else getattr(planner, kind)(pob, e["slot"], item, e["cap"]))
                except (tl.NotFound, PobError, KeyError) as x:
                    e["warn"].append(f"no search: {str(x).splitlines()[0]}")
                    continue
                if e.get("need", 0) > e["cap"]:
                    e["warn"].append(f"needs level {e['need']}, but is planned from {e['cap']}")
                if e["lost"]:
                    e["warn"].append("not searchable: " + "; ".join(e["lost"]))

    with ThreadPoolExecutor(max(1, min(4, os.cpu_count() or 1))) as pool:
        list(pool.map(study, todo))
    made = [e for e in entries if "job" in e]
    rares = [e for e in made if e["kind"] == "rare" and e["slot"] in GEAR and not e["slot"].startswith("Weapon")]
    if rares:
        with Pob() as pob:
            pob.load(build)
            prove(Checks(pob, todo, entries, late), rares, planner)
    checked = {id(e) for e in rares}
    for e in made:
        e["last"] = last_level(e, todo)
        if id(e) not in checked and not e["slot"].startswith("Weapon"):
            e["counted"] = planner.counted_on(e["item"])
        e["job"]["change"] = is_changed(e)
        if holes := 0 if e["job"].get("change") else max(e["job"].get("sockets", 0), len(e["item"]["runes"]), sum(e["runes"].values())):
            e["job"]["sockets"] = holes
        (rare_links if e["kind"] == "rare" else item_links)(e, planner)
    league = args.league or planner.leagues[0]
    import make_build
    import set_price
    late_on = {s["title"] for s in todo if s["level"] >= build_stages.MAPS}   # before maps the saved asks say little: they are of finished gear
    sets = {x["name"]: (x, set_price.whole(x)) for x in make_build.plan_of(build)["loadouts"] if x["name"] in late_on}
    bad = write_list(Path(args.out), build, league, todo, entries, planner, args.unchecked if receipt.problem(build) else None, sets)
    for s in todo:
        low = "/".join(f"{min(m[k] for m in s['got'].values()):.0f}" for k in RES) if s.get("got") else "no rares"
        print(f"{s['title']}: poorest allowed copies give at least fire/cold/lightning {low}" + (f"; SHORT {s['short']}" if s.get("short") else ""))
        for e in entries:
            if e["stage"] == s["title"] and e["warn"]:
                print(f"  {e['slot']} ({e['item']['name']}): " + "; ".join(e["warn"]))
    print(f"{args.out}" + (f": {bad} problem(s), fix them before sending" if bad else ": every link checked"))
    return 1 if bad else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
