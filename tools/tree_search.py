"""The shared passive tree search behind `tree_weights.py optimise` (roadmap 2.9).

It starts from a build's own tree, or from nothing, and spends a point budget on whatever is worth most as a whole:

  wide look   PoB measures what every passive does alone, thousands of whole trees are compared on those numbers
              (`tree_rough.py`), PoB judges the best few, and the winner is measured anew until nothing better comes out
  bites       give back the weakest 3 to 12 points and grow again, PoB judging every step
  clusters    buy a whole cluster, or two that may pay together, with the way there, and pay with the weakest branches
  singles     let in small passives that give more a point on their own than any whole cluster in reach (`small_passives.judge`)

Every other step plans in whole clusters: a small passive is taken with the notable, keystone or jewel socket it leads to, or to close
a ring inside such a cluster, and what a cut leaves leading nowhere goes with it (`closed`). One that `singles` let in may end a branch
too, and is judged again on the finished tree: filler goes back. Points that buy nothing worth them stay unspent; in a stage they begin
the way to the next cluster of the stage after it. A second way to what the tree already reaches is given back (`prune`).

It ends when none of the four helps or the time is up. A change stays only when PoB scores it better. PoB measures on every core.

It never uses passives another ascendancy unlocks (tree_path.locked), mastery pictures or another class's start, and
never touches weapon set passives or passives whose work PoB doesn't show (curse duration, charms): those stay as they are
and are named in the result. With `free_sockets` a jewel may move to another socket, or be left out when no socket's way pays. A tree only counts when resistances, chaos resistance, Spirit,
gear requirements and mana are no worse than the build needs, and it keeps 90% of its effective life (see `shortfall`).

The result is written into a copy of the build, loaded again in PoB, and refused when PoB drops a passive or shows other
numbers than the search did.
"""
from __future__ import annotations

import getpass
import hashlib
import json
import math
import os
import random
import re
import tempfile
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import SimpleQueue
from typing import NamedTuple

import aims as wishes
import build_xml
import db
import mana_fix
import metrics
import small_passives
import tree_path as tp
import tree_rough
from pob_headless import Pob, PobError
from situations import SITUATIONS

RES = ("fire_res", "cold_res", "lightning_res")
ATTRIBUTES = ("str", "dex", "int")
NAMES = {"str": "Strength", "dex": "Dexterity", "int": "Intelligence"}
GIVES = re.compile(r"^\+(\d+) to (all Attributes|(Strength|Dexterity|Intelligence)(?: and (Strength|Dexterity|Intelligence))?)$")
ATTRIBUTE_GAIN = 5     # what one attribute passive gives
CRITS_OFTEN = 30       # critical hit chance from which "Crit Recently" is always true
RAGE = (re.compile(r"^multiplierRage$"), re.compile(r"\bgain \d+ rage\b(?! when hit by)|\bgain rage on\b", re.I), "a source of Rage")   # as build_check.SUPPLY's rows, for a count of Rage typed in
LIFE_FLOOR = 0.9       # a tree may cost this share of the effective life it had, no more
LOSS_WEIGHT = 0.5       # and for a percent of the life it has now, when no goal is given: life is no budget to spend on a little damage
GOAL_WEIGHT = 1.2       # points of score for a percent of effective life while the build is short of its goal
BOLT = re.compile(r"^(?:\+?([\d.]+)% surpassing chance to|skills) fire an additional projectile$", re.I)
# Numbers besides damage and effective life. Not every build cares about them, so they are shown before and after, and
# count only when `also` says what 1% more of one is worth in points of score (1% damage is 1).
ALSO = {"move": "movement speed", "area": "area of effect", "speed": "uses a second", "duration": "skill duration", "crit": "critical hit chance",
        "life": "life", "es": "energy shield", "armour": "armour", "evasion": "evasion", "phys_max_hit": "largest physical hit survived",
        "stun_threshold": "stun threshold", "ailment_threshold": "ailment threshold", "mana_unreserved": "mana to spend",
        "mana_regen": "mana back a second", "life_regen": "life back a second", "rarity": "item rarity",
        "minion_ehp": "effective life of the main skill's minions"}
HEATS = (1.0, 3.0, 0.4, 6.0)   # how freely each process of a wide look wanders
CLUSTER_REACH = 18     # the most points one cluster and the way to it may cost
BEAM = 6               # clusters after which a second one is tried
HOPS, FAR_ENOUGH = 8, 8   # how many runners-up are looked from, and in how many passives they must differ
LESSONS = 1             # how often one look tries again with what PoB said about its first trees
BIG_STEP = 3.0          # points of score
ONLY_ATTRIBUTES = re.compile(r"[+-]?\d+%?(?: (?:increased|reduced))? (?:to )?(?:any Attribute|all Attributes|Strength|Dexterity|Intelligence|Attributes)(?: and (?:Strength|Dexterity|Intelligence))?", re.I)
PACK = 16               # passives expected to do nothing that PoB is asked about at once
IDLE = 0.02            # points of score below which a passive at the end of a branch does nothing
LOOK = 1.0             # seconds that whole trees are compared in one wide look
SOON = 8.0             # seconds below which no look around fits
TRAVEL = 0.15           # points of score an attribute passive costs: of two trees as good, the one with shorter ways
OTHER_SKILL = 0.5      # what 1% more damage of a skill outside Full DPS is worth, when the build links supports to it
WORTH_A_LOOK = 0.25    # such a skill counts from this share of the main skill's hit or damage a second
CLOSE = 2.5            # metres of reach from which a skill also hits what isn't close
# What PoB counts in full although the build may not get it. Such passives aren't taken unless they are allowed by name.
FROM_MANA = re.compile(r"damage is taken from mana before life", re.I)
WITHIN = re.compile(r"(?:on targets|(?<!Stun Buildup )against enemies|per enemy) within 2 ?m(?:etres)?\b", re.I)
STRONGER = re.compile(r"\d+% (increased|reduced|more|less)")
SUMMONED = {"companion", "minion", "totem", "banner", "warcry", "offering", "herald"}   # there only when a gem or an item brings it
MARKED = re.compile(r"enemies you mark|marked enem|your mark skills|\bmark skills have|consuming a mark|of marks\b", re.I)
CHARGE = re.compile(r"\b(frenzy|power|endurance)(?=[^.\n]*\bcharges?\b)", re.I)
FRESH = re.compile(r"(?:targets|enemies) that are not poisoned", re.I)
DRAINS = re.compile(r"^lose [\d.]+% of (?:maximum |your )*life\b", re.I)
NO_DOT = re.compile(r"you deal no damage over time", re.I)
NO_MANA = re.compile(r"you have no mana", re.I)
KNOCKS = re.compile(r"chance to knock (?:back|enemies back)|^knocks back", re.I)
INCREASED = re.compile(r"(?:increased|reduced) (?!critical)[^\n]*damage", re.I)
HOLD_PER = 3.0         # points of score for each percent a line to hold falls short
HOLD_AT_ALL = 0.5      # and for falling short at all
MOST_WAITING = 12      # passives tried at each step for a setting that is off, the nearest first
MOST_POINTS = 16       # and the points its group of passives may cost
WORTH_SAYING = 1.0     # points of score a passive must gain by a setting to be told of
STARTS = 2             # climbs from an empty tree beside the one from the tree that was given
JEWEL = 5.0            # points of score a jewel is guessed to bring before PoB has said so
CROWDED = 50.0         # and for each jewel socket beyond the jewels there are: more than any jewel gives
OVER = 6.0             # and for each passive beyond what two weapon sets may differ in
LAST = 1.0             # seconds kept to mend a shortfall
MEASURED_SMALLS = 40   # rings inside clusters already taken that are tried in one round
CUT = 8                # the longest branch one cut may take although fewer points are asked for


def build_text(view: dict) -> str:
    import build_check  # here because it imports this module's neighbours
    return build_check.everything(view)


def look_at_the_cost(pob: Pob, info: dict, others: list[Pob] = ()) -> dict:
    """When the damage comes from a triggered skill PoB charges nothing for it: look at the skill that is cast instead,
    so that a tree's mana cost counts. Full DPS stays the same; where it doesn't, the build is left as it was.
    others: PoBs with the same build open, which help."""
    if info["base"]["mana_cost_ps"] or info["base"]["life_cost_ps"]:
        return info
    casts = [c for c in pob.costs(others) if not c["triggered"] and c["mana_ps"]]
    if not casts:
        return info
    skill = max(casts, key=lambda c: (c["limit"], c["mana_ps"]))["name"]
    seen = pob.show(skill)
    if abs(seen["base"]["dps"] - info["base"]["dps"]) <= 0.001 * info["base"]["dps"]:
        return {**info, "base": seen["base"]}
    pob.show(info["context"]["main_skill"])
    return info


def lessons(said: list[tuple[dict[int, int], float]], shy: float = 1.0) -> dict[int, float]:
    """What each passive is worth beyond the sums, from trees that PoB scored differently: least squares, held near nothing by `shy`.
    said: (passives a tree has more, 1, or less, -1, than the one looked from; by how much PoB scored it higher than the sums did)."""
    where: dict[int, list[tuple[int, int]]] = {}
    for row, (change, _) in enumerate(said):
        for i, sign in change.items():
            where.setdefault(i, []).append((row, sign))
    left, out = [d for _, d in said], dict.fromkeys(where, 0.0)
    for _ in range(30):
        for i, rows in where.items():
            old = out[i]
            out[i] = sum(sign * (left[row] + sign * old) for row, sign in rows) / (len(rows) + shy)
            for row, sign in rows:
                left[row] -= sign * (out[i] - old)
    return out


def out_of_reach(nodes: dict, ids, view: dict, many: bool = False) -> dict[int, str]:
    """Passives this build gets nothing from, or pays life for that PoB doesn't show: {id: why}. `view` is Pob.view().

    Every line has to rest on what the build lacks: a passive with one more line that works stays in. many: the goal is about packs."""
    import build_check
    text = "\n".join([line for line in build_check.supplies(view).split("\n") if not STRONGER.search(line)]
                     + [line for n in view["nodes"] for line in n["stats"] or [] if "Grants Skill" in line])
    no_mark = not re.search(r"\bmarks?\b", text, re.I)
    lacks = {what.split()[-2].lower() for _, want, what in build_check.SUPPLY[:3] if not build_check.source_of(view, want)}
    out = {}
    for i in ids:
        lines = [x for x in tp.stats(nodes[i]) if not GIVES.match(x.strip())]
        charges = [{k.lower() for k in CHARGE.findall(x)} for x in lines]
        if not lines:
            continue
        if (no_mark or many) and all(MARKED.search(x) for x in lines):
            out[i] = "no skill of this build marks an enemy" if no_mark else "a mark is on one enemy, and this goal is about clearing many"
        elif all(kinds and kinds <= lacks for kinds in charges) and not any(want.search(". ".join(lines)) for _, want, _ in build_check.SUPPLY[:3]):
            out[i] = f"nothing in this build gains {' or '.join(sorted(k.capitalize() for k in set.union(*charges)))} Charges"
        elif all(FRESH.search(x) for x in lines):
            out[i] = "it only works on an enemy that isn't poisoned yet, and PoB counts it for every hit"
        elif any(DRAINS.search(x.strip()) for x in lines):
            out[i] = "it takes life at every use, which PoB doesn't show"
    return out


class Workers:
    """The same loadout open in several PoB processes; measures spreads trees over them and remembers the answers."""

    def __init__(self, path: Path, loadout: str | None, level: int | None = None, n: int | None = None, skill: str = ""):
        """skill: look at this one instead of the build's main skill, for a goal that is about it alone."""
        n = n or min(os.cpu_count() or 1, 8)
        self.skill = skill

        def look(pob: Pob, info: dict, others: list[Pob] = ()) -> dict:
            if skill and skill != info["context"]["main_skill"]:
                return {**info, **{k: v for k, v in pob.show(skill).items() if k in ("base", "context")}}
            return look_at_the_cost(pob, info, others)

        def start(_=0):
            pob = Pob()
            info = pob.load(path)
            return pob, pob.loadout(loadout, level) if loadout else info

        self.pool = ThreadPoolExecutor(n + 1)
        self._tree = self.pool.submit(tp.load_tree)   # read while PoB opens the build
        first, self.info = start()
        helpers: list[Pob] = []
        try:
            helpers = [first.twin() for _ in range(n - 1)]
            self.info = look(first, self.info, helpers)
            self.pobs = [first, *(first.twin() for _ in range(n - 1))]   # new ones, which look at that skill too
        except PobError:                      # not on this system: open the build in each
            others = self.pool.map(start, range(n - 1))
            self.info = look(first, self.info)
            self.pobs = [first, *(p for p, info in others if look(p, info))]
        finally:
            for p in helpers:
                p.close()
        self._casts: list[dict] | None = None
        self.free = SimpleQueue()
        for p in self.pobs:
            self.free.put(p)
        self.view = self.pobs[0].view()
        self.alloc = {n["id"] for n in self.view["nodes"] if not n.get("granted")}
        self.skills: list[str] = []           # other skills whose damage is in every answer
        self.aims = wishes.Aims()             # every answer has the goal's value as "goal"
        self.seen: dict[tuple, dict] = {}
        self.pace = 0.0                       # seconds one new tree takes, all processes together

    def _one(self, asked: tuple) -> dict:
        tree, picks = asked
        pob, new = self.free.get(), dict(picks)
        try:
            return self._with_skills(pob.eval(add=sorted(tree - self.alloc - set(new)), remove=sorted(self.scope - tree | self.alloc & set(new)), picks=[{"id": i, "to": NAMES[a]} for i, a in picks]))
        finally:
            self.free.put(pob)

    def _with_skills(self, m: dict) -> dict:
        rows = m.get("skills") or {}
        return {**m, "goal": self.aims.value(m), **{f"damage of {name}": hurts(rows.get(name)) for name in self.skills}}

    def tree(self) -> dict[int, dict]:
        """The passive tree's data, a fresh one each time."""
        read, self._tree = self._tree, None
        return read.result() if read else tp.load_tree()

    def casts(self) -> list[dict]:
        """What each skill costs on the tree as it was opened (Pob.costs), asked once."""
        if self._casts is None:
            self._casts = self.pobs[0].costs(self.pobs[1:])
        return self._casts

    def inert(self) -> list[dict]:
        return self.pobs[0].inert(self.pobs[1:])["nodes"]

    def other_skills(self) -> dict[str, float]:
        """The skills PoB's Full DPS leaves out although the build links supports to them and they hit hard: {name: damage}."""
        pob = self.pobs[0]
        counted = {s["name"] for s in self.view["sources"]} | {self.info["context"]["main_skill"]}
        linked = {g["name"] for group in pob.describe()["groups"] if group["enabled"] and any(x.get("support") for x in group["gems"])
                  for g in group["gems"] if not g.get("support")}
        names = [c["name"] for c in self.casts() if not c["triggered"] and c["name"] in linked - counted]
        main = self.info["context"]["main_skill"]
        pob.watch([*names, main])
        rows = pob.eval().get("skills") or {}
        self.reach_m = (rows.get(main) or {}).get("radius", 0.0)
        least = WORTH_A_LOOK * hurts(rows.get(main))
        return {n: d for n in dict.fromkeys(names) if (d := hurts(rows.get(n))) > max(least, 0)}

    def watch(self, names: list[str], aims: wishes.Aims | None = None) -> dict:
        """From here on every answer has "damage of <name>" for these skills too, and "goal". The build's own numbers with them."""
        self.skills, self.seen, self.aims = list(names), {}, aims or wishes.Aims()
        asked = [*names, *self.aims.skills]
        for pob in self.pobs:
            pob.watch(asked)
        more = self._with_skills({**self.info["base"], **({"skills": self.pobs[0].eval().get("skills")} if asked else {})})
        self.info = {**self.info, "base": more}
        return more

    def measure(self, trees: list[set[int]], scope: set[int], picks=lambda tree: {}) -> list[dict]:
        """picks: what the new attribute passives of a tree give, {passive: "str"}. PoB's numbers with these passives taken, and those of `scope` (the build's own) that aren't among them given back."""
        self.scope = scope
        keys = [(frozenset(t), tuple(sorted(picks(t).items()))) for t in trees]
        new = [k for k in dict.fromkeys(keys) if k not in self.seen]
        began = time.time()
        self.seen.update(zip(new, self.pool.map(self._one, new)))
        metrics.count(trees=len(new))
        if len(new) >= 20:
            self.pace = (time.time() - began) / len(new)
        return [self.seen[k] for k in keys]

    def close(self) -> None:
        for p in self.pobs:
            p.close()
        self.pool.shutdown()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def hurts(row: dict | None) -> float:
    """A skill's damage a second, or that of one hit where PoB shows no rate."""
    return (row["hit_dps"] + row["dot_dps"] or row["hit"]) if row else 0.0


def pct(new: float, old: float) -> float:
    return 100 * (new / old - 1) if old else 0.0


class Search:
    def __init__(self, workers: Workers, estimator, points: int | None = None, reach: int = 7, ehp_weight: float = 0.3,
                 shortlist: int = 40, keep: list[str] | None = None, from_nothing: bool = False, seed: int = 1, say=lambda line: None,
                 log=None, value: dict[str, float] | None = None, inside: set[int] | None = None,
                 life_floor: float = LIFE_FLOOR, bolts: bool = False, life_goal: float = 0.0, extra_mana: float = 0.0, extra_life: float = 0.0,
                 ban: list[str] | None = None, free_sockets: bool = False, jewels: Spread | None = None, must: set[int] = frozenset(),
                 also: dict[str, float] | None = None, free_res: bool = False,
                 skills: dict[str, float] | None = None, allow: list[str] | None = None, aims: wishes.Aims | None = None,
                 beside: tuple[set[int], int] | None = None, given: dict[int, str] | None = None, strict_skills: bool = True, refund: float = 0.0, bought: set[int] | None = None, same_defence: bool = False):
        """aims: what stays, what is never taken, the goal and the lines to hold (tools/aims.py).
        strict_skills: refuse a name in `skills` that deals no damage outside Full DPS here.
        beside: (the tree of the other weapon set, how many passives may differ from it): see `apart`.
        same_defence: defensive passives stay as in that other tree, so that both sets have them. One that --keep names is free.
        refund: points of score each passive of the build costs that is given back, so that a character in play only changes what pays.
        bought: the passives that cost a refund, when the character has others than the build this search starts from.
        given: the attribute some attribute passives have to give, as they do in the other weapon set.
        value: what 1% more of an effect PoB doesn't count is worth in points of score, by the effect's words.
        inside: use only these passives (a stage of a bigger tree).
        life_floor: the least effective life a tree may have, as a share of what the build has now.
        skills: what 1% more damage of a skill outside Full DPS is worth, {name: score}; None finds them and counts OTHER_SKILL for each.
        allow: take passives with these words although PoB may count more than they do (see `_mirages`).
        life_goal: the effective life to aim for: until there each percent counts GOAL_WEIGHT more, past it no more than ehp_weight.
                   Without one, a percent less than the build has now costs LOSS_WEIGHT, unless the goal names ehp: then the goal alone weighs it.
        extra_mana, extra_life: mana and life a second it may count on that PoB doesn't show, such as a flask's.
        must: passives the tree has to hold, such as those of the stage before it.
        also: what 1% more of a number in ALSO is worth in points of score; those left out don't count.
        free_res: resistances may fall, for a campaign that doesn't cap them; what that costs in effective life still counts.
        ban: never take a passive whose name or text holds one of these.
        free_sockets: a jewel socket may go too, path and all, when its points are worth more elsewhere. One whose jewel has a radius stays.
        jewels: the empty sockets a jewel may move to, with what is tried there (`spread_jewels`).
        bolts: every bolt of a crossbow shot hits the same enemy. PoB counts one, so extra ones are valued here."""
        self.life_floor, self.bolts, self.life_goal, self.extra_mana, self.extra_life = life_floor, 0.0, life_goal, extra_mana, extra_life
        if bolts:
            self.bolts = max((c["projectiles"] for c in workers.casts() if c["crossbow"]), default=0.0)
            if not self.bolts:
                raise PobError("this loadout fires no crossbow bolts, so there are none to count")
        self.w, self.est, self.reach, self.ehp_weight, self.shortlist, self.say, self.log = workers, estimator, reach, ehp_weight, shortlist, say, log
        self.rng, self.value = random.Random(seed), {k.lower(): v for k, v in (value or {}).items()}
        self.free_res = free_res
        self.aims, self.other, self.given = aims or wishes.Aims(), beside, given or {}
        if self.aims.of_life():
            self.ehp_weight = 0.0
        found = workers.other_skills()
        for name in set(skills or {}) - set(found) if strict_skills else ():
            raise PobError(f"no skill {name!r} with supports deals damage outside Full DPS here" + (f"; there is {', '.join(found)}" if found else ""))
        self.skills = {name: worth for name in found if (worth := (skills or {}).get(name, 0 if self.aims.own_goal else OTHER_SKILL))}   # a goal says itself which skills count
        self.base = workers.watch(list(self.skills), self.aims)
        self.aims.check(self.base, workers.pobs[0].view().get("custom") if self.aims.own_goal else ())
        self.also = dict(also or {})
        if unknown := set(also or {}) - set(ALSO):
            raise PobError(f"can't weigh {sorted(unknown)}; it can weigh {', '.join(ALSO)}")
        self.nodes = workers.tree()
        tp.seen_as(workers.info["context"]["class"], workers.info["context"].get("ascendancy"))
        self.graph = tp.main_graph(self.nodes, workers.alloc)
        self.cls = workers.info["context"]["class"]
        self.start = next(i for i, n in self.nodes.items() if isinstance(n, dict) and self.cls in tp._vals(n.get("classesStart")))
        free = {i for i in workers.alloc if self.nodes.get(i, {}).get("isFreeAllocate") or not self.graph.get(i)}
        mine = {i for i in workers.alloc if i in self.graph and i != self.start} - free
        seen = {n["id"]: n for n in workers.view["nodes"]}
        sets = {i for i in mine if seen[i].get("weapon_set")}
        # Passives another ascendancy unlocks aren't in the graph. A build that has them can't be played, so they go.
        self.wrong = tp.locked(self.nodes, workers.alloc) & workers.alloc - sets
        says = {i: " ".join([str(tp.view(self.nodes[i]).get("name", "")), *tp.stats(self.nodes[i])]) for i in self.graph}
        never = wishes.Aims(ban=[f"passive: {text}" for text in ban or []] + [w.said for w in self.aims.ban if w.kind == "passive"])
        banned = {i for i, text in says.items() if never.names_passive(i, text, ban=True)} - sets
        must = {i for i in must if self.graph.get(i) and i != self.start and not self.nodes[i].get("isFreeAllocate")} - sets | (mine - sets if "" in self.aims.trees() else set())
        banned -= must
        pressed = set(tp.flask_only({i: self.nodes[i] for i in self.graph}, build_text(workers.view))) - sets - must
        banned |= pressed
        self.mirages = self._mirages(allow or [])
        banned |= set(self.mirages) - workers.alloc - must   # what the player wears stays the player's choice
        self.wrong |= banned & mine
        free -= self.wrong
        self.first = mine - sets | self.wrong  # the tree as it was
        self.fixed_sets = sets
        self.points = points if points is not None else len(self.first)
        self.draft = len(self.first) < self.points / 2   # hardly a tree yet: then "no worse than it was" asks too little
        self.barred = {i for i, n in self.nodes.items() if isinstance(n, dict) and n.get("classesStart")} - {self.start}
        self.sockets = {i for i in self.first if tp.kind(self.nodes[i]) == "jewel socket"}
        open_ = set(self.graph) - banned - self.barred
        cut_off = self.sockets - tp.walk(self.graph, {self.start}, open_)
        if cut_off:   # a socket with no way to it but flask passives isn't worth keeping
            self.say(f"jewel sockets {sorted(cut_off)} can only be reached through passives this search doesn't take, so they go too")
            self.wrong |= cut_off
            self.sockets -= cut_off
        if pressed & mine:
            self.say("given back, as they only pay when a flask is pressed: " + ", ".join(f"{tp.view(self.nodes[i])['name']} ({i})" for i in sorted(pressed & mine)))
        self.radius = any("Radius" in raw or "adius:" in raw for raw in self._jewels().values())
        self.spread = jewels or Spread({}, {})
        self.split_sockets(free_sockets)
        self._attributes(seen)
        self.quiet = self._quiet(seen, wishes.Aims([f"passive: {text}" for text in keep or []] + [w.said for w in self.aims.keep if w.kind == "passive"]))
        self.unseen = {i: v for i in self.graph if (v := self._unseen(i) - TRAVEL * (tp.kind(self.nodes[i]) == "attribute"))}
        paid = (self.first if bought is None else bought & self.graph.keys()) if refund else set()
        for i in paid:   # what a passive already bought is worth more than a new one
            self.unseen[i] = self.unseen.get(i, 0.0) + refund
        self.unseen_now = sum(self.unseen.get(i, 0.0) for i in self.first)
        self.quiet = {i: line for i, line in self.quiet.items() if i not in self.wrong}
        self.keep = self.sockets | set(self.quiet)
        room = set(self.graph) if inside is None else inside | {self.start}
        if inside is not None:  # what the bigger tree doesn't have, this stage gives up too
            self.keep &= inside
        lacking = self._grips(room)
        self.keep |= lacking
        self.keep -= banned
        self.keep |= must | self._opened(self.first & room - banned)
        lacking |= must - self.first
        if self.other:
            whole = {i for i in self.graph if tp.kind(self.nodes[i]) in ("keystone", "jewel socket")}   # only the shared tree can have these
            whole |= {i for i in self.graph if same_defence and tp.defensive(self.nodes[i]) and not self.aims.names_passive(i, says[i])} - must
            banned |= whole - self.other[0]
            self.keep = self.keep - whole | whole & self.other[0]
            self.sockets &= self.keep
        self.keep |= self._holds({i: seen[i]["weapon_set"] for i in sets}, room - sets)
        self.given_up: set[int] = set()
        if inside is not None:      # a stage of a bigger tree: what nothing measured asks for may not cost more points than it has
            must_stay = lacking | must | self._opened(self.first & room - banned)
            filled = self._jewels()
            for soft in (self.sockets - filled.keys(), self.sockets | set(self.quiet)):
                if len(self._joined(self.keep & room - sets)) > self.points:
                    self.given_up |= (gone := self.keep & soft - must_stay)
                    self.keep -= gone
                    self.sockets -= gone
                    self.quiet = {i: line for i, line in self.quiet.items() if i not in gone}
        # The game joins a shared passive to the start through shared passives only, never through a weapon set's own.
        room -= sets | banned
        self.graph = {i: near & room for i, near in self.graph.items() if i in room}
        self.travel_kind = {i for i in self.graph if tp.kind(self.nodes[i]) == "attribute"}
        self.loose &= self.graph.keys()
        # What a branch may end on. A jewel socket only counts with a jewel in it.
        self.ends = {i for i in self.graph if tp.kind(self.nodes[i]) in ("notable", "keystone")} | self.sockets | self.loose | self.keep | paid & self.graph.keys()   # a small passive already bought may stay as it is
        self.alone: set[int] = set()          # small passives that may end a branch because they beat the whole clusters (`singles`)
        self.filler: set[int] = set()         # those that were let in and then didn't: they stay out
        self._groups = small_passives.clusters(self.nodes, self.graph, self.start, self.barred)
        casts = workers.casts()
        self.pressed = None                   # what is spent a second, when the main skill is triggered and shows no cost
        self.laid = mana_fix.laid(casts, self.base["mana_regen"] + self.base["mana_leech"], self.base["mana_unreserved"])
        if not self.base["mana_cost_ps"] and not self.base["life_cost_ps"]:
            self.pressed = max((c["mana_ps"] for c in casts if not c["triggered"]), default=0.0)
        # What the skills would cost a second in life if a passive took all mana away.
        self.bleeds = self.base["mana_cost_ps"] or self.pressed or 0.0
        self.inside = inside is not None
        self.bigger = tp.connected(self.graph, self.start, set(self.graph)) - {self.start} if self.inside else set()     # the later stage's tree, as far as this one may have it
        self.anchor = self._joined(self.keep) if from_nothing else self._joined(self.first - self.wrong | lacking) if self.wrong or lacking else self.first
        self.bare = self._joined(self.keep)
        self.own = self.closed(self.first) if from_nothing and inside is None and not self.wrong and self.keep | lacking <= self.first else None
        self.end = math.inf                   # when growing and shrinking stop halfway: a half-done try is thrown away
        self.flat: set[int] = set()           # passives a wide look found to change nothing; later looks don't ask again
        self.hints = self._idle_before()
        self.known: dict[int, list[float]] = {}   # what each passive adds, as last measured
        self.runners: list[frozenset[int]] = []    # good trees that lost, the best first
        self.climbing = from_nothing          # whether the last step up was a big one
        self.liked: set[int] = set()          # the passives of the trees the last wide look found
        self.idle: set[int] = set()
        self.strict = 1                       # how hard a shortfall counts: lightly while looking around, hard at the end

    def _mirages(self, allow: list[str]) -> dict[int, str]:
        """Passives that look better in PoB than they play in this build: why they aren't taken."""
        melee, burns = "Melee" in self.w.info["context"]["skill_types"], self.base["dot_dps"] > 0.5 * self.base["dps"]
        many = self.aims.own_goal and bool(re.search(r"\barea\b", self.aims.said["goal"]))
        useless, out = out_of_reach(self.nodes, self.graph, self.w.view, many), {}
        for i in self.graph:
            text = "\n".join([str(tp.view(self.nodes[i]).get("name", "")), *tp.stats(self.nodes[i])])
            if any(a.lower() in text.lower() for a in allow):
                continue
            if FROM_MANA.search(text.replace("\n", " ")):
                out[i] = "PoB counts mana as life, and the skills spend it"
            elif NO_MANA.search(text):
                out[i] = "every skill would then cost life, and PoB only shows the main skill's"
            elif i in useless:
                out[i] = useless[i]
            elif burns and NO_DOT.search(text):
                out[i] = "most of this build's damage is damage over time"
            elif self.w.reach_m > CLOSE and WITHIN.search(text):
                out[i] = f"PoB puts the enemy within 2 metres, and the main skill reaches {self.w.reach_m:.3g}"
            elif melee and any(KNOCKS.search(x) for x in tp.stats(self.nodes[i])):
                out[i] = "it knocks enemies out of a melee skill"
        return out

    def _grips(self, room: set[int]) -> set[int]:
        """Passives the tree lacks and has to take because the worn weapons can't be held without them."""
        import build_check
        view, needed = self.w.view, set()
        for pair, passive in build_check.hands(view):
            if not passive:
                fits = [i for i in room if any(p == pair and n for p, n in build_check.hands({**view, "nodes": [{"stats": tp.stats(self.nodes[i])}]}))]
                needed |= set(sorted(fits)[:1])
        return needed

    def _holds(self, sets: dict[int, int], room: set[int]) -> set[int]:
        """The shared passives that the weapon sets' own passives hang on: one for each group of them."""
        holds: set[int] = set()
        for number in set(sets.values()):
            for piece in tp.pieces(self.graph, {i for i, s in sets.items() if s == number}):
                near = {j for i in piece for j in self.graph[i]} & room
                if self.start in near or near & holds:
                    continue
                if not near:
                    raise PobError(f"nothing in the later tree joins this stage's weapon set {number} passives {sorted(piece)}")
                holds.add(min(near & self.first or near))
        return holds

    def _quiet(self, seen: dict[int, dict], keep: wishes.Aims) -> dict[int, str]:
        """Passives PoB shows no number for although they may do something: they are the reader's call, not the search's."""
        import build_check  # here because it imports this module's neighbours
        text, out, self.inert = build_check.supplies(self.w.view), {}, self.w.inert()
        summoned = "\n".join(line for line in text.split("\n") if not STRONGER.search(line))   # "Companions deal 15% increased Damage" brings no companion
        for n in self.inert:
            line = "; ".join(n["stats"] or [])
            word = build_check.QUIET.search(line)
            if any(k in line.lower() for k in self.value):
                continue  # given a value, so the search can weigh it
            used = word and re.search(rf"\b{re.escape(word[1])}", summoned if word[1].lower() in SUMMONED else text, re.I)  # a mechanic the build doesn't have is no loss
            if n["id"] in self.first and used and not build_check.other_weapon(n["stats"] or [], self.w.view):
                out[n["id"]] = f"{n['name']}: {line}"
        # Not a small one that leads nowhere: the build check refuses those, so only --keep holds them.
        out = {i: line for i, line in out.items() if i not in tp.small_dead_ends(self.nodes, self.graph, self.start, self.first)}
        for pair, passive in build_check.hands(self.w.view):
            if passive and passive["id"] in self.first:
                out[passive["id"]] = f"{passive['name']}: without it you can't hold {pair}"
        out |= self._sources(seen)
        for i in self.first:
            line = f"{seen[i]['name']}: {'; '.join(seen[i]['stats'] or [])}"
            if keep.names_passive(i, line):
                out[i] = line
        return out

    def _sources(self, seen: dict[int, dict]) -> dict[int, str]:
        """The passives that alone make the charges or the Rage a setting counts on: PoB would go on counting them without."""
        import build_check
        out, on = {}, [s["var"] for s in self.w.pobs[0].settings() if str(s["value"]).lower() not in ("", "0", "none", "false")]
        for var, want, what in (*build_check.SUPPLY[:3], RAGE):
            if not any(var.search(x) for x in on):
                continue
            makers = [i for i in self.first if want.search(". ".join(seen[i]["stats"] or []))]
            rest = {**self.w.view, "nodes": [n for n in self.w.view["nodes"] if n["id"] not in makers]}
            if makers and not build_check.source_of(rest, want):
                out |= {i: f"{seen[i]['name']}: {what}, which nothing else in the build is" for i in makers}
        return out

    def _unseen(self, i: int) -> float:
        """The score of a passive's effects that were given a value by hand."""
        total = 0.0
        for words, worth in self.value.items():
            for line in tp.stats(self.nodes[i]):   # the whole line: "movement speed while sprinting" or a companion's is another effect
                if m := re.fullmatch(rf"([\d.]+)% (increased|reduced|more|less) {re.escape(words)}", line.strip().lower()):
                    total += float(m[1]) * worth * (1 if m[2] in ("increased", "more") else -1)
        if self.bolts:
            total += sum(float(m[1] or 100) / self.bolts for x in tp.stats(self.nodes[i]) if (m := BOLT.match(x.strip())))
        return total

    def uncounted(self, ids) -> list[str]:
        """Lines of these passives that PoB shows no number for or only in part, so the reader can object."""
        import build_check
        out = []
        for i in sorted(ids):
            unread = {x for n in self.inert if n["id"] == i for x in n["unread"] or []}
            lines = [x for x in tp.stats(self.nodes[i]) if (build_check.QUIET.search(x) or x in unread) and not any(k in x.lower() for k in self.value)]
            if lines:
                out.append(f"{tp.view(self.nodes[i]).get('name', '?')} ({i}): {'; '.join(lines)}")
        return out

    def skipped(self, tree: set[int]) -> list[Skipped]:
        """What PoB counts as nothing because a setting is off: for each setting the best group of its passives with their ways, grown one at a time with the setting on, beside what as many
        points give in the best clusters in reach. The furthest ahead first. A search never takes those by itself, so somebody has to decide. """
        clusters, off = self.weakest(tree)[1], self.w.pobs[0].conditions()
        new, gone = (tree | self.fixed_sets) - self.w.alloc, sorted(self.first - tree)
        near, by, labels = self.reach_from(tree, small_passives.REACH), {}, {}
        for o in off["options"]:
            labels.setdefault(o["var"], o["label"])
        for i, needs in off["waiting"].items():
            if i in near and i not in self.mirages:
                for var in needs:
                    by.setdefault(var, set()).add(i)

        def instead(points: int) -> float:
            total = 0.0
            for a_point, cluster in clusters:
                total, points = total + a_point * min(points, len(cluster)), max(0, points - len(cluster))
            return total

        def one(var: str) -> Skipped | None:
            on, group, best = {var: True}, frozenset(), None
            grew = lambda x, y: self.gain(self.aims.value(x), self.aims.value(y)) + self.ehp_weight * self.gain(x["ehp"], y["ehp"])  # noqa: E731
            pob = self.w.free.get()
            try:
                ask = lambda groups: [self.w._with_skills(x) for x in pob.with_setting_and(on, [sorted(new | g) for g in groups], gone)]  # noqa: E731
                was, now, last = self.w._with_skills(pob.eval(add=sorted(new), remove=gone)), ask([frozenset()])[0], 0.0
                while len(group) < MOST_POINTS:
                    ways = near if not group else self.reach_from(tree | group, MOST_POINTS - len(group))
                    asked = sorted((i for i in by[var] - group if i in ways and len(ways[i]) + len(group) <= MOST_POINTS), key=lambda i: (len(ways[i]), i))[:MOST_WAITING]
                    if not asked:
                        break
                    each, step = max((((g := grew(x, now)) - last) / len(ways[i]), (g, frozenset(group | set(ways[i])))) for i, x in zip(asked, ask([group | set(ways[i]) for i in asked])))
                    if each <= 0:
                        break
                    last, group = step
                    if best is None or last - instead(len(group)) > best[0]:
                        best = (last - instead(len(group)), last, group)
                if best is None or best[1] - grew(self.w._with_skills(pob.eval(add=sorted(new | best[2]), remove=gone)), was) < WORTH_SAYING:
                    return None
                alone = grew(now, was)
            except PobError:
                return None
            finally:
                self.w.free.put(pob)
            return Skipped(labels[var], var, round(alone, 1), sorted(best[2] & by[var]), round(best[1], 1), len(best[2]), round(best[1] - best[0], 1)) if alone + best[1] > WORTH_SAYING else None

        return sorted(filter(None, self.w.pool.map(one, sorted(by))), key=lambda s: (s.instead - s.gain - s.alone, s.var))

    def weakest(self, tree: set[int]) -> tuple[list[tuple[float, set[int], int]], list[tuple[float, set[int]]]]:
        """The branches of a tree by what each of their points gives, and the whole clusters in reach (`small_passives.weakest`)."""
        return small_passives.weakest(self.scores, self.graph, self.start, tree, self.ends, self.cluster_sets(tree, small_passives.REACH))

    # --- judging a tree ---------------------------------------------------
    def shortfall(self, m: dict, tree: set[int]) -> dict[str, float]:
        """What a tree lacks: capped or as-it-was resistances, Spirit, attributes for gear, and mana that lasts."""
        b, out = self.base, {}
        for k in RES:
            out[k] = min(75, b[k]) - m[k]
        out["chaos_res"] = min(50, b["chaos_res"]) - m["chaos_res"]
        if self.free_res:
            out = {}
        out["spirit"] = min(0, b["spirit_unreserved"]) - m["spirit_unreserved"]
        lack, was = [max(0.0, self._needs(m, a) - m[a]) for a in ATTRIBUTES], [max(0.0, b["req_" + a] - b[a]) for a in ATTRIBUTES]
        if self.draft:
            was = [0.0] * 3
        out["attributes"] = sum(lack) - sum(was)
        out["mana"] = (0.0 if self.draft else min(0.0, self.mana(b))) - self.mana(m)
        if self.laid:
            out["mana to open with"] = (self._opening(m) - (0.0 if self.draft else max(0.0, self._opening(b)))) / 10  # ten missing mana weigh as much as one a second
        out["life paid for skills"] = self._bled(m) - max(0.0, self._bled(b))
        if b["ehp"]:
            out["effective life %"] = 100 * (self.life_floor - m["ehp"] / b["ehp"])
        out |= {said: HOLD_AT_ALL + HOLD_PER * 100 * short for said, short in self.aims.short(m).items()}
        if self.other:
            out["passives beyond what weapon sets may differ in"] = OVER * self.apart(tree)
        if crowd := self.crowd(tree):
            out["jewel sockets beyond the jewels"] = CROWDED * crowd
        slack = {"life paid for skills": 0.5, "mana": 0.5, "mana to open with": 0.5, "effective life %": 0.1}
        return {k: round(v, 3) for k, v in out.items() if v > slack.get(k, 0.01)}

    def _needs(self, m: dict, a: str) -> float:
        """How much of an attribute it takes: what gear and gems ask, and what a line to hold asks."""
        return max(m["req_" + a], self.floors.get(a, 0.0))

    def apart(self, tree: set[int]) -> int:
        """How many passives too many this tree differs in from the other weapon set's. A shared passive joins the start through shared ones only."""
        theirs, most = self.other
        shared = tp.connected(self.graph, self.start, tree & theirs | {self.start}) - {self.start}
        return max(0, len(tree - shared) - most) + max(0, len(theirs - shared) - most) + len(tree & theirs - shared)

    def mana(self, m: dict) -> float:
        """Mana a second to spare. A skill with limited areas only pays for renewing them, less often the longer they last."""
        spent = self.pressed or m["mana_cost_ps"]
        if self.laid:
            lasts = m["duration"] / self.base["duration"] if self.base["duration"] and m["duration"] else 1.0
            spent = self.laid["upkeep_ps"] * self._dearer(m) / lasts
        return m["mana_regen"] + m["mana_leech"] + self.extra_mana - spent

    def _bled(self, m: dict) -> float:
        """Life a second that skills cost beyond what comes back: Blood Magic turns a mana cost into this."""
        return (m["life_cost_ps"] or max(0.0, self.bleeds if not m["mana"] else 0.0)) - m["life_regen"] - m["life_leech"] - self.extra_life

    def _dearer(self, m: dict) -> float:
        """How many times the build's own cost its skills cost with this tree, as far as PoB's main skill shows it."""
        return m["mana_cost"] / self.base["mana_cost"] if self.base["mana_cost"] else 1.0

    def _opening(self, m: dict) -> float:
        """Mana missing while the limited areas are laid for the first time."""
        return self.laid["mana"] * self._dearer(m) - m["mana_unreserved"] - (m["mana_regen"] + m["mana_leech"]) * self.laid["opening_s"]

    def gain(self, new: float, old: float) -> float:
        """Percent more, each percent taken of what it adds to (the logarithm). Plain percents would let effective life
        grow fivefold and pay for losing three quarters of the damage, or the other way round from hardly a tree."""
        return 100 * math.log(max(new, 1e-9) / old) if old else pct(new, old)

    def score(self, m: dict, tree: set[int]) -> float:
        """DPS % + weight x effective life %, less a point for every percent, attribute or mana a second it lacks (3 for effective life)."""
        unseen = sum(self.unseen.get(i, 0.0) for i in tree) - self.unseen_now
        unseen += self.beside(m) + sum(worth * self.gain(max(m[k], self.base[k] / 100), self.base[k]) for k, worth in self._damages())
        goal, costs = self.life_wanted()
        unseen += costs * self.gain(min(m["ehp"], goal), min(self.base["ehp"], goal))
        return self.gain(self.aims.value(m), self.base["goal"]) + self.ehp_weight * self.gain(m["ehp"], self.base["ehp"]) + unseen - self.strict * sum((3 if k == "effective life %" else 1) * v for k, v in self.shortfall(m, tree).items())

    def _is_floor(self, h) -> bool:
        return bool(re.fullmatch(r"(str|dex|int)\s*>=\s*[\d.]+", h.said))

    def life_wanted(self) -> tuple[float, float]:
        """The effective life below which each percent costs more than `ehp_weight`, and how much more."""
        return (self.life_goal, GOAL_WEIGHT) if self.life_goal else (self.base["ehp"], 0.0 if self.aims.of_life() else max(0.0, LOSS_WEIGHT - self.ehp_weight))

    def _damages(self) -> list[tuple[str, float]]:
        return [(f"damage of {name}", worth) for name, worth in self.skills.items() if self.base[f"damage of {name}"] > 0]

    def _opened(self, tree: set[int]) -> set[int]:
        """Passives of the tree that opened with others in it (Path of the Renegade, with its three notables), and those others. PoB drops the one
        when any of the others goes, so they stay together."""
        needs = {i: set(tp._vals(self.nodes[i]["unlockConstraint"].get("nodes"))) for i in tree if self.nodes[i].get("unlockConstraint")}
        return set().union(*({i} | need for i, need in needs.items() if need <= tree))

    def beside(self, m: dict) -> float:
        """The score of the numbers in ALSO that were asked for."""
        return sum(worth * self.gain(m[k], self.base[k]) for k, worth in self.also.items() if self.base[k] > 0 and m[k] > 0)

    def compare(self, m: dict) -> list[str]:
        """Every other number that moved, so nothing is lost without being seen."""
        moved = [f"{name}, which Full DPS leaves out, {self.base[k]:,.0f} to {m[k]:,.0f} ({pct(m[k], self.base[k]):+.0f}%)" for name in self.skills if (k := f"damage of {name}")]
        return moved + [f"{what} {self.base[k]:,.4g} to {m[k]:,.4g} ({pct(m[k], self.base[k]):+.0f}%)" for k, what in ALSO.items() if abs(m[k] - self.base[k]) > 0.005 * abs(self.base[k]) + 1e-9]

    def scores(self, trees: list[set[int]]) -> list[float]:
        return [self.score(m, t) for m, t in zip(self.measure(trees), trees)]

    def measure(self, trees: list[set[int]]) -> list[dict]:
        return self.w.measure([t | self.fixed_sets for t in trees], self.first | self.fixed_sets, self.picks)

    def picks(self, tree: set[int]) -> dict[int, str]:
        """New attribute passives first fill what gear and gems need, then give the attribute that is worth most to the build."""
        new = sorted(tree & self.fresh)
        if not new:
            return {}
        out = {i: self.given[i] for i in new if i in self.given}
        lack = {a: self._needs(self.base, a) - self.rooted[a] - sum(self.gives[i][k] for i in tree if i in self.gives) for k, a in enumerate(ATTRIBUTES)}
        for a in out.values():
            lack[a] -= ATTRIBUTE_GAIN
        for i in new:
            if i in out:
                continue
            a = max(ATTRIBUTES, key=lambda x: lack[x])
            out[i] = a if lack[a] > 0 else self.main
            lack[out[i]] -= ATTRIBUTE_GAIN
        return out

    def _attributes(self, seen: dict[int, dict]) -> None:
        """What each passive gives in attributes, and what the build has without any."""
        self.gives = {}
        for i, n in self.nodes.items():
            if isinstance(n, dict):
                got = [0, 0, 0]
                for line in (seen[i]["stats"] or []) if i in seen else tp.stats(n):
                    if m := GIVES.match(line.strip()):
                        for k, a in enumerate(ATTRIBUTES):
                            got[k] += int(m[1]) * (m[2] == "all Attributes" or NAMES[a] in (m[3], m[4]))
                if any(got):
                    self.gives[i] = got
        self.rooted = {a: self.base[a] - sum(self.gives[i][k] for i in self.w.alloc if i in self.gives) for k, a in enumerate(ATTRIBUTES)}
        self.main = max(ATTRIBUTES, key=lambda a: self.base["req_" + a])
        self.floors = self.aims.floors()
        # With an attribute to reach, the build's own attribute passives may give another one too.
        self.fresh = {i for i in self.graph if tp.kind(self.nodes[i]) == "attribute" and (i not in self.w.alloc or self.floors and i in self.first)}
        self.gives = {i: got for i, got in self.gives.items() if i not in self.fresh}

    def choose_main(self, tree: set[int]) -> None:
        """Settle which attribute the attribute passives nobody needs are worth most in, on this tree."""
        found = {}
        for self.main in ATTRIBUTES:
            found[self.main] = self._scored(tree)
        self.main = max(ATTRIBUTES, key=lambda a: found[a])

    # --- moves ----------------------------------------------------------------
    def _jewels(self) -> dict[int, str]:
        """{jewel socket: the text of the jewel in it}."""
        return {int(slot.split()[1]): raw for slot, raw in dict(self.w.pobs[0].describe()["items"] or {}).items() if re.fullmatch(r"Jewel \d+", slot)}

    def split_sockets(self, free: bool) -> None:
        """Which jewel sockets may go, or be taken elsewhere (`loose`), and which stay (`sockets`), with why (`locked`)."""
        jewels = self._jewels()
        held = self.aims.slots({f"Jewel {i}": raw for i, raw in jewels.items()})
        self.locked = {i: "its jewel works on the passives around it" if "Radius:" in jewels.get(i, "") else "you asked to keep it" if f"Jewel {i}" in held else "" if free else "the points around it are fixed"
                       for i in self.sockets}
        self.loose = {i for i, why in self.locked.items() if not why}
        self.locked = {i: why for i, why in self.locked.items() if why}
        self.sockets -= self.loose
        self.jewels = len(self.loose)          # how many sockets the jewels fill, wherever those are
        self.loose |= set(self.spread.tried) if free else set()

    def moved(self, tree: set[int]) -> dict[int, int]:
        """{jewel socket this tree is the first to have: the one its jewel comes from}, the best of the jewels that lost their socket first."""
        left = sorted((self.loose & self.first) - tree, key=lambda i: (-self.spread.worth.get(i, 0.0), i))
        return dict(zip(sorted(tree & self.loose - self.first), left))

    def crowd(self, tree: set[int]) -> int:
        """How many jewel sockets more than there are jewels for."""
        return max(0, len(tree & self.loose) - self.jewels)

    def _joined(self, wanted: set[int]) -> set[int]:
        """The fewest passives that join these to the start, as good as the greedy walk finds."""
        parts = [{self.start}] + tp.pieces(self.graph, set(wanted) - {self.start})
        way = tp.rejoin(self.graph, parts, self.barred)
        if way is None:
            cut = sorted(set(wanted) - tp.walk(self.graph, {self.start}, set(self.graph) - self.barred))
            names = ", ".join(f"{tp.view(self.nodes[i])['name']} ({i})" for i in cut[:8]) + f" and {len(cut) - 8} more" * (len(cut) > 8)
            raise PobError(f"these passives must stay, but every way to them leads through a passive that is banned or belongs to one weapon set only: {names}. "
                           "Let one of those in, or keep fewer")
        return (set(wanted) | way) - {self.start}

    def reach_from(self, tree: set[int], most: int) -> dict[int, list[int]]:
        """Every passive within `most` points: its cheapest path."""
        return small_passives.ways(self.graph, tree | {self.start}, most, self.barred)

    def grow(self, tree: set[int], rounds: int = 999) -> set[int]:
        now, reach = self.scores([tree])[0], self.reach
        while len(tree) < self.points and time.time() < self.end and rounds:
            rounds -= 1
            most = min(reach, self.points - len(tree))
            further = reach < min(CLUSTER_REACH, self.points - len(tree))   # no cluster this near helps: look further before the points stay unspent
            paths = self.reach_from(tree, most)
            big = [p for v, p in paths.items() if v in self.ends and v not in self.flat]
            offers = {frozenset(p): p for p in big + [sorted(s) for sets in self.cluster_sets(tree, most, paths) for s in sets]}
            big, small = ([(sum(self._guess(i) for i in p) / len(p), p) for p in offers.values() if bool(self.ends & set(p)) == whole] for whole in (True, False))
            tries = [p for _, p in sorted(big, key=lambda x: (-x[0], x[1]))[:self.shortlist] + sorted(small, key=lambda x: (-x[0], x[1]))[:MEASURED_SMALLS]]
            if not tries:
                if not further:
                    break
                reach, rounds = 2 * reach, rounds + 1
                continue
            got = sorted((((s - now) / len(p), p) for s, p in zip(self.scores([tree | set(p) for p in tries]), tries)), key=lambda x: (-x[0], x[1]))
            if self.log:
                self.log(tree, tries)
            if got[0][0] <= 1e-6:
                if not further:
                    break
                reach, rounds = 2 * reach, rounds + 1
                continue
            # Take the best, and those nearly as good that don't overlap it, then look again.
            new = set(tree)
            for gain, p in got[:4]:
                if gain >= 0.7 * got[0][0] and gain > 1e-6 and len(new | set(p)) <= self.points and (not (set(p) & (new - tree))):
                    new |= set(p)
            after = self.scores([new])[0]
            if after <= now:
                new = tree | set(got[0][1])
                after = self.scores([new])[0]
            tree, now, reach = new, after, self.reach
        return tree

    def _guess(self, i: int) -> float:
        if i in self.travel_kind:
            return 0.0
        if i in self.loose:
            return JEWEL
        d, e, *_ = self.est.node(self.nodes, i)
        return d + (self.ehp_weight + (GOAL_WEIGHT if self.base["ehp"] < self.life_goal else 0)) * e + self.unseen.get(i, 0.0)

    def branch(self, tree: set[int], drop: int) -> set[int]:
        """What goes with this passive: everything only it joins to the start, and the way that then leads nowhere."""
        return tree - self.closed(tree - {drop}) | {drop}

    def closed(self, tree: set[int]) -> set[int]:
        """The tree less what doesn't join the start and the small passives that lead to nothing it has: whole clusters and the ways to them."""
        tree = tp.connected(self.graph, self.start, tree | {self.start}) - {self.start}
        gone = tp.dead_ends(self.graph, self.start, tree, tree & self.ends) - self.travel_kind
        return tp.connected(self.graph, self.start, tree - gone | {self.start}) - {self.start} if gone else tree

    def shrink(self, tree: set[int], bite: int, shake: bool = False) -> set[int]:
        goal = len(tree) - bite
        now = self.scores([tree])[0]
        while len(tree) > goal and time.time() < self.end:
            cuts = {}
            for i in tree - self.keep - self.travel_kind:
                b = self.branch(tree, i)
                if not b & self.keep:
                    cuts[frozenset(b)] = b
            most = max(CUT, len(tree) - goal, min(map(len, cuts), default=0))
            cuts = {k: b for k, b in cuts.items() if len(b) <= most}
            if not cuts:
                break
            options = [cuts[k] for k in sorted(cuts, key=sorted)]
            lost = sorted(((now - s) / len(b), sorted(b)) for s, b in zip(self.scores([tree - b for b in options]), options))
            pick = self.rng.randrange(min(6, len(lost))) if shake else 0
            tree = tree - set(lost[pick][1])
            tree = self.prune(tree)
            now = self.scores([tree])[0]
        return tree

    def _gem_steps(self, best: set[int], now: dict, alone: dict[int, dict], kinds: dict[int, list[float]]) -> dict[int, list[float]]:
        """The part of a passive's effect that is only a gem starting or ceasing to work, as an attribute it needs is met or not any more.
        Every passive with that attribute shows it, but a tree gets it once, so it may not add up. Read from passives that give nothing else."""
        damage = [k for k in range(tree_rough.FIRST) if k != tree_rough.EHP]
        crossed: dict[int, tuple] = {}
        for i, m in alone.items():
            for a in ATTRIBUTES:
                short, was = m[a] < self._needs(m, a), now[a] < self._needs(now, a)
                if short != was:
                    crossed[i] = (a, was)
        out, self.jumps, known = {}, {}, {}
        for i, how in crossed.items():
            if all(ONLY_ATTRIBUTES.fullmatch(line) for line in tp.stats(self.nodes[i])):
                known.setdefault(how, [kinds[i][k] if k in damage else 0.0 for k in range(len(kinds[i]))])
        for how, step in known.items():
            self.jumps[how] = step[tree_rough.REST] / max(self.rest_now, tree_rough.LEAST)
        for i, how in crossed.items():
            if how in known:
                out[i] = known[how]
        return out

    def _lines(self, i: int) -> str:
        return "\n".join(sorted(tp.stats(self.nodes[i])))

    def _hint_file(self) -> Path | None:
        """Where the lines that do nothing for this main skill are noted, in the computer's own temporary folder. Only an order to ask in: PoB is
        asked about all of them each time, so an old or lost note costs time and no result."""
        folder = Path(tempfile.gettempdir()) / f"poe2-idle-passives-{getpass.getuser()}"
        try:
            folder.mkdir(mode=0o700, exist_ok=True)
        except OSError:
            return None
        return folder / (hashlib.sha256(self.w.info["context"]["main_skill"].encode()).hexdigest()[:16] + ".json")

    def _idle_before(self) -> set[str]:
        try:
            return set(json.loads(self._hint_file().read_text(encoding="utf-8")))
        except (OSError, ValueError, AttributeError, TypeError):
            return set()

    def _remember_idle(self, lines: set[str]) -> None:
        self.hints = lines
        try:
            place = self._hint_file()
            new = place.with_suffix(f".{os.getpid()}")
            new.write_text(json.dumps(sorted(lines)), encoding="utf-8")
            new.replace(place)
        except (OSError, AttributeError):
            pass

    def _same(self, i: int, tree: set[int]) -> tuple:
        """What tells passives apart for PoB: their lines, whether they are taken, and with a radius jewel in the build which one it is."""
        return (i in tree, i in self.w.alloc and i in self.travel_kind and i, i in self.loose and i, *((i,) if self.radius else sorted(tp.stats(self.nodes[i]))))

    def look_wide(self, best: set[int], seconds: float, seed: int, anew: bool = True) -> list[set[int]]:
        """Trees that look better than this one when every passive's own effect is added up: the best of each search first.

        anew: measure every passive on this tree. Otherwise only those in it and in the trees the last look liked, and take
        the others as they were on an earlier tree: what a passive adds changes little from one tree to a similar one."""
        near = self.reach_from(set(), self.points)
        ids = [self.start, *sorted(set(near) | best)]
        at = {i: n for n, i in enumerate(ids)}
        asked = [i for i in ids[1:] if i in best or (i not in self.flat if anew or not self.known else i in self.liked)]
        # Passives with the same lines do the same, so one of each kind is measured for all of them.
        like: dict[tuple, int] = {}
        for i in asked:
            like.setdefault(self._same(i, best), i)
        one = list(like.values())
        # Those that did nothing the last time this skill was looked at are tried many at once: if all of them change nothing, none does.
        idle = sorted((i for i in one if i not in best and tp.kind(self.nodes[i]) != "keystone" and self._lines(i) in self.hints), key=self._lines) if anew else []
        packs, one = [idle[k:k + PACK] for k in range(0, len(idle), PACK)], [i for i in one if i not in set(idle)]
        now, bare, *alone = self.measure([best, self.bare, *(best ^ {i} for i in one), *(best | set(p) for p in packs)])
        alone, packed = alone[:len(one)], alone[len(one):]
        # The accuracy at which PoB's hit chance is 62.5%, from any tree that doesn't always hit.
        halves = sorted(m["accuracy"] * (125 / m["hit"] - 1) for m in (now, bare, *alone) if 5 < m["hit"] < 100 and m["accuracy"] > 0)
        half = halves[len(halves) // 2] if halves else 0.0

        counted = [(k, w) for k, w in [*self.also.items(), *self._damages()] if self.base[k] > 0]
        damage, near2 = self.aims.of_damage(), 2 if self.other else 0
        holds = [(h, max(abs(h.goal.of(self.base)), 1.0)) for h in self.aims.holds if not self._is_floor(h)]
        if not damage:
            half = 0.0

        def amounts(m: dict) -> list[float]:
            opening = -self._opening(m) / 10 if self.laid else 0.0
            hit = m["hit"] / 100 if half and m["hit"] else 1.0
            crit, multi, speed = min(1.0, m["crit"] / 100 / hit), max(m["crit_multi"], 1.0), m["speed"] or 1.0
            if not damage:                    # a goal that critical hits and speed don't multiply is only added up
                hit = crit = multi = speed = 1.0
            rest = m["goal"] / self.base["goal"] / (hit * (1 + crit * hit * (multi - 1)) * speed)
            return [rest, m["ehp"] / max(self.base["ehp"], 1), m["accuracy"] if damage else 0.0, crit, multi, speed, 1.0, *(float(m[k]) for k in RES),
                    float(m["chaos_res"]), float(m["spirit_unreserved"]), self.mana(m), opening, -self._bled(m), *(h.of(m) / scale for h, scale in holds), *[0.0] * near2, *[0.0] * bool(self.loose), *(float(m[a] - self._needs(m, a)) for a in ATTRIBUTES), *(m[k] / self.base[k] for k, _ in counted)]

        b, here = self.base, amounts(now)
        while packs:
            split = []
            for p, m in zip(packs, packed):
                if len(p) == 1 or amounts(m) == here:
                    one += p
                    alone += [m if len(p) == 1 else now] * len(p)
                else:
                    split += [p[k:k + max(1, len(p) // 4)] for k in range(0, len(p), max(1, len(p) // 4))]
            packs, packed = split, self.measure([best | set(p) for p in split])
        self.rest_now = here[tree_rough.REST]
        kinds = {i: [x - y for x, y in zip(amounts(m), here)] for i, m in zip(one, alone)}
        change = {i: kinds[like[self._same(i, best)]] for i in asked}
        steps = self._gem_steps(best, now, dict(zip(one, alone)), kinds)
        change = {i: [x - y for x, y in zip(c, steps[like[self._same(i, best)]])] if like[self._same(i, best)] in steps else c for i, c in change.items()}
        for i, c in change.items():          # what multiplies the "increased" lines gets a place of its own
            if c[tree_rough.REST] and here[tree_rough.REST] and not INCREASED.search("\n".join(tp.stats(self.nodes[i]))):
                c = change[i] = [*c]
                c[tree_rough.APARTLY], c[tree_rough.REST] = c[tree_rough.REST] / here[tree_rough.REST], 0.0
        if anew:
            self.flat |= {i for i, c in change.items() if i not in best and not any(c)}
            if len(self.flat) > len(self.graph) / 4:
                self._remember_idle({self._lines(i) for i in self.flat})
        self.known |= {i: [-x if i in best else x for x in c] for i, c in change.items()}
        effects = [list(self.known[i]) if i in self.known else [0.0] * len(here) for i in ids]
        fresh, places = [i for i in ids[1:] if i in self.fresh], range(len(here) - 3 - len(counted), len(here) - len(counted))
        for i in fresh:                       # the model gives these to whichever attribute is short
            for k in places:
                effects[at[i]][k] = 0.0
        for a in self.picks(best).values():
            here[places[ATTRIBUTES.index(a)]] -= ATTRIBUTE_GAIN
        if self.other:                        # what weapon sets may differ in is a limit like any other
            theirs, k = self.other[0], tree_rough.FIRST + 8 + len(holds)
            for i in ids[1:]:
                effects[at[i]][k], effects[at[i]][k + 1] = (0.0, 1.0) if i in theirs else (-1.0, 0.0)
            here[k], here[k + 1] = -float(len(best - theirs)), float(len(best & theirs))
        if self.loose:                        # and so is the number of jewels
            k = tree_rough.FIRST + 8 + len(holds) + near2
            for i in ids[1:]:
                effects[at[i]][k] = -float(i in self.loose)
            here[k] = -float(len(best & self.loose))
        empty = [h - sum(effects[at[i]][k] for i in best) for k, h in enumerate(here)]
        res = 0.0 if self.free_res else 3.0
        limits = [(float(min(75, b[k])), res) for k in RES] + [(float(min(50, b["chaos_res"])), res), (float(min(0, b["spirit_unreserved"])), 3.0),
                  (min(0.0, self.mana(b)), 3.0), (-max(0.0, self._opening(b)) / 10 if self.laid else 0.0, 3.0), (-max(0.0, self._bled(b)), 3.0), *((0.0 if a in self.floors else float(min(0, b[a] - b["req_" + a])), 3.0) for a in ATTRIBUTES)]
        if self.draft:
            limits[5:] = [(0.0, 3.0)] * 6
        limits[8:8] = [(0.0, 100.0 * HOLD_PER)] * len(holds) + ([(-float(self.other[1]), OVER), (float(len(self.other[0]) - self.other[1]), OVER)] if self.other else []) + [(-float(self.jewels), CROWDED)] * bool(self.loose)
        limits += [(0.0, w) for _, w in counted]
        for n, a in enumerate(ATTRIBUTES):    # a gem that is short of it now would work with more: that is worth its damage once, to the whole tree
            jump = max((abs(self.jumps[a, up]) for up in (True, False) if (a, up) in self.jumps), default=0.0)
            if jump and limits[len(limits) - 3 - len(counted) + n][0] < 0:
                limits[len(limits) - 3 - len(counted) + n] = (0.0, min(3.0, 100 * jump / max(5.0, self._needs(now, a) - now[a])))
        life = [(self.life_floor, 3.0)] if self.life_floor > 0 else []
        goal, costs = self.life_wanted()
        life.append((goal / max(self.base["ehp"], 1), costs))
        model = tree_rough.Model([[at[j] for j in sorted(self.graph[i]) if j in at] for i in ids], effects, empty, limits, self.points, self.ehp_weight, [at[i] for i in self.keep],
                                 [at[i] for i in fresh], set(places), ATTRIBUTE_GAIN, [self.unseen.get(i, 0.0) for i in ids], life, half, range(len(here) - len(counted), len(here)),
                                 ends=[at[i] for i in ids[1:] if i in self.travel_kind or i in self.ends and (i not in self.flat or i in self.keep)])
        n, mine = len(self.w.pobs), {at[i] for i in best}
        plain, trees, real, tried = model.extra, {}, {}, 0
        lessons_left = 0 if self.climbing else LESSONS   # far from the top any better tree will do
        for again in range(1 + lessons_left):
            with metrics.step("rough search"):
                found, more = tree_rough.search(model, [(mine if j % 2 == 0 else set(), seed + 10 * again + j, HEATS[j % len(HEATS)]) for j in range(n)], seconds)
            tried += more
            new = [t for t in {frozenset(t): 0 for _, t in found} if t != mine and t not in trees]
            trees |= {t: s for s, t in ((s, frozenset(t)) for s, t in found) if t in set(new)}
            if again == lessons_left or not new:
                break
            # PoB judges them, and where it disagrees with adding up, the passives those trees share pay for it in the next try.
            model.extra = plain
            real |= dict(zip(new, self.scores([{ids[i] for i in t} for t in new])))
            offset = self._scored(best) - model.score(mine)
            off = lessons([({i: 1 for i in t - mine} | {i: -1 for i in mine - t}, s - model.score(set(t)) - offset) for t, s in real.items()])
            model.extra = [x + off.get(i, 0.0) for i, x in enumerate(plain)]
        model.extra = plain
        metrics.count(rough_trees=tried)
        self.model = model
        self.liked = {ids[x] for t in trees for x in t}
        self.say(f"{len(self.w.seen)} trees, wide look: {tried} rough trees, best {found[0][0] if found else 0:+.1f} by adding up, from {model.score(mine):+.1f}")
        found = [set(t) for t in dict.fromkeys(frozenset(self.closed({ids[x] for x in t})) for t in sorted(trees, key=lambda t: (-trees[t], sorted(t))))]
        self.scores(found)   # all at once on every core
        self.runners = sorted({*self.runners, *(frozenset(t) for t in found if self._whole(t))}, key=lambda t: (-self._scored(set(t)), sorted(t)))[:200]
        return found

    # --- whole clusters ---------------------------------------------------------
    def cluster_sets(self, tree: set[int], most: int, paths: dict[int, list[int]] | None = None) -> list[list[set[int]]]:
        """What every whole cluster in reach costs, in all the ways worth buying it (`small_passives.purchases`)."""
        return small_passives.purchases(self.nodes, self.graph, self._groups, tree, self.reach_from(tree, most) if paths is None else paths, most, self.closed, self.flat)

    def _pay(self, tree: set[int], new: set[int], cheap: list[int]) -> set[int] | None:
        """This tree with `new` in it, paid for with the branches that give least per point. None when they don't cover it."""
        tree, stay = tree | new, self.keep | new
        for i in cheap:
            if len(tree) <= self.points:
                break
            if i in tree and i not in new:
                b = self.branch(tree, i)
                if not b & stay and len(b) <= len(tree) - self.points + CUT:
                    tree -= b
        if len(tree) > self.points:
            tree = self.prune(tree)
        return tree if self._whole(tree) else None

    def _cheapest(self, tree: set[int]) -> tuple[float, list[int]]:
        """(this tree's score, the passives whose branches give least per point, the least first)."""
        branches = {frozenset(b): i for i in sorted(tree - self.keep - self.travel_kind) if not (b := self.branch(tree, i)) & self.keep}
        now, *left = self.scores([tree, *(tree - b for b in branches)])
        return now, [i for _, i in sorted(((now - s) / len(b), i) for s, (b, i) in zip(left, branches.items()))]

    def look_clusters(self, best: set[int], end: float) -> list[set[int]]:
        """Trees that hold a cluster, or two, this one doesn't, paid for with its weakest branches: the best first.

        `grow` asks what the next step gives, so a cluster behind a long way, or two that only pay together, never gets a
        turn. Here PoB measures the whole purchase: the way, the cluster and everything given back for it.
        """
        now, cheap = self._cheapest(best)

        def buy(tree: set[int], held: set[int], offers: list[set[int]]) -> list[tuple[float, set[int], set[int]]]:
            got: dict[frozenset, set[int]] = {}
            for new in offers:
                if (t := self._pay(tree, held | new, cheap)) is not None:
                    got.setdefault(frozenset(t), held | new)
            trees = [set(t) for t in got]
            return sorted(zip(self.scores(trees), trees, got.values()), key=lambda x: (-x[0], sorted(x[1])))

        most = min(CLUSTER_REACH, max(1, self.points - len(self.keep)))
        single = buy(best, set(), [s for sets in self.cluster_sets(best, most) for s in sets])
        found, firsts = list(single), []
        for got in single:                    # the best few that are really different clusters
            if len(firsts) < BEAM and all(len(got[2] & f[2]) <= len(got[2]) / 2 for f in firsts):
                firsts.append(got)
        for _, tree, held in firsts:
            if time.time() > end:
                break
            offers = [s for sets in self.cluster_sets(tree, most) for s in (sets[0], sets[-1])]
            found += buy(tree, held, offers)
        found.sort(key=lambda x: (-x[0], sorted(x[1])))
        self.say(f"{len(self.w.seen)} trees, clusters: {len(found)} purchases of one or two measured whole, best {found[0][0] if found else now:+.1f} from {now:+.1f}")
        out: list[set[int]] = []
        for _, tree, _ in found:              # not three times the same idea
            if all(len(tree ^ t) >= 6 for t in out):
                out.append(tree)
            if len(out) == 4:
                break
        return out

    def look_singles(self, best: set[int]) -> list[set[int]]:
        """Trees with small passives that give more a point, way included, than any whole cluster in reach. From here on those may end a branch."""
        now, cheap = self._cheapest(best)
        bar, _ = small_passives.best_cluster(self.scores, best, self.cluster_sets(best, small_passives.REACH))
        bar = max(small_passives.CLEARLY * bar, small_passives.LEAST)
        ways = [p for v, p in self.reach_from(best, self.reach).items() if tp.kind(self.nodes[v]) == "small" and v not in self.ends | self.flat | self.filler]
        got = sorted((((s - now) / len(p), p) for s, p in zip(self.scores([best | set(p) for p in ways]), ways)), key=lambda x: (-x[0], x[1]))
        good = [p for gain, p in got if gain > bar][:BEAM]
        if not good:
            return []
        self.alone |= {p[-1] for p in good}
        self.ends |= self.alone
        offers, held = [set(p) for p in good], set()
        for p in good:                        # and the best two, three and so on together
            held = held | set(p)
            offers.append(set(held))
        self.say(f"{len(self.w.seen)} trees, small passives: {len(good)} give more than {bar:.2f} a point, clearly over the best cluster, up to {got[0][0]:.2f}")
        return [t for new in offers if (t := self._pay(best, new, cheap)) is not None]

    def judged(self, tree: set[int]) -> small_passives.Verdict:
        """The small passives this tree ends in, each beside the best whole cluster in reach."""
        ends = self.ends - self.alone
        lone = tp.dead_ends(self.graph, self.start, tree, tree & ends) & self.alone
        return small_passives.judge(self.scores, self.graph, self.start, tree, lone, ends, self.cluster_sets(tree, small_passives.REACH), small_passives.CLEARLY)

    def told_alone(self, got: dict) -> list[str]:
        """Each small passive a result of `run` took on its own, and why."""
        return [f"taken on its own, as it gives {gain:.2f} a point and the best whole cluster in reach {got['cluster_gives']:.2f}: {tp.describe(self.nodes, i)}"
                for i, gain in sorted(got["alone"].items(), key=lambda x: -x[1])]

    def without_filler(self, tree: set[int]) -> tuple[set[int], small_passives.Verdict]:
        """The tree less the small passives that no longer clearly beat the clusters in reach, its points spent anew."""
        while True:
            said = self.judged(tree)
            if not (filler := set(said.each) - said.pay):
                return tree, said
            self.filler |= filler
            self.alone -= filler
            self.ends -= filler
            left = self.prune(tree)
            tree = max((left, self.grow(left)), key=self._scored)

    def prune(self, tree: set[int]) -> set[int]:
        """What leads nowhere goes, and what is left takes the shortest route."""
        while True:
            tree = self.closed(tree)
            travel = {i for i in tree if (i in self.travel_kind or i in self.idle) and i not in self.keep}
            new = (tree - travel) | tp.shortest_route(self.graph, self.start, tree, travel, self.barred)
            if new == tree or len(new) >= len(tree) and self.closed(new) == new:
                return new
            tree = new

    def onward(self, tree: set[int]) -> set[int]:
        """The points a stage has left over, spent on the way to the next cluster of the stage after it."""
        left = self.points - len(tree)
        if not self.inside or left <= 0:
            return set()
        paths = self.reach_from(tree, len(self.graph))
        ways = {tuple(p[:left]) for v, p in paths.items() if v in self.ends} or {tuple(p[:left]) for p in paths.values()}
        ways = sorted(ways, key=lambda p: (-len(p), p))
        got = self.scores([tree | set(p) for p in ways])
        return set(max(zip(got, ways), key=lambda x: (x[0], x[1]))[1]) if ways else set()

    def without_idle(self, tree: set[int]) -> set[int]:
        """The tree less the new branches that do nothing for this build: better a point you see is free than one that looks spent."""
        stay = self.first | self.keep | set(self.quiet)
        while True:
            ends = [set(b) for b in dict.fromkeys(frozenset(self.branch(tree, i)) for i in sorted(tree - stay)) if not b & stay]
            now, *less = self.scores([tree, *(tree - b for b in ends)])
            idle = [b for b, got in zip(ends, less) if got >= now - IDLE]
            if not idle:
                return tree
            tree = tree - max(idle, key=len)

    def run(self, seconds: float) -> dict:
        began = time.time()
        self.end, progress, stopped = began + seconds, [], "time"
        self.idle = {n["id"] for n in self.inert} & self.first - set(self.quiet)
        best = self.prune(self.anchor - self.idle if self.anchor is self.first else self.anchor)
        if not self._whole(best):  # dropping idle passives may have cut the way to others, or the budget is smaller than the tree
            best = self.prune(self.anchor)
        if len(best) > self.points:
            best = self.shrink(best, len(best) - self.points)
        self.choose_main(best)
        if self.log:
            self.grow(best, rounds=1)          # one round teaches the ledger what is near this build
        if len(self.first) <= self.points and self.anchor is self.first:
            best = max((best, self.closed(self.first)), key=self._scored)
        top = self._scored(best)
        if self.inside and len(self.bigger) > self.points:    # the later tree less its weakest branches: adding up from nothing stopped at 84 of 113 points (2027-01-01)
            peeled = self.shrink(self.bigger, len(self.bigger) - self.points)
            if self._whole(peeled) and (got := self._scored(peeled)) > top:
                self.say(f"{time.time() - began:5.1f} s, the later tree less its weakest branches: {top:+.1f} to {got:+.1f}")
                best, top = peeled, got
        elif self.inside and self._whole(self.bigger):
            best, top = max((best, top), (self.bigger, self._scored(self.bigger)), key=lambda x: x[1])

        def better(trial: set[int], what: str) -> bool:
            nonlocal best, top
            got = self._scored(trial)
            if got <= top + 0.05 or not self._whole(trial):
                return False
            self.say(f"{time.time() - began:5.1f} s, {len(self.w.seen)} trees, {what}: {top:+.1f} to {got:+.1f}")
            self.climbing = got - top > BIG_STEP
            best, top = trial, got
            progress.append([round(time.time() - began, 1), round(top, 2)])
            return True

        def time_for(needs: float) -> bool:
            return time.time() + needs < self.end - LAST

        def wide() -> bool:
            """Look at whole trees until PoB agrees with nothing new, twice as long after each time that nothing came of it."""
            nonlocal rounds
            won, dry, anew = False, 0, True
            while dry < 2 and time_for((len(self.graph) - len(self.flat)) * self.w.pace / 2 + LOOK * 2 ** dry):
                rounds += 1
                found = self.look_wide(best, LOOK * 2 ** dry, 100 * rounds, anew)
                measured, anew = anew, True
                if better(max(found, key=self._scored, default=best), "wide look"):
                    won, dry, anew = True, 0, False
                    if rounds == 1:
                        self.choose_main(best)
                        top_now = self._scored(best)
                        better(best, "attributes") if top_now > top + 0.05 else None
                elif measured:           # a look on older numbers that finds nothing proves nothing
                    dry += 1
                    self.climbing = False
            return won

        def hops() -> bool:
            """Look from the runners-up as well: what passives add there differs, which leads to trees that adding up from the best one misses."""
            nonlocal rounds
            been: list[set[int]] = [best]
            while len(been) <= HOPS and time_for(LOOK + 400 * self.w.pace):
                # among those far enough from every tree looked from already
                here = max((t for t in map(set, self.runners) if all(len(t ^ b) >= FAR_ENOUGH for b in been)), key=self._scored, default=None)
                if here is None or not self._whole(here):
                    return False
                been.append(here)
                rounds += 1
                metrics.count(runners_up=1)
                if better(max(self.look_wide(here, LOOK, 100 * rounds, False), key=self._scored, default=best), "a runner-up"):
                    return True
            return False

        def clusters() -> bool:
            if not time_for(1500 * self.w.pace):
                return False
            found = [t for t in self.look_clusters(best, time.time() + seconds / 6) if self._whole(t)]
            return better(max(found, key=self._scored, default=best), "clusters")

        def singles() -> bool:
            if not time_for(800 * self.w.pace):
                return False
            was = len(self.alone)
            found = [t for t in self.look_singles(best) if self._whole(t)]
            return better(max(found, key=self._scored, default=best), "small passives") or len(self.alone) > was and wide()

        def anew() -> bool:
            """Climb from an empty tree at the class's own start: the tree that was given may come from another class, and what a passive adds there leads back to it."""
            nonlocal rounds, starts
            if self.inside or starts >= STARTS or not time_for(5 * LOOK + 3000 * self.w.pace):
                return False
            starts, here, last = starts + 1, self.bare, -math.inf
            while time_for(LOOK + 1200 * self.w.pace):
                rounds += 1
                there = max((t for t in self.look_wide(here, LOOK * starts, 100 * rounds) if self._whole(t)), key=self._scored, default=here)
                if self._scored(there) <= last + 0.5:
                    break
                here, last = there, self._scored(there)
            self.say(f"{time.time() - began:5.1f} s, from an empty tree: {last:+.1f} beside {top:+.1f}")
            return better(here, "from an empty tree")

        def bites() -> bool:
            """Give back the weakest few and grow again: PoB judges every step, so this mends what adding up got slightly wrong."""
            won = False
            for bite in (3, 5, 8, 12):
                while time_for(0) and better(self.grow(self.shrink(best, bite)), f"bite of {bite}"):
                    won = True
            return won

        rounds = starts = 0
        self.end = began + seconds
        if len(best) < self.points and not time_for(SOON):   # no time to look around: at least spend the points
            self.end = math.inf
            better(self.grow(best), "first pass")
            self.end = began + seconds
        while time_for(0):
            wide()
            if not bites() and not singles() and not hops() and not clusters() and not anew():
                if self.own and better(self.own, "its own tree"):   # stuck below the tree it came with: go on from there
                    continue
                stopped = "nothing better found"
                break
        if self.own:
            better(self.own, "its own tree")
        if self.shortfall(self.measure([best])[0], best):   # something is still missing: from here on that weighs more than any gain
            self.strict, self.end = 10, max(self.end, time.time() + LAST)
            best = max((best, *map(set, self.runners)), key=self._scored)
            top = self._scored(best)
            while bites():
                pass
        self.end = max(self.end, time.time() + LAST)
        short = self.prune(best)              # adding up may have bought a second way to what the tree reaches anyway
        if len(short) < len(best):
            lacks = set(self.shortfall(self.measure([best])[0], best))
            found = [t for t in (self.grow(short), short) if not set(self.shortfall(self.measure([t])[0], t)) - lacks]
            best = max(found, key=self._scored, default=best)
        best, said = self.without_filler(best)
        spent = len(best)
        best = self.without_idle(best)
        metrics.count(idle_given_back=spent - len(best))
        begun: set[int] = set()
        while more := self.onward(best):
            begun |= more
            best = best | more
        top = self._scored(best)
        m = self.measure([best])[0]
        metrics.quality(score=round(top, 2), stopped_on_time=int(stopped == "time"))
        return {"tree": best, "begun": begun, "score": top, "m": m, "shortfall": self.shortfall(m, best), "checks": len(self.w.seen), "looks": rounds, "progress": progress, "stopped": stopped,
                "alone": {i: x for i, x in said.each.items() if i in best}, "cluster_gives": max(said.bar, 0.0)}

    def _scored(self, tree: set[int]) -> float:
        return self.scores([tree])[0]

    def _whole(self, tree: set[int]) -> bool:
        return len(tree) <= self.points and tree == self.closed(tree) and not self.crowd(tree)


# --- settings the build really meets ---------------------------------------------------
def met(pob: Pob, info: dict) -> dict[str, tuple[str, str]]:
    """Yes-or-no settings that are off although the build keeps them true in any fight: var -> (label, why).

    Only what follows from using the build's own skills. Whether an ailment, a kill or a stance is up all the time is the
    reader's call, so those are listed by Search.skipped and turned on by name.
    """
    casts = pob.costs()
    deals = [s["name"] for s in pob.view()["sources"]]
    own = [c for c in casts if not c["triggered"] and c["name"] in deals]

    def first(rows, why):
        return why.format(rows[0]["name"]) if rows else ""
    why = {
        "conditionTriggeredSkillRecently": first([c for c in casts if c["triggered"]], "{} is triggered"),
        "conditionHitRecently": first([c for c in own if sum(c["damage"].values())], "{} hits"),
        "conditionUsedSkillRecently": first([c for c in casts if not c["triggered"] and (c["mana_ps"] or c["life_ps"])], "{} is used"),
        "conditionCastSpellRecently": first([c for c in casts if c["spell"] and not c["triggered"] and (c["mana_ps"] or c["life_ps"])], "{} is cast"),
        "conditionAttackedRecently": first([c for c in own if c["attack"]], "{} attacks"),
        "conditionCritRecently": f"{info['base']['crit']:.0f}% critical hit chance" if info["base"]["crit"] >= CRITS_OFTEN else "",
    }
    return {o["var"]: (o["label"], why[o["var"]]) for o in pob.conditions()["options"] if why.get(o["var"])}


def turn_on(src: Path, dst: Path, loadout: str | None, on: list[str]) -> None:
    """A copy of the build with these settings of one loadout ticked."""
    tree = build_xml.parse(src)
    config = tree.getroot().find("Config")
    sets = config.findall("ConfigSet") if config is not None else []
    if not sets:
        raise PobError(f"{src} has no settings to change")
    mine = next((s for s in sets if loadout and s.get("title") == loadout), None)
    if mine is None:
        if loadout and len(sets) > 1:
            raise PobError(f"no settings in {src} are called '{loadout}'")
        mine = sets[0] if len(sets) == 1 else next((s for s in sets if s.get("id") == config.get("activeConfigSet")), sets[0])
    for var in on:
        for old in [i for i in mine.findall("Input") if i.get("name") == var]:
            mine.remove(old)
        ET.SubElement(mine, "Input", name=var, boolean="true")
    build_xml.write(tree, dst)


# --- writing and proving a result ----------------------------------------------------
def drop_old_choices(src: Path, dst: Path) -> bool:
    """A copy without the attribute choices a file still holds for passives it doesn't take. PoB would count those as soon as
    a passive is tried, and the search gives every new attribute passive its attribute itself. False when there are none."""
    tree, found = build_xml.parse(src), False
    for spec in tree.getroot().iter("Spec"):
        now = set((spec.get("nodes") or "").split(","))
        for pick in spec.iter("AttributeOverride"):
            for a in ATTRIBUTES:
                ids = [x for x in (pick.get(a + "Nodes") or "").split(",") if x.strip()]
                if any(x not in now for x in ids):
                    found = True
                    pick.set(a + "Nodes", ",".join(x for x in ids if x in now))
    if found:
        build_xml.write(tree, dst)
    return found


class Skipped(NamedTuple):
    """A setting that is off, and what would come with it."""
    label: str
    var: str
    alone: float           # points of score the setting itself adds to the tree as it is
    passives: list[int]    # the passives that wait for it, in the best group of them
    gain: float            # points of score that group adds with the setting on
    points: int            # what it costs, ways counted
    instead: float         # what as many points give in the best clusters in reach


def what_does_it(label: str) -> str:
    """How the game words the state a setting stands for, and the uniques that make it easier to get. "" when no keyword fits."""
    con, words = db.game(), {w.lower() for w in re.findall(r"[A-Za-z]{5,}", label)} - {"recently"}
    hit = next(((term, text) for term, text in con.execute("select term, text from keyword") if text and words & {(t := term.lower()), t + "ed", t + t[-1] + "ed", t + "d"}), None)
    if not hit:
        return ""
    helps = [f"{name.replace('_', ' ')} ({text[:60]})" for name, text in con.execute("select u.name, l.text from unique_line l join unique_item u on u.id = l.unique_id where l.text like ?", (f"%to be {hit[0]}%",))]
    return hit[1].split("\n")[0] + (f" Easier with {'; '.join(dict.fromkeys(helps))}." if helps else "")


class Spread(NamedTuple):
    """tried: {jewel socket without a jewel: what is tried in it}. worth: {jewel socket: what its jewel brings, in % of damage and a third of life}."""
    tried: dict[int, str]
    worth: dict[int, float]


def spread_jewels(src: Path, dst: Path, loadout: str | None, level: int | None = None) -> Spread | None:
    """A copy with one of the build's jewels, the middle one, in every empty socket of the tree too, so that a search can see what a socket near by would bring. PoB counts only
    those of taken sockets. A jewel with a radius belongs where it is and a unique is there once, so neither is copied. None when there is no other to copy."""
    tree = build_xml.parse(src)
    spec, texts = spec_of(tree, src, loadout), {i.get("id"): i.text or "" for i in tree.getroot().iter("Item")}
    taken, nodes = {int(x) for x in (spec.get("nodes") or "").split(",") if x.strip()}, tp.load_tree()
    sockets = {i for i in tp.main_graph(nodes, taken) if tp.kind(nodes[i]) == "jewel socket"}
    held = {int(s.get("nodeId")): s.get("itemId") for s in spec.iter("Socket") if int(s.get("nodeId")) in taken & sockets and texts.get(s.get("itemId"), "").strip()}
    plain = [i for i, item in held.items() if "Radius:" not in texts[item] and "Rarity: UNIQUE" not in texts[item]]
    if not plain or not sockets - taken:
        return None
    with Pob() as pob:
        info = pob.load(src)
        base = (pob.loadout(loadout, level) if loadout else info)["base"]
        worth = {i: 100 * (1 - m["dps"] / max(base["dps"], 1e-9)) + 30 * (1 - m["ehp"] / max(base["ehp"], 1e-9)) for i, m in zip(held, pob.eval_all([{"remove": [i]} for i in held]))}
    middle = held[sorted(plain, key=lambda i: (worth[i], i))[len(plain) // 2]]
    at = spec.find("Sockets")
    for old in list(at):
        if int(old.get("nodeId")) in sockets - taken:       # a jewel left behind in a socket that isn't taken any more
            at.remove(old)
    for i in sorted(sockets - taken):
        ET.SubElement(at, "Socket", nodeId=str(i), itemId=middle)
    build_xml.write(tree, dst)
    return Spread(dict.fromkeys(sockets - taken, texts[middle]), worth)


def spec_of(tree, src: Path, loadout: str | None):
    """The passive tree of one loadout in a build file, or of the open one."""
    section = tree.getroot().find("Tree")
    specs = section.findall("Spec")
    if not loadout:
        return specs[max(0, int(section.get("activeSpec") or 1) - 1)]
    spec = next((s for s in specs if s.get("title") == loadout), None)
    if spec is None:
        raise PobError(f"no passive tree in {src} is called '{loadout}'")
    return spec


def write(src: Path, dst: Path, loadout: str | None, add: set[int], remove: set[int], picks: dict[int, str], moved: dict[int, int] | None = None) -> None:
    """A copy of the build with these passives of one loadout changed. moved: {new jewel socket: the one its jewel comes from}. Refuses to write over the build itself."""
    if Path(dst).resolve() == Path(src).resolve():
        raise PobError("the result goes in a copy, never over the build itself")
    tree = build_xml.parse(src)
    spec = spec_of(tree, src, loadout)
    now = {int(x) for x in (spec.get("nodes") or "").split(",") if x.strip()}
    new = (now - remove) | add
    remove = remove | tp.locked(tp.load_tree(), new) & new   # PoB may have dropped these on opening, so the search never saw them
    spec.set("nodes", ",".join(str(i) for i in sorted(new - remove)))
    if (at := spec.find("Sockets")) is not None:
        items = {int(s.get("nodeId")): s.get("itemId") for s in at}
        for old in [s for s in at if int(s.get("nodeId")) in set(remove) | set(moved or ())]:
            at.remove(old)
        for i, was in sorted((moved or {}).items()):
            ET.SubElement(at, "Socket", nodeId=str(i), itemId=items[was])
    for url in spec.findall("URL"):  # it still holds the old tree, and PoB reads the list of passives instead
        spec.remove(url)
    over = spec.find("Overrides")
    over = ET.SubElement(spec, "Overrides") if over is None else over
    pick = over.find("AttributeOverride")
    pick = ET.SubElement(over, "AttributeOverride") if pick is None else pick
    for a in ATTRIBUTES:
        ids = {int(x) for x in (pick.get(a + "Nodes") or "").split(",") if x.strip()} - remove - add - set(picks)  # a file may still hold choices for passives it doesn't take
        pick.set(a + "Nodes", ",".join(str(i) for i in sorted(ids | {i for i, p in picks.items() if p == a})))
    build_xml.write(tree, dst)


def picks_of(spec) -> dict[int, str]:
    """What the attribute passives of one tree give in the file, {passive: "str"}."""
    return {int(x): a for pick in spec.iter("AttributeOverride") for a in ATTRIBUTES for x in (pick.get(a + "Nodes") or "").split(",") if x.strip()}


def picks_in(src: Path, loadouts: list[str]) -> dict[int, str]:
    """The same for several loadouts together. The first loadout that says so counts."""
    out: dict[int, str] = {}
    for spec in build_xml.parse(src).getroot().iter("Spec"):
        if spec.get("title") in loadouts:
            out = picks_of(spec) | out
    return out


def shared_picks(stages: list[dict], given: dict[int, str] | None = None) -> dict[int, str]:
    """One attribute for every attribute passive that serves all stages in order, as a later stage can't change an earlier pick.

    A stage: {"travel": its attribute passives, "has": attributes without them, "needs": what its gear and gems ask, "main": what
    is worth most to it}. Each stage first fills its own needs, then what later ones will lack, then its main attribute."""
    out: dict[int, str] = dict(given or {})   # given: those of stages that stay as they are

    def lack(stage: dict) -> dict[str, float]:
        given = [out[i] for i in stage["travel"] if i in out]
        return {a: stage["needs"][a] - stage["has"][a] - ATTRIBUTE_GAIN * given.count(a) for a in ATTRIBUTES}

    for n, stage in enumerate(stages):
        for i in sorted(stage["travel"] - set(out)):
            short = next((short for later in stages[n:] if max((short := lack(later)).values()) > 0), None)
            out[i] = max(ATTRIBUTES, key=lambda a: short[a]) if short else stages[-1]["main"]
    return out


def _watched(pob: Pob, names: list[str]) -> dict:
    if names:
        pob.watch(names)
    return pob.eval() if names else {}


def prove(search: Search, src: Path, loadout: str | None, result: dict, dst: Path | None = None) -> dict:
    """Write the result to a copy, load that in PoB and return what PoB makes of it. Raises when PoB disagrees."""
    tree = result["tree"]
    add, remove = tree - search.first, search.first - tree
    picks = search.picks(tree)
    with tempfile.TemporaryDirectory() as d:
        out = dst or Path(d) / src.name
        moved = result["moved"] = search.moved(tree)
        write(src, out, loadout, add, remove, picks, moved)
        with Pob() as pob:
            info = pob.load(out)
            if loadout:
                info = pob.loadout(loadout)
            info = {**info, **pob.show(search.w.skill)} if search.w.skill else look_at_the_cost(pob, info)
            info["base"] = search.w._with_skills({**info["base"], **_watched(pob, [*search.w.skills, *search.aims.skills])})
            kept = {n["id"] for n in pob.view()["nodes"] if not n.get("granted")}
            said = {f"{x['where']}: {x['line']}": int(x["where"].rpartition("(")[2][:-1]) for x in pob.unread() if x["kind"] == "passive"}
            result["situations"] = {name: (search.w.pobs[0].with_settings(inputs)["dps"], pob.with_settings(inputs)["dps"]) for name, inputs in SITUATIONS.items()}
            result["unread"] = [line for line, i in said.items() if i in add]
    culls = {i for i in add if any("Culling" in line for line in tp.stats(search.nodes[i]))}
    if culls:   # PoB counts a cull as more damage all the time: say what is left where nothing is culled
        result["culls"] = (sorted(tp.view(search.nodes[i]).get("name", "?") for i in culls), search.measure([tree - culls])[0]["dps"])
    want = (search.w.alloc - remove) | add
    if kept != want:
        lost, extra = want - kept, kept - want
        raise PobError(f"PoB does not take this tree: it drops {sorted(lost)[:8]} and adds {sorted(extra)[:8]}")
    m = info["base"]
    if moved:            # the search had a middle jewel in the new sockets, and these are the real ones
        result["m"] = {**result["m"], **{k: m[k] for k in ("dps", "ehp", "goal")}}
    if m["dps"] < result["m"]["dps"] * 0.99 or m["ehp"] < result["m"]["ehp"] * 0.99 or m["goal"] < result["m"]["goal"] * 0.99:
        raise PobError(f"PoB shows {m['dps']:,.0f} DPS and {m['ehp']:,.0f} effective life for the written tree, "
                       f"the search measured {result['m']['dps']:,.0f} and {result['m']['ehp']:,.0f}")
    return m
