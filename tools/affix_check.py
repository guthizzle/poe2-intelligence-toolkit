#!/usr/bin/env python3
"""Check that every rare and magic item in a PoB build could exist: affix counts and crafted mods.

  python tools/affix_check.py <build.xml>            every item used by any loadout
  python tools/affix_check.py <build.xml> --set "{24}"  only item sets whose title contains this
  python tools/affix_check.py --item ring.txt        one PoB item text

Rules (R-0350, crafting thread 2026-12-22, R-0575):
  - at most 3 prefixes and 3 suffixes on a rare (2 and 2 on a jewel, 1 and 1 on a magic item), moved by
    "+1 Suffix Modifier allowed" / "-1 Prefix Modifier allowed" lines (runes, amulets);
  - at most ONE crafted modifier: an essence or alloy modifier (a line only the base's
    "essence" pool section can give), or a line tagged {crafted}. Astrid's Creativity
    ("Can have 1 additional Crafted Modifier", socket-bound rune, R-0090 l.1589) in one of
    the item's sockets allows a second (owner, 2026-12-22). Rings and amulets have no
    socket except Grasping Ring and Corona Amulet (base implicits); trade lists no ring
    with Astrid's (R-0577);
  - catalyst quality above 20% needs Essence of the Breach ("+20% to Maximum Quality"),
    which is itself the crafted modifier and takes a prefix;
  - at most one desecrated modifier;
  - an upgraded corruption enchantment (an Orb of Sacrifice's, such as +2 to Level of all Skills) costs a rare one
    modifier: 5 at most, 3 on a jewel. Nothing but a rare can have one (S-0255);
  - sockets: a base has one or two (S-0237, community text; ladder exports agree), an item that dropped with "an additional Augment
    Socket" one more, and a Vaal Orb can add one in place of an enchantment. More than that fails; one that needs
    such a drop is pointed out. Socketless Boots (Seven-League Step) and Bejewelled weapons take no rune at all;
  - a line no modifier list has still fills a place: with it an item can hold 3 prefixes and 3 suffixes, not 4;
  - an "Allocates" line needs an amulet, a helmet that is Raven-Touched, or a unique that has such lines (keyword/raven-touched);
  - an implicit without a tag is one of the base's own, within its range; any other counts as a modifier; a corruption line on a unique is one its slot can get;
  - no two modifiers of one group, such as two movement speed modifiers on boots, and no
    roll that needs a higher item level than the item says it has, but for a {fractured} line up to item level 35.
Two things are only warned of, because the item can exist: a jewel socket of an item (a Bejewelled weapon, Tabula Rasa) that holds nothing in a
loadout, and catalyst quality that Path of Building counts for no line, because no line it works on has its {tags:...}.
A line that a normal prefix or suffix can give counts as normal. A hybrid split over
two or three lines counts once, also when PoB lists its lines apart (it sorts a game export by stat).
The base's own implicit "+20% to Maximum Quality" (Breach Ring) allows catalyst quality to 40%
without an essence. A PoB {custom} line fails only when no 1.0 mod on the base gives it: PoB
lacks some real mods (Conquerors suffixes, desecrated Amanamu suffixes) and marks them custom. Items with a "Unique ID" line are checked too: PoB keeps the ID when
an exported item is edited, so the ID proves nothing about the mods. An edited copy is told by comparing: with the item of that ID (or that
name and base) you own or a saved character wears, else with the other items of that ID in the file, and each line that differs is named.
obtainable.py checks that each line can roll at all; this checks the item as a whole.
Stdlib only.
"""
import argparse
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import obtainable as ob  # noqa: E402
import pob_facts  # noqa: E402
import toolkit  # noqa: E402

SIDE = {"prefix": "prefix", "suffix": "suffix", "desecrated-prefix": "prefix",
        "desecrated-suffix": "suffix", "conquerors-suffix": "suffix"}


def side_of(mod_id):
    if not hasattr(side_of, "cache"):
        side_of.cache = {}
        for m in db.rows(ob.ROOT / "data/item-mods/mods.jsonl"):
            side_of.cache[m["id"]] = m["generation_type"]
    return side_of.cache.get(mod_id, "")


def classify(text, pools, raw):
    """(kind, side, mod ids) for one mod line. kind: normal, essence, desecrated, unknown.
    side is "prefix", "suffix" or "either" (the same text is both, e.g. rarity on rings)."""
    key, nums = ob.shape(text)
    rows = []
    for p in pools:
        rows += [r for r in ob.pool(p).get(key, []) if ob.allowed_section(r[0], raw) or r[0].startswith("special: Breach")]
    normal = [r for r in rows if r[0] in SIDE and not r[0].startswith("desecrated")]
    if normal:
        sides = {SIDE[r[0]] for r in normal}
        return "normal", sides.pop() if len(sides) == 1 else "either", {r[3] for r in normal}
    breach = [r for r in rows if r[0].startswith("special: Breach")]
    if breach:  # R-0575: these roll on plain rare rings; treat as a normal affix
        return "normal", side_of(breach[0][3]) or "prefix", {r[3] for r in breach}
    ess = [r for r in rows if r[0] == "essence"]
    if ess:
        return "essence", side_of(ess[0][3]) or "prefix", {r[3] for r in ess}
    des = [r for r in rows if r[0].startswith("desecrated")]
    opened = [r for r in rows if re.match(r"special: \w+ tag", r[0])]   # a rune's own pool ("Can roll Chronomancy modifiers"): an ordinary modifier
    if opened and not any(all(have[0] <= top[1] for have, top in zip(nums, r[2])) for r in des):
        return "normal", side_of(opened[0][3]) or "prefix", {r[3] for r in opened}
    if des:
        return "desecrated", SIDE[des[0][0]], {r[3] for r in des}
    return "unknown", "", set()


@lru_cache(None)
def mod_rules():
    """Mod id -> (its groups, the item level it needs, whether an essence or other forced source can add it, how many lines it has)."""
    out = {}
    for m in db.rows(ob.ROOT / "data/item-mods/mods.jsonl"):
        out[m["id"]] = (frozenset(m["groups"]), m["ilvl"], bool(m.get("essences")) or "essence" in m["domain"], m["text"].count("\n") + 1)
    return out


@lru_cache(None)
def enchantments():
    """Pool -> {shape of a line: [(its numbers, whether only an Orb of Sacrifice gives it)]} for corruption enchantments."""
    out = defaultdict(lambda: defaultdict(list))
    for m in db.rows(ob.ROOT / "data/item-mods/mods.jsonl"):
        upgraded = "upgraded_corruption_mod" in m["mod_tags"]
        if upgraded or m["generation_type"] == "corrupted":
            for pool in m["pools"] or []:
                for line in m["text"].split("\n"):
                    key, nums = ob.shape(line)
                    out[pool][key].append((nums, upgraded))
    return out


def upgraded_corruption(lines, pools):
    """The enchantments among these lines that a Vaal Orb alone can't give: their value needs an Orb of Sacrifice."""
    out = []
    for line in lines:
        text = re.sub(r"\{[^}]*\}", "", line).strip()
        if "{enchant}" not in line or "{rune}" in line or text.startswith("Allocates "):
            continue
        key, nums = ob.shape(text)
        rows = [r for p in pools for r in enchantments().get(p, {}).get(key, [])]
        basic = any(not up and all(have[0] <= top[1] for have, top in zip(nums, tops)) for tops, up in rows)
        if not basic and any(up for _, up in rows):
            out.append(text)
    return out


UPGRADED = 35   # up to this item level an Upgrading Forgemark (keyword/upgrading-forgemarks) can lift a line past what the level allows, and fractures it


def group_and_level(texts, pools, item_level, fractured=()):
    """Two modifiers of one group (an item can hold only one), and rolls the item's level is too low for.

    A line often fits several modifiers, so it fails only if every reading of it does. fractured: the lines that are.
    Of the fractured lines on saved listings up to item level 35 four in ten are above their level, by one tier to nine;
    of 66 on items of level 36 to 64, and of 359 other lines up to 35, none is (31 Dec 2026).
    """
    rules, reads, shapes, out = mod_rules(), [], [], []
    for text in texts:
        key, nums = ob.shape(text)
        shapes.append(key)
        reads.append({r[3] for p in pools for r in ob.pool(p).get(key, []) if r[3] in rules and not r[0].startswith("corrupt")
                      and all(have[0] <= top[1] for have, top in zip(nums, r[2]))})
    for i, a in enumerate(reads):
        for j in range(i + 1, len(reads)):
            b = reads[j]
            # One modifier can fill two different lines, but never the same line twice.
            if a and b and all((m != n or shapes[i] == shapes[j]) and rules[m][0] & rules[n][0] for m in a for n in b):
                out.append(("FAIL", f"two modifiers of one group, an item can hold only one: {texts[i]}; {texts[j]}"))
        if a and item_level:
            need = min(0 if rules[m][2] else rules[m][1] for m in a)
            if need > item_level and not (item_level <= UPGRADED and texts[i] in fractured):
                out.append(("FAIL", f"item level {item_level} is too low, this roll needs {need}: {texts[i]}"
                            + (". An Upgrading Forgemark can give it: then the line is fractured, so mark it {fractured}" if item_level <= UPGRADED else "")))
    return out


def highest_modifier(raw):
    """The level of the highest modifier this rare or magic item has to have, 0 when no line is known: a character needs 80% of it. A line that several modifiers give counts as the lowest."""
    lines = [x.strip() for x in raw.strip().split("\n") if x.strip()]
    base = next((x for x in lines[1:4] if x in ob.bases()), None) or next((b for b in sorted(ob.bases(), key=len, reverse=True) if len(lines) > 1 and b in lines[1]), None)
    at = next((i for i, x in enumerate(lines) if x.startswith("Implicits:")), None)
    if base is None or at is None:
        return 0
    rules, top = mod_rules(), 0
    for _, text in body_of(lines[at + 1 + int(lines[at].split(":")[1]):]):
        key, nums = ob.shape(text)
        fits = [rules[r[3]][1] for p in ob.bases()[base] if p for r in ob.pool(p).get(key, []) if r[3] in rules and not r[0].startswith("corrupt") and all(a[0] <= b[1] for a, b in zip(nums, r[2]))]
        top = max(top, min(fits, default=0))
    return top


TWO_SOCKETS = {"Body Armour", "Staff", "Warstaff", "Bow", "Crossbow", "Talisman", "Two Hand Mace", "Two Hand Sword", "Two Hand Axe"}
ONE_SOCKET = {"Helmet", "Gloves", "Boots", "TowerShield", "CrestShield", "Targe", "Buckler", "Focus", "Wand", "Sceptre", "One Hand Mace", "One Hand Sword",
              "One Hand Axe", "Spear", "Dagger", "Claw", "Flail", "TrapTool"}


@lru_cache(None)
def base_sockets():
    """Base -> augment sockets it drops with; bases that take none are left out."""
    return {b["name"]: 2 if b["item_class"] in TWO_SOCKETS else 1 for b in db.rows(ob.ROOT / "data/item-bases/bases.jsonl")
            if b["item_class"] in TWO_SOCKETS | ONE_SOCKET}


@lru_cache(None)
def unique_sockets():
    """Unique -> the sockets its own text gives it, None where this copy has only PoB's text, which leaves them out."""
    uniques = db.rows(ob.ROOT / "data/uniques/uniques.jsonl")
    known = {u["name"].lower(): int(m[1]) for u in uniques for x in [*u["implicit"], *u["explicit"], *u["hidden_lines"]]
             if (m := re.match(r"Has (\d) (?:Augment )?Sockets", str(x)))}
    return {u["name"].lower(): None for u in uniques if "PathOfBuilding" in u["source"]} | known


def sockets(lines):
    """[(level, reason)] when an item has more augment sockets than one of its base can."""
    base = next((x for x in lines[1:4] if x in base_sockets()), None)
    used = max(sum(x.startswith("Rune: ") and x != "Rune: None" for x in lines), next((x[9:].count("S") for x in lines if x.startswith("Sockets: ")), 0))
    if not base or not used or any(x.startswith("Unique ID:") for x in lines):
        return []
    if why := no_runes(lines):
        return [("FAIL", f"{used} rune{'s' * (used > 1)} in {lines[1]}: {why}")]
    own = unique_sockets().get(lines[1].lower())
    enchanted = any("{enchant}" in x and "{rune}" not in x and "Allocates " not in x for x in lines)
    normal = (own or base_sockets()[base]) + ("Corrupted" in lines and not enchanted)
    if used > normal and not own and lines[1].lower() in unique_sockets():
        return [("UNCONFIRMED", f"{used} sockets: {base} normally has {base_sockets()[base]}, and this copy's data doesn't say how many this unique has")]
    if used > normal + (not own):
        return [("FAIL", f"{used} sockets, limit {normal + (not own)} on {base}" + (" (its corruption gave the enchantment, so no socket)" if "Corrupted" in lines and enchanted else ""))]
    if used > normal:
        return [("UNCONFIRMED", f"{used} sockets: {base} normally has {base_sockets()[base]}, so it must be a rarer copy that dropped with one more")]
    return []


@lru_cache(None)
def unique_facts():
    """Unique -> (item class, whether it is Bejewelled, whether its own lines allocate passives)."""
    out = {}
    for u in db.rows(ob.ROOT / "data/uniques/uniques.jsonl"):
        text = [str(x) for k in ("implicit", "explicit", "some_copies", "utility_lines", "hidden_lines") for x in u[k]]
        out[u["name"].lower()] = u["item_class"], "Bejewelled" in text, any(x.startswith("Allocates ") for x in text)
    return out


@lru_cache(None)
def unique_jewel_sockets():
    """{unique: how many jewels go into the item itself}."""
    return {r["name"].lower(): r["jewels"] for r in pob_facts.rows("uniques")}


def jewel_sockets(raw):
    """How many jewels go into this item itself: 1 in a Bejewelled weapon, 6 in Tabula Rasa, else what its text says. Their slots in a build
    are "<the item's slot> Jewel Socket 1" and on."""
    lines = [x.strip() for x in raw.strip().splitlines() if x.strip()]
    said = max((x[9:].count("J") for x in lines if x.startswith("Sockets: ")), default=0)
    bejewelled = any(re.sub(r"\{[^}]*\}", "", x) == "Bejewelled" for x in lines)
    return max(said, unique_jewel_sockets().get(lines[1].lower(), 0) if len(lines) > 1 else 0, int(bejewelled))


JEWEL_SLOT = re.compile(r"(.+) Jewel Socket (\d+)")


def jewels_worn(slots, texts):
    """[(item's slot, reason)] for jewel sockets of worn items that hold nothing, and jewels where the item has no such socket.
    slots: {slot: item's id} of one loadout; texts: {id: text}."""
    out, held = [], defaultdict(set)
    for slot, ident in slots.items():
        if (m := JEWEL_SLOT.fullmatch(slot)) and ident in texts:
            held[m[1]].add(int(m[2]))
    for slot, ident in slots.items():
        if JEWEL_SLOT.fullmatch(slot) or ident not in texts:
            continue
        have = jewel_sockets(texts[ident])
        empty, extra = [n for n in range(1, have + 1) if n not in held[slot]], sorted(n for n in held[slot] if n > have)
        if empty:
            out.append((slot, ("its jewel socket holds" if have == 1 else f"{len(empty)} of its {have} jewel sockets hold") + f" no jewel: \"{slot} Jewel Socket {empty[0]}\""))
        if extra:
            out.append((slot, f"it has {have or 'no'} jewel socket{'s' * (have != 1)}, so the jewel in its socket {extra[0]} counts for nothing"))
    return out


# --- catalysts: PoB raises a line's numbers only when the line has one of the catalyst's tags (Item.lua, catalystTags)
CATALYST_TAGS = {"Flesh": {"life"}, "Neural": {"mana"}, "Carapace": {"defences", "armour", "evasion", "energy_shield"}, "Uul-Netol's": {"physical"}, "Xoph's": {"fire"},
                 "Tul's": {"cold"}, "Esh's": {"lightning"}, "Chayula's": {"chaos"}, "Reaver": {"attack"}, "Sibilant": {"caster"}, "Skittering": {"speed"},
                 "Adaptive": {"attribute"}, "Necrotic": {"minion"}}


@lru_cache(None)
def tags_of_mods():
    return {m["id"]: tuple(m["mod_tags"]) for m in db.rows(ob.ROOT / "data/item-mods/mods.jsonl")}


def modifier_tags(raw):
    """[(line of the item, its number among the lines, the tags its modifier has)] for each modifier line that PoB's text gives no {tags:...}."""
    lines = raw.strip().splitlines()
    plain = [x.strip() for x in lines if x.strip()]
    base = base_name(plain) if len(plain) > 1 else None
    pools = [p for p in ob.bases().get(base, []) if p]
    top = next((i for i, x in enumerate(lines) if x.strip().startswith("Implicits:")), None)
    if not pools or top is None:
        return []
    first, out = top + 1 + int(lines[top].split(":")[1]), []
    for i, line in enumerate(lines[first:], first):
        text = re.sub(r"\{[^}]*\}", "", line).strip()
        if "{tags:" in line or not body_of([line.strip()]):
            continue
        found = [tags_of_mods().get(m, ()) for m in sorted(classify(text, pools, raw)[2])]
        if found:
            out.append((line.strip(), i, found[0]))
    return out


def catalyst_of(raw):
    """(the catalyst on this item, its quality), or None."""
    kind, much = (next((m[1].strip() for x in raw.splitlines() if (m := re.match(rf"\s*{word}: *(.+)", x))), None) for word in ("Catalyst", "CatalystQuality"))
    return (kind, int(re.sub(r"\D", "", much or "20") or 0)) if kind in CATALYST_TAGS else None


def add_modifier_tags(raw):
    """The item with the {tags:...} of its modifiers on each line that lacks them, so that PoB counts its catalyst quality. Its numbers must then
    be the ones without that quality."""
    lines = raw.strip().splitlines()
    for _, i, tags in modifier_tags(raw):
        if tags:
            lines[i] = "{tags:" + ",".join(tags) + "}" + lines[i].strip()
    return "\n".join(lines)


def tagged(texts):
    """{slot: item text with its modifiers' tags} for the worn items that lack them. An Affinity of Pale Sovereign's Demand grows with the modifiers of its tag on the gear, and Path of Building only counts tagged
    ones, so without this the jewel reads as next to nothing. Items with a catalyst stay: their numbers hold its quality already."""
    return {s: new for s, raw in texts.items() if raw and not catalyst_of(raw) and (new := add_modifier_tags(raw)) != raw.strip()}


def with_catalyst(raw, kind, quality):
    """The item with this catalyst quality, or None when none of its modifiers is of the kind."""
    top, found, rest = add_modifier_tags(raw).partition("\nItem Level:")
    out = f"{top}\nCatalyst: {kind}\nCatalystQuality: {quality}{found}{rest}"
    return out if found and any(CATALYST_TAGS[kind] & set(m[1].split(",")) for m in re.finditer(r"\{tags:([^}]*)\}", out)) else None


def sockets_of(raw: str) -> list[str]:
    """The rune in each socket of a rare or unique, "None" in an empty one. One the file leaves out counts as empty, unless the item is
    corrupted: then no socket can be added. None at all when a rune's line is typed in without its name: which it is can't be told."""
    lines = [x.strip() for x in raw.strip().split("\n")]
    if len(lines) < 3 or lines[0] not in ("Rarity: RARE", "Rarity: UNIQUE") or no_runes(lines):
        return []
    mine = [x[6:] for x in lines if x.startswith("Rune: ")]
    if not mine and any("{rune}" in x for x in lines):
        return []
    most = max((x[9:].count("S") for x in lines if x.startswith("Sockets: ")), default=0)
    if "Corrupted" not in lines and lines[2] in base_sockets():
        most = max(most, unique_sockets().get(lines[1].lower()) or base_sockets()[lines[2]])
    return mine + ["None"] * (most - len(mine))


def catalysed(raw):
    """{kind: the item with that catalyst at its most quality}, for each kind one of its modifiers is of. Empty for what takes none."""
    if re.search(r"^(Corrupted|Mirrored)|Kalandra's Touch", raw, re.M):
        return {}
    plain = re.sub(r"\nCatalyst(Quality)?: .*", "", raw.strip())
    most = 40 if "to Maximum Quality" in raw else 20      # a Breach Ring's own line adds 20
    return {kind: text for kind in CATALYST_TAGS if (text := with_catalyst(plain, kind, most))}


def catalyst_unused(raw):
    """[(level, reason)] when PoB counts an item's catalyst quality for none of its lines although one is of its kind."""
    if not (found := catalyst_of(raw)) or not found[1]:
        return []
    kind, quality = found
    if any(CATALYST_TAGS[kind] & set(m[1].split(",")) for m in re.finditer(r"\{tags:([^}]*)\}", raw)):
        return []
    meant = [re.sub(r"\{[^}]*\}", "", line) for line, _, tags in modifier_tags(raw) if CATALYST_TAGS[kind] & set(tags)]
    return [("WARN", f"Path of Building counts its {quality}% {kind} catalyst quality for no line, because none of its kind has {{tags:...}}: right only if the numbers have it "
                     f"in them already ({'; '.join(meant)}). In a plan, write the item as \"base\" and \"mods\" with \"catalyst\": \"{kind}\"")] if meant else []


def no_runes(lines):
    """Why this item takes no rune, or None."""
    kind, jewels, _ = unique_facts().get(lines[1].lower(), ("", False, False))
    if kind.startswith("Socketless"):
        return f"it is one of the {kind}, which have no socket"
    if jewels or any(re.sub(r"\{[^}]*\}", "", x) == "Bejewelled" for x in lines):
        return "a Bejewelled item has jewel sockets and no augment socket (keyword/bejewelled)"
    return None


@lru_cache(None)
def base_facts():
    """Base -> (item class, [(shape, numbers) of each line of its own implicits])."""
    out = {}
    for b in db.rows(ob.ROOT / "data/item-bases/bases.jsonl"):   # some names stand for several bases, each with its own implicit
        out.setdefault(b["name"], (b["item_class"], []))[1].extend(ob.shape(line) for i in b["implicits"] for line in i["text"].split("\n") if line)
    return out


def base_name(lines):
    """The base of an item, also inside a magic item's full name; None when this copy doesn't know it."""
    known = next((x for x in [*lines[2:3], ob.unique_bases().get(lines[1].lower(), ""), lines[1]] if x in base_facts()), None)
    inside = [] if known else [b for b in ob.bases() if b in lines[1] and re.search(rf"\b{re.escape(b)}\b", lines[1])]
    return known or max(inside, key=len, default=None)


def implicits_of(lines):
    count = next((i for i, x in enumerate(lines) if x.startswith("Implicits:")), None)
    return [] if count is None else lines[count + 1:count + 1 + int(lines[count].split(":")[1])]


def allocates(lines):
    """[(level, reason)] for a passive on an item that nothing can have put there."""
    given = [re.sub(r"\{[^}]*\}", "", x) for x in lines if re.match(r"(?:\{[^}]*\})*Allocates ", x)]
    base = base_name(lines)
    if not given or not base or base_facts()[base][0] == "Amulet" or unique_facts().get(lines[1].lower(), ("", False, False))[2]:
        return []
    if any("Raven-Touched" in x for x in lines):
        return []
    # Path of Building's own text of a unique leaves lines out (Megalomaniac's), so there it proves nothing.
    level = "UNCONFIRMED" if lines[1].lower() in unique_sockets() and unique_sockets()[lines[1].lower()] is None else "FAIL"
    return [(level, f"{x}: only an amulet, or a helmet with a Raven-Touched Shard in it, can be given a passive") for x in given]


def implicits(lines):
    """(the lines with each modifier in its place, [(level, reason)]) for a rare or magic item. An untagged line among the implicits is the base's
    own; or on a corrupted item what the corruption gave; or it is a modifier that stands in the wrong place, and then it counts as one."""
    base, out, moved = base_name(lines), [], []
    if not base or not implicits_of(lines):
        return lines, out
    pools, at = [p for p in ob.bases().get(base, []) if p], next(i for i, x in enumerate(lines) if x.startswith("Implicits:"))
    quality = max([int(m[1]) for x in lines if (m := re.match(r"(?:CatalystQuality|Quality): \+?(\d+)", x))], default=0)
    more, kept = (1 + quality / 100) * (1.22 if "Corrupted" in lines else 1), []
    for line in implicits_of(lines):
        text = re.sub(r"\{[^}]*\}", "", line).strip()
        key, nums = ob.shape(text)
        fits = [tops for shape, tops in base_facts()[base][1] if shape == key]
        if "{enchant}" in line or "{rune}" in line or not text or re.match(r"Grants Skill|Has .*Charm Slots?|Allocates |Bejewelled", text):
            kept.append(line)
        elif fits:
            kept.append(line)
            if not any(all(abs(have[0]) <= max(map(abs, top)) * more + 0.5 for have, top in zip(nums, tops)) for tops in fits):
                out.append(("FAIL", f"above the highest roll of {base}'s implicit: {text}"))
        elif "Corrupted" in lines and any(all(have[0] <= top[1] for have, top in zip(nums, tops)) for p in pools for tops, _ in enchantments().get(p, {}).get(key, [])):
            kept.append("{enchant}" + line)
        else:
            moved.append(line)
            wrong = [ob.check_line(text, p, "\n".join(lines)) for p in pools]
            if pools and None not in wrong and wrong[0][0] == "FAIL":
                out.append(("FAIL", f"{base} has no such implicit, and as a modifier {wrong[0][1]}: {text}"))
            else:
                out.append(("UNCONFIRMED", f"{base} has no such implicit, so it is counted as one of the item's modifiers (lower the number after 'Implicits:'): {text}"))
    return [*lines[:at], f"Implicits: {len(kept)}", *kept, *moved, *lines[at + 1 + len(implicits_of(lines)):]], out


def unique_corruption(lines, pools):
    """[(level, reason)] for a corruption line on a unique that no corruption gives in its slot."""
    known, out = {key for p in pools for key in enchantments().get(p, {})}, []
    own = ob.unique_lines().get(lines[1].lower(), {})
    for line in lines if known else ():
        text = re.sub(r"\{[^}]*\}", "", line).strip()
        key = ob.shape(text)[0]
        if "{enchant}" in line and "{rune}" not in line and not text.startswith(("Allocates ", "Grants Skill")) and key not in known and key not in own:
            out.append(("FAIL", f"no corruption gives this in its slot: {text}"))
    return out


def body_of(lines):
    """(line, text without its tags) of every modifier line below an item's implicits."""
    body = []
    for line in lines:
        text = re.sub(r"\{[^}]*\}", "", line).strip()
        if not text or "{rune}" in line or "{enchant}" in line or text in ob.STATE or text.startswith("Allocates "):
            continue
        if re.match(r"^(Prefix|Suffix): ", line) or ":" in text and text.split(":")[0] in (
                "Rarity", "Item Level", "LevelReq", "Quality", "Sockets", "Rune", "Catalyst", "CatalystQuality",
                "Energy Shield", "Armour", "Evasion", "Runic Ward", "Crafted", "Charm Slots"):
            continue
        if re.search(r"Modifiers? allowed", text) or text == "Corrupted":
            continue
        body.append((line, text))
    return body


def affixes(body, pools, raw):
    """The modifiers behind these (line, text) pairs: (the numbers of its lines, kind, side, text, tagged lines) for each."""
    def ids(t):  # mod id -> section, for rows whose top roll covers this line's numbers
        key, nums = ob.shape(t)
        return {r[3]: r[0] for pl in pools for r in ob.pool(pl).get(key, [])
                if all(have[0] <= top[1] for have, top in zip(nums, r[2]))}
    used = set()
    for i, (line, text) in enumerate(body):
        if i in used:
            continue
        used.add(i)
        hybrid = None
        a = ids(text)
        # a hybrid's two lines belong to one mod id; a game export lists them apart
        # (PoB sorts lines by stat order), so look at every later line, not only the next
        for j in range(i + 1, len(body)):
            if j in used:
                continue
            b = ids(body[j][1])
            both = {m for m in set(a) & set(b) if "\n" in ob.mod_texts().get(m, ("", ""))[1]}
            if both:
                mod = sorted(both)[0]
                hybrid = (a[mod], mod, [j])
                left = ob.mod_texts()[mod][1].count("\n") - 1  # some have a third line
                for k in range(len(body)):
                    if left > 0 and k != i and k not in used and k not in hybrid[2] and mod in ids(body[k][1]):
                        hybrid[2].append(k)
                        left -= 1
                if not left:
                    break
        if hybrid:
            section, mod, rest = hybrid
            used.update(rest)
            kind = "essence" if section == "essence" else "desecrated" if section.startswith("desecrated") else "normal"
            side = SIDE.get(section) or side_of(mod) or "prefix"
            text = " / ".join([text] + [body[k][1] for k in rest])
            tagged = "".join([line] + [body[k][0] for k in rest])
        else:
            kind, side, _ = classify(text, pools, raw)
            tagged = line
        if "{prefix}" in tagged:
            side = "prefix"
        if "{suffix}" in tagged:
            side = "suffix"
        yield [i, *(hybrid[2] if hybrid else [])], kind, side, text, tagged


def check_item(raw):
    """[(level, reason)] for one PoB item text."""
    return list(_check_item(raw))


@lru_cache(4096)      # a search looks at the same gear again with every change it tries
def _check_item(raw):
    lines = [x.strip() for x in raw.strip().splitlines() if x.strip()]
    if not lines or not lines[0].startswith("Rarity:"):
        return []
    found = allocates(lines)
    if lines[0].split(":")[1].strip() in ("RARE", "MAGIC") and lines[1].lower() not in ob.uniques()[0]:
        lines, wrong = implicits(lines)
        found += wrong
    if any(x.startswith("Unique ID:") for x in lines):   # it came out of the game: more likely that our data misses something
        found = [("UNCONFIRMED", why) for _, why in found]
    return modifiers(lines, raw) + found + sockets(lines) + catalyst_unused(raw)


def modifiers(lines, raw):
    """[(level, reason)] for the modifiers of an item."""
    rarity = lines[0].split(":")[1].strip()
    if rarity not in ("RARE", "MAGIC") or lines[1].lower() in ob.uniques()[0]:
        base = ob.bases().get(ob.unique_bases().get(lines[1].lower()) or (lines[2] if len(lines) > 2 else ""), [])
        pools = [p for p in base if p]
        strange = unique_corruption(lines, pools)
        if any(x.startswith("Unique ID:") for x in lines):
            strange = [("UNCONFIRMED", why) for _, why in strange]
        return [("FAIL", f"{text}: only a rare's corruption can be upgraded to this") for text in upgraded_corruption(lines, pools)] + strange
    from_game = any(x.startswith("Unique ID:") for x in lines)
    base = lines[2] if rarity == "RARE" and len(lines) > 2 else lines[1]
    if base not in ob.bases():
        inside = [b for b in ob.bases() if b in lines[1] and re.search(rf"\b{re.escape(b)}\b", base)]
        if not inside:
            return []
        base = max(inside, key=len)
    pools = [p for p in ob.bases()[base] if p]
    count = next((i for i, x in enumerate(lines) if x.startswith("Implicits:")), None)
    if count is None or not pools:
        return []
    most = 1 if rarity == "MAGIC" else 2 if all(p.startswith("jewels-") for p in pools) else 3
    cap = {"prefix": most, "suffix": most}
    for x in lines:
        m = re.search(r"([+-]\d+) (Prefix|Suffix) Modifiers? allowed", re.sub(r"\{[^}]*\}", "", x))
        if m:
            cap[m[2].lower()] += int(m[1])
    have = {"prefix": [], "suffix": [], "either": []}
    crafted, desecrated, out = [], [], []
    quality = next((int(x.split(":")[1]) for x in lines if x.startswith("CatalystQuality:")), 0)
    # An Infuser takes quality up to 10% past the maximum and costs no modifier.
    built_in = sum(int(m[1]) for x in lines[count + 1:count + 1 + int(lines[count].split(":")[1])]
                   if (m := re.search(r"\+?(\d+)% to Maximum Quality", x)))  # Breach Ring's own implicit costs no affix
    if quality > 20 + built_in + 10 and not any(re.search(r"\d+% to Maximum Quality", x) for x in lines[count + 1 + int(lines[count].split(":")[1]):]):
        crafted.append(f"catalyst quality {quality}% (needs Essence of the Breach)")
        have["prefix"].append("+20% to Maximum Quality")
    split = count + 1 + int(lines[count].split(":")[1])
    body = body_of(lines[split:])
    item_level = next((int(m[1]) for x in lines if (m := re.match(r"Item Level: (\d+)", x))), None)
    out += group_and_level([t for _, t in body], pools, item_level, {t for line, t in body if "{fractured}" in line})
    for _, kind, side, text, tagged in affixes(body, pools, raw):
        if "{crafted}" in tagged or kind == "essence" and "{desecrated}" not in tagged:   # some lines come from an essence and from a bone; the item says which
            crafted.append(text)
        if "{desecrated}" in tagged or kind == "desecrated":
            desecrated.append(text)
        if "{custom}" in tagged and kind == "unknown":
            out.append(("FAIL", f"PoB custom line (typed by hand, not a real roll): {text}"))
        if side:
            have[side].append(text)
        elif kind == "unknown":
            out.append(("UNCONFIRMED", f"no affix on this base gives: {text}"))
    upgraded, unknown = upgraded_corruption(lines[count + 1:split], pools), sum("no affix on this base" in r for _, r in out)
    total, room = sum(map(len, have.values())) + unknown, sum(cap.values()) - 1
    if upgraded and rarity == "MAGIC":
        out.append(("FAIL", f"{upgraded[0]}: only a rare's corruption can be upgraded to this"))
    elif upgraded and total > room:
        out.append(("FAIL", f"{total} modifiers with an upgraded corruption, limit {room}: upgrading it to {' and '.join(upgraded)} removes one"))
    for text in have.pop("either"):  # put a two-sided line where there is room
        have["prefix" if len(have["prefix"]) < cap["prefix"] else "suffix"].append(text)
    for s in ("prefix", "suffix"):
        if len(have[s]) > cap[s]:
            out.append(("FAIL", f"{len(have[s])} {s}es, limit {cap[s]}: " + "; ".join(have[s])))
    if unknown and not upgraded and total > room + 1 and not any(len(have[s]) > cap[s] for s in ("prefix", "suffix")):
        out.append(("UNCONFIRMED" if from_game else "FAIL", f"{total} modifiers, limit {room + 1}: a line no list has fills a place too"))
    limit = 1 + any("Can have 1 additional Crafted Modifier" in x or x == "Rune: Astrid's Creativity" for x in lines)
    if len(crafted) > limit:
        # A game export can have two after Astrid's Creativity was socketed over: a ladder wand does.
        once = len(crafted) == 2 and from_game and any(x.startswith("Sockets:") for x in lines)
        out.append(("UNCONFIRMED" if once else "FAIL", f"{len(crafted)} crafted modifiers, limit {limit}: " + "; ".join(crafted)))
    if len(desecrated) > 1:
        out.append(("FAIL", f"{len(desecrated)} desecrated modifiers, limit 1: " + "; ".join(desecrated)))
    if from_game:  # a game export passes unless edited; say so, a miss may be our parse
        out = [(lv, r + " (item carries a game Unique ID: edited after export, or a parse miss)") for lv, r in out]
    return out


def rolls_of(text):
    """What an item rolled: its lines below "Implicits:", as numbers, without runes and PoB's marks. Sockets can be refilled, these stay."""
    from owned import rolled
    lines = [x.strip() for x in text.strip().splitlines()]
    at = next((i for i, x in enumerate(lines) if x.startswith("Implicits:")), len(lines))
    return frozenset(rolled(x).lower() for x in lines[at + 1:] if x and "{rune}" not in x)


def unique_id(text):
    found = re.search(r"^\s*Unique ID: (\S+)", text, re.M)
    return found and found[1]


@lru_cache(None)
def real_items():
    """(Unique ID -> texts, (name, base) of a rare -> texts) of the items copied from the game or worn by a saved character."""
    import owned
    ids, names = defaultdict(list), defaultdict(list)
    for x in owned.kept().values():
        text = owned.pob(x)
        if text and x["source"] in ("copied", "worn"):
            if unique_id(text):
                ids[unique_id(text)].append(text)
            elif x["rarity"] == "rare":
                names[x["name"].lower(), x["base"].lower()].append(text)
    return dict(ids), dict(names)


def edited_from(text, real):
    """How this item differs from the closest of these texts of the real one: "" when it is one of them."""
    mine = rolls_of(text)
    other = min((rolls_of(t) for t in real), key=lambda o: len(mine ^ o))
    said = [f"{word} {'; '.join(sorted(lines)[:4])}{' ...' if len(lines) > 4 else ''}" for word, lines in (("has", mine - other), ("lacks", other - mine)) if lines]
    return ", ".join(said)


def check_against_owned(texts):
    """item text -> what tells it from the real item, for items with a game's Unique ID that somebody edited (texts: all of one build)."""
    marked = {t: unique_id(t) for t in texts if unique_id(t)}
    if not marked:
        return {}
    ids, names = real_items()
    out, first = {}, {}
    for text, ident in marked.items():
        lines = [x.strip().lower() for x in text.strip().splitlines()]
        real = ids.get(ident) or (names.get((lines[1], lines[2])) if len(lines) > 2 else None)
        if real:
            if said := edited_from(text, real):
                out[text] = f"not your own item as it is now, whose name or Unique ID it carries, but an edited or older copy: it {said}"
        elif said := edited_from(text, [first.setdefault(ident, text)]):
            out[text] = f"shares its Unique ID with another item in this file, so at most one of them is the real one: this one {said}"
    return out


def check_xml(path, only=None):
    root = ET.parse(path).getroot()
    where = defaultdict(set)
    for item_set in root.iter("ItemSet"):
        title = item_set.get("title") or "Default"
        if only and only not in title:
            continue
        for slot in item_set.iter("Slot"):
            where[slot.get("itemId")].add(title)
    for spec in root.iter("Spec"):
        title = spec.get("title") or "Default"
        if only and only not in title:
            continue
        for socket in spec.iter("Socket"):
            where[socket.get("itemId")].add(title)
    hits = defaultdict(set)
    texts = {item.get("id"): item.text or "" for item in root.iter("Item")}
    for item_set in root.iter("ItemSet"):
        title = item_set.get("title") or "Default"
        if not only or only in title:
            for slot, reason in jewels_worn({s.get("name"): s.get("itemId") for s in item_set.iter("Slot")}, texts):
                hits["WARN", texts[next(s.get("itemId") for s in item_set.iter("Slot") if s.get("name") == slot)].strip().splitlines()[1].strip(), reason].add(title)
    edited = check_against_owned([i.text or "" for i in root.iter("Item") if i.get("id") in where])
    for item in root.iter("Item"):
        if item.get("id") not in where:
            continue
        text = item.text or ""
        name = " / ".join([x.strip() for x in text.strip().splitlines()[1:3]])
        for level, reason in check_item(text) + ([("UNCONFIRMED", edited[text])] if text in edited else []):
            hits[(level, name, reason)] |= where[item.get("id")]
    return hits


def groups_of(ids: set[str], lines: int = 0) -> frozenset[str]:
    """The groups of these modifiers. lines: how many lines the item shows of it, so that "160% increased Physical Damage" alone isn't taken for one that gives Accuracy as well."""
    rules = mod_rules()
    ids = {i for i in ids if i in rules and rules[i][3] == lines} or ids
    return frozenset(g for i in ids if i in rules for g in rules[i][0])


@lru_cache(None)
def worn_mods(raw: str) -> tuple[list[str], str, list[dict]] | None:
    """(the item's lines, its base, its modifiers: {"lines": which, "side", "groups", "text"}), None for one this can't change."""
    lines = [x.strip() for x in raw.strip().split("\n") if x.strip()]
    if len(lines) < 4 or lines[0] != "Rarity: RARE" or lines[2] not in ob.bases():
        return None
    pools = [p for p in ob.bases()[lines[2]] if p]
    at = next((i for i, x in enumerate(lines) if x.startswith("Implicits:")), None)
    if at is None or not pools:
        return None
    start = at + 1 + int(lines[at].split(":")[1])
    body = body_of(lines[start:])
    # body_of leaves lines out, so find each one's place again
    places, k = [], start
    for tagged, _ in body:
        while lines[k] != tagged:
            k += 1
        places.append(k)
        k += 1
    mods = []
    for rows, kind, side, text, _ in affixes(body, pools, raw):
        each = [classify(body[i][1], pools, raw)[2] for i in rows]
        ids = set.intersection(*each) or set().union(*each)   # a modifier of two lines is one that gives both
        mods.append({"lines": [places[i] for i in rows], "kind": kind, "side": side, "text": text, "groups": groups_of(ids, len(rows))})
    return lines, lines[2], mods


def replaced(lines: list[str], out: list[int], new: tuple[str, ...]) -> str:
    """The item with the lines at these places taken out and the new ones in the first one's place."""
    at = min(out) if out else len(lines)
    kept = [x for i, x in enumerate(lines[:at]) if i not in out]
    text = [*kept, *new, *(x for i, x in enumerate(lines[at:], at) if i not in out)]
    return "\n".join(x for x in text if not re.match(r"(Unique ID|Prefix|Suffix):", x))   # another roll is another item


def raised(raw: str, ilvl: int) -> str:
    return re.sub(r"(?m)^Item Level: (\d+)$", lambda x: f"Item Level: {max(int(x[1]), ilvl)}", raw)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", nargs="?")
    ap.add_argument("--set", help="only item sets / trees whose title contains this")
    ap.add_argument("--item", help="check one PoB item text file")
    a = ap.parse_args()
    if a.build and a.build.lower().endswith(".txt"):   # an item's text given where a build goes
        a.item, a.build = a.build, None
    if a.item:
        text = Path(a.item).read_text(encoding="utf-8")
        edited = [("UNCONFIRMED", r) for r in check_against_owned([text]).values()]
        hits = {(lv, a.item, r): {"item"} for lv, r in check_item(text) + edited}
    elif a.build:
        hits = check_xml(a.build, a.set)
    else:
        ap.error("give a build or --item")
    fails = 0
    for (level, name, reason), sets in sorted(hits.items()):
        fails += level == "FAIL"
        print(f"  {level} {name}: {reason} [{len(sets)} loadout{'s' * (len(sets) != 1)}: {', '.join(sorted(sets))[:200]}]")
    if any(level == "UNCONFIRMED" for level, _, _ in hits):
        print(f"UNCONFIRMED: there is no data on it here. {toolkit.DECIDE}")
    print("OK" if not fails else f"FAIL: {fails} item problem(s)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
