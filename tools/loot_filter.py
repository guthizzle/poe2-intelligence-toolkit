#!/usr/bin/env python3
"""One loot filter for a character's whole life: what it wears while levelling, what sells in early maps, then the owner's own filter.

    python tools/loot_filter.py make "<name>" --endgame <their filter> --weapon "Quarterstaves:1-22" --weapon "Two Hand Swords:14-78"
            --armour ev,eves [--also "Amber Amulet:8-45"] [--chance "Bastard Sword"] [--unique "Bastard Sword"] [--sell "Utility Belt"] [--charm Thawing] -o <file.filter>
    python tools/loot_filter.py jumps "Two Hand Swords:14-78"            only the weapon bases that are a big jump, and until when each shows
    python tools/loot_filter.py show <file.filter> --at 30 "Arced Blade" [--rarity Rare] [--class "Two Hand Swords"]    shown or hidden, and by which rule
    python tools/loot_filter.py values <file.filter> [--at 82] [--over 0.05]    every item with a saved price: shown or hidden, by which rule, what it is worth
    python tools/loot_filter.py diff <old.filter> <new.filter> [--at 82]        what the new one newly shows and hides: priced items and every plain base
    python tools/loot_filter.py check <file.filter>                    words, names and colours the game would refuse or never match

How it is put together, by area level:
  1 to 64   NeverSink's REGULAR rules for currency, gems, flasks and uniques. His rules for gear are taken out and replaced: weapons and
            armour that are a big jump, jewellery, rares of the build's own kinds and charms it uses. Each is hidden when outgrown
  65 to 74  NeverSink's SEMI-STRICT: a fresh character sells small things
  75 to 78  NeverSink's VERY-STRICT
  79 up     the owner's own filter, unchanged (--endgame). Its own rules on modifiers count from 65
A big jump is worked out, not picked: of every order of bases, the one with the most damage over all levels, where a new base must be
at least 1.25 times the last and pay for the bother of changing. Weapons get the look of "B tier currency" as the owner's own
filter has it, and every other style is taken from there too, volume included.

NeverSink's files come from github.com/NeverSinkDev/NeverSink-Filter-for-PoE2 (--neversink <folder> to use a copy).
`values` and `diff` drop plain items at one area level: no modifiers, quality, sockets or stacks, so what a rule on those does isn't in them.
Prices are the newest saved ones (tools/prices.py); of a unique the cheapest copy, and a filter can't tell two uniques on one base apart.
The game reads the file from "My Games/Path of Exile 2" once it is picked under Options, Game, Item Filter.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shlex
import sys
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import filter_rules as fr  # noqa: E402
from filter_rules import Block  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SOURCE = "https://raw.githubusercontent.com/NeverSinkDev/NeverSink-Filter-for-PoE2/main/"
FILE = "NeverSink's filter 2 - {}.filter"
CAMPAIGN = (1, 64)
STAGES = ((65, 74, "2-SEMI-STRICT"), (75, 78, "4-VERY-STRICT"))
OWN_FROM = 79
GRACE = 3            # levels a base stays after the next one starts to drop
RATIO, BOTHER = 1.25, 1.5
WEAPONS = ("Bows", "Bucklers", "Claws", "Crest Shields", "Crossbows", "Daggers", "Flails", "Foci", "One Hand Axes", "One Hand Maces",
           "One Hand Swords", "Quarterstaves", "Quivers", "Sceptres", "Spears", "Staves", "Talismans", "Targes", "Tower Shields", "Traps",
           "Two Hand Axes", "Two Hand Maces", "Two Hand Swords", "Wands")
ARMOUR = ("Body Armours", "Boots", "Gloves", "Helmets")
JEWELLERY = ("Amulets", "Belts", "Rings")
KINDS = {"ar": "armour", "ev": "evasion", "es": "energy_shield"}
ASKS = {"armour": "BaseArmour", "evasion": "BaseEvasion", "energy_shield": "BaseEnergyShield"}
# the owner's look for jewellery in earlier campaign filters
JEWEL_LOOK = ["SetFontSize 40", "SetBorderColor 200 0 0", "SetBackgroundColor 60 0 0"]
SMALL = ["SetFontSize 30", "SetBackgroundColor 20 20 0 180"]
GEAR_RULES = ("leveling->rare->armours", "leveling->rare->weapons", "leveling->rare->remaining", "leveling->rare->universal jewellery",
              "leveling->normalmagic", "leveling->magic", "leveling->firstlevels", "leveling->charms", "leveling->salvagable",
              "decorators->leveling", "lowstrictnessshowlayer", "endgame->")
RESISTS = ("Ruby Ring", "Sapphire Ring", "Topaz Ring")


# ---------------------------------------------------------------- what the game's tables know
def bases(every: bool = False) -> list[dict]:
    """The bases that drop for sale; every one with `every`, also those only a rune makes."""
    file = ROOT / "data/item-bases/bases.jsonl"
    if not file.exists():
        raise SystemExit("data/item-bases isn't here: python tools/setup_toolkit.py")
    rows = [json.loads(line) for line in file.open(encoding="utf-8")]
    return [b for b in rows if every or b["release_state"] == "released" and not {"not_for_sale", "runeforged"} & set(b["tags"])]


def middle(value) -> float:
    return (value["min"] + value["max"]) / 2 if isinstance(value, dict) else float(value or 0)


def damage(base: dict) -> float:
    p = base["properties"]
    return (p.get("physical_damage_min", 0) + p.get("physical_damage_max", 0)) / 2 * 1000 / p["attack_time"] if p.get("attack_time") else 0


def defence(base: dict) -> float:
    return sum(middle(base["properties"].get(k)) for k in KINDS.values())


def kinds_of(base: dict) -> str:
    return "".join(short for short, name in KINDS.items() if middle(base["properties"].get(name)))


def jumps(pool: list[dict], low: int, high: int, value, ratio: float = RATIO, bother: float = BOTHER) -> list[tuple[dict, int, int]]:
    """The bases worth changing to between two levels, each with the first and last area level it shows at."""
    pool = sorted((b for b in pool if b["drop_level"] <= high and value(b) > 0), key=lambda b: (b["drop_level"], value(b)))
    start = [max(b["drop_level"], low) for b in pool]
    if not pool:
        return []
    best: list[tuple[float, tuple[int, ...]]] = []
    for i, b in enumerate(pool):
        options = [(best[j][0] + (start[i] - start[j]) * math.log(value(pool[j])) - bother, best[j][1])
                   for j in range(i) if start[j] < start[i] and value(b) >= ratio * value(pool[j])]
        if start[i] == start[0]:
            options.append((0.0, ()))
        score, way = max(options) if options else (-math.inf, ())
        best.append((score, (*way, i)))
    end = max(range(len(pool)), key=lambda i: best[i][0] + (high + 1 - start[i]) * math.log(value(pool[i])))
    way = best[end][1]
    return [(pool[i], start[i], min(high, start[way[n + 1]] + GRACE - 1) if n + 1 < len(way) else high) for n, i in enumerate(way)]


# ---------------------------------------------------------------- looks
def style(block: Block) -> str | None:
    found = re.search(r"!(\w+)", block.note)
    return found.group(1) if found else None


def look(block: Block) -> list[str]:
    return [line for line in block.lines if line.split()[0] in fr.LOOK]


def by_tag(blocks: list[Block], tag: str) -> Block:
    for b in blocks:
        if b.tag == tag and b.show:
            return b
    raise SystemExit(f"the filter has no shown rule '{tag}' to take a look from")


def restyle(blocks: list[Block], own: list[Block]) -> list[Block]:
    """NeverSink's rules in the looks and at the volume of the owner's filter."""
    seen: dict[str, Counter] = {}
    volume: dict[str, Counter] = {}
    for b in own:
        if b.show and style(b) and look(b):
            seen.setdefault(style(b), Counter())[tuple(look(b))] += 1
        for line in b.lines:
            if line.startswith("PlayAlertSound "):
                _, sound, *loud = line.split()
                volume.setdefault(sound, Counter())[loud[0] if loud else "100"] += 1
    looks = {name: list(count.most_common(1)[0][0]) for name, count in seen.items()}
    out = []
    for b in blocks:
        lines = b.lines
        if b.show and not b.goes_on and style(b) in looks and look(b):
            lines = [line for line in lines if line.split()[0] not in fr.LOOK] + looks[style(b)]
        fixed = []
        for line in lines:
            if line.startswith("PlayAlertSound "):
                _, sound, *_loud = line.split()
                line = f"PlayAlertSound {sound} {volume[sound].most_common(1)[0][0] if sound in volume else 90}"
            fixed.append(line)
        out.append(Block(b.show, b.note, fixed, b.at))
    return out


# ---------------------------------------------------------------- the rules
def rule(show: bool, note: str, low: int, high: int, *lines: str) -> Block:
    return Block(show, note, [*([f"AreaLevel >= {low}"] if low > 1 else []), f"AreaLevel <= {high}", *lines])


def names(key: str, values) -> str:
    return f"{key} == " + " ".join(f'"{v}"' for v in values)


def span(text: str) -> tuple[str, int, int]:
    found = re.match(r"(.+):(\d+)-(\d+)$", text.strip())
    if not found or found.group(1) not in WEAPONS:
        raise SystemExit(f"'{text}': write a weapon class and its levels, such as \"Two Hand Swords:14-78\". Classes: {', '.join(WEAPONS)}")
    return found.group(1), int(found.group(2)), int(found.group(3))


def weapon_jumps(spans: list[str], book: list[dict]) -> list[tuple[dict, int, int]]:
    out = []
    for text in spans:
        cls, low, high = span(text)
        out += jumps([b for b in book if b["class_name"] == cls], low, high, damage)
    return out


def first_rules(a, book: list[dict], own: list[Block]) -> list[Block]:
    """Above everything else: weapons, bases to chance or sell, the build's own uniques."""
    loud = look(by_tag(own, "currency b"))
    out = []
    for base in a.unique:
        out.append(rule(True, f"build: unique on {base}", 1, OWN_FROM - 1, "Rarity Unique", names("BaseType", [base]), *look(by_tag(own, "uniques t1"))))
    for b, low, high in weapon_jumps(a.weapon, book):
        out.append(rule(True, f"build: weapon jump {b['name']}, {damage(b):.0f} damage a second", low, high, "Rarity Normal Magic Rare",
                        "Corrupted False", names("BaseType", [b["name"]]), *loud))
    for text in a.also:
        found = re.match(r"(.+):(\d+)-(\d+)$", text.strip())
        base = next((b for b in book if found and b["name"] == found.group(1)), None)
        if not base:
            raise SystemExit(f"--also '{text}': write a base and its levels, such as \"Amber Amulet:8-45\"")
        out.append(rule(True, f"build: asked for {base['name']}", int(found.group(2)), int(found.group(3)), "Rarity Normal Magic Rare", "Corrupted False",
                        names("BaseType", [base["name"]]), *(loud if base["class_name"] in WEAPONS else JEWEL_LOOK)))
    if a.chance:
        out.append(rule(True, "build: bases for an Orb of Chance", 1, CAMPAIGN[1], "Rarity Normal", "Corrupted False", names("BaseType", a.chance),
                        *look(by_tag(own, "chancing chancea"))))
    if a.sell:
        out.append(rule(True, "build: magic bases to sell or craft on", STAGES[0][0], OWN_FROM - 1, "Rarity Magic", "ItemLevel >= 75", "Corrupted False",
                        names("BaseType", a.sell), *JEWEL_LOOK))
    return out


def gear_rules(a, book: list[dict]) -> list[Block]:
    """In place of NeverSink's levelling rules for gear: what this build wears, and nothing it has outgrown."""
    low, high = CAMPAIGN
    out = [rule(True, "build: anything in the first zones", low, 3, "Rarity Normal Magic Rare", names("Class", (*[span(w)[0] for w in a.weapon], *ARMOUR)), "SetFontSize 38")]
    jewel = [names("Class", JEWELLERY)]
    out += [rule(True, "build: jewellery", low, high, "Rarity Magic Rare", *jewel, *JEWEL_LOOK),
            rule(True, "build: plain jewellery while slots are empty", low, 10, "Rarity Normal", *jewel, *JEWEL_LOOK),
            rule(True, "build: plain resistance rings", low, high, "Rarity Normal", names("BaseType", RESISTS), *JEWEL_LOOK)]
    bright = ["SetFontSize 42", "SetBackgroundColor 30 0 70 255"]
    for kind in a.armour:
        for cls in ARMOUR:
            pool = [b for b in book if b["class_name"] == cls and kinds_of(b) == kind]
            for b, since, until in jumps(pool, low, high, defence):
                out.append(rule(True, f"build: armour jump {b['name']}", since, until, "Rarity Normal Magic", names("BaseType", [b["name"]]), *bright))
    out.append(rule(True, "build: early magic boots may have movement speed", low, 32, "Rarity Magic", names("Class", ["Boots"]), *bright))
    clear = ["SetFontSize 42", "SetBorderColor 200 200 0", "SetBackgroundColor 40 40 0 255"]
    for since, until, oldest in ((1, 16, 1), (17, 24, 4), (25, 32, 11), (33, 40, 18), (41, 48, 26), (49, 56, 34), (57, 64, 42)):
        for text in a.weapon:
            cls, first, last = span(text)
            if max(since, first) <= min(until, last):
                out.append(rule(True, f"build: rare {cls}", max(since, first), min(until, last), "Rarity Rare", f"DropLevel >= {oldest}", names("Class", [cls]), *clear))
        for kind in a.armour:
            asks = [f"{ASKS[name]} > 0" if short in re.findall("..", kind) else f"{ASKS[name]} 0" for short, name in KINDS.items()]
            out.append(rule(True, f"build: rare {kind} armour", since, until, "Rarity Rare", f"DropLevel >= {oldest}", names("Class", ARMOUR), *asks, *clear))
    gear = names("Class", [c for c in (*WEAPONS, *ARMOUR) if c in {b["class_name"] for b in book}])
    out += [rule(True, "build: sockets, salvage for Artificer's Shards", low, high, "Sockets > 0", "Rarity Normal Magic Rare", gear, *SMALL),
            rule(True, "build: high quality, salvage for whetstones and scraps", low, high, "Quality >= 10", "Rarity Normal Magic Rare", gear, *SMALL),
            rule(True, "build: other rares, for Regal Shards and gold", low, 45, "Rarity Rare", gear, *SMALL),
            rule(True, "build: other magic items, for Transmutation Shards", low, 15, "Rarity Magic", gear, *SMALL)]
    if a.charm:
        full = [f"{c} Charm" for c in a.charm]
        green = ["SetFontSize 40", "SetBorderColor 0 200 95"]
        out += [rule(True, "build: its charms", low, high, "Rarity Normal Magic Rare", names("BaseType", full), *green),
                rule(True, "build: any charm while slots are empty", low, 24, "Rarity Normal Magic Rare", names("Class", ["Charms"]), *SMALL)]
    return out


def campaign(blocks: list[Block], a, book: list[dict]) -> list[Block]:
    """NeverSink's rules with those for gear swapped for the build's, in the same place."""
    out, placed = [], False
    for b in fr.limit(blocks, *CAMPAIGN):
        if b.tag.startswith("hidelayer final") and not placed:
            out += gear_rules(a, book)
            placed = True
        if not b.tag.startswith(GEAR_RULES):
            out.append(b)
    if not placed:
        raise SystemExit("NeverSink's file has no 'hidelayer final' rule any more: the build's gear rules have no place. Look at the new layout.")
    return out


def neversink(level: str, folder: str | None) -> list[Block]:
    file = FILE.format(level)
    if folder:
        text = (Path(folder) / file).read_text(encoding="utf-8")
    else:
        with urllib.request.urlopen(SOURCE + urllib.parse.quote(file), timeout=60) as answer:
            text = answer.read().decode("utf-8")
    version = re.search(r"# VERSION:\s*(\S+)", text)
    neversink.version = version.group(1) if version else "unknown"
    return fr.parse(text)


def build(a, own: list[Block], book: list[dict]) -> list[tuple[str, list[Block]]]:
    mods = [b for b in own if b.show and "$type" not in b.note and any(line.startswith("HasExplicitMod") for line in b.lines)]
    parts = [("THIS BUILD: weapons, bases to chance or sell, uniques", first_rules(a, book, own)),
             ("CAMPAIGN, area level 1 to 64", campaign(restyle(neversink("1-REGULAR", a.neversink), own), a, book)),
             ("YOUR OWN RULES ON MODIFIERS, all maps", fr.limit(mods, 65, OWN_FROM - 1))]
    for low, high, level in STAGES:
        parts.append((f"MAPS, area level {low} to {high} ({level})", fr.limit(restyle(neversink(level, a.neversink), own), low, high)))
    parts.append((f"YOUR OWN FILTER, area level {OWN_FROM} and up", fr.limit(own, OWN_FROM, fr.TOP)))
    return parts


def text_of(name: str, command: str, parts: list[tuple[str, list[Block]]]) -> str:
    line = "#" + "=" * 100
    head = [line, f"# {name}", "# Made by loot_filter.py out of NeverSink's filter for Path of Exile 2 " + neversink.version,
            "# (github.com/NeverSinkDev/NeverSink-Filter-for-PoE2) and the owner's own filter. To change it, run this again:", f"# {command}", line, ""]
    for title, blocks in parts:
        head += [line, f"# {title}", line, "", *(b.text() for b in blocks)]
    return "\n".join(head)


def known(book: list[dict], *filters: list[Block]) -> dict[str, set[str]]:
    """Names the game's tables or NeverSink's own lists have."""
    out = {"Class": {b["class_name"] for b in book}, "BaseType": {b["name"] for b in book}}
    for blocks in filters:
        for b in blocks:
            for line in b.lines:
                key, op, values = fr.split(line)
                if key in out:
                    out[key].update(values)
    return out


# ---------------------------------------------------------------- the commands
def item_at(book: list[dict], name: str, area: int, rarity: str | None = "Normal", cls: str | None = None, **more) -> dict:
    """An item as it would drop, plain unless told otherwise."""
    row = next((b for b in book if b["name"] == name), None)
    p = row["properties"] if row else {}
    item = {"BaseType": name, "Class": cls or (row["class_name"] if row else ""), "AreaLevel": area, "ItemLevel": area, "Rarity": rarity,
            "DropLevel": row["drop_level"] if row else 1, "Width": row["size"][0] if row else 1, "Height": row["size"][1] if row else 1,
            "BaseArmour": middle(p.get("armour")), "BaseEvasion": middle(p.get("evasion")), "BaseEnergyShield": middle(p.get("energy_shield")),
            "Quality": 0, "Sockets": 0, "StackSize": 1, "GemLevel": None, "WaystoneTier": None, "UnidentifiedItemTier": 0,
            "HasExplicitMod": [], **dict.fromkeys(fr.YESNO, False)}
    if item["Class"] == "Augment" or cls == "Stackable Currency":
        item["Rarity"] = None
    return {**item, **more}


def read(path: str) -> list[Block]:
    return fr.parse(Path(path).read_text(encoding="utf-8-sig"))


def make(a) -> int:
    book = bases()
    a.armour = [k for k in a.armour.split(",") if k]
    bad = [k for k in a.armour if not re.fullmatch(r"(ar)?(ev)?(es)?", k)]
    if bad:
        raise SystemExit(f"--armour {bad[0]}: write ar, ev, es or a mix in that order, such as eves")
    a.charm = [v.strip() for v in a.charm.split(",") if v.strip()]
    own = read(a.endgame)
    parts = build(a, own, book)
    ours = [b for title, blocks in parts for b in blocks if b.note.startswith("build:")]
    wrong = fr.problems(ours, known(book)) + fr.problems([b for _, blocks in parts for b in blocks], {})
    if wrong:
        raise SystemExit("not written:\n  " + "\n  ".join(wrong[:20]))
    args = [Path(v).name if "/" in v and Path(v).exists() else v for v in sys.argv[1:]]
    command = "python tools/loot_filter.py " + " ".join(map(shlex.quote, args))
    out = Path(a.out)
    if out.exists() and "Made by loot_filter.py" not in out.read_text(encoding="utf-8", errors="replace")[:600]:
        raise SystemExit(f"{out} exists and this tool didn't make it: pick another name")
    out.write_text(text_of(a.name, command, parts), encoding="utf-8")
    print(f"{out}: {sum(len(b) for _, b in parts)} rules, {out.stat().st_size // 1024} KB, NeverSink {neversink.version}")
    for title, blocks in parts:
        print(f"  {len(blocks):4}  {title}")
    print_jumps(weapon_jumps(a.weapon, book))
    return 0


def print_jumps(found) -> None:
    print("Weapons shown, by area level:")
    last = None
    for b, low, high in found:
        more = f", {damage(b) / damage(last):.2f} times the last" if last and last["class_name"] == b["class_name"] else ""
        print(f"  {low:2} to {high:2}  {b['name']} ({b['class_name']}): {damage(b):.0f} damage a second{more}; needs {b['requirements'].get('strength', 0)} Strength, "
              f"{b['requirements'].get('dexterity', 0)} Dexterity, {b['requirements'].get('intelligence', 0)} Intelligence")
        last = b


def show(a) -> int:
    blocks = read(a.file)
    item = item_at(bases(), a.item, a.at, a.rarity, a.cls)
    if not item["Class"]:
        raise SystemExit(f"'{a.item}' isn't in data/item-bases: add its class, such as --class \"Stackable Currency\"")
    shown, block, how = fr.decide(blocks, item)
    print(f"{a.item} ({a.rarity}) at area level {a.at}: {'SHOWN' if shown else 'hidden'}, by {block.tag if block else 'no rule'}")
    if shown:
        print("  " + "; ".join(f"{k} {v}" for k, v in how.items()))
    return 0


PAGE_CLASS = {"omens": "Omen", "lineage-support-gems": "Support Gems", "uncut-gems": "Skill Gems"}   # what poe.ninja's other pages hold that is no base: currency


def class_named(blocks: list[Block], name: str, usual: str) -> str:
    """The class a filter's own rule asks for beside this name: the usual one where that is among them or no rule names it. Neither the client's tables nor poe.ninja say it for fragments, keys and coins."""
    for b in blocks:
        asked = {key: (op, values) for key, op, values in map(fr.split, b.lines) if key in fr.NAMES}
        if len(asked) == 2 and fr.holds("BaseType " + asked["BaseType"][0] + " ".join(f' "{v}"' for v in asked["BaseType"][1]), {"BaseType": name}):
            return usual if usual in asked["Class"][1] else asked["Class"][1][0]
    return usual


def priced_items(blocks: list[Block], book: list[dict], prices, area: int) -> list[dict]:
    """Every item poe.ninja has a saved price of, as it drops: {"name", "div", "item"}, dearest first."""
    base_class, out = {b["name"]: b["class_name"] for b in book}, []
    for key, row in prices.rows.items():
        page, _, name = row["key"].partition("/")
        if row["status"] != "poe.ninja":
            continue
        base = (row["note"] or name) if page.startswith("unique-") else name
        level = re.search(r" \(Level (\d+)\)$", base)
        base = base[:level.start()] if level else base
        item = item_at(book, base, area, "Unique" if page.startswith("unique-") else "Normal", base_class.get(base) or class_named(blocks, base, PAGE_CLASS.get(page, "Stackable Currency")),
                       **({"GemLevel": int(level[1])} if level else {}))
        out.append({"name": name + (f" ({base})" if page.startswith("unique-") else ""), "div": row["divine"], "item": item})
    return sorted(out, key=lambda x: -x["div"])


def filter_verdicts(blocks: list[Block], items: list[dict]) -> list[dict]:
    """The items with "shown" and "rule", the first that decides. "shown" is None where a rule asks something this can't read, and "rule" says what."""
    out = []
    for x in items:
        try:
            shown, block, _ = fr.decide(blocks, x["item"])
            out.append({**x, "shown": shown, "rule": block.tag if block else "no rule"})
        except fr.Unknown as e:
            out.append({**x, "shown": None, "rule": str(e)})
    return out


def filter_diff(old: list[Block], new: list[Block], items: list[dict]) -> list[dict]:
    """The items one filter shows and the other hides: each with "shown" and "rule" of the new one and "was", the old one's rule."""
    return [{**b, "was": a["rule"]} for a, b in zip(filter_verdicts(old, items), filter_verdicts(new, items)) if a["shown"] != b["shown"]]


def changed_rules(old: list[Block], new: list[Block]) -> list[str]:
    """Names of the rules only one of them has in this wording."""
    a, b = ({(x.show, x.tag, tuple(line for line in x.lines if line.split()[0] not in fr.LOOK)) for x in blocks} for blocks in (old, new))
    return sorted({tag for _, tag, _ in a ^ b})


def saved_prices():
    import prices
    book = prices.Book()
    if not book.rows:
        raise SystemExit(book.empty())
    return book


def money(div: float) -> str:
    return f"{div:,.0f} div" if div >= 10 else f"{div:.3g} div"


def values(a) -> int:
    blocks, prices = read(a.file), saved_prices()
    found = filter_verdicts(blocks, [x for x in priced_items(blocks, bases(every=True), prices, a.at) if x["div"] >= a.over])
    newest = max(r["time"] for r in prices.rows.values() if r["status"] == "poe.ninja")
    print(f"{a.file} at area level {a.at}, prices of {newest:%Y-%m-%d %H:%M} UTC, items worth {money(a.over)} or more:")
    for title, state in (("HIDDEN although it has a price", False), ("NOT READ", None), ("Shown", True)):
        rows = [x for x in found if x["shown"] is state]
        print(f"\n## {title} ({len(rows)})")
        for x in rows[:a.limit]:
            print(f"  {money(x['div']):>10}  {x['name']} [{x['item']['Class']}], by {x['rule']}")
        if len(rows) > a.limit:
            print(f"  ... {len(rows) - a.limit} more: --limit")
    return 0


def diff(a) -> int:
    old, new, book = read(a.old), read(a.new), bases()
    try:
        items = priced_items(new, bases(every=True), saved_prices(), a.at)
    except SystemExit as e:
        print(f"Without prices: {e}")
        items = []
    plain = [{"name": b["name"], "div": None, "item": item_at(book, b["name"], a.at, rarity)} for b in book for rarity in ("Normal", "Magic", "Rare")
             if b["class_name"] in {*WEAPONS, *ARMOUR, *JEWELLERY, "Jewels", "Charms", "Life Flasks", "Mana Flasks", "Relics"}]
    found = filter_diff(old, new, items + plain)
    for title, state in (("Newly shown", True), ("Newly hidden", False), ("Not read", None)):
        rows = [x for x in found if x["shown"] is state]
        print(f"## {title} at area level {a.at} ({len(rows)})")
        for x in rows:
            if x["div"] is not None:
                print(f"  {money(x['div']):>10}  {x['name']}: {x['was']} -> {x['rule']}")
        groups: dict[tuple, list[str]] = {}
        for x in rows:
            if x["div"] is None:
                groups.setdefault((x["item"]["Rarity"], x["item"]["Class"], x["was"], x["rule"]), []).append(x["name"])
        for (rarity, cls, was, rule), names_ in groups.items():
            print(f"  {rarity} {cls} ({len(names_)}): {', '.join(names_[:a.limit])}{' ...' if len(names_) > a.limit else ''}: {was} -> {rule}")
        print()
    other = [t for t in changed_rules(old, new) if t not in {x[k] for x in found for k in ("was", "rule")}]
    if other:
        print(f"Rules worded differently that change nothing above, such as those on modifiers, quality or another area level ({len(other)}): {', '.join(other)}")
    return 0


def check(a) -> int:
    blocks = read(a.file)
    wrong = fr.problems(blocks, {})
    print(f"{len(blocks)} rules, {len(wrong)} problems")
    for line in wrong[:40]:
        print("  " + line)
    return 1 if wrong else 0


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="do", required=True)
    m = sub.add_parser("make")
    m.add_argument("name")
    m.add_argument("--endgame", required=True, help="the owner's own filter, used from area level 79")
    m.add_argument("--weapon", action="append", required=True, help='"<class>:<from>-<to>"; repeat it')
    m.add_argument("--armour", default="", help="kinds worn: ar, ev, es or mixes such as eves, with commas")
    m.add_argument("--chance", action="append", default=[], help="a white base worth an Orb of Chance in the campaign; repeat it")
    m.add_argument("--also", action="append", default=[], help='a base shown although it is no big jump, "<base>:<from>-<to>"; repeat it')
    m.add_argument("--unique", action="append", default=[], help="base of a unique the build wants, always shown; repeat it")
    m.add_argument("--sell", action="append", default=[], help="base whose magic copies of item level 75 sell or make a craft, shown in early maps; repeat it")
    m.add_argument("--charm", default="", help="charms it uses: Thawing,Staunching")
    m.add_argument("--neversink", help="a folder with NeverSink's files, instead of downloading them")
    m.add_argument("-o", "--out", required=True)
    m.set_defaults(run=make)
    j = sub.add_parser("jumps")
    j.add_argument("weapon", nargs="+")
    j.set_defaults(run=lambda a: print_jumps(weapon_jumps(a.weapon, bases())) or 0)
    s = sub.add_parser("show")
    s.add_argument("file")
    s.add_argument("item")
    s.add_argument("--at", type=int, required=True, help="area level")
    s.add_argument("--rarity", default="Normal", choices=list(fr.RARITY))
    s.add_argument("--class", dest="cls")
    s.set_defaults(run=show)
    v = sub.add_parser("values")
    v.add_argument("file")
    v.add_argument("--at", type=int, default=82, help="area level (default 82)")
    v.add_argument("--over", type=float, default=0.0, help="only items worth so many divines or more")
    v.add_argument("--limit", type=int, default=60, help="rows of each kind (default 60)")
    v.set_defaults(run=values)
    d = sub.add_parser("diff")
    d.add_argument("old")
    d.add_argument("new")
    d.add_argument("--at", type=int, default=82, help="area level (default 82)")
    d.add_argument("--limit", type=int, default=12, help="names of a group of bases (default 12)")
    d.set_defaults(run=diff)
    c = sub.add_parser("check")
    c.add_argument("file")
    c.set_defaults(run=check)
    a = p.parse_args(argv)
    return a.run(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main(sys.argv[1:]))
