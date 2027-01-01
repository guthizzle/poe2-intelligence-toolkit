#!/usr/bin/env python3
"""Could a craft be made? Materials, item levels, mods, what clears a missed reveal, and what a lord omen offers.

  python tools/craft_rules.py "Sacred Focus" --ilvl 80 --use "Scarlet Hide" [--want "+1 to Level of all Spell Skills"]
        one idea: may these materials be used on this base at this item level, and can it roll these mods?
  python tools/craft_rules.py "Dreaming Quarterstaff" --clears [--locked "increased Attack Speed"] [--as-of 2026-12-27T06:00Z]
        which Perfect essences and alloys can clear a missed bone reveal on this base, cheapest first, prefix and suffix apart
  python tools/craft_rules.py "Guardian Bow" --lords [--locked "..."]
        what each lord omen (Sovereign, Liege, Blackblooded) offers on this base, and which modifiers are always among the three

What it checks: the base exists; each material works on that kind of item and at that item level; an essence or alloy has a
modifier for the base; each wanted mod is in the base's pool and its level is not above the item level; at most one crafted
modifier, or two with Astrid's Creativity; Essence of the Abyss isn't used on a desecrated modifier. It doesn't check odds (tools/mods.py) or prices.
The limits are the tables of schema/craft.sql.
Stdlib only.
"""
from __future__ import annotations

import argparse
import functools
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import mods as modlib  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TABLES = ROOT / "schema/craft.sql"
FORGE = "forgemarks-and-bloodmarks/"
BONES = "abyssal-bones/"
PAGE = {"forge": FORGE, "blood": FORGE, "sanguar": FORGE, "bloodstone": FORGE, "bone": BONES, "other bone": BONES}   # material family: the exchange's page


@functools.cache
def tables() -> sqlite3.Connection:
    """The crafting tables, read from their source, so they are there before any game data is."""
    con = sqlite3.connect(":memory:", check_same_thread=False)   # a sweep asks from several threads, and nobody writes
    con.executescript(TABLES.read_text(encoding="utf-8"))
    return con


@functools.cache
def seconds() -> dict[str, float]:
    return dict(tables().execute("select part, seconds from craft_time"))


@functools.cache
def goal(name: str) -> float:
    return tables().execute("select div from craft_goal where name = ?", (name,)).fetchone()[0]


TOGETHER, CHEAP = 5, 5.0   # a craft that starts from something cheap is made so many at a time, and buying its materials is then done once for all of them; the most such a start costs, in divines


def together(rarity: str, cost: float, listed: int) -> int:
    """How many of a craft are made at a time: as many as there are starts for sale, up to TOGETHER. A dear one is made alone, as each risks too much."""
    return 1 if cost > CHEAP else TOGETHER if rarity == "normal" else max(1, min(TOGETHER, listed or 1))


def minutes(uses: float, kinds: int, at_once: int = 1) -> float:
    """The owner's time for one craft: its uses, its start and sale, and its share of buying the materials for `at_once` of them."""
    s = seconds()
    return (uses * s["use"] + s["start"] + kinds * s["material"] / at_once) / 60


CASTER = {"Wand", "Staff", "Sceptre"}
SHIELDS = {"CrestShield", "TowerShield", "Targe"}


def socket_fits(target: str, item_class: str, class_name: str) -> bool:
    """Whether a rune, idol or soul core for `target` goes into an item of this class. item_class and class_name: as the base table has them.
    Path of Building's answer for every pair, which the tests compare."""
    weapon, armour = item_class in classes("weapon") or item_class == "TrapTool", item_class in classes("armour")
    groups = {"All Equipment": weapon or armour, "Weapon": weapon, "Armour": armour, "Martial Weapon": weapon and item_class not in CASTER,
              "Caster Weapon": item_class in CASTER, "Shields": item_class in SHIELDS | {"Buckler"}, "Other Shields": item_class in SHIELDS,
              "Parrying Shields": item_class in ("Buckler", "Targe")}
    called = {class_name, item_class, "Quarterstaff" if item_class == "Warstaff" else item_class.split(" Hand ")[-1]}
    return any(groups.get(part, part in called) for part in re.split(r", | or ", target))


@functools.cache
def classes(kind: str = "") -> frozenset[str]:
    """The item classes of a kind (weapon, armour, jewellery, belt, quiver, jewel), or all."""
    return frozenset(c for c, k in tables().execute("select class, kind from craft_class") if kind in ("", k))


@functools.cache
def materials() -> dict[str, tuple[frozenset[str], int | None]]:
    """{exchange page/material: (classes it works on, highest item level or None)} for bones and marks."""
    fits: dict[str, frozenset[str]] = {}
    for name, what, value in tables().execute("select material, what, value from craft_material_fits where what != 'rarity'"):
        fits[name] = fits.get(name, frozenset()) | (classes(value) if what == "kind" else {value})
    return {PAGE[family] + name: (fits.get(name, classes()), top)
            for name, family, top in tables().execute("select name, family, most_item_level from craft_material") if family in PAGE}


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
    return frozenset(n for n, in db.game().execute("select distinct name from pool_addition where pool = ? and way = 'essence' and item_level is not null", (pool,)))


@functools.cache
def essences_known() -> bool:
    """Whether this copy has poe2db's essence lists, which name an item level. Path of Building alone names only some of the items an essence works on."""
    return db.game().execute("select 1 from pool_addition where way = 'essence' and item_level is not null limit 1").fetchone() is not None


pool_mods = functools.cache(modlib.load)


def material(key: str, base: dict, ilvl: int) -> str:
    """Why this material can't be used on the base at this item level; blank when it can, or when nothing is known against it."""
    page, _, name = key.partition("/")
    if page == "essences" or page == "verisium" and name.endswith(" Alloy"):
        return "" if name in essences(base["mod_pool"]) or not essences_known() else f"{name} has no modifier for a {base['name']}"
    if key not in materials():
        return "" if page + "/" not in (FORGE, BONES) else f"{name} isn't in the table craft_material (schema/craft.sql), so its limits are unknown"
    kinds, top = materials()[key]
    if base["item_class"] not in kinds:
        return f"{name} doesn't work on a {base['name']} ({base['item_class']})"
    return f"{name} stops at item level {top}, and this {base['name']} is {ilvl}" if top and ilvl > top else ""


def adds(name: str, pool: str) -> list[str]:
    """What an essence or alloy really puts on this pool: the name alone misleads (Perfect Essence of Haste gives no attack speed)."""
    return [t for t, in db.game().execute("select text from pool_addition where pool = ? and way = 'essence' and item_level is not null and name = ? collate nocase order by n", (pool, name))]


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
    if base["item_class"] in classes("armour"):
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
    table = {m["id"]: m for m in db.rows(modlib.MODS)}
    out = {}
    for name, mod, text in db.game().execute("select name, modifier_id, text from pool_addition where pool = ? and way = 'essence' and modifier_id is not null order by n", (pool,)):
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


def opened(text: str, base: dict) -> str:
    """The rune that lets this base roll a line it can't roll by itself (Kolr's Hunt: marksman lines), or blank."""
    for rune, tag in tables().execute("select rune, opens from craft_opener"):
        if db.game().execute("select 1 from pool_addition where pool = ? and way = ? and instr(lower(text), ?) limit 1", (base["mod_pool"], f"{tag} tag", text.lower())).fetchone():
            return rune
    return ""


def wanted(text: str, base: dict, ilvl: int, used: list[str] = ()) -> str:
    """Why the base can't roll this mod at this item level; blank when it can. Numbers must match, ranges as the data writes them."""
    hits = [m for source in ("item", "desecrated", "conquerors") for m in pool_mods(base["mod_pool"], source) if text.lower() in m["text"].lower()]
    if not hits:
        rune = opened(text, base)
        if rune in {k.split("/")[-1] for k in used}:
            return ""
        return f"a {base['name']} can't roll {text!r}" + (f" without {rune} in a socket" if rune else "")
    least = min(m["ilvl"] for m in hits)
    return f"{text!r} needs item level {least}, and this {base['name']} is {ilvl}" if least > ilvl else ""


def key_of(name: str) -> str:
    """The exchange's page and name of a material, from its name alone."""
    keys = {k.split("/")[1].lower(): k for k in materials()} | {SECOND_CRAFTED.split("/")[1].lower(): SECOND_CRAFTED}
    return keys.get(name.lower()) or (f"essences/{name}" if "essence" in name.lower() else f"verisium/{name}" if name.endswith(" Alloy") else name)


def abyss_after_bone(used: list[str], abyss_first: bool = False) -> bool:
    """Whether the craft may use Essence of the Abyss on what a bone made. Takes names or price keys."""
    names = {k.split("/")[-1] for k in used}
    return not abyss_first and ABYSS.split("/")[1] in names and any(k.startswith(BONES) and k.split("/")[1] in names for k in materials())


def impossible(names: list[str], ilvl: int, used: list[str], want: list[str], abyss_first: bool = False) -> list[str]:
    """Every reason why the craft can't be made on these bases."""
    out = [f"no base is called {n!r}" for n in names if n not in bases()]
    crafted = [k for k in dict.fromkeys(used) if k.startswith("essences/") or k.endswith(" Alloy")]
    if len(crafted) > (2 if SECOND_CRAFTED in used else 1):
        out.append(f"{len(crafted)} crafted modifiers ({', '.join(k.split('/')[1] for k in crafted)}), and an item holds one, or two with Astrid's Creativity")
    if abyss_after_bone(used, abyss_first):
        out.append(ABYSS_AND_BONE)
    for base in (bases()[n] for n in names if n in bases()):
        if not base["mod_pool"]:
            out.append(f"{base['name']} has no modifier pool")
            continue
        out += [x for x in [*(material(k, base, ilvl) for k in dict.fromkeys(used)), *(wanted(t, base, ilvl, used) for t in want)] if x]
    return list(dict.fromkeys(out))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base")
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
    for n in a.use:
        if a.base in bases() and bases()[a.base]["mod_pool"]:
            for text in adds(n, bases()[a.base]["mod_pool"]):
                print(f"{n} adds: {text}")
    for name, least in tables().execute("select name, least_level from craft_material where least_level > 0"):
        if name in a.use:
            print(f"{name} brings lines of level {least} or higher; of a line that has no such tier its best one stays possible")
    if "Essence of the Abyss" in a.use and not a.abyss_first:
        print(f"Before you plan with it: {ABYSS_AND_BONE}")
    bad = impossible([a.base], a.ilvl, [key_of(n) for n in a.use], a.want, a.abyss_first)
    print("\n".join(f"REFUSED: {b}" for b in bad) or "nothing known against it")
    return bool(bad)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
