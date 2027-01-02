#!/usr/bin/env python3
"""Puts into a draft what Path of Building leaves out of a skill's engine, so that a quick search judges the idea and not its bare skill (decision 0085).

No command: quick_build.py search --quick calls it first. Three things, each only with the game's own text behind it:

  repeats   parts of one use that hit many times (18 Mini Grenades) are counted, where PoB counts the first part alone
  cooldown  a Grenade or Trap whose own detonations drop the Scraps for the next Ordnance is thrown without waiting for its cooldown
  open      what can't be put in by rule: the class's own way to refill a stat, or a cooldown that something else breaks. Then the number means nothing yet
"""
from __future__ import annotations

import copy
import re

import engine
import limits
import obtainable
import skill_brief
import try_out

MANY = 2            # a part that hits this often in one use is counted beside the first
SCRAPS = 4          # "Gain an Ordnance after collecting 4 Scrap Parts" [gem/scrap-collector]
COLLECTOR = "Scrap Collector"
FREE = "Ordnance from Scrap Collector skips the cooldown [keyword/ordnance, gem/scrap-collector]"
PAYS = {"Grenade": "Grenade", "Trap": "Trap"}


def parts(skill: str) -> list[tuple[int, str, float]]:
    """Each part of one use, in Path of Building's order: its number, its name, how many hits."""
    why = engine.profile(skill)["makes"]["hit"][1]
    return [(i, m[2], float(m[1])) for i, m in enumerate(re.finditer(r"([\d.]+) \(([^()]+)\)", why), 1)]


def bursts(skill: str) -> set[str]:
    """The parts that are blasts with a radius of their own. Blasts of one use overlap on a boss; bolts and arrows that pick a target need a source before more than one counts."""
    name, out = "", set()
    for line in skill_brief.said(obtainable.gem_index()[skill.lower()]):
        if line.startswith("*"):
            name = line.strip("*")
        elif re.search(r"explosion radius", line, re.I):
            out.add(name)
    return out


def scraps(skill: str) -> float:
    """How many Scraps one throw of one Grenade or Trap drops with Scrap Collector, 0 for any other skill."""
    me = engine.profile(skill)
    if not me["tags"] & set(PAYS) or not me["wait"]:
        return 0.0
    n, through, *_ = engine.chains(skill).get("remnant or orb collected", (0.0, ""))
    return n if through.startswith(COLLECTOR) else 0.0


def put_in(plan: dict, skill: str) -> tuple[dict, list[str]]:
    """The plan with the repeats and the free cooldown, and what was done. The plan itself stays as it is."""
    new, said = copy.deepcopy(plan), []
    x = new["loadouts"][0]
    group = try_out.find_skill(x, skill)
    counted = {g.get("stat_set") or 1 for g in x["skills"] if try_out.name_of(g["gems"][0]).lower() == skill.lower()}
    if (group.get("stat_set") or 1) == 1:
        for n, name, hits in parts(skill):
            if hits >= MANY and n not in counted:
                times = hits if name in bursts(skill) else 1
                try_out.change_also(x, f"{skill}, form {n}, times {times:g}")
                said.append(f"{name} counted {times:g} times beside the first part. " + (f"All of them hitting one boss is a reading to settle (python tools/find.py \"{skill} hits one enemy\")"
                            if times > 1 else f"The game says {hits:g}, and nothing says that one boss takes more than one: a source for it is worth looking for"))
    drops = scraps(skill)
    if drops >= SCRAPS and not any("Cooldown Recovery Rate for" in t for t in x["custom"].values()):
        if not any(COLLECTOR.lower() in try_out.skills_in(g) for g in x["skills"]):
            try_out.change_skill(x, f"+{COLLECTOR}")
        kind = next(iter(engine.profile(skill)["tags"] & set(PAYS)))
        x["custom"][FREE] = f"10000% increased Cooldown Recovery Rate for {kind} Skills"
        said.append(f"no cooldown: one use drops about {drops:.0f} Scraps and {SCRAPS} make the Ordnance for the next ({COLLECTOR}). You have to stand where they fall")
    return new, said


def still_open(plan: dict, skill: str) -> list[str]:
    """What of the engine isn't in and can't be put in by rule."""
    x, out = plan["loadouts"][0], []
    held = engine.profile(skill)["tags"] & {"Channelling", "Sustained"}   # its wait runs while it is held
    if engine.profile(skill)["wait"] and not held and FREE not in x["custom"] and not any("ooldown" in t for t in x["custom"].values()):
        worn = " ".join([*x["items"].values(), *(n for g in x["skills"] for n in map(try_out.name_of, g["gems"]))])
        free = list(dict.fromkeys(p["name"] for p in limits.for_skill(skill).get("cooldown", []) if p["outright"] and p["name"] not in worn))
        if free:
            out.append(f"it waits {engine.profile(skill)['wait']:g} s between uses, and these break that: {', '.join(free[:5])}")
    return out
