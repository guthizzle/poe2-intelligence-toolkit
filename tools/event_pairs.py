#!/usr/bin/env python3
"""Finds combinations by event: what makes something happen often, beside what goes off each time it happens.

  python tools/event_pairs.py                          every event, with how many makers and reactors it has
  python tools/event_pairs.py "hit taken"              both sides of one event, with the text and the reactor's cooldown
  python tools/event_pairs.py --for "Shadow Illusion"  the events one skill, support, unique or passive makes or reacts to
  python tools/event_pairs.py --uncapped               triggered skills with no cooldown, or a short one, hardest base hit first

A weak skill, a downside or damage to yourself can be the maker, so nothing is left out for being weak. A skill that an
ascendancy or unique grants and that has no page of its own is read from the library's notes; those without any are named.
Lines are sorted by their words: read them. It is no proof that two things work together or are strong, and an event it has no
words for isn't found. Cooldowns are PoB's; "none in PoB" is no proof that the game has none. {PAYOFF ...} marks a gem with the
Payoff tag: it can't inflict the debuff it uses (keyword/payoff-skills), so it never restarts its own loop. A debuff that is used up
can't come back for 1 second (keyword/effect-consumption). Needs the PoB engine's files.
"""
from __future__ import annotations

import argparse
import re
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402
import mechanic  # noqa: E402
import toolkit  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LUA = ROOT / "vendor" / "pob-poe2-full" / "src" / "Data" / "Skills"
SOURCES = ("skills", "supports", "uniques", "passives")
AILMENT = r"(ignit|shock|fr(eez|oze)|chill|electrocut|poison|bleed)\w*"
WHEN = r"\b(when|whenever|if|on|each time|every time|after|for (each|every)|every|per|by)\b[^.]{0,45}"
# event: (what makes it, what goes off on it)
EVENTS = {
    "hit taken": (r"self-damage|(?<!enemies )(?<!targets )\btake \d[\d.()—-]*( to \d[\d.]*)? \w+ damage\b|reflected (back )?to you|damage to (you|yourself)",
                  r"\b(when|if|whenever|time|by)\b[^.]{0,25}(\byou are|you're|\bis|\bare|destroyed by an enemy) hit\b|when hit\b|"
                  r"\bhits? (that hit )?you\b|hits? you take|\bafter you take\b|destroyed by an enemy hit"),
    "block": (r"chance to block|\bblocks? (all|hits)|blocking the hit", WHEN + r"\bblock(ed|ing)?\b"),
    "dodge roll": (r"faster dodge roll|dodge roll distance|replaces your dodge roll", r"\b(when|whenever)\b[^.]{0,20}dodge roll|dodge rolling will|while dodge rolling"),
    "distance or steps": (r"increased movement speed|movement speed while sprinting", r"\b(per|for every|every)\b[^.]{0,12}\bmetres?\b[^.]{0,25}(travel|move)|take a step|when you land"),
    "sprint": (r"sprint(ing)? speed|movement speed while sprinting|you sprint", r"\bwhile sprinting\b"),
    "critical hit": (r"critical hit chance|always critically|guaranteed critical", WHEN + r"\bcritical(ly)? hit"),
    "ignite, shock or freeze put on": (rf"chance to {AILMENT}|always {AILMENT}|\binflicts? (ignite|shock|freeze)|flammability|spreads? [^.]{{0,25}}ignite",
                                       r"\b(when|whenever|on|each time|against|hitting an?|if)\b[^.]{0,30}\b(ignit|shock|freez|froz)\w*"),
    "bleeding or poison put on": (r"(?<!cannot )(?<!otherwise )\b(inflict|caus|appl)\w* (always |a )?(bleeding|poison|blood loss|corrupted blood)|\bchance to (poison|bleed)|(?<!when you )\bpoisons? (enem|target)|"
                                  r"spreads? [^.]{0,25}poison|(chance|always)[^.]{0,20}inflict bleeding|magnitude of (bleeding|poison)",
                                  r"\b(bleeding|poisoned)( and \w+)?[ -](target|enem)|(target|enemy|enemies)('s)?[^.]{0,20}\b(is|are|has|have|suffered) (?!not )[^.]{0,12}(bleeding|poison|blood loss)|poisons? (are )?on (the|that) target|necrotic poison on targets|"
                                  r"enem\w* with blood loss|consum\w* [^.]{0,30}\b(bleeding|poison|blood loss)|\b(when|whenever|if)\b[^.]{0,20}\b(poison (them|an?|enem)|inflicting (bleeding|poison))"),
    "ailment used up": (rf"consum\w*[^.]{{0,40}}{AILMENT}", rf"consum\w*[^.]{{0,40}}{AILMENT}[^.]*(to |trigger|creat|grant|gain)"),
    "armour fully broken": (r"\bbreaks? [^.]{0,30}armour|armour break", r"fully broken armour|fully break\w* [^.]{0,20}armour"),
    "heavy stun or pin": (r"(?<!cannot cause )(stun build-?up|\bpin build-?up)|\b(can |to |always )pin\b|\bpins? (enem|target)", WHEN + r"\b(heavy|heavily) stun\w*|\b(when|hitting)\b[^.]{0,30}\bpin\w*"),
    "curse removed": (r"(remov|consum)\w*[^.]{0,30}\bcurses?\b|curse duration", r"\bcurses? (are|is) removed|curses?[^.]{0,12} (expire|end)"),
    "charge or infusion spent": (r"(consum|spend|expend)\w*[^.]{0,30}\b(charges?|infusions?)\b", r"\b(when|whenever|if|on|per|for each)\b[^.]{0,30}(consum|spen[dt]|expend)\w*[^.]{0,30}\b(charges?|infusions?)\b|charges?[^.]{0,8}consumed"),
    "charge gained": (r"(?<!cannot )\b(gain|generat|grant)\w*[^.]{0,40}\b(frenzy|power|endurance)? ?charges?\b(?! on (flask|charm))|chance to gain[^.]{0,30}charge",
                      WHEN + r"\b(gain|generat)\w*[^.]{0,20}\b(frenzy|power|endurance|a|an) charges?\b"),
    "rage gained": (r"(?<!cannot )\b(gain|grant|generat)\w*[^.]{0,20}\brage\b|rage (on|per) |\brage regenerat", WHEN + r"\brage\b|\b(at|while)\b[^.]{0,15}maximum rage"),
    "glory gained": (r"(?<!cannot )\b(gain|grant|generat|build)\w*[^.]{0,25}\bglory\b|glory generation", r"\b(consum|requir|spend|use)\w*[^.]{0,20}\bglory\b|" + WHEN + r"\bglory\b"),
    "impale put on": (r"(?<!cannot )\b(inflict|chance to|appl|always)\w*[^.]{0,20}\bimpal|\bimpales? (target|enem|on hit)", r"\bimpaled (target|enem)|(target|enem)\w*[^.]{0,15}\bimpaled\b|" + WHEN + r"\bimpal"),
    "impale taken out": (r"(?<!cannot )(?<!cannot inflict or )\b(consum|extract|remov|spend)\w*[^.]{0,30}\bimpal", WHEN + r"\b(consum|extract|remov)\w*[^.]{0,30}\bimpal|impal\w*[^.]{0,20}\b(consumed|extracted|removed)"),
    "mana spent": (r"increased mana cost|mana cost of|costs? [^.]{0,20}\bmana\b|\b(spend|sacrifice|lose|consum)\w*[^.]{0,25}\bmana\b", WHEN + r"\b(spen[dt]|spending|cost|consum)\w*[^.]{0,20}\bmana\b|mana (spent|you spend)"),
    "slam": (r"\baftershocks?\b|\bslams? (the ground|the)\b|additional slam", WHEN + r"\bslam(s|med|ming)?\b"),
    "remnant or orb collected": (r"\b(creat|spawn|drop|generat|leav)\w*[^.]{0,40}\b(remnants?|orbs?)\b(?! for it)|leav\w*[^.]{0,40}\binfusion|infusion remnant", r"\b(collect|pick(ed|ing)? up)\w*"),
    "explosion": (r"\b(explod|explosion|detonat)\w*|\bgrenades? [^.]{0,30}(additional projectile|activate a second)", WHEN + r"\b(detonat|explod)\w*|\bon detonation"),
    "hit": (r"additional projectile|\battack speed\b|cast speed|\bhits? (twice|an additional time)|additional strike", r"\b(when|whenever|on|each time|every time)\b[^.]{0,20}\b(you |supported skills |supported skill )?hit(s|ting)?\b(?![^.]{0,12} you\b)"),
    "kill": (r"culling strike|\bculls?\b|executes?", r"\b(on|when|whenever|if|each time)\b[^.]{0,25}\bkill\w*|\benemies you kill|\benemy dies"),
    "minion or shade dies": (r"\b(shade|minion|illusion|copy)s?\b[^.]{0,40}\b(short-lived|1 life|destroy)|short-lived (shade|illus)|minions?[^.]{0,30}(take|lose)s? [^.]{0,30}(life|damage)",
                             r"\b(when|whenever|if)\b[^.]{0,30}\b(minions?|shade|companion)s?\b[^.]{0,25}(die|killed|destroyed)|copies that are destroyed|trigger an explosion if destroyed"),
    "spell cast": (r"\brepeat|spells?[^.]{0,20}\becho|cast speed", r"\b(when|whenever|each time|every time|on)\b[^.]{0,25}\bcast(ing)? (a |an |another |any )?(\w+ )?spells?"),
    "melee hit or strike": (r"\battack speed\b", r"\b(on|when|whenever|each time)\b[^.]{0,25}\b(melee (attack|hit)s?|strik(e|ing)|attack hits?)\b"),
    "corpse used": (r"\b(leav|creat|rais|spawn|summon)\w*[^.]{0,25}\bcorpses?|\bkill\w*|culling strike", r"\bconsum\w*[^.]{0,25}\bcorpses?|explod\w*[^.]{0,20}corpse"),
    "warcry used": (r"warcry speed|warcry cooldown|warcries do not expend|supported warcries [^.]*bypass", r"\b(when|whenever|if|each time|after|for each time)\b[^.]{0,30}\b(warcry|warcried)\b(?! near)|\bwarcries (explode|grant|trigger|empower|cause)|supported skills grant \d+ rage per"),
    "shapeshift": (r"\bshapeshifts? (in)?to\b", r"\bwhen (you )?shapeshift(ing)? to\b"),
    "flask or charm used": (r"(flask|charm)s?[^.]{0,30}charges? (gained|per second)|gains? [^.]{0,20}(flask|charm) charges?|charms? (are )?used", r"\b(when|whenever|on|if)\b[^.]{0,25}\bus(e|ing) a [^.]{0,12}(flask|charm)"),
}


def bare(name: str) -> str:
    """A passive's name without its kind and count."""
    return re.split(r" \(| x\d+$", name)[0]


@lru_cache(None)
def notes(skill: str) -> list[str]:
    """What the library's sorted and curated pages say about a skill that has no page in the gem data."""
    out, say = [], skill.lower()
    for page in sorted((ROOT / "research" / "sorted").glob("*.md")) + sorted((ROOT / "research" / "curated").rglob("*.md")):
        text = page.read_text(encoding="utf-8")
        if page.name == "INDEX.md" or say not in text.lower():
            continue
        ident = re.search(r"^id: (\S+)", text, re.M)
        about = say in (re.search(r"^title: (.*)", text, re.M) or [""])[0].lower()
        body = text.split("\n---", 1)[-1]
        for part in re.split(r"\n\s*\n|\n(?=[-#] )|\n(?=\d+\. )", body):
            part = re.sub(r"\s+", " ", part).strip(" -")
            if part and not part.startswith("#") and (say in part.lower() or about and "PoB" not in part[:4]):
                out.append(f"[{ident[1] if ident else page.stem}] {part}")
    return out


@lru_cache(None)
def corpus() -> tuple[list[tuple[str, str, str]], list[tuple[str, str]]]:
    """(source, name, line) of everything, and the granted skills nothing here describes, with what grants them."""
    lines = mechanic.lines()
    out = [(s, name, line.strip()) for s in SOURCES for name, line in dict.fromkeys(lines[s]) if line.strip()]
    known = {name.lower() for s, name, _ in out if s in ("skills", "supports")}
    unknown = []
    for source, name, line in list(out):
        m = re.fullmatch(r"(?:Grants Skill: (?:Level [\d()—-]+ )?|Level [\d()—-]+ )([A-Z][\w' -]+)", line)
        if m and source in ("uniques", "passives") and m[1].lower() not in known:
            said = notes(m[1])
            if said:
                known.add(m[1].lower())
                out += [("library notes", m[1], text) for text in said]
            else:
                unknown.append((m[1], name))
    return out, sorted(set(unknown))


@lru_cache(None)
def triggered() -> tuple[dict, ...]:
    """Every skill PoB marks as triggered, at gem level 20, with its cooldown and base hit."""
    out = []
    for f in sorted(LUA.glob("*.lua")):
        if re.search(r"minion|spectre", f.name):
            continue
        for ident, block in re.findall(r'\nskills\["([^"]+)"\] = \{(.*?)(?=\nskills\["|\Z)', f.read_text(encoding="utf-8"), re.S):
            if not re.search(r"SkillType\.(Triggered|InbuiltTrigger)\]", block):
                continue
            level = re.search(r"\n\t\t\[20\] = \{(.*)\}", block) or re.search(r"\n\t\t\[1\] = \{(.*)\}", block)
            first = re.search(r"\n\t\t\[1\] = \{(.*)\}", block)
            first = re.search(r"\bcooldown = ([\d.]+)", first[1]) if first else None
            field = lambda k: float(m[1]) if level and (m := re.search(rf"\b{k} = ([-\d.]+)", level[1])) else None  # noqa: B023,E731
            hits = [(float(a) + float(b)) / 2 for a, b in re.findall(r"\n\t{4}\[20\] = \{ (\d[\d.]*), (\d[\d.]*)[^\n]*actorLevel", block)]
            radius = re.search(r'active_skill_base_area_of_effect_radius", (\d+)', block)
            name = re.search(r'\n\tname = "([^"]*)"', block)
            out.append({"id": ident, "name": name[1] if name and name[1] else ident, "cooldown": field("cooldown"), "level_1": float(first[1]) if first else None, "attack": "SkillType.Attack]" in block,
                        "weapon": field("baseMultiplier"), "base": max(hits, default=0), "metres": int(radius[1]) / 10 if radius else None})
    return tuple(out)


def limit(t: dict) -> str:
    """A triggered skill's cooldown in words. One that only level 1 has may be missing from the later levels by mistake."""
    if t["cooldown"] is not None:
        return f"{t['cooldown']:g} s"
    return f"DOUBTFUL, {t['level_1']:g} s at level 1 and none after" if t["level_1"] else "none in PoB"


def cooldown(name: str) -> str:
    """The cooldown PoB gives the triggered skill of this name."""
    seen = sorted({limit(t) for t in triggered() if re.sub(r" \(.*", "", t["name"]).lower() == name.lower()})
    return " {cooldown: " + " or ".join(seen) + "}" if seen else ""


@lru_cache(None)
def payoffs() -> dict[str, list[str]]:
    """Name of each gem or skill with the Payoff tag -> its triggered skills that have no line of their own forbidding a debuff."""
    code = "\n".join(f.read_text(encoding="utf-8") for f in sorted(LUA.glob("*.lua")))
    skills = dict(re.findall(r'\nskills\["([^"]+)"\] = \{(.*?)(?=\nskills\["|\Z)', code, re.S))
    named = {}
    for ident, block in skills.items():
        if "SkillType.Triggered]" in block and (m := re.search(r'\n\tname = "([^"]+)"', block)):
            named.setdefault(m[1], set()).add(ident)
    out = {}
    for gem in re.findall(r'\n\t\["[^"]+"\] = \{(.*?)\n\t\},', (LUA.parent / "Gems.lua").read_text(encoding="utf-8"), re.S):
        if "payoff = true" not in gem:
            continue
        name = re.search(r'\bname = "([^"]+)"', gem)[1]
        own = [i for i in re.findall(r'rantedEffectId\d* = "([^"]+)"', gem) if "SkillType.Triggered]" in skills.get(i, "")]
        silent = [i for i in own if not re.search(r'"[a-z_]*(never_|cannot_(poison|cause_bleed|break_armour|electrocute|inflict))', skills[i])]
        for n in {name, *(n for n, all_of in named.items() if all_of & set(own) and len(all_of) <= len(own))}:      # a name others share says nothing
            out[n.lower()] = silent
    return out


def payoff(name: str) -> str:
    """The warning for a Payoff gem, or for the skill it triggers."""
    silent = payoffs().get(re.sub(r" \(.*", "", name).lower())
    if silent is None:
        return ""
    return " {PAYOFF: can't inflict the debuff it uses" + (", though PoB has no such line on the hit it triggers: DOUBTFUL" if silent else "") + "}"


def sides(event: str) -> tuple[list, list]:
    """(makers, reactors) of an event, each (source, name, line)."""
    makes, reacts = (re.compile(p, re.I) for p in EVENTS[event])
    rows = corpus()[0]
    return [r for r in rows if makes.search(r[2])], [r for r in rows if reacts.search(r[2])]


def for_piece(name: str) -> dict[str, tuple[list, list]]:
    """event -> (its lines that make it, its lines that react to it)."""
    out = {}
    for event in EVENTS:
        made, back = ([r for r in side if bare(r[1]).lower() == name.lower()] for side in sides(event))
        if made or back:
            out[event] = made, back
    return out


def show(title: str, rows: list, width: int) -> None:
    print(f"\n## {title} ({len(rows)})")
    for source, name, line in rows:
        print(f"  {source}: {name}{cooldown(name)}{payoff(name)}: {line if len(line) <= width else line[:width] + ' ...'}")


def used_up(events) -> None:
    """The game's own cap on loops that use a debuff up."""
    if {"ailment used up", "armour fully broken"} & set(events):
        print("\nCAP: a debuff that is used up can't be put back on that enemy for 1 second, from any source (keyword/effect-consumption). "
              "So one enemy gives at most one a second, or a few where the game lets it be used up several times first.")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("event", nargs="?", help="one of the events the plain call lists")
    p.add_argument("--for", dest="piece", metavar="NAME")
    p.add_argument("--uncapped", action="store_true")
    p.add_argument("--longest", type=float, default=0.2, metavar="SECONDS", help="with --uncapped: the longest cooldown to show (default 0.2)")
    p.add_argument("--width", type=int, default=400, help="cut a line after so many letters (default 400)")
    a = p.parse_args()
    if not LUA.exists():
        print("NOT COMPLETE: this copy has no PoB files yet (python tools/setup_toolkit.py)")
        return 1
    if a.uncapped:
        rows = [t for t in triggered() if (t["cooldown"] or 0) <= a.longest]
        for title, key, unit in (("attacks, by share of weapon damage", "weapon", "x weapon"), ("the rest, by average base hit at gem level 20", "base", " base")):
            part = sorted((t for t in rows if t["attack"] == (key == "weapon")), key=lambda t: -(t[key] or 0))
            print(f"\n## {title} ({len(part)})")
            for t in part:
                print(f"  {t['name']} [{t['id']}]: {t[key] or 0:g}{unit}, cooldown {limit(t)}"
                      + (f", {t['metres']:g} m" if t["metres"] else "") + payoff(t["name"]))
        print("\nWorth = that number x how often it can really go off. Under about 2.5x weapon damage has been too weak even without a cooldown.")
        return 0
    if a.piece:
        found = for_piece(a.piece)
        for event, (made, back) in found.items():
            for rows, what in ((made, "makes"), (back, "goes off on")):
                if rows:
                    show(f"{what}: {event}", rows, a.width)
        if not found:
            print(f"{a.piece!r} has no line about any event listed here, or isn't spelled as in the game.")
        used_up(found)
        for ident, row in ledger.pitch_check(a.piece):
            print(f"  past verdict or broken combo {row.get('id', ident)}: read it for what it says of this piece; weak alone is no reason against it as a maker")
        return 0 if found else 1
    if a.event:
        event = next((e for e in EVENTS if a.event.lower() in e), None)
        if not event:
            print(f"No event {a.event!r}. There are: {', '.join(EVENTS)}")
            return 1
        makers, reactors = sides(event)
        show(f"makes: {event}", makers, a.width)
        show(f"goes off on: {event}", reactors, a.width)
        used_up([event])
        print("\nNext: is there a limit on how often it can go off (text and --uncapped), does the maker pay a price that can be cut to nothing, and what does pitch-check say?")
    else:
        for event in EVENTS:
            makers, reactors = sides(event)
            print(f"{event}: {len(makers)} make it, {len(reactors)} go off on it")
    if corpus()[1]:
        print("\nGranted skills nothing here describes, so they are in no list: " + ", ".join(f"{s} ({by})" for s, by in corpus()[1]))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
