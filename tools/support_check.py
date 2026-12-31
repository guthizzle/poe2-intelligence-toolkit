#!/usr/bin/env python3
"""Support check: flag gems that don't exist in 1.0, and supports a skill cannot use.

The owner (2026-12-22): PoB contains many things that are not in the game. Every gem
in every loadout is checked against the harness gem data first
(tools/obtainable.py, which checks items and passives too); a removed gem fails.
Takes PoB .xml files and in-game .build files (.build: only that first check).

The owner (2026-12-21): Acts 1-2 put Chain I on Electrocuting Arrow, whose gem
says "Cannot Pierce" and "Cannot Chain". PoB does not stop you socketing a
blocked support and shows no change, so a support picked for its job (clear)
can do nothing at all. Run this on every PoB file before shipping it.

It reads the pinned PoB skill data (vendor/, or --pob-src),
finds each active skill's blocking stats (cannot_pierce,
base_projectiles_cannot_chain, projectiles_cannot_fork, ...,
number_of_projectiles_cannot_be_modified) and, for every enabled socket
group in every skill set, flags supports whose whole job is the blocked
mechanic:

  cannot pierce      Pierce supports
  cannot chain       Chain and Ricochet supports
  cannot fork        Fork
  cannot split       Split supports
  cannot return      Return supports
  fixed projectiles  supports that add projectiles (Scattershot, ...)
  wrong skill type   the support's own requireSkillTypes / excludeSkillTypes
                     (PoB's rule, the same one the game uses to grey a support
                     out) reject every active skill in the group. The owner
                     (2026-12-21) caught Fork on Rain of Arrows: Fork needs a
                     Projectile skill and excludes ProjectileNoCollision, and
                     Rain of Arrows has no Projectile type and does have
                     ProjectileNoCollision; its gem text never says "Cannot Fork".
                     A gem's hidden extra skills count too: Ancestral Cry is a
                     Warcry, but its Volcanic Steps is an Attack Slam, so attack
                     supports work on the gem (PoB's rule).

It also flags a lineage support in a loadout below the gem's level (almost
always 65; PoB has no requirement and lets it work). The owner (2026-12-22) was told
to put Doedre's Undoing, level 65, on a level 32 character. The loadout's level
is read from its title ("Levels 20-40 (lvl 40)"), else from the PoB file; an
unknown requirement counts as 65 (data/skill-gems-1_0/lineage-levels.tsv).

Usage:
  python tools/support_check.py <build.xml | in-game.build> [--pob-src DIR] [--json]
  python tools/support_check.py --fits "Spiral Volley"      every support that works on a skill

Exit code 1 when any removed gem or blocked support is found. Stdlib only.
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from functools import lru_cache

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import db  # noqa: E402
import obtainable  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SRC = str(obtainable.POB)

BLOCKS = {
    "cannot pierce": ("cannot_pierce", "projectiles_cannot_pierce"),
    "cannot chain": ("base_projectiles_cannot_chain", "projectiles_cannot_chain", "cannot_chain"),
    "cannot fork": ("projectiles_cannot_fork", "cannot_fork"),
    "cannot split": ("projectiles_cannot_split",),
    "cannot return": ("projectiles_cannot_return",),
    "fixed projectiles": ("number_of_projectiles_cannot_be_modified",),
}
NAME_RULES = {
    "cannot pierce": re.compile(r"^Pierce\b"),
    "cannot chain": re.compile(r"^(Chain|Ricochet)\b"),
    "cannot fork": re.compile(r"^Fork\b"),
    "cannot split": re.compile(r"^Split"),
    "cannot return": re.compile(r"^Return"),
}
PROJ_STATS = ("number_of_additional_projectiles", "base_number_of_projectiles")


def blocks(text):
    """Split a skills file into (name, block text, is_support)."""
    out = []
    for part in re.split(r'\nskills\["', text)[1:]:
        m = re.search(r'\n\s*name = "([^"]+)"', part)
        if not m:
            continue
        out.append((m.group(1), part, "support = true" in part))
    return out


TYPE_LIST = re.compile(r"(requireSkillTypes|excludeSkillTypes|skillTypes|minionSkillTypes|addSkillTypes) = \{([^}]*)\}")


def types(body):
    """The skill type lists of a skill block, in order (RPN for the support ones)."""
    out = {}
    for key, inner in TYPE_LIST.findall(body):
        if key in out:
            continue
        if key in ("skillTypes", "minionSkillTypes"):
            out[key] = set(re.findall(r"\[SkillType\.(\w+)\] = true", inner))
        else:
            out[key] = re.findall(r"SkillType\.(\w+)", inner)
    if re.search(r"\bignoreMinionTypes = true", body):
        out.pop("minionSkillTypes", None)
        out["ignoreMinionTypes"] = True
    return out


def matches(expr, have):
    """PoB's calcLib.doesTypeExpressionMatch: an RPN list with AND / OR / NOT."""
    stack = []
    for t in expr:
        if t == "OR" and len(stack) >= 2:
            b = stack.pop(); stack[-1] = stack[-1] or b
        elif t == "AND" and len(stack) >= 2:
            b = stack.pop(); stack[-1] = stack[-1] and b
        elif t == "NOT" and stack:
            stack[-1] = not stack[-1]
        else:
            stack.append(t in have)
    return any(stack)


def can_support(sup_types, act_types, added=()):
    """PoB's rule. A support that ignores minion types (Zarokh's Refrain) looks at what the skill itself is, not at what its minions do."""
    minions = set() if sup_types.get("ignoreMinionTypes") else set(act_types.get("minionSkillTypes", set()))
    have = set(act_types.get("skillTypes", set())) | minions | set(added)
    req, exc = sup_types.get("requireSkillTypes") or [], sup_types.get("excludeSkillTypes") or []
    if req and not matches(req, have):
        return False
    if exc and matches(exc, have):
        return False
    return True


TYPES = {}
EXTRA = {}  # gem name -> type lists of the hidden skills the same gem grants


def load_extra(src):
    """Fill EXTRA from Gems.lua additionalGrantedEffectIdN (e.g. Ancestral Cry's Volcanic Steps)."""
    by_id = {}
    d = os.path.join(src, "Data", "Skills")
    for fn in sorted(os.listdir(d)):
        if fn.endswith(".lua"):
            with open(os.path.join(d, fn), encoding="utf-8") as f:
                for part in re.split(r'^skills\["', f.read(), flags=re.M)[1:]:
                    by_id[part.split('"', 1)[0]] = types(part)
    with open(os.path.join(src, "Data", "Gems.lua"), encoding="utf-8") as f:
        for part in f.read().split('\n\t["Metadata/')[1:]:
            name = re.search(r'\n\t\tname = "([^"]*)"', part)
            ids = re.findall(r'additionalGrantedEffectId\d+ = "([^"]*)"', part)
            if name and ids:
                EXTRA.setdefault(name[1], []).extend(by_id[i] for i in ids if i in by_id)


@lru_cache(None)
def load(src):
    """({skill: what a support can do nothing to in it}, {support: its block}), read once."""
    active, support = {}, {}
    d = os.path.join(src, "Data", "Skills")
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".lua"):
            continue
        with open(os.path.join(d, fn), encoding="utf-8") as f:
            for name, body, is_sup in blocks(f.read()):
                TYPES.setdefault((name, is_sup), types(body))
                if is_sup:
                    support.setdefault(name, body)
                else:
                    stats = set(re.findall(r'"([a-z_+%]+)"', body))
                    got = {k for k, v in BLOCKS.items() if stats & set(v)}
                    active[name] = active.get(name, set()) | got
    load_extra(src)
    return active, support


def lineage_levels():
    """{lineage support: the character level it asks for}, 65 where nobody says."""
    return {name: 65 if level is None else level for name, level in db.game().execute("select name, level from lineage_level")}


def fits(skill, src=DEFAULT_SRC):
    """Every 1.0 support that works on this skill by PoB's own rule: a sorted list of names."""
    active, bodies = load(src)
    name = next((n for n in active if n.lower() == skill.lower() and n not in bodies), None)
    if not name:
        sys.exit(f"no skill gem is called {skill!r}")
    have = [TYPES[name, False], *EXTRA.get(name, [])]
    return [s for s in obtainable.allowed("supports") if (s, True) in TYPES and any(can_support(TYPES[s, True], t) for t in have)
            and not blocked_by(s, bodies[s], active[name])]


def print_fits(skill, src):
    names, lineage = fits(skill, src), lineage_levels()
    tiers = {}
    for s in names:
        if s not in lineage:
            family, _, tier = s.rpartition(" ")
            tiers.setdefault(family if re.fullmatch("[IVX]+", tier) else s, []).append(tier if re.fullmatch("[IVX]+", tier) else "")
    print(f"{len(names)} supports of 1.0 work on {skill}, by PoB's rule. Working isn't helping: judge each by the job it does.")
    print("; ".join("; ".join([family] * ("" in t) + [f"{family} {'/'.join(x for x in t if x)}"] * any(t)) for family, t in sorted(tiers.items())))
    print(f"Lineage ({sum(s in lineage for s in names)}): " + "; ".join(f"{s} (level {lineage[s]})" for s in names if s in lineage))


def loadout_level(title, build_level):
    m = re.search(r"\b(?:lvl|level|L)\s*(\d+)", title or "")
    return int(m.group(1)) if m else build_level


def blocked_by(sup, body, rules):
    hits = []
    for rule in rules:
        if rule == "fixed projectiles":
            if any(s in body for s in PROJ_STATS):
                hits.append(rule)
        elif NAME_RULES[rule].search(sup):
            hits.append(rule)
    return hits


def check(path, active, support):
    root = ET.parse(path).getroot()
    found = []
    lineage = lineage_levels()
    b = root.find("Build")
    build_level = int((b.get("level") if b is not None else None) or 100)
    for ss in root.iter("SkillSet"):
        title = ss.get("title") or "Default"
        level = loadout_level(title, build_level)
        for g in ss.findall("Skill"):
            if g.get("enabled") == "false":
                continue
            gems = [x for x in g.findall("Gem") if x.get("enabled") != "false"]
            names = [x.get("nameSpec") or "" for x in gems]
            acts = [n for n in names if n in active and n not in support]
            sups = [n for n in names if n in support]
            for s in names:
                if lineage.get(s, 0) > level:
                    found.append({"loadout": title, "skill": "/".join(acts), "support": s,
                                  "blocked": [f"requires level {lineage[s]}, loadout is level {level}"]})
            for a in acts:
                rules = active.get(a) or set()
                for s in sups:
                    hits = blocked_by(s, support[s], rules)
                    if hits:
                        found.append({"loadout": title, "skill": a, "support": s, "blocked": hits})
            added = [t for s in sups for t in TYPES.get((s, True), {}).get("addSkillTypes", [])]
            # A support that grants its own skill (Doedre's Undoing -> Dark Consequences)
            # lets the other supports in the link work on that skill. Ladder characters
            # link Controlled Destruction and Chaos Attunement to such curses.
            granted = [t for s in sups for t in EXTRA.get(s, [])]
            for s in sups:
                st = TYPES.get((s, True), {})
                if acts and not any(can_support(st, t, added) for a in acts
                                    for t in [TYPES.get((a, False), {})] + EXTRA.get(a, []) + granted):
                    if not any(f["support"] == s and f["loadout"] == title for f in found):
                        found.append({"loadout": title, "skill": "/".join(acts), "support": s,
                                      "blocked": ["wrong skill type"]})
    return found


def removed(path):
    """Gems in the file that 1.0 doesn't have, and gems the harness has no data on."""
    return [{"loadout": ", ".join(sorted(where)), "gem": name, "level": level, "why": why}
            for (level, _, name, why), where in sorted(obtainable.check_file(path, gems_only=True).items())]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("build", nargs="?")
    ap.add_argument("--fits", metavar="SKILL", help="list every support that works on this skill")
    ap.add_argument("--pob-src", default=DEFAULT_SRC)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not os.path.isdir(os.path.join(a.pob_src, "Data", "Skills")):
        sys.exit(f"PoB skill data not found under {a.pob_src} (python tools/pob_sync.py)")
    if a.fits:
        return print_fits(a.fits, a.pob_src)
    if not a.build:
        ap.error("give a build, or --fits \"<skill>\"")
    gems = removed(a.build)
    gone = [g for g in gems if g["level"] == "FAIL"]
    found = [] if a.build.endswith(".build") else check(a.build, *load(a.pob_src))
    if a.json:
        print(json.dumps(gems + found, indent=1))
    else:
        for f in found:
            print(f"{f['loadout']}: {f['support']} on {f['skill']} does nothing ({', '.join(f['blocked'])})")
        for g in gems:
            print(f"{g['loadout']}: {g['gem']}: {g['why']}{'' if g['level'] == 'FAIL' else ' (unconfirmed)'}")
        print("OK: every gem exists, no blocked supports" if not (found or gone)
              else f"FAIL: {len(gone)} gem(s) not in 1.0, {len(found)} blocked support(s)")
    sys.exit(1 if found or gone else 0)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
