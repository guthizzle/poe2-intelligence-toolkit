#!/usr/bin/env python3
"""Everything about one skill that a build needs, on one page: its numbers, what it says, and what else in the game speaks its words.

  python tools/skill_brief.py "Cyclone"
  python tools/skill_brief.py "Cyclone" --word "Rage"      also look for another word

tools/task.py start build prints it for every skill the job names. It reads the 1.0 data in this repository, takes a second and
runs no PoB; damage by gem level comes from its files, when they are here.

"Speaks its words" means: the skill's text uses a game term few things use, such as "Blood Stance" or "Frozen", and the gems,
uniques and passives listed name the same term. That is where combinations are found. It is no proof that they work together,
nor a full list: a term most of the game uses (hits, duration, area) is left out, and so is what works without naming it.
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
import db  # noqa: E402
import find  # noqa: E402
import gem_page  # noqa: E402
import mana_fix  # noqa: E402
import obtainable  # noqa: E402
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
    head = f'\n\tname = "{name}",'
    text = next((t for f in sorted((mana_fix.POB / "src/Data/Skills").glob("act_*.lua")) if head in (t := f.read_text(encoding="utf-8"))), "")
    block = text.partition(head)[2].partition("\nskills[")[0]
    out, steps = [], []
    for n, row in re.findall(r"^\t\t\[(\d+)\] = \{(.*)", block.partition("\n\tstatSets = {")[0], re.M):
        mult, need = re.search(r"baseMultiplier = ([\d.]+)", row), re.search(r"levelRequirement = (\d+)", row)
        if int(n) in STEPS and (mult or int(n) == 1 and "SkillType.Attack]" in block):
            steps.append(f"{n}: {float(mult[1]) if mult else 1:.0%}" + (f" (from character level {need[1]})" if need and 1 < int(n) <= 20 else ""))
    if len(steps) > 1:
        out.append(f"Attack damage by gem level: {', '.join(steps)}")
    if slow := re.search(r'"movement_speed_\+%_final_while_performing_action", (-?\d+)', block):
        out.append(f"Your movement speed while using it: {int(slow[1]):+d}%")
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
            out["uniques"].append((u["name"], find.unique_text(u)))
    for n in tree_path.load_tree().values() if tree_path.TREE.exists() else ():  # a new copy has no PoB yet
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
    return "\n".join(line for line in out if line)


WEAPONS_NAME = re.compile(r"\b(?:this|your) (?:Weapon|Bow|Crossbow|Spear)\b|\bwith this\b", re.I)
SELDOM = {"Empowered"}   # conditions of a build that PoB leaves off, and no search switches on
UNREAD_TEXT = 200   # characters of one support's lines
DAMAGE_STAT = re.compile(r"damage|resistance|critical|penetrat|repeats|overload|cascade")
NO_DAMAGE_STAT = re.compile(r"damage_taken_from|ailment_threshold|armour_break|is_area_damage|duration_ms|area_of_effect|leech|stun_multiplier|show_overload")
NO_DAMAGE = re.compile(r"\btaken\b|\byou take\b|\brecover|\brecoup|\bregenerat|\bblock|\bon you\b|\bagainst you\b|\bprevented\b|\ballies\b|\bminion|\bflask|\bresistance|\brarity\b|\bcannot be\b|\bby an enemy\b|\bper dodge", re.I)


def unread(pob, name: str) -> list[tuple[str, list[str]]]:
    """Uniques with lines PoB can't use that may help this skill, the most fitting first: (name, those lines).

    A search that goes by PoB's number never finds these. A weapon counts when the skill can be used with it, another item when such
    a line names one of the skill's tags."""
    import gem_fit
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
        lines = list({re.sub(r"[\d.()-]+", "#", x): x for x in lines if x and not NO_DAMAGE.search(x) and (not other.search(x) or row["gem_type"] == "Attack" and "Attack" in x)}.values())
        points = [(sum(bool(t.search(x)) for t in tags) + (0.5 if weapon else 0) + (0.5 if WEAPONS_NAME.search(x) else 0), x) for x in lines]
        points = [p for p in points if p[0] >= 1 or weapon]
        if points:
            found.append((max(p for p, _ in points), u["name"], [x for _, x in points]))
    return [(n, lines) for _, n, lines in sorted(found, key=lambda f: (-f[0], f[1]))]


@lru_cache(None)
def uncounted() -> dict[str, str]:
    """{support: "" when PoB has no use for one of its stats about damage, else the condition it counts it under}, by PoB's own list of stats."""
    data, stat, out = mana_fix.POB / "src/Data", r'"([a-z0-9_+%\-]+)"', {}
    text = (data / "SkillStatMap.lua").read_text(encoding="utf-8")
    known = {m[1]: re.findall(r'type = "Condition", var = "(\w+)"', m[2]) for m in re.finditer(rf"^\s*\[{stat}\] = \{{(.*?)^\s*\}}", text, re.M | re.S)}
    known |= {x: [] for x in re.findall(rf"^\s*\[{stat}\]", text, re.M) if x not in known}
    for f in (data / "Skills").glob("sup_*.lua"):
        for block in f.read_text(encoding="utf-8").split('\nskills["')[1:]:
            has = {x for x, v in re.findall(rf"^\t+\{{ {stat}, (-?[\d.]+)", block, re.M) if float(v)} | set(re.findall(rf"^\t{{4,}}{stat},$", block, re.M))
            has = {x for x in has - set(re.findall(rf"\[{stat}\] = \{{", block)) if DAMAGE_STAT.search(x) and not NO_DAMAGE_STAT.search(x)}
            under = [c for x in has for c in known.get(x, []) if c in SELDOM]
            if (has - known.keys() or under) and (m := re.search(r'\n\tname = "([^"]+)"', block)):
                out[m[1]] = "" if has - known.keys() else under[0]
    return out


def uncounted_supports(name: str) -> list[str]:
    """Supports that work on this skill with a damage line PoB leaves out: a search by its number never picks one. Those with "more" come first."""
    import support_check
    if not mana_fix.POB.is_dir():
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


def skills_in(text: str) -> list[str]:
    """The active skills a sentence names, longest names first, so "Ice Shot" isn't also "Shot"."""
    out, left = [], f" {text.lower()} "
    for r in sorted((r for r in obtainable.gem_rows() if r["kind"] == "active" and r["source"] == "gem"), key=lambda r: -len(r["name"])):
        p = re.compile(rf"(?<![\w']){re.escape(r['name'].lower())}(?![\w'])")
        if p.search(left):
            out.append(r["name"])
            left = p.sub(" ", left)
    return out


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
