#!/usr/bin/env python3
"""The data behind the route finder: every line each base can roll, what essences, bones and runes add, and what materials cost.

  python tools/craft_sim.py build [--out <folder>]        write it for this copy: crafting/sim/ in the private folder
  python tools/craft_sim.py rules                         rules.js from the crafting tables (schema/craft.sql), after a change there

The simulator (projects/craft-planner/sim.js) holds the rules and no data. The data is written to the private folder, because the
weights are poe2db's, for personal use only: they never go into Git or into a page's own files. `python tools/get.py weights` loads
them. Without them the simulator still shows every line that can roll, says that the odds aren't known, and guesses them.
Run build again after a new patch and after loading weights. Material prices are read again by themselves when a craft is worked out (fresh).
Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import craft_rules  # noqa: E402
import db  # noqa: E402
import exchange_feed  # noqa: E402
import mods as modlib  # noqa: E402
import paths  # noqa: E402
import pob_sync  # noqa: E402
import prices  # noqa: E402
import reveals  # noqa: E402

ROOT = modlib.ROOT
RULES = ROOT / "projects/craft-planner/rules.js"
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


def rows_of(page: str, title: str) -> list[list[str]]:
    part = re.search(rf"^## {title}.*?(?=^## |\Z)", page, re.M | re.S)
    return [[x.strip() for x in line.strip("|").split(" | ")] for line in part[0].splitlines() if line.startswith("| ")][1:] if part else []


def socketables() -> list[tuple[str, str, str]]:
    """(name, target, what it grants) of every rune."""
    text = (ROOT / "data/item-mods/socketables.md").read_text(encoding="utf-8")
    cells = [[x.strip() for x in re.split(r"(?<!\\)\|", line)[1:-1]] for line in text.splitlines() if line.startswith("| ")]
    return [(c[0], re.sub(r"\[.*?\\\|(.*?)\]", r"\1", c[4]), c[5]) for c in cells[1:] if c[1] == "Rune"]


def fits(target: str, kind: str, class_name: str) -> bool:
    return target == "All Equipment" and kind in craft_rules.classes("weapon") | craft_rules.classes("armour") or class_name in target.split(", ") \
        or target == "Armour" and kind in craft_rules.classes("armour") or target == "Martial Weapon" and kind in martial() \
        or target == "Wand or Staff" and kind in {"Wand", "Staff"}


def pool_file(pool: str, kind: str, class_name: str, by_id: dict[str, dict], runes: list) -> dict:
    page = (ROOT / f"data/item-mods/pools/{pool}.md").read_text(encoding="utf-8")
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
        for r in rows_of(page, f"special: {tag} tag"):
            if (m := by_id.get(r[-1].strip("`"))) and m["generation_type"] in ("prefix", "suffix"):
                add(m | ({"like": alike[m["id"]]} if m["id"] in alike else {}), tag, weight=int(r[5]) if r[5].isdigit() else None)
    essences: dict[str, list[int]] = {}
    for name, level, mod, *_ in rows_of(page, "essence"):
        if (m := by_id.get(mod.strip("`"))) and m["generation_type"] in ("prefix", "suffix"):
            essences.setdefault(name, []).append(add(m, "essence", int(level) if level.isdigit() else None))
    plain_jewel, listed = kind == "Jewel" and "time-lost" not in pool, {r[-1].strip("`") for r in rows_of(page, "special: liquid")}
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
    out = {}
    for f in sorted((pob_sync.folder() / "src/Data/Bases").glob("*.lua")):
        for name, body in re.findall(r'^\s*(?:name = |itemBases\[)"([^"]+)"\W(.*?)(?=^\s*(?:name = |itemBases\[)"|\Z)', f.read_text(encoding="utf-8"), re.S | re.M):
            if found := re.search(r"weapon = \{(.*?)\}", body):
                v = {k: float(x) for k, x in re.findall(r"(\w+) = ([\d.]+)", found[1])}
                out[name] = {"rate": v.get("AttackRateBase"), "hit": {k: [v[k + "Min"], v[k + "Max"]] for k in ("Physical", "Fire", "Cold", "Lightning", "Chaos") if v.get(k + "Max")}}
    return out


def usable() -> list[dict]:
    gone = {c for c, in table("select class from craft_class where not in_play")}   # the game's files list them, but nobody can get one
    return [b for b in db.rows(ROOT / "data/item-bases/bases.jsonl") if b["item_class"] in craft_rules.classes() - gone and b["release_state"] == "released" and b["mod_pool"]]


def material_names(pools: dict[str, dict]) -> set[str]:
    return {*ORBS, *OTHERS, *(c for c, in table("select catalyst from craft_quality")), *(f"{g} {o}" for g in ("Greater", "Perfect") for o in ORBS), *(f"Omen of {o}" for o in OMENS),
            *(k.partition("/")[2] for k in craft_rules.materials()), *(n for p in pools.values() for n in [*p["essences"], *p["runes"]])}


def costs(names: set[str]) -> dict:
    try:
        end, sold = exchange_feed.recent(6, prices.LEAGUE)
        return {"at": datetime.fromtimestamp(end, timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "div": {n: round(sold[n][0], 6) for n in sorted(names) if n in sold}}
    except Exception as e:  # noqa: BLE001 no feed must not stop the rest: the page then shows steps without what they cost
        print(f"WARNING: no material prices: {e}")
        return {"at": "", "div": {}}


def fresh(folder: Path, oldest: float = 3) -> str:
    """Reads the material prices again when the saved ones are this many hours old: every craft's cost rests on them. What nobody sold in these hours keeps its last price."""
    file = folder / "index.json"
    if not file.is_file():
        return ""
    index = json.loads(file.read_text(encoding="utf-8"))
    was = index["prices"]
    hours = (datetime.now(timezone.utc) - datetime.fromisoformat(was["at"].replace("Z", "+00:00"))).total_seconds() / 3600 if was.get("at") else 9999
    if hours < oldest:
        return ""
    now = costs(material_names({p: json.loads((folder / f"{p}.json").read_text(encoding="utf-8")) for p in {b["pool"] for b in index["bases"]}}))
    if not now["div"]:
        return f"WARNING: the material prices are from {was.get('at') or 'no known time'} and could not be read again."
    index["prices"] = {"at": now["at"], "div": {**was["div"], **now["div"]}}
    part = file.with_name(f"index.{os.getpid()}.part")   # a search that reads it meanwhile gets the old or the new one, never half
    part.write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(part, file)
    return f"Read the material prices again: they were from {was.get('at') or 'no known time'}."


def build(folder: Path) -> None:
    if not modlib.MODS.exists():
        raise SystemExit("the game tables aren't here: run python tools/setup_toolkit.py first")
    by_id, runes, bases = {m["id"]: m for m in db.rows(modlib.MODS)}, socketables(), usable()
    pools = {b["mod_pool"]: pool_file(b["mod_pool"], b["item_class"], b["class_name"], by_id, runes) for b in {b["mod_pool"]: b for b in bases}.values()}
    folder.mkdir(parents=True, exist_ok=True)
    rolls = [m for p in pools.values() for m in p["mods"] if m["src"] == "roll"]
    keep, hit = ("armour", "evasion", "energy_shield"), hits()
    index = {"made_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "game_version": game_version(),
             "weights": sum("weight" in m for m in rolls), "reveals": reveals.shares(), "rolls": len(rolls), "prices": costs(material_names(pools)), 
             "opens": dict(table("select rune, opens from craft_opener")), "bases": [{"name": b["name"], "pool": b["mod_pool"], "kind": b["item_class"], "level": b["drop_level"], "implicits": [i["text"] for i in b["implicits"]],
                                        **{k: b["properties"][k] for k in keep if b["properties"].get(k)}, **(hit.get(b["name"], {}) if b["item_class"] in martial() else {})} for b in {b["name"]: b for b in bases}.values()]}
    for name, data in [("index", index), *pools.items()]:
        (folder / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(pools)} item types, {len(index['bases'])} bases, {index['weights']} of {index['rolls']} rolls with a weight, {len(index['prices']['div'])} material prices: {folder}")
    if not hit:
        print("WARNING: Path of Building's files aren't here, so weapons show no damage: python tools/pob_sync.py, then build again")
    if not index["weights"]:
        print("No weights in this copy: python tools/get.py weights loads them, then build again")


def game_version() -> str:
    return (re.search(r"Game (\d[\w.]*\w)", (ROOT / "data/item-mods/essences.md").read_text(encoding="utf-8")) or ["", "unknown"])[1]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", type=Path)
    sub.add_parser("rules")
    a = p.parse_args()
    if a.cmd == "build":
        build(a.out or paths.private("crafting", "sim"))
    else:
        RULES.write_text(rules(), encoding="utf-8", newline="\n")
        print(f"the crafting tables are in {RULES.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
