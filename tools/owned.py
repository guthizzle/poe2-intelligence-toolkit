#!/usr/bin/env python3
"""The gear the player already owns, so that a build counts it as free.

  python tools/owned.py list [words]            what is owned, by slot; words narrow it by name, base or modifier
  python tools/owned.py add <file> [--account crafting-alt]        items copied in game: the recorder's saved list (its document as JSON) or their plain texts
  python tools/owned.py say "Radiant Grief" --why "said so on 28 Dec"    owned by the player's word, rolls unknown until it is copied
  python tools/owned.py gone <id or name>       sold, given away or used up
  python tools/owned.py marks <file>            what the owner marked as gone on the page (its store's document prefs/gear, as JSON)
  python tools/owned.py page                    write what the app's Gear page reads (add, say and gone do it too)

Every item is a row of the table owned_item in db/records.sqlite, and every roll one of owned_roll, so
`python tools/records.py sql` answers anything about them. Each is saved as gear/items/<id>.json in the private folder. They come from what was
copied in game, from what the saved characters wear (characters.py), and from the player's word. Two sources of one item are two rows:
the one that says less has the other's id in `same_as` and state "same item". Items the player has on sale aren't in it: they are meant to go.
upgrades.py, gear_search.py, skill_test.py, obtainable.py and shopping_list.py ask here, and price an owned unique at 0. upgrades.py
also tries every owned piece whose rolls are known in its slot, rares too.

Every item belongs to one of the owner's accounts (tools/accounts.py): "main", "crafting-alt", or "unknown" when nobody said, which counts for
neither. Only the gear of the account that the open job is for counts as owned: main's, unless the job was started with --account.
An `add`, `say` or characters.py `save` without --account keeps an item's account, or takes the recorded list's own "account".

Limits: a character is as old as its last reading, and something worn by one character is taken as free for another. An owned unique
counts whatever its rolls are, so look at them when the build needs a high one. Two copies that are the same to the letter are one.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import accounts  # noqa: E402
import db  # noqa: E402
import paths  # noqa: E402
import records  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TAG = re.compile(r"\s*\((implicit|enchant|rune|fractured|desecrated|crafted)\)$")
TOP = ("implicit", "enchant", "rune")      # lines PoB keeps above the rolled ones
# item class, as the game and the item table write it, to the slots it goes in
SLOTS = {"helmet": ["Helmet"], "body armour": ["Body Armour"], "glove": ["Gloves"], "boot": ["Boots"], "amulet": ["Amulet"], "ring": ["Ring 1", "Ring 2"],
         "belt": ["Belt"], "quiver": ["Weapon 2"], "shield": ["Weapon 2"], "buckler": ["Weapon 2"], "foc": ["Weapon 2"], "targe": ["Weapon 2"],
         "charm": ["Charm"], "flask": ["Flask"], "jewel": ["Jewel"]}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def later(a: str, b: str) -> bool:
    """Whether time a is after time b, however each was written ("...Z", with milliseconds, "+00:00"). No time is before every time."""
    def at(x: str) -> datetime:
        try:
            t = datetime.fromisoformat(x)
        except (TypeError, ValueError):
            return datetime.min.replace(tzinfo=timezone.utc)
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    return at(a) > at(b)


def kept() -> dict[str, dict]:
    """Every row of owned_item as it was saved, by id: also what is gone, and the second row of an item two sources know."""
    return {r["id"]: r for r in records.rows("owned") if "id" in r}


def keep(rows: dict[str, dict]) -> None:
    """Settle which rows are the same item, then save the rows that changed, each in a file of its own."""
    before = kept()
    settle(rows)
    place = paths.private("gear", "items")
    place.mkdir(parents=True, exist_ok=True)
    for i, row in rows.items():
        if row != before.get(i):
            part = place / f"{i}.{secrets.token_hex(3)}.part"
            part.write_text(json.dumps(row, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(part, place / f"{i}.json")
    everything.cache_clear()


def settle(rows: dict[str, dict]) -> None:
    """A copied item says more than the same one read off a character, and that more than the player's word. Two copied ones are two items."""
    first: list[dict] = []
    for x in sorted(rows.values(), key=lambda x: ("copied", "worn", "said").index(x["source"])):
        x["account"] = accounts.of(x)
        x["same_as"] = ""
        if x["source"] != "worn":
            x["worn_by"] = ""
        if x["state"] == "gone":
            continue
        same = next((y for y in first if y["name"] == x["name"] and y["account"] == x["account"] and (y["base"] == x["base"] or not x["base"] or x["source"] == "said")), None)
        if same and x["source"] != "copied":
            x["state"], x["same_as"] = "same item", same["id"]
            same["worn_by"] = same["worn_by"] or x["worn_by"]
        else:
            x["state"] = "owned"
            first.append(x)


def new_row(i: str, source: str, name: str, base: str, rarity: str, **more) -> dict:
    return {"id": i, "name": name, "base": base, "slot": (slots(base, more.get("item_class", "")) or [""])[0], "rarity": rarity, "item_class": "", "item_level": None, "quality": None,
            "corrupted": "", "mirrored": "", "count": 1, "state": "owned", "source": source, "why": "", "list": "", "worn_by": "", "ascendancy": "", "recorded_at": now(),
            "gone_at": "", "same_as": "", "account": accounts.new(), "rolls": [], "text": ""} | more


@lru_cache(None)
def bases() -> dict[str, str]:
    return {b["name"]: b["class_name"] or b["item_class"] or "" for b in db.rows(ROOT / "data/item-bases/bases.jsonl")}


def slots(base: str, item_class: str = "") -> list[str]:
    """Where it can be worn. Everything held that isn't an off hand is a weapon."""
    kind = (bases().get(base) or item_class).lower()
    if not kind:
        return []
    found = next((v for k, v in SLOTS.items() if re.search(rf"\b{k}|{k}s?$", kind)), None)
    return found or (["Weapon 1"] if re.search(r"wand|staff|stave|bow|sword|mace|axe|spear|flail|dagger|claw|sceptre|talisman|trap", kind) else [])


def key(text: str) -> str:
    return hashlib.sha256("\n".join(x.strip() for x in text.strip().splitlines()).encode()).hexdigest()[:10]


def read(text: str) -> dict:
    """An item as the game copies it (Ctrl+C or Ctrl+Alt+C), as a row: what it is and each roll. The text stays with it as its source."""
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
    marked = any(x.startswith("{") for p in parts for x in p)      # Ctrl+Alt+C: every line of a modifier stands under its own heading
    top, body, level, state, kind = [], [], None, [], ""
    for line in (x for p in parts[1:] for x in ["", *p]):
        if not line:
            kind = ""
        elif found := re.fullmatch(r"Item Level: (\d+)", line):
            level = int(found[1])
        elif line in ("Corrupted", "Mirrored"):
            state.append(line)
        elif line.startswith("{"):
            kind = "enchant" if line.startswith("{ Enhancement") else next((k for k in ("implicit", "enchant", "rune", "fractured", "desecrated", "crafted") if k in line.split('"')[0].lower()), "rolled")
        elif not line.startswith("(") and not re.match(r"(?!Grants Skill|Bonded)[\w' ()]+:( |$)", line) and line.strip('"') not in flavour:
            tag = TAG.search(line)
            plain = re.sub(r"(?<=\d)\(-?[\d.]+(?:--?[\d.]+)?\)", "", TAG.sub("", line)).removesuffix(" \u2014 Unscalable Value").replace("+-", "-")
            what = tag[1] if tag else kind or ("skill" if line.startswith("Grants Skill") else "")
            if kind and not tag and plain[0].islower():      # the game broke one line in two
                (top if what in TOP else body)[-1] = (what, f"{(top if what in TOP else body)[-1][1]} {plain}")
            elif what or marked:
                if what:
                    (top if what in TOP else body).append((what, plain))
            elif re.search(r"\d", line) or rarity == "unique":
                body.append(("rolled", plain))
    quality, stack = re.search(r"^Quality.*?\+(\d+)%", text, re.M), re.search(r"^Stack Size: ([\d.,\s]+?)(?:/|$)", text, re.M)
    return new_row(key(text), "copied", name, base, rarity, item_class=head.get("Item Class", ""), item_level=level, quality=int(quality[1]) if quality else None,
                   **{x.lower(): "yes" for x in state}, count=int(re.sub(r"\D", "", stack[1])) if stack else 1,
                   rolls=[{"kind": k, "text": x} for k, x in top + body], text=text.strip())


def pob(x: dict) -> str:
    """The item as Path of Building takes it; empty when its rolls aren't known. A character's item is already written that way."""
    if x["source"] != "copied" or not x["slot"]:
        return x["text"] if x["source"] == "worn" else ""
    top = [r for r in x["rolls"] if r["kind"] in TOP]
    level = re.search(r"^Requires:.*?Level (\d+)", x["text"], re.M)      # the game's own, where a plan would reckon one from the item level
    return "\n".join([f"Rarity: {x['rarity'].upper()}", x["name"], *([x["base"]] if x["rarity"] in ("rare", "unique") else []),
                      *([f"Item Level: {x['item_level']}"] if x["item_level"] else []), *([f"Quality: {x['quality']}"] if x["quality"] else []), *([f"LevelReq: {level[1]}"] if level else []), f"Implicits: {len(top)}",
                      *(("" if r["kind"] == "implicit" else "{%s}" % r["kind"]) + r["text"] for r in top), *(r["text"] for r in x["rolls"] if r["kind"] not in TOP),
                      *(s.title() for s in ("corrupted", "mirrored") if x[s])])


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


def worn() -> dict[str, dict]:
    """What the saved characters wear, from their build files, as rows."""
    out, known = {}, {r["name"].lower(): r for r in records.rows("characters")}
    for file in sorted(paths.private("characters").glob("*.xml")):
        about = known.get(file.stem, {})
        for item in ET.parse(file).getroot().iter("Item"):
            raw = [x.strip() for x in (item.text or "").strip().splitlines()]
            if len(raw) < 2 or not raw[0].startswith("Rarity: "):
                continue
            rarity = raw[0][8:].lower()
            base = raw[2] if rarity in ("rare", "unique") and len(raw) > 2 else max((b for b in bases() if b in raw[1]), key=len, default="")
            at = next((i for i, x in enumerate(raw) if x.startswith("Implicits:")), len(raw))
            top = int(raw[at].split(":")[1]) if at < len(raw) else 0
            rolls = [{"kind": next((k for k in ("rune", "enchant", "fractured", "desecrated", "crafted") if "{%s}" % k in x), "implicit" if n < top else "rolled"), "text": rolled(x)}
                     for n, x in enumerate(raw[at + 1:]) if x not in ("Corrupted", "Mirrored")]
            number = lambda word: next((int(m[1]) for x in raw[:at] if (m := re.fullmatch(rf"{word}: \+?(\d+)%?", x))), None)
            out[key(item.text)] = new_row(key(item.text), "worn", raw[1], base, rarity, item_level=number("Item Level"), quality=number("Quality"), rolls=rolls, text=item.text.strip(),
                                          **{x.lower(): "yes" for x in ("Corrupted", "Mirrored") if x in raw}, worn_by=about.get("name", file.stem),
                                          ascendancy=about.get("class", "") or "", account=accounts.of(about), recorded_at=about.get("updated", ""))
    return out


def wear() -> None:
    """Take over what the saved characters wear now. What none of them wears any more isn't counted, unless it is known in another way."""
    rows, on = kept(), worn()
    for i, x in on.items():
        old = rows.get(i)
        if not old or old["state"] != "gone" or later(x["recorded_at"], old["gone_at"]):
            rows[i] = x
    for i, x in rows.items():
        if x["source"] == "worn" and i not in on and x["state"] != "gone":
            x |= {"state": "gone", "gone_at": now(), "why": "no saved character wears it any more"}
    keep(rows)


@lru_cache(None)
def everything(account: str | None = None) -> list[dict]:
    """Every item the job's account (or this one, or "all") owns, once, with `mods` (its rolls as text, the first `top` of them not rolled) and `pob` where its rolls are known."""
    rows, out, account = kept(), [], account or accounts.job()
    for x in rows.values():
        if x["state"] != "owned" or account not in ("all", accounts.of(x)):
            continue
        rolls = sorted(x["rolls"], key=lambda r: r["kind"] not in TOP)
        same = next((y for y in rows.values() if y["same_as"] == x["id"] and y["source"] == "worn"), None)
        item = pob(x) or (pob(same) if same else "")
        out.append(x | {"mods": [r["text"] for r in rolls], "top": sum(r["kind"] in TOP for r in rolls)} | ({"pob": item} if item else {}))
    return out


def unique(name: str, roll: str | None = None) -> dict | None:
    """The owned unique of this name. roll: "+3 to Level of all Skills" kinds differ by it, so then it must be on the item.
    Of several copies, one that no character wears comes first."""
    for x in sorted(everything(), key=lambda x: bool(x["worn_by"])):
        if x["rarity"] == "unique" and x["name"].lower() == name.lower():
            if not roll or any(re.search(rf"^\+{roll} to Level of all .*Skills", m) for m in x["mods"]):
                return x
    return None


def piece(name: str, base: str, rarity: str, lines: list[str] = ()) -> dict | None:
    """The owned item a plan means. A rare is the one of that name and base; of several copies of a unique it is the one with the plan's base, then
    the one with most of the plan's very lines, then one that no character wears."""
    mine = [x for x in everything() if x["rarity"] == rarity.lower() == "unique" and x["name"].lower() == name.lower()
            or x["rarity"] == rarity.lower() == "rare" and (x["name"].lower(), x["base"]) == (name.lower(), base)]
    return max(mine, key=lambda x: (x["base"] == base, len(set(lines) & set(x["mods"])), not x["worn_by"]), default=None)


def says(x: dict) -> str:
    return "owned" + (f", worn by {x['worn_by']}" if x["worn_by"] else "") + (", rolls unknown" if x["source"] == "said" else "")


def add(file: Path, account: str | None = None) -> str:
    """Take in copied items. Which list they are for is kept, so one table holds gear, crafts and anything else that is recorded."""
    raw = file.read_text(encoding="utf-8")
    try:
        doc = json.loads(raw)
        doc = doc.get("data") or doc
        texts, title = [(i["text"], str(i.get("at") or now())) for i in doc["items"]], str(doc.get("title") or "")
        account = account or (doc.get("account") if doc.get("account") in accounts.NAMES else None)
    except json.JSONDecodeError:
        texts, title = [(t, now()) for t in split_texts(raw)], ""
    rows, new, bad = kept(), 0, []
    for t, at in texts:
        try:
            row = read(t) | {"recorded_at": at, "list": title}
        except ValueError as e:
            bad.append(str(e))
            continue
        old = rows.get(row["id"])
        row["account"] = account or (accounts.of(old) if old else accounts.new(at))
        new += not old
        if not old or old["state"] != "gone" or later(at, old["gone_at"]):   # read again each time, and copied again after it was sold: it is back
            rows[row["id"]] = row
    keep(rows)
    unsure = sum(accounts.of(x) == accounts.UNKNOWN and x["state"] == "owned" for x in rows.values())
    note = [f"{unsure} items belong to no account yet, so no build counts them: add their list again with --account main or crafting-alt"] if unsure else []
    return "\n".join([f"{new} new, {len(texts) - new - len(bad)} already there, {len(bad)} not read.", *bad, *note])


def say(names: list[str], why: str, account: str = accounts.MAIN) -> str:
    known = {u["name"].lower(): u for u in db.rows(ROOT / "data/uniques/uniques.jsonl")}
    if odd := [n for n in names if n.lower() not in known]:
        raise SystemExit(f"no unique called {', '.join(odd)}. A rare has to be copied: its rolls are what it is")
    rows = kept()
    for n in names:
        u = known[n.lower()]
        i = key(u["name"] + ("" if account == accounts.MAIN else account))
        old = rows.get(i)
        if not any(x["rarity"] == "unique" and x["name"] == u["name"] for x in everything(account)) and not (old and old["state"] != "gone"):
            rows[i] = new_row(i, "said", u["name"], u["base_type"], "unique", why=why, account=account)
    keep(rows)
    return f"{len(names)} noted."


def leave(rows: dict[str, dict], i: str, at: str, why: str) -> None:
    """An item is gone, and so is every other row of it."""
    for x in rows.values():
        if i in (x["id"], x["same_as"]) and x["state"] != "gone":
            x |= {"state": "gone", "gone_at": at, "why": why}


def gone(what: str) -> str:
    hits = [x for x in everything("all") if x["id"] == what or x["name"].lower() == what.lower()]
    if len(hits) != 1:
        raise SystemExit("nothing owned is called that" if not hits else "several are: give an id. " + ", ".join(f"{x['id']} {x['base']}" for x in hits))
    rows = kept()
    leave(rows, hits[0]["id"], now(), "said to be gone")
    keep(rows)
    return f"{hits[0]['name']} is no longer counted as owned."


def marks(file: Path) -> str:
    """What the owner marked as gone on the app's Gear page: its document prefs/gear, {"gone": {id: time}}. Run add first."""
    doc = json.loads(file.read_text(encoding="utf-8"))
    marked, rows = (doc.get("data") or doc).get("gone") or {}, kept()
    new = [i for i, at in marked.items() if i in rows and rows[i]["state"] != "gone" and later(at, rows[i]["recorded_at"])]
    for i in new:
        leave(rows, i, marked[i], "marked as gone in the app")
    keep(rows)
    strange = [i for i in marked if i not in rows]
    return f"{len(new)} more marked as gone." + (f" Not known yet, so add the list they are in first: {', '.join(strange)}" if strange else "")


def show(words: str) -> str:
    rows = [x for x in everything() if words.lower() in " ".join([x["name"], x["base"], *x["mods"]]).lower()]
    out = [f"{len(rows)} items"]
    for x in sorted(rows, key=lambda x: ([x["slot"] or "~"], x["name"])):
        out.append(f"{x['id']}  {x['slot'] or 'other':12} {x['name']}, {x['base']} ({x['rarity']}; {says(x)})" + "".join(f"\n              {m}" for m in x["mods"] if words))
    return "\n".join(out)


GROUPS = {"Weapon 1": "Weapons", "Weapon 2": "Off hands", "Helmet": "Helmets", "Amulet": "Amulets", "Ring 1": "Rings", "Belt": "Belts", "Flask": "Flasks", "Charm": "Charms", "Jewel": "Jewels"}


def page() -> str:
    """What the Gear page reads, app/gear/gear.json in the private folder: a copy of the rows, with pictures."""
    from item_art import pictures
    wear()
    rows = []
    for x in everything("all"):
        n = x.get("top", 0)
        rows.append({"id": x["id"], "name": x["name"], "base": "" if x["base"] == x["name"] else x["base"], "rarity": x["rarity"], "group": GROUPS.get(x["slot"], x["slot"] or "Other"),
                     "top": x["mods"][:n], "mods": x["mods"][n:] + [s.title() for s in ("corrupted", "mirrored") if x[s]],
                     "worn_by": x["worn_by"], **({"account": accounts.NAMES.get(accounts.of(x), "Account unknown")} if accounts.of(x) != accounts.MAIN else {}), "class": x["ascendancy"], "at": x["recorded_at"], "copy": x["text"] if x["source"] == "copied" else "", "art": x["name"] if x["rarity"] == "unique" else x["base"]})
    out = paths.private("app") / "gear"
    out.mkdir(parents=True, exist_ok=True)
    art = pictures({r["art"] for r in rows if r["art"]})
    (out / "gear.json").write_text(json.dumps({"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "items": rows, "gone": sorted(i for i, x in kept().items() if x["state"] == "gone"), "pictures": art}, ensure_ascii=False), encoding="utf-8")
    return f"The Gear page shows {len(rows)} items."


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    sub.add_parser("page")
    sub.add_parser("marks").add_argument("file", type=Path)
    sub.add_parser("list").add_argument("words", nargs="*")
    p = sub.add_parser("add")
    p.add_argument("file", type=Path)
    p.add_argument("--account", choices=accounts.NAMES)
    p = sub.add_parser("say")
    p.add_argument("names", nargs="+")
    p.add_argument("--why", required=True)
    p.add_argument("--account", choices=accounts.NAMES, default=accounts.job())
    sub.add_parser("gone").add_argument("what")
    a = ap.parse_args()
    print({"list": lambda: show(" ".join(a.words)), "add": lambda: add(a.file, a.account), "say": lambda: say(a.names, a.why, a.account), "gone": lambda: gone(a.what), "marks": lambda: marks(a.file), "page": page}[a.do]())
    if a.do in ("add", "say", "gone", "marks"):
        print(page())
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
