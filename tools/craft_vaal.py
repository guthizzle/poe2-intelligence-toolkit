"""What a Vaal Orb, and after it an Orb of Sacrifice, can make of an item in hand, each result priced by tools/item_value.py. For `craft.py vaal`.

The game doesn't publish how often each kind of result comes: guides say about 25% each, without a count [crafting/corruption]. Which enchantments a base can get
is in the game's tables, each as likely as the next [crafting/corruption]. An Orb of Sacrifice very likely upgrades the enchantment that is there and removes one
random line, never a fractured one [S-0571]. Not a command. Stdlib only.
"""
from __future__ import annotations

import random
import re
import statistics
from typing import NamedTuple

import craft_market as market
import craft_rules
import db
import item_value
import listings
import mods
import price_match
import sales

SAME, REROLLED, ENCHANTED, SOCKET = "nothing changes", "up to half of its lines are replaced", "an enchantment is added", "one more socket"
SAMPLES = 12   # rerolled items that are priced
ORBS = {"weapon": "Yaomac's Orb of Sacrifice", "quiver": "Yaomac's Orb of Sacrifice", "armour": "Kopec's Orb of Sacrifice", "jewellery": "Kamasa's Orb of Sacrifice", "belt": "Kamasa's Orb of Sacrifice",
        "jewel": "Yugul's Orb of Sacrifice"}


class Result(NamedTuple):
    chance: float
    kind: str
    line: str          # the enchantment, in words
    price: float | None


def own(item: dict) -> list[int]:
    """The places of the item's own lines in its mods: no runes, implicits or enchantments."""
    return [n for n, m in enumerate(item["mods"]) if listings.split_mod(m)[0] not in listings.ADDED]


def kind_of(base: str) -> str:
    of = db.game().execute("select class from item_base where name = ? order by release_state = 'released' desc", (base,)).fetchone()
    return next((k for k in ORBS if of and of[0] in craft_rules.classes(k)), "")


def enchantments(base: str) -> list[tuple[str, str | None]]:
    """(what a Vaal Orb can add to the base, the same after an Orb of Sacrifice or None), at the middle of their rolls."""
    found = db.game().execute("""select m.text, up.text from pool_modifier p join modifier m on m.id = p.modifier_id left join modifier up on up.id = replace(m.id, 'Corruption', 'CorruptionUpgrade')
                                 where m.kind = 'corrupted' and p.pool = ? order by m.text""", (listings.bases().get(base, ""),))
    return [(market.middle(a).replace("\n", " / "), b and market.middle(b).replace("\n", " / ")) for a, b in found]


def rerolled(item: dict, level: int, dice: random.Random) -> dict:
    """The item with one to half of its own lines replaced, by the weights of its base; where they are unknown, each as likely as the next. Fractured lines stay."""
    pool, now = [m for m in mods.load(listings.bases()[item["base"]]) if m["ilvl"] <= level], dict(enumerate(item["mods"]))
    loose = [n for n in own(item) if listings.split_mod(item["mods"][n])[0] != "F"]
    shapes = {m["id"]: mods.shape(m["text"]) for m in pool}
    side = lambda text: next((m["generation_type"] for m in pool if shapes[m["id"]] == mods.shape(text)), None)  # noqa: E731
    for n in dice.sample(loose, dice.randint(1, max(1, len(own(item)) // 2)) if loose else 0):
        there = {mods.shape(listings.split_mod(m)[1]) for k, m in now.items() if k != n}
        taken = {g for m in pool if shapes[m["id"]] in there for g in m["groups"]}
        fits = [m for m in pool if m["generation_type"] == (side(listings.split_mod(now[n])[1]) or m["generation_type"]) and not taken & set(m["groups"])]
        if fits:
            new = dice.choices(fits, [m["weight"] or 0 if all(x["weight"] is not None for x in fits) else 1 for m in fits])[0]
            now[n] = re.sub(r"\((-?\d+)-(-?\d+)\)", lambda r: str(dice.randint(*sorted((int(r[1]), int(r[2]))))), new["text"]).replace("\n", " / ")
    return item | {"mods": list(now.values())}


def price(item: dict) -> float | None:
    found = item_value.value(item, price_match.features(listings.own_mods(item["mods"]), sales.worked_out(item["base"], item["mods"])))["price"]
    return found and found["divine"]


def beside(item: dict, worth=price):
    """A function that prices a corrupted form of the item against the same item corrupted and otherwise unchanged, which counts at what the item is worth now.
    Asked by itself, the unchanged one can come out dearer than before, as other listings are then the nearest; nobody pays more for an item because it is corrupted."""
    now, same = worth(item), worth(item | {"corrupted": True})
    return lambda form: (p := worth(form)) and now and same and p * now / same


def results(item: dict, level: int = 82, always: bool = False, worth=None) -> list[Result]:
    """Every result of a Vaal Orb with its chance and what the item is then worth. worth: beside(). always: with the Omen of Corruption, so that something changes."""
    worth = worth or beside(item)
    out, socket = item | {"corrupted": True}, kind_of(item["base"]) in ("weapon", "armour")
    kinds = [k for k in (SAME, REROLLED, ENCHANTED, SOCKET) if not (k == SAME and always or k == SOCKET and not socket)]
    each, dice, added = 1 / len(kinds), random.Random(3), enchantments(item["base"])
    found = [Result(each, SAME, "", worth(out))] if SAME in kinds else []
    seen = [p for p in (worth(rerolled(out, level, dice)) for _ in range(SAMPLES)) if p is not None]
    found.append(Result(each, REROLLED, "", statistics.fmean(seen) if seen else None))
    found += [Result(each / len(added), ENCHANTED, line, worth(out | {"mods": [*out["mods"], "E:" + line]})) for line, _ in added]
    return found + ([Result(each, SOCKET, "", worth(out))] if socket else [])


def sacrificed(item: dict, line: str, worth=price) -> tuple[str, float | None] | None:
    """An enchanted item after its Orb of Sacrifice: (the enchantment then, what it is worth on average over the lines it can lose), or None when that one has no upgrade."""
    better = dict(enchantments(item["base"])).get(line)
    if not better:
        return None
    seen = []
    for n in own(item):
        if listings.split_mod(item["mods"][n])[0] != "F":
            seen.append(worth(item | {"corrupted": True, "mods": [m for k, m in enumerate(item["mods"]) if k != n] + ["E:" + better]}))
    return better, statistics.fmean(seen) if seen and None not in seen else None
