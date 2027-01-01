#!/usr/bin/env python3
"""A quick look at what a skill can do in 1.0: real gear from saved builds, every support, and every unique, side by side.

  python tools/skill_test.py "Ice Strike"                       starts from the saved endgame builds that suit it best
  python tools/skill_test.py "Ice Strike" "Boneshatter" "Sunder"  one after another, with a table of them at the end
  python tools/skill_test.py "Ice Strike" "Sunder" --at 45       in the gear saved builds wear around level 45, for the campaign or early maps
  python tools/skill_test.py "Ice Strike" "Sunder" --at 80 --no-uniques      ranks many skills faster
  python tools/skill_test.py "Ice Strike" --donor build.xml --loadout "Full juice (lvl 95)"
  python tools/skill_test.py "Sunder" --inside "Ancestral Warrior Totem"          a skill something else uses
  python tools/skill_test.py "Ice Strike" --keep start.xml      also writes the best one as a build file to go on from

Each saved endgame loadout lends its gear, its tree and the buffs that Spirit keeps up, which the result names. Its own main skill, its other buttons, its
hand-typed modifiers and all its settings stay out: the enemy is PoB's Pinnacle boss with that boss's own resistances, not shocked, withered or broken
by anything but the skill and those buffs. When fewer than three hold a weapon the skill can use, the others get one: a saved build's, or a rare made up in PoB (a Sceptre for a
minion skill). A skill that an ascendancy grants (Hollow Resonance) is tried on that ascendancy, with only the points to it. The skill goes into each, the best few get their supports searched, then every unique is tried in its slot, one at a time
and then together. Last, the best one gets every enabler: what brings a state about (Surrounded, Shocked, Low Life), a curse, or what the skill's own hits do, with what that switches on,
each at the share of a fight the state holds (tools/packages.py; the table ranks by it). About two minutes a skill. Several in one call share the machine properly; calls beside each other only wait for one another.
To rate a skill beside a build you have, such as a map skill, use tools/try_out.py "skill: +<skill>, <supports>".

It never says a skill is bad. What PoB takes for granted and the skill's text doesn't give away (Glory, a target to cull, mana, damage of a second part) is said under CAREFUL. The tree and the rare items still belong to another skill, and combinations with other skills'
damage and jewels aren't tried, so the number is a start and not what the skill can reach. Quote it only with the line the
tool prints beside it. Next steps for a skill worth more: tools/tree_weights.py for the tree, then tools/task.py finish build.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
import job_guide  # noqa: E402
import affix_check  # noqa: E402
import blind  # noqa: E402
import build_view  # noqa: E402
import db  # noqa: E402
import gem_page  # noqa: E402
import make_build  # noqa: E402
import mana_fix  # noqa: E402
import metrics  # noqa: E402
import obtainable  # noqa: E402
import pob_facts  # noqa: E402
import prices  # noqa: E402
import tree_path  # noqa: E402
import tree_weights  # noqa: E402
from pob_headless import Pob, PobError, level_in  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CORES = min(os.cpu_count() or 2, 6)
ENDGAME = 90
NEAR = 6         # levels a loadout may be away from --at
ROUGH = 12       # saved builds that lend their gear in a rough ranking
PARTS = 3        # a skill's parts tried, such as a projectile and its explosion
SHOWN = 5        # rows of a list
LINKS = 5        # support slots
DEEP = 3         # loadouts that get the full search
SLOTS = {"Body Armours": ["Body Armour"], "Helmets": ["Helmet"], "Gloves": ["Gloves"], "Boots": ["Boots"], "Socketless Boots": ["Boots"],
         "Belts": ["Belt"], "Amulets": ["Amulet"], "Rings": ["Ring 1", "Ring 2"],
         "Quivers": ["Weapon 2"], "Foci": ["Weapon 2"], "Bucklers": ["Weapon 2"], "Targes": ["Weapon 2"], "Crest Shields": ["Weapon 2"],
         "Tower Shields": ["Weapon 2"]}
TWO_HANDS = {"Bow", "Crossbow", "Staff", "Quarterstaff", "Warstaff", "Two Hand Mace", "Two Hand Sword", "Two Hand Axe", "Talisman",  # PoB's names
             "Bows", "Crossbows", "Staves", "Quarterstaves", "Two Hand Maces", "Two Hand Swords", "Two Hand Axes", "Traps", "Talismans"}        # the library's
GLANCE_S = 300   # the longest the look at enablers may take
WORTH = 1        # percent: a smaller gain isn't worth a slot
LIFE = 0.3       # what 1% of effective life counts for beside 1% of damage, as in tools/tree_weights.py
TREE = "the tree"   # the name of typed lines that stand for a tree another class can't take
NO_SETS = {key: [] for key in make_build.SETS.values()}   # another class's tree has no passives of one weapon set yet
BOSS = {"enemyIsBoss": "Pinnacle", "conditionHitRecently": True, "conditionUsedSkillRecently": True, "multiplierNearbyEnemies": 1, "multiplierNearbyRareOrUniqueEnemies": 1,
        "sigilOfPowerStages": 0}     # what is true of any skill used on one boss
OWN_KIND = {"Attack": "conditionAttackedRecently", "Spell": "conditionCastSpellRecently"}
STAYS = re.compile(r"quest|resistancePenalty$")      # settings that are the character's own: what its quests gave
PLAIN = {"Punch", "Bow Shot", "Crossbow Shot", "Mace Strike", "Quarterstaff Strike", "Spear Stab", "Spear Throw", "Dagger Stab", "Sword Slash", "Maul", "Shred", "Parry"}   # what PoB counts once a skill can't be used
UNSURE = re.compile(r"^Vs |-(Infused|Enhanced|Charged)$|Empowered|Enraged|Perfect|Readied|Ambushing|Stealth|Improved|Third|Fourth|Final")   # a stat set for some uses or enemies only
CATCH = {   # words of a gem's text -> what PoB counts all the same
    r"Requires (\d+) Glory|maximum Glory": "it needs {0} Glory for each use, and PoB counts it as fast as it can be used: work out how often the build has that",
    r"Requires (\d+) (\w+) Charges? to use": "each use needs {0} {1} Charge, which PoB takes as there",
    r"Cull threshold|Low Life": "its text speaks of an enemy at the Cull threshold or on Low Life, and PoB counts it on a healthy boss",
    r"(?:Consume|Target|Cause|devour|explod\w+) (?:a |nearby )?Corpses?|of\W+Corpse's": "it works on corpses, and a lone boss leaves none"}
GIANT = "Giant's Blood"   # holds a two-handed weapon in one hand
BASES = 8        # of a weapon tried when a rare has to be made up
PER_SLOT = 4     # uniques per slot tried together
FIGHT = 30          # seconds a boss fight takes when it is judged whether mana lasts
NOT_WORN = {"Jewels", "Charms", "Tablet", "Relics", "Mana Flasks", "Life Flasks", ""}  # everything else is a weapon


def donors(at: int = 0) -> list[tuple[Path, str]]:
    """(file, loadout) of every endgame loadout among the saved builds, or of every one near level `at`; a copy with none yet starts from the examples.
    A blind job gets none of a build that has the job's skill in it: its gear is what somebody else worked out for that skill."""
    import xml.etree.ElementTree as ET

    from harness.components import builds

    who = blind.subject()

    def endgame(files: list[Path]) -> list[tuple[Path, str]]:
        out = []
        for f in files:
            try:
                root = ET.parse(f).getroot()
            except (ET.ParseError, OSError):
                continue
            if any(blind.about(g.get("nameSpec") or "", who) for g in root.iter("Gem")):
                continue
            titles = [s.get("title") or "" for s in root.iterfind("Tree/Spec")]
            out += [(f, t) for t in titles if ((level_in(t) or 0) >= ENDGAME if not at else abs((level_in(t) or -99) - at) <= NEAR)]
        return out

    return endgame([f.path for f in builds.all_files(builds.places()[0])]) or endgame(sorted((ROOT / "examples").glob("*.xml")))


def gem_level_at(skill: str, level: int) -> int:
    """The highest gem level a character of this level can use."""
    s = pob_facts.skill(skill)
    return max((r["level"] for r in (s["levels"] if s else ()) if r["needs"] is not None and r["level"] <= 20 and r["needs"] <= level), default=1)


def alone(skill: str, inside: str | None) -> str:
    """Why this skill can't be tried like this: a gem that only uses another skill does nothing by itself."""
    row = obtainable.gem_index().get((inside or skill).lower()) or {}
    if inside:
        return "" if row.get("kind") == "meta" else f"--inside takes a gem that uses other skills, and {inside} isn't one"
    if re.search(r"\buses? (a )?socketed", gem_text(row), re.I) and row.get("kind") == "meta":
        return f"{skill} only uses a skill put in it. Name that skill first: \"<skill>\" --inside \"{skill}\""
    return ""


def gem_text(row: dict) -> str:
    return gem_page.text(Path(row.get("file") or "").stem)


def in_hand(pob: Pob, now: dict) -> str:
    """" Swap" when the main skill is used with the second weapon set, else "": the damage falls most without the weapon it uses. now: the loadout's own numbers."""
    worn = {i["slot"] for i in pob.view()["items"]}
    if "Weapon 1 Swap" not in worn:
        return ""
    left = {s: pob.swap(items=[{"slot": s, "raw": ""}])["dps"] if s in worn else now["dps"] for s in ("Weapon 1", "Weapon 1 Swap")}
    return " Swap" if left["Weapon 1 Swap"] < left["Weapon 1"] else ""


def weapon_kind(raw) -> str:
    """The game's name for what kind of weapon this item text is ("Two Hand Mace"), '' for no item or one it can't read."""
    return affix_check.base_facts().get(affix_check.base_name(raw.strip().splitlines()) or "", ("",))[0] if isinstance(raw, str) and raw.strip() else ""


def two_in_one_hand(x: dict) -> bool:
    """Whether this loadout has Giant's Blood, from a passive or from an item such as Treefingers."""
    return GIANT in [make_build.tree_data()["nodes"][i].get("name") if isinstance(i, int) else i for i in x["passives"]] \
        or any(re.search(r"^(?:\{[^}]*\})*Giant's Blood$", i if isinstance(i, str) else "", re.M) for i in x["items"].values())


def wear(plan: dict, change: list[dict]) -> dict:
    """The plan with these items on: [{"slot", "raw"}], "" for an empty slot. The skills an item that went had granted go too, all but the main one."""
    plan = copy.deepcopy(plan)
    x = plan["loadouts"][0]
    for c in change:
        x["items"].pop(c["slot"], None)
        if c["raw"]:
            x["items"][c["slot"]] = c["raw"]
    slots = {c["slot"] for c in change}
    x["skills"] = [g for i, g in enumerate(x["skills"]) if not i or (g.get("from") or "").removesuffix(" attack") not in slots]
    return plan


def weapons_for(skill: str) -> list[str]:
    """The kinds of weapon a skill needs, as the game names them; [] when any will do. A minion skill is given a Sceptre to be tried with."""
    row = obtainable.gem_index().get(skill.lower()) or {}
    named = [{"Quarterstaff": "Warstaff"}.get(w.strip(), w.strip()) for w in (row.get("weapons") or "").split(",") if w.strip()]
    if named and named[0].startswith("Any"):
        named = ["Warstaff", "Two Hand Mace", "Two Hand Sword", "Two Hand Axe", "Spear", "Dagger", "Claw", "Flail", "One Hand Mace", "One Hand Sword", "One Hand Axe"]
    return named or (["Sceptre"] if row.get("gem_type") == "Minion" else [])


def can_hold(plan: dict, kinds: list[str]) -> bool:
    """Whether this build may use a skill that needs one of these kinds of weapon. One without a weapon may: a passive can make bare hands count as one."""
    items = plan["loadouts"][0]["items"]
    held_now = [weapon_kind(raw) for slot, raw in items.items() if slot.startswith("Weapon ")]
    return not kinds or not items.get("Weapon 1") or any(k in kinds for k in held_now)


def turned_round(plan: dict, kinds: list[str]) -> dict:
    """The plan with its two weapon sets changed about, when only the second holds a weapon the skill can use: the draft puts the skill in the first."""
    x = plan["loadouts"][0]
    if weapon_kind(x["items"].get("Weapon 1")) in kinds or weapon_kind(x["items"].get("Weapon 1 Swap")) not in kinds:
        return plan
    plan = copy.deepcopy(plan)
    x = plan["loadouts"][0]
    for a, b in (("Weapon 1", "Weapon 1 Swap"), ("Weapon 2", "Weapon 2 Swap")):
        first, second = x["items"].pop(a, None), x["items"].pop(b, None)
        x["items"] |= {k: raw for k, raw in ((a, second), (b, first)) if raw}
    one, two = make_build.SETS.values()
    x[one], x[two] = x.get(two, []), x.get(one, [])
    for g in x["skills"]:
        if g.get("weapon_set"):
            g["weapon_set"] = 3 - g["weapon_set"]
        if re.match(r"Weapon [12]", g.get("from") or ""):
            g["from"] = g["from"].replace(" Swap", "") if " Swap" in g["from"] else re.sub(r"^(Weapon [12])", r"\1 Swap", g["from"])
    x.pop("active_weapon_set", None)
    return plan


def lent_weapons(plans: list[dict], kinds: list[str]) -> dict[str, list[dict]]:
    """{kind: the change that puts on what a saved build holds of it}, from the builds of the highest level first."""
    out: dict[str, list[dict]] = {}
    for plan in sorted(plans, key=lambda p: -(level_in(p["loadouts"][0]["name"]) or 0)):
        items = turned_round(plan, kinds)["loadouts"][0]["items"]
        kind, other = weapon_kind(items.get("Weapon 1")), items.get("Weapon 2", "")
        if kind in kinds and kind not in out:
            pair = other if not (kind in TWO_HANDS and weapon_kind(other) in TWO_HANDS) else ""   # two big ones need Giant's Blood, which the taker may lack
            out[kind] = [{"slot": "Weapon 1", "raw": items["Weapon 1"]}, {"slot": "Weapon 2", "raw": pair}]
    return out


def made_weapon(crew: Crew, plan: dict, file: Path, kind: str, level: int = 0) -> str:
    """A rare of this kind for the build, when no saved one holds such a weapon: the base and the modifiers that do most for the skill in
    PoB, one at a time, middle rolls, for a character of the plan's level or the one given. '' when nothing of the kind helps the skill."""
    import gear_search

    title = plan["loadouts"][0]["name"]
    level = level or level_in(title) or ENDGAME
    pool = gear_search.Rares(min(82, level + 1))
    file.write_text(make_build.compose(wear(plan, [{"slot": s, "raw": ""} for s in ("Weapon 1", "Weapon 2")]), crew.pobs[0], []), encoding="utf-8")
    base = crew.all(lambda p: (p.load(file), p.loadout(title, level))[1]["base"])[0]
    tops = sorted((b for b in pool.bases.values() if b["item_class"] == kind and b["drop_level"] <= level and pool.families.get(b["mod_pool"])), key=lambda b: -b["drop_level"])[:BASES]
    shells = []
    for b in tops:
        try:
            shells.append((b, gear_search.shell(crew.pobs[0], b["name"], (), "")))
        except PobError:
            continue

    def best(texts: list[str]) -> tuple[float, int]:
        got = crew.swaps([{"items": [{"slot": "Weapon 1", "raw": t}]} for t in texts])
        return max(((m["dps"] + m["ehp"] / 1e6 if m else -1.0), -i) for i, m in enumerate(got))
    if not shells:
        return ""
    now, at = best([t for _, t in shells])
    (b, text), mods = shells[-at], []
    while True:
        fits = [m for m in pool.families[b["mod_pool"]] if sum(x["generation_type"] == m["generation_type"] for x in mods) < 3 and not {g for x in mods for g in x["groups"]} & set(m["groups"])]
        worth, at = best([text + "\n" + "\n".join(gear_search.rolled(m["text"])) for m in fits]) if fits else (0, 0)
        if worth <= now:
            return text if now > base["dps"] + base["ehp"] / 1e6 else ""
        now, text, mods = worth, text + "\n" + "\n".join(gear_search.rolled(fits[-at]["text"])), [*mods, fits[-at]]


def giver_of(skill: str) -> tuple[str, str] | None:
    """(the passive, its ascendancy or '') that grants this skill, for one no gem gives."""
    if (obtainable.gem_index().get(skill.lower()) or {}).get("source") == "gem":
        return None
    line = f"grants skill: {skill.lower()}"
    grants = lambda lines: any(re.sub(r"level \S+ ", "", s.lower()) == line for s in lines)
    for n in make_build.tree_data()["nodes"].values():
        if isinstance(n, dict) and n.get("name"):
            for x in (n, *(n["options"].values() if isinstance(n.get("options"), dict) else ())):   # a passive with a choice is taken by the choice's name
                if x.get("name") and grants(tree_path.stats(x)):
                    return str(x["name"]), n.get("ascendancyName") or ""
    return None


def with_loadout(plan: dict, **changes) -> dict:
    return {**plan, "loadouts": [{**plan["loadouts"][0], **changes}]}


def rewarded(passives: list, level: int) -> list:
    """The campaign rewards among these passives, with the usual ones where a saved build leaves some out."""
    nodes = make_build.tree_data()["nodes"]
    choices = [{s for name in tree_path.options(n).values() for s in (name.split(":")[0], name)} for n in nodes.values() if isinstance(n, dict) and n.get("isQuestReward") and n.get("options")]
    have = [i for i in passives if any(i in c for c in choices) or isinstance(i, int) and nodes[i].get("isQuestReward") and not nodes[i].get("options")]
    return have + [i for i in make_build.rewards(level) if i not in have and not any(i in c and c & set(have) for c in choices)]


def without_tree(plan: dict) -> dict:
    """The plan with its passives' text typed in, so that any class can wear the same tree."""
    x, nodes = plan["loadouts"][0], make_build.tree_data()["nodes"]
    mine = [*x["passives"], *x.get(make_build.SETS[x.get("active_weapon_set", 1)], [])]
    lines = [s for i in mine if isinstance(i, int) and not nodes[i].get("ascendancyName") and not nodes[i].get("isQuestReward") for s in tree_path.stats(nodes[i]) if "to any Attribute" not in s]
    lines += [f"+{5 * len(v)} to {k.capitalize()}" for k, v in x["attributes"].items() if isinstance(v, list) and v]
    return with_loadout(plan, passives=rewarded(x["passives"], level_in(x["name"])), **NO_SETS, attributes={}, jewels={}, custom={**x["custom"], TREE: "\n".join(lines)},
                        skills=[g for g in x["skills"] if g.get("from") in (None, *x["items"])])


def with_giver(plan: dict, giver: tuple[str, str]) -> dict:
    """The plan with the passive that grants the skill, and of its ascendancy only the way there. A build of another ascendancy lends its gear, and
    its tree as typed lines: nothing says yet which way this class would take."""
    name, asc = giver
    nodes = make_build.tree_data()["nodes"]
    if asc and plan["ascendancy"] != asc:
        cls = next(c["name"] for c in make_build.tree_data()["classes"].values() for a in c["ascendancies"].values() if isinstance(a, dict) and a.get("name") == asc)
        plan = {**without_tree(plan), "class": cls, "ascendancy": asc}
    plan = copy.deepcopy(plan)
    x = plan["loadouts"][0]
    if asc:
        gone = {n.get("name") for n in nodes.values() if isinstance(n, dict) and n.get("ascendancyName") == asc}
        x["passives"] = [i for i in x["passives"] if not (isinstance(i, int) and nodes[i].get("ascendancyName"))]
        x["skills"] = [g for g in x["skills"] if g.get("from") not in gone]
    x["passives"] = [*x["passives"], name]
    return plan


def second_weapon(plan: dict, skill: str) -> tuple[dict, str] | None:
    """(the plan with a copy of its weapon in the other hand, what holds it there), for a skill whose text says what it does with two.
    None when it says nothing, a weapon is there already, or no hand can hold it. Whatever else the other hand held goes."""
    x = plan["loadouts"][0]
    raw, other = x["items"].get("Weapon 1"), x["items"].get("Weapon 2")
    if not isinstance(raw, str) or "Dual Wield" not in gem_text(obtainable.gem_index().get(skill.lower()) or {}):
        return None
    first, second = weapon_kind(raw), weapon_kind(other)
    if not re.match("(One|Two) Hand (Sword|Mace|Axe)|Dagger|Claw", first) or re.match("One Hand|Two Hand|Dagger|Claw", second):
        return None
    plan, by = copy.deepcopy(plan), ""
    x = plan["loadouts"][0]
    if first in TWO_HANDS:
        by = GIANT
        if not two_in_one_hand(x):
            x["passives"] = [*x["passives"], by]
    x["items"]["Weapon 2"] = raw
    return plan, by


def catches(skill: str) -> list[str]:
    """What the skill's own text asks for that PoB counts as given."""
    text, out = re.sub(r"\s*\n- |\s+", " ", gem_text(obtainable.gem_index().get(skill.lower()) or {}).partition("## Level 1\n")[0].partition("\n> ")[2]
                      + " " + gem_text(obtainable.gem_index().get(skill.lower()) or {}).partition("## Level 1\n")[2].partition("\n## ")[0]), []
    for words, said in CATCH.items():
        found = [m for m in re.finditer(words, text, re.I)]
        if found:
            best = max(found, key=lambda m: sum(g is not None for g in m.groups()))
            out.append(said.format(*(g or "full" for g in best.groups())))
    return out


def kept_up(group: dict) -> bool:
    """Whether a group of the donor is a buff that Spirit keeps up, or one that worn gear and passives bring by themselves."""
    row = obtainable.gem_index().get(name_of_group(group).lower()) or {}
    return bool(group.get("from") or row.get("spirit_1") or "Persistent" in (row.get("tags") or ""))


def staged(skill: str, stages: int) -> str:
    """What to say when a skill has stages and nobody said how many count."""
    tags = (obtainable.gem_index().get(skill.lower()) or {}).get("tags", "")
    return f"{skill} has stages, and PoB may count only one of them: --stages <n> counts more." if "Staged" in tags and not stages else ""


def name_of_group(group: dict) -> str:
    return group["gems"][0] if isinstance(group["gems"][0], str) else group["gems"][0]["name"]


def held(gems: list) -> int:
    """How many gems at the front of a group are skills, such as a slam and the totem that uses it. The rest are supports."""
    names = [g if isinstance(g, str) else g["name"] for g in gems]
    return next((i for i, n in enumerate(names) if i and (obtainable.gem_index().get(n.lower()) or {}).get("kind") == "support"), len(names))


def drafted(plan: dict, skill: str, part: int, level: int, quality: int, inside: str | None = None, stat_set: int = 0, stages: int = 0) -> dict:
    """The donor's gear, tree and lasting buffs with this skill, against a boss we set ourselves: nothing typed by hand and none of its settings.
    stages: how many of its stages count."""
    plan, giver = copy.deepcopy(plan), giver_of(skill)
    x = plan["loadouts"][0]
    x["custom"] = {k: v for k, v in x["custom"].items() if k == TREE}
    if (obtainable.gem_index().get(skill.lower()) or {}).get("weapons") == "Unarmed":
        x["items"] = {k: v for k, v in x["items"].items() if k not in ("Weapon 1", "Weapon 2")}
    kind = OWN_KIND.get((obtainable.gem_index().get(skill.lower()) or {}).get("gem_type", ""))
    x["config"] = {k: v for k, v in x["config"].items() if STAYS.match(k)} | BOSS | ({kind: True} if kind else {})
    kept = [{**g, "full_dps": False} for g in x["skills"][1:] if (not g.get("full_dps") or g.get("from")) and kept_up(g) and not (giver and g.get("from") == giver[0])]
    x["skills"] = [{"gems": [{"name": skill, "level": level, "quality": quality, "stages": stages} if stages else skill, *([{"name": inside, "level": level, "quality": quality}] if inside else [])], "level": level, "quality": quality, "part": part, "full_dps": True, **({"from": giver[0]} if giver else {}), **({"stat_set": stat_set} if stat_set else {})}, *kept]
    return plan


def deals(r: dict) -> float:
    """Damage a second of one row of Pob.parts, hits and what lasts."""
    return r["plain"] * (1 - r["crit"] / 100) * r["hits_ps"] + r["crit_hit"] * r["crit"] / 100 * r["hits_ps"] + r["dot_dps"]


def stronger_set(pob: Pob, skill: str) -> dict | None:
    """The stat set of this skill that deals more than the one PoB counts now (a row of Pob.parts), None when that is the strongest. A set that only
    counts at times (against a frozen enemy, with an infusion) isn't taken: the result names it instead."""
    sets = [r for r in pob.parts([skill], every=True) if r["name"] == skill]
    now = max((deals(r) for r in sets if r["picked"]), default=0.0)
    best = max((r for r in sets if not r["picked"] and not UNSURE.search(r["part"] or "")), key=deals, default=None)
    return best if best and deals(best) > now else None


def other_sets(pob: Pob, skill: str) -> list[tuple[str, float]]:
    """(name, damage a second) of what the skill also deals and the number leaves out, as the open build stands."""
    return [(r["part"] or "another part", deals(r)) for r in pob.parts([skill], every=True) if r["name"] == skill and not r["picked"] and deals(r) > 0]


def paid_for(m: dict) -> tuple[float, float]:
    """(seconds until mana runs out, 0 when it lasts; the share of the uses a fight of FIGHT seconds has mana for)."""
    if (short := mana_fix.mana_net(m)) >= 0 or m["mana_cost_ps"] <= 0:
        return 0.0, 1.0
    pool = max(m.get("mana_unreserved") or m["mana"], 0)
    return pool / -short, min(1.0, max(0.0, (pool / FIGHT + short + m["mana_cost_ps"]) / m["mana_cost_ps"]))


def careful(d: Draft, skill: str) -> list[str]:
    """What the number takes for granted."""
    out = catches(skill)
    lasts, share = paid_for(d.best)
    if share < 1:
        out.append(f"mana runs out after {lasts:.0f} s ({-mana_fix.mana_net(d.best):,.0f} a second short), and PoB counts on: over {FIGHT} s it pays for {share:.0%} of the uses, {d.best['dps'] * share:,.0f} a second")
    if d.crowded:
        out.append(d.crowded)
    if d.waits < 1:
        out.append(f"PoB counts it more often than its cooldown lets you use it: at the cooldown it does {d.best['dps'] * d.waits:,.0f} a second. Traps are like that")
    if 0 < (d.best.get("move_using") or 0) < 1:
        out.append(f"held, it lets you move at {d.best['move_using']:.0%} of normal speed with these supports")
    for name, dps in d.others:
        out.append(f"its {name} would be {dps:,.0f} a second, and isn't in the number: " + ("only while its condition holds" if UNSURE.search(name) else "add it where both hit the same enemy"))
    return out


def crowded(parts: list[dict]) -> str:
    """Whether the button held pushes its own effects out before they go off, in the words of the build check, which fails a finished build for it."""
    import review_checks
    said = []
    review_checks.too_fast("", [{**r, "counted": r.get("counted") or r.get("picked")} for r in parts], type("Found", (), {"add": lambda self, i, level, name, what, *rest: said.append(what)})())
    return said[0] if said else ""


def cooled(parts: list[dict]) -> float:
    """The share of PoB's uses that the skill's own cooldown allows, 1 where PoB keeps to it. It takes a trap's throwing speed."""
    r = next((r for r in parts if r.get("picked") and r.get("cooldown") and r.get("hits_ps") and r.get("mult")), None)
    allowed = r["mult"] / r["cooldown"] / r["hits_ps"] if r else 1.0
    return allowed if allowed < 0.9 else 1.0


STOPS = (   # what a support's text says the skill can't do any more -> the words by which this skill (own) or a gem beside it lives on that
    (r"cannot inflict Elemental Ailments|cannot (?:inflict )?(?:Ignite|Shock|Freeze)\b|cannot cause Freeze buildup", "beside", r"enemies you (?:Ignite|Shock|Freeze)|when you (?:Freeze|Shock|Ignite)"),
    (r"cannot deal Critical Hits", "beside", r"when you Critically Hit|enemies you / Critically Hit"),
    (r"cannot consume Charges", "own", r"Charges? (?:was |were )?Consumed|consum\w+ (?:\w+ ){0,3}Charges?"),
    (r"cannot consume (?:\w+ )?Infusions", "own", r"consum\w+ (?:\w+ ){0,3}Infusions?"),
)


AILING = re.compile(r"conditionEnemy(Chilled|Shocked|Ignited|Frozen|Electrocuted)$")      # settings that say an elemental ailment is on the enemy


def ends_ailments(support: str) -> bool:
    """Whether the skill can't put an elemental ailment on enemies any more with this support, such as Elemental Focus."""
    return bool(re.search(STOPS[0][0], gem_text(obtainable.gem_index().get(support.lower()) or {}), re.I))


def stopped_by(skill: str, groups: list[dict]) -> Callable[[str], bool]:
    """Whether a support takes away what this build runs on, such as the shocks its Cast on Elemental Ailment waits for. PoB counts that trigger all the same.
    groups: the skills of the loadout, as a plan has them."""
    index = obtainable.gem_index()
    said = lambda name: gem_text(index.get(name.lower()) or {})
    names = {g["name"] if isinstance(g, dict) else g for x in groups for g in x["gems"]} - {skill}
    beside = " ".join(said(n) for n in names if (index.get(n.lower()) or {}).get("kind") == "meta")
    lost = [stop for stop, whose, needs in STOPS if re.search(needs, said(skill) if whose == "own" else beside, re.I)]
    return lambda name: any(re.search(stop, said(name), re.I) for stop in lost)


def not_there(pob: Pob, d: Draft, skill: str) -> bool:
    """Whether PoB left this skill out and Full DPS is the plain attack it falls back on, such as Punch."""
    d.open(pob)
    counted = {r["name"] for r in pob.parts([], every=False) if r.get("counted")}
    return bool(counted) and counted <= PLAIN - {skill}


class Draft:
    """One donor with the skill in it."""

    def __init__(self, donor: tuple[Path, str], a: argparse.Namespace, pob: Pob, folder: Path, lent: dict | None = None, armed: str = ""):
        """lent: the donor's plan when it was changed first; armed: what weapon it was given."""
        self.at = getattr(a, "at", 0) or None    # the character level it is judged at, else the one in its title
        self.donor, self.tries, self.part, self.stat_set, self.hands, self.why = donor, 0, 1, "", armed, ""
        self.base: dict = {"dps": 0.0}
        self.crowded = ""   # what its own limit takes away while the button is held
        self.waits = 1.0    # the share of its uses that its cooldown allows
        self.asc = self.plan = self.file = self.loaded = None
        self.one_part = False   # PoB gave the same number for a second part, so the skill has none
        self.found: list[dict] = []    # uniques that help on their own
        self.worn: list[dict] = []     # those worn together
        self.others: list[tuple[str, float]] = []   # its other damage, which the number leaves out
        self.enabler, self.enabled = "", 0.0        # the best enabler with its payoffs, in words, and the damage with it
        self.waiting: list[dict] = []  # supports that would do more if their condition held
        try:
            lent = lent or make_build.plan_of(donor[0], donor[1])
            self.asc = lent["ascendancy"] or lent["class"]
            for part in range(1, (1 if getattr(a, "one_part", False) else PARTS) + 1):
                plan = drafted(lent, a.skill, part, a.level, a.quality, getattr(a, "inside", None), stages=getattr(a, "stages", 0))
                file = folder / f"{time.time_ns()}.xml"
                file.write_text(make_build.compose(plan, pob, []), encoding="utf-8")
                pob.load(file)
                got = pob.loadout(donor[1], self.at)["base"]
                self.tries, self.loaded = self.tries + 1, file
                if self.file is None or got["dps"] > self.base["dps"]:
                    same, self.base, self.part, self.plan, self.file = False, got, part, plan, file
                else:
                    same = got["dps"] == self.base["dps"]
                if same:
                    self.one_part = part == 2 and got["dps"] > 0
                    break  # no more parts, or none that this weapon can use
            self.other_damage(a, pob, folder, lent)
            self.both_hands(a, pob, folder)
            if self.base["dps"] and not_there(pob, self, a.skill):
                self.file, self.base, self.why = None, {"dps": 0.0}, f"PoB leaves {a.skill} out here and counts a plain attack instead, so this is no measurement"
        except (make_build.BadPlan, PobError, KeyError, ValueError) as e:
            self.why = str(e)

    def both_hands(self, a: argparse.Namespace, pob: Pob, folder: Path) -> None:
        """The same weapon in the other hand too, kept when the skill does more with two."""
        if not (two := second_weapon(self.plan, a.skill)):
            return
        file = folder / f"{time.time_ns()}.xml"
        file.write_text(make_build.compose(two[0], pob, []), encoding="utf-8")
        pob.load(file)
        got = pob.loadout(self.donor[1], self.at)["base"]
        self.tries += 1
        if got["dps"] > self.base["dps"]:
            self.base, self.plan, self.file = got, two[0], file
            self.hands = " and ".join([*[self.hands] * bool(self.hands), "a second weapon like the first" + (f", held with {two[1]}" if two[1] else "")])

    def other_damage(self, a: argparse.Namespace, pob: Pob, folder: Path, lent: dict) -> None:
        """A skill can keep its damage in another of PoB's stat sets, such as an explosion or an infused hit, and show nothing or half without it."""
        if self.loaded != self.file:
            self.open(pob)
        best = stronger_set(pob, a.skill)
        if not best:
            return
        plan = drafted(lent, a.skill, self.part, a.level, a.quality, getattr(a, "inside", None), best["set"], getattr(a, "stages", 0))
        file = folder / f"{time.time_ns()}.xml"
        file.write_text(make_build.compose(plan, pob, []), encoding="utf-8")
        pob.load(file)
        got = pob.loadout(self.donor[1], self.at)["base"]
        self.tries += 1
        if got["dps"] > self.base["dps"]:
            self.base, self.plan, self.file, self.stat_set = got, plan, file, best["part"]

    def wearing(self) -> dict:
        """The draft's plan with the uniques that helped."""
        return wear(self.plan, [c for u in self.worn for c in u["change"]])

    def open(self, pob: Pob) -> dict:
        pob.load(self.file)
        return pob.loadout(self.donor[1], self.at)["base"]

    @property
    def name(self) -> str:
        return f"{self.asc}, from {self.donor[0].stem.removesuffix(' - dev')} / {self.donor[1]}"


def uniques(at: int = 0) -> list[tuple[str, str, str]]:
    """(name, slot, item class) for every unique in 1.0 that can be worn (at level `at`), once per slot it fits."""
    gone = obtainable.uniques()[1]
    return [(r["name"], slot, r["item_class"]) for r in db.rows(ROOT / "data" / "uniques" / "uniques.jsonl")
            if r["item_class"] not in NOT_WORN and r["stats"] != "not-published" and r["name"].lower() not in gone and (not at or (r["level"] or 0) <= at)
            for slot in SLOTS.get(r["item_class"], ["Weapon 1"])]


def put_on(pob: Pob, name: str, slot: str, kind: str, hands: dict[str, str]) -> list[dict]:
    """The item changes that put this unique on, [] when it can't be worn beside what is in the other hand."""
    if slot == "Weapon 2" and (hands["Weapon 1"] != "Bow" if kind == "Quivers" else hands["Weapon 1"] in TWO_HANDS):
        return []
    change = [{"slot": slot, "raw": pob.item_text(unique=name)["raw"]}]
    if slot == "Weapon 1" and hands["Weapon 2"] and (kind != "Bows" if hands["Weapon 2"] == "Quiver" else kind in TWO_HANDS):
        change.append({"slot": "Weapon 2", "raw": ""})
    if "Can't use Body Armour" in change[0]["raw"] and "Body Armour" in hands:
        change.append({"slot": "Body Armour", "raw": ""})  # PoB would go on counting it
    return change


def gain(m: dict, base: dict) -> float:
    if base["dps"] <= 0:  # the borrowed weapon can't use the skill: any that can is worth everything
        return 100.0 + m["dps"] if m["dps"] > 0 else 0.0
    return tree_weights.objective(m, base, LIFE)


def try_uniques(pob: Pob, d: Draft, rows: list[tuple[str, str, str]]) -> tuple[list[dict], int]:
    """(the uniques that help the draft on their own, how many were tried)."""
    base = d.open(pob)
    types = {i["slot"]: i["type"] for i in pob.view()["items"]}
    hands, out, n = {"Weapon 1": "", "Weapon 2": "", **types}, [], 0
    for name, slot, kind in rows:
        try:
            change = put_on(pob, name, slot, kind, hands)
            if change:
                m = pob.swap(items=change)
                n += 1
                if gain(m, base) > WORTH:
                    out.append({"name": name, "slot": slot, "change": change, "gain": gain(m, base)})
        except PobError:
            continue  # PoB lacks this unique, or can't put it there
    return out, n


def together(pob: Pob, d: Draft) -> tuple[list[dict], dict, int]:
    """(the uniques to wear at once, the numbers with them, how many sets were tried): the best one first, then the best beside it."""
    best, taken, n, found = d.open(pob), [], 0, d.found
    left = [x for slot in {x["slot"] for x in found} for x in sorted((y for y in found if y["slot"] == slot), key=lambda y: -y["gain"])[:PER_SLOT]]
    while left:
        got = []
        for x in left:
            try:
                got.append((pob.swap(items=[c for y in [*taken, x] for c in y["change"]]), x))
                n += 1
            except PobError:
                continue
        m, x = max(got, key=lambda g: gain(g[0], best), default=(best, None))
        if x is None or gain(m, best) <= WORTH:
            break
        best, taken = m, [*taken, x]
        used = {c["slot"] for y in taken for c in y["change"]}
        names = {y["name"] for y in taken}
        left = [y for y in left if y["name"] not in names and not used & {c["slot"] for c in y["change"]}]
    return taken, best, n


class Crew:
    """One PoB for each core. Work goes out in parts, or the same step goes to all of them."""

    def __init__(self):
        self.pool = ThreadPoolExecutor(CORES)
        self.pobs = list(self.pool.map(lambda _: Pob(), range(CORES)))

    def each(self, do, jobs: list) -> list:
        """do(pob, job) for every job, whichever PoB is free."""
        free: queue.SimpleQueue = queue.SimpleQueue()
        for p in self.pobs:
            free.put(p)

        def one(job):
            p = free.get()
            try:
                return do(p, job)
            finally:
                free.put(p)
        return list(self.pool.map(one, jobs))

    def all(self, do) -> list:
        return list(self.pool.map(do, self.pobs))

    def swaps(self, changes: list[dict]) -> list[dict | None]:
        """The numbers for each change, None where PoB can't make it. Every PoB must hold the same build."""
        def part(k: int) -> list:
            out = []
            for c in changes[k::CORES]:
                try:
                    out.append(self.pobs[k].swap(**c))
                except PobError:
                    out.append(None)
            return out
        out: list = [None] * len(changes)
        for k, got in enumerate(self.pool.map(part, range(CORES))):
            out[k::CORES] = got
        return out

    def close(self) -> None:
        self.all(lambda p: p.close())
        self.pool.shutdown()


def takes(skill: str) -> set[str]:
    """The supports that work on this skill by PoB's own rule; empty for one that no gem gives."""
    import support_check
    try:
        return set(support_check.fits(skill))
    except SystemExit:
        return set()


def find_supports(crew: Crew, d: Draft, skill: str, lineage: bool, own: int = 1, stay: list[str] = (), banned=lambda name: False) -> list[str]:
    """Fills the skill's support slots one after another, each with the best of all supports beside those already in.
    stay: supports the opened draft has already, which nothing replaces.

    Then d.waiting gets those that would do more, but only while something holds that PoB takes for granted (armour broken,
    a bleed to consume, flask charges, Combo, Glory, Rage): they are where a skill's interactions are, and need someone to say how the build supplies it.
    """
    every, picks = mana_fix.support_gems(3, lineage, False), []
    sure = obtainable.sure_supports()
    if own == 1 and (known := takes(skill)):
        every = {n: f for n, f in every.items() if n in known}   # PoB would count one that adds a skill of its own, such as Caltrops, on any weapon
    taken = {every.get(n, n) for n in stay}
    allowed = {n: f for n, f in every.items() if n in sure and f not in taken and not banned(n)}
    base = crew.all(lambda p: d.open(p))[0]
    # own: skill gems in the group. A second one, such as a totem, takes a socket of its own.
    first = [{"name": skill}, *({"name": f"skill gem {i}"} for i in range(2, own + 1)), *({"name": n} for n in stay)]
    for slot in range(own + len(stay) + 1, LINKS + 2):
        def measure(changes: list[dict]) -> list:
            return crew.swaps([{"gems": [{**c["gems"][0], "index": slot}]} for c in changes])

        got = tree_weights.support_rows({"index": 1, "gems": [*first, {"name": "", "support": True}]}, allowed, base, measure)
        d.tries += got["tried"]
        best = next((x for x in got["swaps"] if x["dps_pct"] > 0), None)
        if not best:
            break
        picks.append(best["new"])
        allowed = {n: f for n, f in allowed.items() if f != allowed[best["new"]]}
        base = crew.all(lambda p: p.apply(gems=[{"group": 1, "index": slot, "name": best["new"]}]))[0]
    picked = [{"name": n, "support": True} for n in picks]
    got = tree_weights.support_rows({"index": 1, "gems": [*first, *picked]}, {n: f for n, f in every.items() if n not in sure and not banned(n)}, base, crew.swaps)
    d.tries += got["tried"]
    for x in got["swaps"]:
        if x["dps_pct"] > WORTH and every[x["new"]] not in [every[w["new"]] for w in d.waiting] and len(d.waiting) < SHOWN:
            d.waiting.append(x)
    return picks


def redraft(pob: Pob, d: Draft, supports: list[str]) -> None:
    """The draft again, with these supports on the skill."""
    gems = d.plan["loadouts"][0]["skills"][0]["gems"]
    gems[held(gems):] = supports
    d.file.write_text(make_build.compose(d.plan, pob, []), encoding="utf-8")
    d.linked = d.open(pob)
    d.tries += 1


def saved_plans(at: int = 0) -> list[dict]:
    """The plans of the endgame loadouts that can be read, or of those near this level."""
    out = []
    for d in donors(at):
        try:
            out.append(make_build.plan_of(*d))
        except (make_build.BadPlan, KeyError, ValueError, AttributeError):
            continue
    return out


def ready(crew: Crew, a: argparse.Namespace, lend: list[tuple[Path, str]], folder: Path) -> tuple[dict, dict]:
    """({donor: its plan, ready for the skill}, {donor: the weapon it was given}): the passive that grants the skill where one does, and a weapon the
    skill can use where too few saved builds hold one. Donors that can't be read are left out."""
    giver, kinds, plans = giver_of(a.skill), weapons_for(a.skill), {}
    for d in lend:
        try:
            plan = turned_round(make_build.plan_of(d[0], d[1]), kinds)
            plans[d] = with_giver(plan, giver) if giver else plan
        except (make_build.BadPlan, KeyError, ValueError, StopIteration, AttributeError):
            continue
    fit = [d for d, p in plans.items() if weapon_kind(p["loadouts"][0]["items"].get("Weapon 1")) in kinds]
    rest = [d for d in plans if d not in fit]
    if not kinds or len({f for f, _ in fit}) >= DEEP or not rest:
        return plans, {}
    change = next(iter(lent_weapons([plans[d] for d in fit] or (saved_plans(a.at) if a.donor else []), kinds).values()), None)
    said = "a saved build's"
    if not change:
        for kind in kinds:
            try:
                raw = made_weapon(crew, drafted(plans[rest[0]], a.skill, 1, a.level, a.quality, getattr(a, "inside", None), stages=getattr(a, "stages", 0)), folder / "weapon.xml", kind, a.at)
            except (make_build.BadPlan, PobError, KeyError, ValueError):
                raw = ""
            if raw:
                change, said = [{"slot": "Weapon 1", "raw": raw}, {"slot": "Weapon 2", "raw": ""}], "a made-up rare"
                break
    if not change:
        return plans, {}
    what = f"{said} {weapon_kind(change[0]['raw'])}, because {'too few saved builds hold' if fit else 'the lending build does not hold' if a.donor else 'no saved build holds'} a weapon it can use. The tree is for another weapon, so this reads low"
    return {**plans, **{d: wear(plans[d], change) for d in rest}}, {d: what for d in rest}


def rough(a: argparse.Namespace, skills: list[str]) -> str:
    """Many skills beside each other in borrowed gear alone, no supports of their own: the order to look at them in. One saved build for each ascendancy and kind
    of weapon lends it, or --donor alone: then they stand in the gear and at the price of a build you know."""
    rows, out, crew, unlike = [], [], Crew(), {}
    for d in [(a.donor, a.loadout)] if a.donor else {f: (f, t) for f, t in donors(a.at)}.values():     # builds of one ascendancy with one kind of weapon are much alike: one of them stands for all
        try:
            plan = make_build.plan_of(*d)
        except (make_build.BadPlan, KeyError, ValueError, AttributeError):
            continue
        unlike[(plan["ascendancy"] or plan["class"], weapon_kind(plan["loadouts"][0]["items"].get("Weapon 1")))] = d
    try:
        for a.skill in dict.fromkeys(skills):
            if obtainable.check_gem(a.skill) or alone(a.skill, a.inside):
                out.append(a.skill)
                continue
            with tempfile.TemporaryDirectory() as tmp:
                lend = list(unlike.values())
                plans, armed = ready(crew, a, lend, Path(tmp))
                lend = [d for d in lend if d in plans and (d in armed or can_hold(plans[d], weapons_for(a.skill)))]
                caster = {"Wand", "Staff", "Sceptre", "Focus"}   # the builds that suit it best come first, one of each ascendancy before a second
                seen: dict = {}
                order = {d: seen.update({(c := plans[d]["ascendancy"]): seen.get(c, -1) + 1}) or seen[c] for d in sorted(lend, key=lambda d: d in armed)}
                arms = lambda d: weapon_kind(plans[d]["loadouts"][0]["items"].get("Weapon 1"))  # noqa: E731
                lend = sorted(lend, key=lambda d: (d in armed, not weapons_for(a.skill) and arms(d) not in caster, order[d]))[:ROUGH]
                lend.reverse()
                a.one_part = False
                tried = lambda some: crew.each(lambda p, d: Draft(d, a, p, Path(tmp), plans.get(d), armed.get(d, "")), some)  # noqa: E731
                drafts = tried(lend[-1:])
                a.one_part = any(d.one_part for d in drafts)
                drafts = sorted((d for d in drafts + tried(lend[:-1]) if d.base["dps"]), key=lambda d: -d.base["dps"])
                notes = crew.each(lambda p, d: (setattr(d, "linked", d.base), setattr(d, "best", d.open(p)), careful(d, a.skill))[2], drafts[:1])
            if not drafts:
                out.append(a.skill)
                continue
            rows.append((a.skill, drafts, " ".join(x for n in notes for x in n)))
            print(f"{a.skill}: {drafts[0].base['dps']:,.0f}", flush=True)
    finally:
        crew.close()
    rows.sort(key=lambda r: -r[1][0].base["dps"])
    lines = ["| Skill | Best | Second | Third | Gear from | Read first |", "|---|---|---|---|---|---|"]
    for skill, drafts, note in rows:
        best = [f"{d.base['dps']:,.0f}" for d in drafts[:3]] + ["", ""]
        lines.append(f"| {skill} | {' | '.join(best[:3])} | {drafts[0].name}{', ' + drafts[0].hands.split(',')[0] if drafts[0].hands else ''} | {note} |")
    return "\n".join([*lines, "", f"No damage or couldn't be tried: {', '.join(out)}" if out else "",
                      "Borrowed gear, no supports of its own, every condition PoB takes for granted: an order to look in, no number to quote. A limit, a cooldown or a",
                      "placement PoB doesn't count makes a skill read high: read its text before the next step, skill_test.py on the best few.",
                      *(["What is typed into that build, its counts and its own skill's settings are left out, so its own skill reads far lower here than in the build."] if a.donor else [])])


def run(a: argparse.Namespace, folder: Path) -> tuple[list[Draft], list[Draft]]:
    """(the drafts that got the full search, best first; all of them)."""
    crew = Crew()
    try:
        lend = [(a.donor, a.loadout)] if a.donor else donors(a.at)
        if getattr(a, "ranking", False):
            lend = list({f: (f, t) for f, t in lend}.values())
        plans, armed = ready(crew, a, lend, folder)
        kinds = weapons_for(a.skill)
        lend = [d for d in lend if d not in plans or d in armed or a.donor or can_hold(plans[d], kinds)]
        lasts = list({f: (f, t) for f, t in lend}.values())   # loadouts of one file are much alike: its last one stands for all
        tried = lambda some: crew.each(lambda p, d: Draft(d, a, p, folder, plans.get(d), armed.get(d, "")), some)  # noqa: E731
        a.one_part = False
        first = tried(lasts[-1:])                      # it also tells whether the skill has a second part, so that the others needn't ask
        a.one_part = any(d.one_part for d in first)
        drafts = sorted(first + tried(lasts[:-1]), key=lambda d: -d.base["dps"])
        near = {d.donor[0] for d in drafts[:3 * DEEP] if d.base["dps"]}   # only a file that does well is worth its other loadouts too
        drafts = sorted(drafts + tried([d for d in lend if d not in lasts and d[0] in near]), key=lambda d: -d.base["dps"])
        deep: list[Draft] = []
        for d in drafts:  # loadouts of one file are much alike, so take one from each
            if d.file and len(deep) < DEEP and d.donor[0] not in [x.donor[0] for x in deep]:
                deep.append(d)
        if not deep:
            return [], drafts
        own = held(deep[0].plan["loadouts"][0]["skills"][0]["gems"])
        first = find_supports(crew, deep[0], a.skill, a.lineage, own)
        each = [first, *(find_supports(crew, d, a.skill, a.lineage, own) if a.long else first for d in deep[1:])]
        crew.each(lambda p, job: redraft(p, *job), list(zip(deep, each)))
        rows = uniques(a.at) if a.uniques else []
        jobs = [(d, rows[k::CORES]) for d in deep for k in range(CORES)]
        for (d, _), (found, n) in zip(jobs, crew.each(lambda p, j: try_uniques(p, *j), jobs)):
            d.found += found
            d.tries += n
        for d, (worn, best, n) in zip(deep, crew.each(together, deep)):
            d.worn, d.best = worn, best
            d.tries += n

        def rest(p: Pob, d: Draft) -> None:
            d.open(p)
            p.apply(items=[c for u in d.worn for c in u["change"]])
            d.others = other_sets(p, a.skill)
            parts = p.parts([a.skill])
            d.waits, d.crowded = cooled(parts), crowded(parts)
        crew.each(rest, deep)
        return sorted(deep, key=lambda d: -d.best["dps"]), drafts
    finally:
        crew.close()


def enable(d: Draft, folder: Path) -> None:
    """The best of everything that brings a state about (Surrounded, Shocked, Low Life ...), with what it switches on: a skill that is only good with one would be dropped for its plain number."""
    try:
        make_build.make(d.wearing(), file := folder / "enablers.xml")
        got = subprocess.run([sys.executable, str(ROOT / "tools/packages.py"), "glance", str(file), "--loadout", d.donor[1]], capture_output=True, text=True, encoding="utf-8", timeout=GLANCE_S)     # it builds on this module
        said = json.loads(got.stdout) if not got.returncode else {"said": f"couldn't be tried: {(got.stderr.strip().splitlines() or ['no reason given'])[-1]}", "gain": 0}
    except (make_build.BadPlan, PobError, KeyError, ValueError, subprocess.TimeoutExpired) as e:
        said = {"said": f"couldn't be tried: {e}", "gain": 0}
    d.enabler, d.enabled = said["said"], d.best["dps"] * (1 + said["gain"]) if said["gain"] else 0.0


def report(skill: str, deep: list[Draft], drafts: list[Draft], failed: list[Draft], seconds: float) -> str:
    book, texts, out = prices.Book(), build_view.gem_catalogue(), []
    for d in deep:
        def priced(u: dict) -> str:
            paid = obtainable.dearest(book, u["name"])
            return u["name"] + (f" ({paid[0]:,.0f} divines)" if paid and paid[0] >= 1 else " (owned)" if paid and not paid[0] else "")
        caps = "/".join(f"{d.best[k]:.0f}" for k in ("fire_res", "cold_res", "lightning_res"))
        out += [f"## {d.name}", f"{d.base['dps']:,.0f} Full DPS in borrowed gear, {d.linked['dps']:,.0f} with supports, {d.best['dps']:,.0f} with uniques",
                f"- supports: {', '.join(d.plan['loadouts'][0]['skills'][0]['gems'][1:]) or 'none helped'}",
                f"- uniques: {', '.join(priced(u) for u in d.worn) or 'none helped'}",
                f"- after that: fire, cold and lightning resistance {caps}, effective life {d.best['ehp']:,.0f}"
                + (f", skill part {d.part}" if d.part > 1 else "") + (f", its {d.stat_set} damage" if d.stat_set else "") + (f", with {d.hands}" if d.hands else "")]
        if d.enabler:
            out.append(f"- best enabler with its payoffs: {d.enabler}" + (f". With it {d.enabled:,.0f}" if d.enabled else ""))
        lent = [name_of_group(g) for g in d.plan["loadouts"][0]["skills"][1:]]
        out.append(f"- counts the lender's buffs: {', '.join(dict.fromkeys(lent)) or 'none'}")
        out += [f"- CAREFUL: {x}" for x in careful(d, skill)]
        for w in d.waiting:
            lines = "; ".join(build_view.support_lines(texts[w["new"]]))[:160] if w["new"] in texts else ""
            out.append(f"- could add: {w['new']} for {w['old']}, {w['dps_pct']:+.0f}% if its condition always holds: {lines}")
        out.append("")
    tried = {d.asc for d in drafts if d.file and d.base["dps"] > 0}
    out.append(f"Tried in {sum(d.file is not None for d in drafts)} saved loadouts ({len(failed)} couldn't be read or can't use it); it does damage with the gear of "
               f"{', '.join(sorted(tried)) or 'none of them until a unique weapon was tried'}.")
    out.append(f"Say it like this: \"{skill} reached {deep[0].best['dps']:,.0f} Full DPS in PoB in a quick test of {sum(d.tries for d in drafts):,} tries "
               f"({seconds:.0f} s), against PoB's Pinnacle boss. Not optimised: the tree and rare items are another skill's, so this is a start, not its limit.\"")
    out.append("A low number says the borrowed gear and tree don't suit the skill. It is no reason to drop it: give a --donor that does, or build it.")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("skills", nargs="+", metavar="skill")
    ap.add_argument("--donor", type=Path, help="start from this build only")
    ap.add_argument("--loadout", help="the donor's loadout")
    ap.add_argument("--at", type=int, default=0, metavar="LEVEL", help="for a character of about this level: gear, gem level and uniques they can use")
    ap.add_argument("--no-uniques", dest="uniques", action="store_false", help="only what the loadouts wear: faster, to rank many skills")
    ap.add_argument("--no-enablers", dest="enablers", action="store_false", help="leave out the half minute that tries what brings a state about, with what it switches on")
    ap.add_argument("--level", type=int, help="of the gem; else 20, or the highest that --at allows")
    ap.add_argument("--quality", type=int, help="of the gem; else 20, or 0 below level 65")
    ap.add_argument("--inside", metavar="META", help="the gem the skill sits in, such as a totem or a Cast on ... gem")
    ap.add_argument("--stages", type=int, default=0, help="how many stages of the skill count, such as 3 for Worldcutter; PoB counts one of most staged skills")
    ap.add_argument("--lineage", action="store_true", help="try lineage supports too; they can be very dear")
    ap.add_argument("--long", action="store_true", help="search the supports of every starting build on its own")
    ap.add_argument("--keep", type=Path, metavar="FILE", help="write the best one as a build file")
    ap.add_argument("--rough", action="store_true", help="only the borrowed gear, about 10 seconds a skill: puts fifty or a hundred skills in order before you pick one. With --donor in that build's gear alone")
    a = ap.parse_args()
    job_guide.say("build", "make")
    told = a.level
    a.quality = a.quality if a.quality is not None else 0 if 0 < a.at < 65 else 20
    if a.rough:
        a.level = told or 20
        print(rough(a, a.skills))
        return 0
    if len(a.skills) == 1:
        a.skill = a.skills[0]
        a.level = told or (gem_level_at(a.skill, a.at) if a.at else 20)
        return one(a)[0]
    if a.keep:
        ap.error("--keep takes one skill")
    ends, a.ranking = [], True
    for a.skill in dict.fromkeys(a.skills):
        a.level = told or (gem_level_at(a.skill, a.at) if a.at else 20)
        print(f"# {a.skill}\n", flush=True)
        ends.append((a.skill, *one(a)))
        print(flush=True)
    print(table([(skill, best) for skill, _, best in ends]))
    return max(code for _, code, _ in ends)


def table(ends: list[tuple[str, Draft | None]]) -> str:
    """The skills beside each other, most damage first."""
    done = sorted(((s, d) for s, d in ends if d), key=lambda e: -max(e[1].best["dps"], e[1].enabled))
    out = [f"| Skill | Borrowed gear | With supports | With uniques | With its best enabler | What its mana pays for in {FIGHT} s | Gear from |", "|---|---|---|---|---|---|---|"]
    out += [f"| {s} | {d.base['dps']:,.0f} | {d.linked['dps']:,.0f} | {d.best['dps']:,.0f} | {format(d.enabled, ',.0f') + ': ' if d.enabled else ''}{d.enabler or 'not tried'} | {d.best['dps'] * paid_for(d.best)[1]:,.0f} | {d.name} |" for s, d in done]
    out += [f"| {s} | couldn't be tried | | | | | |" for s, d in ends if not d]
    return "\n".join([*out, "", "Quick tests in other builds' gear: starts, not limits, so the order can change once a skill has a tree of its own."])


def one(a: argparse.Namespace) -> tuple[int, Draft | None]:
    """One skill tested and printed: (the exit code, its best draft)."""
    bad = obtainable.check_gem(a.skill)
    if not bad and (why := alone(a.skill, a.inside)):
        print(why, file=sys.stderr)
        return 2, None
    if bad or a.keep and a.keep.exists() or a.donor and not a.loadout:
        print(f"{a.skill}: {bad[1]}" if bad else f"{a.keep} exists already" if not a.donor or a.loadout else "--donor needs --loadout", file=sys.stderr)
        return 2, None
    import toolkit
    toolkit.turn(f"skill_test.py {a.skill}")
    began = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        deep, drafts = run(a, Path(tmp))
        if deep and a.enablers and deep[0].best["dps"]:
            enable(deep[0], Path(tmp))
    failed = [d for d in drafts if not d.file]
    if not deep:
        print(f"no starting build could take {a.skill}: " + ("; ".join(d.why for d in failed[:3]) or ("no saved loadout is near that level" if a.at else "there are no saved endgame builds here") + ", so give --donor"),
              file=sys.stderr)
        return 1, None
    metrics.count(starts_tried=len(drafts), starts_failed=len(failed))
    if a.at:
        print(f"For a character around level {a.at}: gear of loadouts at level {a.at - NEAR} to {a.at + NEAR}, gem level {a.level}, quality {a.quality}, uniques up to level {a.at}. All judged at that level; a tree from a few levels up has a few passives more.\n")
    print(report(a.skill, deep, drafts, failed, time.time() - began))
    if why := staged(a.skill, a.stages):
        print(why)
    if a.keep:
        rows, _ = make_build.make(deep[0].wearing(), a.keep)
        print(f"Wrote {a.keep}: {rows[0]['dps']:,.0f} Full DPS")
    return 0, deep[0]


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
