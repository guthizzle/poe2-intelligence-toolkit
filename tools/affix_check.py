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
    such a drop is pointed out;
  - no two modifiers of one group, such as two movement speed modifiers on boots, and no
    roll that needs a higher item level than the item says it has.
A line that a normal prefix or suffix can give counts as normal. A hybrid split over
two or three lines counts once, also when PoB lists its lines apart (it sorts a game export by stat).
The base's own implicit "+20% to Maximum Quality" (Breach Ring) allows catalyst quality to 40%
without an essence. A PoB {custom} line fails only when no 1.0 mod on the base gives it: PoB
lacks some real mods (Conquerors suffixes, desecrated Amanamu suffixes) and marks them custom. Items with a "Unique ID" line are checked too: PoB keeps the ID when
an exported item is edited, so the ID proves nothing about the mods.
obtainable.py checks that each line can roll at all; this checks the item as a whole.
Stdlib only.
"""
import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import obtainable as ob  # noqa: E402

SIDE = {"prefix": "prefix", "suffix": "suffix", "desecrated-prefix": "prefix",
        "desecrated-suffix": "suffix", "conquerors-suffix": "suffix"}


def side_of(mod_id):
    import json
    if not hasattr(side_of, "cache"):
        side_of.cache = {}
        with open(ob.ROOT / "data/item-mods/mods.jsonl", encoding="utf-8") as f:
            for line in f:
                m = json.loads(line)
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
    if des:
        return "desecrated", SIDE[des[0][0]], {r[3] for r in des}
    return "unknown", "", set()


@lru_cache(None)
def mod_rules():
    """Mod id -> (its groups, the item level it needs, whether an essence or other forced source can add it)."""
    out = {}
    with open(ob.ROOT / "data/item-mods/mods.jsonl", encoding="utf-8") as f:
        for line in f:
            m = json.loads(line)
            out[m["id"]] = (frozenset(m["groups"]), m["ilvl"], bool(m.get("essences")) or "essence" in m["domain"])
    return out


@lru_cache(None)
def enchantments():
    """Pool -> {shape of a line: [(its numbers, whether only an Orb of Sacrifice gives it)]} for corruption enchantments."""
    out = defaultdict(lambda: defaultdict(list))
    with open(ob.ROOT / "data/item-mods/mods.jsonl", encoding="utf-8") as f:
        for m in map(json.loads, f):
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


def group_and_level(texts, pools, item_level):
    """Two modifiers of one group (an item can hold only one), and rolls the item's level is too low for.

    A line often fits several modifiers, so it fails only if every reading of it does.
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
            if need > item_level:
                out.append(("FAIL", f"item level {item_level} is too low, this roll needs {need}: {texts[i]}"))
    return out


TWO_SOCKETS = {"Body Armour", "Staff", "Warstaff", "Bow", "Crossbow", "Talisman", "Two Hand Mace", "Two Hand Sword", "Two Hand Axe"}
ONE_SOCKET = {"Helmet", "Gloves", "Boots", "TowerShield", "CrestShield", "Targe", "Buckler", "Focus", "Wand", "Sceptre", "One Hand Mace", "One Hand Sword",
              "One Hand Axe", "Spear", "Dagger", "Claw", "Flail", "TrapTool"}


@lru_cache(None)
def base_sockets():
    """Base -> augment sockets it drops with; bases that take none are left out."""
    with open(ob.ROOT / "data/item-bases/bases.jsonl", encoding="utf-8") as f:
        return {b["name"]: 2 if b["item_class"] in TWO_SOCKETS else 1 for b in map(json.loads, f) if b["item_class"] in TWO_SOCKETS | ONE_SOCKET}


@lru_cache(None)
def unique_sockets():
    """Unique -> the sockets its own text gives it, None where this copy has only PoB's text, which leaves them out."""
    with open(ob.ROOT / "data/uniques/uniques.jsonl", encoding="utf-8") as f:
        uniques = [json.loads(x) for x in f]
    known = {u["name"].lower(): int(m[1]) for u in uniques for x in [*u["implicit"], *u["explicit"], *u["hidden_lines"]]
             if (m := re.match(r"Has (\d) (?:Augment )?Sockets", str(x)))}
    return {u["name"].lower(): None for u in uniques if "PathOfBuilding" in u["source"]} | known


def sockets(lines):
    """[(level, reason)] when an item has more augment sockets than one of its base can."""
    base = next((x for x in lines[1:4] if x in base_sockets()), None)
    used = max(sum(x.startswith("Rune: ") and x != "Rune: None" for x in lines), next((x[9:].count("S") for x in lines if x.startswith("Sockets: ")), 0))
    if not base or not used or any(x.startswith("Unique ID:") for x in lines):
        return []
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
    lines = [x.strip() for x in raw.strip().splitlines() if x.strip()]
    if not lines or not lines[0].startswith("Rarity:"):
        return []
    return modifiers(lines, raw) + sockets(lines)


def modifiers(lines, raw):
    """[(level, reason)] for the modifiers of an item."""
    rarity = lines[0].split(":")[1].strip()
    if rarity not in ("RARE", "MAGIC") or lines[1].lower() in ob.uniques()[0]:
        base = ob.bases().get(ob.unique_bases().get(lines[1].lower()) or (lines[2] if len(lines) > 2 else ""), [])
        return [("FAIL", f"{text}: only a rare's corruption can be upgraded to this") for text in upgraded_corruption(lines, [p for p in base if p])]
    from_game = any(x.startswith("Unique ID:") for x in lines)
    base = lines[2] if rarity == "RARE" and len(lines) > 2 else lines[1]
    if base not in ob.bases():
        inside = [b for b in ob.bases() if re.search(rf"\b{re.escape(b)}\b", base)]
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
    out += group_and_level([t for _, t in body], pools, item_level)
    for _, kind, side, text, tagged in affixes(body, pools, raw):
        if "{crafted}" in tagged or kind == "essence":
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
    for item in root.iter("Item"):
        if item.get("id") not in where:
            continue
        text = item.text or ""
        name = " / ".join([x.strip() for x in text.strip().splitlines()[1:3]])
        for level, reason in check_item(text):
            hits[(level, name, reason)] |= where[item.get("id")]
    return hits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", nargs="?")
    ap.add_argument("--set", help="only item sets / trees whose title contains this")
    ap.add_argument("--item", help="check one PoB item text file")
    a = ap.parse_args()
    if a.item:
        hits = {(lv, a.item, r): {"item"} for lv, r in check_item(Path(a.item).read_text(encoding="utf-8"))}
    elif a.build:
        hits = check_xml(a.build, a.set)
    else:
        ap.error("give a build or --item")
    fails = 0
    for (level, name, reason), sets in sorted(hits.items()):
        fails += level == "FAIL"
        print(f"  {level} {name}: {reason} [{len(sets)} loadout{'s' * (len(sets) != 1)}: {', '.join(sorted(sets))[:200]}]")
    print("OK" if not fails else f"FAIL: {fails} item problem(s)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
