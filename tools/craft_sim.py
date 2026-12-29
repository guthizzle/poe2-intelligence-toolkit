#!/usr/bin/env python3
"""The data behind the app's craft simulator: every line each base can roll, what essences, bones and runes add, and what materials cost.

  python tools/craft_sim.py build [--out <folder>]        write it for this copy: crafting/sim/ in the private folder
  python tools/craft_sim.py check [file ...]              do the walkthroughs name real bases, materials and steps, and does each
        essence give what its step says? Without a file: the shipped examples and crafting/guides.json in the private folder
  python tools/craft_sim.py recipes                       walkthroughs for every craft in crafting/steps.json that follows the usual
        weapon recipe, into crafting/guides.json; tools/craft_doc.py build does this too. Other recipes are written by hand there
  python tools/craft_sim.py rules                         app/rules.js from the crafting tables (schema/craft.sql), after a change there

The simulator (projects/craft-planner/app/sim.js) holds the rules and no data. The data is written to the private folder, because the
weights are poe2db's, for personal use only: they never go into Git or into a page's own files. `python tools/get.py weights` loads
them. Without them the simulator still shows every line that can roll, says that the odds aren't known, and practises with guessed ones.
Run build again after a new patch, after loading weights and to refresh the material prices.
A walkthrough's fields: projects/craft-planner/README.md. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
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
EXAMPLES = ROOT / "projects/craft-planner/walkthroughs.json"
RULES = ROOT / "projects/craft-planner/app/rules.js"
SOURCES = {"item": "roll", "desecrated": "abyss", "conquerors": "blood"}
ORBS = ["Orb of Transmutation", "Orb of Augmentation", "Regal Orb", "Exalted Orb", "Chaos Orb"]
OTHERS = ["Orb of Alchemy", "Orb of Annulment", "Fracturing Orb", "Divine Orb", "Artificer's Orb", "Vaal Orb", "Orb of Chance"]
OMENS = ["Whittling", "Light", "Abyssal Echoes", "the Sovereign", "the Liege", "the Blackblooded", "Chance", "Greater Exaltation", "Greater Annulment",
         *(f"{side} {what}" for side in ("Sinistral", "Dextral") for what in
           ("Erasure", "Alchemy", "Coronation", "Exaltation", "Annulment", "Crystallisation", "Necromancy"))]


def table(query: str) -> list[tuple]:
    return craft_rules.tables().execute(query).fetchall()


def martial() -> set[str]:
    return {c for c, in table("select class from craft_class where martial")}


def rules() -> str:
    """app/rules.js: what the crafting tables say, as the simulator's code reads it."""
    fits, group = {}, lambda rows: {k: [v for a, v in rows if a == k] for k in dict.fromkeys(a for a, _ in rows)}
    kinds = {c: {"kind": k, "martial": bool(m), "sockets": n} for c, k, m, n in table("select class, kind, martial, sockets from craft_class")}
    of = group(table("select kind, class from craft_class"))
    for name, what, value in table("select material, what, value from craft_material_fits where what != 'rarity'"):
        fits.setdefault(name, []).extend(of[value] if what == "kind" else [value])
    works = group(table("select material, value from craft_material_fits where what = 'rarity'"))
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
    for tag, in table("select opens from craft_opener"):
        for r in rows_of(page, f"special: {tag} tag"):
            if (m := by_id.get(r[-1].strip("`"))) and m["generation_type"] in ("prefix", "suffix"):
                add(m, tag, weight=int(r[5]) if r[5].isdigit() else None)
    essences: dict[str, list[int]] = {}
    for name, level, mod, *_ in rows_of(page, "essence"):
        if (m := by_id.get(mod.strip("`"))) and m["generation_type"] in ("prefix", "suffix"):
            essences.setdefault(name, []).append(add(m, "essence", int(level) if level.isdigit() else None))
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
    return {*ORBS, *OTHERS, *(f"{g} {o}" for g in ("Greater", "Perfect") for o in ORBS), *(f"Omen of {o}" for o in OMENS),
            *(k.partition("/")[2] for k in craft_rules.materials()), *(n for p in pools.values() for n in [*p["essences"], *p["runes"]])}


def costs(names: set[str]) -> dict:
    try:
        end, sold = exchange_feed.recent(6, prices.LEAGUE)
        return {"at": datetime.fromtimestamp(end, timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "div": {n: round(sold[n][0], 6) for n in sorted(names) if n in sold}}
    except Exception as e:  # noqa: BLE001 no feed must not stop the rest: the page then shows steps without what they cost
        print(f"WARNING: no material prices: {e}")
        return {"at": "", "div": {}}


def build(folder: Path) -> None:
    if not modlib.MODS.exists():
        raise SystemExit("the game tables aren't here: run python tools/setup_toolkit.py first")
    wrong = check([EXAMPLES])
    if wrong:
        raise SystemExit("\n".join(wrong))
    by_id, runes, bases = {m["id"]: m for m in db.rows(modlib.MODS)}, socketables(), usable()
    pools = {b["mod_pool"]: pool_file(b["mod_pool"], b["item_class"], b["class_name"], by_id, runes) for b in {b["mod_pool"]: b for b in bases}.values()}
    folder.mkdir(parents=True, exist_ok=True)
    rolls = [m for p in pools.values() for m in p["mods"] if m["src"] == "roll"]
    keep, hit = ("armour", "evasion", "energy_shield"), hits()
    index = {"made_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "game_version": game_version(),
             "weights": sum("weight" in m for m in rolls), "reveals": reveals.shares(), "rolls": len(rolls), "prices": costs(material_names(pools)), "examples": json.loads(EXAMPLES.read_text(encoding="utf-8")),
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


# --- walkthroughs -----------------------------------------------------------------
def problems(key: str, g: dict) -> list[str]:
    base = craft_rules.bases().get(g.get("base", ""))
    if not base or not base["mod_pool"]:
        return [f"{key}: no craftable base is called {g.get('base')!r}"]
    out, ids = [], [s.get("id") for s in g.get("steps", [])]
    if not ids and g.get("later"):  # saved for later: the app shows its text instead of steps
        return []
    if not ids or len(set(ids)) != len(ids) or not all(ids):
        out.append("every step needs an id of its own")
    names = {"Reveal"} | material_names({}) | {n for n, target, _ in socketables() if fits(target, base["item_class"], base["class_name"])}
    out += ["every keep needs an if and a say" for k in g.get("keep", []) if not (k.get("if") and k.get("say"))]
    out += ["every one of values needs an if and a worth, best first" for v in g.get("values", []) if not v.get("if") or not v.get("worth") or v["worth"] != sorted(v["worth"], reverse=True)]
    for s in g.get("steps", []):
        said = f"step {s.get('id')}"
        if not s.get("title"):
            out.append(f"{said} has no title")
        name = s.get("use", "")
        if name:
            page = "essences/" if "Essence" in name else "verisium/" if name.endswith(" Alloy") else next((k.partition("/")[0] + "/" for k in craft_rules.materials() if k.partition("/")[2] == name), "")
            if page:
                bad = craft_rules.material(page + name, base, g.get("ilvl", 82))
                out += [f"{said}: {bad}"] if bad else []
                if page in ("essences/", "verisium/"):
                    adds = " / ".join(craft_rules.adds(name, base["mod_pool"]))
                    if not s.get("gives"):
                        out.append(f"{said}: say in \"gives\" what {name} adds. The data says: {adds}")
                    elif s["gives"].lower() not in adds.lower():
                        out.append(f"{said}: {name} doesn't give {s['gives']!r} on this base. It gives: {adds}")
            elif name not in names:
                out.append(f"{said}: the simulator doesn't know {name!r}")
        out += [f"{said}: no omen is called {o!r}" for o in s.get("omens", []) if o not in names]
        ways = [*s.get("next", []), *s.get("leave", []), *([s["first"]] if "first" in s else []), *([{"go": s["past"]}] if "past" in s else [])]
        out += [f"{said} goes to {n.get('go')!r}, which isn't a step, again, next, new, done or stop" for n in ways if n.get("go", "next") not in {*ids, "again", "next", "new", "done", "stop"}]
    return [f"{key}: {x}" for x in out]


def check(files: list[Path]) -> list[str]:
    return [p for f in files if f.exists() for key, g in json.loads(f.read_text(encoding="utf-8")).items() for p in problems(key, g)]


DAMAGE = {"any": [{"side": "prefix", "is": t} for t in ("#% increased physical damage", "adds # to # physical damage", "#% increased physical damage / +# to accuracy rating",
                                                        "adds # to # fire damage", "adds # to # cold damage", "adds # to # lightning damage")]
          + [{"side": "prefix", "has": "% increased physical damage / "}]}
JUNK = {"side": "prefix", "not": DAMAGE}


def weak(craft: dict) -> dict | None:
    """The bone's lines that the craft marks and replaces before the last prefix, from its own `redo`: { physical, flat, elemental }, the least that is kept:
    increased physical damage, and both numbers together for added physical and for added elemental damage. None when the craft doesn't say."""
    least = craft.get("redo")
    return least and {"made": "abyss", "not": {"any": [{"has": "% increased physical damage", "min": least["physical"]}, {"is": "adds # to # physical damage", "sum": least["flat"]},
                                                        *({"is": f"adds # to # {kind} damage", "sum": least["elemental"]} for kind in ("fire", "cold", "lightning"))]}}


def line_of(text: str) -> dict:
    """What a trade search asks for, as the walkthrough's own condition: the text with # for its numbers, and the least they add up to."""
    return {"is": re.sub(r"\d+(?:\.\d+)?", "#", text), "sum": sum(float(x) for x in re.findall(r"\d+(?:\.\d+)?", text))}


def weapon(craft: dict) -> dict | None:
    """The recipe most weapon crafts share, as a walkthrough: magic start with +levels, Greater Essence of Haste, a full suffix side, a
    bone, the last prefix. None when the craft is another recipe."""
    use = {m["name"]: m for m in craft.get("materials", [])}
    search = (craft.get("buy") or [{}])[0].get("search") or {}
    levels = next((m for m in search.get("mod") or [] if re.fullmatch(r"\+\d to Level of all \w+ Skills", m)), "")
    base = craft_rules.bases().get(search.get("item", ""))
    if not (base and levels and search.get("rarity") == "magic" and search.get("any") and {"Greater Essence of Haste", "Omen of Dextral Exaltation", "Preserved Jawbone"} <= set(use)):
        return None
    plus, lord = line_of(levels), next((o for o in craft_rules.LORDS if o in use), "")
    skills = {"is": plus["is"], "min": plus["sum"]}
    rune = next((n for n in use if n.endswith(" Rune")), "")
    echoes, two = "Omen of Abyssal Echoes" in use, base["item_class"] not in {"Spear", "Dagger", "Claw", "Flail", "One Hand Axe", "One Hand Mace", "One Hand Sword"}
    least = re.search(r"show(?: now)? ([\d,]+) or more", " ".join(craft["steps"]))
    speed = craft_rules.adds("Greater Essence of Haste", base["mod_pool"])[0]
    finish, bad, mark = "runes" if rune else "done", weak(craft), {"line": {"made": "mark"}}
    steps = [
        {"id": "haste", "title": "Add attack speed", "use": "Greater Essence of Haste", "gives": speed, "when": {"rarity": "magic"}, "why": "The item turns rare and keeps both lines.",
         "check": "It is a magic item without attack speed.", "next": [{"go": "suffix"}]},
        {"id": "suffix", "title": "Fill the third suffix", "use": "Greater Exalted Orb", "omens": ["Omen of Dextral Exaltation"], "when": {"all": [{"rarity": "rare"}, {"open": "suffix"}]},
         "why": "It doesn’t matter which line it is. With the suffixes full, everything after this lands as a prefix.", "next": [{"if": {"open": "suffix"}, "say": "A suffix is still open.", "go": "again"}, {"go": "bone"}]},
        {"id": "bone", "title": "Add the bone", "use": "Preserved Jawbone", "omens": [o for o in (lord, "Omen of Abyssal Echoes" if echoes else "") if o],
         "when": {"all": [{"rarity": "rare"}, {"full": "suffix"}, {"open": "prefix"}, {"not": {"made": "abyss"}}]}, "check": "All three suffixes are full, so it can only land as a prefix.",
         "why": "You choose one of three lines in the next step." + (" This lord has so few prefixes here that the one you want is among the three." if lord else ""), "next": [{"go": "reveal"}]},
        {"id": "reveal", "title": "Reveal it at the Well of Souls", "use": "Reveal", "when": {"hidden": True}, "take": "damage", **({"gain": 90} if echoes else {}),
         "check": "Take the option that adds the most damage." + (" If none adds much, use the omen’s one reroll." if echoes else ""), "next": [{"if": mark, "say": "The marks can be reforged.", "go": "repair"}, {"if": {"line": bad}, "say": "It is a weak line.", "go": "redo"}, {"say": "It is good enough.", "go": "last"}] if bad else [{"go": "last"}]},
        {"id": "last", "title": "Fill the last prefix", "use": "Greater Exalted Orb", "when": {"all": [{"full": "suffix"}, {"open": "prefix"}, {"made": "abyss", "hidden": False}]},
         "why": "Only a prefix is open, so you need no omen.", "next": [{"if": {"last": DAMAGE}, "say": "It adds damage.", "go": finish}, {"say": "It adds no damage.", "go": "repair"}]},
        {"id": "repair", "title": "Swap the prefix that adds no damage", "use": "Sanguine Iron", "mark": JUNK,
         "when": {"all": [{"full": "prefix"}, {"full": "suffix"}, {"line": JUNK}, {"not": {"locked": True}}]}, "check": "Mark only that one prefix, then reforge once.",
         "why": "The new line is locked for good, so nothing else can follow it.", "next": [{"go": finish}]}]
    if bad:
        last, repair = steps[4], steps[5]
        last["first"] = {"if": {"all": [{"line": bad}, {"not": mark}, {"not": {"locked": True}}, {"open": "prefix"}]}, "go": "redo", "not": "Good enough: exalt this one."}
        last["next"].insert(0, {"if": mark, "say": "The mark can be reforged.", "go": "repair"})
        repair |= {"title": "Mark what is weak, then reforge", "more": {"if": mark, "mark": bad}, "check": "Mark only what is named here, then reforge once, at the very end.",
                   "why": "The new lines are locked for good, and nothing on the item can be marked after that."}
        steps.insert(4, {"id": "redo", "title": "Redo the weak line from the bone", "use": "Sanguine Iron", "hold": True, "mark": bad, "past": "last",
                         "when": {"all": [{"rarity": "rare"}, {"full": "suffix"}, {"open": "prefix"}, {"line": bad}, {"not": mark}, {"not": {"locked": True}}]},
                         "check": "Don’t exalt or reforge it. The mark makes room for a second bone, and step 3 is next.",
                         "why": "The line that the second bone brings is better on average than one from an exalt.",
                         "next": [{"go": "bone"}], "leave": [{"say": "Exalt instead", "go": "last"}]})
    if rune:
        n = 2 if two else 1
        steps.append({"id": "runes", "title": "Sockets and runes", "use": rune, "count": n, "also": {"Artificer's Orb": n}, **({"skip": {"not": {"damage": int(least[1].replace(",", ""))}}} if least else {}),
                      "when": {"all": [{"full": "prefix"}, {"full": "suffix"}, {"any": [{"not": {"line": JUNK}}, {"locked": True}]}]},
                      "check": (f"Only when it shows {least[1]} or more damage. " if least else "") + "Skip quality: the trade site already counts it.", "next": [{"go": "done"}]})
    return {"base": search["item"], "ilvl": 81, "made_by": "recipes", "goal": f"{levels}, attack speed and three damage lines",
            "start": {"rarity": "magic", "mods": [skills, {"any": [line_of(x) for x in search["any"]]}]}, "steps": steps}


def recipes() -> list[str]:
    """Walkthroughs for every craft on the owner's list that follows the usual weapon recipe. One written by hand is left alone."""
    listed, mine = paths.private("crafting", "steps.json"), paths.private("crafting", "guides.json")
    if not listed.exists():
        return []
    have = json.loads(mine.read_text(encoding="utf-8")) if mine.exists() else {}
    made = {c["id"]: g for c in json.loads(listed.read_text(encoding="utf-8"))["crafts"] if c["status"] != "old" and (c["id"] not in have or have[c["id"]].get("made_by") == "recipes") and (g := weapon(c))}
    bad = [p for k, g in made.items() for p in problems(k, g)]
    if bad:
        raise SystemExit("\n".join(bad))
    if have | made != have:
        mine.write_text(json.dumps(have | made, ensure_ascii=False, indent=1), encoding="utf-8")
    return list(made)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", type=Path)
    c = sub.add_parser("check")
    c.add_argument("files", nargs="*", type=Path)
    sub.add_parser("recipes")
    sub.add_parser("rules")
    a = p.parse_args()
    mine = paths.private("crafting", "guides.json")
    if a.cmd == "build":
        build(a.out or paths.private("crafting", "sim"))
        return 0
    if a.cmd == "rules":
        RULES.write_text(rules(), encoding="utf-8", newline="\n")
        print(f"the crafting tables are in {RULES.relative_to(ROOT)}")
        return 0
    if a.cmd == "check":
        bad = check(a.files or [EXAMPLES, mine])
        print("\n".join(bad) or "every walkthrough can be played")
        return int(bool(bad))
    print(f"walkthroughs for {len(recipes())} weapon crafts are in {mine}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
