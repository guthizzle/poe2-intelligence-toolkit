#!/usr/bin/env python3
"""Does everything in this build exist in 1.0? Path of Building is a calculator, not proof.

The owner (2026-12-22): PoB contains many things that are not in the game. PoB keeps
removed supports, dead uniques and old modifier tiers so that old builds still
open. This tool compares a build with the harness's own 1.0 data instead:

  gems       data/skill-gems-1_0 (flagged from the official 1.0.0 notes, R-0005)
  uniques    data/uniques, plus the ones PoB itself marks "No longer obtainable"
  bases      data/item-bases, runes included. A rare on a base no rare can have fails: most Runeforged weapons and every
             Runemastered base but one are made at the Verisium Anvil from one named unique, and the client still holds
             bases that no longer drop (never_rare)
  runes      the ones PoB's own data marks "Limited to: 1", worn twice in one item set
  jewels     more of a unique jewel in the tree than its "Limited to" allows
  modifiers  data/item-mods/pools: every line on a rare or magic item must be able
             to roll on that base, at that size
  passives   the 1.0 tree: every allocated node, and every anointed notable, which needs a recipe
  class      gear, skills and passives that another class or ascendancy has and this character doesn't (wrong_class)

Usage:
  python tools/obtainable.py <build.xml | in-game.build> [...] [--json]
  python tools/obtainable.py "Comet"       one gem, unique, base, rune or passive by name: does 1.0 have it, and why not
  python tools/obtainable.py --gone        what our sources still list and 1.0 doesn't have, with the reason
  python tools/obtainable.py --allowed supports|skills|uniques|bases|notables [--no-conditional] [--ascendancy Oracle]

FAIL         not in 1.0, or the item can't roll it. Exit code 1.
UNCONFIRMED  the harness has no data on it. Decide yourself whether to rely on it, and say that it is your decision.
LOOK         it exists, but works for one named skill or costs over 100 divines (saved prices, when this copy has them).
--allowed prints the names a search or optimiser may pick from, one per line. Notables: those any character can take or be anointed
with; --ascendancy adds the ones that ascendancy has or unlocks (42 on the main tree are the Oracle's alone).
--no-conditional drops supports tagged Payoff or Trigger: PoB scores them as if
their condition (broken armour, an ignite, a Frenzy Charge gained) always held.
Existing isn't working: check that the build meets a support's condition.

Items with a "Unique ID" line came out of the game, so their modifiers are trusted.
Not checked: how many sockets, prefixes, suffixes and crafted mods an
item has (tools/affix_check.py does that), and the passives in .build files. Stdlib only.
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import gem_page  # noqa: E402
import removed  # noqa: E402
import owned  # noqa: E402
import pob_facts  # noqa: E402
import pob_sync  # noqa: E402
import prices  # noqa: E402
import toolkit  # noqa: E402
import tree_path  # noqa: E402
from removed import gem_gone, gem_known, removed_base  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
POB = pob_sync.folder() / "src"
# Lines that are item state, not modifiers.
STATE = {"Corrupted", "Twice Corrupted", "Mirrored", "Sanctified", "Split", "Unidentified"}
ONE_SKILL = {"Prism of Belief"}  # "+(1-3) to Level of all <one skill> Skills" in the game and in PoB (Uniques/Special/Generated.lua)
DEAR = 100  # divines
NUMBER = re.compile(r"\((-?[\d.]+)\s*(?:-|—|to)\s*(-?[\d.]+)\)|(?<![\w.])[+-]?(\d+(?:\.\d+)?)")


RADIUS = re.compile(r"^(?:Notable|Small) Passive Skills in Radius also grant ", re.I)


def shape(text):
    """Text with numbers as #, and each number's (low, high)."""
    text = RADIUS.sub("", text)  # pool files leave this out on Time-Lost jewels
    nums = [(float(a), float(b)) if a else (float(c), float(c)) for a, b, c in NUMBER.findall(text)]
    return re.sub(r"[^a-z#%]+", " ", NUMBER.sub("#", text.lower())).strip(), nums


# --- runes ------------------------------------------------------------------
@lru_cache(None)
def limited_runes():
    """{rune, idol or soul core: how many one character may wear}. PoB shows the limit in its tooltip and doesn't enforce it."""
    limits = db.game().execute("select name, wear_limit from socketable where wear_limit is not null").fetchall()
    return {spelt: int(limit.split()[0]) for name, limit in limits if limit[:1].isdigit() for spelt in (name, pob_facts.spelt(name))}


@lru_cache(None)
def shared_runes():
    """{rune: the kind one character may wear one of, such as Ancient Augment}."""
    return {name: m[1] for name, limit in db.game().execute("select name, wear_limit from socketable where wear_limit is not null") if (m := re.fullmatch(r"1 (\D+)", limit))}


def too_many_runes(root):
    """[(item set, rune, reason)]. The second weapon set is left out: whether its runes count isn't known."""
    texts, out = {i.get("id"): i.text or "" for i in root.iter("Item")}, []
    for item_set in root.iter("ItemSet"):
        worn = Counter()
        for slot in item_set.iter("Slot"):
            if "Swap" not in (slot.get("name") or ""):
                worn.update(re.findall(r"^\s*Rune: (.+?)\s*$", texts.get(slot.get("itemId"), ""), re.M))
        out += [(item_set.get("title") or "Default", rune, f"worn {n} times, limited to {limited_runes()[rune]}")
                for rune, n in worn.items() if n > limited_runes().get(rune, n)]
        kinds = {}
        for rune in worn:
            if rune in shared_runes():
                kinds.setdefault(shared_runes()[rune], []).append(rune)
        out += [(item_set.get("title") or "Default", " and ".join(sorted(names)), f"worn together, limited to one {kind} in all")
                for kind, names in kinds.items() if len(names) > 1]
    return out


@lru_cache(None)
def limited_jewels():
    """{unique jewel: (how many one character may have in, the kind that shares the limit, such as Historic, or "")}."""
    return {r["name"]: (r["most"], r["most_of"] or "") for r in pob_facts.rows("uniques") if r["most"]}


def too_many_jewels(root):
    """[(tree, unique jewel, reason)]: more of it in the sockets that tree has than one character may have in."""
    texts, out = {i.get("id"): [x.strip() for x in (i.text or "").strip().split("\n")] for i in root.iter("Item")}, []
    for spec in root.iter("Spec"):
        on, worn, kinds = set((spec.get("nodes") or "").split(",")), Counter(), {}
        for s in spec.iter("Socket"):
            lines = texts.get(s.get("itemId"), ())
            if s.get("nodeId") in on and len(lines) > 1 and lines[0] == "Rarity: UNIQUE" and lines[1] in limited_jewels():
                worn[lines[1]] += 1
        for name, n in worn.items():
            most, kind = limited_jewels()[name]
            if kind:
                kinds.setdefault((most, kind), Counter())[name] += n
            elif n > most:
                out.append((spec.get("title") or "Default", name, f"{n} in the tree, limited to {most}"))
        out += [(spec.get("title") or "Default", " and ".join(sorted(names)), f"{sum(names.values())} in the tree, limited to {most} {kind} in all")
                for (most, kind), names in kinds.items() if sum(names.values()) > most]
    return out


# --- gems -------------------------------------------------------------------
@lru_cache(None)
def gem_rows():
    return db.rows(ROOT / "data/skill-gems-1_0/gems.csv")


@lru_cache(None)
def gem_index():
    out = {}
    for r in gem_rows():
        out[r["name"].lower()] = r
        out.setdefault(r["name_1_0"].lower(), r)
    return out


def gem_ids():
    """In-game metadata id (both spellings PoB keeps) -> gem name."""
    return pob_facts.gem_names()


def check_gem(name):
    """(level, reason) for a problem, or None. `name` as PoB shows it."""
    row = gem_index().get(re.sub(r"^(Companion|Spectre|Soul Crystal): .*", r"\1: {0}", name).lower())
    if row is None:
        return "UNCONFIRMED", "not in data/skill-gems-1_0"
    why = gem_gone(row)
    return ("FAIL", why) if why else None


# --- uniques, bases, passives ----------------------------------------------
@lru_cache(None)
def uniques():
    """(names in 1.0, names PoB marks as gone)"""
    live = {u["name"].lower() for u in db.rows(ROOT / "data/uniques/uniques.jsonl")}
    return live, removed.uniques(POB)


@lru_cache(None)
def unique_bases():
    return {u["name"].lower(): u["base_type"] for u in db.rows(ROOT / "data/uniques/uniques.jsonl") if u["base_type"]}


@lru_cache(None)
def bases():
    """Base name -> mod pool (bases that exist in 1.0)."""
    out = {}
    for b in db.rows(ROOT / "data/item-bases/bases.jsonl"):
        if not removed_base(b["name"]):
            out.setdefault(b["name"], set()).add(b.get("mod_pool"))
    return out


# Ids of bases the client calls released though no rare on one exists in 1.0. Rune-made weapons and every "VerisiumUnique" need a
# named unique (the client's table of recipes says which: tools/repoe_items_capture.py). The rest no longer drop: the old
# Cruel-difficulty bases, those made for one unique, the four "Grand" pieces, Two-Stone Ring and Shrouded Mail. 0 of 901,000 rares
# worn on the ladder and 0 of 3,900 saved listings have one, while 187 of 215 other plain bases of the Cruel ones' levels are worn (R-0713).
UNSEEN = re.compile(r"/Weapons/.*Verisium|Cruel(Verisium)?$|Unique\d*(Verisium)?$|(Body|Boots|Gloves|Helmet)StrDexInt1(Verisium)?$"
                    r"|FourRing13[abc]$|FourBodyStrDex4[abc]Endgame(Verisium)?$|Demigod\d*$|/StormBlade")   # the old race rewards, and Energy Blade's own sword
# Bases that a passive turns a worn item into, and nothing else gives: {id: (the passive's number, what to say)}
TURNED = {f"FourGlovesDexIntAscendancy{v}": ("39595", "only the Martial Artist's Way of the Stonefist turns worn gloves into it") for v in ("", "Verisium")}
SEEN = {"FourSceptreUnique1"}   # Shrine Sceptre: named like a unique's base, worn by 2,656


@lru_cache(None)
def never_rare():
    """{base name: why} of every base that no rare or magic item can have, such as Runemastered Felled Greatclub (only from Hoghunt)."""
    out, free, turned = {}, set(), {}
    for b in db.rows(ROOT / "data/item-bases/bases.jsonl"):
        if found := TURNED.get(b["id"].rsplit("/", 1)[-1]):
            turned[b["name"]] = found[1]
        elif b["release_state"] == "unique_only":
            made = out.setdefault(b["name"], set())
            made.update(b.get("made_from") or [])
        elif UNSEEN.search(b["id"]) and b["id"].rsplit("/", 1)[-1] not in SEEN:
            out.setdefault(b["name"], set())
        else:
            free.add(b["name"])
    return {n: f"it is only made from {', '.join(sorted(u))}" if u else "none is worn on the ladder or listed" for n, u in out.items() if n not in free} | turned


def turned_bases(passives) -> set[str]:
    """The bases of TURNED that a character with these passives (their numbers) does wear."""
    return {b["name"] for b in db.rows(ROOT / "data/item-bases/bases.jsonl") if (t := TURNED.get(b["id"].rsplit("/", 1)[-1])) and t[0] in {str(p) for p in passives}}


def turned_in(path, title: str) -> set[str]:
    """turned_bases of one loadout of a PoB file."""
    return next((turned_bases((s.get("nodes") or "").split(",")) for s in ET.parse(path).getroot().iter("Spec") if (s.get("title") or "Default") == title), set())


@lru_cache(None)
def tree():
    """(node ids, notable names) of the 1.0 passive tree."""
    places = tree_path.load_tree().values() if tree_path.here() else []
    # Anoint-only passives (Zarokh's Gift) are hidden sockets, not notables.
    return ({str(n["skill"]) for n in places if "skill" in n},
            {n["name"] for n in places if n.get("name") and (n.get("isNotable") or str(n.get("aliasPassiveSocket", "")).startswith("DeliriumAnoint"))})


@lru_cache(None)
def anointable():
    """Notables and hidden places that a recipe of emotions gives. The rest, such as those only the Oracle sees, go on no amulet."""
    return {n["name"] for n in (tree_path.load_tree().values() if tree_path.here() else []) if n.get("name") and n.get("recipe")}


# --- modifiers --------------------------------------------------------------
@lru_cache(None)
def pool(name):
    """Mod pool -> {line shape: [(section, family, number ranges, mod id)]}. Section: how it gets on the item, such as prefix, corrupted, essence or "special: decay tag"."""
    out, con = defaultdict(list), db.game()
    rows = [("corrupted" if kind == "corrupted" else "corruption-upgrade" if kind == "unique" else f"{domain}-{kind}" if domain in ("desecrated", "conquerors") else kind, family, text, mod)
            for mod, domain, kind, family, text in con.execute(
                "select m.id, m.domain, m.kind, m.family, m.text from pool_modifier p join modifier m on m.id = p.modifier_id where p.pool = ? order by m.id", (name,))]
    rows += [("essence" if way == "essence" else f"special: {way}", family or text, text, mod or text) for way, mod, family, text in con.execute(
        "select a.way, m.id, m.family, coalesce(m.text, a.text) from pool_addition a left join modifier m on m.id = a.modifier_id where a.pool = ? order by a.way, a.n", (name,)) if text]
    for section, family, text, mod in rows:
        for part in re.split(r"\n|\s/\s", text):
            key, nums = shape(part)
            out[key].append((section, family, nums, mod))
    for key in [k for k in out if k.startswith("grants skill ") and "#" not in k]:   # with a level written in, as PoB needs it: 20 is the highest
        out[key.replace("grants skill ", "grants skill level # ", 1)] = [(section, family, [(20.0, 20.0)], mod) for section, family, _, mod in out[key]]
    return out


@lru_cache(None)
def mod_texts():
    """{modifier id: (family, text)}"""
    return {i: (family, text) for i, family, text in db.game().execute("select id, family, text from modifier")}


def allowed_section(section, text):
    """Is this pool section open to this item?"""
    tag = re.match(r"special: (\w+) tag", section)
    if tag:  # Chronomancy, Decay... modifiers need the rune that unlocks them.
        return f"can roll {tag[1]}" in text.lower()
    return True


def check_line(line, pool_name, text, corrupted=False):
    quality = re.search(r"^CatalystQuality: (\d+)", text, re.M | re.I)      # shown in the number, unless {tags:...} makes PoB add it
    more = 1 + int(quality[1]) / 100 if quality and "{tags:" not in text else 1
    key, nums = shape(line)
    rows = [r for r in pool(pool_name).get(key, []) if r[0].startswith("corrupt") == corrupted]
    if not rows:
        return "FAIL", "this base can't roll it"
    open_rows = [r for r in rows if allowed_section(r[0], text)]
    if not open_rows:  # the rune may have been replaced after the craft
        tag = re.match(r"special: (\w+) tag", rows[0][0])
        return "UNCONFIRMED", f"only rolls while a 'Can roll {tag[1].title()} modifiers' rune is socketed"
    if any(all(have[0] <= top[1] * more for have, top in zip(nums, r[2])) for r in open_rows):
        return None
    best = defaultdict(float)  # one line can be two modifiers added together
    for _, family, tops, _ in open_rows:
        best[family] = max([best[family]] + [t[1] for t in tops])
    if nums and max(n[0] for n in nums) <= sum(sorted(best.values())[-2:]) and len(best) > 1:
        return None
    best_mod = max(open_rows, key=lambda r: [t[1] for t in r[2]])
    text = mod_texts().get(best_mod[3], ("", best_mod[3]))[1].replace("\n", " / ")
    hint = " (a catalyst's quality comes on top: the item needs its Catalyst and CatalystQuality lines)" if more == 1 and pool_name in ("rings", "amulets") else ""
    return "FAIL", f"above the highest roll on this base: {text}{hint}"


@lru_cache(None)
def unique_lines():
    """Unique -> {shape of each line any copy of it can have: [the (low, high) of its numbers]}."""
    out = {}
    for u in db.rows(ROOT / "data/uniques/uniques.jsonl"):
        rows = out[u["name"].lower()] = defaultdict(list)
        cultivated = [x for group in u["cultivated_mods"] for x in (group if isinstance(group, list) else [group])]
        for text in [*u["implicit"], *u["explicit"], *u["some_copies"], *u["utility_lines"], *u["hidden_lines"], *cultivated]:
            for part in re.split(r"\n|\s/\s", str(text).replace(" (Hidden)", "")):
                key, nums = shape(part)
                rows[key].append(nums)
    return out


def check_unique(lines):
    """[(level, thing, reason)] for the lines of a unique: ones it never has, and values above its range (a corruption goes to x1.22)."""
    name, known = lines[1], unique_lines().get(lines[1].lower())
    count = next((i for i, x in enumerate(lines) if x.startswith("Implicits:")), None)
    if not known or count is None or name in ONE_SKILL:
        return []
    more, together, out = 1.22 if "Corrupted" in lines else 1.0, " ".join(known), []
    for line in lines[count + 1:]:
        text = re.sub(r"\{[^}]*\}", "", line).strip()
        if not text or text in STATE or "{enchant}" in line or "{rune}" in line or re.match(r"Grants Skill|Has .* Charm Slots?$|Passives in radius of|Reflects ", text):
            continue
        key, nums = shape(text)
        if key not in known:
            if key.strip() not in together:  # the data joins a few lines
                out.append(("UNCONFIRMED", name, f"no copy is known to have: {text}"))
        elif known[key] and not any(all(max(map(abs, have)) <= max(map(abs, top)) * more + (0.5 if more > 1 else 1e-6) for have, top in zip(nums, tops)) for tops in known[key]):
            top = " / ".join(f"{max(map(abs, t)):g}" for t in max(known[key], key=lambda tops: [max(map(abs, t)) for t in tops]))
            out.append(("FAIL", name, f"above its highest roll ({top}{', x1.22 when corrupted' if more > 1 else ''}): {text}"))
    return out


def check_item(raw, turned=frozenset()):
    """[(level, thing, reason)] for one PoB item text. turned: the bases that the character's own passives make (turned_bases)."""
    lines = [x.strip() for x in raw.strip().splitlines() if x.strip()]
    if not lines or not lines[0].startswith("Rarity:"):
        return []
    rarity, out = lines[0].split(":")[1].strip(), []
    for line in lines:
        rune = re.match(r"Rune: (.+)", line)
        if rune and rune[1] != "None" and rune[1] not in bases():
            out.append(("FAIL" if removed_base(rune[1]) else "UNCONFIRMED", rune[1], "rune not in data/item-bases"))
        anoint = re.search(r"Allocates (.+)$", line)
        # Voices allocates sockets, not a notable; how many is checked as its roll is.
        if anoint and anoint[1] not in tree()[1] and not re.fullmatch(r"\d+ Sinister Jewel sockets?", anoint[1]):
            out.append(("FAIL", line, "no such notable on the 1.0 tree"))
        elif anoint and anoint[1] in tree()[1] and anoint[1] not in anointable() and lines[1] != "Megalomaniac":
            out.append(("FAIL", line, "no anointing recipe gives this notable, so no amulet can have it"))
    title = lines[1]
    picked = {x.split(": ")[1] for x in lines if re.match(r"Selected (Alt )?Variant", x)}
    lines = [x for x in lines if not (v := re.search(r"\{variant:([\d,]+)\}", x)) or picked & set(v[1].split(","))]
    # PoB keeps a unique's older versions in its text; the last one counts unless another is picked.
    version = next((x.split(": ")[1] for x in lines if x.startswith("Selected Version: ")), str(sum(x.startswith("Version: ") for x in lines)))
    lines = [x for x in lines if not (v := re.search(r"\{version:([\d,]+)\}", x)) or version in v[1].split(",")]
    live, gone = uniques()
    # A build script may write a unique as a rare so that PoB takes its lines as they are. Another base means a real rare.
    if rarity in ("UNIQUE", "RELIC") or len(lines) > 2 and lines[2] == unique_bases().get(title.lower()):
        if title.lower() in gone:
            out.append(("FAIL", title, "unique no longer obtainable (PoB's own note)"))
        elif title.lower() not in live:
            out.append(("UNCONFIRMED", title, "unique not in data/uniques"))
        elif not any(x.startswith("Unique ID:") for x in lines):
            out += check_unique(lines)
        return out
    if any(x.startswith("Unique ID:") for x in lines):
        return out  # exported from the game, so it exists (it may still carry a pre-1.0 roll)
    base = lines[2] if rarity == "RARE" and len(lines) > 2 else title
    if base not in bases():  # magic items carry their affix names: "Seething Ultimate Life Flask of X"
        inside = [b for b in bases() if re.search(rf"\b{re.escape(b)}\b", base)]
        if not inside:
            return out + [("FAIL" if removed_base(base) else "UNCONFIRMED", base, "base not in data/item-bases")]
        base = max(inside, key=len)
    if base in never_rare() and base not in turned:
        out.append(("FAIL", base, f"no rare or magic item can have this base: {never_rare()[base]}"))
    count = next((i for i, x in enumerate(lines) if x.startswith("Implicits:")), None)
    pools = [p for p in bases()[base] if p]
    if count is None or not pools:
        return out
    split = count + 1 + int(lines[count].split(":")[1])
    for i, line in enumerate(lines[count + 1:], count + 1):
        text = re.sub(r"\{[^}]*\}", "", line).strip()
        if not text or text in STATE or "{rune}" in line or text.startswith("Allocates "):
            continue
        if i < split and "{enchant}" not in line:
            continue  # the base's own implicit
        found = [check_line(text, p, raw, corrupted=i < split) for p in pools]
        if None not in found:
            out.append((found[0][0], f"{base}: {text}", found[0][1]))
    return out


# --- whole builds -----------------------------------------------------------
def check_xml(path, gems_only=False):
    root, hits = ET.parse(path).getroot(), defaultdict(set)

    def add(kind, where, found):
        if found:
            hits[(found[0], kind, found[1], found[2])].add(where)

    ids = gem_ids()
    for group in root.iter("SkillSet"):
        for gem in group.iter("Gem"):
            name = ids.get(gem.get("gemId")) or gem.get("nameSpec") or ""
            bad = check_gem(name) if name else None
            if bad:
                add("gem", group.get("title") or "Default", (bad[0], name, bad[1]))
    if gems_only:
        return hits
    where = defaultdict(set)
    turned = defaultdict(set, {s.get("title") or "Default": turned_bases((s.get("nodes") or "").split(",")) for s in root.iter("Spec")})
    for item_set in root.iter("ItemSet"):
        for slot in item_set.iter("Slot"):
            where[slot.get("itemId")].add(item_set.get("title") or "Default")
    for spec in root.iter("Spec"):
        title = spec.get("title") or "Default"  # what PoB calls a set without a name
        for socket in spec.iter("Socket"):
            where[socket.get("itemId")].add(title)
        if spec.get("treeVersion") != "1_0":
            add("tree", title, ("FAIL", f"tree version {spec.get('treeVersion')}", "not the 1.0 tree"))
            continue
        for node in filter(None, (spec.get("nodes") or "").split(",")):
            if node not in tree()[0]:
                add("passive", title, ("FAIL", f"node {node}", "not on the 1.0 tree"))
    for item in root.iter("Item"):
        for title in where.get(item.get("id"), ()):
            for found in check_item(item.text or "", turned[title]):
                add("item", title, found)
    for title, rune, why in too_many_runes(root):
        add("rune", title, ("FAIL", rune, why))
    for title, jewel, why in too_many_jewels(root):
        add("jewel", title, ("FAIL", jewel, why))
    return hits


# --- what the character's class can use ----------------------------------------
@lru_cache(None)
def ascendancies():
    """{id in a build file: name}, such as Monk2: Invoker."""
    return {a["internalId"]: a["name"] for r in pob_facts.rows("tree-parts") if r["part"] == "classes" for a in r["value"]["ascendancies"].values()}


@lru_cache(None)
def ascendancy_nodes():
    """{passive's number: (ascendancy, its name, its id in a planner file, all its text)}"""
    return {str(i): (n["ascendancyName"], n.get("name") or str(i), n.get("stringId"), json.dumps(n, ensure_ascii=False, default=str))
            for i, n in tree_path.load_tree().items() if isinstance(n, dict) and n.get("ascendancyName")}


@lru_cache(None)
def ascendancy_skills():
    """{skill: {number of a passive that gives it: ascendancy}} of the skills no gem gives."""
    out = {}
    for row in gem_rows():
        if row["source"] == "ascendancy":
            word = re.compile(rf"(?<![A-Za-z]){re.escape(row['name'])}(?![A-Za-z])")
            if givers := {i: n[0] for i, n in ascendancy_nodes().items() if word.search(n[3])}:
                out[row["name"].lower()] = givers
    return out


def turned_names():
    """{base that only a passive makes of worn gear: what to say}"""
    return {b["name"]: t[1] for b in db.rows(ROOT / "data/item-bases/bases.jsonl") if (t := TURNED.get(b["id"].rsplit("/", 1)[-1]))}


def not_for(own, passives, skills, items):
    """[(thing, why)] a character can't use. own: the id of its ascendancy (Monk2); passives: numbers; skills: names of those it takes from
    a gem, not from gear or the tree; items: PoB texts."""
    name, taken, out = ascendancies().get(own), {str(p) for p in passives}, []
    same = {n for i, n in ascendancies().items() if own and i[:len(own.rstrip("b"))] == own.rstrip("b")}   # Lich and Abyssal Lich are one
    who = f"this build is {'an' if name[0] in 'AEIO' else 'a'} {name}" if name else "this build has no ascendancy yet"
    for i in sorted(taken & ascendancy_nodes().keys()):
        if ascendancy_nodes()[i][0] not in same:
            out.append((ascendancy_nodes()[i][1], f"a passive of the {ascendancy_nodes()[i][0]}, and {who}"))
    for skill in sorted(set(skills)):
        givers = ascendancy_skills().get(skill.lower(), {})
        if givers and not taken & givers.keys():
            whose = sorted(set(givers.values()))[0]
            out.append((skill, f"no gem gives it, only a passive of the {whose}: " + ("this tree doesn't take it" if whose in same else who)))
    made = turned_names().keys() - turned_bases(taken)
    for raw in items:
        lines = [x.strip() for x in raw.strip().splitlines() if x.strip()]
        out += [(base, turned_names()[base]) for base in sorted(made & set(lines[:4]))]
        need = next((m[1] for x in lines if (m := re.match(r"(?:\{[^}]*\})*Requires Class:? (\w[\w ]*)", x))), None)
        if need and need not in same | {(own or "").rstrip("0123456789b")}:
            out.append((lines[1] if len(lines) > 1 else need, f"only a {need} can wear it, and {who}"))
    return out


def wrong_class(path):
    """{(thing, why): loadouts} for what the class of a build can't wear, use or take. No reason makes up for one: build_check.py fails it for good."""
    if str(path).endswith(".build"):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        numbers = {n[2]: i for i, n in ascendancy_nodes().items()}
        texts = [re.sub(r"<[^>]*>|[{}]", "", s.get("additional_text", "")) for s in data.get("inventory_slots", [])]
        skills = [gem_ids().get(g.get("id"), "") for g in data.get("skills", [])]
        # The planner lists what the tree gives as plain passives, so its skills are all gems.
        found = not_for(data.get("ascendancy"), [numbers[p["id"]] for p in data.get("passives", []) if p.get("id") in numbers], skills, ["Rarity: RARE\n" + t for t in texts])
        return {f: {"build"} for f in found}
    root, out = ET.parse(path).getroot(), defaultdict(set)
    skill_sets, item_sets = ({s.get("title") or "Default": s for s in root.iter(kind)} for kind in ("SkillSet", "ItemSet"))
    texts = {i.get("id"): i.text or "" for i in root.iter("Item")}
    for spec in root.iter("Spec"):
        if spec.get("ascendancyInternalId") is None and spec.get("ascendClassId") not in (None, "0"):
            continue   # an old file that names the ascendancy by its place only: PoB writes both now
        title = spec.get("title") or "Default"
        skills = [gem_ids().get(g.get("gemId")) or g.get("nameSpec") or "" for s in (skill_sets[title].iter("Skill") if title in skill_sets else ())
                  if (s.get("source") or "nil") == "nil" and s.get("enabled") != "false" for g in s.iter("Gem") if g.get("enabled") != "false"]
        worn = [texts.get(s.get("itemId"), "") for s in [*(item_sets[title].iter("Slot") if title in item_sets else ()), *spec.iter("Socket")]]
        own = spec.get("ascendancyInternalId")
        for found in not_for(own if own in ascendancies() else None, filter(None, (spec.get("nodes") or "").split(",")), skills, worn):
            out[found].add(title)
    return dict(out)


def cautions(path, book=None):
    """{(thing, why): loadouts} for items that exist but are easy to misjudge: they work for one named skill, or cost a fortune."""
    root, out = ET.parse(path).getroot(), defaultdict(set)
    book = book or prices.Book()
    worn = defaultdict(set)
    for holder in [*root.iter("ItemSet"), *root.iter("Spec")]:
        for slot in [*holder.iter("Slot"), *holder.iter("Socket")]:
            worn[slot.get("itemId")].add(holder.get("title") or "Default")
    for item in root.iter("Item"):
        lines = [re.sub(r"\{[^}]*\}", "", x).strip() for x in (item.text or "").strip().splitlines()]
        if item.get("id") not in worn or len(lines) < 2:
            continue
        title, where = lines[1], worn[item.get("id")]
        unique = lines[0] in ("Rarity: UNIQUE", "Rarity: RELIC")
        roll = None
        for line in lines[2:]:
            m = re.fullmatch(r"\+(\d+) to Level of all (?:(.+) )?Skills", line)
            if not m:
                continue
            if (m[2] or "").lower() in gem_index():
                roll = m[1]
                out[title, f"works for {m[2]} only: \"{line}\""] |= where
            elif title in ONE_SKILL and not m[2]:
                roll = m[1]
                out[title, "each one is for one named skill, so this line is a different item: name the skill"] |= where
        paid = dearest(book, title, roll) if unique else None
        if paid and paid[0] >= DEAR:
            extra = [re.sub(r"\{[^}]*\}", "", x).strip() for x in (item.text or "").splitlines() if "{enchant}" in x] if "Corrupted" in lines else []
            loose = "" if paid[1].startswith("asked for") else "; the cheapest copy at any roll, so one like this costs more" if extra or "Corrupted" in lines else "; the cheapest copy at any roll"
            out[title, f"costs about {paid[0]:,.0f} divines ({paid[1]}{loose}{': this one also needs the corruption ' + ', '.join(extra) if extra and loose else ''})"] |= where
    return dict(out)


def near_best(raw: str) -> tuple[int, int]:
    """(lines rolled in the top fifth of their range, lines with a range) of a unique: the saved price is the cheapest copy's, whatever its rolls."""
    lines = [re.sub(r"\{[^}]*\}", "", x).strip() for x in raw.strip().split("\n") if "{enchant}" not in x and "{rune}" not in x]
    known, good, seen = unique_lines().get(lines[1].lower(), {}) if len(lines) > 1 else {}, 0, 0
    for key, have in map(shape, lines[2:]):
        ranges = [(h[0], lo, hi) for top in known.get(key, [])[:1] if len(top) == len(have) for h, (lo, hi) in zip(have, top) if lo != hi]
        seen += bool(ranges)
        good += bool(ranges) and all(h >= lo + 0.8 * (hi - lo) for h, lo, hi in ranges)
    return good, seen


def dearest(book, title, roll=None, mine=True, raw=""):
    """(divines, which price) from the saved prices, or None; 0 for one the player owns (owned.py), unless mine is off. A unique with its own roll is priced by that roll.
    raw: the copy's own text; a Mageblood is then priced by its Legacies, a Prism of Belief by its roll, and None when no saved listing has them (unique_copies.ask says how rare it is)."""
    if mine and (have := owned.unique(title, roll)):
        return 0.0, owned.says(have)
    if raw and not roll:
        roll = next((m[1] for x in raw.splitlines() if (m := re.fullmatch(r"\+(\d+) to Level of all (.+) Skills", re.sub(r"\{[^}]*\}", "", x).strip())) and m[2].lower() in gem_index()), None)
    if roll:
        rows = [k for k in book.rows if k.startswith(f"{title} +{roll} ".lower())]
        if rows:
            key = max(rows, key=lambda k: book.rows[k]["time"])
            return book.price(key), f"asked for {book.rows[key]['key']}, {book.rows[key]['time']:%Y-%m-%d}"
    if raw and title == "Mageblood":
        import unique_copies
        if unique_copies.legacies(raw):
            paid, said = unique_copies.ask(raw)
            return None if paid is None else (paid, said)
    key = next((k for k in book.rows if k.startswith("unique-") and k.endswith("/" + title.lower())), None)
    return (book.price(key), f"poe.ninja, {book.rows[key]['time']:%Y-%m-%d}") if key else None


SOCKETED = ("runes", "soul-cores", "idols", "abyssal-bones")    # where the saved prices keep what goes in a socket


def rune_price(book, name: str) -> tuple[float, str] | None:
    """(divines, which price) of a rune, idol, soul core or eye, or None. Nobody sells a Legacy rune: an Aldur's Legacy makes it out of its unique, so it costs both [rune/aldurs-legacy]."""
    if key := next((k for kind in SOCKETED if (k := f"{kind}/{name}".lower()) in book.rows), None):
        return book.price(book.rows[key]["key"]), f"{book.rows[key]['time']:%Y-%m-%d}"
    row = next(iter(db.game().execute("select wear_limit from socketable where name = ?", (name,))), None) if name.startswith("Legacy of ") else None
    if not row or "Aldur's Legacy" not in (row[0] or ""):
        return None
    maker, unique = rune_price(book, "Aldur's Legacy"), dearest(book, name.removeprefix("Legacy of "), mine=False)
    return (maker[0] + unique[0], f"an Aldur's Legacy, {maker[0]:.3g}, and {name.removeprefix('Legacy of ')}, {unique[0]:.3g}, {maker[1]}") if maker and unique else None


def check_ingame(path, gems_only=False):
    """An in-game .build file: gem ids, and the items it names."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    hits, ids = defaultdict(set), gem_ids()

    def walk(value):
        if isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)
        elif isinstance(value, str) and re.match(r"Metadata/Items/Gems?/", value):
            name = ids.get(value)
            bad = check_gem(name) if name else ("UNCONFIRMED", "gem id not in PoB's list")
            if bad:
                hits[(bad[0], "gem", name or value, bad[1])].add("build")

    walk(data.get("skills", []))
    if gems_only:
        return hits
    for slot in data.get("inventory_slots", []):
        head = re.match(r"<rgb\(175, 96, 37\)>\{<b>\{([^\n}]+)", slot.get("additional_text", ""))
        if head:
            for level, thing, why in check_item(f"Rarity: UNIQUE\n{head[1]}"):
                hits[(level, "item", thing, why)].add("build")
    return hits


def check_file(path, gems_only=False):
    return (check_ingame if str(path).endswith(".build") else check_xml)(path, gems_only)


def warn(path):
    """For other tools: name what 1.0 doesn't have, on stderr, and carry on."""
    for (level, kind, thing, why), _ in sorted(check_file(path).items()):
        if level == "FAIL":
            print(f"WARNING: {os.path.basename(path)}: {kind} {thing}: {why}", file=sys.stderr)


def allowed_notables(ascendancy=None):
    """Notables any character can have, and with an ascendancy also its own and those only it unlocks on the main tree."""
    barred = {}
    for n in tree_path.load_tree().values():
        if isinstance(n, dict) and n.get("name") in tree()[1]:
            whose = n.get("ascendancyName") or (n.get("unlockConstraint") or {}).get("ascendancy")
            barred.setdefault(n["name"], set()).add(whose)
    if ascendancy and ascendancy not in ascendancies().values():
        raise ValueError(f"no ascendancy is called {ascendancy!r}: {', '.join(sorted(set(ascendancies().values())))}")
    return sorted(n for n in tree()[1] if barred.get(n, {None}) & {None, ascendancy})


def check_name(name):
    """[(kind, name, level, why)] of every gem, unique, base, rune or notable with this name. OK: 1.0 has it. Empty: nothing has the name."""
    key, out = name.strip().lower(), []
    if row := gem_index().get(key):
        why = gem_gone(row)
        out.append(("gem", row["name"], "FAIL" if why else "OK" if gem_known(row) else "UNCONFIRMED", why or ("" if gem_known(row) else "only its name is known")))
    live, dead = uniques()
    if key in live | dead:
        proper = next((u["name"] for u in db.rows(ROOT / "data/uniques/uniques.jsonl") if u["name"].lower() == key), name)
        out.append(("unique", proper, "FAIL" if key in dead else "OK", "Path of Building marks it as no longer obtainable" if key in dead else ""))
    for b in {b["name"]: b for b in db.rows(ROOT / "data/item-bases/bases.jsonl") if b["name"].lower() == key}.values():
        why = "gone from the game in 1.0" if removed_base(b["name"]) else "no rare or magic item can have it: " + never_rare()[b["name"]] if b["name"] in never_rare() else ""
        out.append(("base", b["name"], "FAIL" if why else "OK", why))
    if notable := next((n for n in tree()[1] if n.lower() == key), None):
        whose = sorted({w for n in tree_path.load_tree().values() if isinstance(n, dict) and n.get("name") == notable
                        and (w := n.get("ascendancyName") or (n.get("unlockConstraint") or {}).get("ascendancy"))})
        out.append(("notable", notable, "OK", f"only for the {' or '.join(whose)}" if whose and notable not in allowed_notables() else ""))
    return out


def near(name):
    """Names close to this one, for a typing error."""
    import difflib
    known = {n.lower(): n for n in [*(r["name"] for r in gem_rows()), *(u["name"] for u in db.rows(ROOT / "data/uniques/uniques.jsonl")), *bases(), *tree()[1]]}
    return [known[n] for n in difflib.get_close_matches(name.lower(), known, 5, 0.75)]


@lru_cache(None)
def fed_by(support):
    """What a support takes for every use, in words, or "": PoB counts it as always there. "12 Combo before each use", "Flask charges with every use"."""
    text = gem_page.text(Path((gem_index().get(support.lower()) or {}).get("file") or "").stem)
    if m := re.search(r"Supported Skills require (\d+) (Combo|Glory) to use", text):
        return f"{m[1]} {m[2]} before each use"
    if re.search(r"consumes? .{0,40}flask charges", text, re.I):
        return "Flask charges with every use"
    return "Rage with every use" if re.search(r"\bspend(?:ing)? Rage to\b", text) else ""


@lru_cache(None)
def sure_supports():
    """The supports whose gain PoB may count as it is. The rest wait for something it takes for granted: armour broken, a Bleeding to eat, Combo, Rage."""
    return frozenset(n for n in allowed("supports", conditional=False) if not fed_by(n))


def allowed(kind, conditional=True, ascendancy=None):
    if kind in ("supports", "skills"):
        want = {"support"} if kind == "supports" else {"active", "spirit", "meta"}
        return sorted(r["name"] for r in gem_rows() if r["kind"] in want and not gem_gone(r)
                      and (conditional or not re.search("payoff|trigger", r["tags"], re.I))
                      and gem_known(r) and r["pob_change"] != "not in PoB")
    if kind == "uniques":
        return sorted(u["name"] for u in db.rows(ROOT / "data/uniques/uniques.jsonl") if u["stats"] != "not-published" and u["name"].lower() not in uniques()[1])
    return sorted(bases().keys() - never_rare().keys()) if kind == "bases" else allowed_notables(ascendancy)


def gone():
    """[(kind, name, why)] of everything Path of Building or the client still lists that can't be had in 1.0."""
    out = [("gem", r["name"], why) for r in gem_rows() if (why := gem_gone(r))]
    out += [("unique", name, "Path of Building marks it as no longer obtainable") for name in uniques()[1]]
    for b in db.rows(ROOT / "data/item-bases/bases.jsonl"):
        if removed_base(b["name"]):
            out.append(("base", b["name"], "gone from the game in 1.0"))
        elif b["release_state"] != "released":
            out.append(("base", b["name"], "only as part of a unique" if b["release_state"] == "unique_only" else f"client says {b['release_state']}"))
        elif b["name"] in never_rare():
            out.append(("base", b["name"], "no rare has it: " + never_rare()[b["name"]]))
    return sorted(set(out))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("builds", nargs="*", metavar="build or name")
    ap.add_argument("--allowed", choices=["supports", "skills", "uniques", "bases", "notables"])
    ap.add_argument("--gone", action="store_true")
    ap.add_argument("--no-conditional", action="store_true")
    ap.add_argument("--ascendancy", help="with --allowed notables: also what this ascendancy has or unlocks")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not (POB / "Data" / "Gems.lua").exists():
        sys.exit(f"PoB data not found under {POB} (python tools/pob_sync.py)")
    if a.gone:
        rows = gone()
        print(json.dumps(rows) if a.json else "\n".join("\t".join(r) for r in rows))
        return 0
    if a.allowed:
        try:
            names = allowed(a.allowed, not a.no_conditional, a.ascendancy)
        except ValueError as e:
            ap.error(str(e))
        print(json.dumps(names) if a.json else "\n".join(names))
        if hidden := sorted(set(allowed(a.allowed)) - set(names)) if a.no_conditional else []:
            print(f"left out, tagged Payoff or Trigger (some work without a condition, so read the text of one you need): {', '.join(hidden)}", file=sys.stderr)
        return
    if not a.builds:
        ap.error("name a build file or a thing, or use --allowed")
    failed, report = False, {}
    if names := [b for b in a.builds if not os.path.exists(b) and not re.search(r"\.(xml|build)$|[/\\]", b)]:
        found = {n: check_name(n) for n in names}
        if a.json:
            print(json.dumps({n: [dict(zip(("kind", "name", "level", "why"), f)) for f in hits] for n, hits in found.items()}, indent=1))
        for name, hits in found.items() if not a.json else ():
            for kind, proper, level, why in hits:
                print(f"{level} {kind}: {proper}: {why or 'in 1.0'}{'. Being in the data is no proof that it drops' if level == 'OK' and kind == 'unique' else ''}")
            if not hits:
                print(f"UNCONFIRMED: no gem, unique, base, rune or notable is called {name!r}" + (f". Close: {', '.join(c)}" if (c := near(name)) else ""))
        failed = any(level == "FAIL" for hits in found.values() for _, _, level, _ in hits) or not all(found.values())
        a.builds = [b for b in a.builds if b not in names]
        if not a.builds:
            sys.exit(1 if failed else 0)
    if lost := [b for b in a.builds if not os.path.exists(b)]:
        ap.error(f"there is no file {', '.join(lost)}")
    for path in a.builds:
        hits = sorted((*k, sorted(v)) for k, v in check_file(path).items())
        report[path] = [dict(zip(("level", "kind", "name", "why", "loadouts"), h)) for h in hits]
        fails = sum(h[0] == "FAIL" for h in hits)
        failed |= fails > 0
        if not a.json:
            name = os.path.basename(path)
            print(f"{'FAIL' if fails else 'OK'}: {name}: {fails} not in 1.0, {len(hits) - fails} unconfirmed")
            for level, kind, thing, why, where in hits:
                print(f"  {level} {kind}: {thing}: {why} [{len(where)} loadout{'s' * (len(where) != 1)}]")
            for (thing, why), where in {} if name.endswith(".build") else sorted(cautions(path).items()):
                print(f"  LOOK item: {thing}: {why} [{len(where)} loadout{'s' * (len(where) != 1)}]")
    if a.json:
        print(json.dumps(report, indent=1))
    elif any(h["level"] == "UNCONFIRMED" for hits in report.values() for h in hits):
        print(f"UNCONFIRMED: there is no data on it here. {toolkit.DECIDE}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
