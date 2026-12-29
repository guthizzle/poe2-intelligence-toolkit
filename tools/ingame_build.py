#!/usr/bin/env python3
"""One in-game planner file (.build) for a whole build, from its first level to its finished version.

The owner (2026-12-23): one file per variant is not needed; one file should cover level 1 to the finish.
PoB's own export writes a file per loadout. This merges the stages you name into one, each shown from the level you give.

Usage:
  python tools/ingame_build.py "<build> - dev.xml" -o "<folder>/<build>.build" \\
      --stage "1=Acts 1-2 (lvl 25)" --stage "26=Acts 3-4 (lvl 45)" ... --stage "96=Endgame (lvl 96)"
      [--gear-only "65=Early maps (lvl 74)"] [--keep "<old>.build"] [--name "<build>"] [--description "<text>" | --add "<text>"]

  --stage      a loadout whose tree, gems and gear are used from that level. The last one is the finished version. Leave
               side variants out. Each stage's passives must contain the stage's before it, or nothing is written.
               A build without levelling stages is one stage: --stage "1=<loadout>".
  --gear-only  a loadout whose gems and gear are used, but whose tree leaves the road to the finished version. The road's own
               passives are shown, and PoB measures the gear on them: a resistance under 75% or a missing attribute is an error.
  --keep       take everything below the first listed level from this file as it is: hand-written notes, levels and order.
               List only the stages after it then. Passives keep their order, and their levels unless the points moved.
  --attribute  the choice for an attribute passive of the finished tree that the PoB file leaves open. It says which are.
  --add        text put after the kept file's description.
  --ascended   the level by which all ascendancy points are had, for a run that gets boosted through the trials.
               Without it they are shown at levels 20, 36, 55 and 68, two at a time.

Passives unlock 25 points ahead of the character, because the planner seems to read the level only when it loads (R-0359).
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
import build_order_check  # noqa: E402
import tree_path  # noqa: E402
from pob_headless import Pob, PobError, level_in  # noqa: E402

TOP = 100
AHEAD = 25       # points shown before the character has them
EARLY = 7        # levels a gem that is new to the build is listed ahead
QUEST_POINTS = ((1, 0), (14, 4), (28, 8), (40, 12), (50, 16), (60, 20), (64, 24))  # act ends the owner measured in 1.0.1, act 5 to be confirmed
ASCENDANCY = (20, 20, 36, 36, 55, 55, 68, 68)  # the level each ascendancy point is usually had
DEFAULT_ATTACK = "SkillGemPlayerDefault"


ATTRIBUTES = {"Strength": "str", "Dexterity": "dex", "Intelligence": "int"}


class BadPlan(ValueError):
    pass


def points_at(level: int) -> int:
    return level - 1 + max(p for start, p in QUEST_POINTS if level >= start)


def level_for(point: int, ahead: int = AHEAD) -> int:
    return next((lv for lv in range(1, TOP + 1) if points_at(lv) >= point - ahead), TOP)


def base_name(path: str | Path) -> str:
    """The build's name from its dev file: "Toad Stormweaver - dev.xml" is "Toad Stormweaver"."""
    return re.sub(r"\s*-\s*dev$", "", Path(path).stem, flags=re.I)


def rivals(folder: Path, build: str, own: Path | None = None) -> list[Path]:
    """Other planner files of this build in the folder or the ones in it."""
    return sorted(p for p in folder.rglob("*.build") if p != own and re.match(re.escape(build) + r"(?!\w)", p.stem, re.I))


# --- passives ------------------------------------------------------------------------
class Road:
    """The order passives are taken in, from the start to the finished tree."""

    def __init__(self, nodes: dict, cls: str, final: dict[str, dict]):
        self.final = final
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

    def reach(self, target: set[int]) -> None:
        """Take the rest of this tree, nearest notable or socket first."""
        target = target & self.main
        while target - self.have:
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

    def levels(self, starts: dict[str, int], kept: dict[str, int], ascended: int = TOP) -> dict[str, int]:
        """{passive: level it shows from}. A weapon set's points are free up to the other set's count."""
        out, shared, sets = {}, 0, {1: 0, 2: 0}
        names = {i: s for s, i in self.ids.items() if s in self.final}
        for i in self.order:
            which = self.final[names[i]].get("weapon_set") or 0
            if which:
                sets[which] += 1
            else:
                shared += 1
            out[names[i]] = level_for(shared + max(sets.values()))
        for s in self.free:
            out[s] = kept.get(s, starts[s])
        waiting, taken = [s for s in self.asc if s not in kept], sum(s in kept and not self.costless(s) for s in self.asc)
        far = self.steps_in_ascendancy()
        for s in sorted(waiting, key=lambda s: (starts[s], far.get(self.ids[s], len(far)))):
            out[s] = max(starts[s], min(ascended, ASCENDANCY[min(taken, len(ASCENDANCY) - 1)]))
            taken += not self.costless(s)
        out.update({s: kept[s] for s in self.asc if s in kept})
        for s in self.final:
            out.setdefault(s, 1)  # the class start
        return out

    def taken_at(self, level: int, starts: dict[str, int]) -> set[int]:
        """Passives a character of this level has points for, on this road."""
        have, shared, sets = set(), 0, {1: 0, 2: 0}
        names = {i: s for s, i in self.ids.items() if s in self.final}
        for i in self.order:
            which = self.final[names[i]].get("weapon_set") or 0
            now = (shared + (not which), {**sets, **({which: sets[which] + 1} if which else {})})
            if now[0] + max(now[1].values()) > points_at(level):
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


def stage_gems(exported: dict) -> list[dict]:
    """A loadout's gems to socket, each once; a gem inside another says so."""
    held = {g["id"]: g for g in exported["inside"] if g["id"] != g["group"]}
    holders = {}
    for g in held.values():
        holders.setdefault(g["group"], []).append(g["name"])
    out, seen = [], set()
    for s in exported["plan"]["skills"]:
        name = gem_name(s["id"])
        if s["id"] in seen or (not s.get("support_skills") and (name.startswith(DEFAULT_ATTACK) or s["id"] in exported["granted"])):
            continue
        seen.add(s["id"])
        s = dict(s)
        if s["id"] in holders:
            s["additional_text"] = f"Socket {' and '.join(holders[s['id']])} and these supports into {next(g['holder'] for g in held.values() if g['group'] == s['id'])}"
        out.append(s)
        for g in held.values():
            if g["group"] == s["id"] and g["id"] not in seen:
                seen.add(g["id"])
                out.append({"id": g["id"], "additional_text": f"Goes in {g['holder']}, not its own socket"})
    return out


def merge_gems(kept: list[dict], stages: list[tuple[int, list[dict]]], first: int) -> list[dict]:
    """One entry a gem, with the levels it and each support are used. `kept` ends just before `first`."""
    out = clip(kept, first)
    known = {e["id"] for e in out}
    for n, (start, gems) in enumerate(stages):
        end = stages[n + 1][0] - 1 if n + 1 < len(stages) else TOP
        for g in gems:
            now = next((e for e in out if e["id"] == g["id"] and e["level_interval"][1] == start - 1), None)
            text = g.get("additional_text", "")
            said = f"level {start}: {text}" if start > 1 and re.match(r"Level \d", text) else text
            if now is None:
                new = g["id"] not in known and start > 1
                lo = max(1, start - EARLY) if new else start
                now = {"id": g["id"], "additional_text": f"Use from level {start}." if new else "", "support_skills": [], "level_interval": [lo, end]}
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
                    line.append({**s, "level_interval": [lo, end]})
    for e in out:
        if not e.get("support_skills"):
            e.pop("support_skills", None)
        if not e.get("additional_text"):
            e.pop("additional_text", None)
    return out


def needs(item: dict) -> int:
    """The level an item can be worn at. A rare also asks for 80% of its highest modifier's level; its item level bounds that."""
    own = int(item.get("needs") or 1)
    rare = item.get("rarity") in ("RARE", "MAGIC")
    return max(own, 1, int(0.8 * item["item_level"]) if rare and item.get("item_level") else 1)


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
            worn = {k: v for k, v in item.items() if k not in ("needs", "rarity", "item_level")} | {"level_interval": [lo, end]}
            out.append(worn)
    return out


# --- the file ------------------------------------------------------------------------
def on_the_road(dev: Path, borrow: list[str], final: str, picks: dict[int, str], out: Path) -> None:
    """A copy of the dev file with these attribute choices, where the borrowing loadouts have the finished tree and their own jewels."""
    tree = ET.parse(dev)
    specs = {s.get("title"): s for s in tree.getroot().iter("Spec")}
    missing = [t for t in (*borrow, final) if t not in specs]
    if missing:
        raise BadPlan("no tree has the title of the loadout " + ", ".join(missing))
    chosen = specs[final].find(".//AttributeOverride")
    if picks and chosen is None:
        raise BadPlan(f"'{final}' has no attribute choices to add to")
    for node, word in picks.items():
        key = ATTRIBUTES[word] + "Nodes"
        chosen.set(key, ",".join(x for x in (chosen.get(key), str(node)) if x))
    for title in borrow:
        spec = specs[title]
        jewels = spec.find("Sockets")
        spec.attrib = {**specs[final].attrib, "title": title}
        spec[:] = [copy.deepcopy(e) for e in specs[final] if e.tag != "Sockets"] + ([jewels] if jewels is not None else [])
    tree.write(out, encoding="utf-8", xml_declaration=True)


def attribute_texts(stages: list[tuple[int, dict[str, dict]]], kept: dict[str, dict]) -> dict[str, str]:
    """What each passive's hover text says, with the level at which a stage picks another attribute."""
    said, now = {}, {}
    for s, p in kept.items():
        if p.get("additional_text"):
            said[s] = now[s] = p["additional_text"]
    for level, passives in stages:
        for s, p in passives.items():
            text = p.get("additional_text")
            if not text or text == now.get(s):
                continue
            pick = re.fullmatch(r"Allocate (\w+)", text)
            said[s] = f"{said[s]}. From level {level}: change it to {pick[1]}" if pick and s in now else text
            now[s] = text
    return said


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


def make(dev: Path, stages: list[tuple[int, str, bool]], name: str, keep: dict | None = None, description: str | None = None,
         add: str | None = None, picks: dict[int, str] | None = None, ascended: int = TOP) -> tuple[dict, list[str]]:
    """The planner file and what to tell. stages: (first level, loadout, gear only), any order."""
    stages = sorted(stages)
    first = stages[0][0]
    if stages[-1][2]:
        raise BadPlan("the last stage is the finished version, so its tree can't be gear only")
    if len({s[0] for s in stages}) < len(stages):
        raise BadPlan("two stages start at the same level")
    if keep is None and stages[0][2]:
        raise BadPlan("the first stage needs a tree")
    if keep is None and first > 1:
        print(f"note: nothing is shown below level {first}: this build has no earlier stage listed", file=sys.stderr)
    told = []
    with Pob() as pob:
        pob.load(dev)
        got = {}
        for _, title, _ in stages:
            pob.loadout(title)
            got[title] = pob.planner(title)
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
        road = Road(nodes, cls, final)
        starts, before = {}, None
        for start, title, gear_only in stages:
            if gear_only:
                continue
            here = {p["id"] for p in got[title]["plan"]["passives"]}
            for lost, said in ((sorted((before or (here, ""))[0] - here), f"'{title}' gives back passives of '{(before or ('', ''))[1]}'"),
                               (sorted(here - set(final)), f"'{title}' has passives the finished version doesn't")):
                if lost:
                    raise BadPlan(f"{said}: " + ", ".join(road.nodes[road.ids[s]].get("name", s) for s in lost[:8])
                                  + ". Fix its tree, or use --gear-only if only its gems and gear belong here")
            before = (here, title)
            for s in here:
                starts.setdefault(s, start)
        for node, word in (picks or {}).items():
            p = final.get((nodes.get(node) or {}).get("stringId"))
            if not p or not nodes[node].get("isAttribute") or p.get("additional_text"):
                raise BadPlan(f"passive {node} is not an attribute passive of the finished tree without a choice")
            p["additional_text"] = f"Allocate {word}"
        unset = [i for s, p in final.items() if nodes[i := road.ids[s]].get("isAttribute") and not p.get("additional_text")]
        if unset:
            told.append(f"{len(unset)} attribute passives have no attribute picked in the PoB file, so they give nothing there: "
                        f"pick with --attribute (ids {', '.join(map(str, sorted(unset)))})")
        old = {p["id"]: window(p) for p in (keep or {}).get("passives", [])}
        dropped = [s for s in old if s not in final and old[s][0] < first]
        if dropped:
            told.append("passives of the kept file that the finished tree lacks, left out: " + ", ".join(road.nodes[road.ids[s]].get("name", s) for s in dropped))
        groups: dict[int, list[int]] = {}
        for s, (lo, _) in old.items():
            if s in final:
                groups.setdefault(lo, []).append(road.ids[s])
                starts[s] = min(lo, starts.get(s, lo))
        road.follow([groups[lo] for lo in sorted(groups)])
        for _, title, gear_only in stages:
            if not gear_only:
                road.reach({road.ids[p["id"]] for p in got[title]["plan"]["passives"]})
        for start, title, _ in stages:
            late = [i for i in got[title]["plan"]["inventory_slots"] if needs(i) > start]
            if late and len(stages) > 1:
                told.append(f"'{title}' starts at {start}, but {len(late)} of its items need up to level {max(map(needs, late))}: until then they are mixed with the "
                            "older set, which nothing here measures. Start it at that level unless the mix is fine")
        shown = road.levels(starts, {s: lo for s, (lo, _) in old.items()}, ascended)
        wrong = []
        with tempfile.TemporaryDirectory() as tmp:
            on_the_road(dev, [t for _, t, gear in stages if gear], stages[-1][1], picks or {}, Path(tmp) / dev.name)
            pob.load(Path(tmp) / dev.name)
        for start, title, gear_only in stages:
            level = level_in(title) or start
            m, bad = measure(pob, road, starts, level, title)
            told.append(f"level {start} {title}{' (gear only)' if gear_only else ''}, on the planner's tree at {level}: {m['dps']:,.0f} DPS, {m['ehp']:,.0f} effective life, "
                        f"resistances {m['fire_res']:.0f}/{m['cold_res']:.0f}/{m['lightning_res']:.0f}, chaos {m['chaos_res']:.0f}" + (f": {', '.join(bad)}" if bad else ""))
            wrong += [f"{title}: {b}" for b in bad]
        if wrong:
            raise BadPlan("on the passives the planner shows then, " + "; ".join(wrong))
    kept = keep or {}
    text = description if description is not None else kept.get("description") or (
        f"{name}, level {first} to finished: {stages[-1][1]}." if len(stages) > 1 else f"{name}: {stages[0][1]}. It has no levelling stages.")
    texts = attribute_texts([(s, {p["id"]: p for p in got[t]["plan"]["passives"]}) for s, t, gear in stages if not gear],
                            {p["id"]: p for p in kept.get("passives", [])})
    build = {"name": name, "ascendancy": plan.get("ascendancy"), "author": "Claude", "description": " ".join(x for x in (text, add) if x),
             "passives": [{**p, **({"additional_text": texts[s]} if s in texts else {}), "level_interval": [shown[s], TOP]} for s, p in sorted(final.items(), key=lambda x: (shown[x[0]], x[0]))],
             "skills": merge_gems(kept.get("skills", []), [(s, stage_gems(got[t])) for s, t, _ in stages], first),
             "inventory_slots": merge_items(kept.get("inventory_slots", []), [(s, got[t]["plan"]["inventory_slots"]) for s, t, _ in stages], first)}
    _, loose, _ = build_order_check.check(build, cls)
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
    ap.add_argument("--keep", type=Path)
    ap.add_argument("--name")
    ap.add_argument("--description")
    ap.add_argument("--add")
    ap.add_argument("--ascended", type=int, default=TOP, metavar="LEVEL")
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
        if a.out.suffix != ".build":
            raise BadPlan("the output is a .build file")
        others = [p for p in rivals(a.out.parent, base_name(a.dev), a.out) if not a.keep or p.resolve() != a.keep.resolve()]
        if others:
            raise BadPlan("a build has one planner file. Move these out first: " + ", ".join(p.name for p in others))
        build, told = make(a.dev, stages, name, json.loads(a.keep.read_text(encoding="utf-8")) if a.keep else None, a.description, a.add, picks, a.ascended)
    except (BadPlan, PobError, OSError, json.JSONDecodeError) as e:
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
