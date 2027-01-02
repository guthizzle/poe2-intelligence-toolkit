#!/usr/bin/env python3
"""Make the gear a build needs to prove an idea: legal rares on real bases, from the database, with sensible rolls. No trade search and no shopping list.

  python tools/make_gear.py --build <build.xml> --loadout "<name>" [--grade rich] [--free "Ring 1, Belt"] [--want "+# to Level of all Projectile Skills"] [-o <copy.xml>]
  python tools/make_gear.py --class Mercenary --level 90 --weapon Crossbow --want "+# to Level of all Projectile Skills" --want "increased Attack Speed" [--need "chaos_res=50"]
  python tools/make_gear.py --grades          how good each grade's gear is, and what such pieces ask

From Python: gear_for(needs) works from wishes alone, without Path of Building, in a second. gear_for_build(file, loadout) empties the free slots of a build, reads what its tree, gems
and kept items give, measures what every modifier does there, and makes what is missing. Both give the same answer, ready for make_build.py: {"items": {slot: {"base", "mods", "runes",
"level"}}, "lines", "targets", "refused", "says"}. The same needs always make the same gear.

needs: {"class", "level", "want": [line or {"line", "slot", "least", "weight"}], most wanted first. A line is written as on the item, with # for its number
        "need": {"fire_res": 75, ...}     what the whole set must reach; fire, cold and lightning 75, chaos 50 and rarity 100 from maps on when left out (0 for none)
        "have": {"fire_res": 20, ...}     what tree, quests and the rest give, before the map penalty is counted once more; from the class and level when left out
        "keep": {"Belt": "Headhunter", "Ring 1": "<whole item text>"}, "free": [slots]   free: every armour and jewellery slot that isn't kept, when left out
        "weapon", "offhand": "Crossbow", "Focus"    the kind, for a weapon to be made. "skill": "<name>" finds it instead
        "jewels": 2, "grade": "rich", "anoint": "<notable>", "extra": ["desecrated", "crafted"]    lines only a bone or an essence gives are left out by default
        "life": 20000     effective life to reach first, with a build; the owner's least for a finished one when left out
        "defence": ["evasion"]}     which defences the armour has; what the class wears when left out

It refuses by name what can't exist: a line no such item rolls, a roll above the best, an anointment without a recipe. A target that can't be met is said with what it is short of. What it makes
is a proof that such gear can exist, not a plan to buy: gear_search.py looks further, and --price gives a rough cost where the saved listings can tell.
"""
from __future__ import annotations

import argparse
import functools
import json
import math
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import affix_check  # noqa: E402
import build_stages  # noqa: E402
import builds  # noqa: E402
import craft_rules  # noqa: E402
import db  # noqa: E402
import gear_fit  # noqa: E402
import gear_search  # noqa: E402
import make_build  # noqa: E402
import mana_fix  # noqa: E402
import obtainable  # noqa: E402
import res_runes  # noqa: E402
import shopping_list  # noqa: E402
import skill_test  # noqa: E402
import trade_link  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MODS = ROOT / "data/item-mods/mods.jsonl"
KINDS = {"Helmet": "Helmet", "Body Armour": "Body Armour", "Gloves": "Gloves", "Boots": "Boots", "Amulet": "Amulet", "Ring 1": "Ring", "Ring 2": "Ring", "Belt": "Belt"}
PLAIN_QUALITY = ("Ring", "Amulet", "Belt", "Jewel", "Quiver")     # no quality but a catalyst's, which a draft goes without
ARMOUR = ("Helmet", "Body Armour", "Gloves", "Boots")
DEFENCES = {"str": "armour", "dex": "evasion", "int": "energy_shield"}
TARGETS = {"fire_res": 75.0, "cold_res": 75.0, "lightning_res": 75.0, "chaos_res": 50.0, "rarity": 100.0}   # the owner's, for maps [owner rules]; before maps only the first three
LATER = ("chaos_res", "rarity")
WISH = 10.0          # what the line wanted most is worth; each next one FADE of it
FADE = 0.82
FILL = {r"to maximum Life$": 2.5, r"increased Movement Speed$": 8.0, r"increased (?:Armour|Evasion|Energy Shield|maximum Energy Shield)": 1.2, r"to (?:maximum )?(?:Armour|Evasion Rating|Energy Shield)$": 0.8,
        r"% increased (?:Physical|Spell) Damage$": 2.0, r"^Adds \S+ to \S+ \w+ Damage(?: to Attacks)?$": 1.5, r"% increased (?:Attack|Cast) Speed$": 1.5, r"% increased Critical Hit Chance(?: for Spells)?$": 1.0,
        r"^\+\S+ to (?:Strength|Dexterity|Intelligence|all Attributes)$": 0.5, r"(?:Life|Mana) Regeneration|to Stun Threshold$": 0.3}   # what an item without a wish gets
PLAIN_RUNE, RES_RUNE = 0.5, -4.0   # a defence rune fills a socket; a resistance rune only where a target needs it (the owner, 2027-01-01)
NAME = "Made For The Draft"
KALANDRA = "Kalandra's Touch"


class Impossible(Exception):
    pass


@functools.lru_cache(None)
def grades() -> dict[str, dict]:
    rows = {r["id"]: dict(r) for r in map(dict, _rows("select * from gear_grade order by rowid"))}
    for r in _rows("select grade, tier from gear_grade_line order by grade, n"):
        rows[r["grade"]].setdefault("tiers", []).append(r["tier"])
    return rows


def _rows(sql: str, args: tuple = ()) -> list[dict]:
    found = db.game().execute(sql, args)
    names = [x[0] for x in found.description]
    return [dict(zip(names, r)) for r in found]


def item_level(level: int) -> int:
    """The highest item level whose modifiers a character of this level can wear: a modifier asks for 80% of its own."""
    return max(1, min(82, 5 * (level + 1) // 4))


@functools.lru_cache(None)
def rollable(pool: str, ilvl: int, extra: tuple[str, ...] = ()) -> tuple[dict, ...]:
    """Every modifier this kind of item can roll at this item level, each with its "tier" there: 1 is the best. Those of a bone or an essence have "once" and no tier."""
    out, steps = [], {}
    for m in db.rows(MODS):
        jewel = m["domain"] == "misc" and pool.startswith("jewels-")
        if (m["domain"] == "item" or jewel) and m["generation_type"] in ("prefix", "suffix") and m["ilvl"] <= ilvl and pool in (m["pools"] or []):
            weight = (m.get("weight_in_pool") or {}).get(pool)
            if weight is None or weight > 0:
                steps.setdefault((m["generation_type"], m["family"]), []).append(m)
    for family in steps.values():
        for tier, m in enumerate(sorted(family, key=lambda x: (-x["ilvl"], x["id"])), 1):
            out.append({**m, "tier": tier, "once": ""})
    if extra:
        known = {m["id"] for m in out}
        for m in _with_extra(ilvl, "desecrated" in extra, "crafted" in extra).families.get(pool, []):
            if m["id"] not in known and (m.get("crafted") or m["domain"] == "desecrated"):
                out.append({**m, "tier": 0, "once": "crafted" if m.get("crafted") else "desecrated"})
    return tuple(out)


@functools.lru_cache(None)
def _with_extra(ilvl: int, desecrated: bool, crafted: bool) -> gear_search.Rares:
    return gear_search.Rares(ilvl, desecrated=desecrated, crafted=crafted)


def attributes_of(class_name: str) -> dict[str, int]:
    classes = make_build.tree_data()["classes"]
    found = next((c for c in (classes if isinstance(classes, list) else classes.values()) if c["name"].lower() == class_name.lower()), None)
    if not found:
        raise Impossible(f"no class is called {class_name!r}")
    return {k: found[f"base_{k}"] for k in DEFENCES}


def kinds_of(needs: dict) -> dict[str, str]:
    """{slot: the kind of item} of the slots to fill."""
    keep = needs.get("keep") or {}
    slots = dict(KINDS)
    weapon = needs.get("weapon") or (skill_test.weapons_for(needs["skill"]) or [""])[0] if needs.get("skill") or needs.get("weapon") else ""
    slots |= {"Weapon 1": weapon} if weapon else {}
    slots |= {"Weapon 2": needs["offhand"]} if needs.get("offhand") else {}
    slots |= {f"Jewel {n}": "Jewel" for n in (needs["jewels"] if isinstance(needs.get("jewels"), list) else range(1, (needs.get("jewels") or 0) + 1))}
    free = needs.get("free")
    if free is not None and (odd := [s for s in free if s not in slots]):
        raise Impossible(f"{', '.join(odd)}: say which kind of item goes there (weapon, offhand, jewels)" if odd[0].startswith(("Weapon", "Jewel")) else f"no slot is called {', '.join(odd)}; they are {', '.join(slots)}")
    return {s: k for s, k in slots.items() if s not in keep and (free is None or s in free)}


def bases_for(kind: str, needs: dict, level: int) -> list[dict]:
    """The bases to choose from: the best the level can wear, of the defences the class has. For jewellery, every base it can wear."""
    own = attributes_of(needs["class"])
    top = [k for k, v in own.items() if v == max(own.values())]
    wanted = set(needs.get("defence") or [DEFENCES[k] for k in top])
    rows = [b for b in _with_extra(82, False, False).bases.values() if b["item_class"] == kind and b["drop_level"] <= level and (b["requirements"] or {}).get("level", 0) <= level
            and rollable(b["mod_pool"], 82) and not b["name"].startswith(("Runeforged", "Runemastered"))]
    if kind in ("Ring", "Amulet", "Belt", "Jewel", "Quiver"):
        return sorted(rows, key=lambda b: (-b["drop_level"], b["name"]))
    pools: dict[str, list[dict]] = {}
    for b in rows:
        has = {d for d in DEFENCES.values() if b["properties"].get(d)}
        if kind in ARMOUR and not (has and has <= wanted):
            continue
        pools.setdefault(b["mod_pool"], []).append(b)
    best = [sorted(x, key=lambda b: (-b["drop_level"], b["name"]))[:1 if kind in ARMOUR else 3] for x in pools.values()]
    return sorted((b for x in best for b in x), key=lambda b: (-sum(bool(b["properties"].get(d)) for d in DEFENCES.values()), -b["drop_level"], b["name"]))


def wish(x: str | dict) -> dict:
    return {"line": x} if isinstance(x, str) else dict(x)


@functools.lru_cache(None)
def shape(text: str) -> str:
    return trade_link.shape(text).lower().lstrip("+")


def says(line: str, text: str) -> bool:
    """Whether a modifier's text has the wished line: written out with # for its number, or a part of it."""
    return any(shape(line) in shape(part) for part in text.split("\n"))


@functools.lru_cache(None)
def rolled(text: str, best: bool = False) -> tuple[str, ...]:
    """The modifier's lines at the middle of each range, or at its top. A whole number stays whole: no item adds 2.5 damage."""
    def one(m: re.Match) -> str:
        low, high = float(m[1]), float(m[2])
        at = max(low, high, key=abs) if best else (low + high) / 2
        return f"{at:.2f}".rstrip("0").rstrip(".") if "." in m[1] + m[2] else str(int(at))
    return tuple(trade_link.RANGE.sub(one, text).split("\n"))


@functools.lru_cache(None)
def number(text: str, best: bool) -> float:
    found = [abs(float(x)) for x in re.findall(r"\d+(?:\.\d+)?", " ".join(rolled(text, best)))]
    return sum(found) / len(found) if found else 1.0


def refusals(wishes: list[dict], kinds: dict[str, str], bases: dict[str, list[dict]], ilvl: int, extra: tuple[str, ...]) -> list[str]:
    """Why a wish can't be had, a line for each; "" stays out. What a bone or an essence would give is said."""
    out = []
    for w in wishes:
        slots = [s for s in kinds if w.get("slot") in (None, s)]
        if not slots:
            out.append(f"{w['line']}: {w['slot']} isn't a slot to fill")
            continue
        fits = lambda more, at=ilvl: [(s, m) for s in slots for p in {b["mod_pool"] for b in bases[s]} for m in rollable(p, at, more) if says(w["line"], m["text"])]  # noqa: E731
        if not (found := fits(extra)):
            other = sorted({m["once"] for _, m in fits(("desecrated", "crafted"))} - {""})
            later = fits((), 82)
            where = f" on {w['slot']}" if w.get("slot") else " in any slot to fill"
            out.append(f"{w['line']}: no rare{where} rolls it" + (f" below item level {min(m['ilvl'] for _, m in later)}" if later else f" by itself; a {' or '.join({'desecrated': 'bone', 'crafted': 'n essence'}[x] for x in other)} gives it (extra)".replace("a n ", "an ") if other else ""))
        elif w.get("least") and (most := max(number(m["text"], True) for _, m in found)) < w["least"]:
            out.append(f"{w['line']}: {w['least']:g} is above the best roll here, {most:g}")
    return out


def gives(lines: tuple[str, ...], keys: tuple[str, ...]) -> tuple[float, ...]:
    got = _gives(lines)
    return tuple(got[k] for k in keys)


@functools.lru_cache(None)
def _gives(lines: tuple[str, ...]) -> dict[str, float]:
    return shopping_list.gives(list(lines))


def clean(raw: str) -> list[str]:
    """The lines of an item's text, without PoB's marks."""
    return [re.sub(r"\{[^}]*\}", "", x).strip() for x in raw.splitlines()]


def kept_lines(name_or_text: str) -> list[str]:
    """What a kept item gives: a unique by its name, at middle rolls, or a whole item text."""
    if "\n" in name_or_text:
        return clean(name_or_text)
    found = trade_link.unique(name_or_text)
    if not found:
        raise Impossible(f"no unique is called {name_or_text!r}: write a kept rare's whole text")
    return [x for line in (*found[0]["implicit"], *found[0]["explicit"]) for x in rolled(line)]


@functools.lru_cache(None)
def runes_for(item_class: str, class_name: str, level: int) -> tuple[tuple[str, str, tuple[str, ...]], ...]:
    """(name, the kind it is worn once of, what it gives) of every rune this item takes at this level, the best of each size only."""
    best: dict[tuple, tuple] = {}
    for r in _rows("select name, target, coalesce(wear_limit, '') once, coalesce(level, 0) level, grants from socketable where obtainable != 'no' order by name"):
        if r["level"] > level or "destroys the item" in r["grants"] or "do not apply" in r["grants"] or not craft_rules.socket_fits(r["target"], item_class, class_name):
            continue
        key = re.sub(r"\d+(?:\.\d+)?", "#", r["grants"])
        row = (r["level"], sum(map(float, re.findall(r"\d+(?:\.\d+)?", r["grants"])))), r["name"], r["once"] and (r["once"].removeprefix("1").strip() or r["name"]), tuple(re.split(r"\n| / ", r["grants"]))
        if key not in best or row[0] > best[key][0]:
            best[key] = row
    return tuple(sorted(x[1:] for x in best.values()))


@functools.lru_cache(None)
def _book():
    import prices
    return prices.Book()


@functools.lru_cache(None)
def rune_asks(name: str) -> float:
    """What a rune costs in divines; 0 when no price is saved, which the cost says."""
    return (obtainable.rune_price(_book(), name) or (0.0,))[0] or 0.0


def defaults(needs: dict) -> tuple[dict[str, float], dict[str, float]]:
    """(what the set must reach, what the character has without the gear)."""
    level = needs["level"]
    in_maps = level >= build_stages.MAPS
    want = {k: v for k, v in TARGETS.items() if in_maps or k not in LATER} | {k: float(v) for k, v in (needs.get("need") or {}).items()}
    if odd := [k for k in want if k not in shopping_list.NEEDS]:
        raise Impossible(f"need: {', '.join(odd)} isn't one of {', '.join(shopping_list.NEEDS)}")
    have = needs.get("have")
    if have is None:
        loss = abs(build_stages.penalty(level))
        have = {k: -float(loss) for k in ("fire_res", "cold_res", "lightning_res")} | {k: float(v) for k, v in attributes_of(needs["class"]).items()}
    return {k: v for k, v in want.items() if v}, have


def checked(needs: dict) -> dict:
    """The needs with what is left out filled in, and refused when they make no sense."""
    if odd := set(needs) - {"class", "level", "want", "need", "have", "keep", "free", "weapon", "offhand", "skill", "jewels", "grade", "anoint", "extra", "defence", "life", "worth"}:
        raise Impossible(f"unknown: {', '.join(sorted(odd))}")
    if not needs.get("class") or not needs.get("level"):
        raise Impossible("say the class and the level")
    grade = needs.get("grade") or ("rich" if needs["level"] >= build_stages.MAPS else "found")
    if grade not in grades():
        raise Impossible(f"no grade is called {grade!r}; they are {', '.join(grades())}")
    return {**needs, "level": int(needs["level"]), "grade": grade, "want": [wish(w) for w in needs.get("want") or []], "extra": tuple(needs.get("extra") or ())}


def worths(needs: dict, wishes: list[dict]) -> list[tuple[dict, float]]:
    return [(w, float(w.get("weight") or WISH * FADE ** i)) for i, w in enumerate(wishes)]


def gear_for(needs: dict) -> dict:
    """The gear for these needs (see the top of this file)."""
    return answer(solved(needs))


@dataclass
class Made:
    needs: dict
    fit: gear_fit.Fit
    keys: tuple[str, ...]
    want: dict[str, float]
    refused: list[str]
    notable: str
    copied: bool            # Ring 2 is a Kalandra's Touch
    ilvl: int
    best_rolls: bool


def solved(needs: dict) -> Made:
    """"worth" in the needs: {(slot, modifier id) or (slot, base name) or (slot, rune): number}, which gear_for_build measured."""
    needs = checked(needs)
    level, grade, extra, keep = needs["level"], grades()[needs["grade"]], needs["extra"], needs.get("keep") or {}
    ilvl, top_rolls, measured = item_level(level), needs["grade"] == "best", needs.get("worth")
    want, have = defaults(needs)
    keys = tuple(want)
    kinds = kinds_of(needs)
    bases = {s: bases_for(k, needs, level) for s, k in kinds.items()}
    if empty := [f"{s} ({kinds[s]})" for s, b in bases.items() if not b]:
        raise Impossible(f"no base for {', '.join(empty)} at level {level}")
    refused = refusals(needs["want"], kinds, bases, ilvl, extra)
    if (notable := needs.get("anoint")) and ("Amulet" not in kinds or notable not in gear_search.anointable()):
        refused.append(f"anoint {notable}: " + ("no recipe gives it" if "Amulet" in kinds else "the amulet is kept"))
        notable = ""
    wishes = worths(needs, needs["want"])

    def asked_of(slot: str, text: str) -> float:
        return sum(v for w, v in wishes if w.get("slot") in (None, slot) and says(w["line"], text) and number(text, True) >= (w.get("least") or 0))

    def worth_of(slot: str, text: str, key: str) -> float:
        return measured.get((slot, key), 0.0) if measured is not None else next((v for p, v in FILL.items() if re.search(p, text, re.M)), 0.0)

    def line(slot: str, pool: str, m: dict) -> gear_fit.Line | None:
        tops = [x for x in rollable(pool, ilvl, extra) if x["family"] == m["family"] and x["generation_type"] == m["generation_type"]]
        first = next((x for x in tops if x["tier"] == 1), m)
        adds = gives(rolled(m["text"], top_rolls), keys)
        share = number(m["text"], top_rolls) / (number(first["text"], top_rolls) or 1)
        asked = asked_of(slot, m["text"]) * share
        worth = asked + share * worth_of(slot, m["text"], m["id"] if measured is None or (slot, m["id"]) in measured else first["id"])
        return gear_fit.Line(m["id"], m["generation_type"], frozenset(m["groups"]), m["tier"], adds, worth, asked, m["once"], m) if worth > 0 or any(a > 0 for a in adds) else None

    def made(slot: str, b: dict) -> gear_fit.Base:
        own = tuple(x for i in b["implicits"] or [] for x in rolled(i["text"], top_rolls))
        most = 2 if b["item_class"] == "Jewel" else 3
        more = gear_search.more_allowed(b)
        rows = [line(slot, b["mod_pool"], m) for m in rollable(b["mod_pool"], ilvl, extra) if m["tier"] <= max(grade["tiers"])]
        runes = []
        plain = res_runes.defensive(b["item_class"], b["class_name"], level)
        for name, once, lines in runes_for(b["item_class"], b["class_name"], level):
            if grade["asks_to"] and rune_asks(name) > grade["asks_to"]:
                continue
            worth = (measured or {}).get((slot, name), 0.0) + sum(v for w, v in wishes if w.get("slot") in (None, slot) and any(says(w["line"], x) for x in lines)) * .5
            worth += RES_RUNE if name in res_runes.given() else PLAIN_RUNE if name in plain and measured is None else 0.0
            adds = gives(lines, keys)
            if (once and worth > PLAIN_RUNE or not once) and (worth > 0 or any(a > 0 for a in adds)):
                runes.append(gear_fit.Line(name, "rune", frozenset(), 0, adds, worth, once=once))
        worth = (measured or {}).get((slot, b["name"]), 0.0) + sum(v for w, v in wishes if any(says(w["line"], x) for x in own)) + (0.1 * sum(x["max"] if isinstance(x, dict) else x for d in DEFENCES.values() if (x := b["properties"].get(d))) / 100)
        return gear_fit.Base(b["name"], gives(own, keys), worth, tuple(x for x in rows if x), {k: most + more[k] for k in ("prefix", "suffix")}, tuple(runes), gear_search.sockets().get(b["name"], 0) if b["item_class"] != "Jewel" else 0)

    copied = bool(grade["best_ring"]) and {"Ring 1", "Ring 2"} <= set(kinds) and (trade_link.unique(KALANDRA)[0]["level"] or 0) <= level
    items = {s: gear_fit.Item([made(s, b) for b in bases[s]], tuple(grade["tiers"][:4] if kinds[s] == "Jewel" else grade["tiers"]), 2 if copied and s == "Ring 1" or any(KALANDRA in keep.get(r, "") for r in ("Ring 1", "Ring 2")) and s.startswith("Ring") else 1)
             for s in kinds if not (copied and s == "Ring 2")}
    start = [have.get(k, 0.0) + sum(gives(tuple(kept_lines(x)), keys)[i] for x in keep.values() if "have" not in needs) for i, k in enumerate(keys)]
    fit = gear_fit.Fit(items, start, [want[k] for k in keys])
    fit.solve()
    return Made(needs, fit, keys, want, refused, notable, copied, ilvl, top_rolls)


def plan_for(d: Made, x: gear_fit.Item) -> tuple[dict, list[gear_fit.Line]]:
    """(the item as make_build.py takes it, its modifiers in the order they are written)."""
    rows = sorted(x.lines, key=lambda r: (r.side != "prefix", r.tier, r.key))
    mods = [t for r in rows for t in rolled(r.row["text"], d.best_rolls)]
    return {"base": x.base.name, "mods": mods, "level": max([r.row["ilvl"] for r in rows] + [d.ilvl if not rows else 1]), **({"runes": [r.key for r in x.runes]} if x.runes else {})}, rows


def text_of(d: Made, slot: str) -> str:
    return whole_text(plan_for(d, d.fit.items[slot])[0], d.notable if slot == "Amulet" else "")


def answer(d: Made) -> dict:
    needs, fit, keys, want, refused, notable, copied, top_rolls = d.needs, d.fit, d.keys, d.want, d.refused, d.notable, d.copied, d.best_rolls
    out: dict = {"grade": needs["grade"], "items": {}, "lines": {}, "text": {}, "jewels": {}}
    for slot, x in fit.items.items():
        plan, rows = plan_for(d, x)
        out["lines"][slot] = [{"text": " / ".join(rolled(r.row["text"], top_rolls)), "modifier_id": r.key, "side": r.side, "tier": r.tier or None, **({"from": r.once} if r.once else {})} for r in rows]
        text = whole_text(plan, notable if slot == "Amulet" else "")
        out["text"][slot] = text
        out["items"][slot] = text if notable and slot == "Amulet" else plan
    if copied:
        out["items"]["Ring 2"] = {"unique": KALANDRA}
    out["jewels"] = {s: out["items"].pop(s) for s in [s for s in out["items"] if s.startswith("Jewel")]}
    out["items"] |= {s: x if "\n" in x else {"unique": x} for s, x in (needs.get("keep") or {}).items()}
    total = fit.total()
    out["targets"] = {k: {"want": want[k], "has": round(total[i], 1), "met": total[i] >= want[k] - 1e-9} for i, k in enumerate(keys)}
    got = [r.row["text"] for x in fit.items.values() for r in x.lines]
    runes = [t for x in fit.items.values() for r in x.runes for t in dict((n, ls) for n, _, ls in runes_for_slot(x, needs))[r.key]]
    implicits = [i["text"] for x in fit.items.values() for i in _with_extra(82, False, False).bases[x.base.name]["implicits"] or []]
    said = {r.partition(":")[0] for r in refused}
    out["left_out"] = [w["line"] for w in needs["want"] if w["line"] not in said and not any(says(w["line"], t) for t in (*got, *runes, *implicits))]
    out["refused"] = refused
    out["illegal"] = illegal(out["text"])
    return out


def runes_for_slot(x: gear_fit.Item, needs: dict) -> tuple:
    b = _with_extra(82, False, False).bases[x.base.name]
    return runes_for(b["item_class"], b["class_name"], needs["level"])


def whole_text(plan: dict, notable: str = "") -> str:
    """The item as the game and PoB write it."""
    b = _with_extra(82, False, False).bases[plan["base"]]
    runes = [f"{{enchant}}{{rune}}{t}" for r in plan.get("runes", []) for n, _, ls in runes_for(b["item_class"], b["class_name"], 100) if n == r for t in ls]
    top = [*([f"{{enchant}}Allocates {notable}"] if notable else []), *runes, *(t for i in b["implicits"] or [] for t in rolled(i["text"]))]
    return "\n".join(["Rarity: RARE", NAME, plan["base"], f"Item Level: {plan['level']}", *(["Quality: 20"] if b["item_class"] not in PLAIN_QUALITY else []), *([f"Sockets: {' '.join('S' for _ in plan['runes'])}"] if plan.get("runes") else []),
                      *(f"Rune: {r}" for r in plan.get("runes", [])), f"Implicits: {len(top)}", *top, *plan["mods"]])


def illegal(texts: dict[str, str]) -> list[str]:
    """What the item checks say against what was made: nothing, or this tool is wrong."""
    return [f"{slot}: {' '.join(map(str, x[1:]))}" for slot, raw in texts.items() for x in (*obtainable.check_item(raw), *affix_check.check_item(raw)) if x[0] == "FAIL"]


def told(r: dict) -> str:
    g = grades()[r["grade"]]
    out = [f"Gear of grade \"{r['grade']}\": {g['says']} ({g['basis']})"]
    for slot, x in {**r["items"], **r["jewels"]}.items():
        rows = r["lines"].get(slot)
        if rows is None:
            out.append(f"{slot}: {x.get('unique') if isinstance(x, dict) else clean(x)[1]}" + (" (a copy of the other ring)" if isinstance(x, dict) and x.get("unique") == KALANDRA and slot == "Ring 2" else " (kept)"))
            continue
        name = x["base"] if isinstance(x, dict) else clean(x)[2]
        runes = re.findall(r"^Rune: (.+)$", r["text"][slot], re.M)
        out.append(f"{slot}: {name}" + (f", with {' and '.join(runes)}" if runes else ""))
        out += [f"    {y['text']}  [{y['side']}, {'tier ' + str(y['tier']) if y['tier'] else y['from']}]" for y in rows]
    out.append("Targets: " + "; ".join(f"{k} {t['has']:g} of {t['want']:g}" + ("" if t["met"] else " SHORT") for k, t in r["targets"].items()))
    out += [f"CAN'T BE: {x}" for x in r["refused"]] + ([f"No room for: {', '.join(r['left_out'])}"] if r["left_out"] else []) + [f"ILLEGAL, this tool is wrong: {x}" for x in r["illegal"]]
    if r.get("after"):
        out.append("In this build: " + "; ".join(f"{k} {r['before'][k]:,g} -> {r['after'][k]:,g}" for k in ("dps", "ehp", "mana_a_second", "move")))
    if c := r.get("cost"):
        out.append(f"Rough cost of what is new: {c['div']:,g} div by asking prices of saved listings" + (f"; no price for {', '.join(c['unknown'])}" if c["unknown"] else ""))
    return "\n".join(out)


# --- with a build: what it has, and what each modifier does there ------------

ROUNDS = 2
PASSES = 6
LIFE = 0.5           # how much effective life counts beside damage, both by their share
UNDER = 3.0          # and how much more while it is under the owner's least for a finished build


def value(m: dict | None, life: float, lives_with: float = 0.0) -> float:
    """Damage, effective life and speed by their share, less what missing mana costs; effective life counts UNDER times as much below life.
    lives_with: the share of its mana the build was short of as it was saved, which a flask or kills cover. The targets are counted apart."""
    if not m:
        return -99.0
    short = max(0.0, shortfall(m) - lives_with)
    ehp = max(m["ehp"], 1)
    return math.log(max(m["dps"], 1)) + LIFE * (math.log(ehp) + (UNDER - 1) * math.log(min(ehp, life) / life if life else 1)) + 0.5 * math.log(max(m["move"], 0.1)) - short


def shortfall(m: dict) -> float:
    """The share of the mana a second it spends that nothing PoB counts gives back."""
    return min(1.0, max(0.0, -mana_fix.mana_net(m)) / m["mana_cost_ps"]) if m["mana_cost_ps"] else 0.0


def has(m: dict, key: str) -> float:
    return float(m.get(f"{key}_total", m.get(key, 0.0)))


def targets_of(needs: dict, m: dict) -> dict[str, float]:
    """The set's targets with what this build's gems and gear ask: attributes, and the Spirit it reserves."""
    asked = dict(needs.get("need") or {})
    asked |= {k: max(float(asked.get(k, 0)), float(m[f"req_{k}"])) for k in DEFENCES if m[f"req_{k}"]}
    asked["spirit"] = max(float(asked.get("spirit", 0)), m["spirit"] - m["spirit_unreserved"])
    return asked


def free_of(items: dict[str, str], free: list[str] | None) -> list[str]:
    """The slots to fill: those asked for, or every empty or rare one. A unique, a flask, a charm and a jewel stay unless asked for."""
    if free is not None:
        return free
    rare = lambda s: not items.get(s, "").strip() or items[s].startswith("Rarity: RARE")  # noqa: E731
    return [s for s in KINDS if rare(s)] + [s for s in ("Weapon 1", "Weapon 2") if items.get(s, "").startswith("Rarity: RARE")]


def kind_in(slot: str, items: dict[str, str], needs: dict) -> str:
    if said := needs.get({"Weapon 1": "weapon", "Weapon 2": "offhand"}.get(slot, "")):
        return said
    if slot.startswith("Jewel"):
        return "Jewel"
    lines = clean(items.get(slot, ""))
    base = _with_extra(82, False, False).bases.get(lines[2]) if len(lines) > 2 else None
    if not base:
        raise Impossible(f"{slot} is empty: say which kind goes there (weapon, offhand)")
    return base["item_class"]


def gear_for_build(build: str | Path, loadout: str | None, needs: dict | None = None) -> dict:
    """Gear for the free slots of a saved build. What is wanted comes from Path of Building: each modifier, base and rune is worth what it does for damage and effective life
    in this build. Lines under "want" count on top, and "need", "grade", "free", "extra", "anoint" and "defence" mean what they do in gear_for."""
    needs = dict(needs or {})
    w = mana_fix.Workers(min(os.cpu_count() or 2, 4), str(build), loadout, needs.get("level"))
    try:
        items = w.pobs[0].describe()["items"]
        first = w.base
        free = free_of(items, needs.get("free"))
        if not free:
            raise Impossible("no slot is empty or holds a rare; name what to fill with free")
        kinds = {s: KINDS.get(s) or kind_in(s, items, needs) for s in free}
        needs |= {"class": w.info["context"]["class"], "level": w.level, "free": free, "keep": {s: x for s, x in items.items() if s not in free and x.strip()},
                  "jewels": [s.split()[1] for s in free if s.startswith("Jewel")] or 0}
        needs |= {k: kinds[s] for s, k in (("Weapon 1", "weapon"), ("Weapon 2", "offhand")) if s in kinds}
        needs = checked(needs)
        keys = shopping_list.NEEDS
        life = float(needs.get("life", (builds.least("effective life") or 0) if needs["level"] >= gear_search.ENDGAME else 0))
        if "Amulet" in free and not needs.get("anoint") and (had := re.search(r"Allocates (.+)", items.get("Amulet", ""))) and had[1].strip() in gear_search.anointable():
            needs["anoint"] = had[1].strip()    # the build's own choice, unless another is asked for
        lives_with = shortfall(first) if any(items.get(s, "").strip() for s in free) else 0.0
        bare = w.pobs[0].swap(items=[{"slot": s, "raw": ""} for s in free])
        needs["have"] = {k: has(bare, k) for k in keys}
        bases = {s: bases_for(k, needs, needs["level"]) for s, k in kinds.items()}
        plain = lambda s, b: whole_text({"base": b["name"], "mods": [], "level": 1}, needs.get("anoint", "") if s == "Amulet" else "")  # noqa: E731
        on = {s: plain(s, b[0]) for s, b in bases.items() if b}
        best: tuple | None = None
        found = None

        def rank(m: dict | None, d: Made) -> float:
            """How good the whole set is: what PoB says, the wishes on it, and what the targets lack."""
            lack = sum(gear_fit.AT_ALL + gear_fit.SHORT * (v - has(m, k)) / v for k, v in asked(m).items() if has(m, k) < v - 0.5) if m else 0
            return WISH * value(m, life, lives_with) + sum(x.times * y.asked for x in d.fit.items.values() for y in x.lines) - lack

        def asked(m: dict) -> dict[str, float]:
            return {**defaults(needs)[0], **{k: v for k, v in targets_of(needs, m).items() if v}}

        def worn(d: Made) -> list[dict]:
            return [{"slot": s, "raw": text_of(d, s)} for s in d.fit.items] + ([{"slot": "Ring 2", "raw": copy_of}] if d.copied else [])
        copy_of = w.pobs[0].item_text(unique=KALANDRA)["raw"]
        for _ in range(ROUNDS):
            base = w.apply({"items": [{"slot": s, "raw": x} for s, x in on.items()]})
            needs["worth"] = measure(w, needs, bases, on, found, base, life, lives_with)
            needs["need"] = targets_of(needs, base)
            made = solved(needs)
            found = answer(made)
            on = {x["slot"]: x["raw"] for x in worn(made)}
            m = w.pobs[0].swap(items=worn(made))
            if best is None or rank(m, made) > best[0]:
                best = rank(m, made), made
        _, made = best
        w.apply({"items": worn(made)})
        polish(w, made, rank)
        m = w.base
        found = answer(made)
        found["targets"] = {k: {"want": round(v, 1), "has": round(has(m, k), 1), "met": has(m, k) >= v - 0.5} for k, v in asked(m).items()}
        short = lambda x: {k: round(x[k], 2) for k in ("dps", "ehp", "life", "es", "mana", "move", "rarity", "fire_res", "cold_res", "lightning_res", "chaos_res")} | {"mana_a_second": round(mana_fix.mana_net(x), 1)}  # noqa: E731
        return {**found, "before": short(first), "after": short(m), "tries": w.checks}
    finally:
        w.close()


def polish(w: mana_fix.Workers, d: Made, rank) -> None:
    """One modifier, rune or base at a time on every item, each tried in Path of Building, until nothing makes the set better: what the sum of single gains can't see."""
    best = rank(w.base, d)
    for _ in range(PASSES):
        was = best
        for slot, x in d.fit.items.items():
            tries = []
            for i in (*range(len(x.lines)), -1):
                tries += [(x.base, [*x.lines[:i], y, *x.lines[i + 1:]] if i >= 0 else [*x.lines, y], x.runes) for y in x.base.lines if x.room(y, i)]
            for i in range(x.base.holes):
                once = d.fit.worn_once((slot, i))
                tries += [(x.base, x.lines, [*x.runes[:i], y, *x.runes[i + 1:]]) for y in x.base.runes if y.once not in once - {""} and y.key not in [z.key for z in x.runes[i:i + 1]]]
            for b in x.bases:
                known = {y.key: y for y in b.lines}
                if b is not x.base and all(y.key in known for y in x.lines) and all(sum(y.side == k for y in x.lines) <= most for k, most in b.sides.items()):
                    tries.append((b, [known[y.key] for y in x.lines], d.fit.fitting(b, x.runes)))
            keep = x.base, x.lines, x.runes
            texts, ranks = [], []
            for t in tries:
                x.base, x.lines, x.runes = t
                texts.append(text_of(d, slot))
            for t, m in zip(tries, w.map([{"items": [{"slot": slot, "raw": raw}]} for raw in texts])):
                x.base, x.lines, x.runes = t
                ranks.append(rank(m, d))
            x.base, x.lines, x.runes = keep
            if ranks and max(ranks) > best + 0.01:
                at = ranks.index(max(ranks))
                best, (x.base, x.lines, x.runes) = ranks[at], tries[at]
                w.apply({"items": [{"slot": slot, "raw": texts[at]}]})
        if best <= was + 0.05:
            return


def measure(w: mana_fix.Workers, needs: dict, bases: dict[str, list[dict]], on: dict[str, str], found: dict | None, base: dict, life: float, lives_with: float) -> dict:
    """{(slot, modifier, base or rune): its worth}: what each does in this build beside what it wears now, the most useful one WISH. A modifier that is on is taken off instead."""
    ilvl, top = item_level(needs["level"]), needs["grade"] == "best"
    copied = bool(found) and found["items"].get("Ring 2") == {"unique": KALANDRA}
    asks, changes = [], []
    for slot, rows in bases.items():
        if copied and slot == "Ring 2":
            continue
        text = on[slot]
        worn = {y["modifier_id"]: y["text"].split(" / ") for y in (found or {}).get("lines", {}).get(slot, [])}
        for b in rows[1:] if not found else ():
            asks.append(((slot, b["name"]), 1))
            changes.append(whole_text({"base": b["name"], "mods": [], "level": 1}, needs.get("anoint", "") if slot == "Amulet" else ""))
        seen = set()
        for pool in {b["mod_pool"] for b in rows}:
            for m in rollable(pool, ilvl, needs["extra"]):
                if m["tier"] > 1 or m["id"] in seen:
                    continue
                seen.add(m["id"])
                mine = next((i for i in worn if same_family(pool, m["id"], i, ilvl, needs["extra"])), None)
                if mine:
                    lines = text.split("\n")
                    for t in worn[mine]:
                        lines.remove(t)
                    asks.append(((slot, m["id"]), -1))
                    changes.append("\n".join(lines))
                else:
                    asks.append(((slot, m["id"]), 1))
                    changes.append("\n".join([text, *rolled(m["text"], top)]))
        b = rows[0]
        if gear_search.sockets().get(b["name"]) and b["item_class"] != "Jewel":
            for name, _, lines in runes_for(b["item_class"], b["class_name"], needs["level"]):
                asks.append(((slot, name), 1))
                changes.append(with_lines(text, [f"{{enchant}}{{rune}}{x}" for x in lines]))
    got = w.map([{"items": [{"slot": key[0], "raw": raw}]} for (key, _), raw in zip(asks, changes)])
    here = value(base, life, lives_with)
    gains = {key: sign * (value(m, life, lives_with) - here) for (key, sign), m in zip(asks, got) if m}
    most = max([v for v in gains.values()] + [0.0])
    return {key: WISH * v / most for key, v in gains.items() if v > most / 1000} if most > 1e-9 else {}


@functools.lru_cache(None)
def same_family(pool: str, a: str, b: str, ilvl: int, extra: tuple[str, ...]) -> bool:
    of = {m["id"]: (m["generation_type"], m["family"], m["once"]) for m in rollable(pool, ilvl, extra)}
    return a in of and of.get(a) == of.get(b)


def with_lines(raw: str, lines: list[str]) -> str:
    rows = raw.split("\n")
    at = next(i for i, x in enumerate(rows) if x.startswith("Implicits:"))
    rows[at:at + 1] = [f"Implicits: {int(rows[at].split(':')[1]) + len(lines)}", *lines]
    return "\n".join(rows)


def cost(r: dict) -> dict:
    """A rough price by the saved listings: {"div", "unknown": [what has none], "parts"}. What is kept isn't counted."""
    import prices
    import set_price
    import upgrades
    book = upgrades.Upgrades.__new__(upgrades.Upgrades)
    book.told_prices, book.book = [], prices.Book()
    made = {**r["text"], **({"Ring 2": f"Rarity: UNIQUE\n{KALANDRA}\nRing\nImplicits: 0"} if r["items"].get("Ring 2") == {"unique": KALANDRA} else {})}
    with Pob() as pob, gear_search.prices_read_once():
        parts = [p for slot, raw in made.items() for p in set_price.parts(slot, raw, book, pob if slot.startswith("Weapon") else None)]
    return {"div": round(sum(p["div"] or 0 for p in parts), 1), "unknown": [f"{p['slot']}: {p['what']}" for p in parts if p["div"] is None],
            "parts": [{k: p[k] for k in ("slot", "what", "div", "low", "high") if p.get(k) is not None} for p in parts], "basis": "asking prices of saved listings like it; no trade search was made"}


def write(build: Path, loadout: str, r: dict, out: Path) -> None:
    """A copy of the build that wears it."""
    plan = make_build.plan_of(build)
    x = next(p for p in plan["loadouts"] if p["name"] == loadout)
    for slot in r["text"]:
        where, key = (x["jewels"], slot.split()[1]) if slot.startswith("Jewel") else (x["items"], slot)
        where[key] = r["text"][slot]
        x["skills"] = [g for g in x["skills"] if g.get("from") != slot]
    if r["items"].get("Ring 2") == {"unique": KALANDRA}:
        x["items"]["Ring 2"] = {"unique": KALANDRA}
    make_build.make(plan, out)


SLOTTED = re.compile(r"((?:Weapon|Ring|Jewel) \d+|Helmet|Body Armour|Gloves|Boots|Amulet|Belt): (.+)")


def typed(want: list[str] = (), need: list[str] = (), **rest) -> dict:
    """The needs from words as people type them: "Boots: increased Movement Speed" for one slot, "chaos_res=60". What is empty is left out."""
    try:
        goals = {k.strip(): float(v) for k, _, v in (x.partition("=") for x in need)}
    except ValueError:
        raise Impossible("need: write a target as chaos_res=60") from None
    wishes = [{"slot": m[1], "line": m[2]} if (m := SLOTTED.match(x)) else x for x in want]
    return {k: v for k, v in {**rest, "want": wishes, "need": goals}.items() if v}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--class", dest="class_name")
    ap.add_argument("--level", type=int)
    ap.add_argument("--weapon", help="the kind of weapon to make: Crossbow, Warstaff, Wand ...")
    ap.add_argument("--offhand", help="Focus, Quiver, Buckler ...")
    ap.add_argument("--skill", help="finds the kind of weapon by the skill")
    ap.add_argument("--want", action="append", default=[], help='a line, most wanted first; "Weapon 1: increased Attack Speed" for one slot')
    ap.add_argument("--need", action="append", default=[], help="a target of the whole set: chaos_res=60; 0 for none")
    ap.add_argument("--free", help='the slots to fill: "Ring 1, Belt"')
    ap.add_argument("--jewels", type=int, default=0)
    ap.add_argument("--grade", help="how good: --grades lists them")
    ap.add_argument("--grades", action="store_true")
    ap.add_argument("--life", type=float, help="with --build: effective life to reach first")
    ap.add_argument("--anoint")
    ap.add_argument("--defence", help="armour, evasion, energy_shield, or several with commas")
    ap.add_argument("--extra", help="desecrated, crafted: lines only a bone or an essence gives")
    ap.add_argument("--price", action="store_true", help="a rough cost from saved listings")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("-o", "--out", type=Path, help="with --build: a copy of it that wears the gear")
    a = ap.parse_args()
    if a.grades:
        for g in grades().values():
            print(f"{g['id']}: {g['says']}. Tiers of its modifiers, best first: {', '.join(map(str, g['tiers']))} ({g['basis']}: {g['why']})")
        return 0
    parted = lambda text: [x.strip() for x in (text or "").split(",") if x.strip()]  # noqa: E731
    try:
        needs = typed(a.want, a.need, **{"class": a.class_name}, level=a.level, weapon=a.weapon, offhand=a.offhand, skill=a.skill, free=parted(a.free), jewels=a.jewels, grade=a.grade,
                      life=a.life, anoint=a.anoint, defence=parted(a.defence), extra=parted(a.extra))
        if a.build and not a.loadout:
            raise Impossible("--build needs --loadout")
        r = gear_for_build(a.build, a.loadout, needs) if a.build else gear_for(needs)
    except (Impossible, PobError, make_build.BadPlan) as e:
        print(f"NO GEAR: {e}", file=sys.stderr)
        return 1
    if a.price:
        r["cost"] = cost(r)
    if a.out and a.build:
        write(a.build, a.loadout, r, a.out)
    print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else told(r))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
