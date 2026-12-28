#!/usr/bin/env python3
"""The gear the player already owns, so that a build counts it as free.

  python tools/owned.py list [words]            what is owned, by slot; words narrow it by name, base or modifier
  python tools/owned.py add <file>              items copied in game: the recorder's saved list (its document as JSON) or their plain texts
  python tools/owned.py say "Radiant Grief" --why "said so on 28 Dec"    owned by the player's word, rolls unknown until it is copied
  python tools/owned.py gone <id or name>       sold, given away or used up
  python tools/owned.py marks <file>            what the owner marked as gone on the page (its store's document prefs/gear, as JSON)
  python tools/owned.py page                    write what the app's Gear page reads (add, say and gone do it too)

Two sources: what was copied (kept in the private folder's gear/gear.json) and what the player's saved characters wear
(characters.py), read again each time. Items the player has on sale are not in it: they are meant to go.
upgrades.py, gear_search.py, skill_test.py, obtainable.py and shopping_list.py ask here, and price an owned unique at 0. upgrades.py
also tries every owned piece whose rolls are known in its slot, rares too.

Limits: a character is as old as its last reading, and something worn by one character is taken as free for another. An owned unique
counts whatever its rolls are, so look at them when the build needs a high one. Two copies that are the same to the letter are one.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import paths  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TAG = re.compile(r"\s*\((implicit|enchant|rune|fractured|desecrated|crafted)\)$")
TOP = ("implicit", "enchant", "rune")      # lines PoB keeps above the rolled ones
# item class, as the game and the item table write it, to the slots it goes in
SLOTS = {"helmet": ["Helmet"], "body armour": ["Body Armour"], "glove": ["Gloves"], "boot": ["Boots"], "amulet": ["Amulet"], "ring": ["Ring 1", "Ring 2"],
         "belt": ["Belt"], "quiver": ["Weapon 2"], "shield": ["Weapon 2"], "buckler": ["Weapon 2"], "foc": ["Weapon 2"], "targe": ["Weapon 2"],
         "charm": ["Charm"], "flask": ["Flask"], "jewel": ["Jewel"]}


def folder() -> Path:
    return paths.private("gear")


def kept() -> dict:
    file = folder() / "gear.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {"items": [], "gone": {}}


def keep(all_: dict) -> None:
    folder().mkdir(parents=True, exist_ok=True)
    new = folder() / "gear.json.new"
    new.write_text(json.dumps(all_, ensure_ascii=False, indent=1), encoding="utf-8")
    new.replace(folder() / "gear.json")
    everything.cache_clear()


@lru_cache(None)
def bases() -> dict[str, str]:
    return {b["name"]: b["class_name"] or b["item_class"] or "" for b in db.rows(ROOT / "data/item-bases/bases.jsonl")}


def slots(base: str, item_class: str = "") -> list[str]:
    """Where it can be worn. Everything held that isn't an off hand is a weapon."""
    kind = (bases().get(base) or item_class).lower()
    if not kind:
        return []
    found = next((v for k, v in SLOTS.items() if re.search(rf"\b{k}|{k}s?$", kind)), None)
    return found or (["Weapon 1"] if re.search(r"wand|staff|stave|bow|sword|mace|axe|spear|flail|dagger|claw|sceptre|talisman", kind) else [])


def key(text: str) -> str:
    return hashlib.sha256("\n".join(x.strip() for x in text.strip().splitlines()).encode()).hexdigest()[:10]


def read(text: str) -> dict:
    """An item as the game copies it (Ctrl+C or Ctrl+Alt+C): name, base, rarity, modifiers and the text PoB takes."""
    parts = [[x.strip() for x in p.splitlines() if x.strip()] for p in re.split(r"^-{4,}\s*$", text, flags=re.M)]
    head = {k: v.strip() for k, _, v in (x.partition(":") for x in parts[0]) if _}
    names = [x for x in parts[0] if not re.match(r"(Item Class|Rarity):", x)]
    if "Rarity" not in head or not names:
        raise ValueError(f"no item copied in game: {text.strip()[:60]!r}")
    rarity = head["Rarity"].lower()
    name, base = names[0], names[-1]
    if base not in bases():      # a magic item has its base inside its name
        base = max((b for b in bases() if re.search(rf"\b{re.escape(b)}\b", base)), key=len, default="")
    flavour = next((u["flavour"] for u in db.rows(ROOT / "data/uniques/uniques.jsonl") if u["name"] == name), "") or ""
    top, body, level, state, kind = [], [], None, [], ""
    for line in (x for p in parts[1:] for x in ["", *p]):
        if not line:
            kind = ""
        elif found := re.fullmatch(r"Item Level: (\d+)", line):
            level = int(found[1])
        elif line in ("Corrupted", "Mirrored"):
            state.append(line)
        elif line.startswith("{"):
            kind = next((k for k in ("implicit", "enchant", "rune", "fractured", "desecrated", "crafted") if k in line.split('"')[0].lower()), "rolled")
        elif not line.startswith("(") and not re.match(r"(?!Grants Skill|Bonded)[\w' ]+:( |$)", line) and line.strip('"') not in flavour:
            tag = TAG.search(line)
            plain = re.sub(r"(?<=\d)\(-?[\d.]+--?[\d.]+\)", "", TAG.sub("", line)).removesuffix(" \u2014 Unscalable Value")
            what = tag[1] if tag else kind
            if what or re.search(r"\d", line) or rarity == "unique":
                (top if what in TOP else body).append((what, plain))
    quality = re.search(r"^Quality.*?\+(\d+)%", text, re.M)
    row = {"name": name, "base": base, "rarity": rarity, "class": head.get("Item Class", ""), "mods": [x for _, x in top + body], "top": len(top), "text": text.strip()}
    if base and slots(base):
        row["pob"] = "\n".join([f"Rarity: {rarity.upper()}", *([name, base] if rarity in ("rare", "unique") else [name]), *([f"Item Level: {level}"] if level else []),
                                *([f"Quality: {quality[1]}"] if quality else []), f"Implicits: {len(top)}",
                                *("".join("{%s}" % w for w in [k] if w != "implicit") + x for k, x in top), *(x for _, x in body), *state])
    return row


def split_texts(text: str) -> list[str]:
    return [x.strip() for x in re.split(r"(?m)^(?=Item Class: )", text) if x.strip().startswith("Item Class: ")]


def rolled(line: str) -> str:
    """A line of a PoB item with the number it rolled instead of its range, and without PoB's own marks."""
    at = re.search(r"\{range:([-\d.,]+)\}", line)
    shares = [float(x) for x in at[1].split(",")] if at else [0.5]
    line = re.sub(r"\{[^}]*\}", "", line).strip()

    def one(m: re.Match) -> str:
        low, high = float(m[1]), float(m[2])
        got = low + (shares.pop(0) if len(shares) > 1 else shares[0]) * (high - low)
        whole = "." not in m[1] + m[2]
        return f"{int(got + 0.5) if whole else round(got, 2):g}"
    return re.sub(r"\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)", one, line)


def top_lines(raw: list[str]) -> int:
    """How many lines after "Implicits:" weren't rolled on the item: implicits, runes, enchantments."""
    at = next((x for x in raw if x.startswith("Implicits:")), "Implicits: 0")
    return int(at.split(":")[1])


def worn() -> list[dict]:
    """What the saved characters wear, from their build files."""
    out = []
    for file in sorted(paths.private("characters").glob("*.xml")):
        about = file.with_suffix(".json")
        about = json.loads(about.read_text(encoding="utf-8")) if about.exists() else {}
        for item in ET.parse(file).getroot().iter("Item"):
            raw = [x.strip() for x in (item.text or "").strip().splitlines()]
            lines = [rolled(x) for x in raw]
            if len(lines) < 2 or not lines[0].startswith("Rarity: "):
                continue
            rarity = lines[0][8:].lower()
            base = lines[2] if rarity in ("rare", "unique") and len(lines) > 2 else max((b for b in bases() if b in lines[1]), key=len, default="")
            at = next((i for i, x in enumerate(lines) if x.startswith("Implicits:")), len(lines))
            out.append({"id": key(item.text), "name": lines[1], "base": base, "rarity": rarity, "mods": lines[at + 1:], "top": top_lines(raw), "pob": item.text.strip(),
                        "worn_by": about.get("name", file.stem), "class": about.get("class", ""), "at": about.get("updated", "")})
    return out


@lru_cache(None)
def everything() -> list[dict]:
    """Every owned item once. A copied item says more than the same one read off a character, and that more than the player's word."""
    own = kept()
    out: list[dict] = []
    for x in [*[i for i in own["items"] if "text" in i], *worn(), *[i for i in own["items"] if "text" not in i]]:
        same = next((y for y in out if y["name"] == x["name"] and (y["base"] == x["base"] or not x["base"])), None)
        if x["id"] in own["gone"]:
            continue
        if same and not ("text" in same and "text" in x):
            for k in ("worn_by", "pob"):
                if k in x:
                    same.setdefault(k, x[k])
            continue
        out.append(dict(x))
    return out


def unique(name: str, roll: str | None = None) -> dict | None:
    """The owned unique of this name. roll: "+3 to Level of all Skills" kinds differ by it, so then it must be on the item."""
    for x in everything():
        if x["rarity"] == "unique" and x["name"].lower() == name.lower():
            if not roll or any(re.search(rf"^\+{roll} to Level of all .*Skills", m) for m in x["mods"]):
                return x
    return None


def says(x: dict) -> str:
    return "owned" + (f", worn by {x['worn_by']}" if x.get("worn_by") else "") + ("" if x.get("mods") else ", rolls unknown")


def add(file: Path) -> str:
    raw = file.read_text(encoding="utf-8")
    try:
        doc = json.loads(raw)
        texts = [(i["text"], str(i.get("at", ""))) for i in (doc.get("data") or doc)["items"]]
    except json.JSONDecodeError:
        texts = [(t, "9") for t in split_texts(raw)]
    own, new, bad = kept(), 0, []
    have = {i["id"] for i in own["items"]}
    for t, at in texts:
        try:
            row = {"id": key(t), **read(t), "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        except ValueError as e:
            bad.append(str(e))
            continue
        if at > own["gone"].get(row["id"], "~"):   # copied again after it was sold: it is back
            del own["gone"][row["id"]]
        if row["id"] not in have:
            own["items"].append(row)
            have.add(row["id"])
            new += 1
    keep(own)
    return "\n".join([f"{new} new, {len(texts) - new - len(bad)} already there, {len(bad)} not read.", *bad])


def say(names: list[str], why: str) -> str:
    known = {u["name"].lower(): u for u in db.rows(ROOT / "data/uniques/uniques.jsonl")}
    if odd := [n for n in names if n.lower() not in known]:
        raise SystemExit(f"no unique called {', '.join(odd)}. A rare has to be copied: its rolls are what it is")
    own = kept()
    for n in names:
        u = known[n.lower()]
        own["gone"].pop(key(u["name"]), None)
        if not unique(n) and key(u["name"]) not in {i["id"] for i in own["items"]}:
            own["items"].append({"id": key(u["name"]), "name": u["name"], "base": u["base_type"], "rarity": "unique", "mods": [], "why": why,
                                 "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    keep(own)
    return f"{len(names)} noted."


def gone(what: str) -> str:
    hits = [x for x in everything() if x["id"] == what or x["name"].lower() == what.lower()]
    if len(hits) != 1:
        raise SystemExit("nothing owned is called that" if not hits else "several are: give an id. " + ", ".join(f"{x['id']} {x['base']}" for x in hits))
    own = kept()
    own["gone"][hits[0]["id"]] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    keep(own)
    return f"{hits[0]['name']} is no longer counted as owned."


def marks(file: Path) -> str:
    """What the owner marked as gone on the app's Gear page: its document prefs/gear, {"gone": {id: time}}."""
    doc = json.loads(file.read_text(encoding="utf-8"))
    new = {k: v for k, v in ((doc.get("data") or doc).get("gone") or {}).items()}
    own = kept()
    before = len(own["gone"])
    own["gone"].update(new)
    keep(own)
    return f"{len(own['gone']) - before} more marked as gone."


def show(words: str) -> str:
    rows = [x for x in everything() if words.lower() in " ".join([x["name"], x["base"], *x["mods"]]).lower()]
    out = [f"{len(rows)} items"]
    for x in sorted(rows, key=lambda x: (slots(x["base"], x.get("class", "")) or ["~"], x["name"])):
        out.append(f"{x['id']}  {(slots(x['base']) or ['other'])[0]:12} {x['name']}, {x['base']} ({x['rarity']}; {says(x)})" + "".join(f"\n              {m}" for m in x["mods"] if words))
    return "\n".join(out)


GROUPS = {"Weapon 1": "Weapons", "Weapon 2": "Off hands", "Helmet": "Helmets", "Amulet": "Amulets", "Ring 1": "Rings", "Belt": "Belts", "Flask": "Flasks", "Charm": "Charms", "Jewel": "Jewels"}


def page() -> str:
    """The Gear page's file, app/gear/gear.json in the private folder, pictures inside it."""
    from campaign_kit import pictures
    rows = []
    for x in everything():
        n = x.get("top", 0)
        slot = (slots(x["base"], x.get("class", "")) or [""])[0]
        rows.append({"id": x["id"], "name": x["name"], "base": "" if x["base"] == x["name"] else x["base"], "rarity": x["rarity"], "group": GROUPS.get(slot, slot or "Other"),
                     "top": x["mods"][:n], "mods": x["mods"][n:], "worn_by": x.get("worn_by", ""), "class": x["class"] if x.get("worn_by") and "text" not in x else "",
                     "at": x.get("at", ""), "copy": x.get("text", ""), "art": x["name"] if x["rarity"] == "unique" else x["base"]})
    out = paths.private("app") / "gear"
    out.mkdir(parents=True, exist_ok=True)
    art = pictures({r["art"] for r in rows if r["art"]})
    (out / "gear.json").write_text(json.dumps({"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "items": rows, "gone": sorted(kept()["gone"]), "pictures": art}, ensure_ascii=False), encoding="utf-8")
    return f"The Gear page shows {len(rows)} items."


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    sub.add_parser("page")
    sub.add_parser("marks").add_argument("file", type=Path)
    sub.add_parser("list").add_argument("words", nargs="*")
    sub.add_parser("add").add_argument("file", type=Path)
    p = sub.add_parser("say")
    p.add_argument("names", nargs="+")
    p.add_argument("--why", required=True)
    sub.add_parser("gone").add_argument("what")
    a = ap.parse_args()
    print({"list": lambda: show(" ".join(a.words)), "add": lambda: add(a.file), "say": lambda: say(a.names, a.why), "gone": lambda: gone(a.what), "marks": lambda: marks(a.file), "page": page}[a.do]())
    if a.do in ("add", "say", "gone", "marks"):
        print(page())
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
