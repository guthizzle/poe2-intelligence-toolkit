#!/usr/bin/env python3
"""One in-game planner file (.build) for a whole build, from its first level to its finished version.

The owner (2026-12-23): one file per variant is not needed; one file should cover level 1 to the finish.
PoB's own export writes a file per loadout. This merges the stages you name into one, each shown from the level you give.

Usage:
  python tools/ingame_build.py "<build> - dev.xml" -o "<folder>/<build>.build" \\
      --stage "1=Levels 1-20 (lvl 20)" --stage "21=Levels 20-40 (lvl 40)" ... --stage "91=Full juice (lvl 95)"
      [--gear-only "65=Levels 60-80 (lvl 80)"] [--keep "<old>.build"] [--name "<build>"] [--description "<text>" | --add "<text>"]

  --stage      a loadout whose tree, gems and gear are used from that level. The last one is the finished version. Leave
               side variants out. Each stage's passives must contain the stage's before it, or nothing is written.
               A build without levelling stages is one stage: --stage "1=<loadout>".
  --gear-only  a loadout whose gems and gear are used, but whose tree leaves the road to the finished version. The road's own
               passives are shown, also when it is the first stage, and PoB measures the gear on them: a resistance under 75% or a missing attribute is an error.
               Below level 65 a low resistance passes where the build's reasons file gives the reason build_check.py asks for (resistance:fire).
  --respec     passives given back when the stage of this level starts, as you planned it: --respec "65=Blackflame Covenant,12345" names each
               one (id or name), --respec 85 alone lets that stage have any other tree. They end at the level before. Without this a
               stage that gives passives back is refused, with the line that would allow it.
               The description then says what to give back in which order, and each new passive its number (tools/respec_order.py).
  --character  the saved character (tools/characters.py) that begins with this file: its first stage says the same for the tree it has now.
  --keep       take everything below the first listed level from this file as it is: hand-written notes, levels and order.
               List only the stages after it then. Passives keep their order, and their levels unless the points moved.
  --attribute  the choice for an attribute passive of the finished tree that the PoB file leaves open. It says which are.
  --add        text put after the kept file's description.
  --show-all-from  from this level the whole finished tree, its gems and its gear show at once, and each passive still to come says which
               it is in the order and the level its point comes. A gear piece still waits until it can be worn.
  --ascended   the level by which all ascendancy points are had, for a run that gets boosted through the trials.
               Without it they are shown at levels 20, 36, 55 and 68, two at a time.
  --wait       a passive or an item by name that comes no earlier than this level: --wait "65=Eldritch Battery". For one that
               needs another piece of the build first. Other passives go before it, and what was worn stays on until then.

Passives unlock 5 points ahead of the character, because the planner seems to read the level only when it loads (R-0359), and say at which level
their own point comes. Gem levels are given as the character can use them, a charm shows once the belt has a slot for it, and a passive that moves between
the shared tree and a weapon set is two entries.
New ones are ordered by the shortest way to the next notable or jewel socket, not by what is worth most.
The points a level has by quests are the campaign thread's table, which nobody has checked against the game.
Name the file "<build>.build", or keep the name a character has loaded: active_builds in the game's poe2_production_Config.ini.
It refuses to finish beside another .build of the same build, and says which files to move.
Needs PoB: python tools/pob_headless.py setup.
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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import affix_check  # noqa: E402
import build_order_check  # noqa: E402
import levelling_tree  # noqa: E402
import obtainable  # noqa: E402
import receipt  # noqa: E402
import respec_order  # noqa: E402
import build_stages  # noqa: E402
import support_check  # noqa: E402
import tree_path  # noqa: E402
from pob_headless import Pob, PobError, level_in  # noqa: E402

TOP = 100
CAMPAIGN_DONE = build_stages.MAPS   # maps begin, and no stage from there on may be under the resistance cap
AHEAD = 5        # points shown before the character has them, each with the level its own comes
CHARMS_FROM = 2  # the place of the first charm in the slots of "Flask1"
EARLY = 7        # levels a gem that is new to the build is listed ahead
ASCENDANCY = (20, 20, 36, 36, 55, 55, 68, 68)  # the level each ascendancy point is usually had
DEFAULT_ATTACK = "SkillGemPlayerDefault"


ATTRIBUTES = {"Strength": "str", "Dexterity": "dex", "Intelligence": "int"}


class BadPlan(ValueError):
    pass


def points_at(level: int) -> int:
    return build_stages.points(level)


def level_for(point: int, ahead: int = AHEAD, more: tuple[tuple[int, int], ...] = ()) -> int:
    """The level a point comes at, `ahead` points early. more: (level, points) that ascendancy passives grant."""
    return next((lv for lv in range(1, TOP + 1) if points_at(lv) + sum(n for at, n in more if at <= lv) >= point - ahead), TOP)


def base_name(path: str | Path) -> str:
    """The build's name from its dev file: "Toad Stormweaver - dev.xml" is "Toad Stormweaver"."""
    return re.sub(r"\s*-\s*dev$", "", Path(path).stem, flags=re.I)


def rivals(folder: Path, build: str, own: Path | None = None) -> list[Path]:
    """Other planner files of this build in the folder or the ones in it."""
    return sorted(p for p in folder.rglob("*.build") if p != own and re.match(re.escape(build) + r"(?!\w)", p.stem, re.I))


def shown(plan: dict, level: int = TOP) -> tuple[set[str], dict[str, set[str]]]:
    """(passives, {skill: its supports}) that a planner file shows at this level."""
    called = lambda i: re.sub(r"^(?:Skill|Support)Gem", "", gem_name(i))
    now = lambda rows: [r for r in rows or [] if window(r)[0] <= level <= window(r)[1]]
    skills: dict[str, set[str]] = {}
    for s in now(plan.get("skills")):
        if "PlayerDefault" not in s["id"]:     # the weapon's plain attack: nobody sockets it
            skills.setdefault(called(s["id"]), set()).update(called(x["id"]) for x in now(supports(s)))
    return {p["id"] for p in now(plan.get("passives"))}, skills


def outdated(plan: dict, finished: dict[str, dict]) -> tuple[str, list[str]]:
    """(the loadout a planner file is nearest to, what the two have different). finished: {loadout: Pob.planner's plan of it}, those that can be the finished version."""
    (have, skills), best = shown(plan), None
    for title, other in finished.items():
        want, theirs = shown(other)
        said = [f"{len(rows)} passive{'s' * (len(rows) > 1)} {word}" for rows, word in ((want - have, "of the build missing"), (have - want, "the build no longer has")) if rows]
        off = len(want ^ have)
        for s in sorted(skills.keys() | theirs.keys()):
            a, b = skills.get(s), theirs.get(s)
            if a is None or b is None:
                if not (a or b):     # without supports: often a skill the ascendancy or an item grants, or one held in another gem
                    continue
                said.append(f"{s} {'missing' if a is None else 'no longer used'}")
                off += 1
            elif a != b:
                said.append(f"{s}: " + ", ".join([*(f"lacks {x}" for x in sorted(b - a)), *(f"still has {x}" for x in sorted(a - b))]))
                off += len(a ^ b)
        if best is None or off < best[0]:
            best = off, title, said
    return best[1:] if best else ("", [])


# --- passives ------------------------------------------------------------------------
class Road:
    """The order passives are taken in, from the start to the finished tree."""

    def __init__(self, nodes: dict, cls: str, final: dict[str, dict], wait: dict[str, int] | None = None):
        self.final = final
        self.wait = {name.lower(): level for name, level in (wait or {}).items()}    # {passive's name: the level it may come at}
        self.nodes = nodes
        self.ids = {n["stringId"]: i for i, n in nodes.items() if isinstance(n, dict) and n.get("stringId")}
        unknown = [s for s in final if s not in self.ids]
        if unknown:
            raise BadPlan("passives the pinned tree doesn't have: " + ", ".join(unknown[:5]))
        self.graph = tree_path.main_graph(nodes, {self.ids[s] for s in final})
        self.asc = [s for s in final if nodes[self.ids[s]].get("ascendancyName")]
        self.free = [s for s in final if nodes[self.ids[s]].get("isFreeAllocate")]
        self.main = {self.ids[s] for s in final} - {self.ids[s] for s in self.asc + self.free}
        self.have = {i for i, n in nodes.items() if isinstance(n, dict) and cls in tree_path._vals(n.get("classesStart"))}
        self.main -= self.have
        self.order: list[int] = []

    def _take(self, way: list[int]) -> None:
        for i in way:
            self.have.add(i)
            self.order.append(i)

    def follow(self, kept: list[list[int]]) -> None:
        """Take these groups in order; inside a group, whichever joins first."""
        for group in kept:
            left = [i for i in group if i in self.main and i not in self.have]
            while left:
                i = next((i for i in left if self.graph[i] & self.have), None)
                if i is None:
                    break  # its link left the tree: reach() finds the new way to it
                left.remove(i)
                self._take([i])

    def openers(self, i: int) -> set[int]:
        """The passives of this tree that must be taken before this one can be, such as The Unseen Path."""
        return {j for j in tree_path._vals((self.nodes[i].get("unlockConstraint") or {}).get("nodes")) if self.nodes[j].get("stringId") in self.final}

    def shut(self) -> set[int]:
        """Passives that can't be taken yet: one that opens them is missing, or is an ascendancy passive of a later level, or it was told to wait."""
        far = self.steps_in_ascendancy()
        costs = sorted((i for i in far if not self.costless(self.nodes[i]["stringId"])), key=far.get)
        due = {i: points_at(ASCENDANCY[min(k, len(ASCENDANCY) - 1)]) for k, i in enumerate(costs)}
        told = {i for i in self.main - self.have if len(self.order) < points_at(self.wait.get(str(self.nodes[i].get("name", "")).lower(), 1)) - 1}
        return told | {i for i in self.main - self.have if any(len(self.order) < due[j] if j in due else j in self.main and j not in self.have for j in self.openers(i))}

    def reach(self, target: set[int]) -> None:
        """Take the rest of this tree, nearest notable or socket first."""
        whole = target & self.main
        while whole - self.have:
            target = whole - self.shut()
            if not any(self.graph[i] & self.have for i in target - self.have):   # only shut ones are left: levels() keeps them waiting
                target = whole
            came, queue, goal, last = {i: None for i in self.have}, deque(sorted(self.have)), None, None
            while queue and goal is None:
                i = queue.popleft()
                for j in sorted(self.graph.get(i, ())):
                    if j in target and j not in came:
                        came[j] = i
                        last = j
                        queue.append(j)
                        if tree_path.kind(self.nodes[j]) in ("notable", "keystone", "jewel socket"):
                            goal = j
                            break
            end = goal if goal is not None else last
            if end is None:
                lost = [self.nodes[i].get("name", str(i)) for i in target - self.have]
                raise BadPlan("passives that never join the tree: " + ", ".join(lost[:5]))
            way = []
            while end not in self.have:
                way.append(end)
                end = came[end]
            self._take(way[::-1])

    def costless(self, s: str) -> bool:
        """The ascendancy's own start, and the pick of a passive that offers a choice, take no point."""
        n = self.nodes[self.ids[s]]
        return bool(n.get("isAscendancyStart") or n.get("isMultipleChoiceOption"))

    def steps_in_ascendancy(self) -> dict[int, int]:
        """{ascendancy passive: its place on the way out from the start}."""
        own = {self.ids[s] for s in self.asc}
        links: dict[int, set[int]] = {i: set() for i in own}
        for i in own:
            for c in tree_path._vals(self.nodes[i].get("connections")):
                j = c.get("id") if isinstance(c, dict) else c
                if j in own:
                    links[i].add(j)
                    links[j].add(i)
        far, queue = {}, deque(sorted(i for i in own if self.nodes[i].get("isAscendancyStart")))
        while queue:  # depth first, so that one branch is finished before the next begins
            i = queue.popleft()
            if i not in far:
                far[i] = len(far)
                queue.extendleft(sorted(links[i] - far.keys(), reverse=True))
        return far

    def levels(self, starts: dict[str, int], kept: dict[str, int], ascended: int = TOP, ahead: int = AHEAD) -> dict[str, int]:
        """{passive: level it shows from}, `ahead` points before its own. A weapon set's points are free up to the other set's count."""
        out, shared, sets = {}, 0, {1: 0, 2: 0}
        names = {i: s for s, i in self.ids.items() if s in self.final}
        for s in self.free:
            out[s] = kept.get(s, starts[s])
        waiting, taken = [s for s in self.asc if s not in kept], sum(s in kept and not self.costless(s) for s in self.asc)
        far = self.steps_in_ascendancy()
        for s in sorted(waiting, key=lambda s: (starts[s], far.get(self.ids[s], len(far)))):
            out[s] = max(starts[s], min(ascended, ASCENDANCY[min(taken, len(ASCENDANCY) - 1)]))
            taken += not self.costless(s)
        out.update({s: kept[s] for s in self.asc if s in kept})
        more = self.granted(out)
        for i in self.order:
            which = self.final[names[i]].get("weapon_set") or 0
            if which:
                sets[which] += 1
            else:
                shared += 1
            out[names[i]] = level_for(shared + max(sets.values()), ahead, more)
        for i in self.order:
            out[names[i]] = max([out[names[i]], *(out[self.nodes[j]["stringId"]] for j in self.openers(i))])
        for s in self.final:
            out.setdefault(s, 1)  # the class start
        return out

    def granted(self, at: dict[str, int]) -> tuple[tuple[int, int], ...]:
        """(level, points) of every ascendancy passive that grants passive points. at: the level each is had from."""
        found = [(at[s], m) for s in self.asc for line in tree_path.stats(self.nodes[self.ids[s]]) if (m := re.match(r"Grants (\d+) Passive Skill Point", line))]
        return tuple((lv, int(m[1])) for lv, m in found)

    def taken_at(self, level: int, starts: dict[str, int]) -> set[int]:
        """Passives a character of this level has points for, on this road."""
        have, shared, sets = set(), 0, {1: 0, 2: 0}
        room = points_at(level) + sum(n for at, n in self.granted(starts) if at <= level)
        names = {i: s for s, i in self.ids.items() if s in self.final}
        for i in self.order:
            which = self.final[names[i]].get("weapon_set") or 0
            now = (shared + (not which), {**sets, **({which: sets[which] + 1} if which else {})})
            if now[0] + max(now[1].values()) > room:
                break
            shared, sets = now
            have.add(i)
        return have | {self.ids[s] for s in self.free + self.asc if starts[s] <= level}


# --- gems and gear -------------------------------------------------------------------
def gem_name(gem_id: str) -> str:
    return gem_id.rsplit("/", 1)[-1]


def window(entry: dict) -> list[int]:
    return list(entry.get("level_interval") or [1, TOP])


def supports(entry: dict) -> list[dict]:
    return [{"id": x} if isinstance(x, str) else dict(x) for x in entry.get("support_skills", [])]


def clip(entries: list[dict], end: int) -> list[dict]:
    """These entries up to the level before `end`."""
    out = []
    for e in copy.deepcopy(entries):
        lo, hi = window(e)
        if lo >= end:
            continue
        e["level_interval"] = [lo, min(hi, end - 1)]
        if "support_skills" in e:
            e["support_skills"] = clip(supports(e), end)
        out.append(e)
    return out


def grown(text: str, levels: list[int], start: int) -> str:
    """"Level 14, 20% Quality" for a character of level `start`: the highest it can use, and when the next ones come."""
    m = re.match(r"Level (\d+)(.*)", text, re.S)
    if not m or not levels or int(m[1]) > len(levels):
        return text
    now = max((n for n in range(1, int(m[1]) + 1) if levels[n - 1] <= start), default=1)
    later = [f"{n} at {levels[n - 1]}" for n in range(now + 1, int(m[1]) + 1)]
    return f"Level {now}{m[2]}" + (f". Then level {', '.join(later)}" if later else "")


def stage_gems(exported: dict) -> list[dict]:
    """A loadout's gems to socket: every copy of a gem that is linked differently, and what goes inside a meta gem says so.

    exported["groups"] are the skill gems of each socket group; the one that `holds` others (a totem, a trigger) is the meta gem,
    also when the build lists it after the skill that goes in it."""
    given = {g["id"]: g["by"] for g in exported.get("given", ())}
    begins = exported.get("begins", {})
    out, seen, facts = [], set(), {g["id"]: g for group in exported["groups"] for g in group["gems"]}

    def add(entry: dict, label: str) -> None:
        links = tuple(sorted(s["id"] for s in supports(entry)))
        beast = label if entry["id"].endswith("SkillGemSummonBeast") else ""   # two tamed beasts are one gem: only the label says which
        key = (entry["id"], links, links == () and entry.get("additional_text", "").startswith("Goes in"), beast)
        if key not in seen:
            seen.add(key)
            known = facts.get(entry["id"], {})
            if by := given.get(entry["id"]):   # a level of its own, not a gem's
                out.append({**entry, "label": label, "from": begins.get(entry["id"], 0),
                            "additional_text": "\n".join(x for x in (f"{by} gives this skill: no gem needed, only the supports", entry.get("additional_text")) if x)})
                return
            spirit = re.match(r"\d+", str((obtainable.gem_index().get(str(known.get("name", "")).lower()) or {}).get("spirit_max") or ""))
            out.append({**entry, "label": label, **({"spirit": int(spirit[0])} if spirit else {}), **({"levels": known["levels"], "tier": known.get("tier") or 0} if known.get("levels") else {})})

    groups = list(exported["groups"])   # in the same order as the plan's skills, with the groups that have nothing to show in between
    for s in exported["plan"]["skills"]:
        at = next((n for n, g in enumerate(groups) if g["gems"][0]["id"] == s["id"]), None)
        group = {"gems": [{"id": s["id"]}]} if at is None else groups[at]
        groups = groups if at is None else groups[at + 1:]
        name, gems, label = gem_name(s["id"]), group["gems"], group.get("label") or ""
        if len(gems) == 1:
            if s.get("support_skills") or not (name.startswith(DEFAULT_ATTACK) or s["id"] in exported["granted"]):
                add(s, label)
            continue
        holder = next((g for g in gems if g.get("holds")), gems[0])
        inside = [g for g in gems if g is not holder]
        add({**s, "id": holder["id"], "additional_text": f"Socket {' and '.join(g['name'] for g in inside)} and these supports into {holder['name']}"}, label)
        for g in inside:
            add({"id": g["id"], "additional_text": f"Goes in {holder['name']}, not its own socket"}, label)
    ids = [e["id"] for e in out]
    for e in out:   # two copies of one gem: the build's own label tells them apart
        label = e.pop("label")
        if label and ids.count(e["id"]) > 1 and label not in e.get("additional_text", ""):
            e["additional_text"] = f"{e['additional_text']} ({label})" if e.get("additional_text") else label
    return out


def same_copies(out: list[dict], gems: list[dict], start: int) -> dict[int, dict]:
    """{place in gems: the entry that carries on into this stage}: of several copies of a gem, the one with most of the same links."""
    pairs = []
    for i, g in enumerate(gems):
        links = {s["id"] for s in supports(g)}
        for j, e in enumerate(out):
            if e["id"] == g["id"] and e["level_interval"][1] == start - 1:
                had = {s["id"] for s in e.get("support_skills", []) if s["level_interval"][1] == start - 1}
                pairs.append((-len(links & had), len(links ^ had), i, j))
    got, used = {}, set()
    for _, _, i, j in sorted(pairs):
        if i not in got and j not in used:
            got[i] = out[j]
            used.add(j)
    return got


def merge_gems(kept: list[dict], stages: list[tuple[int, list[dict]]], first: int) -> list[dict]:
    """One entry for each copy of a gem, with the levels it and each support are used. `kept` ends just before `first`."""
    lineage = {re.sub(r"\W", "", name): level for name, level in support_check.lineage_levels().items()}
    out = clip(kept, first)
    known = {e["id"] for e in out}
    for n, (start, gems) in enumerate(stages):
        end = stages[n + 1][0] - 1 if n + 1 < len(stages) else TOP
        carried = same_copies(out, gems, start)
        dropped = [e for e in out if e.get("spirit") and e["level_interval"][1] == start - 1 and not any(e is x for x in carried.values())]
        late = []      # the buffs of this stage that can't be used yet when it begins: (Spirit, level, name)
        for place, g in enumerate(gems):
            now, levels = carried.get(place), g.get("levels") or []
            begins = max(start, levels[g["tier"] - 1]) if 0 < g.get("tier", 0) <= len(levels) else start   # no gem of a tier exists below that gem level
            begins = max(begins, g.get("from", 0))
            text = grown(g.get("additional_text", ""), levels, begins)
            said = f"level {begins}: {text}" if start > 1 and re.match(r"Level \d", text) else text
            if now is None:
                if g.get("spirit") and begins > start:
                    late.append((g["spirit"], begins, gem_name(g["id"]).removeprefix("SkillGem")))
                new = g["id"] not in known and start > 1
                lo = max(1, begins - EARLY) if new and "from" not in g else begins
                if lo > end:
                    continue
                now = {"id": g["id"], "additional_text": f"Use from level {begins}." if new else "", "support_skills": [], "level_interval": [lo, end], **({"spirit": g["spirit"]} if g.get("spirit") else {})}
                known.add(g["id"])
                out.append(now)
            else:
                lo = start
            now["level_interval"][1] = end
            before = re.sub(r"<[^<>{}]*>{|}", "", now.get("additional_text") or "")
            last = re.findall(r"(?:^|: )(Level \d.*)$", before, re.M)
            if said and said not in before and not (last and last[-1] == text):
                now["additional_text"] = "\n".join(x for x in (now.get("additional_text"), said) if x)
            line = now.setdefault("support_skills", [])
            for s in supports(g):
                same = next((x for x in line if x["id"] == s["id"] and x["level_interval"][1] == start - 1), None)
                if same:
                    same["level_interval"][1] = end
                else:
                    opens = max(lo, lineage.get(gem_name(s["id"]).removeprefix("SupportGem"), 1))   # a lineage support can't be used below its own level
                    if opens <= end:
                        line.append({**s, "level_interval": [opens, end]})
        for spirit, begins, name in sorted(late, reverse=True):    # an older buff that needs no more Spirit holds the place of each until then
            if old := max((e for e in dropped if e["spirit"] <= spirit), key=lambda e: e["spirit"], default=None):
                dropped = [e for e in dropped if e is not old]
                for e in (old, *old.get("support_skills", [])):
                    if e["level_interval"][1] == start - 1:
                        e["level_interval"][1] = min(begins - 1, end)
                old["additional_text"] = "\n".join(x for x in (old.get("additional_text"), f"Keep it until {re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', name)} can be used at level {begins}") if x)
    for e in out:
        if not e.get("support_skills"):
            e.pop("support_skills", None)
        if not e.get("additional_text"):
            e.pop("additional_text", None)
    return out


def jewels_in(items: dict[str, str]) -> dict[int, str]:
    """{jewel socket: what goes in it, in words}. The planner has no place for jewels, so their sockets say it."""
    out = {}
    for slot, raw in dict(items or {}).items():
        if slot.startswith("Jewel ") and slot[6:].isdigit():
            lines = [x.strip() for x in raw.strip().splitlines()]
            at = next((i for i, x in enumerate(lines) if x.startswith("Implicits:")), len(lines))
            mods = [re.sub(r"\{[^}]*\}", "", x) for x in lines[at + 1:] if not re.match(r"\w[\w ]*: ", x) and x != "Corrupted"]
            what = lines[1] if lines[0] == "Rarity: UNIQUE" else lines[2] if lines[0] == "Rarity: RARE" else lines[1]
            out[int(slot[6:])] = f"Jewel: {what}. {', '.join(mods)}"
    return out


def jewel_words(stages: list[tuple[int, str | None]]) -> str | None:
    """A socket's jewels in turn, each with the level it comes at once another was worn there first. stages: (first level, its jewel), lowest first."""
    turns: list[tuple[int, str]] = []
    for start, jewel in stages:
        if jewel and (not turns or turns[-1][1] != jewel):
            turns.append((start, jewel))
    return ". ".join(jewel if n == 0 else f"From level {start}: {jewel}" for n, (start, jewel) in enumerate(turns)) or None


def told_to_wait(wait: dict[str, int], plans: list[dict], nodes: dict) -> list[str]:
    """Hold these items back until their level, and name what is neither an item nor a passive of these stages."""
    names = {n["stringId"]: str(n.get("name", "")).lower() for n in nodes.values() if isinstance(n, dict) and n.get("stringId")}
    unknown = []
    for name, level in wait.items():
        items = [i for plan in plans for i in plan["inventory_slots"] if f"{{{name.lower()}\n" in i["additional_text"].lower() or f"{{{name.lower()}}}" in i["additional_text"].lower()]
        for i in items:
            i["needs"] = max(needs(i), level)
        if not items and not any(names.get(p["id"]) == name.lower() for plan in plans for p in plan["passives"]):
            unknown.append(name)
    return unknown


def needs(item: dict) -> int:
    """The level an item can be worn at. A rare also asks for 80% of its highest modifier's level, unless its text says the level: read from its lines, and its item level
    bounds it. A planned rare says item level 82 whatever stage it is for, so the item level alone would keep it out of every stage below level 65."""
    own = int(item.get("needs") or 1)
    rare = item.get("rarity") in ("RARE", "MAGIC") and not item.get("level_said")
    top = item.get("item_level") or 0
    if rare and top and item.get("raw"):
        top = min(top, affix_check.highest_modifier(item["raw"]) or top)
    return max(own, 1, int(0.8 * top) if rare else 1)


def item_name(item: dict) -> str:
    """Its name and base, as the file's text has them."""
    return ", ".join([t for t in re.sub(r"<rgb\([^)]*\)>|<b>|[{}]", "", item.get("additional_text") or "").split("\n") if t.strip()][:2])


def merge_items(kept: list[dict], stages: list[tuple[int, list[dict]]], first: int) -> list[dict]:
    """Each slot's items in turn: one shows from its stage, or from the level it can be worn, until the next one does."""
    slot = lambda e: (e["inventory_id"], e.get("slot_x", 0), e.get("slot_y", 0))  # noqa: E731
    out = clip(kept, first)
    slots = {slot(e) for e in kept} | {slot(e) for _, items in stages for e in items}
    for where in sorted(slots):
        worn = max((e for e in out if slot(e) == where), key=lambda e: e["level_interval"][1], default=None)
        if worn and worn["level_interval"][1] != first - 1:
            worn = None
        for n, (start, items) in enumerate(stages):
            end = stages[n + 1][0] - 1 if n + 1 < len(stages) else TOP
            item = next((e for e in items if slot(e) == where), None)
            if item is None:
                worn = None
                continue
            if worn and worn["additional_text"] == item["additional_text"]:
                worn["level_interval"][1] = end
                continue
            lo = max(start, needs(item))
            if worn:
                worn["level_interval"][1] = min(lo - 1, end)
            if lo > end:
                continue
            worn = {k: v for k, v in item.items() if k not in ("needs", "rarity", "item_level", "level_said", "raw")} | {"level_interval": [lo, end]}
            out.append(worn)
    return with_slots(out, stages)


def short_of_spirit(build: dict, stages: list[tuple[int, int]]) -> list[str]:
    """Where a stage's buffs are on before its Spirit is: its gems and gear come at levels of their own. Counted from each gem's own Spirit and the lines on gear, beside what the
    finished stage has left. stages: (first level, Spirit left at its end)."""
    out = []
    for n, (start, left) in enumerate(stages):
        end = stages[n + 1][0] - 1 if n + 1 < len(stages) else TOP
        on = lambda rows, level: [e for e in rows if window(e)[0] <= level <= window(e)[1]]  # noqa: E731
        early = lambda e: int(m[1]) if (m := re.match(r"Use from level (\d+)", e.get("additional_text") or "")) else 0  # noqa: E731
        used = lambda level: sum(e["spirit"] for e in on(build["skills"], level) if e.get("spirit") and early(e) <= level)  # noqa: E731
        given = lambda level: sum(int(x) for e in on(build["inventory_slots"], level) for x in re.findall(r"\+(\d+) to Spirit", e.get("additional_text") or ""))  # noqa: E731
        levels = sorted({start} | {x for e in (*build["skills"], *build["inventory_slots"]) for x in (window(e)[0], early(e)) if start <= x <= end})
        short = [(level, lack) for level in levels if (lack := used(level) - used(end) + given(end) - given(level) - left) > 0]
        if short:
            out.append(f"from level {short[0][0]} about {short[0][1]:.0f} Spirit is missing" + (f", until level {after[0]}" if (after := [x for x in levels if x > short[-1][0]]) else "")
                       + ": a piece that gives Spirit comes later than the buffs. Let the stage begin later, or hold a buff back")
    return out


def with_slots(out: list[dict], stages: list[tuple[int, list[dict]]]) -> list[dict]:
    """Each charm from the level the belt worn then has a slot for it. A stage whose own belt has fewer slots gets them elsewhere, so its charms stay."""
    belts = [(e["level_interval"], e["charms"]) for e in out if e.get("charms")]
    kept = []
    for e in out:
        place = e.get("slot_x", 0) - CHARMS_FROM + 1 if e["inventory_id"].startswith("Flask") else 0
        lo, hi = e["level_interval"]
        own = [next((i["charms"] for i in items if i.get("charms")), 0) for start, items in stages if start <= hi and any(i.get("additional_text") == e.get("additional_text") for i in items)]
        if place > 0 and own and max(own) >= place:
            ready = [max(lo, a) for (a, b), n in belts if n >= place and a <= hi and b >= lo]
            if not ready:
                continue
            e = {**e, "level_interval": [min(ready), hi]}
        kept.append(e)
    return [{k: v for k, v in e.items() if k != "charms"} for e in kept]


# --- the file ------------------------------------------------------------------------
def on_the_road(dev: Path, borrow: dict[str, str], final: str, picks: dict[int, str], out: Path) -> None:
    """A copy of the dev file with these attribute choices, where the borrowing loadouts have the tree they lead to and their own jewels."""
    tree = ET.parse(dev)
    specs = {s.get("title"): s for s in tree.getroot().iter("Spec")}
    missing = [t for t in (*borrow, *borrow.values(), final) if t not in specs]
    if missing:
        raise BadPlan("no tree has the title of the loadout " + ", ".join(missing))
    chosen = specs[final].find(".//AttributeOverride")
    if picks and chosen is None:
        raise BadPlan(f"'{final}' has no attribute choices to add to")
    for node, word in picks.items():
        key = ATTRIBUTES[word] + "Nodes"
        chosen.set(key, ",".join(x for x in (chosen.get(key), str(node)) if x))
    for title, tree_of in borrow.items():
        spec = specs[title]
        jewels = spec.find("Sockets")
        spec.attrib = {**specs[tree_of].attrib, "title": title}
        spec[:] = [copy.deepcopy(e) for e in specs[tree_of] if e.tag != "Sockets"] + ([jewels] if jewels is not None else [])
    tree.write(out, encoding="utf-8", xml_declaration=True)


def attribute_texts(stages: list[tuple[int, dict[str, dict]]], kept: dict[str, dict]) -> dict[str, str]:
    """What each passive's hover text says, with the level at which a stage picks another attribute."""
    said, now = {}, {}
    for s, p in kept.items():
        if p.get("additional_text"):
            said[s] = now[s] = p["additional_text"]
            picks = re.findall(r"(?:Allocate|change it to) (Strength|Dexterity|Intelligence)\b", said[s])
            if picks:  # a file made before says "Allocate Strength. Your point for it comes at level 20": still the same attribute
                now[s] = f"Allocate {picks[-1]}"
    for level, passives in stages:
        for s, p in passives.items():
            text = p.get("additional_text")
            if not text or text == now.get(s):
                continue
            pick = re.fullmatch(r"Allocate (\w+)", text)
            said[s] = f"{said[s]}. From level {level}: change it to {pick[1]}" if pick and s in now else text
            now[s] = text
    return said


def parts_of(stages: list[tuple[int, str, bool]], trees: dict[str, set[str]], respecs: dict[int, list[str] | None], nodes: dict[str, dict],
             kept: bool = False) -> tuple[list[list], list[str]]:
    """(the stages cut into parts at each planned respec, what each respec gives back). A tree only grows inside a part.

    trees: {loadout: its passives by stringId}. respecs: {level: the passives given back there, or None for any}. kept: a file goes before the
    first stage, so a respec may come there too."""
    with_tree = [(start, title) for start, title, gear in stages if not gear]
    known, parts, told = {s for s, _ in with_tree}, [[]], []
    known -= set() if kept else {with_tree[0][0]}
    if odd := sorted(set(respecs) - known):
        raise BadPlan(f"a respec comes where a stage with a tree of its own follows another ({', '.join(map(str, sorted(known))) or 'there is none'}), not at {odd[0]}")
    before, was = set(), ""
    for start, title, gear in stages:
        if not gear:
            back = before - trees[title]
            left = levelling_tree.not_planned(back, respecs[start], nodes) if start in respecs else back
            if left:
                raise BadPlan(f"'{title}' has not all passives of '{was}', so {len(left)} would be given back that no respec plans: "
                              + ", ".join(nodes[s].get("name", s) for s in sorted(left)[:8]) + ". Fix its tree, or use --gear-only if only its gems and gear "
                              f"belong here. If the respec is meant, say so: --respec \"{start}={','.join(str(nodes[s]['id']) for s in sorted(back))}\"")
            if start in respecs and before:
                parts.append([])
                told.append(f"level {start}: the respec gives back {len(back)} passives" + (": " + ", ".join(big) if (big := sorted(nodes[s]["name"] for s in back if nodes[s]["big"])) else ""))
            before, was = trees[title], title
        parts[-1].append((start, title, gear))
    return parts, told


def tree_of(part: list[tuple[int, str, bool]]) -> str:
    """The loadout whose tree a part of the stages leads to."""
    return next(title for _, title, gear in reversed(part) if not gear)


def moved(rows: list[tuple[str, dict, int, int]], stages: list[tuple[int, dict[str, int]]], names: dict[str, str]) -> tuple[list[tuple[str, dict, int, int]], list[tuple[int, str]]]:
    """The rows with a passive cut in two where a stage moves it between the shared tree and a weapon set, and each move with its level. stages: (level, {passive: its set})."""
    out, told = [], []
    for s, p, lo, hi in rows:
        turns = [(start, sets[s]) for start, sets in stages if s in sets and start <= hi]
        if not turns:
            out.append((s, p, lo, hi))
            continue
        begun = [t for t in turns if t[0] <= lo]
        pieces = [(lo, (begun[-1] if begun else turns[0])[1])]
        for start, which in turns:
            if start > lo and which != pieces[-1][1]:
                pieces.append((start, which))
                told.append((start, f"{names.get(s, s)} " + (f"to weapon set {which}" if which else "to a normal point")))
        for n, (start, which) in enumerate(pieces):
            own = {k: v for k, v in p.items() if k != "weapon_set"} | ({"weapon_set": which} if which else {})
            out.append((s, own, start, pieces[n + 1][0] - 1 if n + 1 < len(pieces) else hi))
    return sorted(out, key=lambda x: (x[2], x[0])), told


def over_time(parts: list[list], trees: dict[str, set[str]], passives: dict[str, dict[str, dict]], nodes: dict, cls: str,
              kept: dict[str, dict], ascended: int, wait: dict[str, int] | None = None) -> tuple[list[tuple[str, dict, int, int]], list[tuple]]:
    """([(passive, its entry, first level, last level)], [(road, starts, stage)] for measuring each stage).

    Each part has a road of its own. What a respec keeps stays shown from the level it had, what it brings shows from the respec on."""
    first, rows, roads = parts[0][0][0], [], []
    shown = {s: window(p)[0] for s, p in kept.items() if window(p)[1] >= first - 1}
    rows += [(s, {k: v for k, v in p.items() if k != "level_interval"}, *window(p)) for s, p in kept.items() if s not in shown]  # ended in the kept file
    ended = {s for s, _, _, _ in rows}
    here = trees[tree_of(parts[0])]
    rows += [(s, {k: v for k, v in kept[s].items() if k != "level_interval"}, lo, first - 1) for s, lo in shown.items() if s not in here and lo < first]
    for n, part in enumerate(parts):
        last = n == len(parts) - 1
        begin, until = part[0][0], TOP if last else parts[n + 1][0][0] - 1
        here = passives[tree_of(part)]
        road, starts, with_tree = Road(nodes, cls, here, wait), {}, False
        for start, title, gear in part:
            with_tree = with_tree or not gear
            for s in trees[title] if not gear else () if with_tree else here:   # gear only before any tree: worn on the way to this one
                starts.setdefault(s, start)
        before, groups = {s: lo for s, lo in shown.items() if s in here}, {}
        for s, lo in before.items():
            groups.setdefault(lo, []).append(road.ids[s])
            starts[s] = min(lo, starts.get(s, lo))
        road.follow([groups[lo] for lo in sorted(groups)])
        for _, title, gear in part:
            if not gear:
                road.reach({road.ids[s] for s in trees[title]})
        levels = road.levels(starts, before, ascended)
        for s, lo in levels.items():
            if n:
                levels[s] = before.get(s, max(lo, begin))
            elif s in ended:
                levels[s] = max(lo, begin)
        stay = set() if last else trees[tree_of(parts[n + 1])]
        rows += [(s, here[s], lo, until) for s, lo in levels.items() if lo <= until and s not in stay]
        shown = {s: lo for s, lo in levels.items() if lo <= until}
        roads += [(road, starts, stage) for stage in part]
    return sorted(rows, key=lambda x: (x[2], x[0])), roads


def earlier_finish(stages: list[tuple[int, str, bool]], respecs: dict[int, list[str] | None], level: int) -> tuple[list, dict]:
    """The stages and respecs with the finished version from this level on, where it starts later."""
    *others, (start, title, gear) = stages
    if late := [t for s, t, _ in others if s >= level] or ([title] if level < stages[0][0] else []):
        raise BadPlan(f"the finished build can't show from level {level}, where '{late[0]}' has not begun: leave that stage out or name a later level")
    if start <= level:
        return stages, respecs
    return [*others, (level, title, gear)], {level if at == start else at: names for at, names in respecs.items()}


def all_at_once(rows: list[tuple[str, dict, int, int]], road: Road, starts: dict[str, int], level: int, ascended: int) -> tuple[list[tuple[str, dict, int, int]], dict[str, str]]:
    """(the rows with every passive of the finished tree shown from this level, {passive still to come then: its place in the order and its level})."""
    comes = road.levels(starts, {}, ascended, ahead=0)
    names = {i: s for s, i in road.ids.items() if s in road.final}
    later = [names[i] for i in road.order if comes[names[i]] > level]
    said = {s: f"Next points, number {n} of {len(later)}: level {comes[s]}" for n, s in enumerate(later, 1)}
    said |= {s: f"Ascendancy point: about level {comes[s]}" for s in road.asc if comes[s] > level}
    return [(s, p, min(lo, level) if hi == TOP else lo, hi) for s, p, lo, hi in rows], said


def measure(pob: Pob, road: Road, starts: dict[str, int], level: int, loadout: str) -> tuple[dict, list[str]]:
    """This loadout's gems and gear on the road's passives at a level, and what is wrong with that."""
    pob.loadout(loadout, level)
    final = road.main | {road.ids[s] for s in road.free + road.asc}
    m = pob.eval(remove=final - road.taken_at(level, starts))
    bad = [f"{e} resistance {m[e + '_res']:.0f}%" for e in ("fire", "cold", "lightning") if m[e + "_res"] < 75]
    bad += [f"{m[a]:.0f} {word} of the {m['req_' + a]:.0f} needed" for a, word in (("str", "Strength"), ("dex", "Dexterity"), ("int", "Intelligence"))
            if m[a] < m["req_" + a]]
    if m["spirit_unreserved"] < 0:
        bad.append(f"{-m['spirit_unreserved']:.0f} Spirit short")
    return m, bad


def reason_for(why: dict[str, str], ident: str, loadout: str) -> str:
    """The reason written beside the build for this finding, for this loadout or for all, read as build_check.py reads it."""
    from build_check import slug   # here because that file needs PoB's data to load
    return why.get(f"{ident}@{slug(loadout)}") or why.get(ident) or ""


def make(dev: Path, stages: list[tuple[int, str, bool]], name: str, keep: dict | None = None, description: str | None = None,
         add: str | None = None, picks: dict[int, str] | None = None, ascended: int = TOP,
         respecs: dict[int, list[str] | None] | None = None, show_all_from: int = 0, character: str = "", wait: dict[str, int] | None = None) -> tuple[dict, list[str]]:
    """The planner file and what to tell. stages: (first level, loadout, gear only), any order. respecs: {level: passives given back then, None for any}.
    character: the saved one that begins with this file, so its first stage says what to give back and in which order to take the new passives.
    show_all_from: the level from which the whole finished build shows (0: passives AHEAD points before their own)."""
    stages = sorted(stages)
    if show_all_from:
        stages, respecs = earlier_finish(stages, respecs or {}, show_all_from)
    first = stages[0][0]
    if stages[-1][2]:
        raise BadPlan("the last stage is the finished version, so its tree can't be gear only")
    if len({s[0] for s in stages}) < len(stages):
        raise BadPlan("two stages start at the same level")
    if keep is None and first > 1:
        print(f"note: nothing is shown below level {first}: this build has no earlier stage listed", file=sys.stderr)
    told = []
    with Pob() as pob:
        pob.load(dev)
        got = {}
        for _, title, _ in stages:
            pob.loadout(title)
            got[title] = {**pob.planner(title), "groups": pob.gem_groups(title), "jewels": jewels_in(pob.describe()["items"])}
        unknown = told_to_wait(wait or {}, [g["plan"] for g in got.values()], tree_path.load_tree())
        if unknown:
            raise BadPlan(f"nothing in these stages is called {', '.join(unknown)}, so it can't wait")
        nodes = tree_path.load_tree()
        joined = {n["stringId"] for n in nodes.values() if isinstance(n, dict) and n.get("stringId")
                  and (tree_path._vals(n.get("connections")) or n.get("ascendancyName") or n.get("isFreeAllocate"))}
        joined |= {nodes[int(c["id"])]["stringId"] for n in nodes.values() if isinstance(n, dict) for c in tree_path._vals(n.get("connections"))
                   if isinstance(c, dict) and int(c["id"]) in nodes and nodes[int(c["id"])].get("stringId")}
        for g in got.values():  # a passive only an anointed amulet gives joins nothing and costs no point
            g["plan"]["passives"] = [p for p in g["plan"]["passives"] if p["id"] in joined]
        plan = got[stages[-1][1]]["plan"]
        final = {p["id"]: p for p in plan["passives"]}
        cls = next((c for c in build_order_check.CLASS_OF if str(plan.get("ascendancy", "")).startswith(c)), None) or pob.load(dev)["context"]["class"]
        tree_path.seen_as(cls, plan.get("ascendancy") or "")
        by_id = {n["stringId"]: {"id": i, "name": tree_path.view(n).get("name", str(i)), "big": tree_path.kind(n) in ("notable", "keystone")} for i, n in nodes.items() if isinstance(n, dict) and n.get("stringId")}
        trees = {title: {p["id"] for p in got[title]["plan"]["passives"]} for _, title, gear in stages if not gear}
        parts, given_back = parts_of(stages, trees, respecs or {}, by_id, keep is not None)
        told += given_back
        for node, word in (picks or {}).items():
            p = final.get((nodes.get(node) or {}).get("stringId"))
            if not p or not nodes[node].get("isAttribute") or p.get("additional_text"):
                raise BadPlan(f"passive {node} is not an attribute passive of the finished tree without a choice")
            p["additional_text"] = f"Allocate {word}"
        unset = [i for s, p in final.items() if nodes[i := by_id[s]["id"]].get("isAttribute") and not p.get("additional_text")]
        if unset:
            told.append(f"{len(unset)} attribute passives have no attribute picked in the PoB file, so they give nothing there: "
                        f"pick with --attribute (ids {', '.join(map(str, sorted(unset)))})")
        old = {p["id"]: window(p) for p in (keep or {}).get("passives", [])}
        lost = {s for s, (lo, hi) in old.items() if s not in trees[tree_of(parts[0])] and lo < first and hi >= first - 1}
        if first in (respecs or {}):
            lost = levelling_tree.not_planned(lost, respecs[first], by_id)
        if lost:
            told.append("passives of the kept file that the finished tree lacks, left out: " + ", ".join(sorted(by_id.get(s, {}).get("name", s) for s in lost)))
        passives, roads = over_time(parts, trees, {t: {p["id"]: p for p in g["plan"]["passives"]} for t, g in got.items()}, nodes, cls,
                                    {p["id"]: p for p in (keep or {}).get("passives", []) if p["id"] not in lost}, ascended, wait)
        sets = [(1, {p["id"]: p.get("weapon_set") or 0 for p in (keep or {}).get("passives", [])})] if keep else []
        sets += [(start, {p["id"]: p.get("weapon_set") or 0 for p in got[title]["plan"]["passives"]}) for start, title, gear in stages if not gear]
        passives, moves = moved(passives, sets, {s: x["name"] for s, x in by_id.items()})
        if unplanned := sorted({level for level, _ in moves} - set(respecs or {})):
            raise BadPlan(f"level {unplanned[0]} moves passives between the shared tree and a weapon set, and each is given back and bought again: "
                          f"{', '.join(what for level, what in moves if level == unplanned[0])}. If that is meant, add --respec {unplanned[0]}")
        comes: dict[str, int] = {}       # the level a passive's own point comes
        for part in parts:
            road, starts, _ = next(r for r in roads if r[2] == part[0])
            for s, at in road.levels(starts, {}, ascended, ahead=0).items():
                if s not in {p["id"] for p in (keep or {}).get("passives", [])}:
                    comes.setdefault(s, at)
        orders: list[tuple[int, str, str]] = []      # what a respec brings: (its level, passive, its number)
        respec_words = []
        turns = [(part[0][0], next(t for _, t, gear in part if not gear), tree_of(before)) for before, part in zip(parts, parts[1:]) if before]
        for level, to, was in ([(first, next(t for _, t, gear in stages if not gear), None)] if character else []) + turns:
            try:
                p = respec_order.plan(pob, dev, to, *respec_order.source_of(dev, was, None if was else character), level_in(to) or level if was is None else level)
            except respec_order.NoOrder as e:
                raise BadPlan(f"the respec at level {level}: {e}") from None
            if p.faults:
                raise BadPlan(f"the respec at level {level} takes attributes from worn gear: " + "; ".join(p.faults[:4]))
            if not any(s.kind == "refund" for s in p.steps):
                continue
            sid = {x["id"]: s for s, x in by_id.items()}
            for i, words in respec_order.labels(p).items():
                if i in sid:
                    if was and words.startswith("New"):
                        comes.pop(sid[i], None)     # bought in the respec itself
                    orders.append((level, sid[i], f"{words} at level {level}" if turns else words))
            if was:      # what the respec has no point for yet waits for its own level, in the respec's order
                waits = {sid[i]: at for i, at in p.later.items() if i in sid}
                passives = [(s, x, max(level, level_for(waits[s][0])) if s in waits and level <= lo <= max(level, waits[s][1]) else lo, hi) for s, x, lo, hi in passives]
                comes |= {s: at for s, (_, at) in waits.items()}
            respec_words.append(f"Level {level}: {respec_order.in_short(p)}")
            told.append(f"level {level}, the order: " + "; ".join(respec_order.told(p)))
        still = {}
        if show_all_from:
            passives, still = all_at_once(passives, roads[-1][0], roads[-1][1], show_all_from, ascended)
            told.append(f"from level {show_all_from} the whole finished build shows; {len(still)} of its passives come later and say when")
        wrong_gear: list[str] = []
        for start, title, _ in stages:
            late = [i for i in got[title]["plan"]["inventory_slots"] if needs(i) > start]
            until = min((n - 1 for n, _, _ in stages if n > start), default=TOP)
            if never := [i for i in late if needs(i) > until]:
                (wrong_gear if (level_in(title) or 0) <= until else told).extend(f"'{title}' wears {item_name(i)} ({i['inventory_id']}), which needs level {needs(i)}, and the stage ends at {until}: the file would never show it" for i in never)
            if late and len(stages) > 1:
                told.append(f"'{title}' starts at {start}, but {len(late)} of its items need up to level {max(map(needs, late))}: until then they are mixed with the "
                            "older set, which nothing here measures. Start it at that level unless the mix is fine")
        if wrong_gear:
            raise BadPlan("; ".join(wrong_gear))
        wrong, why, left = [], receipt.reasons(dev), {}
        with tempfile.TemporaryDirectory() as tmp:
            on_the_road(dev, {title: tree_of(part) for part in parts for _, title, gear in part if gear}, stages[-1][1], picks or {}, Path(tmp) / dev.name)
            pob.load(Path(tmp) / dev.name)
        for road, starts, (start, title, gear_only) in roads:
            level = level_in(title) or start
            m, bad = measure(pob, road, starts, level, title)
            left[title] = max(0.0, m.get("spirit_unreserved", 0.0))
            allowed = [b for b in bad if (e := re.match(r"(\w+) resistance", b)) and level < CAMPAIGN_DONE and reason_for(why, f"resistance:{e[1]}", title)]
            told.append(f"level {start} {title}{' (gear only)' if gear_only else ''}, on the planner's tree at {level}: {m['dps']:,.0f} DPS, {m['ehp']:,.0f} effective life, "
                        f"resistances {m['fire_res']:.0f}/{m['cold_res']:.0f}/{m['lightning_res']:.0f}, chaos {m['chaos_res']:.0f}" + (f": {', '.join(bad)}" if bad else ""))
            if start < level:   # its last level flatters it: the passives of the whole stage are in
                new, lack = measure(pob, road, starts, start, title)
                told.append(f"  at its first level, {start}: {new['dps']:,.0f} DPS, {new['ehp']:,.0f} effective life, resistances {new['fire_res']:.0f}/{new['cold_res']:.0f}/{new['lightning_res']:.0f}"
                            + (f": {', '.join(lack)}" if lack else "") + (" (with gear it can't all wear yet)" if any(needs(i) > start for i in got[title]["plan"]["inventory_slots"]) else ""))
            if allowed:
                told.append(f"'{title}' keeps {', '.join(allowed)}: the build's reasons file says why")
            wrong += [f"{title}: {b}" for b in bad if b not in allowed]
        if wrong:
            if any(" resistance " in w for w in wrong) and stages[0][0] < CAMPAIGN_DONE:
                wrong.append(f"(a stage below level {CAMPAIGN_DONE} may stay under 75% where {receipt.reasons_file(dev).name} gives the reason for it, as for build_check.py: resistance:fire and so on)")
            raise BadPlan("on the passives the planner shows then, " + "; ".join(wrong))
    kept = keep or {}
    text = description if description is not None else kept.get("description") or (
        f"{name}, level {first} to finished: {stages[-1][1]}." if len(stages) > 1 else f"{name}: {stages[0][1]}. It has no levelling stages.")
    texts = attribute_texts([(s, {p["id"]: p for p in got[t]["plan"]["passives"]}) for s, t, gear in stages if not gear],
                            {p["id"]: p for p in kept.get("passives", [])})
    entry = {s: p for s, p, _, _ in passives}
    by_node = {x["id"]: s for s, x in by_id.items()}
    for s, words in still.items():
        texts[s] = ". ".join(x for x in (texts.get(s) or entry[s].get("additional_text"), words) if x)

    def words_of(s: str, p: dict, lo: int, hi: int) -> dict:
        """The passive's text while it shows at these levels."""
        more = [] if s in still else [f"Your point for it comes at level {comes.get(s)}"] * (lo < comes.get(s, 0) <= hi) + [w for level, x, w in orders if x == s and level <= hi]
        jewel = jewel_words([(start, got[t]["jewels"].get(by_id[s]["id"])) for start, t, _ in stages if start <= hi]) if s in by_id else None
        text = ". ".join(x for x in (texts.get(s) or p.get("additional_text"), jewel, *more) if x)
        return {"additional_text": text} if text else {}
    for g in got.values():       # a skill that a passive gives starts with the passive's point
        g["begins"] = {x["id"]: comes[by_node[x["node"]]] for x in g["given"] if by_node.get(x.get("node")) in comes}
    build = {"name": name, "ascendancy": plan.get("ascendancy"), "author": "Claude", "description": " ".join(x for x in (text, *respec_words, add) if x),
             "passives": [{**p, **words_of(s, p, lo, hi), "level_interval": [lo, hi]} for s, p, lo, hi in sorted(passives, key=lambda x: (x[2], x[0]))],
             "skills": merge_gems(kept.get("skills", []), [(s, stage_gems(got[t])) for s, t, _ in stages], first),
             "inventory_slots": merge_items(kept.get("inventory_slots", []), [(s, got[t]["plan"]["inventory_slots"]) for s, t, _ in stages], first)}
    told += short_of_spirit(build, [(s, left[t]) for s, t, _ in stages])
    for e in build["skills"]:
        e.pop("spirit", None)
    _, loose, _ = build_order_check.check(build, cls)
    if cut := build_order_check.cut_off(build, cls):
        raise BadPlan("passives that nothing joins any more after a respec: " + ", ".join(f"{name} at level {level}" for level, name, _ in cut[:5]))
    if loose:
        raise BadPlan("passives that unlock before anything joins them: " + ", ".join(str(x[1]) for x in loose[:5]))
    return build, told


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dev", type=Path)
    ap.add_argument("-o", "--out", type=Path, required=True)
    ap.add_argument("--stage", action="append", default=[], metavar="LEVEL=LOADOUT")
    ap.add_argument("--gear-only", action="append", default=[], metavar="LEVEL=LOADOUT")
    ap.add_argument("--attribute", action="append", default=[], metavar="ID=Dexterity")
    ap.add_argument("--respec", action="append", default=[], metavar="LEVEL[=PASSIVE,PASSIVE]")
    ap.add_argument("--character", default="", metavar="NAME")
    ap.add_argument("--keep", type=Path)
    ap.add_argument("--name")
    ap.add_argument("--description")
    ap.add_argument("--add")
    ap.add_argument("--show-all-from", type=int, default=0, metavar="LEVEL")
    ap.add_argument("--ascended", type=int, default=TOP, metavar="LEVEL")
    ap.add_argument("--wait", action="append", default=[], metavar="LEVEL=NAME")
    a = ap.parse_args()
    name = a.name or base_name(a.dev)
    try:
        stages = []
        for given, gear in ((a.stage, False), (a.gear_only, True)):
            for s in given:
                level, _, title = s.partition("=")
                if not title or not level.strip().isdigit() or not 1 <= int(level) <= TOP:
                    raise BadPlan(f"'{s}' is not LEVEL=LOADOUT")
                stages.append((int(level), title.strip(), gear))
        if not stages:
            raise BadPlan("name at least one --stage")
        picks = {}
        for s in a.attribute:
            node, _, word = s.partition("=")
            if not node.strip().isdigit() or word.strip().capitalize() not in ATTRIBUTES:
                raise BadPlan(f"'{s}' is not ID=Strength, Dexterity or Intelligence")
            picks[int(node)] = word.strip().capitalize()
        wait = {}
        for s in a.wait:
            level, _, what = s.partition("=")
            if not what.strip() or not level.strip().isdigit():
                raise BadPlan(f"'{s}' is not LEVEL=NAME")
            wait[what.strip()] = int(level)
        if a.out.suffix != ".build":
            raise BadPlan("the output is a .build file")
        others = [p for p in rivals(a.out.parent, base_name(a.dev), a.out) if not a.keep or p.resolve() != a.keep.resolve()]
        if others:
            raise BadPlan("a build has one planner file. Move these out first: " + ", ".join(p.name for p in others))
        build, told = make(a.dev, stages, name, json.loads(a.keep.read_text(encoding="utf-8")) if a.keep else None, a.description, a.add, picks, a.ascended,
                           levelling_tree.planned(a.respec), a.show_all_from, a.character, wait)
    except (BadPlan, PobError, OSError, json.JSONDecodeError, levelling_tree.BadRespec) as e:
        print(f"not written: {e}", file=sys.stderr)
        return 1
    a.out.write_text(json.dumps(build, indent=1, ensure_ascii=False), encoding="utf-8")
    for line in told:
        print(line)
    print(f"wrote {a.out}: {len(build['passives'])} passives, {len(build['skills'])} gems, {len(build['inventory_slots'])} items")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
