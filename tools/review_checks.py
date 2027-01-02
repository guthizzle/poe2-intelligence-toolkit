"""Faults that reviewers found by hand once, as checks of build_check.py, so that they can't come back.

  weapon-sets     two weapon sets in use, one with fewer passives of its own than the other, or both with fewer than they may have: those points are free and left unspent
  full-dps-sets   Full DPS adds up skills that are tied to different weapon sets, so they are never used at once
  owned-better    gear the player owns that clearly beats what is worn (owned_better.py)
  worn-replaced   a build that is being played: what each new piece of its next stage gives over the one the character wears now
  character       a build that is being played, planned without a fresh look at the character: level, tree, what it wears (characters.py)
  respec-order    a campaign stage that gives passives back in no order that keeps the worn gear's attributes (respec_order.py)
  empty-slot      charm slots with no charm, and rune sockets with no rune
  no-recovery     no life comes back but by a pressed flask: no regeneration, no leech, and under a tenth of the damage taken recouped
  short-aura      what works only on enemies in your Presence, or in the circle of a Curse aura, on a build that stands further off or doesn't say where it stands
  rests-on        damage that holds only at one distance, or while stacks are full that a hit takes away
  enablers        an endgame build whose enablers nobody looked at with their payoffs (packages.py)
  owner-bar       what the owner asked of a finished build and it misses, by the build's own numbers and the played-out fight (tools/builds.py bar)
  fires-too-fast  a skill with a limit whose effects need time to go off, held so fast that the limit takes them away first
  charm-slots     more charms worn than there are slots
  set-defence     defensive passives in one weapon set only: the other set's skills are used without them (the owner, 2026-12-30). Effective life with each set in hand
  gear-changes    a campaign that asks for a new belt, amulet or pair of gloves more than twice
  spare-spirit    Spirit that nothing reserves, with room for another skill
  shield-fuel     Mind Over Matter where two plain hits of the boss leave too little mana for the next use of the main skill
  shield-mana     Mind Over Matter while the mana it puts in front of life is a small part of life: a hit then also takes what the next use costs
  late-payoff     a campaign tree whose points pay less than passives that a later stage takes anyway and that are in reach now: road first, payoff later
  stage-gap       levels between two stages with nothing to hold: the next stage's main skill can't be used yet, and no loadout or note says what is
  bought-twice    map stages that buy a piece which the next one replaces, so that money is spent twice
  stages          a skill with stages that PoB counts at fewer than its most, with nothing in the file to say how many
  slow-support    a support that makes the main skill usable less than half as often, such as Hourglass's cooldown
  fed-support     a support that takes Combo, Glory, Rage or Flask charges for every use, which PoB counts as always there
  idle-line       modifiers of worn rares that change no number, or only mana for a skill that costs none
  not-crit-recently  damage that needs no crit in the last 4 s, on a build that crits most of the time
  holds-itself    items whose attribute requirement is met only by their own attributes
  first-hit       effective life before the first hit taken and after it, where they differ
  granted-twice   the same skill given by two passives or items
  idle-support    supports of a skill that counts for damage which change no number but what it costs or needs
  anoint          an amulet without one, or another notable that clearly gives more
  unique-jewels   Megalomaniac, Pale Sovereign's Demand and the other unique jewels with the lines that do most on the last stage, in a jewel's place or a new socket (tools/unique_jewels.py)
  socket-near     a jewel socket in reach where one more of the worn rare jewels pays for its path (tools/unique_jewels.py)
  slow-while-using  the main skill held slows you to under 3/10 of normal speed, or the notes say that you walk while using it and leave out how slowly
  crit-unpaid     passives that pay only on a Critical Hit, on a build that seldom crits and has no passive for the chance
  half-used       passives of which a line waits for something this build doesn't do, such as Combo, a Mark or a charm
  res-runes       resistance runes on a min-maxed stage, and the smallest change to the gear that frees each (tools/res_runes.py)
  dear-rune       a rune of 20 div or more where one of a tenth of its price gives the same numbers in Path of Building
  late-gear       gear that can first be worn near the end of the stage it is planned for
  detour          its price in points, which a reason for keeping it has to state

Each function adds to the findings it is given, and works from PoB's view of a loadout or from the tools above.
"""
from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path

import affix_check
import build_stages
import builds
import db
import characters
import ingame_build
import make_build
import map_speed
import message_check
import obtainable
import owned_better
import pob_facts
import prices
import fight_rows
import res_runes
import respec_order
import small_passives
import tree_path
import upgrades
from pob_headless import Pob, PobError


def weapon_sets(name: str, view: dict, level: int, out) -> None:
    p, worn = view["points"], {i["slot"] for i in view["items"]}
    one, two = p["set1"], p["set2"]
    if one != two and "Weapon 1 Swap" in worn and "Weapon 1" in worn:
        few, n = (1, two - one) if one < two else (2, one - two)
        out.add("weapon-sets", "fail", name, f"weapon set {few} has {n} passive{'s' * (n > 1)} fewer of its own than the other set. What one set takes of its own, the other may take too at no cost, "
                f"so {n} point{'s are' if n > 1 else ' is'} unspent there", "PoB result")
    free = build_stages.quest_points(level) - max(one, two)
    if free > 0 and level >= make_build.CAMPAIGN_DONE and {"Weapon 1", "Weapon 1 Swap"} <= worn:
        out.add("weapon-sets", "fail", name, f"each weapon set may have {free + max(one, two)} passives of its own at no extra cost, and {free} of them a set aren't used: what one set's skill has no use for is taken in both. "
                "Let python tools/tree_sets.py find a tree for each set (--set1 and --set2 say what each is for), or say in a reason what it found", "PoB result", "unused")


def planner(pob: Pob, file: Path, names: list[str], level_of, out) -> None:
    """The in-game file at its last level against the loadouts that can be its finished version."""
    top = max((level_of(n) or 0 for n in names), default=0)
    finished = {}
    for n in names:
        if (level_of(n) or 0) >= min(top, 90):
            pob.loadout(n)
            finished[n] = pob.planner(n)["plan"]
    title, said = ingame_build.outdated(json.loads(file.read_text(encoding="utf-8")), finished)
    if said:
        out.add("planner-stale", "warn", None, f"{file.name} isn't this build any more. Beside '{title}', the nearest loadout: " + "; ".join(said[:6]) + (f" and {len(said) - 6} more" if len(said) > 6 else "")
                + ". Make it again with tools/ingame_build.py", "the two files", "planner")


def set_defence(pob: Pob, name: str, view: dict, out) -> None:
    """Defence that is gone while the other weapon set is out."""
    own = {n: [x for x in view["nodes"] if x.get("weapon_set") == n and not x.get("granted")] for n in (1, 2)}
    if not (own[1] or own[2]):
        return
    life = {n: pob.eval(weapon_set=n)["ehp"] for n in own}
    each = f"effective life {life[1]:,.0f} with set 1 in hand, {life[2]:,.0f} with set 2"
    found = {n: sorted(x["name"] for x in rows if tree_path.defensive(x)) for n, rows in own.items()}
    for n, names in found.items():
        if names:
            count = ", ".join(f"{k} x{names.count(k)}" if names.count(k) > 1 else k for k in dict.fromkeys(names))
            out.add("set-defence", "fail", name, f"{len(names)} defensive passive{'s' * (len(names) > 1)} only in weapon set {n}: {count}. {each}. Skills of set {3 - n} are used without them: take them in the shared tree, "
                    "spend the set's points on what its skill does, or say in a reason why this set alone needs them", "PoB result and tree data", f"set-{n}")
    if not any(found.values()) and abs(life[1] - life[2]) > 0.02 * max(life.values()):
        out.add("set-defence", "info", name, each, "PoB result", "life")


def full_dps(name: str, view: dict, use: dict, lasting, out) -> None:
    """use: Pob.skill_use(). lasting(skill): whether it goes on working while the other set is out, such as a minion or a persistent skill."""
    works: dict[str, set[int]] = {}
    for s in use["skills"]:
        ticked = use["groups"][s["group"] - 1]
        works.setdefault(s["name"], set()).update(n for n in (1, 2) if ticked[f"set{n}"])
    rows = [(s["name"], s["dps"] * (s.get("count") or 1), min(works[s["name"]])) for s in view["sources"] if len(works.get(s["name"], ())) == 1 and s["dps"] > 0 and not lasting(s["name"])]
    if len({n for *_, n in rows}) == 2:
        sums = {n: sum(d for _, d, m in rows if m == n) for n in (1, 2)}
        rest = sum(s["dps"] * (s.get("count") or 1) for s in view["sources"]) - sum(sums.values())
        out.add("full-dps-sets", "fail", name, "Full DPS adds up skills of both weapon sets, and only one set is out at a time: "
                + "; ".join(f"set {n}: {', '.join(x for x, _, m in rows if m == n)}, {sums[n]:,.0f}" for n in (1, 2))
                + f". The number to quote is {max(sums.values()) + rest:,.0f}: tick one set's skills only, or say how long each is used", "PoB result and the file")


def owned(pob: Pob, name: str, info: dict, view: dict, out) -> list[owned_better.Better]:
    """Adds what is owned and clearly better; gives back every owned piece that was tried."""
    found = owned_better.find(pob, info, view, everything=True)
    for b in owned_better.best(found):
        out.add("owned-better", "fail", name, f"the player owns {b.says()}", "PoB result with the owned item in (tools/owned_better.py)", b.slot)
    return found


def played(path: Path, tried: list[tuple[str, int, list[owned_better.Better]]], out) -> None:
    """A build that is being played starts from the character as it stands today. tried: (loadout, its level, the owned pieces tried in it)."""
    for e in builds.playing({builds.of(path)}):
        says, known = characters.starting_point(e.get("cls", ""))
        if not known:
            out.add("character", "warn", "all", f"this build is being played, and a plan starts from the character: {says}", "tools/characters.py")
        who = characters.of_class(e.get("cls", "").rpartition(",")[2].strip())
        ahead = [t for t in tried if who and t[1] >= who["level"]]
        if ahead and (gone := owned_better.replaced(min(ahead, key=lambda t: t[1])[2], who["name"])):
            stage = min(ahead, key=lambda t: t[1])[0]
            out.add("worn-replaced", "warn", stage, f"{who['name']} wears {len(gone)} pieces this stage replaces. Keep each that will do, and say what the others cost. Kept one at a time: "
                    + "; ".join(b.says() for b in gone), "PoB result with the worn item in (tools/owned_better.py)")


def respecs(pob: Pob, path: Path, pairs: list[tuple[str, str]], level_of, out) -> None:
    """pairs: (stage, the stage after it that gives passives back)."""
    for was, to in pairs:
        try:
            p = respec_order.plan(pob, path, to, path, was, level_of(to))
        except respec_order.NoOrder as e:
            out.add("respec-order", "fail", to, f"from '{was}': {e}", "tools/respec_order.py")
            continue
        except PobError as e:
            out.add("respec-order", "warn", to, f"from '{was}', the order can't be worked out: {e}", "tools/respec_order.py")
            continue
        if p.faults:
            out.add("respec-order", "fail", to, f"from '{was}', no order keeps the worn gear's attributes: " + "; ".join(p.faults[:3]), "PoB result after each step (tools/respec_order.py)")
        elif p.gear:
            out.add("respec-order", "info", to, f"from '{was}', {p.gear}", "PoB result after each step (tools/respec_order.py)")


def detour_price(on: small_passives.OnBuild, spared: int) -> tuple[str, str]:
    """(what the spared points would buy, in words, what a reason for keeping the longer way has to say)."""
    bar, cluster = small_passives.best_cluster(on.scores, on.tree, on.offers())
    said = f"costs {spared} point{'s' * (spared != 1)}"
    return f"keeping it {said}" + (f", worth about {spared * bar:.1f}% damage at the {bar:.1f} a point the best cluster in reach gives ({on.big(cluster)})" if cluster and bar > 0 else ""), said


UNSET = 20             # where PoB puts the enemy when a build sets no distance
NEAR, FAR = 35, 90      # PoB's distances to the enemy that are tried beside the build's own: 3.5 m, a boss that comes to you, and 9 m
SHARE = 0.10            # of the damage: less than this isn't worth a line
STACKS = {"multiplierTailwind": "Tailwind, all of which one hit removes"}   # settings a build loses at once, against the way it loses them


def left_empty(name: str, view: dict, base: dict, out) -> None:
    worn = {i["slot"] for i in view["items"]}
    if (free := int(base.get("charm_slots") or 0) - sum(s.startswith("Charm") for s in worn)) > 0:
        out.add("empty-slot", "warn", name, f"{free} charm slot{'s' * (free > 1)} of the belt empty: a charm answers a Freeze, Bleeding or another ailment without a button", "PoB result", "charms")
    if base.get("third_ring") and "Ring 3" not in worn:
        out.add("empty-slot", "warn", name, "the passives give a third ring slot and nothing is worn in it (Ring 3)", "PoB result", "Ring 3")
    if hollow := sorted(f"{n['id']}" for n in view.get("nodes") or [] if n["type"] == "Socket" and f"Jewel {n['id']}" not in worn):
        out.add("empty-slot", "warn", name, f"{len(hollow)} jewel socket{'s' * (len(hollow) > 1)} taken in the tree and left empty: {', '.join(hollow)}. Put a jewel in, or take the points back", "PoB result", "jewels")
    bare = {i["slot"]: i.get("sockets") for i in view["items"] if not i["slot"].startswith("Jewel") and i.get("can_socket")
            and (not i.get("sockets") or sum(r not in (None, "", "None") for r in i.get("runes") or []) < i["sockets"])}
    if bare:
        out.add("empty-slot", "warn", name, "no rune where one fits: " + ", ".join(f"{slot} ({'an empty socket' if n else 'no socket made yet'})" for slot, n in sorted(bare.items())), "PoB result", "runes")


RECOUP = re.compile(r"^(\d+(?:\.\d+)?)% of (?:Damage|Hit Damage|Damage from Hits) taken Recouped as Life$", re.I)
RECOUPED = 10.0          # percent of the damage taken: less than this isn't a way to live, our choice


def no_recovery(name: str, base: dict, lines: list[dict], out) -> None:
    """`lines`: charge_budget.lines_of."""
    back = sum(float(m[1]) for r in lines if (m := RECOUP.match(r["line"])))
    if base["life_regen"] <= 0 and base["life_leech"] <= 0 and base["life"] > 1 and back < RECOUPED:
        out.add("no-recovery", "warn", name, "life comes back only from a pressed flask: regeneration and leech are both 0"
                + (f", and {back:g}% of the damage taken comes back as life" if back else "") + ". A lone boss gives no kills either", "PoB result")


PRESENT = re.compile(r"\b(?:enem(?:y|ies)|targets?)\b[^.]{0,20}\bin your Presence\b", re.I)
CIRCLE = re.compile(r"^Curse radius is (\d+(?:\.\d+)?) metres?$", re.I)
WIDER = re.compile(r"^(?:Socketed|Supported) Skills have \+(\d+(?:\.\d+)?) metres? to base radius$", re.I)
LARGER = re.compile(r"^Supported (?:Curse )?Skills have (\d+(?:\.\d+)?)% increased Area of Effect$", re.I)


def short_aura(name: str, lines: list[dict], base: dict, settings: list[dict], out) -> None:
    """What PoB counts on the enemy from any distance and the game only near you. `lines`: charge_budget.lines_of; `settings`: pob.settings()."""
    at = next((float(s.get("value") or 0) for s in settings if s["var"] == "enemyDistance"), 0.0) / 10
    reach = {f"{r['from']} (\"{r['line']}\")": base["presence"] for r in lines if PRESENT.search(r["line"])}
    for group in {tuple(r["inside"]) for r in lines if r.get("gem") and "Blasphemy" in r.get("inside", ())}:
        mine = [r["line"] for r in lines if r.get("gem") and tuple(r["inside"]) == group]
        add, more = (sum(float(m[1]) for x in mine if (m := p.match(x))) for p in (WIDER, LARGER))
        if circle := next((float(m[1]) for x in mine if (m := CIRCLE.match(x))), 0):
            reach[" + ".join(group)] = (circle + add) * math.sqrt(1 + more / 100)
    short = {what: r for what, r in reach.items() if not at or round(r, 1) < at}
    if short:
        out.add("short-aura", "warn", name, "; ".join(f"{what} reaches {r:.1f} m" for what, r in short.items()) + ". PoB counts it at any distance. "
                + (f"The file has the enemy {at:g} m away" if at else "The file doesn't say how far away the enemy stands (PoB leaves its own 20, 2 m, out of the file: write 19 when that is really where it is played)")
                + ": set enemyDistance to where the main skill is really used from, and bring that, or the reach, in line", "PoB result and the lines", "reach")


def rests_on(pob: Pob, name: str, base: dict, out) -> None:
    """Damage at other distances, and without the stacks that one hit takes."""
    if base["dps"] <= 0:
        return
    say = lambda m: f"{m['dps'] / base['dps'] - 1:+.0%}"
    known = {s["var"]: s for s in pob.settings()}
    at = float((known.get("enemyDistance") or {}).get("value") or 0) or UNSET
    tried = {d: pob.with_settings({"enemyDistance": d}) for d in (NEAR, FAR) if d != at}
    worse = {d: m for d, m in tried.items() if m["dps"] < (1 - SHARE) * base["dps"]}
    if worse:
        out.add("rests-on", "warn", name, f"the damage is for an enemy {at / 10:g} m away: " + ", ".join(f"{say(m)} at {d / 10:g} m" for d, m in worse.items()) + ". Say where to stand, or count the distance you really keep",
                "PoB result", "distance")
    for var, what in STACKS.items():
        if float((known.get(var) or {}).get("value") or 0) > 0:
            m = pob.with_settings({var: 0})
            if m["dps"] < (1 - SHARE / 2) * base["dps"] or m["ehp"] < (1 - SHARE) * base["ehp"]:
                out.add("rests-on", "info", name, f"counts {float(known[var]['value']):g} stacks of {what}: {say(m)} damage and {m['ehp']:,.0f} effective life without", "PoB result", var)


def enablers(path: Path, late: dict[str, str], out) -> None:
    """One warning for the whole build, and only when it has a finished loadout: a campaign stage never asks for it. late: {loadout: its main skill}."""
    if not late or (saved := fight_rows.looks(path)) is None:
        return
    looks = [r for r in saved if r["skill"] in late.values()]
    if not looks:
        out.add("enablers", "warn", None, "nobody looked at this build's enablers: what brings a state about (Surrounded, Shocked, Low Life ...) counts nothing until it is tried with what it switches on. "
                f"A minute: python tools/packages.py rank \"{path}\" --loadout \"{next(iter(late))}\"", "the package_look table")
    elif (best := max(looks, key=lambda r: r["at"]))["unproven"]:
        out.add("enablers", "info", None, f"the best enabler at the last look was {best['best']}, {best['gain']:+.0%} damage with its state at {best['share']:.0%} of the fight, which is {best['unproven']}", "the package_look table", "best")


def too_fast(name: str, parts: list[dict], out) -> None:
    """A skill with so many effects at once that each needs its time to go off: with the button held a new one pushes the oldest out (keyword/limit), so none goes off when a full
    set is fired in less than that time. PoB and the played-out fight count the best pace, which a held button doesn't keep."""
    for r in parts:
        most = r.get("burst_uses") or (int(r["limit"] / max(1, r["projectiles"])) if r.get("limit") else 0)
        each, needs = r.get("held_cast") or r.get("cast") or 0.0, r.get("detonation") or 0.0
        if r.get("minion") or r.get("triggered") or not (r.get("counted") and most and each and needs) or most * each >= needs * 0.999:
            continue
        out.add("fires-too-fast", "fail", name, f"with {r['name']} held, {most:g} uses take {most * each:.2f} s, and each needs {needs:.2f} s to go off: the limit takes the oldest away first, so almost none does. "
                f"The damage told is that of a player who waits {needs - most * each:.2f} s after every {most:g}. Slow it until it holds ({1 - most * each / needs:.0%} less attack speed; speed above that gives nothing), "
                "or say in the reply, the notes and the in-game file when to let go", "keyword/limit and PoB's rate (tools/pob/server.lua)", r["name"])


def charm_slots(name: str, view: dict, base: dict, out) -> None:
    """More charms than the belt and the rest give slots for: PoB leaves the last ones out, and the game can't wear them."""
    worn, slots = sum(i["slot"].startswith("Charm") for i in view["items"]), base.get("charm_slots")
    if slots is not None and worn > slots:
        out.add("charm-slots", "fail", name, f"wears {worn} charms, but has {slots:g} charm slots: the last ones do nothing and can't be put on. Take them out, or find the slot", "PoB result")


def under_bar(name: str, base: dict, out, build: str | None = None, speed: float | None = None, fight: float | None = None, low: float | None = None) -> None:
    """The owner's minimums for best gear and for any finished build, beside what this one has. fight: its average over a played-out boss fight, which counts where there is one:
    a build was handed over on PoB's 10.4M that played out at 9.9M, and every reader failed it. low: the same fight on the low reading of what nobody has measured."""
    has = {("effective life", ""): base["ehp"], ("item rarity", ""): base["rarity"], ("damage", "half a mirror"): fight or base["dps"]}
    if speed:
        has["travel speed", ""] = speed
    asked = builds.least("damage", "half a mirror", build)
    if low and asked and low < asked <= (fight or base["dps"]):
        out.add("on-a-guess", "warn", name, f"the damage asked for is there only on the middle reading of something nobody has measured: {low:,.0f} of {asked:,.0f} on the low one (python tools/fights.py play names it). "
                "Raise the damage until the low reading holds, or settle the rule first", "tools/fights.py")
    miss = [f"{what} {has[what, gear]:,.{0 if has[what, gear] >= 100 else 1}f} of {bar:,.0f}" + (f" (asked for on {gear})" if gear else "") for what, gear in has if (bar := builds.least(what, gear, build)) and has[what, gear] < bar]
    if miss:
        out.add("owner-bar", "warn", name, "under what the owner asked of a finished build: " + "; ".join(miss) + ". Say so with the result, and what makes up for it"
                + (f". Damage is the average of the played-out fight (tools/fights.py); PoB shows {base['dps']:,.0f}" if fight else ""), "tools/builds.py bar")


def gear_changes(worn: list[tuple[str, int, dict]], out) -> None:
    """worn: (loadout, level, PoB's view) of the campaign's loadouts. A slot worn anew at every stage is gear to find again and again during a run."""
    names: dict[str, dict[str, None]] = {}
    for _, _, view in sorted(worn, key=lambda w: w[1]):
        for i in view["items"]:
            if i["slot"] in ONE_SET:
                names.setdefault(i["slot"], {})["\n".join(i["lines"])] = None
    if many := [f"{slot} {len(seen)} times" for slot, seen in names.items() if len(seen) > CHANGES]:
        out.add("gear-changes", "warn", None, f"over the campaign it wears another {', another '.join(many)}. The owner wants few gear changes in a run (2026-12-28): one piece worn early and kept", "the file's items")


ONE_SET, CHANGES = ("Gloves", "Belt", "Amulet"), 2        # slots the owner named, and how many pieces of one a run may take: our reading of "few"
UPKEEP = re.compile(r"^(req_|mana_cost|life_cost)")      # what a support costs: a change here alone is no gain
BETTER_ANOINT = math.log(1.10)                            # as much as 10% more damage: our choice, so that a near tie is no finding


STANDING = {     # what holds for every build, so the maker settles it at every stage before anybody reads it: mended, or a reason in the reasons file (last_read.py pack)
    "points", "rewards", "empty-support", "empty-slot", "spare-spirit", "shield-mana", "shield-fuel", "late-payoff", "stage-gap", "bought-twice", "gear-changes", "stage-names", "weapon-sets", "rings", "anoint", "unique-jewels", "socket-near",
    "short-aura", "costly-or-narrow", "planner-stale", "swap-key", "banner-set", "owner-bar", "slow-while-using", "crit-unpaid", "half-used", "late-gear", "slack-branches", "clear", "res-runes", "dear-rune"}
DRAFT = STANDING - {     # the same for a draft of one stage, which a reader sees before the others are made: without what needs the other stages, and with what a reader of an idea asks first
    "points", "rewards", "late-payoff", "stage-gap", "bought-twice", "gear-changes", "stage-names", "planner-stale", "late-gear", "costly-or-narrow"} | {"no-recovery", "idle-passive", "on-a-guess"}
SHOWN = {"empty-support"}   # a reader sees the skill's label and never the reasons file, so a reason there settles nothing
MOST_SKILLS = 9          # skill gems that fit in the skill panel
AURA = 30                # the least Spirit that buys another skill: most persistent buffs ask 30
SHIELD = 0.5             # mana under this share of life takes too little of a hit to be a shield: our choice
LATE_PAY = 15.0          # percent of damage that moving points now would give before it is worth saying: our choice
SOON = 8                 # points to such a passive, its way counted
TWO = 2                  # hits in a row before you get away: our choice
SHIELDS = re.compile(r"^Mind Over Matter$")


def unsettled(findings: list[dict], rules: set[str] | frozenset = frozenset(STANDING)) -> list[dict]:
    """The findings that stop a first read: every open fault, and every open warning about a standing rule."""
    def standing(f: dict) -> bool:
        ident = f["id"].split("@")[0]
        return ident in rules or ident.split(":")[0] in rules
    return [f for f in findings if (not f["reason"] or f["id"].split("@")[0] in SHOWN) and (f["level"] == "fail" or f["level"] == "warn" and standing(f))]


def spare_spirit(name: str, view: dict, base: dict, out) -> None:
    left, used = base["spirit_unreserved"], sum(1 for g in view["groups"] if g["enabled"] and not g.get("source") and any(x["enabled"] and not x["support"] for x in g["gems"]))
    if left >= AURA and used < MOST_SKILLS:
        out.add("spare-spirit", "warn", name, f"{left:.0f} Spirit is left over and {used} of {MOST_SKILLS} skills are in use: put in a persistent buff that fits, or say what was tried", "PoB result")


def shield_mana(name: str, view: dict, base: dict, out, plain_hit: float = 0.0, cost: float = 0.0) -> None:
    """plain_hit: the plain physical hit of the boss of this stage, before this build takes less of it. cost: Mana of one use of the main skill."""
    keystone = next((n["name"] for n in view["nodes"] if SHIELDS.match(n["name"])), None)
    if keystone and base["mana_unreserved"] < SHIELD * base["life"]:
        out.add("shield-mana", "warn", name, f"{keystone} puts {base['mana_unreserved']:.0f} mana in front of {base['life']:.0f} life: it takes little of a hit, and that hit takes the mana of the next uses with it. "
                "Take it at the stage whose gear brings the mana, or say what a hit leaves to go on with", "PoB result")
    if keystone and plain_hit and cost and base.get("phys_max_hit"):
        pool = base["life"] + base["es"] + base["ward"] + base["mana_unreserved"]
        left = base["mana_unreserved"] - TWO * plain_hit / base["phys_max_hit"] * pool
        if left < cost:
            out.add("shield-fuel", "warn", name, f"{keystone}: two plain hits of this stage's boss one after the other leave {max(left, 0):.0f} of {base['mana_unreserved']:.0f} mana, and the next use costs {cost:.0f}. Defence and damage go together. "
                    "Give the body a layer that isn't mana, or the skill another way to pay", "PoB result and tools/juice_boss.py")


def late_payoff(on: small_passives.OnBuild, later: set[int], name: str, out) -> None:
    """later: every passive of the stages after this one. Only those are offered, so the trees still only add."""
    offers = [fits for group in on.offers(SOON) if (fits := [s for s in group if s <= later])]
    weak, better = on.weakest([[s for s in group if not any(SHIELDS.match(on.nodes[i].get("name") or "") for i in s)] for group in offers])
    if not weak:
        return
    least, branch, end = weak[0]
    free, gain, take = len(branch), 0.0, []
    for worth, s in better:
        if len(s) <= free and worth > max(least, 0) * 2:
            free, gain = free - len(s), gain + len(s) * (worth - max(least, 0))
            take.append(f"{on.big(s)} ({len(s)} points, {worth:.1f} each)")
    if gain >= LATE_PAY:
        out.add("late-payoff", "warn", name, f"the {len(branch)} points to {tree_path.view(on.nodes[end]).get('name', end)} give {least:.1f} each here, and a later stage takes passives in reach that give more now: {', '.join(take)}, "
                f"about {gain:.0f}% more damage. Order the trees by what pays at each stage", "PoB result (tools/small_passives.py)", str(end))


def first_level(skill: str) -> int:
    """The character level at which a skill's gem can first be had: its tier is the lowest gem level it is made at (items/gem-sources). 0 when no table says."""
    s, tier = pob_facts.skill(skill), int((obtainable.gem_index().get(skill.lower()) or {}).get("tier") or 0)
    return next((int(r["needs"]) for r in (s["levels"] if s else ()) if r["level"] == max(tier, 1) and r["needs"] is not None), 0)


def stage_gaps(stood: list[tuple[str, int, str]], notes: str, out) -> None:
    """stood: (loadout, level, main skill) of every loadout. What a player holds between two of them, and before the first."""
    stood = sorted(stood, key=lambda x: x[1])
    if not stood or len(stood) < 2:
        return
    if 10 <= stood[0][1] <= 40 and not re.search(r"\blevel 1\b", notes, re.I):
        out.add("stage-gap", "warn", None, f"the first stage is what level {stood[0][1]} looks like, and the PoB notes don't say what to hold and wear from level 1: say it level by level", "the file's notes", "start")
    for (_, low, before), (name, high, skill) in zip(stood, stood[1:]):
        at = first_level(skill)
        if skill != before and low + GAP < at <= high:
            out.add("stage-gap", "warn", name, f"it plays {skill}, which can be used from level {at} only, and the stage before is made for level {low}: levels {low + 1} to {at - 1} have no gear, gems or damage. "
                    f"Make a loadout for level {at - 1}", "PoB skill data")


def bought_twice(dressed: list[tuple[str, int, dict]], out) -> None:
    """dressed: (loadout, level, PoB's view) of the loadouts for maps. What one of them buys and a later one replaces."""
    dressed = sorted(dressed, key=lambda x: x[1])
    swaps = []
    for (one, low, was), (two, high, now) in zip(dressed, dressed[1:]):
        if low == high:       # two versions of one stage
            continue
        a, b = ({i["slot"]: (i["name"], frozenset(re.sub(r"\^(?:x[0-9A-Fa-f]{6}|\d)", "", x) for x in i["lines"])) for i in v["items"] if not i["slot"].startswith(("Flask", "Charm"))} for v in (was, now))
        if new := [f"{slot} ({b[slot][0].split(',')[0]})" for slot in sorted(a) if slot in b and a[slot] != b[slot]]:
            swaps.append(f"{one} to {two}: {', '.join(new)}")
    if swaps:
        out.add("bought-twice", "warn", None, f"pieces bought for one map stage and replaced at the next. {'; '.join(swaps)}. Plan backwards from the last stage: buy its pieces once, in the order of what each gives for its price, and "
                "let an early stage wear only what is cheap or stays. The reason says what the replaced ones cost together", "the file's items")


GAP = 2                  # levels that a stage may end before the next one's skill


def stages(name: str, use: dict, out) -> None:
    """use: pob.skill_use()."""
    for s in use["skills"]:
        n = s.get("stages")
        if n and not n["set"] and n["at"] < n["most"]:
            out.add("stages", "warn", name, f"{s['name']} is counted at {n['at']:g} of {n['most']:g} stages, because the file doesn't say how many: set its stages in PoB to what you let go at", "PoB skill data", s["name"])


def idle_supports(pob: Pob, name: str, groups: list[dict], base: dict, out) -> None:
    """groups: pob.describe()'s. Takes each support out of the skills that count for damage. One that works in any copy of its skill isn't idle."""
    idle: dict[tuple[str, str], bool] = {}
    slow = {}
    for g in groups:
        if not g["enabled"] or not (g.get("main") or g.get("full_dps")):
            continue
        head = next((x["name"] for x in g["gems"] if x["enabled"] and not x["support"]), "?")
        for n, x in enumerate(g["gems"], 1):
            if x["enabled"] and x["support"] and idle.get((head, x["name"]), True):
                m = pob.swap(gems=[{"group": g["index"], "index": n, "remove": True}])
                if g.get("main") and 0 < 2 * base.get("speed", 0) < m.get("speed", 0):
                    slow[head, x["name"]] = m["speed"]
                idle[head, x["name"]] = not any(isinstance(v, (int, float)) and not UPKEEP.match(k) and abs(v - (m.get(k) or 0)) > 1e-6 * max(1.0, abs(v)) for k, v in base.items())
    for (head, support), speed in sorted(slow.items()):
        out.add("slow-support", "warn", name, f"{support} lets {head} be used {base['speed']:.2f} times a second instead of {speed:.2f}: fine for one big hit on a boss, not for a skill that also clears", "PoB result without it", support)
    for head, support in sorted(idle):
        if takes := obtainable.fed_by(support):
            out.add("fed-support", "warn", name, f"{support} in {head} takes {takes}, and PoB counts it as always there: say what supplies that, and how often, or take another", "gem text (tools/obtainable.py)", support)
    for (head, support), dead in sorted(idle.items()):
        if dead:
            out.add("idle-support", "warn", name, f"{support} in {head} changes no number PoB counts, only what the skill costs. If its worth is one PoB can't see, say which; else its place is free", "PoB result without it", support)


PURSE = {"mana", "mana_regen", "mana_unreserved", "mana_leech"}    # worth nothing to a main skill that costs no mana


def free_places(raw: str, slot: str, mods: list[dict]) -> int:
    """How many more modifiers a planned rare can hold. 0 for a real one: copied from the game, a saved listing, or corrupted."""
    if re.search(r"^(Unique ID:|Corrupted$|Listed )", raw, re.M):
        return 0
    more = sum(int(n) for n in re.findall(r"^(?:\{[^}]*\})*([+-]\d+) (?:Prefix|Suffix) Modifiers? allowed", raw, re.M))
    return max(0, (4 if slot.startswith("Jewel") else 6) + more - len(mods))


def idle_lines(pob: Pob, name: str, items: dict[str, str], base: dict, out) -> None:
    """Takes each modifier off each worn rare: one that moves no number, or only mana where the main skill costs none, wastes its place. items: pob.describe()'s."""
    import gear_search   # it loads much that only this needs
    unread = {(u["where"].partition(":")[0], u["line"]) for u in pob.unread() if u["kind"] == "item"}
    free = base.get("mana_cost", 0) <= 0 and base.get("mana_cost_ps", 0) <= 0
    dead: dict[str, list[str]] = {}
    blind = []      # PoB reads these but has no number for what they do
    empty = []
    for slot, raw in sorted(items.items()):
        got = gear_search.worn_mods(raw) if slot in gear_search.RARE or slot.startswith("Jewel ") else None
        lines, _, mods = got or ([], "", [])
        if got and (n := free_places(raw, slot, mods)):
            empty.append(f"{slot} ({n})")
        for mod in mods:
            said = [re.sub(r"\{[^}]*\}", "", lines[i]) for i in mod["lines"]]
            if any((slot, x) in unread for x in said):
                continue
            try:
                m = pob.swap(items=[{"slot": slot, "raw": "\n".join(x for i, x in enumerate(lines) if i not in mod["lines"])}])
            except PobError as e:
                if "a jewel with a radius" not in str(e):
                    raise
                break   # PoB can't take a line off a jewel that changes the passives around it, so its lines aren't judged
            moved = {k for k, v in base.items() if isinstance(v, (int, float)) and abs(v - (m.get(k) or 0)) > 1e-6 * max(1.0, abs(v))}
            if not moved - (PURSE if free else set()):
                if any("Impale" in x for x in said):
                    blind.append(f"{slot}: {' / '.join(said)}")
                else:
                    dead.setdefault(slot, []).append(" / ".join(said))
    if dead:
        out.add("idle-line", "warn", name, "modifiers that change no number this build uses: " + "; ".join(f"{slot}: {', '.join(x)}" for slot, x in dead.items())
                + ". Another line in their place costs nothing. If one's worth is one PoB can't see, say which", "PoB result without each line", "gear")
    if empty:
        out.add("free-affix", "warn", name, f"rares with room for more modifiers, and how many: {', '.join(empty)}. An open place on an item still to be bought or made costs little to fill: "
                "tools/gear_tune.py says with what", "modifiers counted on each item", "gear")
    if blind:
        out.add("idle-line", "info", name, "PoB has no number for Impales, so judge these by tools/fight_average.py: " + "; ".join(blind), "PoB result without each line", "impales")


CRITS = 0.5          # our choice: from this chance of a crit within 4 s on, "haven't dealt a Critical Hit Recently" is mostly untrue


def no_catalyst(pob: Pob, name: str, items: dict[str, str], base: dict, out) -> None:
    """A ring or amulet without catalyst quality [crafting/currency]: cheap, and it raises every modifier of its kind."""
    for slot, raw in items.items():
        if slot not in ("Amulet", "Ring 1", "Ring 2", "Ring 3") or affix_check.catalyst_of(raw) or not base["dps"]:
            continue
        got = []
        for kind, better in affix_check.catalysed(raw).items():
            m = pob.swap(items=[{"slot": slot, "raw": better}])
            got.append((m["dps"] / base["dps"] - 1, m["ehp"] / base["ehp"] - 1, kind))
        dps, ehp, kind = max(got, key=lambda g: g[0] + g[1], default=(0, 0, ""))
        if dps + ehp > 0.01:
            out.add("no-catalyst", "warn", name, f"the {slot} has no catalyst quality: {kind} Catalysts give {dps:+.1%} damage and {ehp:+.1%} effective life. "
                    f'In a plan: "catalyst": "{kind}"', "PoB result with the quality on")


def never_crit(pob: Pob, name: str, base: dict, out) -> None:
    """Damage from "if you haven't dealt a Critical Hit Recently" on a build that crits most of the time. From nine times in ten on, tools/pob/server.lua leaves it out itself."""
    import uptimes
    often = 1 - (1 - min(1.0, base["crit"] / 100)) ** (base.get("speed", 0) * uptimes.RECENTLY)
    if often < CRITS or base["dps"] <= 0 or any(s["var"] == "conditionCritRecently" and s["value"] for s in pob.settings()):
        return
    lost = 1 - pob.with_settings({"conditionCritRecently": True})["dps"] / base["dps"]
    if lost > 0.01:
        out.add("not-crit-recently", "warn", name, f"{lost:.0%} of the damage needs no Critical Hit in the last 4 s, and this build has one in that time {often:.0%} of the time. "
                "Tick \"Have you Crit Recently\" (conditionCritRecently) and choose by that number", "PoB result with the setting on")


SLOW = 0.29              # our choice: under this share of normal speed you as good as stand still (a crossbow's own 70% penalty leaves 30%)


def while_using(base: dict, skill: str = "the main skill") -> str:
    """How fast you walk while the main skill is held, in words. PoB gives nothing for a skill that can't be used on the move."""
    share = base.get("move_using") or 0
    return f"{share:.0%} of normal speed, about {map_speed.RUN * base.get('move', 1) * share:.1f} m/s, while {skill} is held" if share else f"you stand still while using {skill}"


def slow_while_using(name: str, skill: str, base: dict, out) -> None:
    share, said = base.get("move_using") or 0, while_using(base, skill)
    if 0 < share < SLOW:
        out.add("slow-while-using", "warn", name, f"{said}: in play you stand still to attack, and everything that reaches you hits. Take out what slows you more, or say how this is played", "PoB result")
    else:
        out.add("slow-while-using", "info", name, said, "PoB result")


def walks(speeds: dict[str, dict], notes: str, out) -> None:
    """The notes' own claim against the slowest loadout."""
    said = message_check.walks_said(notes)
    if said and speeds and (slowest := min(speeds, key=lambda n: speeds[n].get("move_using") or 0)) and (speeds[slowest].get("move_using") or 0) < 0.5:
        out.add("slow-while-using", "fail", None, f"the notes say \"{said}\", and leave out how slowly. {slowest}: {while_using(speeds[slowest])}", "the notes against PoB", "notes")


SELDOM = 35              # our choice: percent chance to crit under which passives for what a crit does wait for their chance first
CRIT_PAYS = re.compile(r"Critical Damage Bonus|Critical Hits? (?:deal|have|inflict|ignore|with)|dealt a Critical Hit|when you .*Critical", re.I)
CRIT_CHANCE = re.compile(r"increased (?:\w+ )*Critical Hit Chance|to (?:\w+ )*Critical Hit Chance", re.I)


def crit_unpaid(pob: Pob, name: str, view: dict, base: dict, out) -> None:
    """Passives for what a Critical Hit does, without one for how often there is one."""
    nodes = [n for n in view["nodes"] if n.get("stats")]
    pays = [n for n in nodes if any(CRIT_PAYS.search(s) for s in n["stats"])]
    if len(pays) < 2 or base["dps"] <= 0 or base["crit"] >= SELDOM or any(CRIT_CHANCE.search(s) for n in nodes for s in n["stats"]):
        return
    chance, always = (pob.with_settings({"customMods": x})["dps"] / base["dps"] - 1 for x in ("10% increased Critical Hit Chance", "10% increased Damage"))
    each = [(n["name"], 1 - pob.eval(remove=[n["id"]])["dps"] / base["dps"]) for n in pays]
    poor = [x for x in each if x[1] < max(chance, always)]
    shown = ", ".join(dict.fromkeys(f"{n} {v:.1%}" for n, v in sorted(poor or each, key=lambda x: x[1])))
    said = f"{base['crit']:.0f}% of hits are critical, {len(pays)} passives pay only on those, and no passive raises that chance. 10% increased Critical Hit Chance would give {chance:.1%} damage, 10% increased Damage {always:.1%}. "
    if len(poor) > 1:
        out.add("crit-unpaid", "warn", name, f"{said}{len(poor)} of them give less: {shown}. Get the chance first (weapon base, tree), or put the points in damage that always counts", "PoB results without each")
    else:
        out.add("crit-unpaid", "info", name, f"{said}They still pay for themselves: {shown}", "PoB results without each")


WAITS = re.compile(r"\b(?:if|while|when|whenever|per|against|for each|for every|during|consumed?)\b|\bCombo\b|\bMark(?:ed|s)?\b|\bCharms?\b|\bRage\b|\bWarcr|\bMinions?\b|\bCompanions?\b|\bTotems?\b", re.I)
HALVES = 3               # our choice: so many of them are a tree made of halves


def half_used(pob: Pob, name: str, view: dict, out) -> None:
    """Passives with one line that works and one that waits for what the build doesn't do. Each waiting line is typed in once more: it waits still when no number moves."""
    plain = pob.with_settings({"customMods": ""})
    moves: dict[str, bool] = {}

    def idle(line: str) -> bool:
        if line not in moves:
            m = pob.with_settings({"customMods": line})
            moves[line] = any(isinstance(v, (int, float)) and abs(m.get(k, 0) - v) > 1e-6 * max(1, abs(v)) for k, v in plain.items())
        return not moves[line]
    found = {}
    for n in view["nodes"]:
        lines = n.get("stats") or []
        if len(lines) > 1 and n["type"] != "Keystone" and (wait := [x for x in lines if re.search(r"\d", x) and WAITS.search(x) and idle(x)]) and len(wait) < len(lines):
            found.setdefault(n["name"], wait[0])
    if found:
        out.add("half-used", "warn" if len(found) >= HALVES else "info", name, f"{len(found)} passives are kept for a part of their text. These lines wait for something and change no number: "
                + "; ".join(f"{k} (\"{v}\")" for k, v in found.items()) + ". For each: say what in the build sets it off, or try a passive that counts in full", "PoB results with each line once more")


def wear_levels(items: dict[str, str]) -> dict[str, int]:
    return {slot: int(m.group(1)) for slot, raw in items.items() if (m := re.search(r"^LevelReq: (\d+)", raw, re.M))}


LATE_PART, BAND = 0.25, 10      # our choice: the last quarter of a stage that lasts at least so many levels


def late_gear(needs: list[tuple[str, int, dict[str, int]]], out) -> None:
    for name, level, wants in needs:
        stage = build_stages.of(name, level)
        end = min(stage.to_level, level) if level > stage.from_level else stage.to_level
        late = {s: n for s, n in wants.items() if n > end - LATE_PART * (end - stage.from_level)}
        if end - stage.from_level >= BAND and (len(late) > 1 or "Weapon 1" in late):
            out.add("late-gear", "warn", name, f"{', '.join(f'{s} (level {n})' for s, n in sorted(late.items(), key=lambda x: x[1]))} can't be worn for most of levels {stage.from_level} to {end}. "
                    f"Plan gear that fits earlier (gear_search.py --slot-ilvl \"{max(late, key=late.get)}={stage.from_level + (end - stage.from_level) // 2}\"), or say in the notes what is worn until then", "the items' level requirements")


def runes_for_caps(pob: Pob, name: str, items: dict[str, str], base: dict, level: int, out) -> None:
    """Resistance runes in the best gear: the owner wants those sockets for defences, and one only where nothing else keeps the caps (2027-01-01)."""
    if not res_runes.minmaxed(name, level):
        return
    found = res_runes.free(pob, items, base, level)
    if swaps := [res_runes.told(f) for f in found if f.instead]:
        out.add("res-runes", "warn", name, f"resistance runes that the caps don't need, each with the smallest change that frees its socket, one on top of the other: {'; '.join(swaps)}. "
                "Make the change, or say for each what it would cost and why it stays", "PoB result with each change", "gear")
    if stuck := [res_runes.told(f) for f in found if not f.instead]:
        out.add("res-runes", "info", name, f"{'; '.join(stuck)}. Say so with the result", "PoB result with every suffix tried", "needed")


DEAR_RUNE = 20.0     # divines from which a rune has to show what it does
SAME_WORTH = 0.005   # of damage and effective life


def grants_of(rune: str) -> str:
    return next(iter(db.game().execute("select grants from socketable where name = ?", (rune,))), ("",))[0] or ""


def dear_runes(pob: Pob, name: str, items: dict[str, str], base: dict, level: int, out) -> None:
    """A dear rune where a cheap one does as much: a delivered plan had one of 221 divines where an idol of 0.7 gave the same damage (2027-01-01)."""
    import gear_search   # it loads much that only this needs
    book, found = prices.Book(), []
    unread = {(u["where"].partition(":")[0], u["line"]) for u in pob.unread() if u["kind"] == "item"}
    cost = lru_cache(None)(lambda rune: (obtainable.rune_price(book, rune) or (None,))[0])
    worn = {slot: affix_check.sockets_of(raw) for slot, raw in items.items()}
    for slot, runes in sorted(worn.items()):
        dear = {r: p for r in runes if r != "None" and (p := cost(r)) and p >= DEAR_RUNE}
        row = gear_search.Rares(82).bases.get(upgrades.base_of(items[slot])) if dear else None
        for rune, paid in dear.items() if row else ():
            if any(where == slot and line in grants_of(rune) for where, line in unread):
                continue     # Path of Building has no number for what it does
            i = runes.index(rune)
            taken = {r for s, rs in worn.items() for j, r in enumerate(rs) if (s, j) != (slot, i)}
            tries = []
            for new in gear_search.rune_names(row, level):
                if (p := cost(new)) is None or p > paid / 10 or new in gear_search.limits() and new in taken:
                    continue
                try:
                    tries.append((new, p, pob.socket_item(items[slot], [*runes[:i], new, *runes[i + 1:]])["raw"]))
                except PobError:
                    continue
            got = pob.swap_all([{"items": [{"slot": slot, "raw": raw}]} for _, _, raw in tries])
            good = [(m, new, p) for m, (new, p, _) in zip(got, tries) if not isinstance(m, PobError) and res_runes.keeps(m, base)
                    and all(m[k] >= base[k] * (1 - SAME_WORTH) for k in ("dps", "ehp", "move"))]
            if good:
                m, new, p = max(good, key=lambda x: (res_runes.worth(x[0]), -x[2]))
                found.append(f"{slot}: {rune}, '{grants_of(rune)}' (about {paid:,.0f} div) > {new} ({p:.2g} div), damage {m['dps'] / max(base['dps'], 1) - 1:+.1%}, effective life {m['ehp'] / max(base['ehp'], 1) - 1:+.1%}")
    if found:
        out.add("dear-rune", "warn", name, f"cheap runes give the same numbers or better: {'; '.join(found)}. Take the cheap one, or say what the dear one does that Path of Building has no number for", "PoB result and saved prices", "gear")


def first_hit(name: str, base: dict, out) -> None:
    """Effective life that changes with the first hit taken. Every tool counts the worse of the two."""
    a, b = base.get("ehp_unhit", 0), base.get("ehp_hit", 0)
    if a and b and abs(a - b) > 0.02 * max(a, b):
        out.add("first-hit", "info", name, f"effective life is {a:,.0f} before the first hit and {b:,.0f} for the 4 s after one; the lower counts everywhere", "PoB result with Hit Recently off and on")


ATTRIBUTES = {"Strength": "str", "Dexterity": "dex", "Intelligence": "int"}
OWN = re.compile(r"\b(?:Strength|Dexterity|Intelligence|all Attributes|Attributes)\b", re.I)


def holds_itself(pob: Pob, name: str, items: dict[str, str], base: dict, out) -> None:
    """Items whose attribute requirement is met only by the attributes on them: they can't be put on without help from elsewhere."""
    for slot, raw in sorted(items.items()):
        lines = raw.split("\n")
        own = [x for x in lines if OWN.search(x) and "Requirement" not in x and re.search(r"\d", x)]
        if not own or slot.startswith("Jewel "):      # a jewel asks for none, and PoB can't swap one with a radius
            continue
        less, off = pob.swap(items=[{"slot": slot, "raw": "\n".join(x for x in lines if x not in own)}]), None
        short = {a: less[f"req_{k}"] - less[k] for a, k in ATTRIBUTES.items() if less[f"req_{k}"] > less[k] and base[f"req_{k}"] <= base[k]}
        if short:   # is it this item that asks for so much, or another one it helps?
            off = pob.swap(items=[{"slot": slot, "raw": ""}])
            short = {a: x for a, x in short.items() if off[f"req_{ATTRIBUTES[a]}"] < less[f"req_{ATTRIBUTES[a]}"]}
        if short:
            out.add("holds-itself", "warn", name, f"{slot} meets its own requirement only with the attributes on it: {', '.join(f'{x:.0f} {a} short' for a, x in short.items())} without them. "
                    "To put it on the character needs those from elsewhere: turn attribute passives, or wear another piece for that moment", "PoB result without its attribute lines", slot)


PRESENCE = re.compile(r"\bin your Presence\b", re.I)
FAR = 0.1            # our choice: the share of the damage from which standing too far away is worth a warning
FRAIL = 40           # our choice: a resistance of the minions below this is named


def minions(pob: Pob, name: str, view: dict, items: dict[str, str], base: dict, out) -> None:
    """A build whose damage comes from minions or beasts: culling only the character has, what is lost when they stand outside your Presence,
    and how frail they are. items: pob.describe()'s."""
    if not base.get("minion_life"):
        return
    if base["cull_dps"] > 0 and base["dps"]:
        out.add("minion-cull", "info", name, f"PoB's own Full DPS is {base['cull_dps'] / base['dps']:.0%} higher: it gives the character's Culling Strike to the minions' hits, "
                "which don't have it. Every number here leaves that out", "PoB result")
    far = [n["id"] for n in view["nodes"] if any(PRESENCE.search(x) for x in n["stats"] or [])]
    less = [{"slot": slot, "raw": "\n".join(x for x in raw.splitlines() if not PRESENCE.search(x))} for slot, raw in items.items() if PRESENCE.search(raw) and not re.search(r"^Radius:", raw, re.M)]   # PoB can't change a jewel with a radius in place
    if (far or less) and base["dps"]:
        lost = 1 - pob.swap(items=less, remove=far)["dps"] / base["dps"]
        if lost > 0.01:
            out.add("presence", "warn" if lost >= FAR else "info", name, f"{lost:.0%} of the damage needs the minions within your Presence, {base['presence']:.1f} m around you: "
                    "further away they lose it. Say where the build stands on bosses and packs", "PoB result without those lines")
    weak = [f"{k} {base[f'minion_{k}_res']:.0f}%" for k in ("fire", "cold", "lightning", "chaos") if base[f"minion_{k}_res"] < FRAIL]
    out.add("minion-life", "warn" if weak else "info", name, f"the main skill's minions have {base['minion_life']:,.0f} life, {base['minion_ehp']:,.0f} effective"
            + (f", and little resistance: {', '.join(weak)}. Say what keeps them alive on a juiced boss, or what their death costs" if weak else ""), "PoB result")


def granted_twice(name: str, view: dict, out) -> None:
    """The same skill from two places, such as a wand and an ascendancy passive: one of them is wasted."""
    by: dict[str, list[str]] = {}
    for g in view["groups"]:
        head = next((x["name"] for x in g["gems"] if x.get("enabled") and not x.get("support")), None)
        if g["enabled"] and g.get("source") and head:
            node = re.match(r"Tree:(\d+)", g["source"])
            by.setdefault(head, []).append(next((n["name"] for n in view["nodes"] if node and n["id"] == int(node[1])), None) or g.get("slot") or "an item")
    for skill, places in sorted(by.items()):
        if len(set(places)) > 1:
            out.add("granted-twice", "warn", name, f"{skill} is given by {' and by '.join(sorted(set(places)))}: one is enough, so the other's place can hold something else", "the file", skill)


def unique_jewels_(pob: Pob, name: str, info: dict, view: dict, out) -> None:
    """Every unique jewel on this loadout: one finding for each that clearly gives more than the jewel it replaces, or than the points of a new socket."""
    import unique_jewels   # it loads much that only this needs
    for jewel, (said, _) in unique_jewels.answer_for(pob, info, view).items():
        out.add("unique-jewels", "warn", name, f"{jewel}: {said}. Put one in, or say why none goes in: its price, or what its lines do that Path of Building doesn't count", "PoB result (tools/unique_jewels.py), saved listings",
                re.sub(r"[^a-z]+", "-", jewel.lower()).strip("-"))


def one_more_jewel(pob: Pob, name: str, info: dict, view: dict, out) -> None:
    """A jewel socket close by that the tree search never fills, as it moves passives and not jewels."""
    import unique_jewels
    if more := unique_jewels.one_more(pob, info, view):
        out.add("socket-near", "warn", name, f"{more[0]}. Take it, or say why not", "PoB result (tools/unique_jewels.py)")


def anoint(pob: Pob, name: str, view: dict, amulet: str, base: dict, out) -> None:
    """The amulet's notable against every other that has a recipe. amulet: the item's text."""
    if not amulet or base["dps"] <= 0:
        return
    import gear_search   # it loads much that only this needs
    has = re.search(r"^.*Allocates (.+)$", amulet, re.M)
    if not has:
        if not re.search(r"^Rarity: UNIQUE", amulet, re.M):
            out.add("anoint", "warn", name, "the amulet has no anointment: any notable with a recipe can go on it", "the file")
        return
    nodes, taken = tree_path.load_tree(), {n["id"] for n in view["nodes"]}
    may, cut = gear_search.anointable(), tree_path.flask_only(nodes, "")
    for said in re.findall(r"^\S*\{enchant\}\S*Allocates (.+)$", amulet, re.M):
        if may and said.strip() not in may:
            out.add("anoint", "fail", name, f"the amulet allocates {said.strip()}, which has no recipe: nobody can anoint it. Take another notable", "game data (the anointing recipes)", "recipe")
    bare = re.sub(r"^(Implicits: )(\d+)", lambda m: f"{m[1]}{int(m[2]) - 1}", amulet.replace(has[0] + "\n", ""), count=1, flags=re.M)
    own = upgrades.worth(base, pob.swap(items=[{"slot": "Amulet", "raw": bare}]))
    need = {"chaos": base["chaos_res"], "rarity": min(base["rarity"], 100), "recovery": 0.0}
    ids = [i for i in tree_path.main_graph(nodes) if nodes[i].get("isNotable") and nodes[i]["name"] in may and i not in taken and i not in cut]
    tried = [(upgrades.worth(m, base) - own, i, m) for i, m in zip(ids, pob.eval_all([{"add": [i]} for i in ids]))]
    best = sorted((x for x in tried if x[0] >= BETTER_ANOINT and not upgrades.broken(x[2], base, need)), key=lambda x: -x[0])[:3]
    if best:
        out.add("anoint", "warn", name, f"{re.sub(r'{.*?}', '', has[1])} on the amulet is worth {math.expm1(own):.0%} here, and others give more: "
                + ", ".join(f"{tree_path.view(nodes[i])['name']} ({math.expm1(gain + own):.0%})" for gain, i, _ in best) + ". If its worth is one PoB can't see, say which",
                "PoB result; damage, effective life and speed weighed as gear_search.py does", "amulet")
