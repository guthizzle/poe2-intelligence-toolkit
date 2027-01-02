#!/usr/bin/env python3
"""One check for a whole build: everything the harness knows how to fault, for every loadout.

  python tools/build_check.py <build.xml>                       every loadout
  python tools/build_check.py <build.xml> --loadout "<name>"    one loadout
  python tools/build_check.py <build.xml> --boss giga-juice     against another boss of tools/juice_boss.py
  python tools/build_check.py <build.xml> --json                the same, for tools
  python tools/build_check.py <file.build>                      an in-game planner file (gems, uniques, order)

It asks the existing checkers and PoB itself, and judges the answers by the owner's standing rules
(its own checks below, and tools/builds.py bar). It ends with what is left before the build is finished. It only reads: nothing is logged, fetched or saved, and the build isn't changed.
A reason in the reasons file can keep most faults. None can keep class, level, attribute, hands, locked, disconnected, not-in-build
or reward-twice: the character can't have that, so the build gets no receipt.

What each check looks at:
  class                      gear, skills and passives only another class or ascendancy has, such as Fists of Stone on an Invoker (obtainable.py)
  not-in-game, unconfirmed   gems, items and passives 1.0 has (obtainable.py)
  costly-or-narrow           items that work for one named skill, or cost over 100 divines (obtainable.py)
  item                       affix counts, crafted modifiers, modifier groups, item level (affix_check.py)
  blocked-support            supports the skill can't use (support_check.py)
  custom-modifier            lines typed into PoB by hand, and the result without each
  resistance                 fire, cold and lightning at 75% in every loadout from the first maps on; in the campaign it is only told
  chaos-resistance           50% in endgame loadouts, with the largest chaos hit survived in full juice
  rarity                     100% increased item rarity from maps on
  attribute, spirit, level   what gear and gems ask for against what the character has
  mana                       recovery covers spending, or the pool lasts the loadout's own boss fight. With a
                             saved fight plan (fights.py plan), or --boss giga-juice, the fight is played out
                             use by use instead (tools/mana_fight.py)
  not-in-build               a typed line or a setting whose reason names something this loadout doesn't have
  weapon                     a gem the worn weapons can't use, buffs and Spirit gems too; a warning when only one weapon set fits
  cost                       a skill whose one use costs more than the build's whole pool of mana, life, Energy Shield, Runic Ward or
                             Rage, supports included, so it can never be used (mechanics/skill-costs)
  doubled-gem                one skill gem socketed twice with different supports: the game takes one copy (build-craft/judging-supports). A second
                             row with the same supports, which counts another part of the damage, is fine; a copy inside a totem's gem warns
  banner-set                 a banner tied to one weapon set while what is pressed keeps the other out: placing a banner doesn't swap sets
  empty-support              a skill, buff or item's skill with fewer than five supports and no word about it in its label: a warning
  one-off-part               a skill counted several times with a part that happens once a use (Tempest Bell's Impact): a warning
  mark-crit                  Sniper's Mark's crit bonus, which PoB gives to every critical hit and the game to one per mark
  minion-cull, presence, minion-life   a minion build: Culling Strike only the character has, the damage lost when they stand outside your Presence, and
                             their life and resistances
  reward-twice               a campaign reward typed in that the tree already gives, such as 100 Spirit
  hit-rate                   a skill counted several times that PoB already gives a fixed hit rate
  not-to-be-had              a gem above the highest level it can have, corruption included, or an item in a third weapon set nothing gives
  gem-numbers                a gem whose numbers in PoB differ from the game's own files (tools/gem_fit.py compare)
  flask                      whether life and mana last the hardest boss (giga-juice) with no flask pressed: a warning, as one that
                             runs by itself (Lavianga's Spirits) is no button
  aura-radius                how far each curse in Blasphemy really reaches, which PoB shows too small: information
  travel-speed               metres a second between packs, from its Blink, dash and movement speed (map_speed.py): information
  rings                      two rare rings at endgame, where one and Kalandra's Touch does: a warning (not for a budget or league start loadout)
  charges                    with a saved fight plan: the charges each spender really finds, and the DPS at that (charge_budget.py)
  stage-names                acts, early maps, midgame or endgame in a loadout's name: a warning, as builds have the stages of build_stages.py now
  clear                      how much of a screen of packs one use kills and how long all of it takes, by the best skill pressed (pack_clear.py): a warning when slow
  swap-key                   one skill set up for both weapon sets, which only the swap key reaches
  reasons-file               reasons in a file with another name than this build's, which nothing reads: a warning
  no-owner-data              this copy has none of the owner's rules, minimums or verdicts, so nothing was held against them: a warning
  boss-time                  time to kill the boss of its stage (build_stages.py, juice_boss.py): over 20 s fails a map stage
  condition                  settings that change the numbers and that nothing in the build supplies. "The enemy is Shocked" and the like count for
                             the share of the boss fight the build's own hits keep it up, and fail when nothing does. "Armour Broken" warns when the
                             main skill can't break Armour and no other skill does
  ailment                    how often its hits put each ailment on the boss, how strong, and the share of the fight it is up (ailments.py)
  ailment-trigger            spells triggered by Energy: a fail when nothing sets them off on the boss, a warning when PoB counts far more
  ailment-wait               lines that wait for a Freeze, Shock or Ignite that never comes (a gem fails), or comes on packs only (a warning)
  ailment-on-you             Freeze, Bleeding, Corrupted Blood, Ignite, Poison, Shock and Chill on the character with no answer: a warning
  assumption                 numbers that rest on something untested: a skill counted several times over, and what the ledgers
                             (combos, predictions) hold as unverified for this build's pieces
  hands                      two weapons that can only be held together with a passive the tree lacks (Giant's Blood)
  points, disconnected       passive and ascendancy points spent or left over, and passives that don't join the tree
  locked                     passives another ascendancy unlocks, which PoB lets anyone take
  loose-small                small passives that lead to no notable, keystone or jewel socket taken and give less a point than the best whole
                             cluster in reach. Those that give more pass (small-worth, tools/small_passives.py). A cluster a later stage finishes
                             is only begun (cluster-begun). .build files are checked at every level, their worth from the dev file beside them
  idle-passive               passives whose removal changes nothing PoB works out, whichever skill is looked at
  flask-passive              passives that only pay when a flask is pressed, also on the way to something else: the owner presses none
  flask-pressed              a flask set as running in PoB, or a "flask active" setting, though nothing keeps it running by itself
  no-choice                  passives that offer a choice, taken with none picked
  detour                     attribute and idle travel passives where a shorter route reaches the same tree. A reason for keeping it has to say what it
                             costs, in the words of the finding ("costs 1 point"), or it doesn't count
  refund                     campaign trees that take passives back (levelling_tree.py)
  respec-order               the same trees, where no order of giving back and taking keeps the attributes of the worn gear (respec_order.py)
  slow-while-using           how fast you move while the main skill is held, and notes that leave it out
  crit-unpaid                passives that pay only on a Critical Hit, without one for the chance, where they give less than others
  half-used                  passives of which a line waits for what this build doesn't do, such as Combo or a Mark
  res-runes                  resistance runes on full juice and super investment that the caps can do without, and the change that frees each (res_runes.py)
  dear-rune                  a rune of 20 div or more where one of a tenth of its price gives the same numbers
  late-gear                  gear that can first be worn near the end of its stage
  weapon-sets                both weapon sets in use, and passives of their own that one or both could still have (tree_sets.py)
  owned-better               gear the player owns that clearly beats what is worn, measured in PoB (owned_better.py)
  character, worn-replaced   a build that is being played: a fresh look at the character, and what each new piece gives over the one worn now
  button                     every button beside the main skill, with its cooldown and use time: each needs a reason to be pressed
  hidden-cooldown            a support that gives its skill a cooldown PoB doesn't count (Expanse), so its DPS is far too high
  full-dps                   no damage source ticked for Full DPS
  full-dps-sets              Full DPS that adds up skills of both weapon sets, which are never used at once
  item-skill                 a skill an item gives, set up in PoB under an item that isn't worn any more: PoB drops it, and its damage, without a word
  uncounted                  "per Undead Minion" lines, which PoB can't read: the line to type in for the minions the build has out, and what it adds
  rage                       how long hits take to fill the Rage that is set (one hit every 0.5 s counts), and the average over the boss fight while it climbs
  hazard-rate                a hazard you don't lay with an attack, whose damage PoB still raises with attack speed: a warning
  corrupted-with-more        a corrupted rare amulet or ring that also has an anoint or catalyst quality: a warning, because neither goes on after the corruption
  liturgy                    Moderate Liturgy's +1 to Limit typed in with fewer than three worn curse items: a warning
  banners                    several banners counted as placed at once, where the game allows one: a warning
  spectre-attack             a Spectre with no published attack time, so PoB's damage for it means nothing: a warning (tools/monsters.py)
  uptime                     each condition, stack, charge and buff the damage counts all the time, its share of the boss fight, and the damage with that counted (tools/uptimes.py)
  planner-stale              the .build file beside it shows other passives, skills or supports than any finished loadout: a warning
  set-defence                defensive passives only one weapon set has, so the other set's skills are used without them
  empty-slot, fires-too-fast, charm-slots, no-recovery, rests-on, on-a-guess, enablers, owner-bar, gear-changes, stages, slow-support, fed-support, idle-support, idle-line, not-crit-recently, no-catalyst, free-affix, holds-itself, first-hit, granted-twice, anoint, unique-jewels   warnings that began as reviewers' findings (tools/review_checks.py says what each means)
  planner-files              more than one in-game .build file of this build beside it (tools/ingame_build.py makes the one)

Levels: fail (must be fixed or excused), warn (look at it), info (a measured fact).

A line typed into PoB, a setting nothing in the build shows and a gem that stands in for another need a reason that names its
source: an id of the library or a ledger (R-0090, gem/sunder, C-0096), a test (T-0038) or a file in data/. Where that source is
no proof, or the numbers lean on a setting without one, the build passes as CONDITIONAL, with what it would lose (sources.py).

A fail can be kept on purpose. Put the reason in "<full file name>.reasons.json" beside the build:
  {"chaos-resistance@endgame-lvl-96": "why this is fine", "idle-passive:4313": "for every loadout"}
The key is the finding's id, or the part before "@" to cover every loadout. An id names the check and
its subject, never a number that moves, so it stays the same between runs. The build passes when every
fail is fixed or excused. Two faults of one item share an id: a reason that keeps several gets a warning that lists them (kept-several).
A file with several loadouts remembers one main skill for all. Where a loadout doesn't count that one, it is judged on its own (--all says so).

Needs PoB: python tools/pob_headless.py setup. About 10 seconds a loadout.
Exit code: 0 passes, 1 has unexcused fails, 2 could not be checked.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import os
import pickle
import random
import re
import sys
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import affix_check  # noqa: E402
import ailments  # noqa: E402
import build_feel  # noqa: E402
import builds  # noqa: E402
import build_order_check  # noqa: E402
import ingame_build  # noqa: E402
import juice_boss  # noqa: E402
import ledger  # noqa: E402
import levelling_tree  # noqa: E402
import make_build  # noqa: E402
import monsters  # noqa: E402
import charge_budget  # noqa: E402
import db  # noqa: E402
import fight_play  # noqa: E402
import fight_rows  # noqa: E402
import fights  # noqa: E402
import gem_fit  # noqa: E402
import mana_fight  # noqa: E402
import mana_fix  # noqa: E402
import map_speed  # noqa: E402
import obtainable  # noqa: E402
import pack_clear  # noqa: E402
import receipt  # noqa: E402
import records  # noqa: E402
import review_checks  # noqa: E402
import small_passives  # noqa: E402
import sources  # noqa: E402
import job_guide  # noqa: E402
import whats_left  # noqa: E402
import build_stages  # noqa: E402
import outcomes  # noqa: E402
import shared_records  # noqa: E402
import support_check  # noqa: E402
import tree_path  # noqa: E402
import uptimes  # noqa: E402
from receipt import slug  # noqa: E402
from pob_headless import Pob, PobError, level_in  # noqa: E402

RESISTANCE_CAP = 75
CHAOS_FLOOR = 50
RARITY_FLOOR = 100
MAPS_LEVEL, ENDGAME_LEVEL = build_stages.MAPS, build_stages.LATE
EASY_S, SLOW_S = 10, 20
CLEAR_SHARE, CLEAR_S = 0.40, 4.0   # of pack_clear.py's screen a use, and seconds until all of it is dead: our reading of "about a screen", on packs that are our estimate
ASCENDANCY_POINTS = 8
ALL_ASCENDED = 20         # the level from which the owner has all of them, late in a league (2026-12-29)
AILMENT_HALF = 0.5        # up for less of the fight than this, a ticked ailment that the DPS leans on is mostly not there: it fails
AILMENT_LEAST, AILMENT_LEAN = 0.05, 0.05   # an ailment up for less of the fight than this isn't there; DPS that leans on its gaps by more than this is called out
FELT = 0.01          # a ticked setting counts when DPS or effective life moves by more than this
BIG = 0.20           # and is called out when DPS leans on it by more than this

SETUP = re.compile(r"^(enemy(?!Multiplier)|misc_|skill_number|resistancePenalty|Disable|ignore|presetBoss|repeatMode|resourceGain|customMods)", re.I)
UP_TO_YOU = {"conditionMoving", "conditionStationary", "conditionSprinting", "conditionEnemyIsolated", "multiplierNearbyEnemies",
             "multiplierNearbyRareOrUniqueEnemies", "conditionHitRecently", "conditionAttackedRecently",
             "conditionCastSpellRecently", "conditionUsedSkillRecently", "conditionBeenHitRecently"}
GAINS = r"\b(gain|grant|generat|remnant)(?:(?!\b(?:when|if|per|for each)\b|consum)[^.\n])*?"   # not "Recover Mana when you consume a ..."
INFUSION = r"leav\w+ behind an? [\w ]*infusion|\b(create|drop) an? [\w ]*infusion|\bgenerate [\w ]*infusion|\bgain an? (?!additional)[\w ]*infusion"   # not a skill that only consumes one
# What has to be somewhere in the build's gems, gear or passives for a setting to be true. First match wins.
SUPPLY = [(re.compile(a, re.I), re.compile(b, re.I | re.S), what) for a, b, what in (
    (r"frenzy", GAINS + r"frenzy charge", "a way to gain Frenzy Charges"),
    (r"power(?!cord).*charge", GAINS + r"power charge", "a way to gain Power Charges"),
    (r"endurance", GAINS + r"endurance charge", "a way to gain Endurance Charges"),
    (r"wither", r"wither", "a source of Withered"),
    (r"shock\w*ground", r"shocked ground", "a source of Shocked Ground"),
    (r"chill\w*(ground|area)", r"chill(ed|ing) (ground|area)", "a source of Chilled Ground"),
    (r"ignit\w*ground", r"ignited ground", "a source of Ignited Ground"),
    (r"shock", r"shock", "a source of Shock"),
    (r"poison", r"poison", "a source of Poison"),
    (r"ignite|burning", r"ignit", "a source of Ignite"),
    (r"bleed", r"bleed", "a source of Bleeding"),
    (r"chill", r"chill", "a source of Chill"),
    (r"fr(eeze|ozen)", r"fr(eeze|ozen)", "a source of Freeze"),
    (r"electrocut", r"electrocut", "a source of Electrocute"),
    (r"pinned", r"\bpin(ned|ning)?\b", "a source of Pin"),
    (r"stun", r"stun", "a source of Stun"),
    (r"blind", r"blind", "a source of Blind"),
    (r"maim", r"maim", "a source of Maim"),
    (r"hinder", r"hinder", "a source of Hinder"),
    (r"intimidate", r"intimidat", "a source of Intimidate"),
    (r"curse|hex", r"curse", "a curse"),
    (r"mark", r"\bmark", "a mark"),
    (r"exposure", r"exposure", "a source of Exposure"),
    (r"armourbr|brokenarmour|fullybroken", r"break[^.\n]*armour|armour[^.\n]*br(oken|eak)", "a source of Armour Break"),
    (r"rage", r"\brage\b", "a source of Rage"),
    (r"tailwind", r"tailwind", "a source of Tailwind"),
    (r"onslaught", r"onslaught", "a source of Onslaught"),
    (r"valour|banner", r"valour|banner", "a banner"),
    (r"totem", r"totem", "a totem"),
    (r"minion|spectre|companion", r"minion|companion|spectre", "minions"),
    (r"hazard", r"hazard", "a Hazard skill"),
    (r"leech", r"leech", "a source of Leech"),
    (r"warcry", r"warcry|cry\b", "a warcry"),
    (r"empowered$", r"\bempower(s|ing)\b|counts? as empowered", "a source of Empowered"),
    (r"parr(y|ied)", r"parr(y|ied)", "Parry"),
    (r"combo", r"combo", "a skill that builds Combo"),
    (r"demonform|shapeshift", r"demon form|shapeshift", "a shapeshift"),
    (r"lifetap", r"lifetap", "Lifetap"),
    (r"flask", tree_path.CONSTANT + "|" + tree_path.REVERIE, "a flask that runs without being pressed"),
    (r"charm", r"charm", "a charm"),
    (r"infusionconsumed", INFUSION, "a source of Infusions to consume"),
    (r"infusion", r"infus", "a source of Infusion"),
    (r"energyshield", r"energy shield", "Energy Shield"),
    (r"block", r"block", "a chance to block"),
    (r"dodge", r"", "the dodge roll"),
    (r"crit", r"critical", "critical hits"),
    (r"offering|corpse", r"offering|corpse", "a corpse or offering skill"),
    (r"consecrated", r"consecrated", "Consecrated Ground"),
    (r"killed", r"", "kills"),
    (r"channel", r"\bchannel", "a skill you hold down (Channelling)"),
)]
# Words in a passive's text that name something PoB often doesn't show in its numbers.
QUIET = re.compile(r"\b(mark|curse|charm|flask|minion|totem|companion|banner|warcry|offering|remnant|parr\w+|stun|pin\w*|blind|herald|"
                   r"knockback|presence|duration|area of effect|pickup|light radius|thorns|invocat\w+|combo)", re.I)
# Words in a passive that ask for a weapon in hand -> how PoB calls the types that will do.
IN_HAND = [(re.compile(words), re.compile(types)) for words, types in (
    (r"\bTwo Handed Melee\b", r"^Two Hand|^Quarterstaff$|^Talisman$"), (r"\bOne Handed Melee\b", r"^One Hand|^Claw$|^Dagger$|^Flail$|^Spear$"), (r"\bBows?\b", r"^Bow$"),
    (r"\bCrossbows?\b", r"^Crossbow$"), (r"\bQuarterstaff|\bQuarterstaves\b", r"^Quarterstaff$"), (r"\bSpears?\b(?! Throw)", r"Spear"), (r"\bMaces?\b", r"Mace"), (r"\bSwords?\b", r"Sword"),
    (r"\bAxes?\b", r"Axe"), (r"\bDaggers?\b", r"Dagger"), (r"\bClaws?\b", r"Claw"), (r"\bFlails?\b", r"Flail"), (r"\bTalismans?\b", r"Talisman"))]
COLOUR = re.compile(r"\^x[0-9A-Fa-f]{6}|\^\d")


POOR = 1.5       # a branch that gives this many times less a point than what is in reach fails, unless it serves something else too: our choice
SERVES = ("move", "mana_regen", "mana_unreserved", "spirit_unreserved", "life_regen", "life_leech", "rarity", "fire_res", "cold_res", "lightning_res", "chaos_res", "duration")


def main_set(pob: Pob, nodes: dict[int, dict]) -> int:
    """The weapon set (1 or 2) the main skill is used with: with it in hand nothing changes. 1 when both give the same."""
    if not any(n.get("weapon_set") for n in nodes.values()):
        return 1
    now, *each = [{k: v for k, v in m.items() if isinstance(v, (int, float))} for m in (pob.eval(), pob.eval(weapon_set=1), pob.eval(weapon_set=2))]
    return 2 if each[1] == now != each[0] else 1


def other_set(pob: Pob, view: dict, main: str, nodes: dict[int, dict], branches: list[tuple[set[int], int]], n: int) -> list[str]:
    """What the branches of the weapon set the main skill isn't used with do while that set is in hand, for its own skills too: only those that do little."""
    if not branches:
        return []
    heads = {g["gems"][0]["name"] for g in view["groups"] if g["enabled"] and g["gems"]} - {main}
    pob.watch(heads)
    try:
        flat = lambda m: {k: v for k, v in m.items() if isinstance(v, (int, float))} | {f"{s}'s {k}": v for s, row in (m.get("skills") or {}).items() for k, v in row.items() if isinstance(v, (int, float))}  # noqa: E731
        base, out = flat(pob.eval(weapon_set=n)), []
        for branch, end in branches:
            m = flat(pob.eval(remove=sorted(branch), weapon_set=n))
            if not any(abs(m.get(k, 0) - v) > 0.01 * max(abs(v), 1e-9) for k, v in base.items()):
                out.append(f"the {len(branch)} points that lead to {nodes[end]['name']} ({end}) move no number by 1%, of the character or of a skill")
        return out
    finally:
        pob.watch()


def other_weapon(lines: list[str], view: dict) -> bool:
    """Whether every line of a passive is about a weapon this loadout doesn't hold, in either set."""
    held = [i["type"] for i in view["items"] if i["slot"].startswith("Weapon")]
    asks = [[types for words, types in IN_HAND if words.search(line)] for line in lines]
    return bool(asks) and all(types and not any(t.search(h) for t in types for h in held) for types in asks)


def two_rings(name: str, level: int, items: list[dict]) -> bool:
    """Whether an endgame loadout pays for two rare rings where one and Kalandra's Touch would do."""
    if level < ENDGAME_LEVEL or re.search(r"budget|league.?start", name, re.I):
        return False
    return sum(i["slot"] in ("Ring 1", "Ring 2") and i.get("rarity") == "RARE" for i in items) == 2


def stage(name: str, level: int) -> str:
    """campaign, maps or endgame (full juice)."""
    if level < MAPS_LEVEL:
        return "campaign"
    return "endgame" if build_stages.of(name, level).id in ("full-juice", "super") else "maps"


class Findings(list):
    def add(self, check: str, level: str, loadout: str | None, what: str, evidence: str, about: str = "", rests: dict | None = None, **more) -> None:
        """more: said beside the finding for tools: unsupplied=True, a setting the build can't have although this only warns; set={setting: value}, what it does supply."""
        ident = check + (f":{slug(about)}" if about else "") + (f"@{slug(loadout)}" if loadout else "")
        if not any(f["id"] == ident and f["what"] == what for f in self):
            taken = [f for f in self if f["id"] == ident]
            if taken:  # two facts about one subject share its id, and the worst of them sets the level
                f = taken[0]
                f["faults"] = [*f.get("faults", [f["what"]]), what]
                f["what"] += f"; {what}"
                f["level"] = min(f["level"], level, key=("fail", "warn", "info").index)
                f.update(more)
                return
            self.append({"id": ident, "loadout": loadout, "level": level, "what": what, "evidence": evidence, "reason": None,
                         **({"rests": rests} if rests else {}), **more})


# --- from the file itself ----------------------------------------------------
def item_skill_links(root: ET.Element) -> list[tuple[str, str, str]]:
    """(loadout, skill, what is wrong) for each skill group with supports or damage of its own whose item isn't worn any more.

    PoB ties such a group to its item by source="Item:<id>:<name>" and slot, and drops it silently when they fit nothing worn."""
    items, out = {i.get("id"): (i.text or "").strip() for i in root.iter("Item")}, []
    sets = {s.get("title"): s for s in root.iter("ItemSet")}
    for s in root.iter("SkillSet"):
        worn = sets.get(s.get("title")) if len(sets) != 1 else next(iter(sets.values()))
        if worn is None:
            continue
        slots = {x.get("name"): x.get("itemId") for x in worn.iter("Slot") if x.get("itemId") not in (None, "0")}
        for g in s.iter("Skill"):
            m, gems = re.match(r"Item:(-?\d+):(.*)", g.get("source") or ""), [x.get("nameSpec") or x.get("skillId") or "?" for x in g.iter("Gem")]
            if not m or not gems or g.get("enabled") == "false" or len(gems) < 2 and g.get("includeInFullDPS") != "true":
                continue    # a bare leftover changes nothing
            if slots.get(g.get("slot")) == m[1]:
                continue
            gives = [(slot, i) for slot, i in slots.items() if re.search(rf"Grants Skill:.*\b{re.escape(gems[0])}\b", items.get(i, ""))]
            fix = "; ".join(f"{slot} gives it now: source=\"Item:{i}:{', '.join(items[i].splitlines()[1:3])}\" slot=\"{slot}\"" for slot, i in gives)
            out.append((s.get("title") or "Default", gems[0], f"{gems[0]}{' with ' + ', '.join(gems[1:]) if gems[1:] else ''} belongs to item {m[1]} ({m[2]}) in {g.get('slot') or 'no slot'}, "
                        f"which isn't worn there: PoB leaves the group out{' of Full DPS too' if g.get('includeInFullDPS') == 'true' else ''}. {fix or 'Nothing worn gives this skill: take the group out or wear its item'}"))
    return out


def giving_back(path: Path) -> list[tuple[str, str]]:
    """The campaign stages that lack passives of the stage before, each with that one."""
    titles = sorted((t for s in ET.parse(path).getroot().iter("Spec") if (t := s.get("title") or "") and (level_in(t) or 999) <= MAPS_LEVEL), key=level_in)
    return [(step["from"], step["to"]) for step in levelling_tree.check(levelling_tree.stages(path, titles), 0.5) if step["refunded"]] if len(titles) > 1 else []


def file_checks(path: Path, out: Findings, wanted) -> None:
    """The checks that read the file: `wanted(title)` says whether a set of that title is asked for."""
    for (thing, why), where in sorted(obtainable.wrong_class(path).items()):
        for title in filter(wanted, sorted(where)):
            out.add("class", "fail", title, f"{thing}: {why}", "tree, gem and base data (tools/obtainable.py)", thing)
    for (level, kind, thing, why), where in sorted(obtainable.check_xml(path).items()):
        if thing in obtainable.turned_names():
            continue   # said above
        for title in filter(wanted, sorted(where)):
            out.add("not-in-game" if level == "FAIL" else "unconfirmed", "fail" if level == "FAIL" else "warn", title,
                    f"{kind} {thing}: {why}", "harness 1.0 data (tools/obtainable.py)", thing)
    for (thing, why), where in sorted(obtainable.cautions(path).items()):
        for title in filter(wanted, sorted(where)):
            planned = "costs about" in why and "super high" in title.lower()  # that stage is meant to be dear
            out.add("costly-or-narrow", "info" if planned else "warn", title, f"{thing}: {why}", "saved prices and the item's text (tools/obtainable.py)", thing)
    for (level, name, why), where in sorted(affix_check.check_xml(path).items()):
        for title in filter(wanted, sorted(where)):
            out.add("item", "fail" if level == "FAIL" else "warn", title, f"{name}: {why}",
                    "harness modifier data (tools/affix_check.py)", name)
    for f in support_check.check(str(path), *support_check.load(support_check.DEFAULT_SRC)):
        if wanted(f["loadout"]):
            out.add("blocked-support", "fail", f["loadout"], f"{f['support']} does nothing on {f['skill']}: {', '.join(f['blocked'])}",
                    "PoB skill data (tools/support_check.py)", f"{f['support']} {f['skill']}")
    for r in build_feel.loadouts(path, set(), set()):
        if wanted(r["loadout"]):
            if not r["full_dps_on"]:
                out.add("full-dps", "fail", r["loadout"], "no damage source is ticked for Full DPS, so PoB shows the main skill alone",
                        "the file (tools/build_feel.py)")
            elif r["full_dps_off"]:
                out.add("full-dps", "info", r["loadout"], "not counted in Full DPS: " + ", ".join(r["full_dps_off"]),
                        "the file (tools/build_feel.py)")
    for title, skill, what in item_skill_links(ET.parse(path).getroot()):
        if wanted(title):
            out.add("item-skill", "warn", title, what, "the file: a skill group's item against the items worn", skill)
    old = [t for t in (s.get("title") or "" for s in ET.parse(path).getroot().iter("Spec")) if build_stages.OLD.search(t) and not build_stages.named(t)]
    if old:
        out.add("stage-names", "warn", None, f"names stages the old way ({', '.join(old[:3])}{' ...' if len(old) > 3 else ''}). A build made or changed now has the stages of tools/build_stages.py: "
                + ", ".join(s.name for s in build_stages.stages()), "the file")
    campaign = [t for t in (s.get("title") or "" for s in ET.parse(path).getroot().iter("Spec"))
                if (level_in(t) or 999) <= MAPS_LEVEL]
    if len(campaign) > 1:
        for step in levelling_tree.check(levelling_tree.stages(path, sorted(campaign, key=level_in)), 0.5):
            if "violation" in step["verdict"] and wanted(step["to"]):
                out.add("refund", "fail", step["to"], f"gives back {step['refunded']} passives of '{step['from']}': "
                        + ", ".join(step["refunded_nodes"][:6]), "the file's trees (tools/levelling_tree.py)")


# --- the tree ------------------------------------------------------------------
def tree_checks(pob: Pob, name: str, info: dict, view: dict, out: Findings, tree: dict[int, dict], claimed: set[int],
                later: list[set[int]] = ()) -> None:
    """later: the trees of the stages after this one, in order."""
    said = "PoB result: the passive taken away, everything PoB works out compared"
    campaign = stage(name, info["context"]["level"]) == "campaign"
    level, points = info["context"]["level"], view["points"]
    # A weapon set point is spent in every set at once, so only the fuller set costs passive points.
    sets = [points["set1"], points["set2"], points["set3"]]
    used = points["used"] - sum(sets) + max(sets)
    most = build_stages.points(level) + points["extra"]
    if used > most:
        out.add("points", "fail", name, f"spends {used:.0f} passive points; level {level} has {most:.0f} with every quest point", "PoB result")
    elif used < most:
        out.add("points", "warn", name, f"leaves {most - used:.0f} of the {most:.0f} passive points of level {level} unspent (every quest point counted)", "PoB result", "unspent")
    if points["ascendancy"] > ASCENDANCY_POINTS:
        out.add("points", "fail", name, f"spends {points['ascendancy']} ascendancy points, the most is {ASCENDANCY_POINTS}", "PoB result", "ascendancy")
    elif points["ascendancy"] < ASCENDANCY_POINTS and level >= ALL_ASCENDED:
        out.add("points", "warn", name, f"spends {points['ascendancy']} of {ASCENDANCY_POINTS} ascendancy points. Late in a league a character is helped through its trials and has all of them from about level {ALL_ASCENDED}", "PoB result", "ascendancy")

    if level >= make_build.CAMPAIGN_DONE:
        have = {n["id"] for n in view["nodes"]}
        left = [n["name"] for i, n in tree.items() if isinstance(n, dict) and n.get("isQuestReward") and n.get("stats") and not n["name"].endswith("'s Boon") and i not in have]
        if left:
            out.add("rewards", "warn", name, f"leaves out {len(left)} campaign rewards every character has by now, so PoB shows too little life, Spirit or resistance: {', '.join(sorted(left))}",
                    "tree data", "campaign")
    if level >= build_stages.LATE:
        left = [f"{n['name']} ({', '.join(n['stats'].values())})" for i, n in tree.items() if isinstance(n, dict) and n.get("isQuestReward") and n.get("stats") and n["name"].endswith("'s Boon") and i not in have]
        if left:
            out.add("rewards", "info", name, f"leaves out {', '.join(sorted(left))}: Logbook bosses drop them, they cost no passive point, and one character can very likely use all three. \"Boons\" in a plan's passives adds them; the reply then has to name them",
                    "mechanics/spirit-reservation", "boons")

    for pair, passive in hands(view):
        if not passive:
            out.add("hands", "fail", name, f"can't hold {pair}: that needs a passive such as Giant's Blood or Arcane Archery, and the tree has none", "game text", pair)

    nodes = {n["id"]: n for n in view["nodes"] if not n.get("granted")}
    shut = tree_path.locked(tree, claimed | set(nodes)) & (claimed | set(nodes))
    if shut:
        out.add("locked", "fail", name, f"{len(shut)} passives need another passive or ascendancy first: "
                + ", ".join(sorted(f"{tree[i]['name']} ({tree[i]['unlockConstraint'].get('ascendancy') or 'locked'})" for i in shut)[:6]), "tree data")
    graph = tree_path.main_graph(tree, nodes)
    start = next((i for i, n in tree.items() if isinstance(n, dict)
                  and info["context"]["class"] in tree_path._vals(n.get("classesStart"))), None)
    # Quest rewards cost no point and hang on nothing; so do passives with no neighbours, which items grant.
    free = {i for i in nodes if tree.get(i, {}).get("isFreeAllocate") or not graph.get(i)}
    alloc = {i for i in nodes if i in graph} - free
    if start is None:
        out.add("disconnected", "warn", name, f"no start on the tree for class {info['context']['class']}", "tree data")
        return
    lost = claimed - set(nodes)
    if lost:
        out.add("disconnected", "fail", name, f"PoB drops {len(lost)} passives the file claims, because nothing joins them to the tree: "
                + ", ".join(sorted(str(tree.get(i, {}).get("name", i)) for i in lost)[:6]), "PoB result against the file")
    loose = alloc - tree_path.walk(graph, {start}, alloc) - {start}
    if loose:
        # Some jewels let passives in their radius be taken without a path to them.
        jewels = [i for i in view["items"] if i.get("node") and re.search(r"without being connected", " ".join(i["lines"]), re.I)]
        out.add("disconnected", "warn" if jewels else "fail", name,
                f"{len(loose)} passives don't join the tree: " + ", ".join(sorted(nodes[i]["name"] for i in loose)[:6])
                + (f" (may be allowed by {jewels[0]['name']})" if jewels else ""), "tree data (tools/tree_path.py)")

    # Two weapon sets each have a way of their own, so each may have a cluster begun.
    astray, begun = tree_path.on_the_way(tree, graph, start, alloc, later, 1 + bool(max(sets)))
    on = small_passives.OnBuild(pob, tree, info["context"]["class"], set(nodes)) if astray else None
    alone = on.judge(astray) if on else None
    beside = f"the best whole cluster in reach {alone.bar:.1f} ({on.big(alone.cluster)})" if alone and alone.cluster else "no whole cluster is in reach"
    for i in sorted(astray & alone.pay if alone else ()):
        out.add("small-worth", "info", name, f"{nodes[i]['name']} ({i}) leads to no cluster taken here and is worth it: {alone.each[i]:.1f} a point, {beside}", "PoB result (tools/small_passives.py)", str(i))
    for piece in sorted(tree_path.pieces(graph, astray - alone.pay if alone else set()), key=sorted):
        out.add("loose-small", "fail", name, f"{len(piece)} small passive{'s' * (len(piece) > 1)} that lead{'s' * (len(piece) == 1)} to no notable, keystone or jewel socket taken here"
                + (", nor to one a later stage takes" if later else "") + ": " + ", ".join(f"{nodes[i]['name']} ({i})" for i in sorted(piece))
                + f". They give {max(alone.each[i] for i in piece):.1f} a point at most, and {beside}: take that or give them back", "tree data and PoB result (tools/small_passives.py)", "-".join(map(str, sorted(piece))))
    for piece, end in begun:
        out.add("cluster-begun", "info", name, f"{len(piece)} small passives on the way to {tree_path.view(tree[end]).get('name', '?')} ({end}), which a later stage takes", "tree data (tools/tree_path.py)", str(end))

    undecided = set()
    for i, n in sorted(nodes.items()):
        options = list(tree.get(i, {}).get("options", {}).values()) if tree.get(i, {}).get("isMultipleChoiceVariant") else []
        if {o["name"] for o in options} & set(n["stats"] or []):  # PoB lists the choices by name until one is picked
            undecided.add(i)
            alike = len({o["name"] for o in options}) < len(options)
            out.add("no-choice", "fail", name, f"{tree[i]['name']} is taken with no choice picked: the game gives nothing for it, and PoB can count every choice at once: pick "
                    + " or ".join("; ".join(o["stats"].values() if isinstance(o["stats"], dict) else o["stats"]) if alike else o["name"]
                                  for o in options), "tree data", str(i))
    flasks = tree_path.flask_only({i: tree[i] for i in nodes if i in tree}, everything(view))
    for i, line in sorted(flasks.items()):
        if beyond := only_way(info["context"]["class"], info["context"].get("ascendancy"), set(nodes), i):   # an ascendancy has one way to each notable
            out.add("flask-passive", "info", name, f"{nodes[i]['name']} ({line}) only pays when a flask is pressed, but it is the only way to {beyond}", "tree data", str(i))
            continue
        out.add("flask-passive", "fail", name, f"{nodes[i]['name']} ({line}) only pays when a flask is pressed, and none is: take it out. If it leads to a "
                "jewel socket, that socket has to be worth its whole path", "game text", str(i))
    idle, found = pob.inert(), {}
    text = supplies(view)
    for n in idle["nodes"]:
        lines = "; ".join(n["stats"] or [])
        where = f", weapon set {n['weapon_set']}" if n.get("weapon_set") else ""
        waits = sorted({w.split(":", 1)[1] for w in n["needs"] or [] if not re.search(r":(Using|WeaponSet)", w)})
        word = QUIET.search(lines)
        level_, why = "fail", "changes nothing in this build"
        if n["id"] in undecided or n["id"] in flasks:
            continue
        if n["id"] in free:
            level_, why = "info", "a quest reward PoB shows no change for"
        elif other_weapon(n["stats"] or [], view):
            why = "asks for a weapon this build doesn't hold"
        elif n["unread"]:
            level_, why = "warn", "PoB can't read all of it, so its worth is unknown"
        elif word and re.search(rf"\b{re.escape(word[1])}", text, re.I):
            level_, why = "warn", f"PoB shows no change, but the build does use {word[1].lower()}, so judge it by hand"
        elif waits:
            why = f"only counts with {', '.join(waits)}, which this build doesn't have in PoB"
        found[n["id"]] = [level_, f"{n['name']} ({lines}){where}: {why}"]

    if not campaign and not later:
        on = on or small_passives.OnBuild(pob, tree, info["context"]["class"], set(nodes))
        weak, better = on.weakest()
        mine = main_set(pob, nodes)
        apart = [(branch, end) for _, branch, end in weak if {nodes[i].get("weapon_set") or mine for i in branch} - {mine}]
        weak = [x for x in weak if (x[1], x[2]) not in apart]      # the other set's passives are off while the main skill hits, and their points buy nothing it uses
        slack, blind = [f"weapon set {3 - mine}: {x}" for x in other_set(pob, view, info["context"]["main_skill"], nodes, apart, 3 - mine)], {n["id"] for n in idle["nodes"] if n["unread"]}
        for (gain, branch, end), (bar, cluster) in zip(weak, better):       # the worst branch beside the best cluster, the second beside the second: every point is spent once
            if gain * small_passives.CLEARLY >= bar or bar < small_passives.LEAST:
                break
            m = pob.eval(remove=sorted(branch))
            moved = [k for k in SERVES if abs(m[k] - info["base"][k]) > 0.01 * max(abs(info["base"][k]), 1)]
            what = "a jewel socket" if tree_path.kind(tree[end]) == "jewel socket" else nodes[end]["name"]
            said_ = f"the {len(branch)} points that lead to {what} ({end}) and nothing else give {gain:.2f} each, and {on.big(cluster)} in reach gives {bar:.2f}" + (f"; it also moves {', '.join(moved)}" if moved else "") + ("; PoB can't read all of it" if branch & blind else "")
            if moved or branch & blind or gain * POOR >= bar:
                slack.append(said_)
            else:
                out.add("poor-branch", "fail", name, f"{said_}: take that instead, or say what this is for", "PoB result (tools/small_passives.py)", str(end))
        if slack:
            out.add("slack-branches", "warn", name, f"{'; '.join(slack)}. Search the tree again (tree_weights.py optimise), or say what they are for", "PoB result (tools/small_passives.py)")

    if campaign and later and level >= ALL_ASCENDED:
        on = on or small_passives.OnBuild(pob, tree, info["context"]["class"], set(nodes))
        review_checks.late_payoff(on, set().union(*later), name, out)

    # Travel: attribute passives, and idle ones that only carry the path. Weapon set passives are kept as they are.
    dead = {n["id"] for n in idle["nodes"] if n["type"] in ("Normal", "Notable")}
    travel = {i for i in alloc if (nodes[i].get("attribute") or i in dead) and not nodes[i].get("weapon_set")}
    barred = {i for i, n in tree.items() if isinstance(n, dict) and (n.get("classesStart") or n.get("isKeystone"))}
    barred |= set(tree_path.flask_only({i: n for i, n in tree.items() if isinstance(n, dict) and i not in alloc}, everything(view)))   # or the shorter road fails as flask-passive
    base = info["base"]
    travel &= tree_path.walk(graph, {start}, alloc | {start})
    route = tree_path.shortest_route(graph, start, alloc, travel, barred)
    drop, take = travel - route, route - travel
    for i, (level_, what) in found.items():
        if level_ == "fail" and i in dead & route:  # as good as an attribute passive there
            level_, what = "info", what + ", but it carries the path to others and no route is shorter"
        out.add("idle-passive", level_, name, what, said, str(i))
    if drop:
        after = pob.eval(add=sorted(take), remove=sorted(drop))
        short = [a for a in ("str", "dex", "int") if after[a] < after["req_" + a] and base[a] >= base["req_" + a]]
        what = (f"{len(travel)} travel passives where {len(route)} reach everything else in the tree. Drop "
                + ", ".join(f"{nodes[i]['name']} ({i})" for i in sorted(drop)))
        if take:
            what += "; take " + ", ".join(f"{tree_path.view(tree[i]).get('name', '?')} ({i})" for i in sorted(take))
        if base["dps"] and base["ehp"]:
            what += f"; before spending the points saved, DPS is {after['dps'] / base['dps'] - 1:+.1%} and effective life {after['ehp'] / base['ehp'] - 1:+.1%}"
        level_ = "fail"
        if short:
            level_, what = "warn", what + f"; but gear or gems then lack {', '.join(a.capitalize() for a in short)}"
        elif campaign:
            level_, what = "warn", what + "; a later stage may need them"
        price, states = review_checks.detour_price(on or small_passives.OnBuild(pob, tree, info["context"]["class"], set(nodes)), len(drop) - len(take))
        out.add("detour", level_, name, f"{what}. {price[0].upper()}{price[1:]}", "tree data and PoB result", states=states)


# --- one loadout, live -----------------------------------------------------------
# Pairs of hands the game only allows with a passive: (main hand, other hand, the passive's words).
HANDS = [(re.compile(r"^Two Hand (Sword|Axe|Mace)$"), re.compile(r"."), re.compile(r"wield two-handed axes, maces and swords in one hand", re.I)),
         (re.compile(r"^Staff$"), re.compile(r"^Focus$"), re.compile(r"equip a focus while wielding a staff", re.I)),
         (re.compile(r"^Bow$"), re.compile(r"^Wand$"), re.compile(r"equip a wand while wielding a bow", re.I)),
         (re.compile(r"^Talisman$"), re.compile(r"^Sceptre$"), re.compile(r"equip a non-unique sceptre while wielding a talisman", re.I))]
# The same keystone standing on a worn item, as on Treefingers (unique/treefingers). It is no passive of the tree, so its id is 0.
LASTS = {"Minion", "Persistent", "Totem", "Herald", "Banner", "Trigger", "Remnant", "Hazard"}   # goes on dealing damage while the other weapon set is out
GEAR_KEYSTONE = {"id": 0, "name": "Giant's Blood", "stats": []}


def hands(view: dict) -> list[tuple[str, dict | None]]:
    """What a loadout holds that needs a passive to be held, and what it has for it: the passive, or the keystone on a worn item (None when it has none)."""
    worn, out = {i["slot"]: i for i in view["items"]}, []
    on_gear = any(COLOUR.sub("", line).strip() == GEAR_KEYSTONE["name"] for i in view["items"] for line in i.get("lines") or [])
    for end in ("", " Swap"):
        main, other = worn.get("Weapon 1" + end), worn.get("Weapon 2" + end)
        if main and other:
            for one, two, words in HANDS:
                if one.search(main["type"]) and two.search(other["type"]):
                    has = next((n for n in view["nodes"] if any(words.search(s) for s in n["stats"] or [])), None)
                    out.append((f"{main['name']} with {other['name']}", has or (GEAR_KEYSTONE if one is HANDS[0][0] and on_gear else None)))
    return out


def supplies(view: dict) -> str:
    """All the text of a loadout's gear and gems, for telling whether it uses a mechanic at all."""
    parts = [line for i in view["items"] for line in i["lines"]]
    for g in view["groups"]:
        if g["enabled"]:
            parts += [f"{x['name']}. {x.get('description') or ''}" for x in g["gems"] if x.get("enabled")]
    return COLOUR.sub("", "\n".join(parts))


def everything(view: dict) -> str:
    """The text of a loadout's gear, gems and passives."""
    return supplies(view) + "\n" + "\n".join(s for n in view["nodes"] for s in n["stats"] or [])


def not_to_be_had(view: dict) -> list[dict]:
    """Gems above the level a player can bring them to (their highest, and one more by corruption), and items in a third weapon set nothing gives."""
    out = []
    for g in {g["name"]: g for group in view["groups"] if group["enabled"] and not group.get("source") for g in group["gems"] if g["enabled"]}.values():
        most = g.get("max_level")
        sure = bool(most) and g["level"] > most + 1
        if sure or most and g["level"] > most and not g.get("corrupted"):
            out.append({"gem": True, "level": "fail" if sure else "warn", "about": g["name"], "what": f"{g['name']} is at gem level {g['level']}, its highest is {most}"
                        + (" and corruption adds one at most" if sure else ": only a corrupted one has more, so mark it as corrupted and price it so")})
    third = [i["name"] for i in view["items"] if i["slot"].endswith("Set 3")]
    if third and "gain an additional weapon set" not in everything(view).lower():
        out.append({"level": "fail", "about": "third weapon set", "what": f"{', '.join(third)} in a third weapon set, which only \"Gain an additional Weapon Set\" gives and this loadout doesn't have"})
    return out


def runs_alone(flask: dict, text: str) -> bool:
    """Whether a flask works without being pressed: Lavianga's Spirits, or a plain life flask with Reverie."""
    own = COLOUR.sub("", "\n".join(flask["lines"])).lower()
    return tree_path.CONSTANT in own or "Life Flask" in (flask["base"] or "") and flask["rarity"] != "UNIQUE" and tree_path.REVERIE in text.lower()


def flask_settings(view: dict, name: str, out: Findings) -> None:
    text = everything(view)
    for i in view["items"]:
        if i["slot"].startswith("Flask") and i.get("active") and not runs_alone(i, text):
            out.add("flask-pressed", "fail", name, f"{i['name']} is set as running in PoB, so these numbers count a pressed flask: untick it", "PoB setting", i["slot"])


def source_of(view: dict, want: re.Pattern) -> str | None:
    for g in view["groups"]:
        for x in g["gems"] if g["enabled"] else ():
            if x.get("enabled") and want.search(f"{x['name']}. {x.get('description') or ''}"):
                return x["name"]
    for i in view["items"]:
        if want.search(COLOUR.sub("", "\n".join(i["lines"]))):
            return i["name"]
    for n in view["nodes"]:
        if want.search(f"{n['name']}. " + ". ".join(n["stats"] or [])):
            return n["name"]
    return None


def lost(base: dict, m: dict) -> dict:
    """What changes when a typed line or a setting is taken away: shares of DPS and effective life, and mana a second.
    Mana is what comes in less what the main skill costs, so a line that makes skills free shows up."""
    def mana(x: dict) -> float:
        return x["mana_regen"] + x["mana_leech"] - (x["mana_cost_ps"] or 0)
    got = {"dps": m["dps"] / base["dps"] - 1 if base["dps"] else 0.0, "ehp": m["ehp"] / base["ehp"] - 1 if base["ehp"] else 0.0, "mana": mana(m) - mana(base)}
    return {k: round(v, 4) for k, v in got.items() if abs(v) > (1 if k == "mana" else FELT / 2)}


CHANNEL_GAIN = re.compile(r"(\d+(?:\.\d+)?)% more Damage per second spent Channelling, up to (\d+)%", re.I)


MET = {"shock": "conditionEnemyShocked", "chill": "conditionEnemyChilled", "ignite": "conditionEnemyIgnited", "bleed": "conditionEnemyBleeding", "poison": "conditionEnemyPoisoned"}
AFFINITY, GAINED, LOST = 100, 13, 3      # the most Trinity holds of one element, and what a hit gives its highest element and takes from the others [keyword/affinity, gem/trinity]


HAIR = 10      # as much more than what is held as a file may say: other rolls move it
FADES_AFTER, FADES = 8.0, 10        # an element not gained for this many seconds loses so much a second [keyword/affinity]
CONFLUX = re.compile(r"([\d.]+)% more damage with the affected Element", re.I), re.compile(r"([\d.]+) second duration between Element randomisations", re.I)


def affinity(parts: list[dict], conflux: tuple[float, float] | None = None, seconds: float = 300.0) -> int:
    """The Affinity (Resonance in PoB) the counted skills hold on average, played out with even rolls: each element at 100 at most, 300 when nothing
    counted hits with one. conflux: (more damage in percent, seconds) of an Elemental Conflux that PoB spreads over the three elements; in the game one of them has it all, at random, and then is the highest more often."""
    hits = [(p["hits_ps"], p["rolls"]) for p in parts if p["counted"] and not p["minion"] and p["hits_ps"] > 0 and any(hi > 0 for _, hi in (p.get("rolls") or {}).values())]
    if not hits:
        return 3 * AFFINITY
    rate, rng = sum(r for r, _ in hits), random.Random(1)
    count = min(30_000, max(300, int(rate * seconds)))
    have, gained, spread = dict.fromkeys(("fire", "cold", "lightning"), 0.0), dict.fromkeys(("fire", "cold", "lightning"), -math.inf), 0.0
    picks, lucky, until, began = rng.choices([r for _, r in hits], [r for r, _ in hits], k=count), "", 0.0, count // 10
    for i, rolls in enumerate(picks):
        now = i / rate
        if conflux and now >= until:
            lucky, until = rng.choice(tuple(have)), until + conflux[1]
        top = max(rolls, key=lambda k: rng.uniform(*rolls[k]) * (1 + conflux[0] / 100 if conflux and k == lucky else 1))
        for k in have:
            have[k] = min(AFFINITY, have[k] + GAINED) if k == top else max(0.0, have[k] - LOST - (FADES / rate if now - gained[k] > FADES_AFTER else 0.0))
        gained[top] = now
        spread += sum(have.values()) if i >= began else 0.0
    return round(spread / (count - began))


def confluxed(groups: list[dict], settings: list[dict]) -> tuple[float, float] | None:
    """(more damage in percent, seconds an element keeps it) of the build's Elemental Conflux while PoB counts its average. groups: Pob.gem_text()'s."""
    if any(s["var"] == "elementalConfluxElement" and s["value"] not in (1, "Average") for s in settings):
        return None
    lines = [x for g in groups if g.get("enabled", True) for gem in g["gems"] if gem["name"] == "Elemental Conflux" for x in gem["lines"]]
    more, every = ([float(m[1]) for x in lines if (m := p.search(x))] for p in CONFLUX)
    return (sum(more), min(every)) if more and every else None


def supplied_settings(view: dict, groups: list[dict], ailing: dict | None = None, resonance: int = 3 * AFFINITY) -> dict[str, tuple[float, str]]:
    """Settings PoB leaves off that this build brings about by itself: {setting: (value, why)}. groups: Pob.gem_text()'s. resonance: affinity()'s.

    Minions out need none: PoB counts the most there can be, and `uncounted` says what it can't read."""
    out: dict[str, tuple[float, str]] = {}
    held = {s for g in view["groups"] if g["full_dps"] for s in in_use(g)[0] if "Channelling" in tags(s)}
    for g in groups:
        mine = [x["name"] for x in g["gems"] if x["name"] in held]
        for x in g["gems"] if mine else ():
            for m in filter(None, map(CHANNEL_GAIN.search, x["lines"])):
                seconds = math.ceil(float(m[2]) / float(m[1]))
                if seconds > out.get("multiplierChannelling", (0, ""))[0]:
                    out["multiplierChannelling"] = seconds, f"{mine[0]} is held down, and {x['name']} is full after {seconds} s of it"
    active = [(g, s) for g in view["groups"] if g["enabled"] for s in in_use(g)[0]]
    if any(s == "Trinity" for _, s in active):
        out["configResonanceCount"] = resonance, f"Trinity is on and counts for nothing without its Resonance (these hits hold {resonance} on average, played out: the highest element of each hit gains, the others lose)"
    if shot := next((s for g, s in active if g["full_dps"] and "Ammunition" in tags(s)), None):
        out["conditionReloadedRecently"] = True, f"{shot} reloads after every clip, so it is true when a clip is empty within 4 s"
    for kind, var in MET.items():
        e = (ailing or {"enemy": {}})["enemy"].get(kind)
        if e and e["by"] and e["share"] >= AILMENT_HALF:
            out[var] = True, f"{e['by'][0]} keeps {ailments.SAID[kind]} up {e['share']:.0%} of the fight"
    return out


def not_inflicted(groups: list[dict], view: dict, kind: str, source: str) -> str | None:
    """The support that stops every skill that deals the damage from putting this ailment on (Elemental Focus), when one of their gems was to do it (source)."""
    if source not in {x["name"] for g in view["groups"] if g["full_dps"] for x in g["gems"]} or kind not in ("shock", "chill", "freeze", "ignite", "electrocute"):
        return None
    stops = {}
    for at, g in zip((n for n, g in enumerate(view["groups"], 1) if g["enabled"]), groups):
        if view["groups"][at - 1]["full_dps"]:
            stops[at] = next((x["name"] for x in g["gems"] if any(re.search(r"cannot inflict Elemental Ailments", y, re.I) for y in x["lines"])), None)
    return next(iter(stops.values())) if stops and all(stops.values()) else None


def uncounted_lines(pob: Pob) -> list[tuple[str, str, str]]:
    """(where, the line PoB can't read, the same line for the undead minions this build has out)."""
    out, undead = [], None
    for u in pob.unread():
        if m := re.match(r"(.*?)(\d+(?:\.\d+)?)(.*) per Undead Minion$", u["line"], re.I):
            undead = undead if undead is not None else sum(x["count"] for x in pob.counts()["minions"] if x["undead"])
            out.append((u["where"], u["line"], f"{m[1]}{float(m[2]) * undead:g}{m[3]}" if undead else ""))
    return out


def uncounted_checks(pob: Pob, name: str, base: dict, custom: list[str], out: Findings) -> None:
    for where, line, typed in uncounted_lines(pob):
        if not typed:
            out.add("uncounted", "info", name, f"{where}: \"{line}\" gives nothing, the build has no undead minions in PoB", "PoB result", line)
        elif typed not in custom:
            m = pob.with_settings({"customMods": typed})
            worth = ", ".join(f"{word} {m[k] / base[k] - 1:+.1%}" for k, word in (("dps", "DPS"), ("ehp", "effective life")) if base[k])
            out.add("uncounted", "warn", name, f"{where}: PoB can't read \"{line}\". With the undead minions counted here it is \"{typed}\": typed in, {worth}", "PoB result (counts) and the item's text", line)


def granted_lines(rows: list[dict]) -> list[dict]:
    """What the buffs say that supports only name ("Supported Skills gain Medved's Felling"): the game's own keyword entry, a row a line."""
    out = []
    for r in rows:
        if r.get("gem") and (m := re.search(r"\bSupported Skills gain (" + re.escape(r["from"]) + r")\b", r["line"], re.I)):
            said = db.game().execute("select text from keyword where term = ? collate nocase", (m[1],)).fetchone()
            out += [{**r, "line": x.strip()} for x in (said[0] if said else "").split("\n")[1:] if x.strip()]
    return out


def rage_spent(rows: list[dict], skill: str) -> float:
    """Rage one use of this skill takes away again on average (Rageforged: "spend 10 Rage if possible", now and then without spending)."""
    mine = [r for r in rows if r.get("gem") and r.get("skill") == skill]
    total = 0.0
    for r in mine:
        if m := re.search(r"\bspend (\d+(?:\.\d+)?) Rage\b", r["line"], re.I):
            free = sum(float(x[1]) for o in mine if o["from"] == r["from"] and (x := re.search(r"(\d+)% chance to gain the benefits of this Support without spending", o["line"], re.I)))
            total += float(m[1]) * (1 - min(free, 100) / 100)
    return total


def rage_gains(rows: list[dict], skill: str, most: float = 0.0) -> tuple[float, list[str], list[str]]:
    """(Rage one counted hit of this skill gives, its sources, sources left out because they wait for something). rows: charge_budget.lines_of()'s; most: maximum Rage."""
    total, by, waits = 0.0, [], []
    for r in rows:
        if (share := re.fullmatch(r"(\d+(?:\.\d+)?)% of maximum Rage on (?:Melee )?Hit", r["line"], re.I)) and r.get("skill", skill) == skill:
            total, by = total + most * float(share[1]) / 100, [*by, r["from"]]
            continue
        m = re.search(r"\b(?:Gain|Grants?|Supported Skills grant) (\d+(?:\.\d+)?) Rage on (?:Melee )?(?:\w+ )?Hit(.*)", r["line"], re.I)
        if not m or r.get("gem") and r.get("skill") != skill or re.search(r"\bcompanions?\b|\ballies\b|\bminions?\b", r["line"], re.I):
            continue
        if m[2].strip(" .") or r["line"].startswith("Bonded"):
            waits.append(f"{r['from']}: {r['line']}")
        else:
            total, by = total + float(m[1]), [*by, r["from"]]
    return total, by, waits


def rage_climb(pob: Pob, info: dict, plan: dict | None = None, preset: str = "giga-juice") -> dict | None:
    """How long the build takes to fill the Rage PoB counts from the first moment, and its average DPS over the boss fight while it climbs (tools/fights.py).

    One hit every 0.5 s can give Rage [keyword/rage]. None when no Rage is set. "seconds" is None when nothing the main skill does gives any."""
    counts, main = pob.counts(), info["context"]["main_skill"]
    full = counts["rage"]
    if full <= 0:
        return None
    rows = charge_budget.lines_of(pob)[0]
    each, by, waits = rage_gains([*rows, *granted_lines(rows)], main, counts["rage_max"])
    spent = rage_spent(rows, main)
    hits = max((r["hits_ps"] for r in pob.parts([main])), default=0.0)
    found = {"rage": full, "most": counts["rage_max"], "a_hit": each, "by": by, "waits": waits, "a_second": counts["rage_ps"], "spent": spent, "seconds": None}
    wait = fight_rows.setting("rage_again")
    every = math.ceil(wait * hits - 1e-9) / hits if hits > 0 else 0.0     # the first hit after the 0.5 s are over
    rate = (each / every if every else 0.0) + counts["rage_ps"] - spent * min(hits, 1 / every if every else hits)
    if rate <= 0:
        return found
    found |= {"every_s": every, "seconds": max(0.0, full - (each if every else 0.0)) / rate}
    if (plan or {}).get("ramp"):
        return found        # somebody saved how this build climbs, and every simulation has it in already
    boss = juice_boss.build_boss(juice_boss.PRESETS[preset], "expected")
    t = juice_boss.live_ttk(pob, info, boss)
    if not t:
        return found
    climb = {"ramp": "multiplierRage", "ramp_from": 0, "ramp_to": full, "ramp_seconds": max(0.1, found["seconds"])}
    try:
        parts = pob.parts(every=bool((plan or {}).get("counts")))
        told = fights.add_echoes(pob, info, fights.facts(pob, info, plan), parts)
        ways = {"full": told, "climbing": {**told, "plan": {**told["plan"], **climb}, "ramp_share": fights.ramp_share(pob, info["base"]["dps"], climb)}}
        got = {k: fights.simulate(parts, x, info["base"], life=t["ttk_exact_s"] * info["base"]["dps"], n=int(fight_rows.setting("fights_in_check")), cases=("likely",),
                                  recovery=1 - boss.get("life_recovery_less_pct", 0) / 100)["cases"]["likely"] for k, x in ways.items()}
    except ValueError:      # nothing to play: no such cycle
        return found
    return {**found, "dps_full": got["full"]["dps"], "dps": got["climbing"]["dps"], "fight_s": got["climbing"]["time_s"]}


def rage_checks(pob: Pob, name: str, info: dict, plan: dict, preset: str, out: Findings) -> float | None:
    """What the climb to full Rage costs, as a share of the damage; None when it isn't known."""
    r = rage_climb(pob, info, plan, preset)
    if not r:
        return None
    left = f". Not counted: {'; '.join(r['waits'][:3])}" if r["waits"] else ""
    if r["seconds"] is None:
        out.add("rage", "warn", name, f"{r['rage']:.0f} Rage is set from the first second, and nothing here says how the main skill's hits give it, so the time to fill it isn't known{left}", "PoB result and keyword/rage")
        return None
    how = f"{r['a_hit']:g} Rage a hit ({', '.join(dict.fromkeys(r['by']))}), one hit every {r['every_s']:.2g} s counts" if r["a_hit"] and r["every_s"] else ""
    how += f", {r['spent']:g} spent again a use" if r.get("spent") else ""
    how += f"{' and ' if how else ''}{r['a_second']:.1f} a second by itself" if r["a_second"] else ""
    lost = 1 - r["dps"] / r["dps_full"] if r.get("dps_full") else 0.0
    out.add("rage", "warn" if lost > AILMENT_LEAN else "info", name, f"{r['rage']:.0f} Rage takes {r['seconds']:.0f} s to fill on a new boss: {how}"
            + (f". Over the {r['fight_s']:.0f} s fight that is {r['dps'] / 1e6:.2f}M DPS on average, {lost:.0%} less than with full Rage from the start" if r.get("dps_full") else "") + left, "tools/fights.py and keyword/rage")
    return lost if r.get("dps_full") else None


def uptimes_of(pob: Pob, info: dict, path: Path, loadout: str) -> dict:
    """tools/uptimes.py's table for the open loadout, with all that this file can work out for it."""
    plan, boss = mana_fight.plan_of(path, loadout), juice_boss.build_boss(juice_boss.PRESETS["full-juice-city"], "expected")
    t = juice_boss.live_ttk(pob, info, boss)
    ailing, out = ailments.measure(pob, info, boss if t else None, t and t["ttk_exact_s"], plain=False), Findings()
    charges = charge_checks(pob, loadout, info, plan["cycle"], out, ailing) if plan.get("cycle") else {}
    return uptimes.table(pob, info, ailing, charges, rage_checks(pob, loadout, info, plan, "full-juice-city", out), receipt.reasons(path), tags)


def hazard_checks(pob: Pob, name: str, view: dict, parts: list[dict], out: Findings) -> None:
    """A hazard that lies there by itself hits when something steps on it: attack speed doesn't make it hit more often, though PoB shows a hit for each attack."""
    held = {s["name"] for g in view["groups"] if g["enabled"] and any({"Hazard"} <= tags(x) and ({"Persistent"} <= tags(x) or {"Trigger"} <= tags(x)) for x in in_use(g)[0] + in_use(g)[1]) for s in g["gems"]}
    groups = {n for n, g in enumerate(view["groups"], 1) if {x["name"] for x in g["gems"]} & held and g["enabled"]}
    ask = {r["name"] for r in parts if r.get("counted") and r["group"] in groups and r["triggered"] and r["plain"] > 0}
    if not ask:
        return
    pob.watch(sorted(ask))
    try:
        now, quick = (pob.with_settings(x)["skills"] for x in ({}, {"customMods": "50% increased Attack Speed"}))
    finally:
        pob.watch()
    for skill in sorted(ask):
        if skill in now and skill in quick and quick[skill]["speed"] > 1.01 * now[skill]["speed"] > 0:
            n = next(r["count"] for r in parts if r["name"] == skill)
            out.add("hazard-rate", "warn", name, f"{skill} is a hazard no attack of yours sets off, but PoB gives it {now[skill]['speed']:.2f} hits a second from your attack speed"
                    + (f", {n:g} times over" if n != 1 else "") + ". Its real rate is how many are laid and stepped on: set the count so that count times that rate is this number, "
                    "and don't take attack speed for it", "PoB result with and without attack speed, keyword/hazards", skill)


def corrupted_checks(name: str, items: dict[str, str], out: Findings) -> None:
    """A corrupted item takes no more currency [crafting/corruption], so its anoint and catalyst quality had to be on it before."""
    for slot, raw in items.items():
        if "Rarity: RARE" in raw and re.search(r"^Corrupted$", raw, re.M):
            quality = affix_check.catalyst_of(raw)
            more = [*(f"the anoint {n}" for n in re.findall(r"\}Allocates (.+)$", raw, re.M)), *([f"{quality[1]}% quality of {quality[0]}"] if quality and quality[1] else [])]
            if more:
                out.add("corrupted-with-more", "warn", name, f"{slot} is corrupted and has {' and '.join(more)}. Neither can be added to a corrupted item, so a bought one must come with it: "
                        "search and price it so, or take one that isn't corrupted", "crafting/corruption", slot)


def liturgy_checks(name: str, view: dict, items: dict[str, str], out: Findings) -> None:
    """Moderate Liturgy gives +1 to Limit only with three worn items that have a curse modifier (skills/dark-consequences). PoB can't read that line, so it is typed in."""
    if not any("Moderate Liturgy" in raw for raw in items.values()) or not any(re.search(r"\+\d+ to limit", line, re.I) for line in view["custom"] or []):
        return
    with_curse = [slot for slot, raw in items.items() if "Jewel" not in slot and any(re.search(r"\bcurse", line, re.I) and not line.startswith("Grants Skill") for line in raw.splitlines()[2:])]
    if len(with_curse) < 3:
        out.add("liturgy", "warn", name, f"+1 to Limit is typed in, and Moderate Liturgy gives it only with three worn items that have a curse modifier: here {', '.join(with_curse) or 'none'}. "
                "Without it the damage is up to a quarter lower", "the file and skills/dark-consequences", "Moderate Liturgy")


def banner_checks(name: str, view: dict, settings: list[dict], out: Findings) -> None:
    """The game allows one placed banner (keyword/banner-skills); PoB applies every banner that is switched on."""
    placed = {o["var"] for o in settings} & {"bannerPlanted", "bannerValour"}
    banners = sorted({s for g in view["groups"] for s in in_use(g)[0] if gem_row(s).get("gem_type") == "Banner" and "Persistent" in tags(s)})
    if placed and len(banners) > 1:
        out.add("banners", "warn", name, f"{' and '.join(banners)} all count as placed, and the game has a limit of one placed banner: switch off all but the one that stands during the fight", "keyword/banner-skills (ledger PV-179823732847584172)")


def spectre_checks(name: str, view: dict, out: Findings) -> None:
    for s in sorted({x for g in view["groups"] for x in in_use(g)[0] if x.startswith("Spectre: ")}):
        if monsters.has_table() and monsters.attack_time(s.removeprefix("Spectre: "))["seconds"] is None:
            out.add("spectre-attack", "warn", name, f"{s} has no published attack time (the game's own table says 0), so PoB's damage a second for it means nothing: take another Spectre, "
                    "or measure one attack in game", "client table (tools/monsters.py)", s)


def condition_checks(pob: Pob, name: str, info: dict, view: dict, out: Findings, ailing: dict, use: dict) -> None:
    flask_settings(view, name, out)
    base, level = info["base"], info["context"]["level"]
    gems, ticked = pob.gem_text()["groups"], pob.settings()
    trinity = any(s == "Trinity" for g in view["groups"] for s in in_use(g)[0])
    does = supplied_settings(view, gems, ailing, affinity(pob.parts(), confluxed(gems, ticked)) if trinity else 0)
    for var, (value, why) in does.items():
        if not any(s["var"] == var for s in ticked):
            m = pob.with_settings({var: value})
            if all(abs(m[k] - base[k]) <= FELT * abs(base[k]) for k in ("dps", "ehp")):
                continue
            out.add("condition", "warn", name, f"{var} isn't set, though the build does it: {why}. Set to {value:g}, DPS is {m['dps'] / base['dps'] - 1 if base['dps'] else 0:+.0%}", "gem text and PoB result", f"unset {var}", set={var: value})
    for line in view["custom"] or []:
        m = pob.with_settings(without=[line])
        rests = lost(base, m)
        worth = [f"DPS is {m['dps'] / base['dps'] - 1:+.0%}"] if base["dps"] else []
        worth += [f"effective life {m['ehp'] / base['ehp'] - 1:+.0%}"] if base["ehp"] else []
        worth += [f"mana a second {rests['mana']:+,.0f}"] if "mana" in rests else []
        if m["spirit_unreserved"] < 0 <= base["spirit_unreserved"]:
            worth.append(f"it is {-m['spirit_unreserved']:.0f} Spirit short")
        out.add("custom-modifier", "fail", name, f"typed into PoB by hand, not from the build: {line}; without it {', '.join(worth)}", "the file and PoB result", line, rests)
    for s in ticked:
        var, label = s["var"], s["label"].rstrip(":?")
        if var == "resistancePenalty":
            if level >= MAPS_LEVEL:
                out.add("condition", "fail", name, f"resistance penalty set to {s['value']}%, maps have -60%", "PoB setting", var)
            continue
        if SETUP.match(var):
            continue
        m = pob.with_settings(defaults=[var])
        dps = m["dps"] / base["dps"] - 1 if base["dps"] else 0.0
        ehp = m["ehp"] / base["ehp"] - 1 if base["ehp"] else 0.0
        rests = lost(base, m)
        if max(abs(dps), abs(ehp)) <= FELT and "mana" not in rests:
            continue
        worth = f"without it DPS is {dps:+.0%}, effective life {ehp:+.0%}" + (f", mana a second {rests['mana']:+,.0f}" if "mana" in rests else "")
        said = f"'{label}' is set to {s['value']}"
        if var in UP_TO_YOU:
            out.add("condition", "info", name, f"{said}: true while you play that way; {worth}", "PoB setting", var)
            continue
        rule = next((r for r in SUPPLY if r[0].search(var)), None)
        found = source_of(view, rule[1]) if rule else None
        if rule and "channel" in rule[0].pattern:    # a support for Channelling skills names them too: only a skill that is one will do
            found = next((x for g in view["groups"] for x in in_use(g)[0] if "Channelling" in tags(x)), None)
        if kind := ailments.setting_kind(var):
            level, why = ailment_setting(var, s["value"], kind, ailing, dps)
            if level != "fail" and not ailing["enemy"][kind]["by"] and (stop := not_inflicted(gems, view, kind, ailing["enemy"][kind]["text"])):
                out.add("condition", "warn", name, f"{said}, but {stop} on every skill that deals the damage says its hits can't put that on an enemy, {ailing['enemy'][kind]['text']}'s included; {worth}",
                        "gem text and tools/ailments.py", var, rests, unsupplied=True)
                continue
            out.add("condition", level, name, f"{said}{why}; {worth}", "PoB result and tools/ailments.py", var, rests)
            continue
        if found and var == "conditionEnemyArmourBroken" and (why := cannot_break(view, use, rule[1])):
            out.add("condition", "warn", name, f"{said}, {why}; {worth}", "PoB skill data", var, rests)
            continue
        if rule and not found:
            out.add("condition", "fail", name, f"{said}, but the build has no {rule[2].removeprefix('a ')}; {worth}", "PoB setting", var, rests)
        elif var == "configResonanceCount" and trinity and float(s["value"]) > does[var][0] + HAIR and abs((m := pob.with_settings({var: does[var][0]}))["dps"] - base["dps"]) > FELT * base["dps"]:
            out.add("condition", "fail", name, f"{said}, and {does[var][1]}; set to {does[var][0]}, DPS is {m['dps'] / base['dps'] - 1 if base['dps'] else 0:+.0%}", "gem text and PoB result", var, rests, set={var: does[var][0]})
        elif not rule and var in does:
            out.add("condition", "warn", name, f"{said}, and {does[var][1]}; {worth}", "gem text and PoB setting", var, rests)
        elif not rule:
            out.add("condition", "fail", name, f"{said} by hand, and nothing here shows that the build does this: give its source as the reason; {worth}", "PoB setting", var, rests)
        else:
            lean = dps < -BIG
            out.add("condition", "warn" if lean else "info", name,
                    f"{said}, from {found}; {worth}" + ("; PoB counts it all the time, the fight may not" if lean else ""), "PoB setting", var, rests)


def conditions(path: Path, loadout: str) -> list[dict]:
    """The findings on PoB settings alone, as check() has them, in seconds: for a search that asks after every step."""
    out = Findings()
    with Pob() as pob:
        pob.load(path)
        info = pob.loadout(loadout)
        level = info["context"]["level"]
        boss = build_stages.boss(loadout, level)
        t = juice_boss.live_ttk(pob, info, boss, EASY_S, SLOW_S) if stage(loadout, level) != "campaign" else None
        ailing = ailments.measure(pob, info, boss if t else None, t and t["ttk_exact_s"], pob.costs(), plain=False)
        condition_checks(pob, loadout, info, pob.view(), out, ailing, pob.skill_use())
    return out


def cannot_break(view: dict, use: dict, words: re.Pattern) -> str | None:
    """Why the enemy's Armour isn't broken though the build has text about it: the main skill's hits can't, and no other skill does."""
    main = next((s for s in use["skills"] if s["main"]), None)
    if not main or not main["no_break"]:
        return None
    other = next((x["name"] for n, g in enumerate(view["groups"], 1) if g["enabled"] and n != main["group"] and g.get("source") not in NO_BUTTON
                  for x in g["gems"] if x.get("enabled") and words.search(f"{x['name']}. {x.get('description') or ''}")), None)
    return None if other else f"but {main['name']} can't break Armour (cannot_break_armour), and no other skill here does it"


def ailment_setting(var: str, value, kind: str, ailing: dict, dps: float) -> tuple[str, str]:
    """How bad a ticked "the enemy is Shocked" is, and why. dps: the share of damage that goes away without it (minus 0.2 for 20%).

    PoB counts it all the time. Here it counts for the share of the boss fight in which the build's own hits really keep it up."""
    e, word, on = ailing["enemy"][kind], ailments.SAID[kind], "the juiced boss" if ailing["boss"] else "a boss of its level"
    typed = e.get("magnitude") if var.endswith("Effect") else None
    if typed is not None and e["by"] and float(value) > typed + 1:
        return "fail", f", but the {word} its hits put on {on} is {typed:.0f}% strong"
    if e["by"] and e["share"] >= AILMENT_LEAST:
        lost = -dps * (1 - e["share"])
        level = "info" if lost <= AILMENT_LEAN else "warn" if e["share"] >= AILMENT_HALF else "fail"
        return level, f", and on {on} {e['by'][0]} keeps {word} up {e['share']:.0%} of the fight" + (f": really {lost:.0%} less DPS than PoB says" if lost > FELT else "")
    if e["text"]:
        return ("warn" if abs(dps) > AILMENT_LEAN else "info"), f", from {e['text']} by its text; how much of the fight isn't worked out, and hits alone keep it up {e['share']:.0%}"
    if e["by"]:
        return "fail", f", but on {on} it is up only {e['share']:.0%} of the fight: {ailments.said(kind, e)}"
    return "fail", f", but nothing in the build puts {word} on an enemy"


def ailment_checks(name: str, r: dict, late: bool, out: Findings) -> None:
    """What waits for an ailment that doesn't come, and what ailments do to the character. Only the first can fail a build."""
    on = "the juiced boss" if r["boss"] else "a boss of its level"
    kept = [f"{ailments.SAID[k]} {ailments.said(k, e)}" for k, e in r["enemy"].items() if e["by"]]
    if kept:
        out.add("ailment", "info", name, f"on {on}: {'. '.join(kept)}", "PoB result and tools/ailments.py")
    for t in r["triggers"]:
        if t["off"]:
            out.add("ailment-trigger", "fail", name, f"nothing in the build gives {t['by']} Energy, so {t['skill']} never goes off. PoB counts it as cast by hand", "PoB result and tools/ailments.py", t["skill"])
        elif t["per_s"] * r["fight_s"] < 1:
            out.add("ailment-trigger", "fail", name, f"{t['by']} triggers {t['skill']} less than once in a {r['fight_s']:.0f} s fight with {on} ({t['energy_ps']:.1f} Energy a second, {t['energy']:.0f} needed)", "PoB result and tools/ailments.py", t["skill"])
        elif t["per_s"] < 0.75 * t["saved_ps"]:
            out.add("ailment-trigger", "warn", name, f"{t['by']} triggers {t['skill']} {t['per_s']:.2f} times a second on {on}, PoB counts {t['saved_ps']:.2f}: its damage is that much lower there", "PoB result and tools/ailments.py", t["skill"])
    for f in r["feeds"]:
        words = " or ".join(ailments.SAID[k] for k in f["kinds"])
        if not f["ever"]:
            out.add("ailment-wait", "fail" if f["gem"] else "warn", name, f"{f['from']} waits for {words}, which nothing in the build can put on an enemy: \"{f['line']}\"", "tools/ailments.py", f["from"])
        elif f["count"] < 1:
            out.add("ailment-wait", "warn", name, f"{f['from']} waits for {words}, which doesn't come in a {r['fight_s']:.0f} s fight with {on}, so it works on packs only: \"{f['line']}\"", "tools/ailments.py", f["from"])
    bare = {k: e for k, e in r["you"].items() if e["safe"] is False}
    if bare:
        worst = [f"{ailments.SAID[k]}: {bare[k]['brief']}" for k in ("freeze", "bleed", "ignite", "poison") if k in bare]
        rest = [f"{ailments.SAID[k]} ({bare[k]['brief']})" for k in ("corrupted blood", "shock", "chill") if k in bare]
        words = ". ".join(worst + ([("Milder: " if worst else "") + ", ".join(rest)] if rest else []))
        out.add("ailment-on-you", "warn" if late and worst else "info", name, f"no answer to {len(bare)} of {len(r['you'])} ailments on you. {words}. In full: python tools/ailments.py", "PoB result and tools/ailments.py")


QUEST_SPIRIT = re.compile(r": [+-]\d+ to Spirit\b")   # campaign rewards, which no item gives
NUMBER = re.compile(r"[+-]?\d+(?:\.\d+)?")
LOWERS = re.compile(r"[Ee]nemies take \d+% (?:reduced|less)")   # it makes the build look worse, so nothing has to give it


def gem_checks(name: str, view: dict, out: Findings) -> None:
    """Every gem against the weapons worn, buffs included, and against the game's own numbers. PoB counts a buff whatever is held."""
    sets = {n: gem_fit.held([i["base"] for i in view["items"] if i["slot"] in slots]) for n, slots in (("first", ("Weapon 1", "Weapon 2")), ("second", ("Weapon 1 Swap", "Weapon 2 Swap")))}
    if not sets["second"]:
        del sets["second"]
    text = "\n".join(COLOUR.sub("", x) for i in view["items"] for x in i["lines"]) + "\n".join(x for n in view["nodes"] for x in n["stats"])
    if like := re.findall(r"Can Attack as though using an? (?:One Handed |Two Handed )?(\w+)", text):   # bare hands that count as a weapon
        sets = {n: c or [gem_fit.CLASSES.get(w) or gem_fit.CLASSES.get(f"One Hand {w}", "?") for w in like] for n, c in sets.items()}
    for g in {g["name"]: g for group in view["groups"] if group["enabled"] for g in group["gems"] if g["enabled"] and not g["support"]}.values():
        need = gem_fit.weapons(g["name"])
        good = [n for n, classes in sets.items() if gem_fit.fits(need, classes)]
        worn = " and ".join(f"{', '.join(c) or 'nothing'} in the {n} set" for n, c in sets.items())
        if not good:
            out.add("weapon", "fail", name, f"{g['name']} needs {need}, and the build holds {worn}: it does nothing in the game, though PoB may count it", "gem text (data/skill-gems-1_0)", g["name"])
        elif len(good) < len(sets) and gem_fit.is_buff(g["name"]):
            out.add("weapon", "warn", name, f"{g['name']} needs {need}: it works with the {good[0]} weapon set only, and PoB counts it with both ({worn})", "gem text (data/skill-gems-1_0)", g["name"])
        if off := gem_fit.differences().get(g["name"].lower()):
            out.add("gem-numbers", "warn", name, f"PoB has {g['name']} wrong: {'; '.join(off)}", "client export against PoB (tools/gem_differences.json)", g["name"])


@lru_cache(None)
def campaign() -> tuple[dict[int, dict], dict[str, float]]:
    """The reward passives by id, and the most the whole campaign gives of each line ("# to Spirit": 110)."""
    gifts, most = {}, defaultdict(float)
    for i, n in make_build.tree_data()["nodes"].items():
        if isinstance(n, dict) and n.get("isQuestReward"):
            gifts[int(i)] = n
            choices = [o.get("stats") or {} for o in n["options"].values()] if isinstance(n.get("options"), dict) else [n.get("stats") or {}]
            for line in (x for lines in choices for x in lines.values()):
                most[NUMBER.sub("#", line, 1)] += amount_in(line)
    return gifts, dict(most)


def amount_in(line: str) -> float:
    got = NUMBER.search(line)
    return float(got[0]) if got else 0.0


SUPPORT_SOCKETS = 5
NO_BUTTON = ("Default Attack", "Explode", "Thorns")     # rows PoB adds by itself
ONE_OFF = re.compile(r"\b(impact|landing|initial)\b", re.I)


def gem_row(name: str) -> dict:
    """The gem's row in the catalogue, {} for a skill no gem gives."""
    return obtainable.gem_index().get(re.sub(r"^(Companion|Spectre): .*", r"\1: {0}", name).lower(), {})


def tags(name: str) -> set[str]:
    row = gem_row(name)
    return {t.strip() for t in [*(row.get("tags") or "").split(","), row.get("gem_type") or ""]} - {""}


def in_use(group: dict) -> tuple[list[str], list[str]]:
    """(the skills, the supports) of a socket group that are switched on."""
    gems = [g for g in group["gems"] if g.get("enabled") and g.get("name")] if group["enabled"] else []
    return [g["name"] for g in gems if not g["support"]], [g["name"] for g in gems if g["support"]]


def doubled_gems(name: str, view: dict, out: Findings) -> None:
    """The main sockets take one copy of a skill gem (S-0602). Skills inside a persistent buff's gem don't count, nor does what an item gives."""
    copies: dict[str, dict[frozenset, bool]] = defaultdict(dict)    # skill -> its different sets of supports -> whether another gem holds that copy
    for g in view["groups"]:
        skills, supports = in_use(g)
        holders = [s for s in skills if gem_row(s).get("kind") == "meta"]
        if g.get("source") or any("Persistent" in tags(s) for s in holders):
            continue
        for s in skills:
            if not s.startswith(("Spectre: ", "Companion: ")):   # one of each kind of monster
                held = bool(holders) and s not in holders
                copies[s][frozenset(supports)] = held and copies[s].get(frozenset(supports), True)
    for s, sets in copies.items():
        if len(sets) < 2:
            continue
        loose = sum(not held for held in sets.values())
        shown = " and ".join("with " + (", ".join(sorted(x)) or "nothing") for x in sets)
        if loose > 1:
            out.add("doubled-gem", "fail", name, f"{s} is socketed {loose} times with different supports ({shown}). The game takes one copy of a skill gem, so it has one set of "
                    "supports, in both weapon sets too: keep one", "library (build-craft/judging-supports, S-0602)", s)
        else:
            out.add("doubled-gem", "warn", name, f"{s} is in a socket of its own and also inside another gem ({shown}): the game takes one copy of a skill gem, and nothing here says whether "
                    "the inner one counts", "library (build-craft/judging-supports, S-0602)", s)


def banner_sets(name: str, view: dict, use: dict, out: Findings) -> None:
    """Placing a banner doesn't swap weapon sets (in game, ledger C-179824513943109618), so one tied to a set needs that set to be the active one."""
    hold = [gem_fit.held([i["base"] for i in view["items"] if i["slot"] in slots]) for slots in (("Weapon 1", "Weapon 2"), ("Weapon 1 Swap", "Weapon 2 Swap"))]
    banners, pressed = {}, {}
    for g, ticked in zip(view["groups"], use["groups"]):
        for s in in_use(g)[0] if g.get("source") not in NO_BUTTON else ():
            works = {n for n in (1, 2) if ticked[f"set{n}"] and gem_fit.fits(gem_fit.weapons(s), hold[n - 1])}
            if {"Banner", "Persistent"} <= tags(s):   # not Liberator's Chariot, which is an attack
                banners[s] = works
            elif "Persistent" not in tags(s) and gem_row(s).get("kind") != "meta":
                pressed[s] = works
    for s, works in banners.items():
        if len(works) != 1:
            continue
        away = sorted(p for p, w in pressed.items() if w and not w & works)
        back = sorted(p for p, w in pressed.items() if w == works)
        if away and not back:
            out.add("banner-set", "fail", name, f"{s} works in weapon set {min(works)} only, and {', '.join(away)} only in the other. Placing a banner doesn't swap sets, and nothing pressed swaps back "
                    "to it: tick the banner for both sets, or tie an ordinary skill to its set", "seen in game (ledger C-179824513943109618)", s)
        elif away:
            out.add("banner-set", "warn", name, f"{s} works in weapon set {min(works)} only and doesn't swap to it: after {', '.join(away)}, press {' or '.join(back)} first",
                    "seen in game (ledger C-179824513943109618)", s)


def empty_supports(name: str, view: dict, out: Findings) -> None:
    """Skills with room for more supports. PoB files don't hold how many sockets a gem has, so this only warns."""
    most: dict[str, int] = {}
    for g in view["groups"]:
        skills, supports = in_use(g)
        if skills and g.get("source") not in NO_BUTTON and not re.search(r"socket|support", g.get("label") or "", re.I):
            head = next((s for s in skills if gem_row(s).get("kind") == "meta"), skills[0])
            most[head] = max(most.get(head, 0), len(supports) + len(skills) - 1)
    short = {s: n for s, n in most.items() if n < SUPPORT_SOCKETS}
    if short:
        out.add("empty-support", "warn", name, "room for more supports: " + ", ".join(f"{s} ({n} of {SUPPORT_SOCKETS})" for s, n in sorted(short.items(), key=lambda x: (x[1], x[0])))
                + ". Fill them, or say why not in the skill's label, where a reader sees it (the reasons file doesn't settle this one)", "the file; a gem takes up to five supports (build-craft/judging-supports)")


def counted_parts(name: str, view: dict, use: dict, out: Findings) -> None:
    """A skill counted several times has to count the part that repeats."""
    for s in view["sources"]:
        found = next((x for x in use["skills"] if x["name"] == s["name"] and x["part"]), None)
        others = [p for p in found["parts"] if p != found["part"]] if found else []
        if (s.get("count") or 1) > 1 and others and ONE_OFF.search(found["part"]):
            out.add("one-off-part", "warn", name, f"{s['name']} is counted {s['count']:g} times with its part '{found['part']}', which happens once a use. Pick the part that repeats in PoB: "
                    + " or ".join(f"'{p}'" for p in others), "PoB skill data", s["name"])


def same_part(name: str, view: dict, out: Findings) -> None:
    """A second copy of a skill, listed for its other part, has to have that part picked: without it PoB counts the first part over and over."""
    for a, b in itertools.combinations([s for s in view["sources"] if not s.get("source")], 2):
        most = max(a.get("count") or 1, b.get("count") or 1)
        if a["name"] == b["name"] and most > 1 and a["dps"] and abs(a["dps"] - b["dps"]) < 1e-6 * a["dps"] and make_build.stat_sets(make_build.skill_id(a["name"])) > 1:
            out.add("same-part", "warn", name, f"{a['name']} is listed twice and counted {most:g} times, and both copies deal the same: the second has no part picked, so its first part is counted {most:g} times, unless two such gems are really used. "
                    "Give that copy \"stat_set\": 2 (make_build.py), the part that repeats", "PoB result", a["name"])


def reward_checks(name: str, view: dict, reasons: dict[str, str], base: dict, out: Findings) -> None:
    """Campaign rewards counted once: PoB has them as passives, and a typed line for the same reward adds it again."""
    gifts, most = campaign()
    counted: dict[str, float] = defaultdict(float)
    for n in view["nodes"]:
        for line in (n["stats"] or []) if n["id"] in gifts else ():
            counted[NUMBER.sub("#", line, 1)] += amount_in(line)
    typed: dict[str, float] = defaultdict(float)
    for line in view["custom"]:
        why = reasons.get(f"custom-modifier:{slug(line)}@{slug(name)}") or reasons.get(f"custom-modifier:{slug(line)}") or ""
        if NUMBER.sub("#", line, 1) in most and (not why or re.search(r"\bquests?\b|\bcampaign\b", why, re.I)):
            typed[NUMBER.sub("#", line, 1)] += amount_in(line)
    for key, more in typed.items():
        over = min(more, counted[key] + more - most[key])
        if more <= 0 or over <= 0:
            continue
        said = f"\"{key.replace('#', f'+{more:g}', 1)}\" is typed in for a campaign reward, and the reward passives in the tree give {counted[key]:g} already: the whole campaign gives {most[key]:g}. Take the typed line out"
        if key == "# to Spirit" and (left := base["spirit_unreserved"] - over) < 0:
            said += f". Then the build reserves {-left:g} Spirit more than it has"
        out.add("reward-twice", "fail", name, said, "passive tree data", key)


def had_checks(pob: Pob, name: str, view: dict, reasons: dict[str, str], out: Findings) -> None:
    """A typed line, or a setting nothing in the build supplies, counts only when its reason names something the loadout has."""
    gems = [g["name"] for group in pob.describe()["groups"] if group["enabled"] for g in group["gems"] if g["enabled"]]
    have = "\n".join([*(COLOUR.sub("", x) for i in view["items"] for x in (i["name"], i.get("title") or "", *i["lines"], *(i.get("runes") or []))),
                      *(x for n in view["nodes"] for x in (n["name"], *n["stats"])),
                      *gems, *(gem_fit.text(g) for g in gems)])
    for f in [f for f in out if f["loadout"] == name and f["level"] == "fail" and f["id"].split(":")[0] in ("custom-modifier", "condition")]:
        why = reasons.get(f["id"]) or reasons.get(f["id"].split("@")[0])
        if not why or sources.corrects_down(f) or LOWERS.search(f["what"]) or QUEST_SPIRIT.search(f["what"]) and re.search(r"\bquests?\b|\bcampaign\b", why, re.I) or not (fault := sources.not_had(why, have)):
            continue
        out.add("not-in-build", "fail", name, f"{f['what'].split('; without it')[0]}: {fault}. Wear it, take the line or setting out, or name what really gives it",
                "the file and its reasons", f["id"].split("@")[0].split(":", 1)[1], f.get("rests"))


def charge_checks(pob: Pob, name: str, info: dict, cycle: str, out: Findings, ailing: dict | None = None) -> dict[str, float]:
    """Whether the skills that spend charges find any, playing the cycle that is written down for this build. {kind: the share of the most that they find}."""
    shares: dict[str, float] = {}
    try:
        charges = charge_budget.budget(pob, info, cycle, [], ailing and ailing["enemy"])["charges"]
    except ValueError as e:
        out.add("charges", "fail", name, f"the charges can't be worked out: {e}", "tools/charge_budget.py", "cycle")
        return shares
    for kind, e in charges.items():
        for skill, found in e["low"]["at_use"].items():
            mean = sum(n * share for n, share in found.items())
            shares[kind] = min(shares.get(kind, 1.0), mean / e["most"] if e["most"] else 1.0)
            worth = f"; PoB counts {e['most']} on every use. At what it finds, DPS is {e['dps'][0] / 1e6:.2f}M over the whole round" if e["dps"] else ""
            level = "fail" if mean < 0.5 else "warn" if mean < 0.9 * e["most"] else "info"
            out.add("charges", level, name, f"{cycle}: {skill} finds {mean:.1f} of {e['most']} {kind} Charges on average{worth}", "tools/charge_budget.py", kind.lower())
    return shares


def cost_checks(name: str, casts: list[dict], out: Findings) -> None:
    """A cost that is more than the whole pool stops the skill (mechanics/skill-costs), and the DPS PoB shows for it stays the same."""
    for c in casts:
        for p in c.get("prices") or []:
            if p["cost"] > p["pool"]:
                what = p["resource"] if p["resource"].startswith("%") else " " + p["resource"]
                out.add("cost", "fail", name, f"{c['name']} costs {p['cost']:,.0f}{what} a use and the build has {p['pool']:,.0f} at most, so it can never be used. "
                        "PoB still counts it. Raise the pool, lower the cost or drop the support that adds it", "PoB result", f"{c['name']} {p['resource']}")


def mark_checks(name: str, worth: dict, crits_ps: float, every_s: float, waits: bool, activations: int, out: Findings) -> None:
    """Sniper's Mark gives its Critical Damage Bonus to the one hit that activates it, and PoB to every critical hit.

    worth: Pob.mark_crit(). every_s: between two marks; waits: that is the cooldown alone, so the wait for the next crit comes on top.
    What a marked hit is worth is taken as an even share of the crits. A Bleeding that outlasts its share needs a reason with a model."""
    if not worth or worth["full"] <= worth["without"] or not crits_ps:
        return
    share = min(1.0, activations / (crits_ps * every_s + waits)) if every_s else 1.0
    fair = worth["without"] + share * (worth["full"] - worth["without"])
    over = worth["dps"] - fair
    if over <= 0.01 * fair:
        return
    typed = f", and the typed {' and '.join(worth['typed'])} takes off too little" if worth["typed"] else ""
    fix = f". \"{worth['fix']}% reduced Critical Damage Bonus\" typed in instead takes the whole bonus off" if worth["fix"] else ""
    out.add("mark-crit", "fail" if over > 0.03 * fair else "warn", name, f"PoB gives Sniper's Mark's Critical Damage Bonus to every critical hit, the game only to the one that activates "
            f"the mark{typed}: about {fair / 1e6:.2f}M instead of {worth['dps'] / 1e6:.2f}M, {worth['without'] / 1e6:.2f}M with no marked hit at all{fix}", "gem/snipers-mark against the PoB result")


def cooldown_checks(name: str, groups: list[dict], casts: list[dict], out: Findings) -> None:
    """A cooldown that a support's text gives and PoB leaves out."""
    for g in groups:
        for x in g["gems"]:
            m = next((m for s in x["lines"] if x["support"] and (m := re.search(r"have a Cooldown of (\d+(?:\.\d+)?) seconds", s))), None)
            for skill in {y["name"] for y in g["gems"] if not y["support"]} if m else ():
                shown = [c for c in casts if c["name"] == skill and not c["triggered"]]
                if shown and max(c["cooldown"] or 0 for c in shown) < float(m[1]) / 3:   # cooldown recovery may shorten it, not to a third
                    out.add("hidden-cooldown", "fail", name, f"{x['name']} gives {skill} a cooldown of {m[1]} s and PoB counts none, so {skill}'s damage a second is far too high: "
                            "take the support out, or work out one use every cooldown", "the gem's text against the PoB result", skill)


def play_checks(path: Path, name: str, main: str, casts: list[dict], row: dict, out: Findings) -> None:
    """What the player presses. One button is the aim, so each one beside the main skill has to earn its place."""
    feel = next((r for r in build_feel.loadouts(path, set(), set()) if r["loadout"] == name), None)
    if not feel:
        return
    known, row["buttons"] = {}, []
    for c in casts:  # a skill can be listed twice, one of them without its cooldown
        if c["name"] not in known or c["cooldown"] > known[c["name"]]["cooldown"]:
            known[c["name"]] = c
    for skill in [*feel["mapping"], *feel["dodge"]]:
        c = known.get(skill, {})
        if c.get("triggered"):
            continue
        wait, use = c.get("cooldown") or 0, c.get("use_time") or 0
        use = 0 if wait and abs(use - wait) < 0.01 else use  # PoB gives a skill that waits for its cooldown the cooldown as its time
        times = [f"{word} {t:.1f} s" for t, word in ((wait, "cooldown"), (use, "use time")) if t]
        row["buttons"].append({"skill": skill, "cooldown_s": round(wait, 2), "use_time_s": round(use, 2)})
        if skill != main:
            replaces = "takes the place of the dodge roll" if skill in feel["dodge"] else "one more button beside " + main
            out.add("button", "fail", name, f"{skill} {replaces} ({', '.join(times) or 'PoB shows no cooldown or use time'}): say when it is pressed, on maps or bosses, "
                    "and what the build loses without it, or take it out", "the file and PoB result", skill)


def capped(name: str, base: dict, when: str, out: Findings) -> None:
    """Fire, cold and lightning at the cap from the first maps on. A campaign run needs no cap, so there it is only told."""
    for e in ("fire", "cold", "lightning"):
        if base[e + "_res"] < RESISTANCE_CAP:
            out.add("resistance", "info" if when == "campaign" else "fail", name, f"{e} resistance is {base[e + '_res']:.0f}%, the cap is {RESISTANCE_CAP}%", "PoB result", e)


def average_played(pob: Pob, info: dict, path: Path, name: str) -> float | None:
    """The loadout's average over the longest boss fight, played out, None where it can't be."""
    try:
        r = fights.against(pob, info, fight_rows.plan_of(path, name), n=int(fight_rows.setting("fights_in_check")))
    except ValueError:      # no damage, or a cycle that can't be read: other findings say so
        return None
    return round(r["cases"]["likely"]["dps"])


def loadout_checks(pob: Pob, name: str, info: dict, boss: dict | None, out: Findings, path: Path) -> dict:
    base, context = info["base"], info["context"]
    level, when = context["level"], stage(name, context["level"])
    view = pob.view()
    late = when == "endgame"
    row = {"loadout": name, "level": level, "stage": when, "main_skill": context["main_skill"], "dps": round(base["dps"]),
           "effective_life": round(base["ehp"]), "rarity": round(base["rarity"]),
           "resistances": {e: round(base[e + "_res"]) for e in ("fire", "cold", "lightning", "chaos")},
           "mana_in": round(base["mana_regen"] + base["mana_leech"], 1), "mana_out": round(base["mana_cost_ps"], 1),
           "boss": boss and boss["preset"], "boss_time_s": None, "boss_dps": None, "chaos_hit_survived": None}
    if info.get("level_from") == "kept":
        out.add("level", "warn", name, f"its name gives no level, so it was judged at the file's level {level}", "the file", "name")

    row["played_out"] = said = fights.quote(pob, info, fight_rows.plan_of(path, name))
    if said["leaves_out"]:
        out.add("pob-leaves-out", "info", name, fights.beside(said), "PoB result played out (tools/fights.py)")

    t = None
    # PoB works out the boss's own resistances, penetration and exposure included, so no element has to be named here.
    if when != "campaign":
        t = juice_boss.live_ttk(pob, info, boss, EASY_S, SLOW_S)
        if t:
            chaos = t["survival"].get("Chaos")
            row.update(boss_time_s=t["ttk_s"], boss_dps=t["effective_dps"],
                       chaos_hit_survived=chaos and chaos["biggest_unjuiced_hit_survived"])
            usual = boss["own"]     # the bars are for its stage's boss; another one only warns (decisions 0012, 0062)
            done = late or level >= build_stages.of(name, level).level or build_stages.named(name)     # an older name in the middle of a stage only warns
            # judged by the least that what PoB leaves out surely adds
            takes = t["ttk_s"] * min(1.0, row["dps"] / said["low"]) if said["low"] else t["ttk_s"]
            with_it = f"; about {t['ttk_s'] * row['dps'] / said['likely']:.0f} s, {takes:.0f} s at the worst, with {'; '.join(said['leaves_out'])}, which PoB leaves out" if takes < t["ttk_s"] else ""
            if takes > EASY_S:
                out.add("boss-time", "fail" if done and usual and takes > SLOW_S else "warn", name,
                        f"takes {t['ttk_s']:.0f} s to kill the {'full-juice' if boss['preset'] == 'full-juice-city' else boss['preset']} map boss ({t['effective_dps']:,} of PoB's {row['dps']:,} DPS reaches it{with_it}); "
                        f"{EASY_S} s is easy, {SLOW_S} s the most" + ("" if usual else " for the usual boss"), "PoB result against the boss model (tools/juice_boss.py)",
                        "" if usual else boss["preset"])
        else:
            out.add("boss-time", "fail", name, "PoB gives this loadout no damage", "PoB result")

    capped(name, base, when, out)
    if base["chaos_res"] < CHAOS_FLOOR and when != "campaign":
        hit = f"; the largest chaos hit it survives in full juice is {row['chaos_hit_survived']:,}" if row["chaos_hit_survived"] else ""
        out.add("chaos-resistance", "fail" if late else "warn", name, f"chaos resistance is {base['chaos_res']:.0f}%, the floor is {CHAOS_FLOOR}%{hit}", "PoB result")
    if base["rarity"] < RARITY_FLOOR and when != "campaign":
        out.add("rarity", "fail", name, f"{base['rarity']:.0f}% increased item rarity, the floor is {RARITY_FLOOR}%", "PoB result")

    if two_rings(name, level, view["items"]):
        out.add("rings", "warn", name, "wears two rare rings. At this level one very good ring and Kalandra's Touch, which copies it, is the rule: a second ring as good isn't worth its price. "
                "A budget or league start loadout says so in its name", "worn items")

    casts = pob.costs()
    ailing = ailments.measure(pob, info, boss if t else None, t and t["ttk_exact_s"], casts, plain=False)
    cost_checks(name, casts, out)
    if when != "campaign":
        found = map_speed.travel(base, casts, pob.gem_text()["groups"])
        fast, how = map_speed.fastest(found, pob.describe()["items"])
        row["travel_speed"] = round(fast, 1)
        out.add("travel-speed", "info", name, f"travels at about {row['travel_speed']} m/s by calculation, stops not counted: {how}"
                + (f". {', '.join(found['others'])} isn't counted (mechanics/map-speed)" if found["others"] else ""), "PoB result and measured times (tools/map_speed.py)")

    asks = {}
    for i in view["items"]:
        line = next((x for x in (COLOUR.sub("", y) for y in i["lines"]) if x.startswith("Requires ")), "")
        lv = re.search(r"Level (\d+)", line)
        if lv and int(lv[1]) > level:
            out.add("level", "fail", name, f"{i['name']} needs level {lv[1]}, the loadout is level {level}", "PoB result", i["name"])
        for n, a in re.findall(r"(\d+) (Str|Dex|Int)", line):
            asks.setdefault(a.lower(), []).append((int(n), i["name"]))
    for g in {g["name"]: g for group in view["groups"] if group["enabled"] and not group.get("source") for g in group["gems"] if g["enabled"] and not g["support"]}.values():
        if (g.get("needs_level") or 0) > level:   # supports: tools/support_check.py
            out.add("level", "fail", name, f"{g['name']} at gem level {g['level']} needs level {g['needs_level']}, the loadout is level {level}", "PoB skill data", g["name"])
    for what in not_to_be_had(view):
        out.add("not-to-be-had", what["level"], name, what["what"], "PoB skill data" if "gem" in what else "worn items", what["about"])
    for a, word in (("str", "Strength"), ("dex", "Dexterity"), ("int", "Intelligence")):
        if base[a] < base["req_" + a]:
            who = [f"{n} ({v})" for v, n in sorted(asks.get(a, []), reverse=True) if v > base[a]] or ["its gems"]
            out.add("attribute", "fail", name, f"{base[a]:.0f} {word}, {base['req_' + a]:.0f} needed by {', '.join(who)}", "PoB result", word)
    for key, word in (("spirit_unreserved", "Spirit"), ("mana_unreserved", "mana")):
        if base[key] < 0:
            out.add("spirit" if word == "Spirit" else "mana", "fail", name, f"reserves {-base[key]:.0f} more {word} than it has", "PoB result",
                    "" if word == "Spirit" else "reserved")

    pattern = mana_fix.laid(casts, mana_fix.mana_net({**base, "mana_cost_ps": 0.0}), base["mana_unreserved"])
    # When the damage comes from a triggered skill PoB charges nothing for it, so judge the dearest skill that sets it off.
    spend, using = {"mana": base["mana_cost_ps"], "life": base["life_cost_ps"]}, context["main_skill"]
    if not (spend["mana"] or spend["life"]):
        pressed = [c for c in casts if not c["triggered"] and (c["mana_ps"] or c["life_ps"])]
        if pressed:
            c = max(pressed, key=lambda c: (c["mana_ps"], c["life_ps"]))
            spend, using = {"mana": c["mana_ps"], "life": c["life_ps"]}, c["name"]
    if pattern:
        spend["mana"], using = pattern["upkeep_ps"], pattern["skill"]
    if held := fights.compounding(pob.parts()):      # held for a whole use, which pays once: PoB charges every hit
        cost = max((c["mana"] for c in casts if c["name"] == held["name"]), default=0.0)
        spend["mana"], using = cost / max(held["cooldown"], fight_rows.compounds(held["id"])["free_s"]), held["name"]
    row.update(mana_out=round(spend["mana"], 1), mana_skill=using)
    plan, played = mana_fight.plan_of(path, name), None
    # Played out also when more goes out than comes back: whether the pool and the mana flask carry it is what that shows.
    runs_down = spend["mana"] > 0 and mana_fix.mana_net({**base, "mana_cost_ps": spend["mana"]}) < 0
    shields = any(n["name"] == "Mind Over Matter" for n in pob.view()["nodes"]) and spend["mana"] > 0    # the mana it pays with takes the hits too
    if row["boss_time_s"] and (plan or boss["mana"]["blocks_recovery"] or runs_down or shields):
        try:
            played = mana_fight.fight(pob, info, boss, t, plan)
        except ValueError as e:
            out.add("mana", "fail", name, f"the fight can't be played out: {e}", "tools/mana_fight.py", "fight")
    if played:
        # an excuse written for the usual boss must not cover a harder one, so that one's findings have their own id
        about = "" if boss["own"] else boss["preset"]
        if played["clear"]["killed"] and played["clear"]["first_dry_s"] is None and not played["lasts"]:
            about = about or "life"     # mana lasts, life doesn't: a reason given for life covers it
        row["fight"] = played
        out.add("mana", "info" if played["lasts"] else "fail", name, f"{played['how']}: {mana_fight.said(played['clear'])}"
                + (f"; caught in the mana drain until empty: {mana_fight.said(played['caught'])}" if played["caught"] else ""), "tools/mana_fight.py", about if not played["lasts"] else "fight")
        if hit := played.get("struck"):
            out.add("mana", "info" if hit["keeps"] >= fight_rows.setting("boss_hit_keeps") else "warn", name,
                    f"mana is shield and fuel: {mana_fight.said_struck(hit)}", "tools/mana_fight.py", "struck")
    found_charges: dict[str, float] = {}
    if plan.get("cycle"):
        found_charges = charge_checks(pob, name, info, plan["cycle"], out, ailing)
    if not played and not (spend["mana"] or spend["life"]) and any("Crossbow" in t for t in context["skill_types"]):
        row["mana_out"] = None
        out.add("mana", "fail", name, f"PoB shows no cost for {context['main_skill']}, but crossbow shots do cost mana, so whether it lasts is unknown: "
                "work out cost times shots a second by hand", "ledger PV-0026")
    used = {**base, "mana_cost_ps": spend["mana"], "life_cost_ps": spend["life"]}
    fight_s = row["boss_time_s"]
    for what, rate, pool, about in (("mana", mana_fix.mana_net(used), base["mana_unreserved"], ""), ("life", mana_fix.life_net(used), base["life"], "life")):
        if rate >= 0 or (played and (what == "mana" or played["life_back_ps"] is not None)):
            continue
        lasts = (pattern["left"] if pattern and what == "mana" else max(0.0, pool)) / -rate
        if what == "mana":
            row["mana_lasts_s"] = round(lasts, 1)
        if fight_s is None or lasts < fight_s:
            against = f" and its boss fight takes {fight_s:.0f} s" if fight_s else ""
            out.add("mana", "fail" if fight_s else "warn", name, f"{f'renewing {using} and the other curses' if pattern and what == 'mana' else f'using {using} all the time'} spends {-rate:.0f} {what} a second more than comes back, "
                    f"so the pool lasts {lasts:.1f} s{against} (PoB leaves out flasks and recovery on kill)", "PoB result", about)
    if pattern:
        row["mana_pattern"] = {k: round(v, 1) if isinstance(v, float) else v for k, v in pattern.items()}
        said = (f"laying {pattern['areas']:g} areas and the other curses takes {pattern['casts']} casts in {pattern['opening_s']:.1f} s and leaves "
                f"{pattern['low']:.0f} mana at the lowest; after that one {pattern['skill']} every {pattern['every_s']:.1f} s keeps them up")
        if pattern["wait_s"] > 0.05 and not played:
            out.add("mana", "warn", name, f"{said}. The opening waits {pattern['wait_s']:.1f} s for mana unless a flask covers it", "PoB result", "opening")
        else:
            out.add("mana", "info", name, said, "PoB result", "opening")
    if any("Crossbow" in t for t in context["skill_types"]):
        fires = {c["name"]: c["projectiles"] for c in casts if c["crossbow"] and c["projectiles"] > 1}
        for skill, n in fires.items():
            if skill in {s["name"] for s in view["sources"]}:
                out.add("assumption", "warn", name, f"{skill} fires {n:g} bolts a shot and PoB counts one: if every bolt hits the same enemy that is worth "
                        f"\"{100 * (n - 1):.0f}% more Damage\", which test T-0038 has not confirmed", "PoB result and ledger PV-0025", f"bolts {skill}")
    if when != "campaign":
        flask_check(pob, name, info, used, plan, casts, bool({"mana:life", f"mana:life@{slug(name)}"} & set(receipt.reasons(path))), out, None if late else boss)
    play_checks(path, name, context["main_skill"], casts, row, out)
    cooldown_checks(name, pob.gem_text()["groups"], casts, out)
    if worth := pob.mark_crit():
        mark = "Sniper's Mark"
        try:
            steps = fight_play.unrolled(mana_fight.read_cycle(plan["cycle"], casts, context["main_skill"], 0.0), fight_rows.setting("longest")) if plan.get("cycle") else []
        except ValueError:      # the played-out fight says so already
            steps = []
        marks = sum(x["skill"] == mark for x in steps)
        every = sum(x["seconds"] for x in steps) / marks if marks else 0
        cooldown = max([c["cooldown"] or 0 for c in casts if c["name"] == mark], default=0)
        twice = any({mark, "Eternal Mark"} <= {x["name"] for x in g["gems"]} for g in pob.gem_text()["groups"])
        mark_checks(name, worth, base["speed"] * base["crit"] / 100, max(every, cooldown), every <= cooldown, 1 + twice, out)
    use = pob.skill_use()
    condition_checks(pob, name, info, view, out, ailing, use)
    uncounted_checks(pob, name, base, view["custom"] or [], out)
    parts = pob.parts()
    hazard_checks(pob, name, view, parts, out)
    review_checks.too_fast(name, parts, out)
    review_checks.charm_slots(name, view, base, out)
    banner_checks(name, view, pob.settings(), out)
    liturgy_checks(name, view, pob.describe()["items"] or {}, out)
    corrupted_checks(name, pob.describe()["items"] or {}, out)
    spectre_checks(name, view, out)
    climb = rage_checks(pob, name, info, plan, boss["preset"], out) if when != "campaign" else None
    if when != "campaign":
        row["uptime"] = uptimes.table(pob, info, ailing, found_charges, climb, receipt.reasons(path), tags)
        uptimes.finding(name, row["uptime"], AILMENT_HALF / 2, out)
    ailment_checks(name, ailing, when != "campaign", out)
    row["ailments"] = {"on_the_boss": {k: ailments.said(k, e) for k, e in ailing["enemy"].items() if e["by"]}, "on_you": {k: e["safe"] for k, e in ailing["you"].items()}}
    had_checks(pob, name, view, receipt.reasons(path), out)
    gem_checks(name, view, out)
    doubled_gems(name, view, out)
    banner_sets(name, view, use, out)
    swap_key(name, view, use, out)
    counted_parts(name, view, use, out)
    same_part(name, view, out)
    review_checks.full_dps(name, view, use, lambda s: bool(LASTS & tags(s)), out)
    if when != "campaign" or level >= ALL_ASCENDED:
        empty_supports(name, view, out)
        review_checks.spare_spirit(name, view, base, out)
        review_checks.shield_mana(name, view, base, out, boss["base_hit_reference"] * (1 + (boss["damage_inc_pct"] + boss["physical_damage_inc_pct"]) / 100) * boss["damage_final_mult"] if boss else 0.0, base.get("mana_cost") or 0.0)
        review_checks.crit_unpaid(pob, name, view, base, out)
        review_checks.half_used(pob, name, view, out)
    review_checks.slow_while_using(name, info["context"]["main_skill"], base, out)
    if when != "campaign":
        review_checks.left_empty(name, view, base, out)
        said = charge_budget.lines_of(pob)[0]
        review_checks.no_recovery(name, base, said, out)
        review_checks.short_aura(name, said, base, pob.settings(), out)
        review_checks.rests_on(pob, name, base, out)
    if late:
        row["fight_average"] = average_played(pob, info, path, name)
        review_checks.under_bar(name, base, out, builds.of(path), row.get("travel_speed"), row["fight_average"], (row.get("played_out") or {}).get("low"))
        review_checks.stages(name, use, out)
        file = pob.describe()
        review_checks.idle_supports(pob, name, file["groups"], base, out)
        review_checks.idle_lines(pob, name, file["items"] or {}, base, out)
        review_checks.runes_for_caps(pob, name, file["items"] or {}, base, level, out)
        review_checks.dear_runes(pob, name, file["items"] or {}, base, level, out)
        review_checks.never_crit(pob, name, base, out)
        review_checks.first_hit(name, base, out)
        review_checks.no_catalyst(pob, name, file["items"] or {}, base, out)
        review_checks.holds_itself(pob, name, file["items"] or {}, base, out)
        review_checks.granted_twice(name, view, out)
        review_checks.minions(pob, name, view, file["items"] or {}, base, out)
        review_checks.anoint(pob, name, view, (file["items"] or {}).get("Amulet", ""), base, out)
    reward_checks(name, view, receipt.reasons(path), base, out)
    assumption_checks(name, base, view, out)
    return {**row, "_view": view}


def flask_check(pob: Pob, name: str, info: dict, used: dict, plan: dict, casts: list[dict], life_argued: bool, out: Findings, boss: dict | None = None) -> None:
    """Whether life and mana last the hardest boss, or this one, with no flask pressed. A flask that runs by itself is no button.

    life_argued: the build gives a reason why its life lasts, so PoB's plain sum doesn't overrule it here."""
    hardest = "the hardest boss" if boss is None else "its stage's boss"
    boss = boss or juice_boss.build_boss(juice_boss.PRESETS["giga-juice"], "expected")
    t = juice_boss.live_ttk(pob, info, boss)
    if not t:
        return
    items = pob.describe()["items"] or {}
    alone = mana_fight.runs_itself(items, "\n".join(items.values()))
    by_itself = f" ({' and '.join(alone['flasks'])} counted, it runs by itself)" if alone["flasks"] else ""
    short, seconds, life_played = [], t["ttk_exact_s"], False
    try:
        r = mana_fight.fight(pob, info, boss, t, plan)["unpressed"]
        seconds = max(seconds, r["time_s"]) if r["killed"] else seconds
        if r["first_dry_s"] is not None:   # still alive when the simulation stops is no lack of mana
            short.append(f"mana runs dry after {r['first_dry_s']:.1f} s")
        life_played = "life_waited_s" in r and not alone["life"]      # played out use by use, so PoB's plain sum has nothing to add
        if life_played and r["life_waited_s"] and not life_argued:
            short.append(f"it waits {r['life_waited_s']:.1f} s for life to pay its skills")
    except ValueError:
        pass  # what a skill costs isn't known: the mana check says so
    left = 1 - boss["life_recovery_less_pct"] / 100     # the map slows what comes back, not what drains
    used = {**used, "life_leech": used["life_leech"] * left, "life_regen": used["life_regen"] * (left if used["life_regen"] > 0 else 1)}
    # Curse areas paid with life are laid once and then renewed, not cast all the time.
    renewed = mana_fix.laid([{**c, "mana": c["life_ps"] / c["speed"] if c["speed"] else 0.0} for c in casts], used["life_regen"] + used["life_leech"], used["life"])
    if renewed and used["life_cost_ps"] > 0:
        used = {**used, "life_cost_ps": renewed["upkeep_ps"]}
    rate = mana_fix.life_net(used) + (alone["life"] * left if used["life_cost_ps"] > 0 else 0.0)
    if rate < 0 and not life_played and not life_argued and used["life"] / -rate < seconds:
        short.append(f"life runs out after {used['life'] / -rate:.1f} s, {-rate:,.0f} a second more spent than comes back")
    if short:
        out.add("flask", "warn", name, f"needs a flask pressed on {hardest} ({seconds:.0f} s){by_itself}: {'; '.join(short)}. Ideally no build does", "tools/mana_fight.py")
    else:
        out.add("flask", "info", name, f"life and mana last {hardest} ({seconds:.0f} s) with no flask pressed{by_itself}" + (", life by the reason given for mana:life" if life_argued and rate < 0 else ""), "tools/mana_fight.py")


def clear_checks(pob: Pob, name: str, info: dict, row: dict, out: Findings) -> None:
    """How the best of the pressed skills clears packs, which PoB's damage says nothing about. Leaves PoB on the main skill."""
    main, found, why = info["context"]["main_skill"], [], []
    for skill in dict.fromkeys(["", *(b["skill"] for b in row.get("buttons") or [] if b["skill"] != main)][:4]):
        try:
            found.append(pack_clear.measure(pob, info, skill))
        except (PobError, KeyError, ValueError) as e:
            why += [] if skill else [str(e)]
    if not found:
        out.add("clear", "warn", name, f"how it clears packs is unknown: {'; '.join(why)}. Measure the skill that clears: tools/pack_clear.py --skill", "tools/pack_clear.py")
        return
    c = min(found, key=lambda c: c["seconds"] + 1000 * c["left"])
    row["clear"] = {"skill": c["skill"], "first": round(c["first"], 2), "seconds": round(c["seconds"], 1), "uses": round(c["uses"], 1)}
    said = f"{c['skill']} has {c['first']:.0%} of the screen of packs dead or dying after its first use, all of it after {c['seconds']:.1f} s and {c['uses']:.0f} uses; one use covers {pack_clear.covers(c)}"
    slow = c["first"] < CLEAR_SHARE or c["seconds"] > CLEAR_S or c["left"] >= 1
    out.add("clear", "warn" if slow else "info", name, said + (f". Under the {CLEAR_SHARE:.0%} a use and {CLEAR_S:g} s of a build that clears well: name another skill for maps (quick_build.py beside), a spread or explosion, "
            "or what this measure leaves out (python tools/pack_clear.py lists it)" if slow else ""), "PoB result on the toolkit's own packs (tools/pack_clear.py)")


def swap_key(name: str, view: dict, use: dict, out: Findings) -> None:
    """One skill set up in each weapon set: the game swaps by itself for a skill tied to one set, so two of the same need the swap key."""
    tied: dict[str, set[int]] = defaultdict(set)
    for g, sets in zip(view["groups"], use["groups"]):
        skills, _ = in_use(g)
        if sets["set1"] != sets["set2"] and not g.get("source") and not any(gem_row(s).get("kind") == "meta" or "Persistent" in tags(s) for s in skills):
            for s in skills:
                tied[s].add(1 if sets["set1"] else 2)
    for s, where in tied.items():
        if len(where) > 1:
            out.add("swap-key", "fail", name, f"{s} is set up once for each weapon set. The game swaps by itself only between different skills, so this needs the swap key: keep one, or tie another skill to that set",
                    "the file; the owner's word from the game (2026-12-26)", s)


def assumption_checks(name: str, base: dict, view: dict, out: Findings) -> None:
    """Numbers that rest on something nobody has tested, and what is left without it where PoB can say."""
    skills = {s["name"] for s in view["sources"]}
    for s in view["sources"]:
        times = s.get("count") or 1
        if times > 1 and base["dps"]:
            out.add("assumption", "warn", name, f"{s['name']} is counted {times:g} times over; counted once, Full DPS is "
                    f"{base['dps'] - s['dps'] * (times - 1):,.0f} instead of {base['dps']:,.0f}", "the file and PoB result", f"count {s['name']}",
                    {"dps": round(-s["dps"] * (times - 1) / base["dps"], 4)})
            if every := s.get("fixed_hit_time"):
                out.add("hit-rate", "fail", name, f"{s['name']} is counted {times:g} times over, but PoB already gives it a fixed hit rate, one hit every {every:.2f} s, which may hold every bolt, "
                        f"wave or area. Take the count out, or say with a source why {times:g} of them hit the same enemy at that rate each", "PoB result (hit time override)", s["name"],
                        {"dps": round(-s["dps"] * (times - 1) / base["dps"], 4)})
            if s.get("both_weapons") and times == 2:
                out.add("hit-rate", "fail", name, f"{s['name']} is counted twice, but PoB already counts the hits of both weapons. Take the count out, or say with a source what the second hit is",
                        "PoB result (ledger PV-0037)", s["name"], {"dps": round(-s["dps"] / base["dps"], 4)})
    have = supplies(view).lower()
    for r in ledger.rows("combos"):
        if r["confidence"] == "unverified" and r["result"] != "broken" and all(p.lower() in have for p in r["pieces"]):
            out.add("assumption", "warn", name, f"not tested in game: {r['claim']} ({r['why']})", f"ledger {r['id']}", r["id"])
    for r in ledger.rows("predictions"):
        if r["skill"] in skills and r["basis"] != "in-game" and r["status"] == "known-miss":
            seen = "" if None in (r["pob"], r["game"]) else f"PoB {r['pob']:g}, expected {r['game']:g} {r['unit']}. "
            out.add("assumption", "warn", name, f"PoB is known to be off for {r['skill']}, from {r['basis'].replace('-', ' ')} and not from a "
                    f"measurement: {seen}{r['correction']}", f"ledger {r['id']}", r["id"])


# --- the whole thing ---------------------------------------------------------------
def excuse(findings: list[dict], why: dict[str, str]) -> list[str]:
    """Fill in recorded reasons. Returns the ids of reasons that match nothing any more."""
    used = set()
    for f in findings:
        key = f["id"] if f["id"] in why else f["id"].split("@")[0]
        if key in why:
            used.add(key)
            if (states := f.get("states")) and states.lower() not in why[key].lower():
                f["what"] += f". The reason given for it leaves that out, so it doesn't count: \"{why[key]}\". Say \"{states}\" in it, and why that is worth it"
                continue
            f["reason"] = why[key]
    sources.weigh(findings)
    # One reason is one id, and an id can hold several faults (two of one item): name them all, so that no reason written for the first hides the second.
    for f in [f for f in findings if f["reason"] and f["level"] != "info" and len(f.get("faults", ())) > 1]:
        ident, _, where = f["id"].partition("@")
        mine = f"kept-several:{ident.replace(':', '-')}" + (f"@{where}" if where else "")
        findings.append({"id": mine, "loadout": f["loadout"], "level": "warn", "evidence": "the reasons file", "reason": None,
                         "what": f"one reason keeps {len(f['faults'])} faults of {ident}. Does it hold for each? " + " ".join(f"({i}) {x}" for i, x in enumerate(f["faults"], 1))})
        for key in {mine, mine.split("@")[0]} & set(why):
            findings[-1]["reason"] = why[key]
            used.add(key)
    return sorted(k for k in set(why) - used if not k.startswith("uptime:"))     # those are shares for tools/uptimes.py


def to_quote(rows: list[dict], out: Findings, build: str | None) -> None:
    """Beside PoB's damage: what is left over a whole boss fight, mana and all, and with everything taken off that nobody has proven. A minimum is judged on that too."""
    for row in rows:
        left, why = float(row["dps"]), []
        fight = (row.get("fight") or {}).get("clear") or {}
        if fight.get("killed") and row["boss_time_s"] and fight["time_s"] > 1.05 * row["boss_time_s"]:
            left *= row["boss_time_s"] / fight["time_s"]
            why.append(f"played out over the boss fight ({fight['time_s']:.0f} s, not {row['boss_time_s']:.0f} s)")
        lean = [f for f in sources.leans_on(out) if f["loadout"] == row["loadout"] and ((f.get("rests") or {}).get("dps") or 0) < 0]
        for f in lean:
            left *= max(0.0, 1 + f["rests"]["dps"])
        if lean:
            why.append(f"with {len(lean)} thing{'s' * (len(lean) > 1)} nobody has proven taken off ({', '.join(f['id'].split('@')[0] for f in lean)})")
        if not why:
            continue
        row["dps_to_quote"], row["to_quote_why"] = round(left), " and ".join(why)
        bar = builds.least("damage", "half a mirror", build) if row["stage"] == "endgame" else None
        if bar and left < bar <= row["dps"]:
            out.add("owner-bar", "warn", row["loadout"], f"under what the owner asked of a finished build: damage {left:,.0f} of {bar:,.0f} {row['to_quote_why']}. Say so with the result", "PoB result, the played-out fight and the sources of its reasons", "to-quote")


def finish(path: Path, rows: list[dict], out: Findings, not_run: list[str], partial: bool = False) -> dict:
    unused, seen = excuse(out, receipt.reasons(path)), len(out)
    to_quote(rows, out, builds.of(path) if rows else None)     # needs the reasons weighed first, and its own findings take reasons too
    unused = sorted(set(unused) & set(excuse(out[seen:], receipt.reasons(path))))
    order = ("fail", "warn", "info")
    return {"build": path.name, "ok": not any(f["level"] == "fail" and not f["reason"] for f in out),
            "loadouts": rows, "findings": sorted(out, key=lambda f: order.index(f["level"])),
            "unused_reasons": [] if partial else unused, "not_run": not_run}


def worth_alone(path: Path, sids: set[str]) -> set[str]:
    """Those of these small passives (stringIds) that are worth their point on their own in a loadout of the build's PoB files beside this one."""
    tree, found = tree_path.load_tree(), set()
    of = {i: n["stringId"] for i, n in tree.items() if isinstance(n, dict) and n.get("stringId") in sids}
    for file in sorted(path.parent.glob("*dev.xml")):
        if not file.name.startswith(path.stem):
            continue
        with Pob() as pob:
            info = pob.load(file)
            for name in pob.loadouts() or [None]:
                if name:
                    info = pob.loadout(name)
                tree_path.seen_as(info["context"]["class"], info["context"].get("ascendancy"))
                on = small_passives.OnBuild(pob, tree, info["context"]["class"], {n["id"] for n in pob.view()["nodes"] if not n.get("granted")})
                lone = tree_path.small_dead_ends(tree, on.graph, on.start, on.tree)
                if any(of[i] not in found for i in lone & set(of)):
                    found |= {of[i] for i in on.judge(lone).pay & set(of)}
    return found


def check_planner(path: Path) -> dict:
    out = Findings()
    for thing, why in sorted(obtainable.wrong_class(path)):
        out.add("class", "fail", None, f"{thing}: {why}", "tree, gem and base data (tools/obtainable.py)", thing)
    for (level, kind, thing, why), _ in sorted(obtainable.check_ingame(path).items()):
        out.add("not-in-game" if level == "FAIL" else "unconfirmed", "fail" if level == "FAIL" else "warn", None, f"{kind} {thing}: {why}",
                "harness 1.0 data (tools/obtainable.py)", thing)
    data = json.loads(path.read_text(encoding="utf-8"))
    cls = next((c for c in build_order_check.CLASS_OF if str(data.get("ascendancy", "")).startswith(c)), None)
    not_run = ["everything that needs a PoB file: resistances, mana, boss time, idle passives and the rest"]
    if cls and data.get("passives"):
        _, late, unknown = build_order_check.check(data, cls)
        for sid in unknown:
            out.add("unknown-passive", "fail", None, f"passive {sid} isn't in the pinned tree", "tree data (tools/build_order_check.py)", sid)
        for level, name, sid in late:
            out.add("disconnected", "fail", None, f"{name} unlocks at level {level} before anything joins it to the tree",
                    "tree data (tools/build_order_check.py)", sid)
        loose = build_order_check.astray(data, cls)
        worth = worth_alone(path, {sid for _, _, sids in loose for sid in sids}) if loose else set()
        for level, names, sids in loose:
            names, sids = [n for n, sid in zip(names, sids) if sid not in worth], [sid for sid in sids if sid not in worth]
            if not sids:
                continue
            out.add("loose-small", "fail", None, f"from level {level}, small passives that lead to no notable, keystone or jewel socket shown by then or finished next: {', '.join(names)}",
                    "tree data (tools/build_order_check.py)", "-".join(sids))
    else:
        not_run.append("passive order: the file names no class or no passives")
    return finish(path, [], out, not_run)


def only_way(cls: str, ascendancy: str | None, taken: set[int], i: int) -> str:
    """What is taken behind this ascendancy passive and can be had in no other way, or ''."""
    nodes = make_build.tree_data()["nodes"]
    _, _, graph, start = make_build.graphs(nodes, cls, ascendancy)
    if i not in graph:
        return ""
    open_ = tree_path.connected(graph, start, set(graph) - {i} | {start})
    lost = [nodes[j]["name"] for j in sorted(taken & set(graph) - open_ - {i}) if nodes[j].get("isNotable")]
    return ", ".join(lost)


BLASPHEMY_M = 1.0   # metres its support part adds to the base radius of each curse in it: in the gem's data at every level, and PoB leaves it out


def aura_radius(shown: float, area: float) -> float:
    """The real radius of a Blasphemy aura, from what PoB shows for the curse and its area of effect modifier."""
    return shown + BLASPHEMY_M * area ** 0.5


def aura_checks(pob: Pob, name: str, view: dict, main: str, out: Findings) -> None:
    """How far each curse in Blasphemy reaches. Looks at each and back at the main skill, which every later check measures."""
    inside = {g["name"] for group in view["groups"] if group["enabled"] and group["gems"] and group["gems"][0]["name"] == "Blasphemy" for g in group["gems"][1:] if not g["support"]}
    for c in [c for c in pob.costs() if c["curse"] and c["name"] in inside and (c["detail"] or {}).get("radius")] if inside else ():
        real = aura_radius(c["detail"]["radius"], pob.show(c["name"])["base"]["area"])
        out.add("aura-radius", "info", name, f"{c['name']} in Blasphemy reaches about {real:.1f} m by calculation, not the {c['detail']['radius']:.1f} m PoB shows: it leaves out Blasphemy's 1 metre of base radius", "gem data and PoB result", c["name"])
    if inside:
        pob.show(main)


def own_main(pob: Pob, info: dict) -> tuple[dict, str]:
    """(the loadout's numbers seen from its own main skill, the skill PoB stood on before or ""). A file remembers one main skill group by its number for
    all its loadouts, so in another loadout that number can be a skill that isn't even counted there. Then the pressed skill that deals the most is it."""
    counted = sorted(pob.view()["sources"], key=lambda s: -s["dps"] * (s.get("count") or 1))
    was = info["context"]["main_skill"]
    if not counted or was in {s["name"] for s in counted}:
        return info, ""
    top, casts = counted[0]["name"], pob.costs()
    if top == was or not any(c["name"] == top and not c["triggered"] for c in casts) or info["context"].get("minion"):
        return info, ""
    seen = pob.show(top)
    return {**info, "base": seen["base"], "context": seen["context"]}, was


MEASURED_WITH = ("uptime", "custom-modifier", "condition", "mana")   # the reasons a loadout's own checks read while they measure. All others are only weighed afterwards (excuse)
REUSED_FOR = 6 * 3600      # seconds: prices, owned pieces and fights move on in the records, which no fingerprint of a loadout shows


def loadout_mark(path: Path, root: ET.Element, name: str, rest: tuple) -> str:
    """A fingerprint of all that one loadout's own checks read: its tree, gear, skills and settings, how it is played, the reasons that measuring reads, the owner's minimums and the tools.
    Items go in by their text, because their numbers change when a file is written again. rest: what else the caller knows that they depend on."""
    items = {i.get("id"): (i.text or "").strip() for i in root.iter("Item")}
    raw = []
    for tag in ("Spec", "SkillSet", "ItemSet", "ConfigSet"):
        every = list(root.iter(tag))
        for e in [x for x in every if x.get("title") == name] or every:
            e = ET.fromstring(ET.tostring(e))
            e.attrib.pop("id", None)
            for x in e.iter():
                if "itemId" in x.attrib:
                    x.set("itemId", items.get(x.get("itemId"), ""))
                if x.get("source", "").startswith("Item:"):
                    x.set("source", "Item:" + x.get("source").split(":", 2)[2])
            raw.append(ET.tostring(e, encoding="unicode").strip())
    build = {k: v for k, v in next(root.iter("Build")).attrib.items() if k != "viewMode"}
    tools = sorted((f.name, f.stat().st_mtime_ns) for p in ("*.py", "pob/*.lua") for f in Path(__file__).parent.glob(p))
    mine = builds.of(path)     # a draft belongs to no build; moved into its folder it stays as it was, unless the owner asked something of that one build
    bars = sorted(repr(r) for r in builds.bars().values() if r["build"] in (None, mine))
    why = sorted(r for r in receipt.reasons(path).items() if r[0].split("@")[0].split(":")[0] in MEASURED_WITH and ("@" not in r[0] or r[0].endswith("@" + slug(name))))
    return hashlib.sha256(repr((name, raw, build, why, fight_rows.plan_of(path, name), bars, tools, rest)).encode()).hexdigest()[:32]


def check(path: str | Path, loadout: str | None = None, preset: str = "", reuse: bool = False) -> dict:
    """{"build", "ok", "loadouts": measured rows, "findings", "unused_reasons", "not_run", "reused"}. Raises PobError or ValueError.
    reuse: a loadout that is the same as at its last check keeps what that found; what compares loadouts runs every time."""
    path = Path(path)
    if not path.exists():
        raise ValueError(f"no file {path}")
    if path.suffix == ".build":
        return check_planner(path)
    out = Findings()
    tree = tree_path.load_tree()

    root = ET.parse(path).getroot()
    specs = list(root.iter("Spec"))
    active = next((t.get("activeSpec") for t in root.iter("Tree")), None)
    opens_at = specs[int(active) - 1].get("title") if active and active.isdigit() and 0 < int(active) <= len(specs) else None   # the loadout whose main skill was chosen
    claims = {s.get("title"): {int(x) for x in (s.get("nodes") or "").split(",") if x.strip().isdigit()} for s in specs}

    def after(level: float) -> list[set[int]]:
        """The trees of the stages past this level, the next one first."""
        return [claims[t] for t in sorted((t for t in claims if t and (level_in(t) or 0) > level), key=level_in)]

    finished: dict[str, str] = {}            # loadout -> main skill, for those no campaign stage
    worn: list[tuple[str, int, dict]] = []   # what each campaign loadout wears
    dressed: list[tuple[str, int, dict]] = []   # and each later one
    stood: list[tuple[str, int, str]] = []   # every loadout's level and main skill
    tried: list[tuple[str, int, list]] = []  # the owned pieces tried in each loadout
    jewels_at: str | None = None            # the one loadout that every unique jewel is tried on: the first of the last stage
    marks: dict[str, Path] = {}              # loadout -> where what its checks found is kept

    def judge(pob: Pob, info: dict, some: list[str | None], many: bool) -> list[dict]:
        """These loadouts in turn, on one PoB: {"row", "found", and what the checks across loadouts need of each}."""
        done = []
        for name in some:
            if name and (many or level_in(name)):
                info = pob.loadout(name)
            found, title = Findings(), name or "the build"
            if name and many and name != opens_at and not fight_rows.plan_of(path, name):   # a saved plan already says what is pressed (Pob.loadout)
                info, instead = own_main(pob, info)
                if instead:
                    found.add("main-skill", "info", title, f"judged on {info['context']['main_skill']}, its strongest skill in use: the file stands on {instead}, which this loadout doesn't count", "PoB result")
            row = loadout_checks(pob, title, info, build_stages.boss(title, info["context"]["level"], preset), found, path)
            claimed = next(iter(claims.values())) if len(claims) == 1 else claims.get(name, set())
            view = row.pop("_view")
            tree_checks(pob, title, info, view, found, tree, claimed, after(info["context"]["level"]))
            review_checks.weapon_sets(title, view, info["context"]["level"], found)
            review_checks.set_defence(pob, title, view, found)
            one = {"tried": (title, info["context"]["level"] or 999, review_checks.owned(pob, title, info, view, found))}
            aura_checks(pob, title, view, info["context"]["main_skill"], found)
            if name and name == jewels_at:
                review_checks.unique_jewels_(pob, title, info, view, found)
                review_checks.one_more_jewel(pob, title, info, view, found)
            if row["stage"] != "campaign":
                clear_checks(pob, title, info, row, found)
            if (info["context"]["level"] or 999) <= MAPS_LEVEL:
                one["worn"] = title, info["context"]["level"], view
            if row["stage"] != "campaign":
                one["dressed"] = title, info["context"]["level"], view
            one["needs"] = title, info["context"]["level"] or 999, review_checks.wear_levels(pob.describe()["items"] or {})
            one["speed"] = {k: info["base"].get(k) for k in ("move", "move_using")}
            one["stood"] = title, info["context"]["level"] or 999, info["context"]["main_skill"]
            if (info["context"]["level"] or 0) >= ENDGAME_LEVEL and row["stage"] != "campaign":
                one["finished"] = info["context"]["main_skill"]
            done.append({**one, "row": row, "found": found})
            if name in marks:
                marks[name].parent.mkdir(parents=True, exist_ok=True)
                marks[name].write_bytes(pickle.dumps({**done[-1], "found": list(found)}))
        return done

    def helper(some: list[str | None]) -> list[dict]:
        with Pob() as pob:
            return judge(pob, pob.load(path), some, True)

    with Pob() as first:
        info = first.load(path)
        names = first.loadouts()
        if loadout and loadout not in names:
            raise ValueError(f"{path.name} has no loadout '{loadout}'; it has {', '.join(names) or 'none'}")
        # Sets that carry no loadout's name (older files) can't be told apart, so their faults are always listed.
        file_checks(path, out, lambda title: not loadout or title == loadout or title not in names)
        todo = [loadout] if loadout else names or [None]
        jewels_at = next((n for n in names if level_in(n) == max(level_in(x) or 0 for x in names)), None) if max([level_in(x) or 0 for x in names], default=0) >= MAPS_LEVEL else None
        if reuse and len(names) > 1:
            place = Path(__file__).resolve().parent.parent / "local" / "checks"
            marks.update({n: place / f"{loadout_mark(path, root, n, (preset, n == opens_at, n == jewels_at, after(level_in(n) or 999)))}.one" for n in todo if n})
        kept = {n: pickle.loads(f.read_bytes()) for n, f in marks.items() if f.is_file() and time.time() - f.stat().st_mtime < REUSED_FOR}     # files this tool wrote itself
        new = [n for n in todo if n not in kept]
        workers = min(len(new), os.cpu_count() or 1, 4, room())
        if new:
            with ThreadPoolExecutor(workers) as pool:
                others = [pool.submit(helper, new[k::workers]) for k in range(1, workers)]
                parts = [judge(first, info, new[::workers], len(names) > 1)] + [o.result() for o in others]
            kept |= {n: parts[k % workers][k // workers] for k, n in enumerate(new)}
        judged = [kept[n] for n in todo]
        for one in judged:
            tried.append(one["tried"])
            stood.append(one["stood"])
            worn.extend([one["worn"]] if "worn" in one else [])
            dressed.extend([one["dressed"]] if "dressed" in one else [])
            if "finished" in one:
                finished[one["stood"][0]] = one["finished"]
        giving = [(title, later) for title, later in giving_back(path) if not loadout or later == loadout]
        review_checks.respecs(first, path, giving, level_in, out)
        review_checks.gear_changes(worn, out)
        review_checks.bought_twice(dressed, out)
        review_checks.late_gear([one["needs"] for one in judged], out)
        review_checks.walks({one["stood"][0]: one["speed"] for one in judged}, root.findtext("Notes") or "", out)
        review_checks.stage_gaps(stood, root.findtext("Notes") or "", out)
        review_checks.enablers(path, finished, out)
        review_checks.played(path, tried, out)
        for name in receipt.unread_reasons(path):
            out.add("reasons-file", "warn", None, f"{name} isn't read: this build's reasons are in \"{receipt.reasons_file(path).name}\". Rename it", "the files beside the build", name)
        if gone := shared_records.missing():
            out.add("no-owner-data", "warn", None, shared_records.warning(gone).removeprefix("WARNING: "), "tools/shared_records.py")
        planner = ingame_build.rivals(path.parent, ingame_build.base_name(path))
        if len(planner) > 1:
            out.add("planner-files", "fail", None, f"{len(planner)} in-game files for one build, it gets one from its first level to the finished version: "
                    + ", ".join(p.name for p in planner), "the files beside it (tools/ingame_build.py)")
        elif planner and not loadout and names:
            review_checks.planner(first, planner[0], names, level_in, out)
    for one in judged:
        out.extend(one["found"])
    return {**finish(path, [one["row"] for one in judged], out, [], partial=bool(loadout)), "reused": [n for n in todo if n not in new]}


def _kept(path: Path) -> Path:
    """Where this copy keeps what the last check of these very bytes found, its reasons included. Only to save a second run: delete it at any time."""
    return Path(__file__).resolve().parent.parent / "local" / "checks" / (hashlib.sha256((receipt.fingerprint(path) + repr(sorted(receipt.reasons(path).items()))).encode()).hexdigest()[:24] + ".json")


def room() -> int:
    """How many checks of a large build fit into the free memory: each may grow to about 4 GB, and the system stops one that doesn't fit. Linux only; elsewhere no limit."""
    try:
        free = next(int(x.split()[1]) for x in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines() if x.startswith("MemAvailable"))
    except (OSError, StopIteration, ValueError):
        return 4
    return max(1, free // 4_000_000)


def unsettled(path: Path, draft: bool = False) -> list[dict]:
    """What has to be settled in this file before anybody reads it (review_checks.unsettled), or in a draft of one stage. Runs the check, unless these very bytes were just checked by this toolkit."""
    if draft:
        return review_checks.unsettled(check(path, reuse=True)["findings"], review_checks.DRAFT)
    file = _kept(path)
    if file.is_file() and file.stat().st_mtime > max(f.stat().st_mtime for f in Path(__file__).parent.glob("*.py")):
        return json.loads(file.read_text(encoding="utf-8"))
    return remember(path, check(path, reuse=True))


def remember(path: Path, r: dict) -> list[dict]:
    found, file = [{k: f[k] for k in ("id", "level", "loadout", "what")} for f in review_checks.unsettled(r["findings"])], _kept(path)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
    return found


def told(found: list[dict], most: int = 2) -> str:
    """These findings by kind, so that each kind is mended at every stage at once."""
    kinds: dict[str, list[dict]] = {}
    for f in found:
        kinds.setdefault(f["id"].split("@")[0].split(":")[0], []).append(f)
    return "\n".join(f"  {kind}{f', {len(fs)} times' if len(fs) > 1 else ''}:\n" + "\n".join(f"    {f['loadout'] + ': ' if f['loadout'] else ''}{f['what'][:420]}" for f in fs[:most])
                     + (f"\n    and {', '.join(more)}" if (more := [x for x in dict.fromkeys(str(f["loadout"]) for f in fs[most:]) if x not in {str(f["loadout"]) for f in fs[:most]}]) else "") for kind, fs in kinds.items())


def played(x: dict) -> str:
    """What PoB's damage of a loadout doesn't have in it, to stand right behind it."""
    said = x.get("played_out") or {}
    return f" ({fights.beside(said)})" if said.get("leaves_out") else ""


def show(r: dict, everything: bool) -> None:
    for x in r["loadouts"]:
        res = "/".join(str(v) for v in x["resistances"].values())
        print(f"{x['loadout']}: level {x['level']}, {x['dps']:,} DPS{played(x)}, resistances {res}, rarity {x['rarity']}%, mana {x['mana_in']:.0f} in "
              f"{'an unknown amount' if x['mana_out'] is None else format(x['mana_out'], '.0f')} out" + (f", {x['boss']} boss {x['boss_time_s']} s" if x["boss_time_s"] else "")
              + ((f" ({x['fight']['clear']['time_s']} s played out)" if x["fight"]["clear"]["killed"] else " (no kill when played out)") if x.get("fight") else "")
              + (f", survives a {x['chaos_hit_survived']:,} chaos hit" if x["chaos_hit_survived"] else ""))
        if x.get("to_quote_why"):
            print(f"  quote this beside it: {x['dps_to_quote']:,} DPS {x['to_quote_why']}")
        if real := outcomes.at_level(x["level"]):
            print(f"  the owner's real fights, {real}")
        if x.get("buttons"):
            print("  buttons: " + "; ".join(b["skill"] + (f" (cooldown {b['cooldown_s']:g} s)" if b["cooldown_s"] else "") for b in x["buttons"]))
    groups: dict[tuple, list[dict]] = {}
    for f in r["findings"]:
        if everything or f["level"] != "info":
            groups.setdefault((f["level"], f["id"].split("@")[0], bool(f["reason"])), []).append(f)
    for (level, ident, excused), fs in groups.items():
        word = "kept" if excused else level.upper() if level == "fail" else level
        print(f"\n{word} {ident}")
        for f in fs[:4]:
            print(f"  {f['loadout'] + ': ' if f['loadout'] else ''}{f['what']}" + (f"\n    reason: {f['reason']}" if f["reason"] else ""))
        if len(fs) > 4:
            print(f"  and {len(fs) - 4} more loadouts: " + ", ".join(f["loadout"] or "" for f in fs[4:]))
    for ident in r["unused_reasons"]:
        print(f"\nnote: the reason for {ident} matches nothing now and can go")
    for what in r["not_run"]:
        print(f"\nnot run: {what}")
    bad = [f for f in r["findings"] if f["level"] == "fail" and not f["reason"]]
    warns = sum(f["level"] == "warn" and not f["reason"] for f in r["findings"])
    lean = sources.leans_on(r["findings"])
    if lean:
        print("\nrests on, without proof:")
        for f in lean:
            print(f"  {f['loadout'] + ': ' if f['loadout'] else ''}{f['id'].split('@')[0]}: without it {sources.amount(f.get('rests'))}")
    print(f"\n{('CONDITIONAL' if lean else 'OK') if r['ok'] else 'FAIL'}: {r['build']}: {len(bad)} to fix, {warns} to look at")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--boss", default="", choices=sorted(set(juice_boss.PRESETS) - {"no-juice"}), help="judge against this boss instead of each stage's own (tools/build_stages.py)")
    ap.add_argument("--all", action="store_true", help="also show the measured facts (info)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fresh", action="store_true", help="check every loadout again. Without it one that is the same as at its last check in the past six hours keeps what that found")
    a = ap.parse_args()
    try:
        with records.once():
            r = check(a.build, a.loadout, a.boss, reuse=not a.fresh)
    except (PobError, ValueError, ET.ParseError, OSError) as e:
        print(f"could not check {a.build.name}: {e}", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(r, indent=1, ensure_ascii=False))
    else:
        show(r, a.all)
        if r.get("reused"):
            print(f"\nChecked anew: {len(r['loadouts']) - len(r['reused'])} of {len(r['loadouts'])} loadouts. The others are the same as at their last check, so its findings stand here (--fresh checks all).")
        if not a.loadout and not a.boss and Path(a.build).suffix == ".xml" and (found := remember(Path(a.build), r)):
            print(f"\nBEFORE THE FIRST READ, {len(found)} to settle. Rules that hold for every build: mend each kind at every stage at once, or give its reason (one for all stages: the id up to the @). "
                  "Then rebuild once. last_read.py pack waits for these:\n" + told(found, 1))
        job_guide.say("build", "finish")
        print(whats_left.after_check(a.build, r, not a.loadout))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
