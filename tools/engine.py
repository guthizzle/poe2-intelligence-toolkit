#!/usr/bin/env python3
"""The engine of a build before anything is searched: what one use of a skill makes a lot of, what pays out each time, and the one stat to push to extremes, class by class.

  python tools/engine.py "<skill>"                       the best few concepts over all classes, with every piece's game text
  python tools/engine.py "<skill>" --class Titan         that class only
  python tools/engine.py "<skill>" --stat "armour"       one stat in full, every line

A concept is one stat with four sides: what raises it, what gives a share of it back each time the skill does its thing, what turns it into damage, and what turns it
into defence. Pieces tried one at a time on a draft lose, because the stat is small there. So push the whole side at once, then measure: that is the point of this tool.

It counts what one use makes (explosions, hits, projectiles) from the skill's own numbers, follows one piece in between (a hit drops something, picking it up gives
something back) and reads every gem, unique, passive, modifier, base and rune of 1.0. "Back a use" is that count times the chance times the share, before anything that lowers
recovery. The order is a lead: lines are sorted by their words, so read them. It is no proof that pieces work together. Then build the best two or three briefly and compare.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import event_pairs  # noqa: E402
import gem_fit  # noqa: E402
import mechanic  # noqa: E402
import obtainable  # noqa: E402
import skill_brief  # noqa: E402
import support_check  # noqa: E402
import toolkit  # noqa: E402
import tree_path  # noqa: E402

BASES = Path(__file__).resolve().parent.parent / "data" / "item-bases" / "bases.jsonl"
# The stats one can push, as the game writes them, with how many times over a good set raises it from a plain one (our estimate, only to order the list).
STATS = {"maximum mana": r"maximum mana|\bmana\b", "maximum life": r"maximum life", "maximum energy shield": r"(maximum |item )?energy shield", "armour": r"(item )?armour(?! break)", "evasion": r"evasion( rating)?",
         "runic ward": r"(maximum )?runic ward", "strength": r"strength", "dexterity": r"dexterity", "intelligence": r"intelligence", "Spirit": r"(unreserved )?spirit", "Rage": r"(maximum |current )?rage",
         "Frenzy Charges": r"frenzy charges?", "Power Charges": r"power charges?", "Endurance Charges": r"endurance charges?", "movement speed": r"movement speed", "accuracy": r"accuracy( rating)?",
         "block chance": r"(chance to block|block chance)", "item rarity": r"rarity of items( found)?", "life cost": r"life cost", "mana spent": r"mana (spent|cost)"}
POOLS = ("maximum mana", "maximum life", "maximum energy shield", "runic ward")
N = r"[\d(][\d.,()+\u2013\u2014-]*"
LITTLE = .05            # less than this back a use is no engine
RAGE = 60               # a Rage build's usual maximum: "1% per maximum Rage" is 60% (our estimate)
CHARGES = 3             # a charge's usual maximum, so that one charge is a third of the stat
KINDS = {"bow": "Bows", "crossbow": "Crossbows", "spear": "Spears", "quarterstave": "Quarterstaves", "stave": "Staves", "staff": "Staves", "wand": "Wands", "sceptre": "Sceptres", "mace": "Maces", "sword": "Swords",
         "axe": "Axes", "dagger": "Daggers", "claw": "Claws", "flail": "Flails", "talisman": "Talismans"}
SHARES = {"passives": 5, "uniques": 5, "skills": 2, "supports": 2, "bases": 3, "runes": 4, "modifiers": 4}      # lines of each kind where one list would hide the others
NOT_YOU = re.compile(r"\b(allies|minions?|companions?|totems?|monsters?|enemies) (in your presence )?(regenerate|recover|gain|have|deal)|^1\.0 change|^Only some copies", re.I)
LOW = re.compile(r"(?<!that are )(?<!enemies )(?<!targets )\b(while|if|when)?\b ?(you are |you're )?on low life\b", re.I)
SHOWN = 5


def number(line: str) -> float:
    """The best value of the first number in a line: "(85—115)%" is 115."""
    m = re.search(r"\(([\d.]+)[\u2013\u2014-]([\d.]+)\)|(\d[\d.]*)[\u2013\u2014-](\d[\d.]*)%|(\d[\d.]*)", line)
    return max(float(x) for x in m.groups() if x) if m else 0.0


@lru_cache(None)
def profile(skill: str) -> dict:
    """What a skill is, and how many of each event one use makes: {"name", "tags", "weapons", "makes": {event: (count, why)}}."""
    row = obtainable.gem_index()[skill.lower()]
    tags = frozenset(t.strip() for t in f"{row['tags']},{row['gem_type']}".split(","))
    parts, name = {}, ""
    for line in skill_brief.said(row):
        if line.startswith("*At 20%"):
            break
        if line.startswith("*"):
            name = line.strip("*")
        elif not re.search("damage over time", name, re.I):
            parts.setdefault(name, []).append(line.strip("- "))
    made = {}
    for part, lines in parts.items():
        text = "\n".join(lines)
        several = [number(m[0]) for m in re.finditer(r"(?:fires|strikes|hits) (?:an? |up to )?\+?\d+ (?:additional )?(?:projectiles|times|targets|bolts|arrows|enem)|\+\d+ (?:projectiles|strikes)", text, re.I)]
        additional = re.search(r"additional|\+\d+ projectiles", text, re.I) and "Mini" not in part
        made[part] = max(several, default=0) + (1 if additional and several and not re.search(r"cannot be modified", text) else 0) or 1
    whole = "\n".join(x for p in parts.values() for x in p) + "\n" + skill_brief.gem_text(row["file"])[:1500]
    total = sum(n for p, n in made.items() if p or len(made) == 1) or 1
    why = " + ".join(f"{n:g}{f' ({p})' if p else ''}" for p, n in made.items() if p or len(made) == 1)
    makes = {"hit": (total, why)}
    if re.search(r"explo|detonat", whole, re.I):
        makes["explosion"] = total, why
    makes["critical hit"] = total, f"{why}, times your critical chance"
    makes["kill"] = 1, "packs only: none on a lone boss"
    makes["mana spent"] = 1, "its cost"
    for event, word in (("slam", "Slam"), ("melee hit or strike", "Melee"), ("spell cast", "Spell"), ("warcry used", "Warcry")):
        if word in tags:
            makes[event] = total if event.startswith("melee") else 1, why
    if "Shapeshift" in tags:
        makes["shapeshift"] = 1, "when a skill of the other form comes between: a second button"
    if {"Fire", "Cold", "Lightning"} & tags:
        makes["ignite, shock or freeze put on"] = 1, "how often on a boss: ailments.py"
    for event, words in (("charge or infusion spent", r"consum\w* [^.\n]{0,40}(charge|infusion)"), ("heavy stun or pin", r"stun build|\bpin"), ("bleeding or poison put on", r"inflict\w* [^.\n]{0,20}(bleed|poison|corrupted blood)"),
                         ("remnant or orb collected", r"(leav|creat|spawn)\w* [^.\n]{0,40}(remnant|orb)")):
        if re.search(words, whole, re.I):
            makes[event] = 1, "its own text"
    if re.search(r"consum\w* (all|your) [^.\n]{0,20}charges|per (power|frenzy|endurance) charge consumed", whole, re.I):
        makes["charge or infusion spent"] = CHARGES, "every charge you hold, 3 at the usual maximum"
    return {"name": row["name"], "tags": tags, "weapons": row["weapons"] or "", "text": whole, "makes": makes, "wait": number(row["cooldown"] or "0"), "supports": frozenset(x.lower() for x in support_check.fits(row["name"]))}


OF = re.compile(r"\b(?!(?:Supported|Your|Channelling|Persistent|Meta|Triggered|All|Those|These|Passive|Jewel|Melee|Weapon|Other)\b)([A-Z][a-z]+) (?:Skills|Attacks|Spells)\b")


def fits(line: str, me: dict) -> bool:
    """Whether a line is for this kind of skill. "Grenades or Traps" is for either."""
    if any(w not in me["tags"] and w not in gem_fit.TAG_WORDS and w not in ("Non", "Attack", "Spell") for w in OF.findall(line)):
        return False
    for other in gem_fit.TAG_WORDS.keys() - me["tags"]:
        word = gem_fit.TAG_WORDS[other]
        line = re.sub(rf"\b(?:{word})(,| or| and) (?=[A-Z])|(,| or| and) (?:{word})\b", " ", line)
    return gem_fit.fits_line(line, me["tags"], me["weapons"]) is not None


def worn(source: str, name: str, me: dict) -> bool:
    """Whether what the line is on can be held with this skill: a spear's unique is no use to a crossbow skill."""
    held = {"uniques": lambda: unique_kinds().get(name, ""), "runes": lambda: name.rpartition(" in ")[2], "modifiers": lambda: name.rpartition(" on ")[2], "bases": lambda: base_kinds().get(name, "")}.get(source, lambda: "")()
    if not me["weapons"] or not held or re.search(r"martial weapon", held, re.I):
        return True
    kinds = [k for k in KINDS if re.search(rf"\b{k}s?\b", held.replace("-", " "), re.I)]
    return not kinds or any(KINDS[k].rstrip("s").lower() in me["weapons"].lower() for k in kinds) or bool(re.search(r"ring|amulet|belt|helm|glove|boot|body|armour|jewel", held, re.I))


@lru_cache(None)
def unique_kinds() -> dict[str, str]:
    return {name: m[1] for name, text in skill_brief.everything()["uniques"] if (m := re.search(r"\(([^)]*)\), Level|\(([^)]*)\)", text.split("\n")[0]))}


@lru_cache(None)
def base_kinds() -> dict[str, str]:
    return {b["name"]: b["class_name"] for b in db.rows(BASES)}


@lru_cache(None)
def classes() -> tuple[str, ...]:
    return tuple(sorted({n["ascendancyName"] for n in tree_path.load_tree().values() if isinstance(n, dict) and n.get("ascendancyName")}))


def of_class(name: str) -> str:
    """The ascendancy a passive belongs to, '' for the main tree and everything else."""
    m = re.search(r"\((?:notable|small|keystone|[\w ]+), ([^)]+)\)", name)
    return m[1] if m and m[1] in classes() else ""


@lru_cache(None)
def bonded() -> dict[str, str]:
    """Ascendancy -> its passive that turns Bonded modifiers on."""
    return {of_class(n): n for n, line in mechanic.lines()["passives"] if re.search(r"benefits? of bonded", line, re.I) and of_class(n)}


def about_of(row: dict) -> str:
    m = re.search(r"^> (.*)$", skill_brief.gem_text(row["file"]), re.M)
    return m[1] if m else ""


@lru_cache(None)
def rows(skill: str, only: frozenset | None = None) -> tuple[tuple[str, str, str, str, str], ...]:
    """(source, name, line, the class it asks for or '', "pressed" for another skill one has to press) of everything this skill's build could use.
    only: the lines to look at, for a tool that goes through every skill and knows which lines it is after."""
    me, out, seen, gems = profile(skill), [], set(), obtainable.gem_index()
    stays = {name: row for name, row in ((n, gems.get(n.lower())) for n, _ in mechanic.lines()["skills"]) if row and row["spirit_max"] and ("Minion" in me["tags"] or "Minion" not in f"{row['tags']},{row['gem_type']}")}
    last = [(name, x.strip("- ")) for name, row in stays.items() for x in [about_of(row), *skill_brief.said(row)]]     # a buff that stays up counts at its last level
    for source, lines in mechanic.lines().items():
        for name, line in dict.fromkeys(lines + last if source == "skills" else lines):
            if only is not None and line not in only and not (source == "skills" and name in stays):
                continue
            if source == "skills" and name in stays and (name, line) not in last or source == "skills" and re.search("Minion", str((gems.get(name.lower()) or {}).get("gem_type"))) and "Minion" not in me["tags"]:
                continue
            line = re.sub(r"\bCannot support [^.]*\.?", "", line, flags=re.I).strip()
            plain = source, re.sub(r"\(\d.*?\)|[\d.]+", "#", line), name if source != "modifiers" else ""
            if not line or line.startswith(("#", "*")) or plain in seen or NOT_YOU.search(line) or re.search(r"waystone|tablet|\barea prefix|area suffix|expedition", name):
                continue
            other = source == "skills" and name != me["name"] and name not in stays
            if source == "supports" and name.lower() not in me["supports"] and not re.search(r"Remnants? .*|Persistent", name + line) or not worn(source, name, me) or not fits(line, me):
                continue
            seen.add(plain)
            needs = of_class(name) if source == "passives" else ""
            for part in re.split(r" / (?=[A-Z+(\d])", line.removeprefix("Bonded: ")) if source in ("runes", "modifiers") else [line]:
                for who in (bonded() or {"nobody": ""}) if line.startswith("Bonded: ") else [needs]:
                    out.append((source, name, part, who, "pressed" if other else ""))
    return tuple(out)


def chance(line: str) -> float:
    m = re.search(r"(\d[\d.]*)% (?:surpassing )?chance", line, re.I)
    return min(float(m[1]) / 100, 3) if m else .25 if re.search(r"\bha(s|ve) a chance\b", line, re.I) else 1.0      # a chance nobody numbers: a quarter, our guess


def reacts(line: str) -> list[str]:
    return [e for e, (_, back) in compiled().items() if back.search(line)]


@lru_cache(None)
def compiled() -> dict[str, tuple[re.Pattern, re.Pattern]]:
    return {e: tuple(re.compile(p, re.I) for p in both) for e, both in event_pairs.EVENTS.items()}


@lru_cache(None)
def chains(skill: str, only: frozenset | None = None) -> dict[str, tuple[float, str, str, str]]:
    """Event the skill doesn't make itself -> (how many a use, through which piece, its line, its class): the best piece in between."""
    me, out = profile(skill), {}
    for source, name, line, who, pressed in rows(skill, only):
        if pressed or source in ("modifiers", "bases") or re.search(r"\bkill|no more than once|increased|more Damage", line) or not re.search(r"\b(spawn|creat|drop|leav|gain|trigger|inflict)\w*\b", line, re.I):
            continue
        for made in reacts(line):
            if made not in me["makes"] or made in ("critical hit", "mana spent", "kill"):
                continue
            for event, (maker, _) in compiled().items():
                if event not in me["makes"] and event in ("remnant or orb collected", "corpse used", "minion or shade dies") and maker.search(line):
                    n = me["makes"][made][0] * chance(line)
                    if n > out.get(event, (0,))[0] and len(line) < 200:
                        out[event] = n, name, line, who
    return out


def side(line: str, stat: str) -> str:
    """What a line does with a stat: feeds, returns, damage, defence, costs, overflow, or '' when it only mentions it."""
    it = STATS[stat]
    if re.search(r"from (your )?(life |mana )?flasks?|flask's|leech|bypasses|fully broken|\bbreaks?\b[^.]*armour|recovered from|cost as extra|recovery rate", line, re.I) and not re.search("less .*recovery rate", line, re.I):
        return ""
    if not re.search(rf"\b({it})\b", line, re.I):
        return ""
    if re.search(rf"overflow[^.]*({it})|({it})[^.]*overflow", line, re.I):
        return "overflow"
    if re.search(rf"cost an? additional {N}% of your ({it})|\blose {N}% of[^.]{{0,15}}({it})|\b(less|reduced)\b[^.]{{0,12}}({it})|({it}) (is |are )?(reduced|halved)", line, re.I):
        return "costs"
    if stat in POOLS and re.search(rf"damage is taken from ({it}) before|damage taken from ({it})", line, re.I):
        return "defence"
    if re.search(rf"\b(recover|recoup|regenerate|gain)\w*\b[^.]{{0,12}}{N}% of[^.]{{0,12}}({it})(?![^.]* as )", line, re.I) or stat.endswith("Charges") and re.search(rf"\b(gain|generat|grant)\w*(?:(?!\b(if|when|consum|spen|rage|chance)).){{0,40}}({it})", line, re.I) \
            or stat == "Rage" and re.search(r"\bgain\w* [^.]{0,10}rage\b", line, re.I):
        return "returns"
    per = re.search(rf"\b(per|for each|for every|based on|equal to|{N}% of)\b[^.]{{0,25}}\b({it})\b", line, re.I)
    if stat in POOLS + ("armour", "evasion", "Spirit") and re.search(rf"(convert|gain) {N}% of [^.]{{0,40}}(to|as|as extra) (extra )?({it})|\+?{N} to ({it}) per|({it}) equal to {N}% of", line, re.I) and not re.search("damage", line, re.I):
        return "feeds"
    if per and re.search(r"damage|critical|attack speed|cast speed|cooldown|area of effect|projectile", line, re.I) and not re.search(r"damage taken|take \w+ damage|threshold|defend with|also applies to|\bagainst you|block chance", line, re.I):
        return "damage"
    if re.search(rf"\b(while|if|when)\b[^.]{{0,40}}(full|high|low|at least|above|maximum)\b[^.]{{0,12}}({it})", line, re.I) and gem_fit.helps(line):
        return "damage"
    if per and re.search(r"armour|evasion|block|energy shield|threshold|guard|resistance|deflect|ward|recover|regenerat", line, re.I):
        return "defence"
    if re.search(rf"(\+{N}%? (to|increased) |{N}% (increased|more) )[^.]{{0,40}}\b({it})\b", line, re.I) and not re.search(r"\b(per|while|if|when|regeneration|cost|recover|flask|recharge|duration)\b", line, re.I) and (stat not in POOLS or re.search("maximum|energy shield|ward", line, re.I)):
        return "feeds"
    return ""


def back(line: str, stat: str, me: dict, between: dict) -> tuple[float, str]:
    """(share of the stat that comes back with one use, why). 0 for what comes by time or can't be counted."""
    if re.search("per second of cooldown", line, re.I) and me["wait"]:
        return number(line) / 100 * me["wait"], f"{me['wait']:g} s of cooldown, if the use starts it"
    if re.search(r"no more than once|per second|\bevery \d|can only|\bwhen you gain\b|by an enemy|\bkill|if you would gain|\bdelay\b|consumes? parried", line, re.I):
        return 0, ""
    if (kind := re.search(r"(?:consum|spen)\w* [^.]{0,15}\b(power|frenzy|endurance) charge", line, re.I)) and not re.search(rf"{kind[1]} charge", me["text"], re.I):
        return 0, ""
    share = number(re.split(r"chance to", line)[-1]) / 100 if not stat.endswith("Charges") else 1 / CHARGES
    if many := re.search(r"\bper (\d+ )?(maximum |current )?rage\b", line, re.I):
        share *= RAGE / float(many[1] or 1)
    found = []
    for event in reacts(line):
        own = me["makes"].get(event)
        if event in ("kill", "mana spent") or not own and event not in between:
            continue
        n = own[0] if own else between[event][0]
        found.append((n * share * chance(line), f"{n:.3g} {event if own else 'x ' + event} a use" + ("" if own else f", through {event_pairs.bare(between[event][1])}")))
    return max(found, default=(0, ""))


def small(row: tuple) -> bool:
    return row[0] == "passives" and "(small" in row[1]


def worth(row: tuple, what: str, stat: str) -> float:
    """How much to show a line first: its size, with a keystone or unique before a modifier."""
    source, name, line = row[:3]
    of = {"uniques": 3, "passives": 1 if small(row) else 4, "skills": 2.5, "supports": 2.5, "runes": 2, "bases": 2, "modifiers": 1.5}[source]
    whole = re.search(rf"convert|all damage|instead|equal to {N}% of maximum|\bper {N} (maximum )?\w+", line, re.I)
    if re.search(r"\bwhile\b|\bif\b|\bwhen on\b", line) and not whole:
        of *= .6
    return of * (4 if whole else 1) * (1.5 if re.search(r"% (increased|more|of)", line) else 1) + min(number(line), 100) / 100


@lru_cache(None)
def sides(skill: str, stat: str) -> dict[str, list[tuple]]:
    """What it does -> its lines (source, name, line, class, piece), the heaviest first."""
    out = defaultdict(list)
    for row in rows(skill):
        if (what := side(row[2], stat)) and not (row[4] and what == "damage"):      # what another skill does with the stat is that skill's own engine
            out[what].append(row)
    return {what: sorted(got, key=lambda r: -worth(r, what, stat)) for what, got in out.items()}


def concept(skill: str, stat: str, who: str) -> dict:
    """One stat on one class: its sides with what this class may use, what comes back a use, and a score to order by."""
    me, between = profile(skill), {e: c for e, c in chains(skill).items() if c[3] in ("", who)}
    mine = {what: [r for r in got if r[3] in ("", who)] for what, got in sides(skill, stat).items()}
    returns = sorted(((*(back(r[2], stat, me, between) if not r[4] else (0, "")), r) for r in mine.get("returns", [])), key=lambda x: -x[0])
    loop, pieces = 0.0, set()
    for share, _, r in returns:
        if share and r[1] not in pieces:
            pieces.add(r[1])
            loop += share
    distinct = lambda what: len({event_pairs.bare(r[1]) for r in mine.get(what, []) if not small(r)})  # noqa: E731
    strong = {r[1] for what in ("returns", "damage", "defence") for r in mine.get(what, []) if r[3] and not small(r)} | {r[1] for r in mine.get("feeds", []) if r[3] and r[0] == "passives" and not small(r)}
    from_runes = {name for name in strong if " in " in name}
    only = [r for what in ("returns", "damage", "defence", "feeds") for r in mine.get(what, []) if r[3]]
    whole = any(re.search(r"^all damage is taken from", r[2], re.I) for r in mine.get("defence", []))
    pays, guards = distinct("damage"), distinct("defence")
    score = 3 * min(loop, 1) + .1 * min(len({r[1] for _, _, r in returns}), 5) + min(pays, 4) * .6 + min(guards, 4) * .25 + 1.0 * whole + min(distinct("feeds"), 8) * .1 + .4 * min(len(strong - from_runes) + bool(from_runes), 3)
    own = any(r[1] == me["name"] for r in mine.get("damage", []))
    if own:
        score += 4              # the skill itself is built on it
    elif loop < LITTLE:
        score *= .6             # good for any skill, so no engine of this one yet
    if not pays:
        score *= .4
    return {"stat": stat, "class": who, "score": score, "loop": loop, "returns": returns, "sides": mine, "only": only, "between": between, "whole": whole, "own": own}


@lru_cache(None)
def best(skill: str, only: str = "") -> tuple[dict, ...]:
    """Every stat with the classes that do most with it, the strongest first."""
    every = [concept(skill, stat, who) for stat in STATS for who in ([only] if only else classes())]
    return tuple(sorted(every, key=lambda c: (-c["score"], c["stat"], c["class"])))


def top(skill: str, only: str = "", n: int = 3) -> list[dict]:
    """The best concepts, one for each stat: its best class, with the others that reach as much."""
    out = {}
    for c in best(skill, only):
        first = out.setdefault(c["stat"], {**c, "also": []})
        if c["class"] != first["class"] and c["score"] > first["score"] - .05:
            first["also"].append(c["class"])
    return list(out.values())[:n]


def cut(rows_: list, n: int) -> list[str]:
    """One line a piece, pieces with several lines together, the same text once."""
    by, seen = {}, set()
    for source, name, line, who, _ in rows_:
        plain = re.sub(r"[\d.()\u2013\u2014-]+", "#", line)
        if (plain, source if source == "modifiers" else "") in seen and source in ("modifiers", "passives", "runes"):
            continue
        seen.add((plain, source if source == "modifiers" else ""))
        by.setdefault((source, name), []).append(line)
    out = [f"    {name}{' [' + source[:-1] + ']' if source not in ('passives', 'modifiers') else ''}: {' / '.join(lines)[:230]}" for (source, name), lines in by.items()]
    return [*out[:n], *([f"    and {len(out) - n} more"] if len(out) > n else [])]


def richest(stat: str) -> list[str]:
    """The base of each armour slot with most of a defence, beside the best Runeforged one: a runeforged base gives some of it up."""
    key = {"maximum energy shield": "energy_shield", "armour": "armour", "evasion": "evasion", "runic ward": "ward"}.get(stat)
    found = defaultdict(list)
    for b in db.rows(BASES) if key else ():
        value = (b["properties"].get(key) or {})
        if b["release_state"] == "released" and isinstance(value, dict) and value.get("max") and b["class_name"] in ("Body Armours", "Helmets", "Gloves", "Boots", "Shields", "Foci"):
            found[b["class_name"]].append((value["max"], b["name"]))
    out = []
    for slot, got in found.items():
        plain = sorted((g for g in got if not g[1].startswith("Rune")), reverse=True)[:2]
        forged = max((g for g in got if g[1].startswith("Rune")), default=None)
        if plain:
            out.append(f"{slot}: {' or '.join(f'{name} {v:g}' for v, name in plain)}" + (f" (best Runeforged one {forged[0]:g})" if forged else ""))
    return out


def sources_of(feeds: list) -> list[str]:
    """Other stats that turn into this one whole, or half at least: pushing those pushes it too."""
    return list(dict.fromkeys(s for r in feeds for s in STATS if number(r[2]) >= 50 and re.search(rf"(convert|gain) {N}% of ({STATS[s]})", r[2], re.I)))


def more_of(skill: str) -> list[tuple]:
    """Pieces that make the skill do its thing more often in one use, each with all its lines, so that its price shows."""
    me, out = profile(skill), []
    want = re.compile(r"additional projectile|activate a second time|\brepeat|additional (strike|time|grenade|explosion)|\btwice\b|(chance to|create) [^.]{0,20}additional remnant|reappear once|effects twice|\bcooldown uses?\b", re.I)
    text = defaultdict(list)
    for source, name, line, *_ in rows(skill):
        text[source, name].append(line)
    for (source, name), lines in text.items():
        hit = [x for x in lines if want.search(x) and not re.search(r"cannot|minion|totem", x, re.I)]
        named = any(gem_fit.fits_line(x, me["tags"], me["weapons"]) for x in hit) or re.search("remnant", " ".join(hit), re.I) and "remnant or orb collected" in chains(skill)
        if hit and source != "modifiers" and (named or source == "supports"):
            out.append((not any(gem_fit.fits_line(x, me["tags"], me["weapons"]) for x in hit), source, name, lines if len(lines) < 7 else hit))
    return sorted(out, key=lambda r: (r[0], r[1], r[2]))


def shown(c: dict, skill: str, n: int = SHOWN) -> list[str]:
    """One concept in words."""
    has, who = c["sides"], c["class"]
    out = [f"\n## {c['stat']}{f', on {who}' if who else ''}" + (f" (as good on {', '.join(c['also'][:5])}{' and others' if len(c['also']) > 5 else ''})" if c.get("also") else ""),
           f"  Back a use: {c['loop']:.0%} of it, every source below added up" if c["loop"] else "  Back a use: nothing that can be counted from the text, so say what refills it"]
    for share, why, r in [x for x in c["returns"] if x[0]][:n]:
        gate = f" (works only through {event_pairs.bare(bonded()[who])})" if who in bonded() and r[0] == "runes" and r[3] else ""
        out.append(f"    {share:.0%}: {r[1]}: {r[2]}{gate} [{why}]")
    for name, (_, by, line, _) in c["between"].items():
        if any(name in why for _, why, _ in c["returns"][:n]):
            out.append(f"    in between: {by}: {line}")
    rest = [x[2] for x in c["returns"] if not x[0] and not small(x[2])]
    for title, got, k in ((f"Only {who} has", sorted(dict.fromkeys(c["only"]), key=lambda r: -worth(r, "", c["stat"])), n), ("Turns it into damage", has.get("damage", []), n), ("Turns it into defence", has.get("defence", []), n), ("Raises it", has.get("feeds", []), 0),
                          ("Fills it past its maximum: take one when the stat is what you live on", has.get("overflow", []), 3), ("Also gives it back, over time or on other events", rest, 12 if c["own"] else 4), ("Costs it, so the pool must carry this", has.get("costs", []), 3)):
        if got:
            out += [f"  {title}:", *(cut(got, k) if k else [x for s in SHARES for x in cut([r for r in got if r[0] == s], SHARES[s] * n // SHOWN)])]
    for s in sources_of(has.get("feeds", [])):
        if s != c["stat"]:
            bases, pays = richest(s), [r for r in sides(skill, s).get("feeds", []) if r[3] in ("", who) and not small(r)]
            out.append(f"  {s} becomes {c['stat']}, so all of its sources count too ({len(pays)} named ones)" + (f". Most of it on a base: {'; '.join(bases)}" if bases else ""))
    if c["whole"] and c["stat"] != "maximum life":
        out += ["  Damage no longer lands on life, so life is free to give away: reserve it, and take what works on Low Life (packages.py list \"low life\"):",
                *cut([r for r in rows(skill) if re.search(r"life instead of spirit|reserves? [^.]{0,30}\blife\b|lifes? cannot be", r[2], re.I) and not re.search("instead reserved", r[2], re.I)], 4),
                *cut(sorted((r for r in rows(skill) if LOW.search(r[2]) and not re.search(r"enem|target", r[2], re.I) and gem_fit.helps(r[2]) and r[3] in ("", who)), key=lambda r: -number(r[2])), 5)]
    return out


NEED = {"heavy stun or pin": r"\bpin\b|\bpins\b|\bpinning\b|immobilise enemies at", "bleeding or poison put on": r"(inflict|chance to|cause|always) [^.]{0,15}(bleed|poison)", "ignite, shock or freeze put on": r"(can|always|chance to|as though|all damage)[^.]{0,30}(ignite|shock|freeze|electrocut)"}


@lru_cache(None)
def payoffs(skill: str) -> tuple[tuple, ...]:
    """What triggers on something the skill makes, or on a state it can be made to cause, the hardest first: (worth, state or '', source, name, line, class, how hard and how often)."""
    me, out, seen = profile(skill), [], set()
    by_name = {re.sub(r" \(.*", "", t["name"]): t for t in sorted(event_pairs.triggered(), key=lambda t: t["base"] + 200 * (t["weapon"] or 0))}
    says = defaultdict(list)
    for name, line in mechanic.lines()["skills"]:
        says[name].append(line)
    spends = {name for name, line in mechanic.lines()["supports"] if re.search(r"\bconsum\w*", line, re.I)}
    for source, name, line, who, pressed in rows(skill):
        if pressed or source == "modifiers" or not re.search(r"\btrigger", line, re.I) or len(line) > 160 or re.search(r"\[\d\]|cannot|meta|^supports |by an enemy", line, re.I):
            continue
        on = [e for e in reacts(line) if e in me["makes"] and e != "mana spent" or e in NEED]
        what = re.search(r"(?i:trigger(?:s|ing)?) (?i:an? |the matching )?([A-Z][\w' -]+?)(?: skill| when| on| if| explosions|$)", line)
        if not on or (name, what and what[1]) in seen:
            continue
        seen.add((name, what and what[1]))
        t = by_name.get(what[1]) if what else None
        again = next((1 / number(m[1]) for x in says.get(what[1], []) if (m := re.search(r"every ([\d.]+) seconds?", x)) and number(m[1])), 0) if what else 0
        hit = (t["base"] / 500 + (t["weapon"] or 0) / (8 if "Spell" in me["tags"] else 2.5)) if t else 0      # both are a good trigger's hit at gem level 20; a caster's weapon hits softly
        once = re.search(r"\bconsum", line, re.I) or name in spends          # a state that is used up can't come back for a second (keyword/effect-consumption)
        often = 1 if once else 1 / t["cooldown"] if t and t["cooldown"] else 3             # no cooldown: three a second, a guess
        facts = [f"hits for {t['base']:,.0f} before anything raises it" if t and t["base"] else f"{t['weapon']:g} x weapon damage" if t and t["weapon"] else "", f"again every {1 / again:g} s while the state holds" if again else "",
                 "it uses the state up, so once a second at most" if once else f"cooldown {event_pairs.limit(t)}" if t else ""]
        out.append((hit * min(again or often, 5) * (.3 if "kill" in on else 1) * (1 if set(on) & me["makes"].keys() - {"hit"} else .7), next((e for e in on if e in NEED and e not in me["makes"]), ""), source, name, line, who, "; ".join(f for f in facts if f)))
    return tuple(sorted(out, key=lambda r: (-r[0], r[3])))


def ways_to(skill: str, state: str, only: str = "") -> list[tuple]:
    """What makes the skill cause a state it doesn't cause by itself."""
    return sorted((r for r in rows(skill) if not r[4] and r[0] in ("supports", "uniques", "passives", "runes") and (not only or r[3] in ("", only)) and re.search(NEED[state], r[2], re.I)
                   and not re.search(r"(?i:\bcannot\b|^supports )|\b(you|against|when|while|duration|more Magnitude|Pinned)\b|increased", r[2])), key=lambda r: -worth(r, "", ""))


def goes_off(skill: str, only: str = "", n: int = 6) -> list[str]:
    """The strongest of them in words, with what brings on the state each waits for."""
    found = [r for r in payoffs(skill) if not only or r[5] in ("", only)]
    out, states = [], []
    for _, state, source, name, line, _, facts in found[:n]:
        out.append(f"    {name} [{source[:-1]}]: {line}" + (f" ({facts})" if facts else ""))
        states += [state] if state and state not in states else []
    if len(found) > n:
        out.append("    weaker, or nobody numbers them: " + ", ".join(dict.fromkeys(event_pairs.bare(r[3]) for r in found[n:])))
    for state in states:
        if ways := ways_to(skill, state, only):
            out += [f"  This skill doesn't cause {state} by itself. What makes it:", *cut(ways, 7)]
    return out


REACH = re.compile(rf"(increased|more) area of effect|chain {N}%? ?(more|additional)|chain an additional|additional chain|fork|additional targets?|return to you", re.I)


def reach(skill: str) -> list[tuple]:
    """Supports that hit more of a pack: a search for boss damage never picks one."""
    return sorted((r for r in rows(skill) if r[0] == "supports" and REACH.search(r[2]) and not re.search(r"^supports |cannot|\bless area|reduced", r[2], re.I)), key=lambda r: -number(r[2]))


def on_condition(skill: str) -> list[tuple]:
    """Supports whose bigger number hangs on a condition, or that give area as well: PoB leaves the condition off, so a search passes them by."""
    return sorted((r for r in rows(skill) if r[0] == "supports" and re.search(r"(\d\d)% more (damage|area)", r[2], re.I) and number(r[2]) >= 20 and re.search(r"\b(against|while you|if you|when you)\b", r[2], re.I)),
                  key=lambda r: -number(r[2]))


AMPLIFY = re.compile(r"(\d{2,3})\)?% increased (effect|magnitude)\b(?![^.]*(inflict|ailment|flask))", re.I)


def amplifiers(skill: str) -> list[tuple]:
    """Lines that make a whole kind of gear or passive half as strong again or more: what would you fill that with?"""
    return [r for r in rows(skill) if r[0] in ("uniques", "passives", "runes") and (m := AMPLIFY.search(r[2])) and int(m[1]) >= 50]


def filled(amp: list[tuple]) -> list[str]:
    """Each amplifier, with the uniques of the kind it makes stronger when that is charms."""
    out = cut(amp, 10)
    if any(re.search(r"\bcharms?\b", r[2], re.I) for r in amp):
        text = dict(skill_brief.everything()["uniques"])
        out.append("    unique charms to fill it with: " + "; ".join(f"{n} ({next((x.strip('- ') for x in re.split(chr(10) + '| / ', text[n])[1:] if re.search('on use|during effect', x, re.I)), '')[:70]})" for n, kind in sorted(unique_kinds().items()) if kind == "Charms"))
    return out


def table(skill: str, only: str = "", n: int = 8) -> list[str]:
    """The stats to push, one line each."""
    out = ["Stats to push, best first (the class that does most with it; back a use; how many pieces pay damage, defence):"]
    for c in top(skill, only, n):
        k = lambda what: len({event_pairs.bare(r[1]) for r in c["sides"].get(what, []) if not small(r)})  # noqa: E731,B023
        out.append(f"  {c['stat']}: {c['class']}, {c['loop']:.0%}, {k('damage')} and {k('defence')}" + (f"; {profile(skill)['name']} itself deals more with it" if c["own"] else ""))
    first = top(skill, only, 1)[0]
    if first["loop"] < BIG and not first["own"]:
        out.append(f"  NO STAT STANDS OUT: none of these refills itself with {profile(skill)['name']}, so they are only what any build can stack. Look for its engine in an event or a state (below, and event_pairs.py).")
    if hard := [r for r in payoffs(skill) if r[0] >= .5 and (not only or r[5] in ("", only))][:3]:
        out.append("Engines without a stat, the hardest first: " + "; ".join(f"{event_pairs.bare(r[3])}: {r[4]}" for r in hard))
    return out


def made(skill: str) -> list[str]:
    """What one use makes, and what follows from it through one piece."""
    me = profile(skill)
    return ["One use makes: " + "; ".join(f"{k:g} x {e} ({why})" for e, (k, why) in me["makes"].items() if k > 1 or e not in ("kill", "mana spent", "spell cast")),
            *(f"  and through {by}{f' ({who} only)' if who and who not in by else ''}: {k:.3g} x {event} ({line})" for event, (k, by, line, who) in chains(skill).items())]


BIG = .25       # so much of a stat back with one use is an engine by itself


WHOLE = re.compile(rf"^convert 100%|^all damage is taken from|equal to {N}% of maximum|\bper {N} (maximum )?\w+", re.I)     # a line that carries a side of the engine by itself


def missing(skill: str, who: str, has: str) -> str:
    """What one class alone could do with this skill and a build (all its text) doesn't: '' when the build is made on it, or there is none.

    Made on it is the piece that gives the stat back, and two of: what turns another stat into it, what lets it take damage, what turns it into damage."""
    if who not in classes() or skill.lower() not in obtainable.gem_index():
        return ""
    on = lambda r: event_pairs.bare(r[1]).partition(" in ")[0].lower() in has.lower()  # noqa: E731
    for c in top(skill, who, len(STATS)):
        own = [(share, r) for share, _, r in c["returns"] if share >= BIG and r[3] == who]
        if not own:
            continue
        sides_ = {what: [r for r in c["sides"].get(what, []) if r[0] in ("uniques", "passives") and WHOLE.search(r[2])] for what in ("feeds", "defence", "damage")}
        there = [what for what, got in sides_.items() if any(map(on, got))]
        if any(on(r) for _, r in own) and len(there) >= min(2, sum(map(bool, sides_.values()))):
            continue
        share, r = own[0]
        lacks = [event_pairs.bare(got[0][1]) for what, got in sides_.items() if got and what not in there]
        return (f"{who} alone gets {share:.0%} of its {c['stat']} back with one {profile(skill)['name']} ({event_pairs.bare(r[1])}: {r[2]}), and this build isn't made on that: "
                f"it has {'that piece' if any(on(r) for _, r in own) else 'not even that piece'}" + (f", but nothing like {', '.join(lacks)}" if lacks else ""))
    return ""


def told(skill: str, only: str = "", n: int = 3) -> str:
    me = profile(skill)
    out = [f"# The engine of {me['name']}" + (f" on {only}" if only else ", pick the class"), *made(skill), "", *table(skill, only)]
    found = top(skill, only, len(STATS))
    if not only:
        out.append("The best stat of each class: " + others(skill))
    if off := goes_off(skill, only):
        out += ["\n## Engines without a stat: goes off on what it makes, or on a state it can be made to cause, the hardest first", *off]
    for c in found[:n]:
        out += shown(c, me["name"])
    if more := more_of(skill):
        out += ["\n## More of it in one use (every line of the piece: read what it takes)", *(f"    {name} [{source[:-1]}]: {' / '.join(lines)[:260]}" for _, source, name, lines in more[:14])]
    if more := reach(skill):
        whole = {r[:2]: " / ".join(dict.fromkeys(x[2] for x in rows(skill) if x[:2] == r[:2] and not x[2].startswith("Supports "))) for r in more}
        out += ["\n## Supports that reach more of a pack", *cut([(*r[:2], whole[r[:2]], *r[3:]) for r in more], 10)]
    if when := on_condition(skill):
        out += ["\n## Supports whose number hangs on a condition: can this build hold it?", *cut([(*r[:2], " / ".join(dict.fromkeys(x[2] for x in rows(skill) if x[:2] == r[:2] and re.match(r"Supported \w+", x[2]))) or r[2], *r[3:]) for r in when], 9)]
    if amp := amplifiers(skill):
        out += ["\n## Makes one whole kind of thing stronger: what would you fill it with?", *filled([r for r in amp if not only or r[3] in ("", only)])]
    out.append("\nNext: " + NEXT.format(skill=me["name"]))
    return "\n".join(out)


def by_class(skill: str) -> dict[str, list[str]]:
    """Stat -> the classes that do most with it."""
    out = {}
    for who in classes():
        out.setdefault(top(skill, who, 1)[0]["stat"], []).append(who)
    return out


def others(skill: str) -> str:
    groups = sorted(by_class(skill).items(), key=lambda g: len(g[1]))
    return "; ".join(f"{stat}: {', '.join(who)}" for stat, who in groups[:-1]) + ("; " if len(groups) > 1 else "") + f"{groups[-1][0]}: every {'other' if len(groups) > 1 else 'one'}"


NEXT = ("write two or three of these as a concept in one line each: the stat, what refills it, what it pays. One of them is the best engine without a stat, unless nothing there hits hard. Then measure, don't pick from this list by eye: engine_pieces.py <a draft of this class> puts the heart "
        "of each engine on and tries every piece here on it, alone and together, and lists what Path of Building can't count: say of each of those in or out, with why. A piece or engine that loses on a rough draft proves nothing. What a class alone has comes first on that class's own tree. "
        "Not the best stat here, or none of them? Say why in one line: this reads words, not numbers.")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("skill")
    p.add_argument("--class", dest="who", default="", metavar="ASCENDANCY")
    p.add_argument("--stat", choices=list(STATS), help="this stat in full")
    p.add_argument("--top", type=int, default=3, metavar="N", help="how many concepts to write out (default 3)")
    a = p.parse_args()
    if not tree_path.here():
        print("NOT COMPLETE: this copy has no passive tree yet (python tools/setup_toolkit.py)")
        return 1
    if a.skill.lower() not in obtainable.gem_index():
        sys.exit(f"no skill called {a.skill!r}. {toolkit.DECIDE}")
    who = next((c for c in classes() if c.lower() == a.who.lower()), "") if a.who else ""
    if a.who and not who:
        sys.exit(f"no ascendancy {a.who!r}; there are {', '.join(classes())}")
    if a.stat:
        c = next(c for c in best(a.skill, who) if c["stat"] == a.stat)
        print("\n".join(shown(c, a.skill, 60)))
    else:
        print(told(a.skill, who, a.top))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
