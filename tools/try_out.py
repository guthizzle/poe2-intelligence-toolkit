#!/usr/bin/env python3
"""Try changes to a build side by side, instead of writing a script for them. The build file isn't touched.

  python tools/try_out.py build.xml --loadout "Full juice (lvl 95)" \\
      "gem: Close Combat II > Burgeon II" \\
      "skill: +Herald of Ash, Magnified Area II; skill: -Blink" \\
      "item: Belt = Headhunter" "item: Boots + +35% increased Movement Speed" "passive: +Giant's Blood; passive: -Heavy Weaponry"

Each quoted text is one variant. Parts of a variant are separated by "; ":

  gem: OLD > NEW             another gem in its place (a support, or the skill itself); same level and quality
  gem: +NEW on SKILL         one more support on that skill or meta gem, also one a worn item grants;   gem: -OLD  takes one out
                             " on SKILL" after any of them says which skill is meant
  skill: +SKILL, SUPPORT..   a skill of its own, level 20;     skill: -SKILL  takes it out with its supports
                             A new one is shown by itself too: hit, reach, uses a second and Mana, for a map skill beside the boss skill
  skill: +SKILL again, SUPPORT..   a second copy with its own supports. Name it "SKILL #2" afterwards
  socket: SKILL in META      into that meta gem (a curse into Blasphemy), out of its own place with its supports; adds what isn't there yet
  socket: SKILL again in META    a second copy of it in another meta gem, without supports of its own
  also: SKILL, form 3, times 2   count another form of the skill beside it (Cyclone's blood waves), or the same hit more than once
  form: SKILL = 2            count this form instead: one that already has the first one's damage in it, as Comet's Fire-Infused form has the cold hit
  times: SKILL = 2           how often its damage counts, such as 2 for two waves that both hit (PoB counts both weapons itself)
  level: GEM = 21            a gem at another level, as a corruption gives it
  item: SLOT = UNIQUE        put it on, middle rolls;          item: SLOT =  empties the slot
  item: SLOT = BASE          a plain one, such as a Silver Charm (magic) or a base without modifiers
  item: Jewel 7960 = Prism of Belief with +3 Comet     a jewel whose lines differ from copy to copy, with the lines you name, "|" between two
  item: Weapon 2 = copy of Weapon 1
  item: SLOT = text FILE     the item text in that file, as the game or Path of Building copies it
  item: SLOT = from FILE | LOADOUT | SLOT     what another loadout or build wears; without the last one, the same slot
  item: SLOT = listing 8a457fc4        a saved rare by its id, its fractured, desecrated and crafted lines marked; its sockets are empty, so add runes with rune:
  item: SLOT + LINE          add a modifier line;              item: SLOT - TEXT  drops the lines that contain the text
  base: SLOT = BASE          another base under the rare worn there: modifiers, runes and enchantments stay, attributes are mended
  rune: SLOT N = RUNE        in the slot's Nth socket, uniques too
  passive: +NAME, -NAME      a name or an id; what joins it to the tree comes along. --pay gives back the worst branches for it, so the numbers are
                             what it is worth at the points the build has
  attributes: mend           turn attribute passives until gear and gems can be worn
  config: NAME = VALUE       one of PoB's own settings
  custom: +LINE, -TEXT       a modifier line typed in, or the typed lines with that text taken out
  buff: NAME x10             a buff PoB doesn't know (Satiated), at that many stacks, from the game's glossary

An item takes the skill it grants along. It prints Full DPS, effective life, movement speed and points beside the build as it is, what each
variant newly falls short of or falls much shorter of, and passives that stay because others hang on them.
--show "life, mana, [Sunder].radius" puts those numbers beside each variant too, any formula as tools/aims.py reads them.
--goal "dps * area" shows that one, and --best and --pile then go by it instead of damage.
--best FILE writes the variant with the most damage that falls short of nothing new, --keep N FILE the Nth: that loadout alone.
--pile FILE puts variants on top of each other: the best goes in, the rest are tried again on that, until none adds damage. One file, no loop of your own.
None of them writes over a file that exists: they say so and end with error code 2.
--apply FILE makes one variant in every loadout (or each --loadout named) and writes the whole build:
  python tools/try_out.py build.xml "base: Boots = Sandsworn Sandals" --apply new.xml
Legal or not isn't checked here: tools/build_check.py does. For all supports at once use tree_weights.py supports, for gear gear_search.py.
"""
from __future__ import annotations

import argparse
import copy
import re
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import affix_check  # noqa: E402
import db  # noqa: E402
import fight_average  # noqa: E402
import gear_search  # noqa: E402
import listings  # noqa: E402
import make_build  # noqa: E402
import obtainable  # noqa: E402
import skill_test  # noqa: E402
import tree_path  # noqa: E402
import unique_copies  # noqa: E402
from formula import BadFormula, Formula, NoSkill  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

OWN = ("said", "mend", "lost", "ascended", "spent", "pay")   # what this tool notes in a plan, which make_build.py doesn't know


TRIED = "tried"   # the name of a typed line that a variant added


class BadChange(Exception):
    """A change that can't be read or made."""


def name_of(gem) -> str:
    return gem if isinstance(gem, str) else gem["name"]


def find_gem(x: dict, name: str) -> tuple[list, int]:
    for g in x["skills"]:
        for i, gem in enumerate(g["gems"]):
            if name_of(gem).lower() == name.lower():
                return g["gems"], i
    raise BadChange(f"no gem {name!r} in this loadout; it has {', '.join(name_of(m) for g in x['skills'] for m in g['gems'])}")


def same_skill(x: dict, gems: list) -> list[list]:
    """The gems of every group of this skill: one that counts two forms is written as two groups, and has one set of supports.
    A second copy of the skill with other supports is another skill."""
    names = [name_of(g) for g in gems]
    return [g["gems"] for g in x["skills"] if [name_of(m) for m in g["gems"]] == names]


def skills_in(group: dict) -> list[str]:
    """The skills of a group, small letters: the skill itself, and a meta gem beside it (Blasphemy and its curse)."""
    return [name_of(g).lower() for g in group["gems"][:skill_test.held(group["gems"])]]


def find_skill(x: dict, name: str) -> dict:
    """The group of this skill or meta gem. "Sunder #2" is the second one; a skill that a worn item grants gets a group when it has none."""
    text, _, nth = name.partition(" #")
    text, n = text.strip().lower(), int(nth) if nth.strip().isdigit() else 1
    found = [g for g in x["skills"] if name_of(g["gems"][0]).lower() == text]
    found += [g for g in x["skills"] if g not in found and text in skills_in(g)]
    if len(found) >= n > 0:
        return found[n - 1]
    for slot, raw in x["items"].items():
        granted = next((s for s in granted_by(raw) if s.lower() == text), None)
        if granted and n == 1:
            x["skills"].append({"gems": [granted], "from": slot, "full_dps": False})
            return x["skills"][-1]
    raise BadChange(f"no skill {name!r}; there are {', '.join(name_of(g['gems'][0]) for g in x['skills'])}")


def granted_by(raw) -> list[str]:
    """The skills an item's text says it grants."""
    return re.findall(r"^(?:\{[^}]*\})*Grants Skill: (?:Level \(?[\d-]+\)? )?(.+?)\s*$", raw, re.M) if isinstance(raw, str) else []


def parted(text: str, word: str) -> tuple[str, str]:
    """("+Rage III", "Cast on Critical") from "+Rage III on Cast on Critical": what stands left of the word has to be a gem's whole name."""
    gems, at = obtainable.gem_index(), len(text)
    while (at := text.rfind(word, 0, at)) >= 0:
        if text[:at].split(" > ")[-1].lstrip("+-").strip().lower() in gems:
            return text[:at].strip(), text[at + len(word):].strip()
    if any(t.lstrip("+-").strip().lower() in gems for t in text.split(" > ")):
        return text, ""
    left, _, right = text.partition(word)
    return left.strip(), right.strip()


def change_gem(x: dict, what: str) -> None:
    what, only = parted(what, " on ")
    where = find_skill(x, only) if only else None
    look = {**x, "skills": [where]} if where else x
    if what.startswith("+"):
        if not where:
            raise BadChange("say which skill gets the support: gem: +Rage III on Cyclone")
        for gems in same_skill(x, where["gems"]):
            gems.append(what[1:].strip())
    elif what.startswith("-"):
        gems, i = find_gem(look, what[1:].strip())
        if i == 0:
            raise BadChange(f"{what[1:].strip()} is the skill itself: use skill: -{what[1:].strip()}")
        gone = name_of(gems[i])
        for each in same_skill(x, gems):
            each[:] = [each[0], *(g for g in each[1:] if name_of(g) != gone)]
    elif " > " in what:
        old, new = (t.strip() for t in what.split(" > ", 1))
        gems, i = find_gem(look, old)
        gone = name_of(gems[i])
        for each in same_skill(x, gems):
            each[:] = [g if name_of(g) != gone else {**g, "name": new} if isinstance(g, dict) else new for g in each]
    else:
        raise BadChange("a gem change looks like OLD > NEW, +NEW on SKILL or -OLD")


def change_skill(x: dict, what: str) -> None:
    if what.startswith("-"):
        name = what[1:].strip()
        group = find_skill(x, name)
        if name_of(group["gems"][0]).lower() == name.partition(" #")[0].strip().lower():
            x["skills"].remove(group)
        else:   # it sits in a meta gem's group, or is the meta gem beside the skill
            group["gems"] = [g for g in group["gems"] if name_of(g).lower() != name.partition(" #")[0].strip().lower()]
        return
    new, *supports = [t.strip() for t in what.lstrip("+").split(",")]
    again = new.endswith(" again")
    new = new.removesuffix(" again").strip()
    if not again and any(new.lower() in skills_in(g) for g in x["skills"]):
        raise BadChange(f"{new} is there already; \"skill: +{new} again, SUPPORT, ...\" adds a second copy")
    x["skills"].append({"gems": [new, *supports], "level": 20, "quality": 20, "full_dps": False})


def change_socket(x: dict, what: str) -> str:
    """Put a skill into a meta gem's group, where its own supports go along: a curse into Blasphemy."""
    name, meta = parted(what, " in ")
    again, name = name.endswith(" again"), name.removesuffix(" again").strip()
    if not meta:
        raise BadChange("socket: SKILL in META, such as socket: Despair in Blasphemy")
    try:
        holder = find_skill(x, meta)
    except BadChange:
        holder = {"gems": [{"name": meta, "level": 20, "quality": 20}], "full_dps": False}
        x["skills"].append(holder)
    if name.lower() in skills_in(holder):
        raise BadChange(f"{name} is in {meta} already")
    try:
        old = None if again else find_skill(x, name)
    except BadChange:
        old = None
    if old and (old.get("from") or len(skills_in(old)) > 1):
        raise BadChange(f"{name} is given by {old['from']}, so it can't be socketed" if old.get("from") else f"{name} sits in {name_of(old['gems'][0])}; take it out first: skill: -{name}")
    first = old["gems"][0] if old else {}
    gem = {"level": 20, "quality": 20, **{k: old[k] for k in ("level", "quality") if old and k in old}, **(first if isinstance(first, dict) else {}), "name": name_of(first) if old else name}
    own = [g for g in (old["gems"][1:] if old else []) if name_of(g) not in {name_of(m) for m in holder["gems"]}]
    at = skill_test.held(holder["gems"])
    holder["gems"] = [*holder["gems"][:at], gem, *holder["gems"][at:], *own]
    if old:
        holder["full_dps"] = bool(holder.get("full_dps") or old.get("full_dps"))
        if x["skills"][0] is old:   # the first skill is the main one
            x["skills"].remove(holder)
            x["skills"][0] = holder
        else:
            x["skills"].remove(old)
    return f"{', '.join(map(name_of, own))} went along into {meta}" if own else ""


def change_also(x: dict, what: str) -> None:
    m = re.fullmatch(r"(.+?), form (\d+)(?:, times ([\d.]+))?", what)
    if not m:
        raise BadChange("another form looks like also: Cyclone, form 3, times 2")
    skill = find_skill(x, m[1])
    skill.setdefault("stat_set", 1)
    copied = {**copy.deepcopy(skill), "stat_set": int(m[2]), "full_dps": True}
    copied.pop("count", None)
    if m[3]:
        copied["count"] = float(m[3])
    x["skills"].insert(x["skills"].index(skill) + 1, copied)


def change_form(x: dict, what: str) -> None:
    name, _, n = (t.strip() for t in what.partition("="))
    if not re.fullmatch(r"\d+", n):
        raise BadChange("another form instead looks like form: Comet = 2")
    find_skill(x, name)["stat_set"] = int(n)


def change_times(x: dict, what: str) -> None:
    name, _, n = (t.strip() for t in what.partition("="))
    if not re.fullmatch(r"[\d.]+", n):
        raise BadChange("a count looks like times: Cyclone = 2")
    find_skill(x, name)["count"] = float(n)


def change_level(x: dict, what: str) -> None:
    name, _, n = (t.strip() for t in what.partition("="))
    if not re.fullmatch(r"\d+", n):
        raise BadChange("a gem's level looks like level: Cyclone = 21")
    gems, i = find_gem(x, name)
    gone = name_of(gems[i])
    for each in same_skill(x, gems):
        each[:] = [g if name_of(g) != gone else {**(g if isinstance(g, dict) else {"name": g}), "level": int(n)} for g in each]


def wear(x: dict, slot: str, raw: str) -> str:
    """Put this item text in a slot ("" empties it). A skill the old item gave goes with it, unless the new one gives it too."""
    place, key = (x["jewels"], slot.split()[1]) if slot.startswith("Jewel ") else (x["items"], slot)
    new = {s.lower() for s in granted_by(raw)}
    lost = [g for g in x.get("skills", []) if g.get("from") == slot and name_of(g["gems"][0]).lower() not in new]
    if lost:
        x["skills"] = [g for g in x["skills"] if g not in lost]
    if raw:
        place[key] = raw
    else:
        place.pop(key, None)
    return f"with the old item goes its skill {', '.join(name_of(g['gems'][0]) for g in lost)}" if lost else ""


def item_called(pob: Pob, name: str) -> str:
    """The text of a unique, of a saved listing, or of a plain base: magic for a flask or charm, else a rare with no modifiers."""
    if name.lower().startswith("listing "):
        try:
            return pob.read_item(listings.as_typed(name.split()[1]))["raw"].strip()
        except LookupError as e:
            raise BadChange(str(e)) from None
    name, _, lines = name.partition(" with ")
    try:
        raw = pob.item_text(unique=name)["raw"]
        own = next((n for n in unique_copies.PICKED if n.lower() == name.lower()), None)
        return chosen_lines(own, raw, lines) if own else raw
    except PobError as e:
        base = next((b for b in obtainable.bases() if b.lower() == name.lower()), None)
        if not base:
            raise BadChange(f"{e}, and no base either") from None
    if base.endswith(("Charm", "Flask")):
        return pob.item_text(base=base, name=base, rarity="MAGIC")["raw"].strip()
    return pob.item_text(base=base, name="Plain")["raw"].strip()


def chosen_lines(name: str, raw: str, said: str) -> str:
    """This jewel with only the lines named: "+3 Comet | ...", the words of one line each, with its roll when a number leads."""
    places, picks = unique_copies.choices(raw), []
    for part in filter(None, (p.strip() for p in said.split("|"))):
        number, words = re.fullmatch(r"(?:\+?(\d+(?:\.\d+)?)%? )?(.+)", part).groups()
        found = [(k, line) for k, place in enumerate(places) for line in place if words.lower() in line.lower()]
        whole = [f for f in found if re.search(rf"(?<!\w){re.escape(words)}(?!\w)", f[1], re.I)]
        named = {line for _, line in whole or found}
        if len(named) != 1:
            raise BadChange(f"{name} has " + (f"{len(named)} lines with {words!r}, such as {'; '.join(sorted(gear_search.untagged(x) for x in named)[:4])}" if named else f"no line with {words!r} left to choose"))
        k, line = (whole or found)[0]
        places.pop(k)
        picks.append(re.sub(r"\([\d.]+-[\d.]+\)", number, re.sub(r"\{range:[\d.]+\}", "", line), count=1) if number else line)
    if not picks:
        raise BadChange(f"no two copies of {name} are alike: name its lines, \"{name} with <words of a line>\"")
    return unique_copies.with_lines(raw, picks)


def brought(slot: str, rest: str, pob: Pob) -> str | None:
    """The text of an item from a file, or from what another loadout wears; None when the words ask for neither."""
    how, _, where = rest.partition(" ")
    if how not in ("text", "from") or not where:
        return None
    parts = [p.strip() for p in where.split("|")]
    if not Path(parts[0]).is_file():
        raise BadChange(f"no file {parts[0]}")
    if how == "text":
        return pob.read_item(Path(parts[0]).read_text(encoding="utf-8-sig"))["raw"].strip()
    other = one_loadout(Path(parts[0]), parts[1] if len(parts) > 1 and parts[1] else None)["loadouts"][0]
    at = parts[2] if len(parts) > 2 else slot
    worn = (other["jewels"] if at.startswith("Jewel ") else other["items"]).get(at.split()[1] if at.startswith("Jewel ") else at)
    if worn is None:
        raise BadChange(f"{other['name']} wears nothing in {at!r}")
    return make_build.item_raw(pob, slot, worn, [])


def change_item(x: dict, what: str, pob: Pob) -> str:
    m = re.match(r"(.+?) ([=+-])(?: |$)(.*)", what)
    if not m:
        raise BadChange("an item change looks like SLOT = UNIQUE or BASE, SLOT + LINE or SLOT - TEXT")
    slot, how, rest = m[1].strip(), m[2], m[3].strip()
    place, key = (x["jewels"], slot.split()[1]) if slot.startswith("Jewel ") else (x["items"], slot)
    if how == "=":
        if rest.startswith("copy of "):
            if rest[8:].strip() not in x["items"]:
                raise BadChange(f"nothing is worn in {rest[8:].strip()!r}")
            return wear(x, slot, make_build.item_raw(pob, slot, x["items"][rest[8:].strip()], []))
        raw = (brought(slot, rest, pob) or item_called(pob, rest)) if rest else ""
        empty, said = key not in place, wear(x, slot, raw)
        if rest and empty and slot.startswith(("Flask", "Charm")) and slot not in x.get("active", []):
            x["active"] = [*x.get("active", []), slot]
            said = f"{slot} counts as running"
        return said
    if key not in place:
        raise BadChange(f"nothing is worn in {slot!r}; there are {', '.join(x['items'])}")
    lines = make_build.item_raw(pob, slot, place[key], []).split("\n")
    if how == "+":
        lines.append(rest)
    else:
        at = next(i for i, y in enumerate(lines) if y.startswith("Implicits:"))
        kept = [y for y in lines[at + 1:] if rest.lower() not in y.lower()]
        if len(kept) == len(lines) - at - 1:
            raise BadChange(f"no line of {slot} contains {rest!r}")
        n = int(lines[at].split(":")[1])
        lines = [*lines[:at], f"Implicits: {n - sum(rest.lower() in y.lower() for y in lines[at + 1:at + 1 + n])}", *kept]
    place[key] = "\n".join(y for y in lines if not y.startswith("Unique ID:"))   # an edited item isn't the one from the game any more
    return ""


def change_rune(x: dict, what: str, pob: Pob) -> None:
    m = re.match(r"(.+) (\d+) = (.+)", what)
    if not m or m[1] not in x["items"]:
        raise BadChange("a rune change looks like Helmet 1 = Perfect Body Rune, with a slot that is worn")
    raw = make_build.item_raw(pob, m[1], x["items"][m[1]], [])
    runes = affix_check.sockets_of(raw) or re.findall(r"^Rune: (.+)$", raw, re.M)
    n, new = int(m[2]), m[3].strip()
    if not 1 <= n <= len(runes):
        raise BadChange(f"{m[1]} has {len(runes)} socket(s)")
    if new != "None" and not pob.socket_item(raw, [new])["lines"]:
        raise BadChange(f"{new} gives nothing in {m[1]}")
    runes[n - 1] = new
    x["items"][m[1]] = pob.socket_item(raw, runes)["raw"]


def rebased(pob: Pob, raw: str, base: str) -> str:
    """A rare on another base: its modifiers, runes, enchantments, quality and corruption stay, what the base itself gives changes."""
    made = gear_search.worn_mods(raw)
    if not made:
        raise BadChange("only a rare can be put on another base")
    name = next((b for b in obtainable.bases() if b.lower() == base.lower()), None)
    if not name:
        raise BadChange(f"no item base called {base!r}")
    lines, _, _ = made
    at = next(i for i, y in enumerate(lines) if y.startswith("Implicits:"))
    n = int(lines[at].split(":")[1])
    head = {k: next((y.split(":")[1].strip() for y in lines[:at] if y.startswith(k + ":")), None) for k in ("Quality", "Item Level")}
    runes = [y[6:] for y in lines[:at] if y.startswith("Rune: ")]
    new = pob.item_text(base=name, name=lines[1], level=int(head["Item Level"] or 82), quality=int(head["Quality"] or 0))["raw"].strip().split("\n")
    top = next(i for i, y in enumerate(new) if y.startswith("Implicits:"))
    extra = [y for y in lines[at + 1:at + 1 + n] if "{enchant}" in y and "{rune}" not in y]
    text = "\n".join([*new[:top], f"Implicits: {len(extra) + len(new) - top - 1}", *extra, *new[top + 1:], *lines[at + 1 + n:]])
    return pob.socket_item(text, runes)["raw"] if runes else text


def change_base(x: dict, what: str, pob: Pob) -> str:
    slot, eq, base = (t.strip() for t in what.partition("="))
    if not eq or not base:
        raise BadChange("another base looks like base: Boots = Sandsworn Sandals")
    if slot not in x["items"]:
        raise BadChange(f"nothing is worn in {slot!r}; there are {', '.join(x['items'])}")
    said = wear(x, slot, rebased(pob, make_build.item_raw(pob, slot, x["items"][slot], []), base))
    return said


def change_attributes(x: dict, what: str) -> None:
    if what != "mend":
        raise BadChange("attributes: mend turns attribute passives until gear and gems can be worn")


def to_turn(mine: dict[str, list[int]], m: dict) -> list[tuple[int, str, str]]:
    """[(attribute passive, from, to)] so that no attribute is short of what gear and gems need, as far as the others can spare. mine: {"str": ids}."""
    left = {a: list(ids) for a, ids in mine.items()}
    spare = {a: min(max(0, int((m[a] - m["req_" + a]) // 5)), len(left.get(a, ()))) for a in ("str", "dex", "int")}
    out = []
    for b in spare:
        short = max(0, -int((m[b] - m["req_" + b]) // 5))
        for a in sorted(spare, key=lambda a: -spare[a]):
            n = min(short, spare[a]) if a != b else 0
            out += [(left[a].pop(), a, b) for _ in range(n)]
            short, spare[a] = short - n, spare[a] - n
    return out


def change_passive(x: dict, what: str) -> None:
    name = what[1:].strip()
    if what.startswith("+"):
        x["passives"].append(name)
        return
    nodes = make_build.tree_data()["nodes"]
    called = lambda p: {str(p).lower()} | ({str(n.get("name", "")).lower() for n in (nodes[p], tree_path.view(nodes[p]))} if p in nodes else set())  # noqa: E731  a class can see it by another name
    kept = [p for p in x["passives"] if name.lower() not in called(p)]
    if not what.startswith("-") or len(kept) == len(x["passives"]):
        raise BadChange(f"{name!r} isn't taken" if what.startswith("-") else "a passive change starts with + or -")
    out = [p for p in x["passives"] if p not in kept]
    gone, names = {str(p) for p in out}, {n for p in out for n in called(p)}
    x["skills"] = [g for g in x.get("skills", []) if str(g.get("from", "")).lower() not in names]   # a skill the passive grants goes with it
    x["passives"] = kept
    x["attributes"] = {k: [i for i in v if str(i) not in gone] if isinstance(v, list) else v for k, v in x["attributes"].items()}


def still_there(before: dict, plan: dict) -> list[str]:
    """Passives a variant takes out that are taken all the same, because others hang on them."""
    nodes, x = make_build.tree_data()["nodes"], plan["loadouts"][0]
    asked = {p for p in before["loadouts"][0]["passives"] if isinstance(p, int)} - set(x["passives"])
    if not asked:
        return []
    taken = set(make_build.joined({**x, "attributes": {}}, plan["class"], plan["ascendancy"], [])[0])
    out = []
    main, start, asc, asc_start = make_build.graphs(nodes, plan["class"], plan["ascendancy"])
    for i in sorted(asked & taken):
        graph, at = (main, start) if i in main else (asc, asc_start)
        whole, left = (tree_path.connected(graph, at, t | {at}) for t in (taken, taken - {i}))     # a campaign reward joins nothing, so it hangs on nothing
        lost = sorted(whole - left - {i}, key=lambda j: not nodes[j].get("isNotable") and not nodes[j].get("isKeystone"))
        hangs = ", ".join(f"{nodes[j]['name']} ({j})" for j in lost[:3])
        why = f"{hangs}{f' and {len(lost) - 3} more' if len(lost) > 3 else ''} hang{'s' * (len(lost) == 1)} on it: take {'it' if len(lost) == 1 else 'those'} out too" if lost else "it is on the shortest way to the rest"
        out.append(f"{nodes[i]['name']} ({i}) is NOT taken out: {why}")
    return out


def change_custom(x: dict, what: str) -> None:
    """A typed modifier line in, or the typed lines with these words out."""
    if what.startswith("+"):
        x["custom"][f"{TRIED} {len(x['custom']) + 1}"] = what[1:].strip()
        return
    words = what[1:].strip().lower()
    typed = {**x["custom"], **({"": x["config"]["customMods"]} if x["config"].get("customMods") else {})}
    left = {why: "\n".join(y for y in text.split("\n") if words not in y.lower()) for why, text in typed.items()}
    if not what.startswith("-") or left == typed:
        raise BadChange(f"no typed line contains {words!r}; there are {'; '.join(y for t in typed.values() for y in t.split(chr(10))) or 'none'}" if what.startswith("-") else "a typed line looks like custom: +20% increased Damage, or custom: -TEXT")
    if "" in left:
        x["config"]["customMods"] = left.pop("")
    x["custom"] = {why: text for why, text in left.items() if text.strip()}


def buff_lines(name: str, stacks: int = 1) -> list[str]:
    """What a buff of the game's own glossary gives at this many stacks, as modifier lines."""
    row = db.game().execute("select term, text from keyword where term = ? collate nocase", (name,)).fetchone()
    if not row:
        raise BadChange(f"the game's glossary has no {name!r} (python tools/ask.py searches it)")
    term, text = row
    known = re.search(r'var = "(\w+)", type = "(\w+)", label = "[^"]*\b' + re.escape(term) + r"\b", (obtainable.POB / "Modules" / "ConfigOptions.lua").read_text(encoding="utf-8"))
    if known:
        raise BadChange(f"PoB counts {term} itself: config: {known[1]} = {'true' if known[2] == 'check' else stacks}")
    if (top := re.search(r"(?:up to|maximum(?: of)?|have) (?:a maximum of )?(\d+)(?= times| stacks|\b)", text, re.I)) and stacks > int(top[1]):
        raise BadChange(f"{term} stacks to {top[1]}")
    m = re.search(r"grants?:\n(.+)", text, re.S)
    if m:
        parts = m[1].split("\n")
    else:
        m = re.search(r"\bgrants? (.+?)(?: per stack)?(?:\.(?:\s|$)|$|,? (?:and|which) (?:causes|makes|lasts))", text, re.S)
        parts = re.split(r",? and (?=\+?\d|Gain)|, (?=\+?\d|Gain)", m[1]) if m else []
    parts = [p.strip() for p in parts if re.search(r"\d", p)]
    if not parts:
        raise BadChange(f"what {term} gives isn't in lines a tool can read: {text}  Type it: custom: +LINE")
    return [re.sub(r"\d+(?:\.\d+)?", lambda n: f"{float(n[0]) * stacks:g}", p, count=1) for p in parts]


def change_buff(x: dict, what: str) -> str:
    m = re.fullmatch(r"(.+?)(?: x(\d+))?", what)
    lines = buff_lines(m[1], int(m[2] or 1))
    x["custom"][f"{TRIED} {len(x['custom']) + 1}: {what}"] = "\n".join(lines)
    return f"{what} counted as {'; '.join(lines)}"


def change_config(x: dict, what: str) -> None:
    name, eq, value = (t.strip() for t in what.partition("="))
    if not eq:
        raise BadChange("a setting looks like conditionEnemyShocked = true")
    if name == "conditionSurrounded" and value.lower() == "false":
        raise BadChange("PoB switches Surrounded on by itself when one enemy is enough (Constricting Command, Overwhelming Presence), so this does nothing: try config: enemyDistance = 90")
    x["config"][name] = {"true": True, "false": False}.get(value.lower(), float(value) if re.fullmatch(r"-?[\d.]+", value) else value)


KINDS = {"gem": change_gem, "skill": change_skill, "socket": change_socket, "also": change_also, "form": change_form, "times": change_times, "level": change_level, "item": change_item, "base": change_base, "rune": change_rune,
         "passive": change_passive, "attributes": change_attributes, "config": change_config, "custom": change_custom, "buff": change_buff}
WITH_POB = ("item", "base", "rune")


def variant(plan: dict, text: str, pob: Pob) -> dict:
    """The one-loadout plan with this variant's changes made. Its "said" holds what came along with them."""
    before, plan = plan, copy.deepcopy(plan)
    x, said = plan["loadouts"][0], []
    for part in re.split(rf";\s+(?=(?:{'|'.join(KINDS)}):)", text):
        kind, _, what = (t.strip() for t in part.strip().rstrip(";").partition(":"))
        if kind not in KINDS or not what:
            raise BadChange(f"{part!r}: start with {', '.join(k + ':' for k in KINDS)}")
        said.append(KINDS[kind](x, what, pob) if kind in WITH_POB else KINDS[kind](x, what))
        plan["mend"] = plan.get("mend") or kind in ("base", "attributes")
    plan["said"] = [t for t in said if t] + still_there(before, plan)
    return plan


def tried(pob: Pob, plan: dict, text: str, folder: str) -> tuple[dict, dict]:
    """(the plan with this variant's changes, PoB's numbers for it). Attributes are mended when the variant asks for that."""
    before, plan = plan, variant(plan, text, pob)
    x = plan["loadouts"][0]
    m = measure(pob, plan, folder)
    if plan["mend"] and (turns := to_turn({k: v for k, v in x["attributes"].items() if isinstance(v, list)}, m)):
        for i, a, b in turns:
            x["attributes"][a].remove(i)
            x["attributes"].setdefault(b, []).append(i)
        m = measure(pob, plan, folder)
        plan["said"].append(turned(turns))
    if plan.get("pay") and m["points"] > plan["spent"][0]:
        m = paid(pob, plan, m, folder)
    here = {n for g in before["loadouts"][0]["skills"] for n in skills_in(g)}
    if new := {n for g in x["skills"] for n in skills_in(g)} - here:
        plan["said"] += [alone(row) for row in pob.costs() if row["name"].lower() in new]
    return plan, m


UNSEEN = re.compile(r"Area of Effect|(?:Stun|Ailment|Freeze) Threshold|Explode|Pierce|Chain|Projectile Speed|Cooldown Recovery", re.I)     # worth something in a map, and nothing in damage on one enemy


def paid(pob: Pob, plan: dict, m: dict, folder: str) -> dict:
    """Give back what this build's worst branches are, whole and with their way, until the new passives cost no point. Changes the plan; the numbers after it."""
    import small_passives
    info, x, (most, had), nodes = pob.loadout(plan["loadouts"][0]["name"]), plan["loadouts"][0], plan["spent"], tree_path.load_tree()
    on = small_passives.OnBuild(pob, nodes, info["context"]["class"], {n["id"] for n in pob.view()["nodes"] if not n.get("granted")}, plan["pay"])
    ends = {i for i in on.tree if tree_path.kind(nodes[i]) in tree_path.WHOLE}
    over, tree, out, lost = m["points"] - most, set(on.tree), [], []
    while over > 0:
        branches = [b for b in small_passives.weakest(on.scores, on.graph, on.start, tree, ends & tree, [])[0] if b[1] <= had]
        if not branches:
            raise BadChange(f"{over} points too many, and no branch without the new passives is left to give back")
        gone = branches[0][1]
        tree, over = tree - gone, over - len(gone)
        out.append(f"{on.big(gone)} ({len(gone)})")
        for i in gone:
            stats = tree_path.view(nodes[i]).get("stats") or []
            lost += [s for s in (stats.values() if isinstance(stats, dict) else stats) if UNSEEN.search(s)]
            names = {str(i)} | (set() if tree_path.kind(nodes[i]) == "small" else {str(n.get("name", "")).lower() for n in (nodes[i], tree_path.view(nodes[i]))})
            x["passives"] = [p for p in x["passives"] if str(p).lower() not in names]
            x.get("jewels", {}).pop(str(i), None)      # a jewel goes with its socket
            x["attributes"] = {k: [j for j in v if j != i] if isinstance(v, list) else v for k, v in x["attributes"].items()}
    plan["said"] = []     # what PoB leaves out of the larger tree is said again where it still holds
    m = measure(pob, plan, folder)
    plan["said"].append(f"Paid with the branches that give a point least: {', '.join(out)}" + (f". {most - m['points']} points are left over" if m["points"] < most else ""))
    if lost:
        plan["said"].append(f"They also gave what '{plan['pay']}' doesn't count: {', '.join(dict.fromkeys(lost))}")
    return m


def alone(row: dict) -> str:
    """What one skill does by itself, from Pob.costs(). Its damage isn't in Full DPS unless the variant counts it."""
    d = row["detail"]
    said = [f"{d['hit']:,.0f} a hit on average" if d.get("hit") else "no hit", f"{d['dot']:,.0f} damage over time a second" if d.get("dot") else "",
            f"{d['radius']:.1f} m radius" if d.get("radius") else "", f"{row['projectiles']:g} projectiles" if row["projectiles"] > 1 else "",
            f"{row['speed']:.2f} uses a second" if row["speed"] else "", f"{row['cooldown']:.1f} s cooldown" if row["cooldown"] else "",
            f"{row['mana']:,.0f} Mana a use, {row['mana_ps']:,.0f} a second" if row["mana"] else f"{row['mana_ps']:,.0f} Mana a second" if row["mana_ps"] else ""]
    return f"{row['name']} by itself: {', '.join(t for t in said if t)}"


def turned(turns: list[tuple[int, str, str]]) -> str:
    """The attribute passives of to_turn() in words."""
    names = {"str": "Strength", "dex": "Dexterity", "int": "Intelligence"}
    count = Counter((a, b) for _, a, b in turns)
    return "; ".join(f"{n} attribute passive{'s' * (n > 1)} from {names[a]} to {names[b]}" for (a, b), n in count.items())


def cannot_be_had(file: str) -> set[str]:
    """What of this build no player can get: removed gems and items, impossible modifiers, too many sockets."""
    return ({f"{thing} ({why})" for level, _, thing, why in obtainable.check_xml(file) if level == "FAIL"}
            | {f"{thing} ({why})" for level, thing, why in affix_check.check_xml(file) if level == "FAIL"})


def measure(pob: Pob, plan: dict, folder: str) -> dict:
    """PoB's numbers for a one-loadout plan, with the points it spends."""
    with tempfile.NamedTemporaryFile("w", suffix=".xml", dir=folder, delete=False, encoding="utf-8") as f:
        f.write(make_build.compose(plan, pob, []))
    pob.load(f.name)
    if hasattr(pob.rule, "renew"):   # --average sim: a second more, and the fight is this build's own
        pob.rule.renew(pob, Path(f.name), plan["loadouts"][0]["name"])
    m = pob.loadout(plan["loadouts"][0]["name"])["base"]
    lost = make_build.missing(pob, plan["loadouts"][0])
    if "lost" not in plan:   # the build as it is: what PoB doesn't take there is no fault of a variant
        plan["lost"] = lost
    elif lost := [t for t in lost if t not in plan["lost"]]:
        raise BadChange("; ".join(lost))
    unread = {(u["kind"], u["line"]): u for u in pob.unread()}
    new = [u for key, u in unread.items() if key not in plan.setdefault("unread", set(unread))]     # what the build itself has is no news
    if typed := [u["line"] for u in new if u["kind"] == "custom modifier"]:
        plan.setdefault("said", []).append(f"PoB doesn't use the typed line {'; '.join(map(repr, typed))}")
    if other := [f"{u['line']!r} ({u['where']})" for u in new if u["kind"] != "custom modifier"]:
        plan.setdefault("said", []).append(f"PoB leaves out, so the numbers say nothing of it: {'; '.join(other)}")
    view = pob.view()
    points = view["points"]
    if plan.get("pay") and "spent" not in plan:
        plan["spent"] = points["used"], {n["id"] for n in view["nodes"] if not n.get("granted")}     # of the build as it is, which comes first
    if points["ascendancy"] > plan.setdefault("ascended", max(points["ascendancy"], make_build.ASCENDANCY_POINTS)):
        raise BadChange(f"that takes {points['ascendancy']} ascendancy points, and a character has {make_build.ASCENDANCY_POINTS}: take another one out in the same change")
    return {**m, "points": points["used"], "gone": cannot_be_had(f.name)}


def shortfall(text: str) -> tuple[str, float]:
    """(what is short, by how much) of a line from gear_search.lacks(): "5 str of 80", "fire resistance 60%", "mana -19 a second"."""
    numbers = [float(n.replace(",", "")) for n in re.findall(r"-?\d[\d,]*(?:\.\d+)?", text)]
    return re.sub(r"\W*-?\d[\d,.]*%?\W*", " ", text).strip(), (numbers[1] if len(numbers) > 1 else 0) - numbers[0] if numbers else 0


def worse(short: list[str], had: list[str]) -> list[str]:
    """What a build falls short of now and didn't before, or falls clearly shorter of."""
    old, out = dict(map(shortfall, had)), []
    for text in short:
        what, by = shortfall(text)
        if what not in old:
            out.append(text)
        elif by - old[what] > max(3, 0.1 * abs(old[what])):
            out.append(f"{text} (it was {next(t for t in had if shortfall(t)[0] == what)})")
    return out


def set_item_base(build: Path, slot: str, base: str, out: Path, loadouts: list[str] | None = None) -> list[str]:
    """Another base under the item in this slot in every named loadout (None: each that wears one there), with its modifiers, and attribute
    passives turned where the new base asks for more. Writes the whole build to out and returns a line for each loadout."""
    return change_everywhere(build, f"base: {slot} = {base}", out, loadouts)


def named(plan: dict) -> dict:
    """The plan with a title for a loadout that has none, which PoB can't be asked for."""
    for n, x in enumerate(plan["loadouts"], 1):
        x["name"] = x["name"] or f"Loadout {n} (lvl {plan.get('level', 1)})"
    return plan


def one_loadout(build: Path, loadout: str | None) -> dict:
    """The plan of one loadout; without a name, of the only one there is."""
    plan = make_build.plan_of(build)
    found = [x for x in plan["loadouts"] if x["name"] == loadout] if loadout is not None else plan["loadouts"]
    if len(found) != 1:
        raise make_build.BadPlan(f"{build.name} has {'no loadout ' + repr(loadout) if loadout is not None else 'several loadouts, so name one with --loadout'}: "
                                 + ", ".join(repr(x["name"]) for x in plan["loadouts"]))
    return named({**plan, "loadouts": found})


def change_everywhere(build: Path, text: str, out: Path, loadouts: list[str] | None = None) -> list[str]:
    """One variant made in several loadouts of a build, the whole build written to out. A loadout it can't be made in stays as it is, and its line says so."""
    if out.exists():
        raise BadChange(f"{out} exists already: this never writes over a build")
    plan, told, done = named(make_build.plan_of(build)), [], 0
    if odd := set(loadouts or ()) - {x["name"] for x in plan["loadouts"]}:
        raise BadChange(f"{build.name} has no loadout {', '.join(map(repr, sorted(odd)))}; it has {', '.join(repr(x['name']) for x in plan['loadouts'])}")
    with tempfile.TemporaryDirectory() as tmp, Pob() as pob:
        for i, x in enumerate(plan["loadouts"]):
            if loadouts and x["name"] not in loadouts:
                continue
            alone = {**plan, "loadouts": [x]}
            try:
                base = measure(pob, alone, tmp)
                changed, m = tried(pob, alone, text, tmp)
            except CANT as e:
                told.append(f"{x['name']}: left as it is: {e}")
                continue
            plan["loadouts"][i], done = changed["loadouts"][0], done + 1
            told.append(f"{x['name']}: " + "\n   ".join(outcome(changed, m, base, needs(base))))
    if not done:
        raise BadChange("\n".join([*told, "nothing written: it can't be made in any loadout"]))
    make_build.make({k: v for k, v in plan.items() if k not in OWN}, out)
    return [*told, f"Wrote {out}"]


CANT = (BadChange, make_build.BadPlan, PobError, ValueError, KeyError)


def needs(base: dict) -> dict:
    return {"rarity": 100, "chaos": 50, "recovery": max(0.0, gear_search.RECOVERY * gear_search.recovery(base))}


def value(f: Formula, m: dict) -> float | None:
    """A formula's value here; None where the skill it names isn't in this variant."""
    try:
        return f.of(m)
    except NoSkill:
        return None


def shown(show: list[Formula], m: dict, base: dict | None = None) -> str:
    """The numbers asked for, each beside what it is now."""
    said = []
    for f in show:
        x, was = value(f, m), value(f, base) if base else None
        said.append(f"{f.text} " + ("not here" if x is None else f"{x:,.4g}" + (f" ({x - was:+,.3g})" if was is not None else "")))
    return ", ".join(said)


def outcome(plan: dict, m: dict, base: dict, need: dict, show: list[Formula] = ()) -> list[str]:
    """What a variant comes to beside the build as it is, one line for each thing to say."""
    new = worse(gear_search.lacks(m, need), gear_search.lacks(base, need))
    gone = sorted(m["gone"] - base["gone"])
    return [f"{100 * (m['dps'] / base['dps'] - 1) if base['dps'] else 0:+.1f}% damage ({m['dps']:,.0f}), {100 * (m['ehp'] / base['ehp'] - 1):+.1f}% effective life, "
            f"{100 * (m['move'] - base['move']):+.0f}% movement speed, {m['points'] - base['points']:+d} points" + (f"; NOW SHORT OF {', '.join(new)}" if new else ""),
            *([shown(show, m, base)] if show else []), *plan["said"], *([f"NOBODY CAN GET THIS: {'; '.join(gone)}"] if gone else [])]


def safely(pob: Pob, plan: dict, text: str | None, tmp: str):
    """(the plan with this variant, its numbers), or (None, why it can't be)."""
    try:
        return tried(pob, plan, text, tmp) if text else (plan, measure(pob, plan, tmp))
    except CANT as e:
        return None, str(e)


def piled(variants: list[str], rows: list[tuple], base: dict, again, worth=lambda m: m["dps"]) -> list[tuple[str, dict, dict]]:
    """The variants that add damage (or worth) on top of each other: (text, plan with it and those before, its numbers). again(plan, texts) tries texts on a plan."""
    need, now, out, left = needs(base), base, [], list(variants)
    while rows:
        fits = [(worth(m), i) for i, (_, m) in enumerate(rows) if isinstance(m, dict) and worth(m) > worth(now) + abs(worth(now)) * 0.0005
                and not worse(gear_search.lacks(m, need), gear_search.lacks(now, need)) and not m["gone"] - now["gone"]]
        if not fits:
            break
        i = max(fits)[1]
        plan, now = rows[i]
        out.append((left.pop(i), plan, now))
        rows = again(plan, left) if left else []
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("variants", nargs="+")
    ap.add_argument("--loadout", action="append", help="can be left out when the file has only one; with --apply it may repeat, and left out it means all")
    ap.add_argument("--best", type=Path, metavar="FILE")
    fight_average.option(ap)
    ap.add_argument("--pay", action="store_true", help="a variant that takes passives gives back the branches that do least for --goal, until it costs no more points than the build has")
    ap.add_argument("--keep", nargs=2, metavar=("N", "FILE"))
    ap.add_argument("--pile", type=Path, metavar="FILE", help="put every variant that adds damage on top of the others, the best first, and write that")
    ap.add_argument("--apply", type=Path, metavar="FILE", help="make the one variant in every loadout named and write the whole build")
    ap.add_argument("--show", action="append", default=[], metavar="NUMBERS", help='more numbers beside each variant: "life, mana, [Sunder].radius"')
    ap.add_argument("--goal", metavar="FORMULA", help="what --best and --pile go by, instead of Full DPS")
    a = ap.parse_args()
    try:
        goal = Formula(a.goal) if a.goal else None
        show = [Formula(x) for text in a.show for x in re.split(r",(?![^(]*\))", text)] + ([goal] if goal else [])
    except BadFormula as e:
        ap.error(str(e))
    worth = (lambda m: value(goal, m) or 0.0) if goal else (lambda m: m["dps"])
    if a.apply:
        if len(a.variants) != 1 or a.best or a.keep or a.pile or any(x.startswith("--average") for x in sys.argv):
            ap.error("--apply takes one variant, without --best, --keep, --pile or --average")
        try:
            print("\n".join(change_everywhere(a.build, a.variants[0], a.apply, a.loadout)))
        except (*CANT, OSError) as e:
            print(e, file=sys.stderr)
            return 1
        return 0
    if not all(v.strip() for v in a.variants):
        ap.error("a variant is empty text: the build as it is stands in the first line anyway, so leave it out")
    if len(a.loadout or ()) > 1:
        ap.error("variants are compared on one loadout; several go with --apply")
    a.loadout = a.loadout[0] if a.loadout else None
    if a.average:
        return fight_average.again(main, a)
    if sum(map(bool, (a.best, a.keep, a.pile))) > 1:
        ap.error("one of --best, --keep and --pile")
    target = a.best or a.pile or (Path(a.keep[1]) if a.keep else None)
    if target and target.exists():
        print(f"NOTHING TRIED OR WRITTEN: {target} exists already, and this never writes over a build", file=sys.stderr)
        return 2
    try:
        plan = {**one_loadout(a.build, a.loadout), **({"pay": a.goal or "dps"} if a.pay else {})}
    except (make_build.BadPlan, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    crew = skill_test.Crew()
    with tempfile.TemporaryDirectory() as tmp:
        asked = sorted({x for f in show for x in f.skills})

        def one(pob: Pob, text: str | None):
            pob.watch(asked)
            return safely(pob, plan, text, tmp)
        try:
            _, base = one(crew.pobs[0], None)
            said = shown(show, base) if isinstance(base, dict) else ""   # before the variants: a name it doesn't know stops here
            rows = crew.each(one, a.variants) if isinstance(base, dict) else []
            top = piled(a.variants, rows, base, lambda on, texts: crew.each(lambda pob, text: safely(pob, on, text, tmp), texts), worth) if a.pile and rows else None
        except BadFormula as e:
            print(e, file=sys.stderr)
            return 1
        finally:
            crew.close()
    if isinstance(base, str):
        print(f"the build itself can't be made again as a plan: {base}", file=sys.stderr)
        return 1
    need = needs(base)
    had = gear_search.lacks(base, need)
    print(f"as it is: {base['dps']:,.0f} Full DPS, {base['ehp']:,.0f} effective life, {base['points']} points" + (f"; short of {', '.join(had)}" if had else ""))
    if show:
        print(f"   {said}")
    if plan["lost"]:
        print(f"   PoB doesn't take all of the file: {'; '.join(plan['lost'])}")
    good = []
    for n, (text, (changed, m)) in enumerate(zip(a.variants, rows), 1):
        if isinstance(m, str):
            print(f"{n}. {text}\n   can't: {m}")
            continue
        if not worse(gear_search.lacks(m, need), had) and not m["gone"] - base["gone"]:
            good.append((worth(m), n))
        print("\n   ".join([f"{n}. {text}", *outcome(changed, m, base, need, show)]))
    if a.pile:
        if not top:
            print("nothing written: no variant adds to it without falling short", file=sys.stderr)
            return 1
        sofar = base
        for text, changed, m in top:
            print("\n   ".join([f"on the pile: {text}", *outcome(changed, m, sofar, need, show)]))
            sofar = m
        rows = [(top[-1][1], sofar)]
        a.keep = (1, target)
    if target:
        n = int(a.keep[0]) if a.keep else max(good, default=(0, 0))[1]
        if not 1 <= n <= len(rows) or rows[n - 1][0] is None:
            print("nothing written: no such variant, or none that keeps what the build needs", file=sys.stderr)
            return 1
        try:
            make_build.make(rows[n - 1][0], target)
        except make_build.BadPlan as e:
            print(f"nothing written: {e}", file=sys.stderr)
            return 1
        print(f"Wrote {'the ' + str(len(top)) + ' piled variants' if a.pile else 'variant ' + str(n)} to {target}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
