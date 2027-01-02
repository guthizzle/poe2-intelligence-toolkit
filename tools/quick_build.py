#!/usr/bin/env python3
"""The routine work of a one-loadout endgame build in three commands, 15 to 30 minutes with your own thinking in between.

  python tools/quick_build.py draft "<skill>" -o start.xml              a minute: the skill in the best start the saved builds give
  python tools/try_out.py start.xml --loadout "Full juice (lvl 97)" ... --best idea.xml     your part: what makes the skill strong
  python tools/quick_build.py search idea.xml -o "<build> - dev.xml"    10 to 11 minutes: gear, tree, ascendancy, supports, buffs, build check
  python tools/task.py finish build "<build> - dev.xml" ...
  python tools/quick_build.py files "<build> - dev.xml"                 the in-game file
  python tools/quick_build.py beside "<build> - dev.xml" "<skill>" "<skill>"    a skill to clear maps with, beside the finished one

DRAFT puts the skill into every saved endgame loadout (tools/skill_test.py), takes the best, and leaves the skill alone on the
bar: other buttons, hand-typed modifiers and settings the build can't supply go. Every ascendancy is then tried with the same
gear and passives, and the best one is taken unless you name one with --ascendancy. It lends its gear only until the search
finds better, so the result is no copy of the saved build. A low number never rules out a skill.

YOUR PART is what no search finds, because PoB only counts what it is told: which parts of the skill hit, a stance, Rage or
charges and what supplies them, a condition a support needs, a unique whose text PoB doesn't read. The draft prints the skill's
parts, the supports that wait for a condition and the uniques with such text; tools/skill_brief.py lists what shares its words. On Cyclone two such ideas were
worth five times the damage. Two or three rounds of try_out.py are enough. When two ideas are close, give each a
`search --quick` (about five minutes, and it names the best enabler of each), and only the winner the full search.

--keep, --ban, --goal and --hold say what stays and what it aims for, the same words in every search
(tools/aims.py). --from-worn improves the gear it wears instead of searching a new set: right for a build whose gear is good already.

SEARCH keeps your skills, settings and typed modifiers, and searches everything else from what PoB counts. Passives of the saved
build that do nothing here go, unless you name them with --keep "passive: ...", and so do jewel sockets worth less than their passives.
It keeps resistances, rarity, chaos resistance, attributes and Spirit as tools/gear_search.py does, aims for the owner's least effective life (--life; 12,000 where none is saved),
and asks of mana that pool and flask last a juiced boss fight. It adds the campaign rewards a character has by then, turns off
settings nothing supplies any more, and ends with the build check. What that still reports is yours to fix or give a reason for.
--extra-life flask counts the worn life flask against a skill that costs life; --corruptions keeps and tries corrupted lines, --legacies those of a
Mageblood (--goal "dps * move" for a clear build); --budget says
what the set may cost. Gear whose mana lasts the fight is left out when it costs 30% of the damage: a short fight ends before the pool does.
It plans one loadout, not campaign stages. While it runs, the best build so far stands beside the output as "... - so far.xml", so a search
that is stopped isn't lost.

BESIDE leaves a finished build as it is and tries other skills in it: each on its weapon, or on the second weapon set when it needs another
(its own, a saved build's, or a rare made up in PoB), with the supports that do most for it without costing the finished skill anything. It
ranks them by how fast they clear a screen of packs. -o writes the build with one of them.

Long searches on one machine take turns, because each uses every core. For several builds at once use a machine for each.
"""
from __future__ import annotations

import argparse
import itertools
import math
import re
import subprocess
import sys
import tempfile
import textwrap
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import aims  # noqa: E402
import blind  # noqa: E402
import build_check  # noqa: E402
import job_guide  # noqa: E402
import jobs  # noqa: E402
import ledger  # noqa: E402
import whats_left  # noqa: E402
import build_stages  # noqa: E402
import builds  # noqa: E402
import engine  # noqa: E402
import engine_in  # noqa: E402
import engine_pieces  # noqa: E402
import fight_average  # noqa: E402
import fight_rows  # noqa: E402
import gear_search  # noqa: E402
import juice_boss  # noqa: E402
import make_build  # noqa: E402
import packages  # noqa: E402
import prices  # noqa: E402
import mana_fight  # noqa: E402
import mana_fix  # noqa: E402
import map_speed  # noqa: E402
import metrics  # noqa: E402
import obtainable  # noqa: E402
import pob_facts  # noqa: E402
import skill_brief  # noqa: E402
import skill_test  # noqa: E402
from skill_test import NO_SETS, rewarded, with_loadout, without_tree  # noqa: E402
import tree_path  # noqa: E402
from formula import BadFormula  # noqa: E402
from pob_headless import Pob, PobError, level_in  # noqa: E402

TOOLS = Path(__file__).resolve().parent
NEED = {"rarity": 100, "chaos": 50, "recovery": 0, "life": 12000}   # life: the least effective life to aim for; the simple builds that passed have 13,000 to 16,500
BUFFS = 4           # reserving gems added at most
DEAR = 0.05         # of the score: a buff that does this much and lacks the Spirit is said
BUFF_WORTH = 0.01   # of the score: less isn't worth a gem slot
OTHER_CLASS = 0.05  # an ascendancy has to beat the lending build's own by this much of the score
SOCKETS = 5         # jewel sockets taken for a new class, the nearest ones
ASCENDANCY = 8      # points
NOT_A_BUFF = re.compile("Meta|Travel|Invocation|Conditional|Trigger", re.I)
# Minutes each long step gets, for a search of eight; the short ones take 5 to 20 seconds each.
FIRST = (("buffs", 0), ("gear", 1.0), ("new tree", 1.7), ("ascendancy", 0), ("choices", 0), ("supports", 0), ("buffs", 0), ("settings", 0))
QUICK = (("buffs", 0), ("gear", 1.0), ("new tree", 1.7), ("gear", 0.6), ("choices", 0), ("supports", 0), ("buffs", 0), ("settings", 0))   # enough to tell two ideas apart
ROUND = (("gear", 1.3), ("new tree", 1.1), ("ascendancy", 0), ("choices", 0), ("supports", 0), ("settings", 0))   # again and again while it helps
PLANNED = 8
RING = 1.5          # minutes to tune one of two worn rings before one of them is copied
MANA_PRICE = 0.3    # of the damage: more than this isn't given up for gear whose mana lasts the fight
KEPT = 0.005        # of the finished skill's damage: what a skill beside it may cost it
HELPS = 0.04        # of the score a round must add to be worth another one


class CantBuild(Exception):
    pass


def least_life(level: int) -> float:
    """The effective life to aim for: the owner's minimum for a finished build (tools/builds.py bar), else what simple builds that passed have."""
    return (builds.least("effective life") if level >= skill_test.ENDGAME else None) or NEED["life"]


def name_of(gem) -> str:
    return gem if isinstance(gem, str) else gem["name"]


def skill_of(group: dict) -> str:
    return name_of(group["gems"][0])


def has_skill(x: dict, setting: str) -> bool:
    """Whether this PoB setting is named after a skill the loadout has, from a gem or an item, such as sigilOfPowerStages. Its value is
    the build's own choice; the final check still asks for its reason."""
    names = [name_of(gem) for group in x.get("skills", []) for gem in group["gems"]]
    names += [n for item in x.get("items", {}).values() for n in re.findall(r"Grants Skill: (?:Level \S+ )?([^\n\"]+)", item if isinstance(item, str) else str(item))]
    return any(len(n) > 4 and re.sub(r"[^a-z]", "", n.lower()) in setting.lower() for n in names)


def is_buff(name: str) -> bool:
    """It only reserves Spirit: nothing to press, nothing to link."""
    row = obtainable.gem_index().get(name.lower())
    return bool(row and row["spirit_max"] and "Persistent" in row["tags"] and not NOT_A_BUFF.search(row["tags"]))


def power(m: dict | None) -> float:
    return gear_search.power(m, NEED)


# --- ascendancies ------------------------------------------------------------
def routes(nodes: dict, asc: str) -> dict[int, list[int]]:
    """Each notable of an ascendancy -> the passives on the way to it, itself last."""
    mine = tree_path.ascendancy_nodes(nodes, asc)
    near: dict[int, set[int]] = {i: set() for i in mine}
    for i in mine:
        for c in nodes[i].get("connections", {}).values():
            if c["id"] in mine:
                near[i].add(c["id"])
                near[c["id"]].add(i)
    start = next(i for i in mine if nodes[i].get("isAscendancyStart"))
    out, edge, seen = {}, [(start, [])], {start}
    for at, way in edge:
        for j in sorted(near[at] - seen):
            seen.add(j)
            edge.append((j, [*way, j]))
            if nodes[j].get("isNotable"):
                out[j] = [*way, j]
    return out


def ascend(pob: Pob, ways: dict[int, list[int]], base: dict, rate, drop: list[int] = ()) -> tuple[list[int], dict]:
    """The passives that do most for their points, one notable after another, two at once when none helps alone.
    drop: the ones it has now. Points nothing measured wants go back to those: PoB may not see what they do."""
    have: list[int] = []
    now = pob.eval(remove=drop) if drop else base

    def best(groups) -> tuple:
        rows = []
        for new in {tuple(sorted({i for way in g for i in way if i not in have})) for g in groups}:
            if new and len(have) + len(new) <= ASCENDANCY:
                keep = {*have, *new}
                m = pob.eval(add=[i for i in keep if i not in drop], remove=[i for i in drop if i not in keep])
                rows.append(((rate(m) - rate(now)) / len(new), new, m))
        return max(rows, key=lambda r: r[0], default=(-1, (), None))

    while True:
        gain, new, m = best([w] for w in ways.values())
        if gain <= 0.001:
            gain, new, m = best(itertools.combinations(ways.values(), 2))
        if gain <= 0.001:   # nothing helps: rather its own than an empty point, unless it does harm
            gain, new, m = best([w] for w in ways.values() if set(w) <= {*drop, *have})
            if gain < -0.001:
                return have, now
        have, now = [*have, *new], m


def taken(nodes: dict, was: list[int], now: list[int]) -> str:
    """The ascendancy's new notables, and those given up for them."""
    called = lambda ids: ", ".join(tree_path.view(nodes[i])["name"] for i in ids if nodes[i].get("isNotable"))  # noqa: E731
    left = called(i for i in was if i not in now)
    return "now " + called(now) + (f". It gave up {left}: PoB may not count all of what that does, so look at it (--keep \"passive: <name>\" holds it)" if left else "")


def with_rewards(plan: dict) -> dict:
    """The plan with what the campaign gives every character."""
    x, nodes = plan["loadouts"][0], make_build.tree_data()["nodes"]
    gifts = rewarded(x["passives"], level_in(x["name"]))
    own = [i for i in x["passives"] if i not in gifts and not (isinstance(i, int) and nodes[i].get("isQuestReward"))]
    return with_loadout(plan, passives=[*own, *gifts])


# --- the work ------------------------------------------------------------------
class Twins:
    """A PoB where a support put on the main skill goes on every copy of that skill too: one gem can't have two sets of supports."""

    def __init__(self, pob, groups: list[int], seen=lambda m: m):
        self.pob, self.groups, self.seen = pob, groups, seen   # seen: what its numbers count as, for a goal of one's own

    def _all(self, gems: list[dict]) -> list[dict]:
        return [{**g, "group": k} for g in gems for k in self.groups]

    def swap(self, gems=(), **more) -> dict:
        return self.seen(self.pob.swap(gems=self._all(gems), **more))

    def apply(self, gems=(), **more) -> dict:
        return self.seen(self.pob.apply(gems=self._all(gems), **more))

    def __getattr__(self, name):
        return getattr(self.pob, name)


class Work:
    """One loadout under way: its plan, its numbers, and a PoB for each core while nothing else uses them."""

    def __init__(self, folder: Path, plan: dict, minutes: float = 6, want: aims.Aims | None = None,
                 boss: str = "full-juice-city", best_rolls: bool = False, two_rings: bool = False, from_worn: bool = False, gear_words: tuple = ()):
        self.gear_words = [str(w) for w in gear_words]   # said to gear_search.py or gear_tune.py as they are
        self.two_rings, self.from_worn, self.aims = two_rings, from_worn, want or aims.Aims()
        self.boss, self.best_rolls = boss, best_rolls
        self.folder, self.plan, self.minutes = folder, plan, minutes
        self.settled, self.extra = False, 0
        self.title, self.began, self.need = plan["loadouts"][0]["name"], time.time(), {**NEED, "aims": self.aims}
        self.skill, self.notes, self.offers = skill_of(plan["loadouts"][0]["skills"][0]), [], []
        self._crew, self.geared, self.found = None, False, None   # found: what the last long search wrote, also when it wasn't taken
        self.now: dict = self.measure([plan])[0] or self.fail(plan)
        self.mana = "fight"
        self.look()
        self.spoilt = self.over() > 0
        self.picked: dict[str, int] = {}   # choices of passives made here: {its name: the passive}
        self.best = plan, self.now   # what is handed over: a tree may be taken on trust before its gear is there
        self.so_far: Path | None = None   # where the best is kept while the search still runs

    @property
    def crew(self) -> skill_test.Crew:
        if self._crew is None:
            self._crew = skill_test.Crew()
        return self._crew

    def rest(self) -> None:
        """Close the PoBs: another tool is about to use every core."""
        if self._crew:
            self._crew.close()
            self._crew = None

    def fail(self, plan: dict):
        make_build.make(plan, self.file())  # raises with what is wrong
        raise CantBuild("PoB can't open this build")

    def file(self) -> Path:
        return self.folder / f"{uuid.uuid4().hex}.xml"

    def measure(self, plans: list[dict]) -> list[dict | None]:
        def one(pob: Pob, plan: dict) -> dict | None:
            f = self.file()
            try:
                f.write_text(make_build.compose(plan, pob, []), encoding="utf-8")
                pob.load(f)
                return self.numbers(pob)
            except (make_build.BadPlan, PobError, KeyError, ValueError):
                return None
            finally:
                f.unlink(missing_ok=True)
        return self.crew.each(one, plans)

    def numbers(self, pob: Pob) -> dict:
        """PoB's numbers for the loadout of the file it has open, with those of the skills the goal names."""
        base = pob.loadout(self.title)["base"]
        if not self.aims.skills:
            return base
        pob.watch(self.aims.skills)
        return pob.eval()

    def power(self, m: dict | None) -> float:
        return gear_search.power(m, self.need)

    def look(self) -> None:
        """How long this build's boss fight is and what flask it has, for what its mana must do."""
        pob, f = self.crew.pobs[0], self.file()
        make_build.make(self.plan, f)
        pob.load(f)
        info = pob.loadout(self.title)
        view = pob.view()
        self.extra, self.weapons = int(view["points"]["extra"]), " ".join(i["type"] for i in view["items"] if i["slot"].startswith("Weapon")).lower()
        self.need["fight"] = mana_fight.outlook(pob, info, gear_search.SURE[self.mana], self.boss) if self.mana in gear_search.SURE else None

    def over(self) -> int:
        """Passive points spent beyond what the level has."""
        return len(self.tree()) - self.points()

    def tree(self) -> set[int]:
        nodes = make_build.tree_data()["nodes"]
        main, start, _, _ = make_build.graphs(nodes, self.plan["class"], self.plan["ascendancy"])
        return {i for i in self.plan["loadouts"][0]["passives"] if isinstance(i, int) and i in main and i != start and not nodes[i].get("isFreeAllocate")}

    def points(self) -> int:
        level = level_in(self.title)
        return int(level - 1 + build_stages.quest_points(level)) + self.extra

    def score(self, m: dict | None) -> float:
        return gear_search.score(m, self.need)

    def take(self, plan: dict, m: dict | None, patient: bool = False) -> bool:
        """Go on with this plan when it scores better. patient: gear comes after it, so what gear can mend doesn't count against it."""
        if m and self.over() > 0:   # too many points is no build: any that fits is better
            old, self.plan = self.plan, plan
            if self.over() <= 0:
                self.now = m
                return True
            self.plan = old
        if not m or (self.power(m) - self.power(self.now) if patient else self.score(m) - self.score(self.now)) <= 0:
            return False
        self.plan, self.now = plan, m
        return True

    def say(self, what: str) -> None:
        m = self.now
        short = gear_search.lacks(m, self.need)
        print(f"[{(time.time() - self.began) / 60:4.1f} min] {what}: {m['dps']:,.0f} Full DPS, {m['ehp']:,.0f} effective life, rarity {m['rarity']:.0f}%, "
              f"resistances {m['fire_res']:.0f}/{m['cold_res']:.0f}/{m['lightning_res']:.0f}/{m['chaos_res']:.0f}" + (f"; short of {', '.join(short)}" if short else ""), flush=True)

    def steps(self, steps: tuple) -> None:
        for step, share in steps:
            said = getattr(self, step.replace(" ", "_"))(share)
            self.say(f"{step.removeprefix('new ')} ({said})")
            if self.over() <= 0 and (self.spoilt or self.score(self.now) > self.score(self.best[1])):
                self.best, self.spoilt = (self.plan, self.now), False
                if self.so_far:
                    self.so_far.unlink(missing_ok=True)
                    make_build.make(self.plan, self.so_far)

    # one step each
    def drop_buffs(self) -> list[str]:
        """Take out the buffs that do least until the Spirit is enough."""
        out = []
        while self.now["spirit_unreserved"] < 0:
            skills = self.plan["loadouts"][0]["skills"]
            buffs = [g for g in skills[1:] if not g.get("from") and is_buff(skill_of(g))]
            plans = [with_loadout(self.plan, skills=[g for g in skills if g is not b]) for b in buffs]
            got = [(self.power(m), skill_of(b), p, m) for b, p, m in zip(buffs, plans, self.measure(plans)) if m] if plans else []
            if not got:
                break
            _, name, self.plan, self.now = max(got, key=lambda r: r[0])
            out.append(name)
        return out

    def drop_lent_supports(self) -> list[str]:
        """Take the supports off skills that gear grants, where no number moves: they served the lending build, and a search would hold on to that piece
        for a skill set up so."""
        names = []
        for g in [g for g in self.plan["loadouts"][0]["skills"][1:] if g.get("from") and len(g["gems"]) > 1]:
            plan = with_loadout(self.plan, skills=[{**s, "gems": s["gems"][:1]} if s is g else s for s in self.plan["loadouts"][0]["skills"]])
            m = self.measure([plan])[0]
            if m and all(abs((m.get(k) or 0) - (self.now.get(k) or 0)) <= 0.001 * abs(self.now.get(k) or 0) for k in ("dps", "ehp", "mana", "spirit_unreserved", "mana_regen")):
                self.plan, self.now = plan, m
                names.append(skill_of(g))
        return names

    def fits_weapon(self, name: str) -> bool:
        """A buff such as Rhoa Mount only works while its own weapon is held."""
        need = re.search(r"while you're wielding an? ([A-Za-z ]+?)(?: or ([A-Za-z ]+?))?[.,]", skill_test.gem_text(obtainable.gem_index()[name.lower()]))
        return not need or any(w and w.lower() in self.weapons for w in need.groups())

    def buffs(self, share: float) -> str:
        """Drop what the Spirit can't pay for once the gear is new, and add the reserving gems that do most with what is left."""
        dropped = self.drop_buffs() if self.geared else []
        skills = self.plan["loadouts"][0]["skills"]
        have = {skill_of(g).lower() for g in skills}
        pool = [n for n in obtainable.allowed("skills") if is_buff(n) and n.lower() not in have and self.fits_weapon(n) and obtainable.gem_index()[n.lower()]["source"] == "gem"]
        added, too_dear = [], ""
        while len(added) < BUFFS and pool:
            plans = [with_loadout(self.plan, skills=[*skills, {"gems": [n], "level": 20, "quality": 20, "full_dps": False}]) for n in pool]
            got = self.measure(plans)
            fits = [(self.score(m), n, p, m) for n, p, m in zip(pool, plans, got) if m and m["spirit_unreserved"] >= 0]
            best = max(fits, key=lambda r: r[0], default=None)
            if (dear := max(((self.power(m), n, m) for n, m in zip(pool, got) if m and m["spirit_unreserved"] < 0), key=lambda r: r[0], default=None)) and dear[0] > self.power(self.now) + DEAR:
                too_dear = f"{dear[1]} would add {math.expm1(dear[0] - self.power(self.now)):.0%} but lacks {-dear[2]['spirit_unreserved']:.0f} Spirit: python tools/spirit_setups.py <the file> --want \"{dear[1]}\" finds what can pay for it"
            if not best or best[0] < self.score(self.now) + BUFF_WORTH:
                break
            _, n, self.plan, self.now = best
            skills = self.plan["loadouts"][0]["skills"]
            added.append(n)
            pool = [f[1] for f in fits if f[1] != n]
        said = [f"dropped {', '.join(dropped)} for lack of Spirit"] * bool(dropped) + ["added " + ", ".join(added)] * bool(added) + [too_dear] * bool(too_dear)
        return "; ".join(said) or "none worth its Spirit"

    def supports(self, share: float) -> str:
        """Every support in every slot of the main skill, from empty; the old ones stay when they do more."""
        if self.aims.support_stays(self.skill, "all"):
            return "kept yours"
        x = self.plan["loadouts"][0]
        gems = x["skills"][0]["gems"]
        stay = [name_of(g) for g in gems[skill_test.held(gems):] if self.aims.support_stays(self.skill, name_of(g))]
        twins = twins_of(x["skills"], self.skill)

        def linked(picks: list) -> dict:
            return with_loadout(self.plan, skills=[{**g, "gems": [*g["gems"][:skill_test.held(g["gems"])], *stay, *picks]} if i in twins else g for i, g in enumerate(x["skills"], 1)])
        f, crew = self.file(), self.crew
        make_build.make(linked([]), f)
        pobs = crew.pobs
        crew.pobs = [Twins(p, twins, lambda m: gear_search.aimed(m, self.need)) for p in pobs]
        d = SimpleNamespace(tries=0, waiting=[], open=lambda pob: (pob.load(f), gear_search.aimed(self.numbers(pob), self.need))[1])
        stopped = skill_test.stopped_by(self.skill, x["skills"])
        find = lambda no=lambda n: False: skill_test.find_supports(crew, d, self.skill, False, skill_test.held(gems), stay, lambda n: self.aims.no("support", n, self.skill) or stopped(n) or no(n))
        try:
            picks = find()
            waiting, d.waiting = d.waiting, []
            other = find(skill_test.ends_ailments) if any(skill_test.AILING.match(k) for k in x["config"]) and any(skill_test.ends_ailments(n) for n in picks) else None
        finally:
            crew.pobs = pobs
        plan = linked(picks)
        if other is not None:   # PoB keeps "the enemy is Chilled" ticked when a support ends the skill's own chills: count each way with what it still supplies
            plans = [self.honest(p) for p in (plan, linked(other))]
            ends, keeps = self.measure(plans)
            if keeps and (not ends or self.score(keeps) >= self.score(ends)):
                plan, picks, waiting = plans[1], other, d.waiting
            else:
                plan = plans[0]
        self.waiting = waiting
        return ("now " + ", ".join([*stay, *picks])) if self.take(plan, self.measure([plan])[0]) else "yours were better"

    def decided(self, plan: dict) -> tuple[dict, dict | None, list[str]]:
        """(the plan with the best choice at each passive that offers one, its numbers, the choices made). Left open a passive gives nothing in the
        game, and PoB counts every choice at once: Far Shot and Point Blank both."""
        nodes, m, made = make_build.tree_data()["nodes"], None, []
        for i in [i for i in plan["loadouts"][0]["passives"] if isinstance(i, int) and nodes[i].get("isMultipleChoiceVariant")]:
            names = list(tree_path.options(nodes[i]).values())
            plans = [with_loadout(plan, passives=[n if j == i else j for j in plan["loadouts"][0]["passives"]]) for n in names]
            got = [(self.score(x), -k, x) for k, x in enumerate(self.measure(plans)) if x]
            if got:
                _, k, m = max(got, key=lambda g: g[:2])
                plan = plans[-k]
                self.picked[names[-k]] = i
                made.append(names[-k])
        return plan, m, made

    def choices(self, share: float) -> str:
        """The best choice at each passive that has none yet."""
        plan, m, made = self.decided(self.plan)
        if not made:
            return "none open"
        self.plan, self.now, self.spoilt = plan, m, True   # the numbers before counted every choice, so these take their place even when lower
        return "chose " + ", ".join(made)

    def ascendancy(self, share: float) -> str:
        """The ascendancy's passives again, on the tree as it is now."""
        nodes, x, asc = make_build.tree_data()["nodes"], self.plan["loadouts"][0], self.plan["ascendancy"]
        mine = tree_path.ascendancy_nodes(nodes, asc)
        if not asc:
            return "none chosen"
        if "" in self.aims.trees() or any(self.aims.names_passive(i, "\n".join([str(tree_path.view(nodes[i]).get("name")), *tree_path.stats(nodes[i])]))
                                            for i in x["passives"] if isinstance(i, int) and i in mine):
            return "kept yours"
        gifts = rewarded(x["passives"], level_in(self.title))
        named = [i for i in x["passives"] if not isinstance(i, int) and i not in gifts and i not in self.picked]  # a passive that offers a choice, by the choice's name
        drop = [j for i in x["passives"] for j in [self.picked.get(i, i)] if isinstance(j, int) and j in mine and not nodes[j].get("isAscendancyStart")]
        if named:
            return "kept, because one of them is a choice you made"
        pob, f = self.crew.pobs[0], self.file()
        make_build.make(self.plan, f)
        pob.load(f)
        have, m = ascend(pob, routes(nodes, asc), self.numbers(pob), self.score, drop)
        gone = {str(tree_path.view(nodes[i])["name"]) for i in set(drop) - set(have)}
        plan = with_loadout(self.plan, passives=[*(i for i in x["passives"] if i not in drop and i not in self.picked), *have], skills=[g for g in x["skills"] if g.get("from") not in gone])
        if set(have) == set(drop):
            return "as it was"
        plan, m, _ = self.decided(plan)
        if not self.take(plan, m or self.measure([plan])[0]):
            return "as it was"
        return taken(nodes, drop, have)

    def honest(self, plan: dict) -> dict:
        """The plan without the enemy ailments in its settings that nothing in it causes."""
        f = self.file()
        make_build.make(plan, f)
        idle = supplied(f, self.title)[0]
        return with_loadout(plan, config={k: v for k, v in plan["loadouts"][0]["config"].items() if not (skill_test.AILING.match(k) and k.lower() in idle)})

    def settings(self, share: float) -> str:
        """Turn off what nothing in the build supplies any more, such as Power Charges after their source went: their damage isn't there. And turn
        on what it brings about by itself, such as the seconds a channelled skill with Burgeon has been held."""
        f = self.file()
        make_build.make(self.plan, f)
        x = self.plan["loadouts"][0]
        idle, own = supplied(f, self.title)   # opens PoB: once, not for each setting
        off = [k for k in x["config"] if k.lower() in idle and not has_skill(x, k)]
        alone = self.measure([with_loadout(self.plan, config={a: b for a, b in x["config"].items() if a != k}) for k in off])
        off = [k for k, m in zip(off, alone) if m and m["dps"] <= self.now["dps"] * 1.001]   # one that gives more when it is left out was set below what PoB assumes: that is the honest number
        on = {k: v for k, v in own.items() if k not in x["config"] or k.lower() in idle}   # one set higher than the build can hold is set to what it can
        off = [k for k in off if k not in on]
        if not off and not on:
            return "all supplied"
        self.plan = with_loadout(self.plan, config={**{k: v for k, v in x["config"].items() if k not in off}, **on})
        self.now, self.spoilt = self.measure([self.plan])[0] or self.fail(self.plan), self.spoilt or bool(off)
        return "; ".join([*([f"turned off {', '.join(off)}: nothing supplies it any more"] if off else []),
                          *([f"set {', '.join(f'{k} to {v:g}' for k, v in on.items())}: the build does it by itself"] if on else [])])

    def tool(self, script: str, *args, minutes: float, patient: bool = False) -> str:
        """Run one of the long searches on a copy, and go on with what it wrote."""
        self.rest()
        start, end = self.file(), self.file()
        make_build.make(self.plan, start)
        words = [str(end) if w == "OUT" else str(start) if w == "IN" else str(w) for w in args]
        try:
            done = subprocess.run([sys.executable, str(TOOLS / script), *words, "--loadout", self.title, "--minutes", f"{minutes:.2f}"],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120 * minutes + 900)
        except subprocess.TimeoutExpired:
            raise CantBuild(f"{script} hadn't finished long after its {minutes:.1f} minutes. With --average sim give it more with --minutes, or search without it and play the result with fights.py") from None
        if not done.returncode and re.search(r"(Nothing|anything) better (was )?found: no file written", done.stdout):
            return done.stdout
        if done.returncode or not end.exists():
            raise CantBuild(f"{script} stopped:\n{(done.stderr or done.stdout)[-1500:]}")
        plan = make_build.plan_of(end, self.title)
        m = self.measure([plan])[0]
        self.found = (plan, m) if m else None
        if not self.take(plan, m, patient):
            self.notes = ["what it found was no better"]
            self.settled = script == "tree_weights.py"
        elif script == "tree_weights.py":
            self.settled = False
        return done.stdout

    def life_words(self) -> list[str]:
        """The life a second the caller counts on, for the searches this one runs."""
        return ["--extra-life", f"{mana_fix.EXTRA['life']:.0f}"] if mana_fix.EXTRA["life"] else []

    def gear(self, share: float) -> str:
        self.geared, was = True, self.plan
        same = lambda said: "" if self.plan is not was else "; the gear stays" + (f", because no set it tried mends {m[1]}" if (m := re.search(r"STILL SHORT OF: (.+)", said)) else ", nothing tried was better")  # noqa: E731
        if self.from_worn:
            said = self.tool("gear_tune.py", "IN", "-o", "OUT", "--life", self.need["life"], "--rarity", self.need["rarity"], "--boss", self.boss, "--runes", "--bases",
                             *["--best-rolls"] * self.best_rolls, *self.gear_words, *self.life_words(), *self.aims.words(), minutes=share * self.minutes / PLANNED)
            return re.search(r"(\d+ changes|Nothing better found|Out of time)", said)[1] + same(said)
        said = self.tool("gear_search.py", "IN", "-o", "OUT", "--life", self.need["life"], "--mana", self.mana, *["--no-corrupted"] * ("--corruptions" not in self.gear_words), "--boss", self.boss,
                         *["--best-rolls"] * self.best_rolls, *["--two-rings"] * self.two_rings, *self.gear_words, *self.life_words(), *self.aims.words(), minutes=share * self.minutes / PLANNED)
        if self.plan is was and "WORN GEAR OVER THE BUDGET" in said and re.search(r"^In all ", said, re.M) and self.found:
            # gear the money can't buy is no gear: a build never kept it just because it scores better (2027-01-02: a 12,000 div set stood in a half-a-mirror search)
            (self.plan, self.now), self.spoilt = self.found, True
            return re.search(r"([\d,]+ tries)", said)[1] + "; the gear it wore costs more than the budget, so it went, though it scored better"
        self.offers = [line for line in said.splitlines() if line.startswith(("CHOSEN LINES", "Each dropped copy"))]
        return re.search(r"([\d,]+ tries)", said)[1] + same(said)

    def ring(self, other: dict) -> str:
        """Which of the two worn rings is copied. Each is tuned alone first: the copied ring has to give what the other one gave,
        or the search takes the lost resistances out of the helmet and the amulet (2027-01-01). other: the items that copy Ring 2."""
        best = None
        for kept, plan in (("Ring 1", self.plan), ("Ring 2", with_loadout(self.plan, items=other))):
            m = self.measure([plan])[0]
            if not m:
                continue
            self.plan, self.now = plan, m
            self.tool("gear_tune.py", "IN", "-o", "OUT", "--slots", kept, "--life", self.need["life"], "--rarity", self.need["rarity"], "--boss", self.boss, "--bases",
                      *["--best-rolls"] * self.best_rolls, *self.gear_words, *self.life_words(), *self.aims.words(), minutes=RING)
            if best is None or self.score(self.now) > best[0]:
                best = self.score(self.now), self.plan, self.now, kept
        if not best:
            raise CantBuild("PoB can't read this build with Kalandra's Touch in either ring slot. --two-rings leaves the rings as they are")
        _, self.plan, self.now, kept = best
        self.best = self.plan, self.now
        return f"one ring, copied by Kalandra's Touch: the one in {kept}, tuned alone to make up for the other"

    def whole_fight(self, plan: dict, p) -> dict | None:
        """The numbers of a plan with this package over a whole fight: its state holds for its share of it, and is gone for the rest. `measured` keeps both sides."""
        got = self.measured = self.measure([plan, packages.lapsed(plan, p)])
        return p.at("boss", *got) if all(got) else None

    def packages(self, most: int, build: Path | None = None) -> str:
        """The enablers that promise most, each with its payoffs and gear and tree of its own. One stays only when the whole build then scores better than without it."""
        if gone := packages.missing():
            self.tried = [f"none tried, {gone}"]
            return gone
        self.rest()
        f, told = self.file(), []
        make_build.make(self.plan, f)
        with packages.Rank(f, self.title) as r:
            found = r.run()
            if build:
                packages.save_look(build, r, found)
            self.rest()
            held = self.aims.slots(self.plan["loadouts"][0]["items"])
            free = [p for p in r.worth_trying(found) if not self.aims.no("item", p.name) and not p.slots & held and not (p.gems and self.aims.support_stays(self.skill, "all")) and not (p.back and "" in self.aims.trees())]
            tries = [(p, r.put_on(self.plan, p)) for p in free[:most]]
        without = self.plan, self.now, self.aims
        best, score = None, self.score(self.now)
        for p, plan in tries:
            self.plan, self.aims = plan, aims.Aims(**{**without[2].said, "keep": [*without[2].said["keep"], *p.keeps]}, name=without[2].name)
            self.now = self.measure([plan])[0]
            top, guess = None, p.unproven == "a guess"
            for step, share in (("gear", 1.0), ("new_tree", 1.1), ("gear", 0.6)) if self.now else ():
                try:
                    getattr(self, step)(share)
                except CantBuild as e:
                    told.append(f"{packages.said(p)}: {str(e).splitlines()[0]}")
                    break
                m = self.whole_fight(self.plan, p)
                if m and self.over() <= 0 and (top is None or self.score(m) > top[0]):
                    top = self.score(m), m, self.plan, self.measured
            if not top:
                told.append(f"{packages.said(p)}: no build that works came of it")
            else:
                lacks = gear_search.lacks(top[1], self.need)
                won = top[0] > score
                pays = next((x / 20 for x in range(21) if self.score(p.at("boss", *top[3], part=x / 20)) > score), None)     # the least share of the fight at which it wins
                why = f"score {top[0] - score:+.3f} against the best so far, its state at {p.shares['boss'][0]:.0%} of the fight" + (f", which is UNPROVEN ({p.unproven}): it "
                    + (f"wins from {pays:.0%} of the fight on" if pays is not None else "would lose even if the state always held") if p.unproven else "") + (f"; still short of {', '.join(lacks)}" if lacks else "")
                if build:
                    packages.save(build, self.title, "boss", p, without[1], top[1], won and not guess, why)
                told.append(f"{packages.said(p)} ({packages.called(p.state)}) {'WON' if won else 'lost'}: {top[1]['dps'] / without[1]['dps'] - 1:+.0%} damage, {top[1]['ehp'] / without[1]['ehp'] - 1:+.0%} effective life; {why}")
                if won and guess:      # nobody settled its share, so the build goes on without it, and this one lies beside it
                    beside = Path(build or "build.xml").with_name(f"{Path(build or 'build.xml').stem} - unproven, {re.sub(r'[^A-Za-z ]', '', p.name)}.xml")
                    if build:
                        beside.unlink(missing_ok=True)
                        make_build.make(top[2], beside)
                    told[-1] += f". The build goes on without it; with it: {beside}"
                elif won:
                    best, score = (top[2], top[1], self.aims, p), top[0]
            self.plan, self.now, self.aims = without
            self.need["aims"] = self.aims
        if best:
            self.plan, self.now, self.aims, p = best
            self.need["aims"], self.best = self.aims, best[:2]
            self.package = p
        self.tried = [*told, *(f"{packages.said(p)} ({packages.called(p.state)}) not followed: {p.gain['boss']:+.0%} damage and {p.life:+.0%} effective life on the gear before" for p in found if p.deep and p.adds > packages.FELT and p not in [t[0] for t in tries])]
        return f"{len(found)} enablers looked at, {len(tries)} given gear and tree of their own, " + (f"{packages.said(best[3])} stays" if best else "none stays")

    def optimise(self, *more, minutes: float) -> str:
        x, nodes = self.plan["loadouts"][0], make_build.tree_data()["nodes"]
        if x["items"].get("Weapon 2") and any(i == skill_test.GIANT or isinstance(i, int) and nodes[i].get("name") == skill_test.GIANT for i in x["passives"]):
            more = (*more, "--keep", f"passive: {skill_test.GIANT}")   # without it the second weapon falls, and with it the build
        said = self.tool("tree_weights.py", "optimise", "IN", "--write", "OUT", "--no-log", "--ehp-weight", "0.1", "--life-goal", self.need["life"],
                         "--extra-mana", f"{mana_fight.spare(self.now, self.need['fight']):.0f}", "--points", self.points(), *self.life_words(), *more,
                         *self.aims.words(), minutes=minutes, patient=True)
        self.notes = [line for line in said.splitlines() if line.startswith(("given back, and PoB", "NOT FINISHED", "DECIDE", "  --on ", "Off too", "Jewels to put", "jewel socket "))]
        return re.search(r"(\d+) trees measured", said)[1] + " trees"

    def new_tree(self, share: float) -> str:
        """The tree searched whole. Passives of the saved build that do nothing for this skill go first; a class without a tree gets one from nothing."""
        nodes, minutes = make_build.tree_data()["nodes"], share * self.minutes / PLANNED
        mine = self.tree()
        if not any(nodes[i].get("isNotable") for i in mine):
            return self.optimise("--from-nothing", minutes=minutes)
        f, pob = self.file(), self.crew.pobs[0]
        make_build.make(self.plan, f)
        pob.load(f)
        pob.loadout(self.title)
        idle = {n["id"] for n in pob.inert()["nodes"]}
        jewels = self.plan["loadouts"][0]["jewels"]
        if "" in self.aims.trees():
            return self.optimise(minutes=minutes)
        stay = {i for i in mine if self.aims.names_passive(i, f"{tree_path.view(nodes[i]).get('name', '')} {' '.join(tree_path.stats(nodes[i]))}")}
        stay |= {passive["id"] for _, passive in build_check.hands(pob.view()) if passive}   # PoB lets go of it, the game doesn't
        gone = self.give_back(idle - stay - {int(i) for i in jewels})
        return f"{gone} idle passives out, {self.optimise(minutes=minutes)}"

    def without(self, gone: set[int]) -> dict:
        x = self.plan["loadouts"][0]
        return with_loadout(self.plan, passives=[i for i in x["passives"] if i not in gone], jewels={k: v for k, v in x["jewels"].items() if int(k) not in gone},
                            attributes={k: [i for i in v if i not in gone] if isinstance(v, list) else v for k, v in x["attributes"].items()})

    def give_back(self, idle: set[int]) -> int:
        """Take out what does nothing and carries nothing. How many passives that was."""
        main, start, _, _ = make_build.graphs(make_build.tree_data()["nodes"], self.plan["class"], self.plan["ascendancy"])
        gone = loose(main, start, self.tree(), idle)
        plan = self.without(gone) if gone else None
        if plan and (m := self.measure([plan])[0]):
            self.plan, self.now = plan, m
            return len(gone)
        return 0


def loose(graph: dict[int, set[int]], start: int, tree: set[int], idle: set[int]) -> set[int]:
    """The idle passives nothing else hangs on, and those that then carry nothing."""
    gone: set[int] = set()
    while True:
        more = next((i for i in sorted(idle & tree - gone) if (left := tree - gone - {i}) <= tree_path.connected(graph, start, left | {start})), None)
        if more is None:
            return gone
        gone.add(more)


# --- draft -----------------------------------------------------------------------
LIMB = re.compile(r"(Arm|Leg) \d")


def bare(plan: dict) -> dict:
    """The skill, what gear and passives grant, and buffs that only reserve Spirit. Without the lending build's arms and legs: no money buys them,
    and they are lost at a death [keyword/limb-modification]."""
    x = plan["loadouts"][0]
    return with_loadout(plan, custom={}, items={s: i for s, i in x["items"].items() if not LIMB.match(s)}, skills=[x["skills"][0], *(g for g in x["skills"][1:] if g.get("from") or is_buff(skill_of(g)))])


def supplied(file: Path, title: str) -> tuple[list[str], dict[str, float]]:
    """(settings ticked in this build that it doesn't supply, settings left off that it does supply with their value), by build_check."""
    found = [f for f in build_check.conditions(file, title) if f["id"].startswith("condition:")]
    return (sorted({f["id"].partition("@")[0].partition(":")[2] for f in found if f["level"] == "fail" or f.get("unsupplied")}),
            {k: v for f in found for k, v in f.get("set", {}).items()})


def classes(w: Work, only: str | None = None) -> list[tuple[float, str, str, list[int], dict]]:
    """Every ascendancy on the same gear and passives, best first: (score, class, ascendancy, its passives, numbers)."""
    tree, plain = make_build.tree_data(), without_tree(w.plan)

    def one(pob: Pob, job: tuple[str, str]):
        f = w.file()
        try:
            f.write_text(make_build.compose({**plain, "class": job[0], "ascendancy": job[1]}, pob, []), encoding="utf-8")
            pob.load(f)
            have, m = ascend(pob, routes(tree["nodes"], job[1]), pob.loadout(w.title)["base"], power)
            return power(m), *job, have, m
        except (make_build.BadPlan, PobError, KeyError, ValueError, StopIteration):
            return -1e9, *job, [], None
        finally:
            f.unlink(missing_ok=True)
    jobs = [(c["name"], a["name"]) for c in tree["classes"].values() for a in c["ascendancies"].values() if isinstance(a, dict) and a.get("name")]
    if only and only.lower() in {a.lower() for _, a in jobs}:
        jobs = [j for j in jobs if j[1].lower() == only.lower() or j[1] == w.plan["ascendancy"]]
    return sorted((r for r in w.crew.each(one, jobs) if r[4]), key=lambda r: -r[0])


def change_class(plan: dict, cls: str, asc: str, passives: list[int]) -> dict:
    """The plan for another class: its ascendancy, and the lending build's plain jewels in the nearest sockets. The tree comes later."""
    nodes, x = make_build.tree_data()["nodes"], plan["loadouts"][0]
    givers = [None, *x["items"], *(nodes[i]["name"] if isinstance(i, int) else i for i in passives)]
    main, start, _, _ = make_build.graphs(nodes, cls, asc)
    far, edge = {start: 0}, [start]
    for u in edge:
        for v in sorted(main[u]):
            if v not in far:
                far[v] = far[u] + 1
                edge.append(v)
    sockets = [i for i in edge if nodes[i].get("isJewelSocket")]
    jewels = [j for j in x["jewels"].values() if "Radius" not in (j if isinstance(j, str) else "")][:SOCKETS]
    placed = dict(zip(map(str, sockets), jewels))
    return {**with_loadout(plan, passives=[*rewarded(x["passives"], level_in(x["name"])), *passives, *map(int, placed)], **NO_SETS, attributes={}, jewels=placed,
                           skills=[g for g in x["skills"] if g.get("from") in givers]), "class": cls, "ascendancy": asc}


def in_hand(plan: dict) -> list[dict]:
    """The ways a plan whose tree is new can go on holding its weapons: as it is, or, when the passive that held the pair stayed behind, without
    the second weapon, and for a two-handed one also with the way to Giant's Blood."""
    x, nodes = plan["loadouts"][0], make_build.tree_data()["nodes"]
    one, two = (skill_test.weapon_kind(x["items"].get(s)) for s in ("Weapon 1", "Weapon 2"))
    words = next((words for first, second, words in build_check.HANDS if first.search(one) and second.search(two)), None) if two else None
    big = one in skill_test.TWO_HANDS and "Two Hand" in one
    if not words or big and skill_test.two_in_one_hand(x) or any(words.search(s) for i in x["passives"] if isinstance(i, int) for s in tree_path.stats(nodes[i])):
        return [plan]
    return [*[with_loadout(plan, passives=[*x["passives"], skill_test.GIANT])] * big, skill_test.wear(plan, [{"slot": "Weapon 2", "raw": ""}])]


def parts(w: Work) -> list[tuple[int, dict]]:
    """The numbers of each of the skill's stat sets: what a stance, a perfect timing or an enhanced version does."""
    x = w.plan["loadouts"][0]
    plans = [with_loadout(w.plan, skills=[{**x["skills"][0], "stat_set": k}, *x["skills"][1:]]) for k in range(1, 5)]
    out: list[tuple[int, dict]] = []
    for k, m in enumerate(w.measure(plans), 1):
        if m and m["dps"] > 0 and all(abs(m["dps"] - o["dps"]) > 1 for _, o in out):
            out.append((k, m))
    return out


def two_weapons(w: Work) -> str:
    """What a second weapon like the first would do, for a skill that can be used with two."""
    found = None if w.plan["loadouts"][0]["items"].get("Weapon 2") else skill_test.second_weapon(w.plan, w.skill)
    if not found:
        return ""
    plan, held = found
    big = held and plan["loadouts"][0]["passives"] != w.plan["loadouts"][0]["passives"]
    m = w.measure([plan])[0]
    if not m or not m["dps"]:
        return ""
    return (f"A second weapon like the first{', with Giant' + chr(39) + 's Blood to hold it' if big else ''}: {m['dps']:,.0f} "
            f"(\"item: Weapon 2 = copy of Weapon 1{'; passive: +Giant' + chr(39) + 's Blood' if big else ''}\")"
            ". PoB counts the hits of both weapons by itself, so its count stays 1")


def own_engine(plan: dict, skill: str) -> list[str]:
    """What the class alone could do with this skill and the build doesn't (tools/engine.py)."""
    x, nodes = plan["loadouts"][0], make_build.tree_data()["nodes"]
    worn = " ".join([*x["items"].values(), *x["jewels"].values(), *(str((nodes.get(i) or nodes.get(str(i)) or {}).get("name")) for i in x["passives"])])
    why = engine.missing(skill, plan.get("ascendancy") or "", worn)
    return [f"ITS OWN ENGINE IS MISSING: {why}. A search doesn't find that by itself, and its pieces look weak one at a time. Put them all on at once (python tools/engine.py \"{skill}\" --class \"{plan['ascendancy']}\")."] if why else []


def with_engine(plan: dict, skill: str, bare: str = "") -> dict:
    """The plan with what Path of Building leaves out of its engine put in. Refuses when a part is still missing: a strong build showed 2% of its damage that way."""
    if bare:
        print(f"SEARCHED WITHOUT ITS ENGINE, on request: {bare}. The number says nothing about the idea")
        return plan
    plan, said = engine_in.put_in(plan, skill)
    print("".join(f"Put in, as Path of Building leaves it out: {line}\n" for line in said), end="")
    if left := [*engine_in.still_open(plan, skill), *own_engine(plan, skill)]:
        raise CantBuild("a quick search would say nothing about this idea, as its engine isn't in: " + " | ".join(left) +
                        f" First: python tools/engine_pieces.py <draft> -o idea.xml --engine \"<the one you choose>\", or put the piece on with try_out.py. It can't work here, or you leave it out on purpose? --bare \"<why>\"")
    return plan


def engine_first(a: argparse.Namespace) -> int:
    """A quick search on a copy with the engine in. Before anything reads the build: playing the fight out works from the file, and an engine put in later isn't played."""
    plan = make_build.plan_of(a.build, a.loadout)
    if len(plan["loadouts"]) > 1:
        raise CantBuild(f"name the loadout with --loadout: {', '.join(x['name'] for x in plan['loadouts'])}")
    plan = with_engine(plan, skill_of(plan["loadouts"][0]["skills"][0]), a.bare)
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / a.build.name
        make_build.make(plan, file)
        sys.argv[1:] = [str(file) if Path(w) == a.build else w for w in sys.argv[1:]] + ["--engine-in"]
        return main()


def tricks(skill: str, ascendancy: str) -> list[str]:
    """The checked combinations task.py start couldn't show yet: the job named neither the skill nor the ascendancy it became."""
    told, asc = ledger.named_in((jobs.current() or {}).get("job", ""))
    return [] if blind.subject() else ledger.tricks({skill} - told, "" if asc == ascendancy else ascendancy, 4)


def draft(a: argparse.Namespace, folder: Path) -> int:
    if a.out.exists():
        raise CantBuild(f"{a.out} exists already. Give another name: this never writes over a build.")
    if bad := obtainable.check_gem(a.skill):
        raise CantBuild(f"{a.skill}: {bad[1]}")
    if why := skill_test.alone(a.skill, a.inside):
        raise CantBuild(why)
    giver = skill_test.giver_of(a.skill)
    giver = giver if giver and giver[1] else None
    if giver and a.ascendancy and a.ascendancy.lower() != giver[1].lower():
        raise CantBuild(f"only {giver[1]} has {a.skill}, from {giver[0]}")
    lend = skill_test.donors
    if a.without:
        skill_test.donors = lambda at=0: [d for d in lend(at) if a.without.lower() not in str(d[0]).lower()]
    try:
        deep, _ = skill_test.run(SimpleNamespace(skill=a.skill, inside=a.inside, donor=a.donor, loadout=a.loadout, at=0, uniques=True, level=20, quality=20, stages=a.stages, lineage=False, long=False), folder)
    finally:
        skill_test.donors = lend
    if not deep:
        raise CantBuild(f"no saved endgame build could take {a.skill}: give --donor and --loadout, or start with tools/make_build.py")
    d = deep[0]
    plan = d.wearing()
    x = plan["loadouts"][0]
    x["name"], hands = build_stages.title(build_stages.of("", level_in(x["name"])).id, level_in(x["name"])), ""
    if giver and skill_test.TREE in x["custom"]:   # another ascendancy's build lent only its gear
        ids = {n["name"]: i for i, n in make_build.tree_data()["nodes"].items() if isinstance(n, dict) and n.get("ascendancyName") == giver[1]}
        at = ids.get(giver[0]) or next(i for i, n in make_build.tree_data()["nodes"].items() if isinstance(n, dict) and n.get("ascendancyName") == giver[1] and giver[0] in tree_path.options(n).values())
        way = routes(make_build.tree_data()["nodes"], giver[1])[at]
        plan = in_hand(change_class(plan, plan["class"], giver[1], way if giver[0] in ids else [*way[:-1], giver[0]]))[0]   # a choice is taken by its name
    w = Work(folder, with_rewards(bare(plan)))
    try:
        w.drop_buffs()
        settled = w.settings(0)
        ranked = [] if giver else classes(w, a.ascendancy)   # only one ascendancy grants it
        own = next((r for r in ranked if r[2] == w.plan["ascendancy"]), None)
        pick = next((r for r in ranked if r[2].lower() == a.ascendancy.lower()), None) if a.ascendancy else ranked[0] if ranked else None
        if a.ascendancy and not pick and not giver:
            raise CantBuild(f"no ascendancy {a.ascendancy!r}; there are {', '.join(sorted(r[2] for r in ranked))}")
        lent = w.plan["ascendancy"] or w.plan["class"]
        if pick and pick[2] != w.plan["ascendancy"] and (a.ascendancy or not own or pick[0] > own[0] + OTHER_CLASS):
            ways = in_hand(change_class(w.plan, *pick[1:4]))
            m, plan = max(((power(m), -i), m, p) for i, (m, p) in enumerate(zip(w.measure(ways), ways)))[1:]
            w.plan, w.now = plan, m or w.fail(plan)
            if len(ways) > 1:
                hands = "Giant's Blood is on the new tree, to hold both weapons" if skill_test.two_in_one_hand(plan["loadouts"][0]) else "one two-handed weapon: the way to Giant's Blood isn't worth the second"
            elif not plan["loadouts"][0]["items"].get("Weapon 2") and x["items"].get("Weapon 2"):
                hands = "the other hand is empty: the passive that let the lending build hold something there isn't on the new tree"
        w.choices(0)
        lent_supports = w.drop_lent_supports()
        found, second, hidden = parts(w), two_weapons(w), skill_brief.unread_lines(w.crew.pobs[0], w.skill)
        make_build.make(w.plan, a.out)
    finally:
        w.rest()
    nodes = make_build.tree_data()["nodes"]
    print(f"Started from {d.donor[0].stem.removesuffix(' - dev')} ({lent}), one of {len(lend())} saved endgame loadouts.")
    w.say("draft")
    if lent_supports:
        print(f"Supports taken off, as no number moved: those on {', '.join(lent_supports)}, which the gear grants. The search may now change that gear")
    if settled != "all supplied":
        print(f"{settled[0].upper()}{settled[1:]}")
    if d.hands or hands:
        print(f"Weapons: {'; '.join(t for t in (d.hands, hands) if t)}")
    print("\nAscendancies on the same gear and passives (damage, effective life):" if ranked else f"\n{giver[1]} only: {giver[0]} grants {a.skill}")
    for r in ranked[:6]:
        print(f"- {r[2]}: {r[4]['dps']:,.0f}, {r[4]['ehp']:,.0f} with {', '.join(nodes[i]['name'] for i in r[3] if nodes[i].get('isNotable'))}" + (" (taken)" if r[2] == w.plan["ascendancy"] else ""))
    if len(found) > 1:
        print(f"\n{a.skill} has {len(found)} forms. Now it counts the first only. "
              f"One that hits beside the first goes in with \"also: {a.skill}, form <n>\"; one that has the first one's damage in it (read both in PoB or on the gem) counts instead, with \"form: {a.skill} = <n>\"")
        print("\n".join(f"- form {k}: {m['dps']:,.0f}" for k, m in found))
    if why := skill_test.staged(a.skill, a.stages):
        print(f"\n{why}")
    if second:
        print("\n" + second)
    if d.waiting:
        print("\nSupports that would do more if the build met their condition:")
        print("\n".join(f"- {s['new']}: {s['dps_pct']:+.0f}%" for s in d.waiting))
    if found := tricks(a.skill, w.plan["ascendancy"]):
        print(f"\nSaved tricks and pairings with {a.skill} or {w.plan['ascendancy']} (try them, trust none that isn't proven):\n" + "\n".join(f"- {textwrap.shorten(x, 420, placeholder=' ...')}" for x in found))
    print("\n".join(["", *engine.made(a.skill), *engine.table(a.skill, n=5), *own_engine(w.plan, a.skill)]))
    print("\n".join([*hidden, "", *beyond(a.out, w.title, w.skill)]))
    print(f"\nWrote {a.out}. The tree and gear still belong to another skill, so the number is no verdict on {a.skill}.\n"
          f"Next, the engine: python tools/engine.py \"{a.skill}\". Then its pieces, measured on this draft with each engine whole (about a minute for each):\n"
          f"  python tools/engine_pieces.py \"{a.out}\"   and -o idea.xml --engine \"<the one you choose>\"\n"
          f"Your own pieces on top: python tools/try_out.py idea.xml --loadout \"{w.title}\" \"<idea>\" \"<idea>\" --best better.xml\n"
          f"and python tools/quick_build.py search idea.xml -o \"<build> - dev.xml\"")
    return 0


# --- search and files ---------------------------------------------------------------
def not_in_game(build: Path, plan: dict, stay: set[str]) -> list[str]:
    """What 1.0 doesn't have among the things a search leaves alone: gems, and the gear in the slots to keep."""
    found = [thing for level, _, thing, _ in obtainable.check_xml(build, gems_only=True) if level == "FAIL"]
    for slot, item in plan["loadouts"][0]["items"].items():
        if isinstance(item, str) and slot in stay:
            found += [thing for level, thing, _ in obtainable.check_item(item) if level == "FAIL"]
    return sorted(set(found))


def twins_of(groups: list[dict], skill: str) -> list[int]:
    """The numbers of the main skill's groups that take its supports. An item may give the main skill itself (Earthbound's Spark); its other copies from items stay."""
    return [i for i, g in enumerate(groups, 1) if skill_of(g) == skill and (i == 1 or not g.get("from"))]


def one_ring(x: dict, stay: set[str]) -> dict | None:
    """Kalandra's Touch opposite the one ring that is searched. From the start, or the search would hold on to two rings nobody buys.
    Gives the items that copy the other ring instead, when two rings of their own were worn and either may stay."""
    items = {k: v if isinstance(v, str) else str(v) for k, v in x["items"].items()}
    slot = gear_search.copy_slot(items, level_in(x["name"]), stay)
    if slot and slot == x["skills"][0].get("from"):
        return   # it gives the main skill
    if slot and gear_search.KALANDRA not in items.get(slot, ""):
        with Pob() as pob:
            touch = pob.item_text(unique=gear_search.KALANDRA)["raw"]
        lost, gave = x["items"].get(slot), {g.get("from") for g in x["skills"]} & {"Ring 1", "Ring 2"}
        x["items"][slot] = touch
        x["skills"] = [g for g in x["skills"] if g.get("from") != slot]
        if lost and slot == "Ring 2" and x["items"].get("Ring 1") and not gave:
            return {**x["items"], "Ring 1": touch, "Ring 2": lost}
    return None


def wanted(a: argparse.Namespace, plan: dict, folder: Path) -> tuple[aims.Aims, set[str]]:
    """(what the caller keeps, bans and aims for; the slots whose item stays). Refuses words that fit nothing here."""
    a.keep = [*a.keep, *(f"passive: {k}" for k in a.keep_passive), *["support: all"] * a.keep_supports]
    want, x = aims.of(a), plan["loadouts"][0]
    if not want.keep:
        return want, set()
    f, nodes = folder / "wanted.xml", make_build.tree_data()["nodes"]
    make_build.make(plan, f)
    with Pob() as pob:
        pob.load(f)
        pob.loadout(x["name"])
        items = pob.describe()["items"]
    f.unlink()
    seen = {i: tree_path.view(nodes[i], plan["class"], plan["ascendancy"]) for i in x["passives"] if isinstance(i, int)}   # a class can see one by another name
    chosen = {-k: i for k, i in enumerate(x["passives"], 1) if not isinstance(i, int)}   # what a passive with a choice was set to, by its name
    want.refuse_missing(items=items, passives={i: "\n".join([str(n.get("name")), *tree_path.stats(n)]) for i, n in seen.items()} | chosen,
                        supports=[(skill_of(g), name_of(n)) for g in x["skills"] for n in g["gems"][1:]])
    return want, want.slots(items)


def flask_life(items: dict[str, str], seconds: float) -> float:
    """Life a second over a fight this long from the life flask worn, pressed as often as it is full enough: PoB counts none. 0 without a flask."""
    for slot, raw in items.items():
        if slot.startswith("Flask") and (found := pob_facts.flask_in(raw, "life")):
            f = found[1]
            return min(f["amount"] / f["seconds"], f["charges"] // f["charges_used"] * f["amount"] / max(seconds, f["seconds"]))
    return 0.0


def beyond(build: Path, title: str, skill: str, boss: str = "") -> list[str]:
    """What Full DPS doesn't show and a search doesn't look for: the ailments on the boss, which something could spend or wait for, and the uses a pack takes."""
    import ailments
    import pack_clear
    import review_checks
    out = []
    with Pob() as pob:
        pob.load(build)
        info = pob.loadout(title)
        try:
            r = ailments.on_boss(pob, info, boss)
            up = [f"{ailments.SAID[k]} {ailments.said(k, e)}" for k, e in r["enemy"].items() if e["by"] and (e.get("share") or 0) >= 0.05]
            out += [f"On the boss: {'; '.join(up) or 'no ailment stays on'}." + (" A skill or support that spends or waits for one can be worth more than plain hits: look for it before the search" if up else "")]
        except (PobError, KeyError, ValueError) as e:
            out.append(f"Ailments on the boss couldn't be worked out ({e}): python tools/ailments.py")
        pob.loadout(title)
        try:
            c = pack_clear.measure(pob, info, skill)
            out.append(f"Packs: {c['uses'] / c['packs']:.1f} uses a pack, {c['packs_ps']:.2f} packs a second, one use covers {pack_clear.covers(c)}. PoB counts one enemy, so area, projectiles and forks show here only")
        except (PobError, KeyError, ValueError) as e:
            out.append(f"Packs couldn't be worked out ({e})")
        try:
            fast, how = map_speed.fastest(map_speed.travel(info["base"], pob.costs(), pob.gem_text()["groups"]), pob.describe()["items"])
            asked = builds.least("travel speed")
            out.append(f"Travel: {fast:.1f} m/s, {how}" + (f". The owner asks for {asked:g}: it comes from gear, so wear it from the start and hold it in the search (--hold \"move >= ...\")" if asked and fast < asked else ""))
            out.append(f"Held: {review_checks.while_using(info['base'], info['context']['main_skill'])}. Say so wherever the build is described")
        except (PobError, KeyError, ValueError) as e:
            out.append(f"Travel couldn't be worked out ({e})")
    return out


def checked(build: Path, boss: str) -> dict:
    """The build check, which counts no life the caller only said: a build has to live without a flask, or name its reason."""
    said, mana_fix.EXTRA["life"] = mana_fix.EXTRA["life"], 0.0
    try:
        return build_check.check(build, preset="" if boss == "full-juice-city" else boss)
    finally:
        mana_fix.EXTRA["life"] = said


def weaker(before: float, after: float) -> str:
    """The warning for a search that ended with less damage than the build it was given, or ''."""
    if after >= 0.97 * before:
        return ""
    return (f"WARNING: it ends with {1 - after / before:.0%} less damage than it began with ({before:,.0f} to {after:,.0f} DPS). That is right only if the start "
            "lacked resistances, rarity, life or mana. If it didn't, keep the old build and name what it lost with --keep (tools/aims.py), or improve the gear it wears with --from-worn.\n")


def search(a: argparse.Namespace, folder: Path) -> int:
    if a.out.exists():
        raise CantBuild(f"{a.out} exists already. Give another name: this never writes over a build.")
    plan = make_build.plan_of(a.build, a.loadout)
    if len(plan["loadouts"]) > 1:
        raise CantBuild(f"name the loadout with --loadout: {', '.join(x['name'] for x in plan['loadouts'])}")
    if level_in(plan["loadouts"][0]["name"]) is None:
        raise CantBuild("the loadout needs its level in its name, such as \"Full juice (lvl 95)\"")
    heart = {} if getattr(a, "drop_engine", False) else engine_pieces.kept_by_search(plan["loadouts"][0], skill_of(plan["loadouts"][0]["skills"][0]))
    heart = {k: v for k, v in heart.items() if not any(k.lower() in b.lower() for b in a.ban)}
    a.keep = [*a.keep, *heart.values()]
    want, stay = wanted(a, plan, folder)
    if heart:
        print(f"Stays on, as the engine rests on it and Path of Building doesn't count what it gives back: {', '.join(heart)}. --drop-engine lets the search take it off")
    if gone := not_in_game(a.build, plan, stay):
        raise CantBuild(f"1.0 doesn't have {'; '.join(gone)}, and the search would keep it. Put something else there first")
    other = None
    if not a.two_rings:
        other = one_ring(plan["loadouts"][0], stay)
    words = [*(("--corruptions", a.corruptions) if a.corruptions else ()), *["--legacies"] * bool(getattr(a, "legacies", False)), *(("--budget", a.budget, "--price-worn") if a.budget and not a.from_worn else ())]
    w = Work(folder, with_rewards(plan), a.minutes, want, a.boss, a.best_rolls, a.two_rings, a.from_worn, words)
    if waits := engine_pieces.undecided(w.skill):
        raise CantBuild(waits)
    if not_yet := engine_pieces.untried(w.skill):
        print(not_yet)
    w.need["life"] = a.life or least_life(level_in(w.title))
    print(f"Aims for {w.need['life']:,.0f} effective life" + ("" if a.life else ", the owner's minimum" if w.need["life"] != NEED["life"] else "") + ". --life says another." +
          (f" The owner's goal is {high:,.0f}: try --life {high:.0f} too and compare the damage." if not a.life and w.need["life"] != NEED["life"] and (high := builds.goal("effective life")) else ""))
    if a.extra_life:
        fight = min(fight_rows.setting("longest"), max(fight_rows.setting("short_fight"), w.need["fight"]["work"] / w.now["dps"]))
        mana_fix.EXTRA["life"] = flask_life(plan["loadouts"][0]["items"], fight) if a.extra_life == "flask" else float(a.extra_life)
        if not mana_fix.EXTRA["life"]:
            raise CantBuild("--extra-life flask: this loadout wears no life flask")
        print(f"Counting on {mana_fix.EXTRA['life']:,.0f} life a second that PoB doesn't show" + (f": the life flask, pressed whenever it can be over a fight of {fight:.0f} s" if a.extra_life == "flask" else "") + ". The final check doesn't.")
    w.need["recovery"] = max(0.0, gear_search.RECOVERY * gear_search.recovery(w.now))
    w.say("start")
    began_at, first = w.now["dps"], w.now
    w.so_far = a.out.with_name(f"{a.out.stem} - so far.xml")
    try:
        if other and a.from_worn:
            w.say(w.ring(other))
        w.steps(QUICK if a.quick else FIRST)
        while not a.quick:
            before, began = w.score(w.best[1]), time.time()
            w.steps(ROUND[:1])
            if w.score(w.best[1]) - before < (HELPS / 2 if w.settled else HELPS / 4):
                break  # the tree has just been searched on nearly the same gear
            w.steps(ROUND[1:])
            took = (time.time() - began) / 60
            if w.score(w.best[1]) - before < HELPS or (time.time() - w.began) / 60 + took > a.minutes + 1:
                break
        if not a.quick and getattr(a, "packages", 0):
            w.plan, w.now = w.best
            w.say(f"packages ({w.packages(a.packages, a.out)})")
        if not a.quick and gear_search.lacks(w.now, w.need) and w.now is not w.best[1]:
            w.steps((("gear", 0.8),))
        w.plan, w.now = w.best
        make_build.make(w.plan, a.out)
        w.so_far.unlink(missing_ok=True)
        w.so_far = None   # the build itself is there now, also while a search for mana goes on
        if a.quick:
            if getattr(a, "packages", 0) and not packages.missing():
                w.rest()
                print(packages.glance(a.out, w.title, save=True))
            print("\n".join([*want.told(first, w.now), ""]) if want.own_goal or want.holds else weaker(began_at, w.now["dps"]), end="")
            print("\n".join(beyond(a.out, w.title, w.skill, a.boss)))
            print(f"\nWrote {a.out} in {(time.time() - w.began) / 60:.1f} minutes: a quick search, to compare ideas with. It is no finished build and wasn't checked. Two strong builds stood at 35% and 44% of their finished damage here, so 4M on average is enough to go on (decision 0085)\n"
                  f"Go on from the best one: python tools/quick_build.py search \"{a.out}\" -o \"<build> - dev.xml\"")
            return 0
        for w.mana in ("careful", "endless"):
            if not any(f["id"].partition("@")[0].partition(":")[0] == "mana" and f["level"] == "fail" for f in checked(a.out, a.boss)["findings"]):
                break
            print(f"The boss fight runs out of mana, so the gear is searched again, more careful with it ({w.mana}).", flush=True)
            before = w.plan, w.now
            w.look()
            w.steps((("gear", 1.0),))
            if w.now["dps"] < (1 - MANA_PRICE) * before[1]["dps"]:
                print(f"Mana that lasts would cost {1 - w.now['dps'] / before[1]['dps']:.0%} of the damage, so the build stays as it was: close the gap with python tools/mana_fight.py and your own idea "
                      "(a cost support, a mana flask, fewer casts), or see what the average over the fight says with --average sim", flush=True)
                w.plan, w.now = before
                break
            a.out.unlink()
            make_build.make(w.plan, a.out)
    finally:
        w.rest()
    r = checked(a.out, a.boss)
    print()
    build_check.show(r, False)
    job_guide.say("build", "finish")
    metrics.quality(dps_against_start=round(w.now["dps"] / began_at, 3) if began_at else 0, check_failures=sum(f["level"] == "fail" for f in r["findings"]))
    print("\n".join(beyond(a.out, w.title, w.skill, a.boss)))
    print("\n".join([*want.told(first, w.now), ""]) if want.own_goal or want.holds else weaker(began_at, w.now["dps"]), end="")
    print("".join(f"{line}\n" for line in own_engine(w.plan, w.skill)), end="")
    for line in [*w.notes, *w.offers]:
        print(line)
    if tried := getattr(w, "tried", []):
        print("Enablers with their payoffs (tools/packages.py):\n  " + "\n  ".join(tried))
    for s in getattr(w, "waiting", []):
        print(f"{s['new']} would do {s['dps_pct']:+.0f}% if the build met its condition")
    print(f"\nWrote {a.out} in {(time.time() - w.began) / 60:.1f} minutes. Rares are {'best' if a.best_rolls else 'middle'} rolls of their top tiers.\n"
          + whats_left.after_check(a.out, r))
    return 0


# --- a second skill beside a finished one ---------------------------------------------
def armed_beside(crew: skill_test.Crew, plan: dict, skill: str, file: Path) -> tuple[dict, int, str]:
    """(the plan with a weapon this skill can use, the weapon set it goes on, 0 for both; what was put there). The gear of the finished skill stays."""
    kinds, x = skill_test.weapons_for(skill), plan["loadouts"][0]
    if (obtainable.gem_index().get(skill.lower()) or {}).get("gem_type") == "Minion" or not kinds or skill_test.weapon_kind(x["items"].get("Weapon 1")) in kinds:
        return plan, 0, ""
    if skill_test.weapon_kind(x["items"].get("Weapon 1 Swap")) in kinds:
        return plan, 2, "on the second weapon set it has"
    level = level_in(x["name"]) or skill_test.ENDGAME
    change, said = next(iter(skill_test.lent_weapons(skill_test.saved_plans(0 if level >= skill_test.ENDGAME else level), kinds).values()), None), "from a saved build"
    if not change:
        alone = with_loadout(plan, skills=[{"gems": [skill], "level": 20, "quality": 20, "full_dps": True}])
        raw = next((r for k in kinds if (r := skill_test.made_weapon(crew, alone, file, k))), "")
        change, said = [{"slot": "Weapon 1", "raw": raw}, {"slot": "Weapon 2", "raw": ""}], "a rare made up in PoB"
    if not change[0]["raw"]:
        raise CantBuild(f"{skill} needs a {' or '.join(kinds)}, and none could be put on the second weapon set")
    return (skill_test.wear(plan, [{"slot": f"{c['slot']} Swap", "raw": c["raw"]} for c in change]), 2,
            f"on the second weapon set, with a {skill_test.weapon_kind(change[0]['raw'])} {said}")


def beside(a: argparse.Namespace, folder: Path) -> int:
    """Skills tried beside a finished build's own, such as one to clear maps with: its supports searched, on its weapon or the second set."""
    import pack_clear
    if a.out and (a.out.exists() or len(a.skills) > 1):
        raise CantBuild(f"{a.out} exists already" if a.out.exists() else "-o takes one skill: compare several first, then write the best")
    plan = make_build.plan_of(a.build, a.loadout)
    if len(plan["loadouts"]) > 1:
        raise CantBuild(f"name the loadout with --loadout: {', '.join(x['name'] for x in plan['loadouts'])}")
    for skill in a.skills:
        if bad := obtainable.check_gem(skill) or ("", skill_test.alone(skill, None)):
            if bad[1]:
                raise CantBuild(f"{skill}: {bad[1]}")
    title, rows, crew = plan["loadouts"][0]["name"], [], skill_test.Crew()
    level = level_in(title) or skill_test.ENDGAME
    try:
        for skill in dict.fromkeys(a.skills):
            with_weapon, hand, said = armed_beside(crew, plan, skill, folder / "weapon.xml")
            have = with_weapon["loadouts"][0]["skills"]
            goal = aims.Aims(goal=a.goal.replace("SKILL", skill))

            def linked(picks: list[str], form: int = 0) -> dict:
                return with_loadout(with_weapon, skills=[*have, {"gems": [skill, *picks], "level": skill_test.gem_level_at(skill, level) if level < skill_test.ENDGAME else 20, "quality": 20 if level >= 65 else 0, "full_dps": False,
                                                                 **({"weapon_set": hand} if hand else {}), **({"stat_set": form} if form else {})}])

            def opened(pob: Pob, file: Path) -> dict:
                pob.load(file)
                info = pob.loadout(title)
                pob.watch(goal.skills)
                return {**pob.eval(), "info": info}
            f = folder / f"{uuid.uuid4().hex}.xml"
            make_build.make(linked([]), f)
            first = opened(crew.pobs[0], f)
            better = skill_test.stronger_set(crew.pobs[0], skill)   # an explosion or a second slam may be most of it
            form = better["set"] if better else 0
            if form:
                make_build.make(linked([], form), f)
                first = opened(crew.pobs[0], f)
            at = next(g["index"] for g in reversed(crew.pobs[0].describe()["groups"]) if g["gems"] and g["gems"][0]["name"] == skill and not g.get("source"))
            boss = first["dps"]

            def seen(m: dict) -> dict:   # the finished skill, and the Spirit it lives on, must stay as they are
                return {**m, "dps": goal.value(m) if m["dps"] >= (1 - KEPT) * boss and m["spirit_unreserved"] >= min(0, first["spirit_unreserved"]) else 0.0}
            pobs = crew.pobs
            crew.pobs = [Twins(p, [at], seen) for p in pobs]
            d = SimpleNamespace(tries=0, waiting=[], open=lambda pob: seen(opened(pob, f)))
            try:
                picks = skill_test.find_supports(crew, d, skill, False)
            finally:
                crew.pobs = pobs
            done = linked(picks, form)
            f = folder / f"{uuid.uuid4().hex}.xml"
            make_build.make(done, f)
            m = opened(crew.pobs[0], f)
            try:
                clear = pack_clear.measure(crew.pobs[0], m["info"], skill)
            except (ValueError, KeyError, PobError) as e:
                clear = {"why": str(e)}
            rows.append((skill, m, picks, clear, "; ".join(t for t in (said, f"its {better['part']} damage" if better else "") if t), done, boss, d.waiting))
    finally:
        crew.close()
    rows.sort(key=lambda r: -(r[3].get("packs_ps") or 0))
    print(f"Beside {plan['loadouts'][0]['skills'][0]['gems'][0]['name']} in {title}, whose gear, tree and supports stay:\n")
    for skill, m, picks, clear, said, _, boss, waiting in rows:
        own = m["skills"].get(skill) or {}
        print(f"- {skill}{f' ({said})' if said else ''}: {own.get('hit_dps', 0) + own.get('dot_dps', 0):,.0f} DPS" + (f", radius {own['radius']:g} m" if own.get("radius") else "")
              + (f", {clear['packs_ps']:.2f} packs a second, a screen busy {clear['busy']:.1f} s and dead after {clear['seconds']:.1f} s" if "packs_ps" in clear else f"; its clear couldn't be played: {clear['why']}"))
        short = gear_search.lacks(m, {"rarity": 0, "chaos": -99, "recovery": -1e9})
        print(f"  supports: {', '.join(picks) or 'none helped'}; the finished skill {m['dps'] / boss - 1 if boss else 0:+.1%}" + (f"; short of {', '.join(short)}" if short else ""))
        for s in waiting[:2]:
            print(f"  {s['new']} would do {s['dps_pct']:+.0f}% if the build met its condition")
    print("\nThe screen of packs is the toolkit's own and the same for all (tools/pack_clear.py): compare with it, don't quote its seconds. Passives of the second weapon set weren't searched.")
    if a.out:
        make_build.make(rows[0][5], a.out)
        print(f"Wrote {a.out}")
    return 0


def files(a: argparse.Namespace, folder: Path) -> int:
    """What goes with a finished build. Needs its receipt."""
    build = a.build.resolve()
    names = [x["name"] for x in make_build.plan_of(build)["loadouts"]]
    if not a.loadout and len(names) > 1:
        print(f"This build has {len(names)} loadouts. Name the finished one with --loadout: {'; '.join(names)}. "
              "All of them as stages: ingame_build.py --stage.", file=sys.stderr)
        return 2
    title = a.loadout or names[0]
    name = build.stem.removesuffix(" - dev")
    ingame = build.with_name(f"{name}.build")
    words = ["ingame_build.py", build, "-o", ingame, "--stage", f"1={title}", *(["--keep", ingame] if ingame.exists() else [])]
    done = subprocess.run([sys.executable, str(TOOLS / words[0]), *map(str, words[1:])], capture_output=True, text=True, encoding="utf-8", errors="replace")
    print((done.stdout + done.stderr).strip())
    if done.returncode:
        return done.returncode
    print("Left: the words of its page (python tools/builds.py entry <build>, then save).")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("draft")
    p.add_argument("skill")
    p.add_argument("-o", "--out", type=Path, required=True)
    p.add_argument("--ascendancy", help="take this one instead of the best in the quick test")
    p.add_argument("--donor", type=Path, help="start from this build")
    p.add_argument("--loadout", help="the donor's loadout")
    p.add_argument("--inside", metavar="META", help="the gem the skill sits in, such as \"Ancestral Warrior Totem\"")
    p.add_argument("--stages", type=int, default=0, help="how many stages of the skill count, such as 3 for Worldcutter")
    p.add_argument("--without", metavar="TEXT", help="don't start from builds with this in their path")
    p = sub.add_parser("search")
    p.add_argument("build", type=Path)
    p.add_argument("-o", "--out", type=Path, required=True)
    p.add_argument("--loadout")
    p.add_argument("--minutes", type=float, default=PLANNED, help="for the whole search; a round of gear and tree is repeated while it helps and fits")
    p.add_argument("--quick", action="store_true", help="one short round without the check, to see which of your ideas is best")
    aims.option(p)
    p.add_argument("--life", type=float, default=0, metavar="N", help="the least effective life to aim for (default: the owner's minimum at endgame levels, else 12,000)")
    p.add_argument("--keep-passive", action="append", default=[], help=argparse.SUPPRESS)   # the older words for --keep "passive: ..." and "support: all"
    p.add_argument("--keep-supports", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--engine-in", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--bare", default="", metavar="WHY", help="with --quick: search although a part of the skill's engine isn't in, with the reason")
    p.add_argument("--drop-engine", action="store_true", help="let it take off what the engine chosen in engine_pieces.py rests on")
    p.add_argument("--packages", type=int, default=2, metavar="N", help="how many enablers with their payoffs get gear and tree of their own once the build without them is made (tools/packages.py); each takes about 3 minutes, 0 leaves them out")
    p.add_argument("--from-worn", action="store_true", help="improve the gear it wears one modifier at a time (tools/gear_tune.py) and don't search a new set")
    p.add_argument("--boss", default="full-juice-city", choices=sorted(set(juice_boss.PRESETS) - {"no-juice"}), help="the boss the mana must last and the check judges against; the hardest is giga-juice")
    fight_average.option(p)
    p.add_argument("--extra-life", metavar="N|flask", help="life a second it may count on that PoB doesn't show, against what Blood Magic or Berserk drains: a number, or flask for the life flask worn, pressed")
    p.add_argument("--legacies", action="store_true", help="other Legacies on a worn Mageblood too; what for is --goal's to say")
    p.add_argument("--corruptions", choices=("worn", "all"), help="corrupted lines too: other enchantments on what is corrupted now, or a first corruption on everything. Without it corrupted rares are replaced")
    p.add_argument("--budget", type=prices.money, metavar="DIVINES", help="what the whole set may cost (tools/gear_search.py); or 'half a mirror', at its saved price")
    p.add_argument("--two-rings", action="store_true", help="search both rings, for a budget or league start build; without it one ring is copied with Kalandra's Touch")
    p.add_argument("--best-rolls", action="store_true", help="rares at the top of their range, to compare builds at their very best")
    p = sub.add_parser("beside", help="a second skill for a finished build, such as one to clear maps with")
    p.add_argument("build", type=Path)
    p.add_argument("skills", nargs="+", metavar="skill")
    p.add_argument("--loadout")
    p.add_argument("-o", "--out", type=Path, help="write the build with this skill in it (one skill)")
    p.add_argument("--goal", default="([SKILL].hit_dps + [SKILL].dot_dps) * max([SKILL].radius, 1)", help="what its supports are picked for; SKILL is the skill's name (default: damage times radius)")
    p = sub.add_parser("files")
    p.add_argument("build", type=Path)
    p.add_argument("--loadout")
    a = ap.parse_args()
    if a.cmd == "search" and a.quick and not a.engine_in:
        try:
            return engine_first(a)
        except (CantBuild, make_build.BadPlan, PobError, OSError, ValueError) as e:
            print(e, file=sys.stderr)
            return 1
    if getattr(a, "average", None):
        return fight_average.again(main, a)
    if getattr(a, "donor", None) and not a.loadout:
        ap.error("--donor needs --loadout")
    if a.cmd != "files":
        job_guide.say("build", "make")
        import toolkit
        if a.cmd == "search" and not getattr(a, "quick", False):
            job_guide.by_turns("both", a.build)
        toolkit.turn(f"quick_build.py {a.cmd} {getattr(a, 'skill', None) or a.build.name}")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            return {"draft": draft, "search": search, "beside": beside, "files": files}[a.cmd](a, Path(tmp))
    except (CantBuild, BadFormula, make_build.BadPlan, PobError, OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
