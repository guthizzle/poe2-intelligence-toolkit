#!/usr/bin/env python3
"""Make a Path of Building file from a plan: class, passives, gems, items. No other build is needed as a template.

  python tools/make_build.py plan.json -o "My Build - dev.xml"
      writes the file, loads it in PoB, and prints each loadout's numbers and what PoB couldn't read
  python tools/make_build.py --example
      prints a plan to start from
  python tools/make_build.py --from build.xml [--loadout "<name>"] > plan.json
      the plan of a build you have, to change and make again

  python tools/make_build.py --from build.xml --short > plan.json
      the same in few words: each loadout as what it changes on another, and only the passives the rest follow from

A plan holds {"class", "ascendancy", "loadouts": [...]}, one loadout per stage or variant, and "in_game" for the planner file. A loadout:

  stage      "20-40": names it "Levels 20-40 (lvl 40)" and sets that level's resistance penalty. The stages: tools/build_stages.py. "level": 38 beside it
             for another level, and "called": "budget" for a word after the name
  name       instead of a stage, for a variant: with its level in it, "Boss tree (lvl 95)" (or give the plan a "level" for those without)
  passives   names or ids, in the order you want them. Each is joined to the tree by the cheapest way, so naming the notables
             is enough. Where a name is on several passives, the nearest is taken. Ascendancy passives and campaign
             rewards go in the same list, and "Boons" is all three of those (from Logbooks in maps). Where a passive offers a choice, name the choice: "Bolstering Implants".
  like       the name of an earlier loadout: this one takes over everything of it, and the parts below add to it or replace what
             has the same slot, skill or setting (null takes a slot, jewel or setting away). Best for stages and variants.
  without    beside like: {"passives": [ids], "skills": ["Engage"]}, or "skills": "all" to list the skills anew
  weapon_set_1, weapon_set_2   passives that only this weapon set has
  attributes {"str": 9, "dex": 9}: how many of the attribute passives give each, or their ids where a jewel's radius makes it
             matter which; the rest give what the class starts with most of
  skills     [{"gems": ["Galvanic Rounds", "Rapid Attacks II"], "level": 20, "quality": 20, "full_dps": true, "label": "Hold this"}]
             The first gem is the skill, and "level", "quality", "part" and "stat_set" (PoB's choices beside a skill that has
             several) are its own. The first group is the main one. "count": 2.4 counts it 2.4 times in Full DPS.
             "weapon_set": 1 or 2 ties a group to that set.
             "gems" can be one line too: "Galvanic Rounds 20/20 + Rapid Attacks II" (level, then quality).
             A gem can be {"name", "level", "quality", "corrupted": true, "corrupt_level": 1} too.
             A spell inside a gem or a weapon's skill that sets it off: {"gems": ["Spellslinger", "Frost Wall", <supports>], "from": "Weapon 1",
             "part": 2} counts the spell; without "part" PoB shows the first, which deals nothing. PoB lets it go off at its cooldown:
             tools/fights.py counts the Energy your casts give.
             "copies": 4 is how many of a permanent minion you have: each reserves its Spirit.
             "stages": 10 is the stage a channelled skill is let go at: PoB's own window counts one without it.
             A spectre is {"name": "Spectre: {0}", "minion": "Blood Elemental"}, a tamed beast "Companion: {0}" with its "minion".
             A skill that a passive or an item gives needs "from": the passive's name or the item's slot (left out, it is found for a
             skill that only an item gives). It can be the main skill. Its level is the item's, or what the character can use. The weapon's own attack
             (Parry, Bow Shot) with supports in it: "from": "Weapon 1 attack", and PoB's "id" for it where weapons share the name.
  items      {"Helmet": {"base": "Soaring Mask", "mods": ["+150 to maximum Life"], "runes": ["..."]},
              "Belt": {"unique": "Headhunter"}, "Ring 1": "<the item's whole text>"}
             Uniques get their current modifiers in the middle of their range; "roll": 1 for the best, 0 for the worst.
             An item with jewel sockets of its own (Tabula Rasa, a Bejewelled weapon such as Oro's Sacrifice) takes "jewels": [<item>, ...] and no runes.
             {"listing": "8a457fc4"} is a saved rare by its id, with its fractured, desecrated and crafted lines marked.
             "catalyst": "Flesh" and "catalyst_quality": 20 on a ring, amulet or belt with "mods": write the numbers as they are without that quality.
             A modifier that grants a skill without naming its level ("Grants Skill: Sigil of Power") gets the highest the character can use.
             A typed item takes its runes' lines from its "Rune:" names. A rare without its own "level" gets the highest item level that
             the loadout's level can wear, so the planner file shows it in its stage.
  active_weapon_set   2: the weapon set in hand, the one PoB shows (1 when left out)
  active     ["Flask 1", "Charm 1"]: flasks and charms that PoB counts as running
  jewels     {"<socket's id>": <an item as above>}
  config     PoB's own setting names: {"enemyDistance": 50}. Say in the build's notes what you assumed.
  custom     {"<why>": "<modifier line>"} for what PoB doesn't count

"in_game": {"stages": {"1": "Levels 1-20 (lvl 20)", "91": "Full juice (lvl 95)"}, "gear_only": {"73": "Tiers 11-15 (lvl 90)"},
            "description": "...", "keep": "<older .build>", "ascended": 20, "respec": {"65": ["Blackflame Covenant", 12345], "85": "any"}, "show_all_from": 80,
            "wait": {"Eldritch Battery": 65}}
             writes the one .build file for the game's planner beside the PoB file. The words mean what they do in ingame_build.py.

It joins passives, it doesn't choose them: tools/tree_weights.py does.
It checks nothing about the game: `python tools/task.py finish build` does.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import deque
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import job_guide  # noqa: E402
import affix_check  # noqa: E402
import build_xml  # noqa: E402
import obtainable  # noqa: E402
import pob_facts  # noqa: E402
import build_stages  # noqa: E402
import tree_path  # noqa: E402
from pob_headless import Pob, PobError, level_in  # noqa: E402

AFFINITY = re.compile(r"Grants (?:Lesser |Moderate |Greater )?\w+ Affinity|Pale Sovereign's Demand")
ASCENDANCY_POINTS = 8  # the most a character has
CAMPAIGN_DONE = build_stages.MAPS     # level by which every quest reward is in
REWARD_PICKS = ("Fire Tattoo of Ngamahu", "Cold Tattoo of Tasalio", "Lightning Tattoo of Tawhoa", "Kaom's Lesson", "Venom Draught of Stone", "Kabala Clan Relic")
ATTRIBUTES = {"str": "strNodes", "dex": "dexNodes", "int": "intNodes"}
GEM_KEYS = {"name", "level", "quality", "corrupted", "corrupt_level", "minion", "stages", "copies"}
SETS = {1: "weapon_set_1", 2: "weapon_set_2"}
KEYS = {"name", "stage", "level", "called", "like", "without", "passives", *SETS.values(), "attributes", "skills", "items", "active", "jewels", "config", "custom", "active_weapon_set"}
GEM = re.compile(r"(?P<name>.+?)(?: (?P<level>\d+)(?:/(?P<quality>\d+))?)?")   # "Spiral Volley 20/20"
EXAMPLE = {
    "class": "Sorceress", "ascendancy": "Stormweaver", "notes": "An example for trying the tool, not a tested or recommended build.",
    "loadouts": [{"name": "Levels 20-40 (lvl 40)", "passives": ["Mana Blessing", "Raw Power", "Tempest Caller", "Sun Clan Relic"], "attributes": {"str": 1},
                  "skills": [{"gems": ["Spark", "Controlled Destruction"], "level": 9, "full_dps": True, "label": "Hold this"},
                             {"gems": ["Elemental Storm"], "from": "Tempest Caller"}],
                  "items": {"Weapon 1": {"base": "Withered Wand", "mods": ["30% more Spell Damage"]},
                            "Belt": {"unique": "Headhunter", "roll": 0.5}},
                  "config": {"enemyDistance": 50}}]}


class BadPlan(Exception):
    """The plan can't be made into a build; the message says which part."""


@lru_cache(None)
def tree_data() -> dict:
    if not tree_path.here():
        raise BadPlan("the passive tree is missing: run python tools/pob_sync.py")
    return tree_path.load_all()


def who(tree: dict, cls: str, ascendancy: str | None) -> tuple[dict, int, dict | None]:
    """(the class, its ascendancy's number in PoB, the ascendancy)."""
    classes = {c["name"].lower(): c for c in tree["classes"].values()}
    c = classes.get(cls.lower())
    if not c:
        raise BadPlan(f"no class {cls!r}; there are {', '.join(sorted(x['name'] for x in classes.values()))}")
    if not ascendancy:
        return c, 0, None
    for n, a in c["ascendancies"].items():
        if isinstance(a, dict) and str(a.get("name", "")).lower() == ascendancy.lower():
            return c, n, a
    raise BadPlan(f"{c['name']} has no ascendancy {ascendancy!r}; it has {', '.join(a['name'] for a in c['ascendancies'].values() if a.get('name'))}")


def graphs(nodes: dict, cls: str, ascendancy: str | None, seconds: frozenset = frozenset()) -> tuple[dict, int, dict, int | None]:
    """(main tree, class start, ascendancy tree, ascendancy start). `seconds`: taken passives that open another class's start."""
    return _graphs(cls, ascendancy, seconds=seconds) if nodes is tree_data()["nodes"] else _graphs.__wrapped__(cls, ascendancy, nodes, seconds)


@lru_cache(None)
def _graphs(cls: str, ascendancy: str | None, nodes: dict | None = None, seconds: frozenset = frozenset()) -> tuple[dict, int, dict, int | None]:
    nodes = nodes or tree_data()["nodes"]
    main = tree_path.main_graph(nodes, seconds)
    starts = {i for i, n in nodes.items() if isinstance(n, dict) and n.get("classesStart")}
    start = next(i for i in starts if cls in tree_path._vals(nodes[i]["classesStart"]))
    for other in starts - {start}:  # another class's start is no way through
        main.pop(other, None)
    main = {i: links & main.keys() for i, links in main.items()}
    own = tree_path.ascendancy_nodes(nodes, ascendancy).keys()
    asc: dict[int, set[int]] = {i: set() for i in own}
    for i in own:
        for c in tree_path._vals(nodes[i].get("connections")):
            j = c.get("id") if isinstance(c, dict) else c
            if j in own and j != i:
                asc[i].add(j)
                asc[j].add(i)
    return main, start, asc, next((i for i in own if nodes[i].get("isAscendancyStart")), None)


def way(graph: dict[int, set[int]], have: set[int], goals: set[int], free: set[int]) -> list[int] | None:
    """The passives that join one of the goals to what is taken: as few as can be, not counting those in free (wanted anyway)."""
    came: dict[int, int | None] = {i: None for i in have}
    queue, done = deque(sorted(have)), set()
    while queue:
        i = queue.popleft()
        if i in done:
            continue
        done.add(i)
        if i in goals:
            path = []
            while i not in have:
                path.append(i)
                i = came[i]
            return path[::-1]
        for j in sorted(graph.get(i, ())):
            if j in done or j in came and j not in free:
                continue
            came[j] = i
            if j in free:
                queue.appendleft(j)
            else:
                queue.append(j)
    return None


def rewards(level: int) -> list[int | str]:
    """What the campaign gives every character by the time it is done: passives that cost no point, with the usual pick where there is one.

    The three Boons are no campaign rewards: they drop in maps, and one character can use them all [mechanics/spirit-reservation]. A plan names them, or "Boons" for all."""
    nodes = tree_data()["nodes"]
    fixed = [i for i, n in nodes.items() if isinstance(n, dict) and n.get("isQuestReward") and n.get("stats") and not n["name"].endswith("'s Boon")]
    return sorted(fixed) + list(REWARD_PICKS) if level >= CAMPAIGN_DONE else []


def no_rewards(taken: list[int], level: int) -> str:
    """What the campaign gives everyone and this tree leaves out, once a character has it all; "" when nothing is missing."""
    nodes, have = tree_data()["nodes"], set(taken)
    gone = [nodes[i] for i in rewards(level) if isinstance(i, int) and i not in have]
    if not gone:
        return ""
    spirit = sum(int(m[1]) for n in gone for x in n["stats"].values() if (m := re.fullmatch(r"\+(\d+) to Spirit", x)))
    return (f"campaign rewards left out: {', '.join(n['name'] for n in gone)}" + (f" ({spirit} Spirit among them)" if spirit else "")
            + ". They cost no point and every character of this level has them: add them to passives by name")


def join(nodes: dict, wanted: list, cls: str, ascendancy: str | None, warnings: list[str]) -> tuple[list[int], set[int], dict[int, int]]:
    """(every passive to allocate, the attribute passives among them, {a passive that offers a choice: PoB's id of the pick})."""
    said = {str(w).strip().lower() for w in wanted}
    opens = {i for n in nodes.values() if isinstance(n, dict) for i in tree_path._vals((n.get("unlockConstraint") or {}).get("nodes"))}  # The Unseen Path
    seconds = frozenset(i for i, n in tree_path.ascendancy_nodes(nodes, ascendancy).items() if (i in opens or tree_path.second_starts(nodes, {i}))
                        and said & {str(i), str(n.get("name", "")).lower()})
    main, start, asc, asc_start = graphs(nodes, cls, ascendancy, seconds)
    have, have_asc = {start}, {asc_start} if asc_start else set()
    rewards = {i for i, n in nodes.items() if n.get("isQuestReward")}
    names: dict[str, set[int]] = {}
    picks: dict[tuple[int, str], int] = {}
    for i in [*main, *asc, *rewards]:
        names.setdefault(str(tree_path.view(nodes[i], cls, ascendancy or "").get("name", "")).lower(), set()).add(i)
        if nodes[i].get("isMultipleChoiceVariant"):
            for effect, name in tree_path.options(nodes[i]).items():
                for said in {name.lower(), name.split(':')[0].lower()}:
                    names.setdefault(said, set()).add(i)
                    picks[i, said] = effect
    names["boons"] = {i for i in rewards if nodes[i].get("name", "").endswith("'s Boon") and nodes[i].get("stats")}
    asked = [(text, {int(text)} if text.isdigit() else names.get(text.lower(), set())) for text in (str(w).strip() for w in wanted)]
    free = {next(iter(goals)) for _, goals in asked if len(goals) == 1}
    chosen: dict[int, int] = {}
    for text, goals in asked:
        if not goals & (main.keys() | asc.keys() | rewards):
            raise BadPlan(f"no passive {text!r} that a {ascendancy or cls} can take")
        chosen.update({i: picks[i, text.lower()] for i in goals if (i, text.lower()) in picks})
        if goals & rewards:
            have.update(goals & rewards)  # a campaign reward: it joins nothing and costs no point
            continue
        path = way(main, have, goals & main.keys(), free) if goals & main.keys() else None
        if path is not None:
            have.update(path)
        else:
            path = way(asc, have_asc, goals & asc.keys(), free)
            if path is None:
                raise BadPlan(f"no way to {text!r} from the start of {ascendancy or cls}")
            have_asc.update(path)
    ids = {int(text) for text, _ in asked if text.isdigit()}
    if len(ids) > 0.8 * len(asked) and (more := sorted((have | have_asc) - {start, asc_start} - ids - set().union(*(g for _, g in asked)))):   # a whole tree by its ids, so anything more is a surprise
        warnings.append(f"{len(more)} passives added that the plan doesn't list, to join those that hang on nothing: "
                        + ", ".join(f"{tree_path.view(nodes[i], cls, ascendancy or '').get('name', '?')} ({i})" for i in more[:6]) + f". The loadout costs {len(more)} points more than its list")
    for i in sorted((have | have_asc) - chosen.keys()):
        if nodes[i].get("isMultipleChoiceVariant"):
            warnings.append(f"{nodes[i]['name']!r} is taken with no choice made, so it gives nothing: name "
                            + " or ".join(map(repr, tree_path.options(nodes[i]).values())))
    return sorted(have | have_asc), {i for i in have if nodes[i].get("isAttribute")}, chosen


def joined(x: dict, cls: str, ascendancy: str | None, warnings: list[str]) -> tuple[list[int], dict[int, list[int]], set[int], dict[int, int]]:
    """(every passive of a loadout, those that only one weapon set has, the attribute passives, the picks at passives with a choice)."""
    nodes = tree_data()["nodes"]
    both, attributes, chosen = join(nodes, x.get("passives", []), cls, ascendancy, warnings)
    taken, sets = set(both), {}
    for n, key in SETS.items():
        got, more, picked = join(nodes, [*both, *x.get(key, [])], cls, ascendancy, [])
        sets[n] = sorted(set(got) - set(both))
        taken, attributes, chosen = taken | set(got), attributes | more, {**picked, **chosen}
    return sorted(taken), sets, attributes, chosen


def wanted(ids, chosen: dict[int, int]) -> list:
    """These passives as a plan names them: an id, or the name of the choice made there."""
    nodes = tree_data()["nodes"]
    return [tree_path.options(nodes[i]).get(chosen.get(i, 0), i) for i in ids]


def gems_of(group: dict) -> list[dict]:
    """A group's gems, also when they are written as one line: "Engage 8 + Charge Profusion II"."""
    gems = group["gems"].split(" + ") if isinstance(group["gems"], str) else group["gems"]
    out = []
    for g in gems:
        if isinstance(g, str) and isinstance(group["gems"], str):
            m = GEM.fullmatch(g.strip())
            g = {"name": m["name"], **{k: int(m[k]) for k in ("level", "quality") if m[k]}}
        out.append({"name": g} if isinstance(g, str) else g)
    return out


def from_an_item(node: int) -> bool:
    """A jewel socket that an amulet's anointment gives (Zarokh's Gift): it is on no tree."""
    return bool(tree_data()["nodes"].get(node, {}).get("aliasPassiveSocket"))


def known_parts(plan: dict) -> None:
    for n, x in enumerate(plan.get("loadouts") or [], 1):
        if set(x) - KEYS:
            raise BadPlan(f"{x.get('name') or n}: a loadout has no {', '.join(sorted(set(x) - KEYS))}; it has {', '.join(sorted(KEYS))}")


def staged(plan: dict) -> dict:
    """The plan with a name and that level's resistance penalty for every loadout that says its stage. "like" may name the stage too."""
    if not any("stage" in x for x in plan.get("loadouts") or []):
        return plan
    out, names = [], {}
    for x in plan["loadouts"]:
        x = dict(x)
        if stage := x.pop("stage", None):
            if "name" in x:
                raise BadPlan(f"{x['name']}: a loadout has a stage or a name, not both. \"called\" adds a word to the stage's name")
            word, level = x.pop("called", ""), x.pop("level", None)
            try:
                title = build_stages.title(str(stage), level)
            except SystemExit as e:
                raise BadPlan(str(e)) from None
            x["name"] = title.replace(" (", f", {word} (") if word else title
            names.setdefault(str(stage), x["name"])
            worse = build_stages.penalty(level_in(title))
            if worse > build_stages.penalty(100) or "like" in x:      # the full penalty is what PoB counts by itself
                x["config"] = {"resistancePenalty": worse if worse > build_stages.penalty(100) else None, **x.get("config", {})}
        elif {"level", "called"} & x.keys():
            raise BadPlan(f"{x.get('name')}: \"level\" and \"called\" go with \"stage\"")
        if x.get("like") in names:
            x["like"] = names[x["like"]]
        out.append(x)
    return {**plan, "loadouts": out}


def full(plan: dict, warnings: list[str] | None = None) -> dict:
    """The plan with every loadout spelled out: what one takes over from the loadout it is "like" filled in. Skill groups without gems go."""
    plan = with_item_jewels(staged(plan))
    empty = [x.get("name", "") for x in plan.get("loadouts") or [] if any(not g.get("gems") for g in x.get("skills", []))]
    if empty:
        plan = {**plan, "loadouts": [{**x, "skills": [g for g in x.get("skills", []) if g.get("gems")]} for x in plan["loadouts"]]}
        if warnings is not None:
            warnings += [f"{title}: a skill group without gems is left out" for title in empty]
    if not any("like" in x or "without" in x or any(isinstance(g["gems"], str) for g in x.get("skills", [])) for x in plan.get("loadouts") or []):
        return plan
    tree = tree_data()
    cls, _, asc = who(tree, plan.get("class", ""), plan.get("ascendancy"))
    done: dict[str, dict] = {}
    for x in plan["loadouts"]:
        x, title = dict(x), x.get("name", "")
        like, without = x.pop("like", None), x.pop("without", {})
        x["skills"] = [{**g, "gems": gems_of(g)} for g in x.get("skills", [])]
        if like is not None:
            if like not in done:
                raise BadPlan(f"{title}: it is like {like!r}, which is no loadout before it")
            base = done[like]
            taken, sets, attributes, chosen = joined(base, cls["name"], asc["name"] if asc else None, [])
            gone = {int(i) for i in without.get("passives", [])}
            if gone - set(taken):
                raise BadPlan(f"{title}: without passives that {like!r} doesn't have: {', '.join(map(str, sorted(gone - set(taken))))}")
            alone = {i for v in sets.values() for i in v}
            x["passives"] = wanted([i for i in taken if i not in gone | alone], chosen) + list(x.get("passives", []))
            for n, key in SETS.items():
                x[key] = wanted([i for i in sets[n] if i not in gone], chosen) + list(x.get(key, []))
            # the attribute passives it takes over keep their pick; what it asks for is for the others, unless it names them
            named = {int(i) for v in x.get("attributes", {}).values() if isinstance(v, list) for i in v}
            was = attribute_picks(base.get("attributes", {}), attributes, max(ATTRIBUTES, key=lambda k: cls[f"base_{k}"]))
            now = joined(x, cls["name"], asc["name"] if asc else None, [])[2]
            keep = {k: [i for i in v if i in now and i not in named] for k, v in was.items()}
            left, asked = sorted(now - named - {i for v in keep.values() for i in v}), x.get("attributes", {})
            for k, n in asked.items():
                keep[k] = keep.get(k, []) + ([int(i) for i in n] if isinstance(n, list) else left[:n])
                if not isinstance(n, list):
                    if n > len(left):
                        raise BadPlan(f"{title}: it spends {n} more attribute passives on {k}, but {len(left)} are left")
                    left = left[n:]
            x["attributes"] = keep
            lost = without.get("skills", [])
            groups = [] if lost == "all" else [g for g in base.get("skills", []) if g["gems"][0]["name"] not in lost]
            for g in x["skills"]:
                at = next((i for i, h in enumerate(groups) if h["gems"][0]["name"] == g["gems"][0]["name"]), None)
                groups[len(groups) if at is None else at:len(groups) if at is None else at + 1] = [g]
            x["skills"] = groups
            x["active"] = x.get("active", base.get("active", []))
            x["active_weapon_set"] = x.get("active_weapon_set", base.get("active_weapon_set", 1))
            changed = {slot for slot, item in x.get("items", {}).items() if item != base.get("items", {}).get(slot)}   # its jewels went with the item that was there
            base = {**base, "items": {k: v for k, v in base.get("items", {}).items() if not ((m := affix_check.JEWEL_SLOT.fullmatch(k)) and m[1] in changed)}}
            for part in ("items", "jewels", "config", "custom"):
                x[part] = {k: v for k, v in {**base.get(part, {}), **x.get(part, {})}.items() if v is not None}
            x["jewels"] = {k: v for k, v in x["jewels"].items() if int(k) not in gone}
        elif without:
            raise BadPlan(f"{title}: \"without\" needs \"like\"")
        done[title] = x
    return {**plan, "loadouts": list(done.values())}


def attribute_picks(asked: dict[str, int | list], ids: set[int], most: str) -> dict[str, list[int]]:
    """Which attribute passive gives what: {"int": 12} takes any 12, {"int": [2582, 7741]} those two. The rest give the class's own."""
    if set(asked) - set(ATTRIBUTES):
        raise BadPlan(f"attributes are str, dex and int, not {', '.join(sorted(set(asked) - set(ATTRIBUTES)))}")
    out = {k: [int(i) for i in asked[k]] if isinstance(asked.get(k), list) else [] for k in ATTRIBUTES}
    named = [i for v in out.values() for i in v]
    if set(named) - ids or len(set(named)) < len(named):
        raise BadPlan("attributes: each number must be an attribute passive on the tree, named once")
    left = sorted(ids - set(named))
    count = {k: n for k, n in asked.items() if not isinstance(n, list)}
    if sum(count.values()) > len(left):
        raise BadPlan(f"the tree has {len(left)} attribute passives to spend, the plan spends {sum(count.values())}")
    for k, n in count.items():
        out[k], left = left[:n], left[n:]
    out[most] += left
    return out


def skill_id(gem: str, part: int = 1, stat_set: int = 0) -> str:
    """PoB's own name for a gem's skill, or for a later part of it (a crossbow's ammunition is part 1, its bolts part 2). stat_set: the part must have it."""
    ids = next((g["skills"] for g in pob_facts.rows("gems") if g["name"] == gem), None)
    if ids is None:
        raise BadPlan(f"no gem called {gem!r}")
    own = ids[min(part, len(ids)) - 1]
    if stat_set > 1 and stat_sets(own) < stat_set:   # a crossbow's ammunition has one stat set; its bolts have the explosion
        return next((i for i in ids if stat_sets(i) >= stat_set), own)
    return own


def stat_sets(skill: str) -> int:
    """How many stat sets PoB has for a skill, by its id."""
    return pob_facts.forms().get(skill, 0)


def minion_id(monster: str) -> str:
    """PoB's id for a monster that a Spectre or Companion gem is bound to, from its name or that id."""
    found = next((r["id"] for r in pob_facts.rows("spectres") if monster in (r["id"], r["name"])), None)
    if not found:
        raise BadPlan(f"no spectre or companion monster called {monster!r} in PoB")
    return found


def text_of(value) -> tuple[str, str]:
    """(PoB's attribute for a setting of this type, its text)."""
    if isinstance(value, bool):
        return "boolean", str(value).lower()
    return ("number", f"{value:g}") if isinstance(value, (int, float)) else ("string", str(value))


def own_attack(g: dict) -> str | None:
    """The slot of the weapon whose own attack this group is."""
    m = re.fullmatch(r"(Weapon [12](?: Swap)?) attack", g.get("from") or "")
    return m and m[1]


def source(giver: str, nodes: dict, taken: list[int], worn: dict[str, str], known: dict[str, str]) -> str:
    """How PoB marks a skill that a passive or an item gives."""
    if giver in worn:
        raw = next(raw for raw, number in known.items() if number == worn[giver]).splitlines()
        title, base = raw[1], raw[2] if len(raw) > 2 else ""
        return f"Item:{worn[giver]}:{title}" + (f", {base}" if raw[0].endswith(("UNIQUE", "RARE")) else "")
    for i in taken:
        options = nodes[i].get("options")
        picks = [o.get("name") for o in options.values() if o.get("effectId")] if isinstance(options, dict) else []   # Brew Concoction is taken by its choice's name
        if giver.lower() in (str(name).lower() for name in (tree_path.view(nodes[i]).get("name", ""), *picks)):
            return f"Tree:{i}"
    raise BadPlan(f"\"from\": {giver!r} is neither an item slot nor a passive in this loadout")


def rune_lines(raw: str) -> list[str]:
    """What the runes in an item's text give, without PoB's marks."""
    return [re.sub(r"\{[^}]*\}", "", line).strip() for line in raw.splitlines() if "{rune}" in line]


def wearable_level(pob: Pob, where: str, item: dict, level: int, warnings: list[str]) -> int:
    """The highest item level a rare can have and be worn at this level (it asks for 80% of its level), if its modifiers exist there."""
    most = min(82, -(-5 * (level + 1) // 4) - 1)
    if most == 82:
        return most
    def wrong(at: int) -> set[str]:
        return {why for kind, why in affix_check.check_item(pob.item_text(**item, level=at)["raw"]) if kind == "FAIL"}
    if wrong(most) - wrong(82):
        warnings.append(f"{where}: its modifiers need a higher item level than the {most} that level {level} can wear, so it stays at 82 "
                        "and the planner file shows it later")
        return 82
    return most


def inside(g: dict) -> str:
    """The skill in a group whose first gem only sets others off (Spellslinger, Cast on Critical), when the group doesn't say which part PoB counts."""
    known, gems = obtainable.gem_index(), gems_of(g)
    first = known.get(gems[0]["name"].lower()) or {}
    if "part" in g or len(gems) < 2 or first.get("kind") != "meta" or "Trigger" not in first.get("tags", ""):
        return ""
    return gems[1]["name"] if (known.get(gems[1]["name"].lower()) or {}).get("kind") != "support" else ""


def with_levels(raw: str, where: str, warnings: list[str]) -> str:
    """The item with level 20 on each modifier that grants a skill and names no level: PoB takes such a line as level 1, the game goes by the
    character, and PoB lowers a level the character can't use yet."""
    def named(m: re.Match) -> str:
        warnings.append(f"{where}: \"Grants Skill: {m[2]}\" names no level and PoB would count level 1, so it stands at 20, lowered to what the item's level and the character allow")
        return f"{m[1]}Grants Skill: Level 20 {m[2]}"
    return re.sub(rf"^((?:\{{[^}}\n]*\}})*)Grants Skill: ({'|'.join(map(re.escape, unlevelled()))})[ \t]*$", named, raw, flags=re.M)


@lru_cache(None)
def unlevelled() -> tuple[str, ...]:
    """The skills that a modifier grants without naming a level (the Conquerors' on amulets, belts, body armours and boots)."""
    rows = affix_check.db.rows(obtainable.ROOT / "data/item-mods/mods.jsonl")
    return tuple(sorted({m[1] for r in rows if r["generation_type"] in ("prefix", "suffix") for m in re.finditer(r"^Grants Skill: (?!Level )(.+)$", r["text"], re.M)}))


def with_jewel_sockets(raw: str) -> str:
    """The item with PoB's line for the jewel sockets it has: without it PoB leaves the jewels in them out."""
    have = affix_check.jewel_sockets(raw)
    if not have or re.search(r"^\s*Sockets: ", raw, re.M):
        return raw
    lines = raw.splitlines()
    at = next((i for i, x in enumerate(lines) if x.strip().startswith(("LevelReq:", "Implicits:"))), None)
    return raw if at is None else "\n".join([*lines[:at], "Sockets: " + " ".join("J" * have), *lines[at:]])


def with_item_jewels(plan: dict) -> dict:
    """The plan with the "jewels" of each item in slots of their own, as PoB has them: "Body Armour Jewel Socket 1"."""
    if not any(isinstance(i, dict) and "jewels" in i for x in plan.get("loadouts") or [] for i in x.get("items", {}).values()):
        return plan
    out = []
    for x in plan["loadouts"]:
        items = {}
        for slot, item in x.get("items", {}).items():
            if isinstance(item, dict) and "jewels" in item:
                items |= {f"{slot} Jewel Socket {n}": jewel for n, jewel in enumerate(item["jewels"], 1) if jewel}
                item = {k: v for k, v in item.items() if k != "jewels"}
            items[slot] = item
        out.append({**x, "items": items})
    return {**plan, "loadouts": out}


def item_raw(pob: Pob, where: str, item, warnings: list[str], level: int | None = None) -> str:
    """The item as PoB's text. level: the loadout's, for a rare that names no item level of its own."""
    if isinstance(item, dict) and (kind := item.get("catalyst")):
        if kind not in affix_check.CATALYST_TAGS or not item.get("base"):
            raise BadPlan(f"{where}: \"catalyst\" goes with \"base\" and \"mods\", and is one of {', '.join(affix_check.CATALYST_TAGS)}")
        plain = item_raw(pob, where, {k: v for k, v in item.items() if not k.startswith("catalyst")}, warnings, level)
        top, _, rest = plain.partition("\nItem Level:")
        raw = affix_check.add_modifier_tags(f"{top}\nCatalyst: {kind}\nCatalystQuality: {item.get('catalyst_quality', 20)}\nItem Level:{rest}")
        if not any(affix_check.CATALYST_TAGS[kind] & set(tags.split(",")) for tags in re.findall(r"\{tags:([^}]*)\}", raw)):
            warnings.append(f"{where}: no modifier on it is of the kind a {kind} catalyst raises, so its quality does nothing")
        return pob.read_item(raw)["raw"].strip()
    if isinstance(item, dict) and "listing" in item:
        import listings
        try:
            item = listings.as_typed(str(item["listing"]))
        except LookupError as e:
            raise BadPlan(f"{where}: {e}") from None
        item = pob.read_item(item)["raw"]
    if isinstance(item, str):
        if typed := rune_lines(item):
            used = rune_lines(pob.read_item(item.strip())["raw"])
            if other := [line for line in typed if line not in used]:
                warnings.append(f"{where}: PoB takes a rune's lines from its \"Rune:\" name, so {'; '.join(other)} counts as {'; '.join(used) or 'nothing'}. "
                                "Change the name to change the rune")
        return with_jewel_sockets(with_levels(item.strip(), where, warnings))
    if level and item.get("base") and not item.get("level") and item.get("rarity", "RARE") == "RARE":
        try:
            item = {**item, "level": wearable_level(pob, where, item, level, warnings)}
        except PobError as e:
            raise BadPlan(f"{where}: {e}") from None
    try:
        got = pob.item_text(**item)
    except PobError as e:
        raise BadPlan(f"{where}: {e}") from None
    warnings += [f"{where}: PoB doesn't use the line {line!r}" for line in got["unread"] if line != "Bejewelled"]
    return with_jewel_sockets(with_levels(got["raw"].strip(), where, warnings))


def granted_group(title: str, g: dict, grants: dict[str, list[dict]]) -> dict:
    """A plan's skill group with "from" and PoB's exact "id" filled in when a worn item grants it. grants: {slot: what its item grants}."""
    if g.get("id") or own_attack(g):
        return g
    name, giver = gems_of(g)[0]["name"].lower(), g.get("from")
    if not giver:
        found = {slot: s for slot, skills in grants.items() for s in skills if s["only"] and s["name"].lower() == name}
        return {**g, "from": next(iter(found)), "id": next(iter(found.values()))["id"]} if len(found) == 1 else g
    if not grants.get(giver):
        return g
    found = next((s for s in grants[giver] if s["name"].lower() == name), None)
    if not found:
        raise BadPlan(f"{title}: {giver} gives no skill called {gems_of(g)[0]['name']!r}; it gives {', '.join(s['name'] for s in grants[giver])}")
    return {**g, "id": found["id"]}


def compose(plan: dict, pob: Pob, warnings: list[str]) -> str:
    """The plan as a build file's text, before PoB has worked anything out."""
    known_parts(plan)
    plan = full(plan, warnings)
    tree = tree_data()
    cls, asc_number, asc = who(tree, plan.get("class", ""), plan.get("ascendancy"))
    tree_path.seen_as(cls["name"], asc["name"] if asc else "")
    loadouts = plan.get("loadouts")
    if not loadouts:
        raise BadPlan("a plan needs at least one loadout")
    most = max(ATTRIBUTES, key=lambda k: cls[f"base_{k}"])
    root = ET.Element("PathOfBuilding2")
    ET.SubElement(root, "Build", className=cls["name"], ascendClassName=asc["name"] if asc else "None", characterLevelAutoMode="false",
                  mainSocketGroup="1", targetVersion="0_1", viewMode="TREE", level=str(level_in(loadouts[0].get("name", "")) or plan.get("level", 1)))
    specs = ET.SubElement(root, "Tree", activeSpec="1")
    skills = ET.SubElement(root, "Skills", activeSkillSet="1")
    items = ET.SubElement(root, "Items", activeItemSet="1")
    configs = ET.SubElement(root, "Config", activeConfigSet="1")
    if plan.get("notes"):
        ET.SubElement(root, "Notes").text = f"\n{plan['notes']}\n"
    known: dict[str, str] = {}
    grants: dict[str, list[dict]] = {}   # by the item's number

    def item_id(where: str, item, level: int | None, affine: bool = False) -> str:
        raw = item_raw(pob, where, item, warnings, level)
        if affine and "\nCatalyst: " not in raw:   # an affinity counts the worn items by the tags of their modifiers, which a typed item lacks
            raw = affix_check.add_modifier_tags(raw)
        if raw not in known:
            known[raw] = str(len(known) + 1)
            node = ET.Element("Item", id=known[raw])
            node.text = f"\n{raw}\n"
            items.insert(len(known) - 1, node)
        return known[raw]

    for n, x in enumerate(loadouts, 1):
        title = x.get("name", "")
        if level_in(title) is None and not plan.get("level"):
            raise BadPlan(f"loadout {n} needs its level in its name, such as \"Full juice (lvl 95)\", or a \"stage\"")
        at_level = level_in(title) or plan.get("level")
        affine = any(AFFINITY.search(str(i)) for i in (*x.get("items", {}).values(), *x.get("jewels", {}).values()))
        taken, sets, attributes, chosen = joined(x, cls["name"], asc["name"] if asc else None, warnings)
        if left := no_rewards(taken, at_level or 0):
            warnings.append(f"{title}: {left}")
        spec = ET.SubElement(specs, "Spec", title=title, treeVersion="1_0", nodes=",".join(map(str, taken)), masteryEffects="",
                             classInternalId=str(cls["integerId"]), ascendClassId=str(asc_number),
                             ascendancyInternalId=asc["internalId"] if asc else "")
        for w, ids in sets.items():
            if ids:
                ET.SubElement(spec, f"WeaponSet{w}", nodes=",".join(map(str, ids)))
        sockets = ET.SubElement(spec, "Sockets")
        for node, jewel in x.get("jewels", {}).items():
            if int(node) not in taken and not from_an_item(int(node)):
                raise BadPlan(f"{title}: the jewel socket {node} isn't on the tree; add it to passives")
            ET.SubElement(sockets, "Socket", nodeId=str(node), itemId=item_id(f"{title}, jewel {node}", jewel, at_level))
        picks = attribute_picks(x.get("attributes", {}), attributes, most)
        overrides = ET.SubElement(spec, "Overrides")
        for node, option in chosen.items():
            ET.SubElement(overrides, "VariantOverride", nodeId=str(node), effectId=str(option))
        ET.SubElement(overrides, "AttributeOverride", {ATTRIBUTES[k]: ",".join(map(str, v)) for k, v in picks.items()})
        skill_set = ET.SubElement(skills, "SkillSet", id=str(n), title=title)
        worn = {slot: item_id(f"{title}, {slot}", item, at_level, affine) for slot, item in x.get("items", {}).items()}
        for raw, number in known.items():
            if number not in grants:
                grants[number] = pob.read_item(raw)["skills"] if "Grants Skill" in raw else []
        for g in x.get("skills", []):
            g = granted_group(title, g, {slot: grants[number] for slot, number in worn.items()})
            part = str(g.get("part", 1))
            if held := inside(g):
                warnings.append(f"{title}: {gems_of(g)[0]['name']} sets off {held}, and PoB shows {gems_of(g)[0]['name']} itself, which deals nothing: \"part\": 2 on the skill counts {held}")
            group = ET.SubElement(skill_set, "Skill", enabled="true", includeInFullDPS=str(bool(g.get("full_dps"))).lower(), label=g.get("label", ""),
                                  mainActiveSkill=part, mainActiveSkillCalcs=part,
                                  **{f"set{s}": str(s == 3 or g.get("weapon_set", s) == s).lower() for s in (1, 2, 3)})
            if g.get("count", 1) != 1:
                group.set("groupCount", str(g["count"]))
            if g.get("from") in worn:
                group.set("slot", g["from"])
            if own_attack(g):
                group.set("slot", own_attack(g))
                group.set("source", "Default Attack")
            elif g.get("from"):
                group.set("source", source(g["from"], tree["nodes"], taken, worn, known))
            for i, gem in enumerate(gems_of(g)):
                if odd := set(gem) - GEM_KEYS:
                    raise BadPlan(f"{title}: {gem['name']} has {', '.join(sorted(odd))}, which a gem doesn't take. part, stat_set, count, from and full_dps go on the skill, beside \"gems\"")
                first = g if i == 0 else {}
                if (at_level or 0) >= 20 and not g.get("from") and "level" not in {*gem, *first} and gem["name"] in obtainable.allowed("skills"):
                    warnings.append(f"{title}: {gem['name']} has no \"level\", so it stands at level 1 with quality 0")
                node = ET.SubElement(group, "Gem", nameSpec=gem["name"], level=str(gem.get("level", first.get("level", 1))),
                              quality=str(gem.get("quality", first.get("quality", 0))), enabled="true", enableGlobal1="true", enableGlobal2="true",
                              count=str(gem.get("copies", 1)), corrupted=str(bool(gem.get("corrupted"))).lower(),
                                     corruptLevel=str(gem.get("corrupt_level", 0)))
                if gem.get("stages"):
                    node.set("skillStageCount", str(gem["stages"]))
                if gem.get("minion"):
                    monster = minion_id(gem["minion"])
                    node.set("skillMinion", monster)
                    kind = "BeastCompanion" if gem["name"].startswith("Companion") else "Spectre"
                    own = "SummonBeast" if kind == "BeastCompanion" else "SummonSpectre"   # PoB finds these two by id, not by name
                    node.set("gemId", f"Metadata/Items/Gems/SkillGem{own}")
                    node.set("variantId", own)
                    if not any(b.get("id") == monster for b in root.find("Build").iterfind(kind)):
                        ET.SubElement(root.find("Build"), kind, id=monster)
                if first.get("from") or first.get("id"):
                    node.set("skillId", g.get("id") or skill_id(gem["name"]))  # else PoB makes a second group for it and drops this one
                if first.get("stat_set"):
                    for tag in ("StatSetIndex", "StatSetCalcsIndex"):
                        ET.SubElement(node, tag, grantedEffect=g["id"] if g.get("id") and part == "1" else skill_id(gem["name"], int(part), int(first["stat_set"])), index=str(first["stat_set"]))
        numbers = {number: raw for raw, number in known.items()}
        warnings += [f"{title}, {slot}: {why}" for slot, why in affix_check.jewels_worn(worn, numbers)]
        item_set = ET.SubElement(items, "ItemSet", id=str(n), title=title, weaponSet=str(x.get("active_weapon_set", 1)))
        for slot, number in worn.items():
            ET.SubElement(item_set, "Slot", name=slot, itemId=number, **({"active": "true"} if slot in x.get("active", []) else {}))
        config = ET.SubElement(configs, "ConfigSet", id=str(n), title=title)
        for name, value in x.get("config", {}).items():
            kind, text = text_of(value)
            ET.SubElement(config, "Input", {"name": name, kind: text})
        for why, line in x.get("custom", {}).items():
            ET.SubElement(config, "CustomModifierBlock", enabled="true", title=why).text = f"\n{line}\n"
    return build_xml.text_of(ET.ElementTree(root))


def item_text_of(node: ET.Element) -> str:
    """A saved item's text with each roll in it; the file keeps the rolls beside the text."""
    lines = (node.text or "").strip().split("\n")
    first = next((n for n, line in enumerate(lines) if line.startswith("Implicits:")), None)
    for roll in node.findall("ModRange") if first is not None else ():
        n = first + int(roll.get("id"))
        if n < len(lines) and re.search(r"\(-?[\d.]+-", lines[n]) and "{range:" not in lines[n]:
            tags = re.match(r"(?:\{[^}]*\})*", lines[n])[0]
            lines[n] = f"{tags}{{range:{roll.get('range')}}}{lines[n][len(tags):]}"
    return "\n".join(lines)


def plan_of(build: Path, loadout: str | None = None) -> dict:
    """The plan that makes this build again. It leaves out what a plan can't hold: gems that are switched off."""
    root, nodes = build_xml.parse(build).getroot(), tree_data()["nodes"]
    items = {i.get("id"): item_text_of(i) for i in root.iterfind("Items/Item")}
    asc = root.find("Build").get("ascendClassName")
    plan = {"class": root.find("Build").get("className"), "ascendancy": None if asc in (None, "None") else asc, "loadouts": []}
    tree_path.seen_as(plan["class"], plan["ascendancy"])

    def titled(path: str, title: str) -> ET.Element:
        sets = root.findall(path)
        found = next((e for e in sets if e.get("title", "") == title), sets[0] if len(sets) == 1 else None)  # one set serves every loadout
        if found is None:
            raise BadPlan(f"{build.name}: the loadout {title!r} has no {path.split('/')[-1]} of its own")
        return found

    for spec in root.iterfind("Tree/Spec"):
        title = spec.get("title", "")
        if loadout and loadout != title:
            continue
        gear, config = titled("Items/ItemSet", title), titled("Config/ConfigSet", title)
        slots = {s.get("name"): s.get("itemId") for s in gear.iterfind("Slot") if s.get("itemId") in items}
        chosen = {int(v.get("nodeId")): int(v.get("effectId")) for v in spec.iterfind("Overrides/VariantOverride")}
        picks = spec.find("Overrides/AttributeOverride")

        alone = {n: [int(i) for i in w.get("nodes", "").split(",") if i] if (w := spec.find(f"WeaponSet{n}")) is not None else [] for n in SETS}
        once = {i for v in alone.values() for i in v}
        on_tree = {i for i in spec.get("nodes").split(",") if i}   # PoB keeps the picks of attribute passives that were given back

        def group(s: ET.Element) -> dict:
            gems = [{"name": g.get("nameSpec"), "level": int(g.get("level")), "quality": int(g.get("quality")), "corrupted": g.get("corrupted") == "true",
                     **({"corrupt_level": int(g.get("corruptLevel"))} if g.get("corruptLevel", "0") not in ("0", "nil") else {}),
                     **({"stages": int(g.get("skillStageCount"))} if (g.get("skillStageCount") or "").isdigit() else {}),
                     **({"copies": int(g.get("count"))} if (g.get("count") or "").isdigit() and int(g.get("count")) > 1 else {}),
                     **({"minion": g.get("skillMinion")} if g.get("skillMinion") and g.get("nameSpec", "").startswith(("Spectre", "Companion")) else {})}
                    for g in s.iterfind("Gem") if g.get("enabled") == "true"]
            g = {"gems": gems, "full_dps": s.get("includeInFullDPS") == "true", "part": int(s.get("mainActiveSkill")) if (s.get("mainActiveSkill") or "").isdigit() else 1, "label": s.get("label") or ""}
            if s.get("groupCount"):
                g["count"] = float(s.get("groupCount"))
            if (own := s.find("Gem/StatSetIndex")) is not None:
                g["stat_set"] = int(own.get("index"))
            if "false" in (s.get("set1"), s.get("set2")):
                g["weapon_set"] = 1 if s.get("set1") == "true" else 2
            kind, _, rest = (s.get("source") or "").partition(":")
            if kind == "Tree":
                g["from"] = tree_path.view(nodes[int(rest)])["name"]
            elif kind == "Item":
                g["from"] = s.get("slot") or next(k for k, v in slots.items() if v == rest.split(":")[0])
            elif kind:
                g |= {"from": f"{s.get('slot')} attack", "id": s.find("Gem").get("skillId")}
            elif not s.find("Gem").get("nameSpec") and s.find("Gem").get("skillId"):
                g["id"] = s.find("Gem").get("skillId")  # a skill PoB has no name for, such as the explosion of Shadow Illusion
            return g

        def setting(i: ET.Element):
            return i.get("boolean") == "true" if i.get("boolean") else float(i.get("number")) if i.get("number") else i.get("string")

        groups = [group(s) for s in titled("Skills/SkillSet", title).iterfind("Skill")
                  if s.get("enabled") == "true" and not of_another_choice(s, chosen) and any(g.get("enabled") == "true" for g in s.iterfind("Gem")) and ((s.get("source") or "Tree:").startswith(("Tree:", "Item:"))
                                                     or s.get("source") == "Default Attack" and s.get("slot") and len(s.findall("Gem")) > 1)]
        plan["loadouts"].append({
            "name": title, "passives": wanted([int(i) for i in spec.get("nodes").split(",") if i and int(i) not in once], chosen),
            **{SETS[n]: wanted(v, chosen) for n, v in alone.items() if v},
            "attributes": {k: [int(i) for i in picks.get(v, "").split(",") if i in on_tree] for k, v in ATTRIBUTES.items()} if picks is not None else {},
            "skills": sorted(groups, key=lambda g: own_attack(g) is not None),   # the first one is the main skill
            "items": {slot: items[i] for slot, i in slots.items()},
            "active": [s.get("name") for s in gear.iterfind("Slot") if s.get("active") == "true" and s.get("name") in slots],
            **({"active_weapon_set": hand} if (hand := int(gear.get("weaponSet") or (2 if gear.get("useSecondWeaponSet") == "true" else 1))) != 1 else {}),
            "jewels": {s.get("nodeId"): items[s.get("itemId")] for s in spec.iterfind("Sockets/Socket")
                       if s.get("itemId") in items and (s.get("nodeId") in on_tree or from_an_item(int(s.get("nodeId"))))},  # one in a socket not taken does nothing
            "config": {i.get("name"): setting(i) for i in config.iterfind("Input")},
            "custom": {c.get("title") or f"custom {n}": (c.text or "").strip() for n, c in enumerate(config.iterfind("CustomModifierBlock"), 1)
                       if c.get("enabled") == "true" and (c.text or "").strip()}})
    if any(level_in(x["name"]) is None for x in plan["loadouts"]):
        plan["level"] = int(root.find("Build").get("level"))
    if not plan["loadouts"]:
        raise BadPlan(f"{build.name} has no loadout {loadout!r}")
    return plan


def of_another_choice(group: ET.Element, chosen: dict[int, int]) -> bool:
    """Whether a saved skill group belongs to a choice of a passive that isn't the one made (Formative Years: older files hold all three)."""
    kind, _, node = (group.get("source") or "").partition(":")
    if kind != "Tree" or not node.isdigit() or int(node) not in chosen or group.find("Gem") is None:
        return False
    gives = {o.get("effectId"): " ".join(map(str, o["stats"].values())).lower() for o in tree_data()["nodes"][int(node)]["options"].values() if o.get("stats")}
    line = f"grants skill: {(group.find('Gem').get('nameSpec') or '').lower()}"
    return line not in gives.get(chosen[int(node)], line) and any(line in text for text in gives.values())


def shorten(plan: dict) -> dict:
    """The same build in fewer words: each loadout as what it changes on the most similar one before it, and only the passives that the
    rest follow from. full() of it gives the same passives, gems, items and settings."""
    cls, asc = plan["class"], plan.get("ascendancy")
    nodes, out, before = tree_data()["nodes"], [], []
    tree_path.seen_as(cls, asc)

    def size(x) -> int:
        return len(json.dumps(x))

    def ends(start: list, want: list, others: set[int]) -> list:
        """The passives of want that must be named, after start, for the rest to follow."""
        goal = set(join(nodes, [*start, *want], cls, asc, [])[0]) | others
        named, step = sorted(want, key=lambda i: isinstance(i, str) or bool(nodes[i].get("isNotable") or nodes[i].get("isKeystone"))), 32

        def same(row: list) -> bool:
            try:
                return set(join(nodes, [*start, *row], cls, asc, [])[0]) | others == goal
            except BadPlan:
                return False
        while step:
            at = 0
            while at < len(named):
                if same(fewer := named[:at] + named[at + step:]):
                    named = fewer
                else:
                    at += step
            step //= 2
        for n, i in enumerate(named):
            name = tree_path.view(nodes[i])["name"] if isinstance(i, int) else None
            if name and nodes[i].get("isNotable") and same(renamed := [*named[:n], name, *named[n + 1:]]):
                named = renamed
        return named

    def line(g: dict) -> dict:
        g = {k: v for k, v in g.items() if v not in ("", False) and (k, v) != ("part", 1)}
        if not any(gem.keys() - {"name", "level", "quality", "corrupted"} or gem.get("corrupted") or re.search(r" \+ | \d+$", gem["name"]) for gem in g["gems"]):
            g["gems"] = " + ".join(f"{m['name']} {m['level']}/{m['quality']}" if m["quality"] else f"{m['name']} {m['level']}" if m["level"] != 1 else m["name"] for m in g["gems"])
        return g

    for x in plan["loadouts"]:
        taken, sets, attributes, chosen = joined(x, cls, asc, [])
        tries = [{**x, "skills": [line(g) for g in x["skills"]]}]
        for y, had, had_sets, had_attributes in before:
            alone, was = {i for v in sets.values() for i in v}, {i for v in had_sets.values() for i in v}
            # a passive that moves between "both sets" and one set is taken away and named again
            moved = {i for i in had if (i in was) != (i in alone)} | {i for n in SETS for i in had_sets[n] if i not in sets[n]}
            gone = sorted(set(had) - set(taken) | moved)
            picks = {k: [i for i in v if i not in had_attributes[k] or i in gone] for k, v in x["attributes"].items()}
            z = {"name": x["name"], "like": y["name"], "passives": wanted([i for i in taken if i not in alone and (i not in had or i in gone)], chosen),
                 **{SETS[n]: wanted([i for i in v if i not in had or i in gone], chosen) for n, v in sets.items()}, "attributes": {k: v for k, v in picks.items() if v}}
            for part in ("items", "jewels", "config", "custom"):
                z[part] = {k: v for k, v in x[part].items() if y[part].get(k) != v} | {k: None for k in y[part] if k not in x[part]}
            if x.get("active_weapon_set", 1) != y.get("active_weapon_set", 1):
                z["active_weapon_set"] = x.get("active_weapon_set", 1)
            if x["active"] != y["active"]:
                z["active"] = x["active"]
            first = [g["gems"][0]["name"] for g in x["skills"]]
            lost = [g["gems"][0]["name"] for g in y["skills"] if g["gems"][0]["name"] not in first]
            kept = [g["gems"][0]["name"] for g in y["skills"] if g["gems"][0]["name"] in first]
            if len(set(first)) == len(first) and kept == first[:len(kept)]:
                z["skills"] = [line(g) for g in x["skills"] if g not in y["skills"]]
            else:
                lost, z["skills"] = "all", [line(g) for g in x["skills"]]
            z["without"] = {k: v for k, v in (("passives", gone), ("skills", lost)) if v}
            tries.append(z)
        best = min(tries, key=size)
        base = next((b for b in before if b[0]["name"] == best.get("like")), None)
        gone = set(best.get("without", {}).get("passives", []))
        alone = {i for v in (base[2] if base else {}).values() for i in v}
        start = [i for i in base[1] if i not in gone | alone] if base else []
        best["passives"] = ends(start, best["passives"], set())
        both = sorted(join(nodes, [*start, *best["passives"]], cls, asc, [])[0])
        for n, key in SETS.items():
            if best.get(key):
                best[key] = ends([*both, *([i for i in base[2][n] if i not in gone] if base else [])], best[key], set())
        out.append({k: v for k, v in best.items() if v not in ({}, [], "") or k == "active" and base})
        before.append((x, taken, sets, x["attributes"]))
    return {**plan, "loadouts": out}


def missing(pob: Pob, x: dict) -> list[str]:
    """What the plan asked for that PoB didn't take."""
    def plain(name: str) -> str:
        return re.sub(r"^(?:Summon |Tamed )?(Spectre|Companion)\b.*", r"\1", name)   # PoB puts the monster's name in, or "Summon" before it

    seen, out = pob.view(), []
    groups = list(seen["groups"])
    for i, g in enumerate(x.get("skills", [])):
        asked = [plain(gem["name"]) for gem in gems_of(g)]
        # PoB moves the groups that a passive or an item gives, so find each by its skill
        group = next((h for h in groups if h["gems"] and plain(h["gems"][0]["name"]) == asked[0] and (h.get("source") or not g.get("from"))), None)
        if group is None:
            out.append(f"{g['from']} gives no skill called {asked[0]!r}" if g.get("from") else f"no gem called {asked[0]!r}")
            continue
        groups.remove(group)
        if i == 0 and not group["main"]:
            out.append(f"PoB doesn't take {asked[0]!r} as the main skill")
        got = {plain(gem["name"]) for gem in group["gems"] if not gem.get("error")}
        out += [f"no gem called {name!r}, or it needs \"from\" because a passive or an item gives it" for name in asked if name not in got]
    slots = {i["slot"] for i in seen["items"] or []}
    out += [f"nothing could be put in {slot!r}" for slot in x.get("items", {}) if slot not in slots]
    return out


def ascendancy_costs(x: dict, cls: str, ascendancy: str) -> str:
    """What each ascendancy passive this loadout names costs, with the way to it, in the order they are named."""
    nodes, had, out = tree_path.ascendancy_nodes(tree_data()["nodes"], ascendancy), 0, []
    names = [w for w in x.get("passives", [])]
    for n, name in enumerate(names, 1):
        taken = join(tree_data()["nodes"], names[:n], cls, ascendancy, [])[0]
        spent = sum(i in nodes and not nodes[i].get("isAscendancyStart") and not nodes[i].get("isMultipleChoiceOption") for i in taken)
        if spent > had:
            out.append(f"{nodes[name]['name'] if isinstance(name, int) else name} {spent - had}")
            had = spent
    return ", ".join(out)


def not_taken(text: str, plan: dict) -> list[str]:
    """Stages and stat sets the plan asks for that PoB dropped, read from the build as it saves it."""
    root, out = ET.fromstring(text), []
    for x, skills in zip(plan["loadouts"], root.iterfind("Skills/SkillSet")):
        saved = list(skills.iterfind("Skill"))
        for g in x.get("skills", []):
            gems = gems_of(g)
            group = next((s for s in saved if (s.find("Gem").get("nameSpec") if s.find("Gem") is not None else None) == gems[0]["name"] and (s.get("label") or "") == g.get("label", "")), None)
            if group is None:
                continue
            saved.remove(group)
            for gem, node in zip(gems, group.iterfind("Gem")):
                if gem.get("stages", 1) != 1 and node.get("skillStageCount") != str(gem["stages"]):
                    out.append(f"{x['name']}: PoB counts no stages for {gem['name']}, so what they add is missing from its numbers. Add it under \"custom\"")
            got = {s.get("index") for s in group.iterfind("Gem/StatSetIndex")}
            if g.get("stat_set") and str(g["stat_set"]) not in got:
                out.append(f"{x['name']}: PoB didn't take stat_set {g['stat_set']} of {gems[0]['name']}: it shows {', '.join(sorted(map(str, got))) or 'its first'}")
    return out


def weaker(pob: Pob) -> list[str]:
    """Skills of worn items that have a lower level here than the item gives."""
    seen, out = pob.view(), []
    given = [g for g in seen["groups"] if (g.get("source") or "").startswith("Item:") and g.get("slot") and g["gems"]]
    texts = pob.describe()["items"] if given else {}
    for g in given:
        first, raw = g["gems"][0], texts.get(g["slot"], "")
        full_level = next((s["level"] for s in (pob.read_item(raw)["skills"] if raw else []) if s["name"] == first["name"]), None)
        if full_level and first["level"] < full_level:
            out.append(f"{first['name']} from {g['slot']} is level {first['level']} here, not the {full_level} its item gives: the character's level or attributes are too low for more")
    return out


def stronger_shock(pob: Pob, x: dict) -> list[str]:
    """The Shock typed in the settings that PoB leaves out because the build's own is stronger, with the line that makes it count."""
    typed = x.get("config", {}).get("conditionShockEffect")
    if not isinstance(typed, (int, float)) or isinstance(typed, bool):
        return []
    shown = next((f["shown"] for f in pob.explain("Non-Damaging Ailments: Current Shock")["found"]), "")
    now = float(shown.rstrip("%")) if re.fullmatch(r"\d+(?:\.\d+)?%", shown) else 0.0
    if now <= typed or re.search(r"Nearby Enemies take [\d.]+% reduced Damage", "\n".join(x.get("custom", {}).values())):
        return []
    return [f"the Shock typed in the settings ({typed:g}%) does nothing: PoB counts the strongest, and this build's own hits give {now:g}%. To count {typed:g}% type in, "
            f"under \"custom\", \"Nearby Enemies take {now - typed:g}% reduced Damage\""]


class NoCharmSlot(BadPlan):
    """Charms beyond the slots that this loadout's belt and other gear give: where is {loadout's name: [slots]}."""

    def __init__(self, where: dict[str, list[str]]):
        super().__init__("; ".join(f"{name}: no charm slot for {', '.join(slots)}" for name, slots in where.items()))
        self.where = where


def make(plan: dict, out: Path) -> tuple[list[dict], list[str]]:
    """Write the build. Returns ([{"loadout", "points", "ascendancy_points", and PoB's numbers}], warnings). Charms the belt has no slot for
    are left out, with a warning: another belt can have fewer slots than the one before."""
    warnings: list[str] = []
    known_parts(plan)
    plan = full(plan, warnings)
    try:
        return written(copy.deepcopy(plan), out, list(warnings))
    except NoCharmSlot as e:
        for x in plan["loadouts"]:
            for slot in e.where.get(x["name"], []):
                del x["items"][slot]
                x["active"] = [s for s in x.get("active", []) if s != slot]
        return written(plan, out, warnings + [f"{name}: {', '.join(slots)} left out: the gear gives no slot for {'it' if len(slots) == 1 else 'them'}" for name, slots in e.where.items()])


def no_charm_slot(warnings: list[str]) -> list[str]:
    """Of make()'s warnings, those about charms it left out: for a tool that keeps the others to itself."""
    return [w for w in warnings if "left out: the gear gives no slot" in w]


def written(plan: dict, out: Path, warnings: list[str]) -> tuple[list[dict], list[str]]:
    """make() for a plan whose loadouts are written out in full."""
    with Pob() as pob:
        text = compose(plan, pob, warnings)
        draft = out.with_name(f"{out.stem}.part.xml")
        draft.write_text(text, encoding="utf-8")
        try:
            pob.load(draft)
            rows, charms = [], {}
            for x in reversed(plan["loadouts"]):  # the first loadout stays the open one
                m = pob.loadout(x["name"])["base"]
                points = pob.view()["points"]
                rows.insert(0, {"loadout": x["name"], "points": points["used"], "ascendancy_points": points["ascendancy"], **m})
                warnings += [f"{x['name']}: PoB doesn't use the typed line {u['line']!r} ({u['where']})" for u in pob.unread() if u["kind"] == "custom modifier"]
                if points["ascendancy"] > ASCENDANCY_POINTS:
                    warnings.append(f"{x['name']}: {points['ascendancy']} ascendancy points, and a character has {ASCENDANCY_POINTS}: "
                                    + ascendancy_costs(x, *(w["name"] for w in who(tree_data(), plan["class"], plan["ascendancy"])[::2])))
                lost = missing(pob, x)
                if spare := [c for c in x.get("items", {}) if f"nothing could be put in {c!r}" in lost and re.fullmatch(r"Charm \d+", c)]:
                    charms[x["name"]] = spare
                    lost = [w for w in lost if w not in {f"nothing could be put in {c!r}" for c in spare}]
                if lost:
                    raise BadPlan(f"{x['name']}: " + "; ".join(lost))
                warnings += [f"{x['name']}: {line}" for line in [*weaker(pob), *stronger_shock(pob, x)]]
            if charms:
                raise NoCharmSlot(charms)
            text = pob.text()
            warnings += not_taken(text, plan)
            out.write_text(text, encoding="utf-8")
        except PobError as e:
            raise BadPlan(str(e)) from None
        finally:
            draft.unlink(missing_ok=True)
    return rows, warnings


def in_game(plan: dict, dev: Path, folder: Path) -> tuple[Path, list[str]]:
    """Write the game's planner file beside the PoB file. folder: where a kept file's path starts."""
    import ingame_build  # it needs this file's loader

    x = plan["in_game"]
    if odd := set(x) - {"stages", "gear_only", "description", "add", "keep", "name", "ascended", "respec", "show_all_from", "wait"}:
        raise BadPlan(f"in_game has no {', '.join(sorted(odd))}")
    if not x.get("stages"):
        raise BadPlan("in_game needs its stages: {\"1\": \"<loadout>\"}")
    name = x.get("name") or ingame_build.base_name(dev)
    out = dev.with_name(f"{name}.build")
    kept = folder / x["keep"] if x.get("keep") else None
    others = [p.name for p in ingame_build.rivals(dev.parent, name) if not kept or p.resolve() != kept.resolve()]
    if out.exists() or others:
        raise BadPlan(f"a build has one planner file. Move these out first: {', '.join(others) or out.name}")
    stages = [(int(level), title, part == "gear_only") for part in ("stages", "gear_only") for level, title in x.get(part, {}).items()]
    try:
        build, told = ingame_build.make(dev, stages, name, json.loads(kept.read_text(encoding="utf-8")) if kept else None, x.get("description"), x.get("add"),
                                        ascended=x.get("ascended", ingame_build.TOP),
                                        respecs={int(level): None if names == "any" else names for level, names in x.get("respec", {}).items()},
                                        show_all_from=int(x.get("show_all_from") or 0), wait=x.get("wait"))
    except (ingame_build.BadPlan, PobError) as e:
        raise BadPlan(f"in_game: {e}") from None
    out.write_text(json.dumps(build, indent=1, ensure_ascii=False), encoding="utf-8")
    return out, told


def unjudged(plan: dict, out: Path) -> str:
    """Why this plan isn't made into stages yet: a build's stages are made once somebody else has judged the idea from one of them (decision 0078)."""
    import jobs
    import review_causes
    job = jobs.current() or {}
    if job.get("kind") != "build" or len(plan.get("loadouts") or []) < 3:      # a draft, or one beside another to compare
        return ""
    why = review_causes.idea(out.name, job.get("id"))
    return why and (f"NOT MADE: {why}. Its stages come after that. Give one fresh agent the draft of its last stage and its ten answers of its idea:\n  python tools/last_read.py pack concept \"{out.stem.removesuffix(' - dev')}\" "
                    "--show <draft.xml> --message <the ten answers> --asked \"<their words>\"")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan", nargs="?", type=Path)
    ap.add_argument("-o", "--out", type=Path)
    ap.add_argument("--example", action="store_true", help="print a plan to start from")
    ap.add_argument("--from", dest="build", type=Path, metavar="BUILD", help="print the plan of a build file")
    ap.add_argument("--short", action="store_true", help="with --from: in as few words as give the same build")
    ap.add_argument("--loadout", help="with --from: only this loadout")
    ap.add_argument("--anyway", action="store_true", help="make it also with gems, items or passives 1.0 doesn't have, for an old build")
    a = ap.parse_args()
    if a.example:
        print(json.dumps(EXAMPLE, indent=1))
        return 0
    if a.build:
        try:
            plan = plan_of(a.build, a.loadout)
            print(json.dumps(shorten(plan) if a.short else plan, indent=1, ensure_ascii=False))
        except (BadPlan, OSError, ET.ParseError) as e:
            print(e, file=sys.stderr)
            return 1
        return 0
    if not a.plan or not a.out:
        ap.error("give a plan and -o <file.xml>")
    job_guide.say("build", "make")
    if a.out.exists() and Path(tempfile.gettempdir()).resolve() in a.out.resolve().parents:
        a.out.unlink()   # a try-out: made again and again while planning
    if a.out.exists():
        print(f"NOT MADE: {a.out} exists already and still holds the older build. Give another name: outside the temp folder this never writes over a build.", file=sys.stderr)
        return 2
    try:
        plan = json.loads(a.plan.read_text(encoding="utf-8"))
        if why := unjudged(plan, a.out):
            print(why, file=sys.stderr)
            return 2
        rows, warnings = make(plan, a.out)
    except (BadPlan, ValueError, KeyError) as e:
        print(f"{a.plan.name}: {f'missing {e}' if isinstance(e, KeyError) else e}", file=sys.stderr)
        return 1
    gone = sorted({f"{thing} ({why})" for level, _, thing, why in obtainable.check_xml(a.out) if level == "FAIL"})
    if gone and not a.anyway:
        a.out.unlink()
        print(f"NOT MADE: 1.0 doesn't have {'; '.join(gone)}. Take something else, or add --anyway to make it all the same, such as an old build.", file=sys.stderr)
        return 1
    wrong = sorted({f"{thing}: {why}" for level, thing, why in affix_check.check_xml(a.out) if level == "FAIL"})
    if wrong and not a.anyway:
        a.out.unlink()
        print("NOT MADE: these items can't exist. " + ". ".join(wrong) + ". Change them, or add --anyway to make it all the same.", file=sys.stderr)
        return 1
    for r in rows:
        print(f"{r['loadout']}: {r['points']} passive points, {r['ascendancy_points']} ascendancy, {r['dps']:,.0f} DPS, {r['ehp']:,.0f} effective life, "
              f"resistances {r['fire_res']:g}/{r['cold_res']:g}/{r['lightning_res']:g}/{r['chaos_res']:g}")
    for w in warnings:
        print(f"note: {w}")
    if plan.get("in_game"):
        try:
            path, told = in_game(plan, a.out, a.plan.parent)
        except (BadPlan, ValueError, OSError) as e:
            print(f"Saved {a.out}, but no planner file: {e}", file=sys.stderr)
            return 1
        print("\n".join([*told, f"Saved {path}"]))
    print(f"Saved {a.out}. Next: python tools/task.py finish build \"{a.out}\"")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
