#!/usr/bin/env python3
"""The limits that hold every character back, and everything in the game that breaks one: where the search for a concept starts, before any skill is picked.

  python tools/limits.py                            every limit, with what breaks it outright and how many pieces only bend it
  python tools/limits.py "cooldown"                 one limit in full, every piece with its game text and its id
  python tools/limits.py --skill "Seismic Cry"      what holds this skill back, and what that breaks it fits this skill, by class
  python tools/limits.py --skills                   every skill whose own limit something breaks outright, so that it does what it was never meant to
  python tools/limits.py --twice                    pieces and ascendancies that break two limits at once, or break one and scale something from the same source

A build becomes absurd when it breaks a limit everyone else lives under, and the thing that breaks it scales something else too. So read a line here and ask: what does one
press do for me now, in plain words, and would that be absurd in any game? Then find what it costs and how to make it happen on every press. This is a map, not a list of
questions each build must answer: one limit broken whole is worth more than four bent. It reads words, so a line can be missing or be about something else: read its text.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
import event_pairs  # noqa: E402
import mechanic  # noqa: E402
import obtainable  # noqa: E402
import toolkit  # noqa: E402
import tree_path  # noqa: E402

N = engine.N
POOL = r"(maximum )?(life|mana|energy shield|runic ward)"
# name: (what it holds back, its page, what breaks or bends it, what only looks like it)
LIMITS = {
    "cooldown": ("a strong skill may be used only now and then", "keyword/cooldown",
                 r"bypass\w* [^.]*cooldown|(not|never) (expend|consume|spend)[^.]{0,12}cooldown|reset\w*[^.]{0,30}cooldown|restores? [^.]{0,12}cooldown|extra uses of|gain a cooldown use|allow extra uses|cooldown uses?\b|seconds to cooldown|ordnance|twice as many cooldown",
                 r"have no cooldowns|have a cooldown|already have|\bless cooldown use|-\d+ cooldown|cannot support"),
    "cost": ("each press has to be paid for", "keyword/cost",
             rf"recover \d+% of their mana cost|do(es)? not cost|cost [^.]{{0,20}}instead|instead of (mana|spirit|life)|insufficient mana doesn't|refund|(not|without) (consum|remov|spend|expend|destroy)\w*[^.]{{0,20}}(charge|infusion|glory|ammunition|corpse|combo|rage)|no charge to use|cost efficiency|mana costs? (are )?converted to life|(per|for each|equal to) {N}%? ?[^.]{{0,20}}(life|mana|upfront) (cost|spent)|{N}% of (mana|life) spent|(as|for) [^.]{{0,12}}of their life cost",
             r"supported skills cannot consume|threshold|recovery rate instead|regeneration rate instead"),
    "recovery": ("lost life and mana come back slowly", "keyword/recovery",
                 rf"(recover|gain|restore|regenerat)\w* [^.]{{0,14}}{N}% of [^.]{{0,25}}{POOL}(?![^.]* (as|for|to) )|leech[^.]*instant|recharge starts (when|on|after)|recovery from flasks is instant|recovery [^.]{{0,12}}instantly|effects constantly|recharge [^.]{{0,25}}not [^.]{{0,15}}(interrupt|delay)|not interrupt recharge|missing life",
                 r"guard|minion|allies|companion|totem|enem\w+ recover"),
    "the size of a hit": ("one hit bigger than your pool ends it", "keyword/hit",
                          rf"damage is taken from [^.]* before|damage taken from [^.]* before|life loss [^.]*prevented|is instead reserved|no extra damage from crit|taken as|damage from deflected|physical damage taken [^.]*instead|maximum block chance|gain guard|{N}% less damage taken|cannot be (stunned|frozen|ignited|shocked)|immun",
                          r"minion|totem|inflict|from flasks"),
    "time for an action": ("your character does one thing at a time, and slows down while doing it", "keyword/skill-speed",
                           r"cast one of your spells|uses? (a )?socketed|trigger\w* (the |a )?socketed|repeat|\becho\b|twice\b|movement speed penalty|copy of yourself|mimics?\b|mirage|additional time|while moving [^.]*(trigger|every)|every [\d.]+ seconds while moving|instantly reload|for you\b",
                           r"chain|on-kill|reroll|cooldown use|cannot (repeat|echo)|increased movement speed penalty|twice the"),
    "how often something may happen": ("a trigger or an effect has a gap of its own", "keyword/trigger",
                                       r"again and again|surpassing|no maximum|any number|ignor\w+ [^.]*limit|limit is doubled|\+\d+ to [^.]{0,30}limit|additional (curse|totem|mark|stage|stack)|energy is doubled|more energy|gains? [^.]{0,12}energy",
                                       r"no more than|ignoring curse limit|energy shield"),
    "a maximum": ("charges, Rage, resistances, block and pools stop at a number", "keyword/overflow",
                  rf"overflow|uncapped|exceed|no maximum|more maximum|\+{N}%? to (all )?maximum (?!life|mana|energy|runic|armour)[^.]*|maximum \w+ is {N}%",
                  r"maximum (duration|channelling|arrow|buff|mark|vortex|tornado|energy is)|added|minion|flask charges"),
    "one stat, one job": ("a stat raises only what it says", "keyword/conversion",
                          rf"convert\w* \d+% of (maximum |item |base )?(energy|life|mana|armour|evasion|ward|spirit)[^.]* to|equal to {N}% of[^.]*(mana|life|energy shield|armour|evasion|ward|strength|dexterity|intelligence|spirit|movement|rage)|\bper {N}%? ?(of |maximum |uncapped |total |current |item )*(mana|life|energy shield|armour|evasion|strength|dexterity|intelligence|spirit|ward|rage|accuracy)|for each {N} [^.]*(mana|life|energy shield|armour)|also (apply|applies) to|increased by uncapped|(strength|dexterity|intelligence) can satisfy",
                          r"minion|maximum life per second|\btotem|guard|recover|regenerat|leech"),
    "a condition": ("a strong line works only now and then", "keyword/low-life",
                    r"count(s)? as (on|having|being|attacking|empowered|consuming)|(considered|treated?) [^.]{0,25}(as|to)\b|\bpermanent(ly)?\b|always (freeze|ignite|poison|inflict|hit|deals? critical|empowered|chain|shatter)|are (empowered|critical)|all (attacks|spells|damage)[^.]{0,12}(count|contribute)|as though (also )?(frozen|hitting)|no attribute requirement",
                    r"corrupting|map|considered to be in a breach"),
    "the enemy's defence": ("resistance, armour and evasion take a share of every hit", "keyword/penetration",
                            r"ignor\w+ [^.]*(resist|armour)|(no|invert\w*) [^.]*elemental resistances|lowest resistance|resistances? [^.]*(invert|as though|treated)|always hits?\b|cannot (be )?evade",
                            r"you have no|cannot evade enemy|movement penalt"),
    "hands and sockets": ("so many weapons, gems and runes, and no more", "keyword/dual-wielding",
                          r"two[- ]handed [^.]*(one hand|dual)|(as though|using a) [^.]*(hand slots|one handed mace while)|bonuses from socketed|additional (rune|socket|support|skill slot)|benefits? of bonded|effect of socketed|quality is \d+%|can (have|equip|wield|socket) ",
                          r"\bcan have any number|cannot"),
    "reach": ("a skill hurts only what it touches", "keyword/area-of-effect",
              rf"explode corpses|combust|enemies you kill [^.]*explod|chain [^.]*any number|all enemies in|every enemy|on killing|corpses? [^.]*explod|trigger [^.]*(when|on)[^.]{{0,15}}\bkill|spread\w* [^.]*(to|within)|within {N} met|in your presence (are|have|take|resist|cannot)",
              r"allies|minion"),
}
# What breaks a limit at its heart, so that it stands first
HEART = {
    "cooldown": r"bypass|expend|reset|restores?|ordnance",
    "cost": r"(per|equal to) [^.]*cost|of (mana|life) spent|not cost|instead of (mana|spirit|life)|recover \d+% of|insufficient|no charge to use",
    "recovery": r"\b(when|if|per|for each)\b|missing|constantly",
    "the size of a hit": r"^all damage|\d+% of (elemental )?damage is taken from|prevented|reserved|no extra damage|cannot be|taken as",
    "time for an action": r"cast one of your|socketed|copy of yourself|mimic|mirage|while moving|for you\b|echo",
    "how often something may happen": r"no maximum|any number|ignor|doubled|limit",
    "a maximum": r"overflow|uncapped|exceed|no maximum|more maximum",
    "one stat, one job": r"convert 100%|equal to|also appl|uncapped|can satisfy",
    "a condition": r"counts? (as|all)|always|permanent|as though",
    "the enemy's defence": r"ignor|invert|lowest|no elemental",
    "hands and sockets": r"hand|bonuses from|bonded|quality is",
    "reach": r"explod|any number|spread|combust",
}
OUTRIGHT = re.compile(r"\b(do(es)? not|cannot|never|doesn't|without|instead|all|any number|no maximum|no more|always|whole|reset\w*|bypass\w*|constantly|permanently|instantly|is instant|count(s)? as|as though|twice|doubled|uncapped|overflow|ignor\w+|convert 100%|starts|ordnance|benefits? of bonded|extra uses|restores|seconds to cooldown|per \d+ [^.]*cost|mana costs? converted)\b", re.I)
SKIP = re.compile(r"^(1\.0 change|Undescribed|Supports |Only some copies|With Advanced|#|\*)|waystone|tablet|expedition|allies in your|monsters?\b", re.I)
SHOW = 8


@lru_cache(None)
def compiled() -> dict[str, tuple[re.Pattern, re.Pattern]]:
    return {name: (re.compile(does, re.I), re.compile(looks, re.I)) for name, (_, _, does, looks) in LIMITS.items()}


def breaks(line: str) -> list[str]:
    """The limits a line of game text breaks or bends."""
    return [name for name, (does, looks) in compiled().items() if does.search(line) and not looks.search(line)]


def outright(line: str) -> bool:
    """Whether it takes the limit away, and doesn't only move it: a share of 50% or more counts, and so does a use given back."""
    shares = [float(x) for x in re.findall(r"(\d+)\)?%", line)]
    return bool(OUTRIGHT.search(line)) and not (shares and max(shares) < 20) or bool(shares and max(shares) >= 50 and not re.search(r"increased|reduced|faster", line, re.I))


def ref(source: str, name: str) -> str:
    """Its id in the library, for the record."""
    kind = {"skills": "gem", "supports": "gem", "uniques": "unique", "passives": "passive", "runes": "rune", "bases": "base", "modifiers": "modifier"}[source]
    return f"{kind}/{re.sub(r'[^a-z0-9]+', '-', event_pairs.bare(name).partition(' in ')[0].lower().replace(chr(39), '')).strip('-')}"


@lru_cache(None)
def pieces() -> tuple[dict, ...]:
    """Everything that breaks a limit: {"limit", "source", "name", "line", "class", "outright"}, each text once."""
    out, seen = [], set()
    for source, lines in mechanic.lines().items():
        for name, line in lines:
            line = line.removeprefix("Bonded: ").removeprefix("Wildwood Bonus: ")
            plain = re.sub(r"\(\d.*?\)|[\d.]+", "#", line), event_pairs.bare(name) if source != "modifiers" else ""
            if SKIP.search(line) or re.search("tablet|waystone", name) or plain in seen or source == "skills" and "Summon" in name:
                continue
            seen.add(plain)
            out += [{"limit": limit, "source": source, "name": name, "line": line, "class": engine.of_class(name) if source == "passives" else "", "outright": outright(line)} for limit in breaks(line)]
    return tuple(out)


@lru_cache(None)
def wanted() -> frozenset:
    """The lines worth holding against each skill: what breaks a limit, gives a pool back, or makes the thing that does."""
    back = re.compile(r"(recover|recoup|regenerat|gain)\w* [^.]{0,14}\d|(spawn|creat|drop|leav)\w*[^.]*(remnant|orb|corpse)", re.I)
    return frozenset(line for lines in mechanic.lines().values() for _, line in lines if back.search(line) or breaks(line.removeprefix("Bonded: ")))


def order(p: dict) -> tuple:
    return not (p["outright"] and re.search(HEART[p["limit"]], p["line"], re.I)), not p["outright"], not re.search(r"damage [^.]*(per|equal to)|as [^.]*damage", p["line"], re.I), {"passives": 0, "uniques": 1, "skills": 2, "supports": 2, "runes": 3, "bases": 3, "modifiers": 4}[p["source"]], "(small" in p["name"], "(keystone" not in p["name"], p["name"].startswith("assassin_coin"), -engine.number(p["line"])


def said(p: dict) -> str:
    return f"    {p['name']} [{ref(p['source'], p['name'])}]: {p['line'][:210]}"


def the_map(only: str = "", n: int = SHOW) -> str:
    """The limits with what breaks each."""
    out = []
    for name, (what, page, *_) in LIMITS.items():
        if only and only.lower() not in name:
            continue
        got = sorted((p for p in pieces() if p["limit"] == name), key=order)
        whole = [p for p in got if p["outright"]]
        show = got if only else spread(whole, n)
        out += [f"\n## {name}: {what} [{page}]", *map(said, show)]
        if len(got) > len(show):
            out.append(f"    and {len(whole) - len(show)} more that break it outright, {len(got) - len(whole)} that bend it: limits.py \"{name}\"")
    if not out:
        raise SystemExit(f"no limit called {only!r}; there are {', '.join(LIMITS)}")
    return "\n".join(out).strip()


def spread(rows: list[dict], n: int) -> list[dict]:
    """The first n with every kind of source in turn, so that passives don't hide the uniques. Plain modifiers and bases stand in the full list only."""
    by = defaultdict(list)
    for p in rows:
        if p["source"] not in ("modifiers", "bases") and "(small" not in p["name"] and all(q["name"] != p["name"] for q in by[p["source"]]):
            by[p["source"]].append(p)
    out = []
    while len(out) < n and any(by.values()):
        for got in by.values():
            if got and len(out) < n:
                out.append(got.pop(0))
    return out


@lru_cache(None)
def holds(skill: str) -> dict[str, str]:
    """What holds a skill back, from its own numbers and text: limit -> how."""
    row, text, out = obtainable.gem_index()[skill.lower()], engine.profile(skill)["text"], {}
    about = engine.about_of(row)
    if wait := engine.number(row["cooldown"] or "0"):
        out["cooldown"] = f"{wait:g} s between uses"
    if spends := re.search(r"(consum|expend|spend|requires?|using glory)\w* [^.\n]{0,40}(charges?|glory|infusions?|combo|rage|corpse|ward|frozen|armour)", f"{about}\n{text}", re.I):
        out["cost"] = spends[0].strip()
    elif row["cost_max"]:
        out["cost"] = row["cost_max"] + " a use"
    if slow := engine.number(row["cast_time"] or "0"):
        if slow > 1 or "hannel" in about:
            out["time for an action"] = f"{slow:g} s to use" + (", channelled" if "hannel" in about else "")
    if often := re.search(r"(no more than once[^.\n]*|limit \d+ [^.\n]*|only once[^.\n]*)", text, re.I):
        out["how often something may happen"] = often[0]
    return out


def for_skill(skill: str) -> dict[str, list[dict]]:
    """What holds it back -> the pieces that break that and fit this skill, the outright ones first."""
    usable, out = {(event_pairs.bare(name), line.removeprefix("Bonded: ")): who for _, name, line, who, _ in engine.rows(skill, wanted())}, {}
    me = engine.profile(skill)
    for limit in holds(skill):
        got = []
        for p in pieces():
            key = event_pairs.bare(p["name"]), p["line"]
            own = p["name"] == me["name"]
            if p["source"] == "skills" and not own and not re.search(r"\byour\b|other skills|socketed|ordnance", p["line"], re.I):
                continue        # another skill's line about itself
            if p["limit"] == limit and (own or key in usable) and (own or meant(p["line"], limit, me, holds(skill)[limit])):
                got.append({**p, "class": usable.get(key, p["class"]), "own": own})
        out[limit] = sorted(got, key=order)
    return out


def meant(line: str, limit: str, me: dict, how: str = "") -> bool:
    """Whether a line that breaks a limit breaks it for this skill: "Warcries don't expend their Cooldown" is nothing to a Grenade."""
    kinds = {"Warcry": r"warcr", "Grenade": r"grenade", "Trap": r"\btraps?\b", "Curse": r"curse", "Totem": r"totem|ballista", "Crossbow": r"crossbow|bolts?\b|reload", "Mark": r"\bmarks?\b", "Banner": r"banner", "Minion": r"minion|companion", "Final Strike": r"final strikes?", "Shapeshift": r"shapeshift"}
    if re.search("ordnance|scrap", line, re.I) and not me["tags"] & {"Grenade", "Trap"} or re.search(r"\bthis skill", line, re.I):
        return False
    named = [k for k, word in kinds.items() if re.search(word, line, re.I)]
    if named and not any(k in me["tags"] or k.lower() in me["text"].lower()[:400] and k != "Minion" for k in named):
        return False
    if limit == "cost":
        what = re.search(r"charge|glory|infusion|ammunition|corpse|combo|rage", line, re.I)
        return not what or what[0].lower() in me["text"].lower()
    if limit == "how often something may happen":
        what = re.findall(r"totem|curse|companion|storm|orb|fissure|shade|\btrap|blade|bell|spirit|rune|crystal|elemental skills|^skills have", line, re.I)
        own = f"{how} {' '.join(me['tags'])} elemental skills skills have".lower()
        return bool(re.search(r"limit", line, re.I)) and not re.search("curse limit", line, re.I) and any(w.lower() in own for w in what)
    return True


def told(skill: str) -> str:
    """One skill: its limits, what breaks each, and what one press gives back."""
    me = engine.profile(skill)
    out = [f"# What holds {me['name']} back, and what breaks it", *engine.made(skill)]
    for limit, got in for_skill(skill).items():
        whole = [p for p in got if p["outright"]]
        out += [f"\n## {limit}: {holds(skill)[limit]}", *([said(p) + (f"  (only {p['class']})" if p["class"] else "") for p in spread(whole, 10)] or ["    nothing breaks it outright"])]
        if bent := [p for p in got if not p["outright"]]:
            out.append("    bend it: " + ", ".join(dict.fromkeys(event_pairs.bare(p["name"]) for p in bent[:12])))
    back = []
    for stat in engine.POOLS:
        for c in engine.top(skill, n=len(engine.STATS)):
            if c["stat"] == stat and c["loop"] >= engine.LITTLE:
                back.append((c["loop"], f"    {c['loop']:.0%} of {stat} on {c['class']}: " + "; ".join(f"{r[1]}: {r[2]} [{why}]" for share, why, r in c["returns"][:3] if share)
                             + (f". It deals damage through {', '.join(dict.fromkeys(event_pairs.bare(r[1]) for r in c['sides'].get('damage', [])[:3]))}" if c["sides"].get("damage") else "")))
    out += ["\n## What one press gives back of a whole pool, when you gather all of it", *([x for _, x in sorted(back, reverse=True)] or ["    nothing that can be counted from the text"]),
            "\nNow say it in plain words: what does one press do for you, and would that be absurd in any game? Then engine.py and a draft: a weak first number doesn't end an idea like this, a broken link in its text does."]
    return "\n".join(out)


@lru_cache(None)
def played() -> tuple[str, ...]:
    """The skills somebody can press: active, no buff that stays up, and known to the support check."""
    out = []
    for key, row in sorted(obtainable.gem_index().items()):
        if row["kind"] == "active" and not row["spirit_max"] and row["source"] in ("gem", "ascendancy"):
            try:
                engine.profile(key)
            except (SystemExit, KeyError, ValueError):
                continue
            out.append(key)
    return tuple(out)


def set_free(key: str) -> list[tuple[str, str, str, list[dict]]]:
    """(skill, limit, how it holds, what breaks it outright) for the real limits of one skill's own."""
    got = for_skill(key)
    return [(obtainable.gem_index()[key]["name"], limit, how, whole) for limit, how in holds(key).items() if limit != "cost"
            and (whole := [p for p in got[limit] if p["outright"] and "(small" not in p["name"] and not p["own"]])]


def price(source: str, name: str) -> str:
    """What the same piece takes: its lines that forbid, lose or lower something."""
    takes = [x for n, x in mechanic.lines()[source] if n == name and re.search(r"^(lose|cannot|no|you have no|you cannot) |\blose all\b|\d% (less|reduced)|doubled", x, re.I) and not SKIP.search(x)]
    return f" BUT {' / '.join(dict.fromkeys(takes))[:160]}" if takes else ""


def gives_back(key: str) -> list[tuple[float, str, str, str, str]]:
    """What one press of a skill gives back of a whole pool: (share, skill, pool, class or '', how), a class with what only it has added to what everybody has."""
    me, between, out = engine.profile(key), engine.chains(key, wanted()), []
    for stat in engine.POOLS:
        got = defaultdict(dict)
        for source, name, line, who, pressed in engine.rows(key, wanted()):
            if not pressed and re.search(r"recover|recoup|regenerat|gain", line, re.I) and engine.side(line, stat) == "returns":
                mine = {e: c for e, c in between.items() if c[3] in ("", who) or not who}
                share, why = engine.back(line, stat, me, mine)
                through = next((c[3] for e, c in mine.items() if c[3] and e in why), "")
                if share and share > got[who or through].get(name, (0,))[0]:
                    got[who or through][name] = share, f"{name}: {line} [{why}]{price(source, name)}"
        for who in got:
            pieces_ = {**got.get("", {}), **got[who]}
            total = sum(s for s, _ in pieces_.values())
            if total >= .05 and (not who or got[who]):
                out.append((total, me["name"], stat, who, " + ".join(text for _, text in sorted(pieces_.values(), reverse=True)[:3])))
    return out


def one(key: str) -> tuple[list, list]:
    return set_free(key), gives_back(key)


def every_skill() -> tuple[list, list]:
    """set_free and gives_back of every skill. One process a core: reading every line for every skill takes two minutes on one."""
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor() as pool:
        got = list(pool.map(one, played(), chunksize=4))
    return [x for free, _ in got for x in free], sorted((x for _, back in got for x in back), reverse=True)


def skills() -> str:
    out = ["# Skills whose own limit something takes away. Ask of each: what if this had never been limited?"]
    by = defaultdict(list)
    free, back = every_skill()
    for name, limit, how, whole in free:
        for p in whole:
            names = by[limit, re.sub(r" I+$", "", event_pairs.bare(p["name"])), p["class"], re.sub(r"\d+", "#", p["line"]) if p["source"] == "supports" else p["line"], p["source"]]
            if (said_ := f"{name} ({how.split(' between')[0]})") not in names:
                names.append(said_)
    for limit in LIMITS:
        rows = sorted(((k, v) for k, v in by.items() if k[0] == limit), key=lambda r: (not r[0][2], len(r[1])))
        if rows:
            out.append(f"\n## {limit}")
            out += [f"  {name}{f' (only {who})' if who and who not in name else ''} [{ref(source, name)}]: {line[:150]}\n      {len(names)}: {', '.join(names[:14])}{' ...' if len(names) > 14 else ''}" for (_, name, who, line, source), names in rows[:12]]
    out.append("\n## recovery: what one press gives back of a whole pool, when you gather all of it. Is it every press? A Heavy Stun or a Freeze comes only when its buildup is full")
    alike = defaultdict(list)
    for share, name, stat, who, how in back:
        alike[stat, who, re.sub(r"\[.*?\]", "", how)].append((share, name, how))
    out += [f"  {got[0][0]:.0%} of {stat}{f' (only {who})' if who else ''}: {', '.join(f'{name} {share:.0%}' for share, name, _ in got[:8])}{' ...' if len(got) > 8 else ''}\n      {got[0][2][:330]}"
            for (stat, who, _), got in sorted(alike.items(), key=lambda r: -r[1][0][0])[:25]]
    return "\n".join(out)


def scales(name: str, source: str) -> list[str]:
    """What else the same piece raises: its other lines that are about damage or a pool."""
    return [line for n, line in mechanic.lines()[source] if n == name and not SKIP.search(line) and re.search(r"damage|critical|speed|maximum (life|mana|energy|rage)|level of all|rarity", line, re.I) and not breaks(line)]


def twice() -> str:
    """Pieces under two limits, then pairs on one ascendancy."""
    by, per_class = defaultdict(dict), defaultdict(lambda: defaultdict(list))
    for p in pieces():
        if p["outright"] and p["source"] != "modifiers":
            by[p["source"], p["name"]].setdefault(p["limit"], p["line"])
            if p["class"]:
                per_class[p["class"]][p["limit"]].append(p)
    out = ["# One piece, two limits"]
    for (source, name), got in sorted(by.items(), key=lambda r: -len(r[1])):
        if len(got) > 1 and len(set(got.values())) > 1 or len(got) > 1 and source == "passives":
            out.append(f"  {name} [{ref(source, name)}]: " + " | ".join(f"{limit}: {line[:130]}" for limit, line in got.items()))
    out.append("\n# What each ascendancy breaks outright")
    for who in sorted(per_class):
        out.append(f"  {who}: " + "; ".join(f"{limit} ({', '.join(dict.fromkeys(event_pairs.bare(p['name']) for p in got))})" for limit, got in per_class[who].items()))
    out.append("\n# Breaks a limit and scales something from the same source")
    for (source, name), got in sorted(by.items()):
        if source in ("uniques", "passives") and "(small" not in name and (more := scales(name, source)):
            limit, line = next(iter(got.items()))
            out.append(f"  {name} [{ref(source, name)}]: {limit}: {line[:110]} | and: {more[0][:110]}")
    return "\n".join(out)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("limit", nargs="?", default="", help="one limit, such as \"cooldown\"")
    p.add_argument("--skill", help="what holds this skill back and what breaks it")
    p.add_argument("--skills", action="store_true", help="every skill whose own limit something takes away")
    p.add_argument("--twice", action="store_true", help="what breaks two limits at once")
    a = p.parse_args()
    if not tree_path.here():
        print("NOT COMPLETE: this copy has no passive tree yet (python tools/setup_toolkit.py)")
        return 1
    if a.skill and a.skill.lower() not in obtainable.gem_index():
        sys.exit(f"no skill called {a.skill!r}. {toolkit.DECIDE}")
    print(told(a.skill) if a.skill else skills() if a.skills else twice() if a.twice else the_map(a.limit))
    if not (a.limit or a.skill or a.skills or a.twice):
        print("\nNext: limits.py --skills (what a broken limit sets free), --twice (two at once), then --skill \"<name>\" for one and engine.py for what pays it.")
    return 0


if __name__ == "__main__":
    with toolkit.command():
        sys.exit(main())
