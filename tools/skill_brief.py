#!/usr/bin/env python3
"""Everything about one skill that a build needs, on one page: its numbers, what it says, and what else in the game speaks its words.

  python tools/skill_brief.py "Cyclone"
  python tools/skill_brief.py "Cyclone" --word "Rage"      also look for another word

tools/task.py start build prints it for every skill the job names. It reads the 1.0 data in this repository, takes a second and
runs no PoB; damage by gem level comes from its files, when they are here.

"Speaks its words" means: the skill's text uses a game term few things use, such as "Blood Stance" or "Frozen", and the gems,
uniques and passives listed name the same term. That is where combinations are found. It is no proof that they work together,
nor a full list: a term most of the game uses (hits, duration, area) is left out, and so is what works without naming it.

Its tags (Projectile, Grenade, Fire ...) lead to the rest: states that switch something on for such a skill, with what brings each about, and the uniques and
passives that name the most of its tags, the rarer a tag the higher. What they are worth on a build: tools/packages.py rank; tools/skill_test.py tries them on a skill.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blind  # noqa: E402
import conditions  # noqa: E402
import db  # noqa: E402
import game_index  # noqa: E402
import gem_fit  # noqa: E402
import gem_page  # noqa: E402
import obtainable  # noqa: E402
import pob_facts  # noqa: E402
import records  # noqa: E402
import tree_path  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COMMON = 90       # a term this many things name says nothing about one skill
SHOWN = 10        # names in one list
UNREAD = 14       # uniques PoB can't read, in one list
STEPS = (1, 5, 10, 15, 20, 25, 30, 40)   # gem levels shown
LINES = 24        # lines of the skill's own text
DEFINED = 170     # characters of a term's meaning
NUMBERS = (("Damage", "dmg_mult_max"), ("Attack speed", "attack_speed_mult"), ("Use time", "cast_time"), ("Critical chance", "crit_chance"),
           ("Cooldown", "cooldown"), ("Uses", "uses"), ("Cost", "cost_max"), ("Spirit", "spirit_max"))


def gem_text(file: str) -> str:
    return gem_page.text(Path(file).stem)


def in_pob(name: str) -> list[str]:
    """What the gem data leaves out: damage and character level for some gem levels, and the skill's own slowing while it is used."""
    s, out = pob_facts.skill(name, "act"), []
    if not s:
        return out
    steps = [f"{r['level']}: {r['damage'] if r['damage'] is not None else 1:.0%}" + (f" (from character level {r['needs']})" if r["needs"] is not None and 1 < r["level"] <= 20 else "")
             for r in s["levels"] if r["level"] in STEPS and (r["damage"] is not None or r["level"] == 1 and s["attack"])]
    if len(steps) > 1:
        out.append(f"Attack damage by gem level: {', '.join(steps)}")
    if s["slows"] is not None:
        out.append(f"Your movement speed while using it: {s['slows']:+d}%")
    return out


def said(row: dict) -> list[str]:
    """The skill's text at its last level: a heading for each part, then its lines."""
    text = gem_text(row["file"])
    levels = re.findall(r"^## Level (\d+)\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    body = levels[-1][1] if levels else ""
    quality = re.search(r"^## Quality.*?\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    out = [line for line in body.splitlines() if line.strip() and not line.startswith("- Undescribed")]
    if quality:
        out += ["*At 20% quality*", *(line for line in quality[1].splitlines() if line.startswith("- ") and "Undescribed" not in line)]
    return [re.sub(r"\s+/\s+", " ", line) for line in out]


@lru_cache(None)
def everything() -> dict[str, list[tuple[str, str]]]:
    """(name, text) of all gems, uniques and named passives of 1.0, by kind."""
    out: dict[str, list[tuple[str, str]]] = {"skills": [], "supports": [], "uniques": [], "passives": []}
    for r in obtainable.gem_rows():
        if not obtainable.gem_gone(r) and obtainable.gem_known(r):
            page = gem_text(r["file"])
            levels = [m.start() for m in re.finditer(r"^## Level", page, re.M)]
            out["supports" if r["kind"] == "support" else "skills"].append((r["name"], page[page.find("\n> "):levels[1] if len(levels) > 1 else None]))
    gone = obtainable.uniques()[1]
    for u in db.rows(ROOT / "data" / "uniques" / "uniques.jsonl"):
        if u["stats"] != "not-published" and u["name"].lower() not in gone:
            out["uniques"].append((u["name"], game_index.unique_text(u)))
    for n in tree_path.load_tree().values() if tree_path.here() else ():  # a new copy has no PoB yet
        if isinstance(n, dict) and tree_path.kind(n) in ("notable", "keystone") and n.get("name"):
            out["passives"].append((str(n["name"]), "\n".join(tree_path.stats(n))))
    return out


@lru_cache(None)
def terms() -> dict[str, str]:
    """Game term -> what the game says it means. Empty in a copy without the keyword table."""
    path = ROOT / "data" / "keywords" / "keywords.jsonl"
    if not path.exists():
        return {}
    return {k["term"]: k["text"] for k in db.rows(path) if len(k["term"]) > 3 and k["term"] != "Quality"}


def pattern(term: str) -> re.Pattern:
    stem = re.escape(re.sub(r"(ies|y|s)$", "", term) if len(term) > 5 else term)
    return re.compile(rf"\b{stem}(ies|y|s|es|ed|ing)?\b", re.I)


def naming(term: str) -> dict[str, list[str]]:
    """Kind -> names of what names this term."""
    p = pattern(term)
    return {kind: list(dict.fromkeys(name for name, text in rows if p.search(text))) for kind, rows in everything().items()}


def words_of(row: dict, extra: list[str]) -> list[tuple[str, dict[str, list[str]]]]:
    """The game terms in the skill's text that few things share, rarest first."""
    text = re.sub(r"`[^`]*`", "", gem_text(row["file"]))
    text = re.sub(r"\b(\w+) or (\w+) (\w+?)s\b", r"\1 \3 or \2 \3", text[text.find("\n> "):])  # "Blood or Sand Stances"
    stances = list(dict.fromkeys(re.findall(r"\b[A-Z][a-z]+ (?:Stance|Infusion)\b", text)))  # no term of their own; "Blood-Soaked" stands in for one
    extra = [*extra, *stances, *(t for t, means in terms().items() if any(s in means for s in stances))]
    found = []
    for t in [*extra, *(t for t in terms() if pattern(t).search(text) and t.lower() != row["name"].lower())]:
        got = {k: [n for n in v if n != row["name"]] for k, v in naming(t).items()}
        size = sum(len(v) for v in got.values())
        if t in extra or 0 < size <= COMMON:
            found.append((t, got, size))
    out, seen = [], set()
    for t, got, _ in sorted(found, key=lambda x: (x[0] not in extra, x[2])):
        same = json.dumps(got)
        if same not in seen:  # "Blood Stance" and "Stance" may name the same things
            seen.add(same)
            out.append((t, got))
    return out


OWN_HITS = {"Fire": {"enemy-ignited": "Ignite"}, "Cold": {"enemy-chilled": "Chill", "enemy-frozen": "Freeze"}, "Lightning": {"enemy-shocked": "Shock"}}      # what a skill's own hits can do to an enemy by its damage
STATES = 6        # states its tags lead to
SHORT = 80        # characters of one line in a list


def states_of(row: dict) -> list[str]:
    """The states that switch on most for a skill with these tags: what brings each about, and what it switches on."""
    if conditions.missing():
        return []
    tags, by, pays, called = frozenset(t.strip() for t in f"{row['tags']},{row['gem_type']}".split(",")), {}, {}, conditions.states()
    for side, into in (("enabler", by), ("payoff", pays)):
        for r in conditions.things(side):
            if r["does" if side == "enabler" else "line"] == "prevents" or r["kind"] == "modifier" or r["kind"] == "unique" and not r["obtainable"]:
                continue
            got = gem_fit.fits_line(r["line"], tags, row["weapons"] or "")
            if got is not None and (side == "enabler" or gem_fit.helps(r["line"])):
                into.setdefault(r["condition_id"], {}).setdefault(r["thing"], (len(got), r))
    own = {state: f"its own {t} hits, when they can {does}" for t in sorted(tags & OWN_HITS.keys()) for state, does in OWN_HITS[t].items()}
    out, seen = [], set()
    for state in sorted((by.keys() | own.keys()) & pays.keys(), key=lambda s: -sum(1 + 3 * n for n, _ in pays[s].values()))[:STATES]:
        does = [*([own[state]] if state in own else []), *(f"{thing}{f' ({share:.0%} of a boss fight, ' + row['basis'] + ')' if row else ''}" for share, row, thing in
                 sorted(((*conditions.share(state, [r["id"]], "boss"), thing) for thing, (_, r) in by.get(state, {}).items()), key=lambda x: (-x[0], x[2])) if share)]
        on = []
        for thing, (_, r) in sorted(pays[state].items(), key=lambda x: (-x[1][0], x[1][1]["kind"] == "passive" and " while " not in x[1][1]["line"], x[0])):
            if (plain := re.sub(r"[\d.()\u2014-]+", "#", r["line"])) not in seen and thing not in seen:      # the same line on ten small passives is one lead, and so is one that waits for any ailment
                seen |= {plain, thing}
                on.append(f"{thing} ({r['line'][:SHORT]})")
        out += [f"- {conditions.called(called[state])}: brought about by {', '.join(does[:4])}{f' and {len(does) - 4} more' if len(does) > 4 else ''}",
                *([f"  switches on: {'; '.join(on[:3])}{f'; and {len(on) - 3} more' if len(on) > 3 else ''}"] if on else ["  switches on what the states above do"])]
    return ["\nStates its tags lead to (an enabler is worth nothing without what it switches on; all of one: python tools/packages.py list <state>):", *out] if out else []


def by_tags(row: dict) -> list[str]:
    """The uniques and passives with a damage line for the most of its tags at once, a rare tag counting for more."""
    tags, found, often = frozenset(t.strip() for t in f"{row['tags']},{row['gem_type']}".split(",")), {"uniques": [], "passives": []}, {}
    for kind in found:
        for name, text in everything()[kind]:
            lines = [(got, x.strip("- ")) for x in re.split(r"\n| / ", text) if gem_fit.helps(x) and (got := gem_fit.fits_line(x, tags, row["weapons"] or ""))]
            if lines:
                found[kind].append((name, lines))
                for t in set().union(*(g for g, _ in lines)):
                    often[t] = often.get(t, 0) + 1
    out = []
    for kind, rows in found.items():
        rows = sorted(((max((sum(1 / often[t] for t in g), x) for g, x in lines), name) for name, lines in rows), key=lambda r: (-r[0][0], r[1]))
        out += [f"  {kind}: " + "; ".join(f"{name} ({x[:SHORT]})" for (_, x), name in rows[:SHOWN // 2 + 1])] if rows else []
    return ["\nWhat names the most of its tags (a lead, not proof):", *out] if out else []


def ladder(name: str) -> list[str]:
    """Which ascendancies use it most: the share of their ladder characters, on the newest day saved."""
    found = records.connect("meta").execute("""
        with day as (select save from meta_search where what = 'shares' and league = ? order by taken_at desc limit 1)
        select s.ascendancy, 100.0 * m.characters / s.characters share from meta_search s join day using (save) join meta_count m on m.save = s.save and m.line = s.line
        where m.kind = 'skills' and m.name = ? and s.ascendancy is not null and s.skill is null and share >= 1 order by share desc limit 5""",
        (db.game().execute("select name from trade_league where n = 1").fetchone()[0], name)).fetchall()
    return [f"{who} {share:.0f}%" for who, share in found]


def brief(name: str, extra: list[str] = ()) -> str:
    row = obtainable.gem_index()[name.lower()]
    numbers = [f"{label} {row[key]}" for label, key in NUMBERS if row[key]]
    out = [f"## {row['name']} ({row['gem_type']}; {row['tags']})", f"Used with: {row['weapons'] or 'any weapon'}. At level {row['max_level']}: {', '.join(numbers)}."]
    why = obtainable.check_gem(name)
    if why:
        out.append(f"{why[0]}: {why[1]}")
    about = re.search(r"^> (.*)$", gem_text(row["file"]), re.M)
    out += [about[1] if about else "", *in_pob(row["name"]), *said(row)[:LINES]]
    if who := () if blind.subject() else ladder(row["name"]):
        out.append(f"Used on the ladder by: {', '.join(who)} (share of the characters of each ascendancy)")
    out.append("\nWhat else names its rarer terms (a lead, not proof; read one with python tools/ask.py):")
    for term, got in words_of(row, list(extra)):
        out.append(f"- {term}: {terms().get(term, '').splitlines()[0][:DEFINED] if terms().get(term) else ''}")
        out += [f"  {kind}: {', '.join(names[:SHOWN])}{f' and {len(names) - SHOWN} more' if len(names) > SHOWN else ''}" for kind, names in got.items() if names]
    out += [*states_of(row), *by_tags(row)]
    return "\n".join(line for line in out if line)


WEAPONS_NAME = re.compile(r"\b(?:this|your) (?:Weapon|Bow|Crossbow|Spear)\b|\bwith this\b", re.I)
SELDOM = {"Empowered"}   # conditions of a build that PoB leaves off, and no search switches on
UNREAD_TEXT = 200   # characters of one support's lines
DAMAGE_STAT = re.compile(r"damage|resistance|critical|penetrat|repeats|overload|cascade")
NO_DAMAGE_STAT = re.compile(r"damage_taken_from|ailment_threshold|armour_break|is_area_damage|duration_ms|area_of_effect|leech|stun_multiplier|show_overload")


def unread(pob, name: str) -> list[tuple[str, list[str]]]:
    """Uniques with lines PoB can't use that may help this skill, the most fitting first: (name, those lines).

    A search that goes by PoB's number never finds these. A weapon counts when the skill can be used with it, another item when such
    a line names one of the skill's tags."""
    from pob_headless import PobError
    row, gone, found = obtainable.gem_index()[name.lower()], obtainable.uniques()[1], []
    tags = [pattern(re.sub(r"ing$", "", t.strip())) for t in f"{row['tags']},{row['gem_type']}".split(",") if t.strip() and t.strip() not in ("AoE", "Duration")]
    other = re.compile(r"\bSpells?\b" if row["gem_type"] == "Attack" else r"\bAttacks?\b|\b[Tt]his (?:Bow|Weapon|weapon|Crossbow)\b")   # the other kind of skill
    need = gem_fit.weapons(name)
    for u in db.rows(ROOT / "data" / "uniques" / "uniques.jsonl"):
        if u["stats"] == "not-published" or u["name"].lower() in gone:
            continue
        weapon = need and u["item_class"] in gem_fit.MARTIAL
        if weapon and not (gem_fit.fits(need, [u["item_class"]]) or gem_fit.fits(need, [u["item_class"]] * 2)):
            continue
        try:
            lines = pob.item_text(unique=u["name"])["unread"]
        except PobError:   # one PoB doesn't have at all
            lines = [*u["implicit"], *u["explicit"]] if weapon else []
        lines = list({re.sub(r"[\d.()-]+", "#", x): x for x in lines if x and not gem_fit.NO_DAMAGE.search(x) and (not other.search(x) or row["gem_type"] == "Attack" and "Attack" in x)}.values())
        points = [(sum(bool(t.search(x)) for t in tags) + (0.5 if weapon else 0) + (0.5 if WEAPONS_NAME.search(x) else 0), x) for x in lines]
        points = [p for p in points if p[0] >= 1 or weapon]
        if points:
            found.append((max(p for p, _ in points), u["name"], [x for _, x in points]))
    return [(n, lines) for _, n, lines in sorted(found, key=lambda f: (-f[0], f[1]))]


@lru_cache(None)
def uncounted() -> dict[str, str]:
    """{support: "" when PoB has no use for one of its stats about damage, else the condition it counts it under}, by PoB's own list of stats."""
    known, out = {r["stat"]: r["conditions"] for r in pob_facts.rows("counted")}, {}
    for s in pob_facts.rows("skills"):
        if s["kind"] != "sup" or not s["name"]:
            continue
        has = {x for x in s["stats"] if DAMAGE_STAT.search(x) and not NO_DAMAGE_STAT.search(x)}
        under = [c for x in sorted(has) for c in known.get(x, []) if c in SELDOM]
        if has - known.keys() or under:
            out[s["name"]] = "" if has - known.keys() else under[0]
    return out


def uncounted_supports(name: str) -> list[str]:
    """Supports that work on this skill with a damage line PoB leaves out: a search by its number never picks one. Those with "more" come first."""
    import support_check
    if not obtainable.POB.is_dir():
        return []
    rows, got = obtainable.gem_index(), []
    for s in support_check.fits(name):
        if s in uncounted() and s.lower() in rows and f"{s}I" not in uncounted():   # of Rage I to III only the last
            lines = [x[2:] for x in said(rows[s.lower()]) if x.startswith("- ")]
            under = uncounted()[s]
            note = f" (PoB counts it once the build's config has condition{under})" if under else ""
            got.append((not under, not re.search(r"\d% more [\w ]*(damage|critical)", " ".join(lines), re.I), f"- {s}{note}: {'; '.join(lines)[:UNREAD_TEXT]}"))
    return [f"\nSupports that work on {name} with a damage line PoB doesn't count by itself, so no search picks them for it ({len(got)}{', the likeliest first' if len(got) > UNREAD else ''}):",
            *(line for _, _, line in sorted(got)[:UNREAD])] if got else []


def unread_lines(pob, name: str) -> list[str]:
    """The same as text, for quick_build.py and the command line."""
    got, beside = unread(pob, name), uncounted_supports(name)
    if not got:
        return beside
    return [*beside, f"\nUniques with a line PoB can't use, so no search finds them (all {len(got)} that may fit {name}, the closest first):",
            *(f"- {n}: {'; '.join(lines[:3])}" for n, lines in got[:UNREAD]),
            "Read one with python tools/ask.py; type its line in as a modifier with a reason that names it, and wear it with \"item: <slot> = <unique>\"."]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("skill")
    ap.add_argument("--word", action="append", default=[], help="another game term to look for; may repeat")
    a = ap.parse_args()
    if a.skill.lower() not in obtainable.gem_index():
        print(f"{a.skill}: no gem of that name in data/skill-gems-1_0", file=sys.stderr)
        return 1
    print(brief(a.skill, a.word))
    from pob_headless import Pob, PobError
    try:
        with Pob() as pob:
            print("\n".join(unread_lines(pob, obtainable.gem_index()[a.skill.lower()]["name"])))
    except (PobError, OSError):   # a copy without PoB
        pass
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
