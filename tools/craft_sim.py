#!/usr/bin/env python3
"""What the craft finder works with, from the database: every line each base can roll, what essences, bones and runes add, and what materials cost.

  python tools/craft_sim.py show                          how many bases, rolls with a weight and material prices there are
  python tools/craft_sim.py rules                         rules.js from the crafting tables (schema/craft.sql), after a change there

For tools: bases(), pool(name), material_prices(), and exported(name) for the finder's own program, which reads files. Nothing has to be built: after a new patch
or new weights the next craft sees them. The simulator (projects/craft-planner/sim.js) holds the rules and no data. The weights are poe2db's, for personal use only:
they never go into Git or into a page's own files. `python tools/get.py weights` loads them. Without them every line that can roll is still there, and the odds are guessed.
Stdlib only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import craft_rules  # noqa: E402
import db  # noqa: E402
import exchange_feed  # noqa: E402
import metrics  # noqa: E402
import mods as modlib  # noqa: E402
import paths  # noqa: E402
import pob_facts  # noqa: E402
import prices  # noqa: E402
import reveals  # noqa: E402

ROOT = modlib.ROOT
RULES = ROOT / "projects/craft-planner/rules.js"
EXPORTS = ROOT / "local" / "craft-sim"      # this copy's own: another copy may be at another version
HOURS = 6                                   # hours of trades a material's price is the middle of
SOURCES = {"item": "roll", "desecrated": "abyss", "conquerors": "blood"}
ORBS = ["Orb of Transmutation", "Orb of Augmentation", "Regal Orb", "Exalted Orb", "Chaos Orb"]
OTHERS = ["Orb of Alchemy", "Orb of Annulment", "Fracturing Orb", "Divine Orb", "Artificer's Orb", "Vaal Orb", "Orb of Chance", "Yaomac's Orb of Sacrifice", "Kopec's Orb of Sacrifice", "Kamasa's Orb of Sacrifice", "Yugul's Orb of Sacrifice"]
OMENS = ["Sanctification", "Corruption", "Whittling", "Light", "Abyssal Echoes", "the Sovereign", "the Liege", "the Blackblooded", "Chance", "Greater Exaltation", "Greater Annulment",
         *(f"{side} {what}" for side in ("Sinistral", "Dextral") for what in
           ("Erasure", "Alchemy", "Coronation", "Exaltation", "Annulment", "Crystallisation", "Necromancy"))]


def table(query: str) -> list[tuple]:
    return craft_rules.tables().execute(query).fetchall()


def martial() -> set[str]:
    return {c for c, in table("select class from craft_class where martial")}


def rules() -> str:
    """rules.js: what the crafting tables say, as the simulator's code reads it."""
    fits, group = {}, lambda rows: {k: [v for a, v in rows if a == k] for k in dict.fromkeys(a for a, _ in rows)}
    kinds = {c: {"kind": k, "martial": bool(m), "sockets": n} for c, k, m, n in table("select class, kind, martial, sockets from craft_class")}
    of = group(table("select kind, class from craft_class"))
    for name, what, value in table("select material, what, value from craft_material_fits where what != 'rarity' order by rowid"):
        fits.setdefault(name, []).extend(of[value] if what == "kind" else [value])
    works = group(table("select material, value from craft_material_fits where what = 'rarity' order by rowid"))
    materials = {n: {"family": f, "least": least, **({"most": most} if most else {}), "rarity": works[n], **({"fits": fits[n]} if n in fits else {})}
                 for n, f, least, most in table("select name, family, least_level, most_item_level from craft_material")}
    omens = {n: {"changes": c, "side": s, "joins": bool(j), "lord": lord} for n, c, s, j, lord in table("select name, changes, side, joins, lord from craft_omen")}
    lines = lambda d: "{\n" + ",\n".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in d.items()) + "\n}"  # noqa: E731
    return ("// Made from the crafting tables in schema/craft.sql by python tools/craft_sim.py rules. Never edit it: change the tables.\n"
            f"const CraftRules = {{ classes: {lines(kinds)},\nmaterials: {lines(materials)},\nomens: {lines(omens)} }};\n"
            'if (typeof module !== "undefined") module.exports = CraftRules;\n')


def additions(pool: str, way: str) -> list[tuple]:
    """(name, item level, modifier id) of what a pool only gets this way."""
    return db.game().execute("select name, item_level, modifier_id from pool_addition where pool = ? and way = ? order by n", (pool, way)).fetchall()


def socketables() -> list[tuple[str, str, str]]:
    """(name, target, what it grants) of every rune."""
    return db.game().execute("select name, target, grants from socketable where type = 'Rune' and obtainable != 'no' order by rowid").fetchall()


def fits(target: str, kind: str, class_name: str) -> bool:
    return target == "All Equipment" and kind in craft_rules.classes("weapon") | craft_rules.classes("armour") or class_name in target.split(", ") \
        or target == "Armour" and kind in craft_rules.classes("armour") or target == "Martial Weapon" and kind in martial() \
        or target == "Wand or Staff" and kind in {"Wand", "Staff"}


def pool_file(pool: str, kind: str, class_name: str, by_id: dict[str, dict], runes: list) -> dict:
    out, at = [], {}

    def add(m: dict, src: str, level: int | None = None, weight=None, weight_from: str = "") -> int:
        if (m["id"], src) not in at:
            at[m["id"], src] = len(out)
            lords = [n for n in ("ulaman", "amanamu", "kurgal") if f"{n}_mod" in m["mod_tags"] + m["spawn_tags"]] if src == "abyss" else []
            row = {"id": m["id"], "side": m["generation_type"], "src": src, "level": m["ilvl"] if level is None else level, "tier": m["tier_in_pool"].get(pool, 1),
                   "family": m["family"], "groups": m["groups"], "text": m["text"]}
            row |= {"weight": weight} if weight is not None else {"like": m["like"]} if "like" in m else {}
            out.append(row | ({"from": weight_from} if weight_from not in ("", "poe2db", "unknown") else {}) | ({"lords": lords} if lords else {}))
        return at[m["id"], src]

    lent = {i: (w, near) for i, w, near in db.game().execute("select modifier_id, weight, from_pool from craft_weight where pool = ? and basis = 'borrowed'", (pool,))}
    for source, src in SOURCES.items():
        for m in modlib.load(pool, source):
            if source == "item" and m["id"] in lent:
                m["like"] = lent[m["id"]][0]
            add(m, src, weight=m["weight"], weight_from=m["weight_source"] if source == "item" else "")
    alike = dict(table("select modifier_id, weight from craft_opener_weight"))
    for tag, in table("select opens from craft_opener"):
        for _, _, mod in additions(pool, f"{tag} tag"):
            if (m := by_id.get(mod)) and m["generation_type"] in ("prefix", "suffix"):
                add(m | ({"like": alike[m["id"]]} if m["id"] in alike else {}), tag)
    essences: dict[str, list[int]] = {}
    for name, level, mod in additions(pool, "essence"):
        if (m := by_id.get(mod)) and m["generation_type"] in ("prefix", "suffix"):
            essences.setdefault(name, []).append(add(m, "essence", level))
    plain_jewel, listed = kind == "Jewel" and "time-lost" not in pool, {mod for _, _, mod in additions(pool, "liquid (Delirium)") if mod}
    for liquid, mod, line, side, only in table("select liquid, modifier_id, line, side, pool from craft_liquid order by liquid, n"):
        if mod in listed:
            essences.setdefault(liquid, []).append(add(by_id[mod], "essence"))
        elif line and plain_jewel and only in (None, pool):
            name = f"{liquid} {side}"
            essences.setdefault(liquid, []).append(add({"id": name, "generation_type": side, "ilvl": 1, "tier_in_pool": {}, "family": name, "groups": [name], "text": line, "mod_tags": [], "spawn_tags": []}, "essence"))
    return {"pool": pool, **({"like": near[1]} if (near := next(iter(lent.values()), None)) else {}), "kind": kind, "class": class_name, "mods": out, "essences": essences,
            "runes": {name: text for name, target, text in runes if fits(target, kind, class_name)}}


def hits() -> dict[str, dict]:
    """Every weapon base's damage by type and its attacks a second, from Path of Building: the client's table adds elemental damage to the physical."""
    return {r["name"]: {"rate": r["attacks_per_second"], "hit": {h["type"]: [h["low"], h["high"]] for h in r["hits"]}} for r in pob_facts.rows("bases") if r["hits"]}


def usable() -> list[dict]:
    gone = {c for c, in table("select class from craft_class where not in_play")}   # the game's files list them, but nobody can get one
    return [b for b in db.rows(ROOT / "data/item-bases/bases.jsonl") if b["item_class"] in craft_rules.classes() - gone and b["release_state"] == "released" and b["mod_pool"]]


@lru_cache(None)
def bases() -> dict[str, dict]:
    """Every base somebody can get, by its name in small letters: name, pool, kind, level, implicits, and its defences or its hits. Empty in a copy without the game tables."""
    if not modlib.MODS.exists():
        return {}
    keep, hit = ("armour", "evasion", "energy_shield"), hits()
    return {b["name"].lower(): {"name": b["name"], "pool": b["mod_pool"], "kind": b["item_class"], "class": b["class_name"], "level": b["drop_level"], "implicits": [i["text"] for i in b["implicits"]],
                                **{k: b["properties"][k] for k in keep if b["properties"].get(k)}, **(hit.get(b["name"], {}) if b["item_class"] in martial() else {})} for b in usable()}


@lru_cache(None)
def pool(name: str) -> dict:
    """Everything a kind of item can get: {"pool", "kind", "class", "mods": every line with its side, source, level and weight, "essences": {name: places in mods}, "runes": {name: what it grants}}."""
    b = next(b for b in bases().values() if b["pool"] == name)
    return pool_file(name, b["kind"], b["class"], _by_id(), socketables())


@lru_cache(None)
def _by_id() -> dict[str, dict]:
    return {m["id"]: m for m in db.rows(modlib.MODS)}


def material_names() -> set[str]:
    return {*ORBS, *OTHERS, *(c for c, in table("select catalyst from craft_quality")), *(f"{g} {o}" for g in ("Greater", "Perfect") for o in ORBS), *(f"Omen of {o}" for o in OMENS),
            *(k.partition("/")[2] for k in craft_rules.materials()), *(n for n, in db.game().execute("select distinct name from pool_addition where way = 'essence'")), *(n for n, _, _ in socketables())}


@lru_cache(None)
def material_prices() -> dict:
    """{"at": when, "div": {material: divines each}} by what sold on the exchange in the last hours. What nobody sold in those has its price of the last two days. The same for a whole command."""
    try:
        end, sold = exchange_feed.recent(HOURS, prices.LEAGUE)
        old = material_names() - sold.keys()
    except Exception as e:  # noqa: BLE001 no feed must not stop the rest: what this folder has of the last two days counts then
        end, sold, old = int(time.time()) // exchange_feed.HOUR * exchange_feed.HOUR, {}, {str(e)}
    if old:
        kept = exchange_feed.sold_in([end - exchange_feed.HOUR * n for n in range(1, 49)], prices.LEAGUE, fetch=False)
        if not sold:
            end = max(kept, default=-exchange_feed.HOUR) + exchange_feed.HOUR
            print(f"WARNING: the exchange can't be read ({next(iter(old))}): " + ("the material prices are older ones." if kept else "no material prices."))
        sold = {**exchange_feed.together(kept.values()), **sold}
    if not sold:
        return {"at": "", "div": {}}
    return {"at": datetime.fromtimestamp(end, timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "div": {**{n: round(v[0], 6) for n, v in sorted(sold.items())}, "Divine Orb": 1.0}}


@lru_cache(None)
def version() -> str:
    """Changes with all that `exported` writes: the game's tables, the crafting tables, the shares of reveals, and this code."""
    tables = [tuple(r) for r in db.game().execute("select file, size from built_from order by file")]
    code = metrics.fingerprint(compile(Path(__file__).read_text(encoding="utf-8"), "craft_sim", "exec", optimize=2))
    return hashlib.sha256(repr([tables, code, (ROOT / "schema/craft.sql").read_bytes(), reveals.shares()]).encode()).hexdigest()[:12]


def exported(name: str) -> Path:
    """The folder with index.json and this pool's file, for the finder's own program (projects/craft-planner/finder.js), which can't ask the database. Made anew by itself when a table changes."""
    folder = EXPORTS / version()
    if not (file := folder / "index.json").exists():
        paths.write_json(file, {"opens": dict(table("select rune, opens from craft_opener")), "reveals": reveals.shares(), "bases": [*bases().values()]}, None)
        for old in EXPORTS.iterdir():
            if old != folder and time.time() - old.stat().st_mtime > 86400:      # an older one may still be in use by a long search
                shutil.rmtree(old, ignore_errors=True)
    if not (file := folder / f"{name}.json").exists():
        paths.write_json(file, pool(name), None)
    return folder


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("rules")
    sub.add_parser("show")
    a = p.parse_args()
    if a.cmd == "rules":
        RULES.write_text(rules(), encoding="utf-8", newline="\n")
        print(f"the crafting tables are in {RULES.relative_to(ROOT)}")
        return 0
    rolls = [m for n in {b["pool"] for b in bases().values()} for m in pool(n)["mods"] if m["src"] == "roll"]
    weighed, cost = sum("weight" in m for m in rolls), material_prices()
    print(f"{len({b['pool'] for b in bases().values()})} item types, {len(bases())} bases, {weighed} of {len(rolls)} rolls with a weight, {len(cost['div'])} material prices of {cost['at'] or 'no known time'}")
    if not weighed:
        print("No weights in this copy: python tools/get.py weights loads them")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
