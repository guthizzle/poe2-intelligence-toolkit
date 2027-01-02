#!/usr/bin/env python3
"""Every piece tools/engine.py lists, tried on a build that is made on that engine: what each does there alone, which go together, and which Path of Building can't count.

  python tools/engine_pieces.py draft.xml                                the best engines of its skill and class, each built up as far as its pieces go, side by side
  python tools/engine_pieces.py draft.xml --engine "maximum mana"        one stat
  python tools/engine_pieces.py draft.xml --engine "Screamcatcher"       one piece that triggers something
  python tools/engine_pieces.py draft.xml --engine "maximum mana" -o concept.xml     the one you chose: writes its best version, and saves its pieces to be decided
  python tools/engine_pieces.py draft.xml --engine "<your own name>" --with "passive: +Leave No Trace; gem: ..."     an engine you found yourself: what it can't be without, as try_out.py writes it
  python tools/engine_pieces.py decide "<skill>" --in "<piece>; <piece>" --out "<piece>, <piece> = <why>; ..."     in or out; without them it lists what is still open

A search for the skill doesn't start while a piece of the chosen engine is open: pieces nobody said a word about are how the best concepts were missed.

A piece tried alone on a draft looks weak, as its stat is small there. So this puts the heart of the engine on first (what turns other stats into it, what gives it back, what lets it take
the damage, what turns it into damage), then tries every other listed piece on that: alone, in pairs, and piled up. A unique stands against what is worn in its slot, a support against
the one missed least, a base under the same rare, and passives over the level's points are paid for with the branches that do least.

Damage counts in full, effective life, the stat and area for less (WEIGHTS). A piece that triggers counts its skill's hit as often as its text lets it, while the state holds: how
long it does on a boss is ailments.py's to say. "If it holds" switches a setting on that the build may not keep up. It builds no finished gear or tree: the numbers compare pieces and engines, and say
nothing of the end. With -o every unique jewel is tried on the written version too (unique_jewels.py), and has to be decided like the other pieces. Modifiers on rares aren't tried here: every gear search tries those.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import itertools
import math
import re
import sys
import tempfile
import time
from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_stages  # noqa: E402
import db  # noqa: E402
import engine  # noqa: E402
import event_pairs  # noqa: E402
import gear_search  # noqa: E402
import jobs  # noqa: E402
import make_build  # noqa: E402
import obtainable  # noqa: E402
import records  # noqa: E402
import runlog  # noqa: E402
import skill_test  # noqa: E402
import support_check  # noqa: E402
import tree_path  # noqa: E402
import try_out  # noqa: E402
from formula import Formula  # noqa: E402
from pob_headless import Pob  # noqa: E402

WEIGHTS = {"damage": 1.0, "life": 0.3, "stat": 0.3, "area": 0.2}     # of the logarithm of each: damage first; area because Path of Building counts one enemy. Our estimate
FELT = 0.01          # a change of less than this is no change
PAIRS = 9            # the pieces tried two by two
AGAIN = 14           # the pieces tried again after each one that goes on the pile
DEEP = 6             # pieces piled on an engine
FEEDS = {"uniques": 12, "passives": 10}      # of the many pieces of a kind that only raise the stat
CLOSE = 8.0          # engines within this many times each other on a draft are undecided
STAT = {"maximum mana": "mana", "maximum life": "life", "maximum energy shield": "es", "armour": "armour", "evasion": "evasion", "runic ward": "ward", "strength": "str", "dexterity": "dex", "intelligence": "int",
        "Spirit": "spirit", "movement speed": "move", "accuracy": "accuracy", "item rarity": "rarity"}
SLOT = {**skill_test.SLOTS, "Helmets": ["Helmet"], "Armour": ["Body Armour"], "Martial Weapon": ["Weapon 1"], "Wand or Staff": ["Weapon 1"], "Charms": ["Charm 1"]}
PUSHED = {"maximum mana": ("maximum Mana", 4000), "maximum life": ("maximum Life", 4000), "maximum energy shield": ("maximum Energy Shield", 6000), "armour": ("Armour", 30000), "evasion": ("Evasion Rating", 30000),
          "strength": ("Strength", 800), "dexterity": ("Dexterity", 800), "intelligence": ("Intelligence", 800)}      # what gear made for it reaches: round numbers from saved builds, our estimate
LEAST, BUFF = "the support missed least", "each buff"


@dataclass
class Piece:
    source: str
    name: str
    lines: list[str]
    does: str                       # what it is for, in the engine's words
    fed: bool = field(default=False, kw_only=True)     # a support that takes Glory, Combo, Rage or flask charges for every use
    ways: list[str] = field(default_factory=list)      # the same piece in each place it fits, as try_out.py writes it
    who: str = ""
    way: str = ""
    plan: dict | None = None
    m: dict | None = None
    gain: float = 0.0
    why: str = ""
    unread: list[str] = field(default_factory=list)
    spelled: tuple[str, float, float] | None = None     # (the lines of the glossary typed in for it, the damage, the effective life)
    held: tuple[str, float] | None = None       # (setting, the damage it is worth with that on)

    def __str__(self) -> str:
        return event_pairs.bare(self.name) + ("" if self.source == "passives" else f" [{self.source[:-1]}]")


def uniques() -> dict[str, list[str]]:
    out = defaultdict(list)
    for name, slot, kind in skill_test.uniques():
        if slot != "Ring 2":
            out[name].append(slot)
    for name, kind in engine.unique_kinds().items():
        if kind == "Charms":
            out[name] = ["Charm 1"]
    return out


@lru_cache(None)
def anoint_only() -> frozenset[str]:
    """Notables that no path reaches: only an amulet's anoint gives them."""
    return frozenset(n["name"].lower() for n in make_build.tree_data()["nodes"].values() if n.get("recipe") and not n.get("connections") and n.get("name"))


def places(source: str, name: str, skill: str) -> list[str]:
    """The ways to write this piece as a change of try_out.py, in each place it fits."""
    bare = event_pairs.bare(name)
    if source == "passives":
        return [f"anoint: {bare}"] if bare.lower() in anoint_only() else [f"passive: +{bare}"]
    if source == "uniques":
        return [f"item: {slot} = {name}" for slot in uniques().get(name, [])]
    if source == "supports":
        return [f"gem: {LEAST} > {name}"] if name.lower() in {x.lower() for x in support_check.fits(skill)} else [f"gem: +{name} on {BUFF}"]
    if source == "skills":
        return [f"skill: +{name}"]
    if source == "bases":
        kind = engine.base_kinds().get(name, "")
        return [f"base: {slot} = {name}" for slot in SLOT.get(kind, ["Weapon 1"] if kind in skill_test.TWO_HANDS or "One Hand" in kind else [])]
    if source == "runes":
        rune, _, where = name.partition(" in ")
        return [f"rune: {slot} 1 = {rune}" for w in re.split(r", | or ", where) for slot in SLOT.get(w, SLOT.get(where, ["Weapon 1"] if w in skill_test.TWO_HANDS else []))[:1]]
    return []


def settings(line: str, options: list[dict]) -> list[str]:
    """The settings of Path of Building that name what this line waits for: "on Low Life" is conditionLowLife."""
    out = []
    for o in options:
        m = re.fullmatch(r"condition(?:Enemy)?([A-Z]\w+)", o["var"])
        words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", m[1]) if m else ""
        if words and re.search(rf"\b(while|if|when|against|targets?|enemies|you are)\b[^.]{{0,40}}\b{re.escape(words)}\b", line, re.I):
            out.append(o["var"])
    return sorted(out, key=len, reverse=True)[:1]


def spelled(lines: list[str]) -> dict[str, list[str]]:
    """Term -> the modifier lines the game's glossary gives for it: "Possessed by Spirit Of The Cat" is 30% increased Critical Hit chance and more."""
    out = {}
    for term, text in glossary():
        if any(re.search(rf"\b{re.escape(term)}\b", x) for x in lines):
            m = re.search(r"\b(?:have|has|grants?|gain|deal) ((?:an? additional )?\+?\d[^.]*)", text)
            parts = [re.sub(r"^(?=[\d.]+% of Damage as Extra)", "Gain ", p.strip()) for p in re.split(r",\s*(?:and )?| and (?=\+?\d)", m[1])] if m else []
            if parts and all(re.match(r"(?:Gain )?\+?\d+%? (more|increased|to|of)\b", p) for p in parts):
                out[term] = parts
    return out


@lru_cache(None)
def glossary() -> tuple[tuple[str, str], ...]:
    """Terms of two words or more, and buffs: a short word such as Hit would fit every line."""
    return tuple((t, x) for t, x in db.game().execute("select term, text from keyword") if x and (" " in t.strip() or len(t) > 8))


class Bench:
    """One build and the skill it is for, with a Path of Building on each core."""

    def __init__(self, build: Path, loadout: str | None, folder: str, skill: str = ""):
        self.plan, self.folder = try_out.one_loadout(build, loadout), folder
        x = self.plan["loadouts"][0]
        names = obtainable.gem_index()
        self.skill = names[(skill or try_out.name_of(x["skills"][0]["gems"][0])).lower()]["name"]
        self.who = self.plan.get("ascendancy") or ""
        self.crew = skill_test.Crew()
        level = re.search(r"lvl (\d+)", x["name"])
        self.points = int(build_stages.points(int(level[1]) if level else self.plan.get("level") or 90))
        self.stat = self.trigger = None
        self.rate = 0.0
        self.base = self.fresh(self.plan)
        if isinstance(self.base, str):
            raise make_build.BadPlan(f"the build can't be made again as a plan: {self.base}")
        mended, m = self.each(self.plan, ["attributes: mend"])[0]      # else every base tried later gets that credit
        if isinstance(m, dict) and mended["said"]:
            self.plan, self.base = mended, self.fresh(mended)
            x = self.plan["loadouts"][0]
        self.plan["pay"] = "dps"
        self.plan["spent"] = max(self.points, self.base["points"]), set(self.plan["loadouts"][0]["passives"]) | {i for v in x["attributes"].values() if isinstance(v, list) for i in v}
        self.options = self.crew.pobs[0].conditions()["options"]

    def each(self, plan: dict, texts: list[str | None]) -> list[tuple[dict | None, dict | str]]:
        watch = [self.trigger] if self.trigger else []

        def one(pob, text):
            pob.watch(watch)
            return try_out.safely(pob, plan, text, self.folder)
        return self.crew.each(one, texts)

    def known(self, skill: str) -> bool:
        """Whether Path of Building can be asked for this skill's own hit."""
        try:
            self.crew.pobs[0].watch([skill])
            return True
        except try_out.CANT:
            return False

    def fresh(self, plan: dict) -> dict | str:
        """The plan as the build to compare with from now on: what Path of Building leaves out of it is no news of a piece any more. Its numbers."""
        for key in ("unread", "lost"):
            plan.pop(key, None)
        return self.each(plan, [None])[0][1]

    def pushed(self, plan: dict, now: dict) -> tuple[dict, dict, str]:
        """The plan with the stat as high as gear made for it brings it, as one typed line that never gets into a written build."""
        words, aim = PUSHED.get(self.stat or "", ("", 0))
        if self.pool(now) >= aim:
            return plan, now, ""
        _, probe = self.each(plan, [f"custom: ++1000 to {words}"])[0]
        per = (self.pool(probe) - self.pool(now)) / 1000 if isinstance(probe, dict) else 0
        if per <= 0:
            return plan, now, ""
        line = f"+{(aim - self.pool(now)) / per:.0f} to {words}"
        on, m = self.each(plan, [f"custom: +{line}"])[0]
        on = {**on, "pay": "dps"}
        m = self.fresh(on)
        return (on, m, line) if isinstance(m, dict) else (plan, now, "")

    # numbers
    def damage(self, m: dict) -> float:
        """Full DPS, and what the trigger adds while its state holds."""
        return m["dps"] + (try_out.value(Formula(f"[{self.trigger}].hit"), m) or 0) * self.rate if self.trigger else m["dps"]

    def pool(self, m: dict) -> float:
        return float(m.get(STAT.get(self.stat or "", ""), 0) or 0)

    def score(self, m: dict) -> float:
        ln = lambda v: math.log(max(v, 1e-3))  # noqa: E731
        return WEIGHTS["damage"] * ln(self.damage(m)) + WEIGHTS["life"] * ln(min(m["ehp"], 3 * self.base["ehp"])) + WEIGHTS["stat"] * ln(1 + self.pool(m)) + WEIGHTS["area"] * ln(m["area"])

    def told(self, m: dict, was: dict) -> str:
        pct = lambda a, b: f"{100 * (a / b - 1):+.0f}%" if b else f"{a:,.0f} from nothing"  # noqa: E731
        out = [f"{pct(self.damage(m), self.damage(was))} damage", f"{pct(m['ehp'], was['ehp'])} effective life"]
        if self.pool(m) != self.pool(was):
            out.append(f"{self.stat.removeprefix('maximum ')} {self.pool(was):,.0f} to {self.pool(m):,.0f}")
        if abs(m["area"] / was["area"] - 1) > FELT:
            out.append(f"{pct(m['area'], was['area'])} area")
        need = try_out.needs(was)
        short = try_out.worse(gear_search.lacks(m, need), gear_search.lacks(was, need))
        return ", ".join(out) + (f"; then short of {', '.join(short[:3])}" if short else "")

    # supports: each takes the place of the one that is missed least
    def least(self, plan: dict) -> str:
        groups = [[try_out.name_of(g) for g in x["gems"]] for x in plan["loadouts"][0]["skills"]]
        mine = next(g for g in groups if g[0].lower() == self.skill.lower())[1:]
        if len(mine) < skill_test.LINKS:
            return ""
        rows = self.each(plan, [f"gem: -{g} on {self.skill}" for g in mine])
        return max(((self.score(m), g) for g, (_, m) in zip(mine, rows) if isinstance(m, dict)), default=(0, mine[-1]))[1]

    def written(self, way: str, least: str, plan: dict) -> str:
        if way.startswith("anoint: "):
            worn = str(plan["loadouts"][0]["items"].get("Amulet", ""))
            return ("item: Amulet - Allocates; " if "Allocates " in worn else "") + f"item: Amulet + Allocates {way[8:]}"
        if LEAST not in way:
            return way
        return way.replace(LEAST, least) + f" on {self.skill}" if least else f"gem: +{way.partition(' > ')[2]} on {self.skill}"

    def has(self, plan: dict, p: Piece) -> bool:
        x, bare = plan["loadouts"][0], event_pairs.bare(p.name).lower()
        if p.source == "passives":
            nodes = make_build.tree_data()["nodes"]
            return any(str(i).lower() == bare or isinstance(i, int) and str(nodes.get(i, {}).get("name", "")).lower() == bare for i in x["passives"])
        if p.source in ("supports", "skills"):
            return any(try_out.name_of(g).lower() == p.name.lower() for s in x["skills"] for g in s["gems"])
        name = p.name.partition(" in ")[0]
        return any(name in str(raw) for raw in [*x["items"].values(), *x["jewels"].values()])

    def test(self, plan: dict, now: dict, pieces: list[Piece]) -> None:
        """Each piece on this plan, in the place where it does most."""
        least = self.least(plan)
        buffs = [n for g in plan["loadouts"][0]["skills"] if (n := try_out.name_of(g["gems"][0])) != self.skill and "Persistent" in str((obtainable.gem_index().get(n.lower()) or {}).get("gem_type", "")) + str((obtainable.gem_index().get(n.lower()) or {}).get("tags", ""))]
        ways = lambda p: [x for w in p.ways for x in ([w.replace(BUFF, n) for n in buffs if p.name in support_check.fits(n)] if BUFF in w else [w])]  # noqa: E731
        jobs = [(p, self.written(w, least, plan)) for p in pieces for w in ways(p)]
        for p in pieces:
            p.plan, p.m, p.gain, p.why = None, None, 0.0, "" if ways(p) else "no place for it on this build"
        for (p, way), (changed, m) in zip(jobs, self.each(plan, [w for _, w in jobs])):
            if isinstance(m, str):
                p.why = p.why or m
                continue
            if gone := m["gone"] - now["gone"]:
                p.why = p.why or f"nobody can get that: {next(iter(gone))}"
                continue
            gain = self.score(m) - self.score(now)
            if p.m is None or gain > p.gain:
                p.way, p.plan, p.m, p.gain = way, changed, m, gain
                p.unread = [x for said in changed["said"] if "PoB leaves out" in said for x in (y[1] for y in re.findall(r"""(['"])(.+?)\1 \(""", said))]


def pieces(b: Bench, c: dict | None) -> list[Piece]:
    """Everything engine.py lists for this engine on this class, with what it is for. c: a stat's concept."""
    out: dict[tuple[str, str], Piece] = {}
    stays = {r[1] for r in engine.rows(b.skill) if r[0] == "skills" and not r[4]}       # a buff that stays up, no second button
    off = {r[2:4] for r in engine.payoffs(b.skill)}                                     # what goes off is an engine of its own

    def add(rows, does: str, most: dict | None = None) -> None:
        fresh = defaultdict(int)
        for source, name, line, who, pressed in rows:
            if re.search(r"Equipped (Shield|Focus|Quiver)", line) and not b.plan["loadouts"][0]["items"].get("Weapon 2"):
                continue
            if pressed or source == "skills" and name not in stays or (source, name) in off or source == "modifiers" or engine.small((source, name)) or who not in ("", b.who) or fresh[source] >= (most or {}).get(source, 99):
                continue
            if (source, name) in out:
                p = out[source, name]
                p.lines += [line] * (line not in p.lines)
                p.does += f", {does}" * (does not in p.does)
                continue
            out[source, name] = Piece(source, name, [line], does, places(source, name, b.skill), who)
            fresh[source] += 1
    if c:
        has = c["sides"]
        add([r for share, _, r in c["returns"] if share], "gives it back with each use")
        add([r for share, _, r in c["returns"] if not share], "gives it back otherwise")
        for what, does in (("overflow", "fills it past its maximum"), ("damage", "turns it into damage"), ("defence", "turns it into defence")):
            add(has.get(what, []), does)
        add(has.get("feeds", []), "raises it", FEEDS)
        for s in engine.sources_of(has.get("feeds", [])):
            if s != c["stat"]:
                add(engine.sides(b.skill, s).get("feeds", []), f"raises {s}, which becomes it", FEEDS)
        if c["whole"]:
            add([r for r in engine.rows(b.skill) if engine.LOW.search(r[2]) and engine.gem_fit.helps(r[2]) and not re.search(r"enem|target", r[2], re.I)], "works on Low Life, which nothing lands on now")
            add([r for r in engine.rows(b.skill) if re.search("life instead of spirit", r[2], re.I)], "pays with life, which nothing lands on now, so it frees Spirit")
    add(engine.reach(b.skill), "reaches more of a pack")
    add(engine.on_condition(b.skill), "its number hangs on a condition")
    add([(source, name, line, engine.of_class(name), "") for _, source, name, lines in engine.more_of(b.skill) for line in lines], "more of it in one use")
    add(engine.amplifiers(b.skill), "makes one kind of thing stronger")
    if any(re.search(r"\bcharms?\b", x, re.I) for p in out.values() for x in p.lines if "stronger" in p.does):
        text = dict(engine.skill_brief.everything()["uniques"])
        for name, kind in engine.unique_kinds().items():
            if kind == "Charms":
                add([("uniques", name, x.strip("- "), "", "") for x in re.split(r"\n| / ", text[name])[1:] if re.search("on use|during effect", x, re.I)], "a charm to fill that with")
    for p in out.values():
        if p.source == "uniques" and not p.ways and engine.unique_kinds().get(p.name) == "Charms":
            p.ways = [f"item: Charm 1 = {p.name}"]
    best, size = {}, lambda p: (len(re.search(r" ?I*$", p.name)[0]), p.name.startswith("Perfect "), p.name.startswith("Greater "), not p.name.startswith("Lesser "))  # noqa: E731
    for p in out.values():       # of Ricochet I and II the last, and of a rune's sizes the best
        family = p.source, re.sub(r" I+$|^(Lesser|Greater|Perfect) ", "", p.name) if p.source in ("supports", "runes") else p.name
        best[family] = max(best.get(family, p), p, key=size)
    return list(best.values())


def heart(b: Bench, c: dict) -> list[list[str]]:
    """What the engine can't be without, each as the ways to put it on, in the order to put them on."""
    out, seen = [], set()

    def add(r, more: str = "") -> None:
        if r[:2] not in seen and (ways := places(r[0], r[1], b.skill)):
            seen.add(r[:2])
            out.append([w + more for w in ways])
    whole = lambda what: [r for r in c["sides"].get(what, []) if r[0] in ("uniques", "passives") and engine.WHOLE.search(r[2])]  # noqa: E731
    for r in whole("feeds")[:1]:
        add(r)
    for r in [r for r in whole("defence") if r[0] == "passives"][:1]:
        add(r)
    for r in whole("damage")[:1]:
        add(r)
    for share, why, r in [x for x in c["returns"] if x[0] >= engine.LITTLE][:2]:
        for name, (_, by, _, _) in c["between"].items():
            if name in why:
                add(("skills" if by.lower() in obtainable.gem_index() else "passives", by))
        if r[0] == "runes" and r[3] and b.who in engine.bonded():
            add(("passives", engine.bonded()[b.who]))
        add(r)
    for r in c["sides"].get("overflow", [])[:1]:
        add(r)
    return out


def put_on(b: Bench, plan: dict, ways: list[list[str]], say) -> tuple[dict, dict, list[str]]:
    """The heart of an engine on the build, one after the other: a later piece never takes an earlier one's place."""
    now, held, done = b.base, set(), []
    for choice in ways:
        what = [w for w in choice if w.partition(" = ")[0] not in held]
        have = [w for w in choice if b.has(plan, Piece({"passive": "passives", "skill": "skills"}.get(w.partition(":")[0], "uniques"), re.split(r" = |\+", w)[-1], [], ""))]
        if have:
            done.append(re.split(r" = |: \+?| > ", have[0])[-1] + " (on it already)")
            continue
        tries = b.each(plan, [b.written(w, "", plan) for w in what])
        if all("ascendancy points" in str(m) for _, m in tries) and tries:
            freed = without_ascendancy(plan)
            tries = b.each(freed, what)
        good = [(b.score(m), i) for i, (_, m) in enumerate(tries) if isinstance(m, dict)]
        if not good:
            what = re.split(r" = |: \+?| > ", choice[0])[-1]
            say(f"  not on it: {what}: {tries[0][1] if tries else 'its place is taken by another piece of the engine'}")
            continue
        i = max(good)[1]
        plan, now = tries[i]
        plan = {**plan, "pay": "dps"}
        held |= {what[i].partition(" = ")[0]} if " = " in what[i] else set()
        done.append(re.split(r" = |: \+?| > ", what[i])[-1] + (f" in {what[i].split(': ')[1].partition(' = ')[0]}" if " = " in what[i] else ""))
    return plan, now, done


def without_ascendancy(plan: dict) -> dict:
    """The plan with its ascendancy points free again."""
    nodes, x = make_build.tree_data()["nodes"], plan["loadouts"][0]
    asc = make_build.graphs(nodes, plan["class"], plan["ascendancy"])[2]
    names = {str(nodes[i].get("name", "")).lower() for i in asc if i in nodes}
    return {**plan, "loadouts": [{**x, "passives": [p for p in x["passives"] if p not in asc and str(p).lower() not in names]}]}


@dataclass
class Result:
    name: str
    plan: dict
    m: dict                 # with the heart of it on
    heart: list[str]
    pieces: list[Piece]
    pairs: list[tuple[float, Piece, Piece, dict]]
    pile: list[tuple[str, dict]]
    line: str               # the typed line that stands for gear made for the stat
    start: dict             # with the heart on, before that line
    best: tuple[dict, dict]
    open: list[tuple[Piece, str]] = field(default_factory=list)      # what has to be decided, with its standing


def conditioned(b: Bench, plan: dict, now: dict, found: list[Piece]) -> None:
    """What the pieces that wait for a state are worth while it holds, beside the build with that state and without them."""
    jobs = [(p, var) for p in found if p.m and (var := next(iter(settings(" ".join(p.lines), b.options)), ""))]
    asked = sorted({v for _, v in jobs})
    bare = dict(zip(asked, b.each(plan, [f"config: {v} = true" for v in asked])))
    for (p, var), (_, m) in zip(jobs, b.each(plan, [f"{p.way}; config: {v} = true" for p, v in jobs])):
        if isinstance(m, dict) and isinstance(bare[var][1], dict) and b.damage(bare[var][1]):
            p.held = var, b.damage(m) / b.damage(bare[var][1]) - 1


def typed_in(b: Bench, plan: dict, now: dict, found: list[Piece]) -> None:
    """What a piece that Path of Building leaves out does with the glossary's own lines typed in for it: the best of them, where copies differ."""
    jobs = [(p, term, parts) for p in found if p.m and p.unread for term, parts in spelled([*p.unread, *p.lines]).items()]
    for (p, term, parts), (_, m) in zip(jobs, b.each(plan, [p.way + "".join(f"; custom: +{x}" for x in parts) for p, _, parts in jobs])):
        if isinstance(m, dict) and (p.spelled is None or b.damage(m) / b.damage(now) - 1 > p.spelled[1]):
            p.spelled = f"{term}: {', '.join(parts)}", b.damage(m) / b.damage(now) - 1, m["ehp"] / now["ehp"] - 1


def slot_of(way: str) -> str:
    return way.partition(": ")[2].partition(" = ")[0].rstrip(" 0123456789") if " = " in way else way if way.startswith("gem:") and " > " in way else ""


def worked(b: Bench, name: str, ways: list[list[str]], found: list[Piece], say) -> Result:
    """One engine, built up: the heart on, every piece tried on it, pairs of the best, and the pile."""
    plan, start, done = put_on(b, b.plan, ways, say)
    b.fresh(plan)
    plan, now, typed = b.pushed(plan, start)
    todo = [p for p in found if not b.has(plan, p)]
    b.test(plan, now, todo)
    conditioned(b, plan, now, todo)
    typed_in(b, plan, now, todo)
    for p in todo:
        if p.m and p.source == "supports" and (takes := obtainable.fed_by(p.name)):       # PoB counts it as always there: no gain until something pays for it
            p.fed, p.held = True, (f"something gives it {takes}", b.damage(p.m) / b.damage(now) - 1)
    ranked = sorted((p for p in todo if p.m and not p.fed), key=lambda p: -p.gain)
    pairs = []
    both = [(p, q) for p, q in itertools.combinations(ranked[:PAIRS], 2) if not slot_of(p.way) or slot_of(p.way) != slot_of(q.way)]
    for (p, q), (_, m) in zip(both, b.each(plan, [f"{p.way}; {q.way}" for p, q in both])):
        if isinstance(m, dict):
            pairs.append((b.score(m) - b.score(now) - p.gain - q.gain, p, q, m))
    pile, on, at, left = [], plan, now, [p for p in ranked if p.gain > -.1][:AGAIN]
    while left and len(pile) < DEEP:
        again = [Piece(p.source, p.name, p.lines, p.does, p.ways, p.who) for p in left]
        b.test({**on, "pay": "dps"}, at, again)
        good = max((p for p in again if p.m), key=lambda p: p.gain, default=None)
        if not good or good.gain < FELT:
            break
        pile.append((f"{good}: {b.told(good.m, at)}", good.m))
        on, at, left = good.plan, good.m, [p for p in left if (p.source, p.name) != (good.source, good.name)]
    return Result(name, plan, now, done, todo, sorted(pairs, key=lambda x: -x[0]), pile, typed, start, (on, at))


def triggers(b: Bench) -> dict[str, tuple]:
    """Piece -> its row in engine.payoffs(), for those whose skill and rate are known."""
    return {event_pairs.bare(r[3]): r for r in engine.payoffs(b.skill) if r[5] in ("", b.who)}


def triggered(b: Bench, r: tuple) -> tuple[str, float]:
    """(the skill a piece sets off, how often a second at most)."""
    _, _, source, name, line, _, facts = r
    what = re.search(r"(?i:trigger(?:s|ing)?) (?i:an? |the matching )?([A-Z][\w' -]+?)(?: skill| when| on| if| explosions|$)", line)
    every, cool = re.search(r"again every ([\d.]+) s", facts), re.search(r"cooldown ([\d.]+) s", facts)
    return (what[1] if what else name), 1 / float(every[1]) if every else 1.0 if "once a second" in facts else 1 / float(cool[1]) if cool else 1.0


def helpers(called: str) -> list[str]:
    """The supports of a triggered skill; none for what a support itself sets off, which has no gem."""
    try:
        return list(support_check.fits(called))
    except SystemExit:
        return []


def of_trigger(b: Bench, name: str, say) -> Result:
    """An engine that is an event: the piece that goes off, the best way to bring its state about, and what makes its skill hit harder."""
    r = triggers(b)[name]
    b.stat, (b.trigger, b.rate) = None, triggered(b, r)
    called = b.trigger
    if not b.known(called):       # a support's own skill, which Path of Building counts with the skill it supports, or not at all
        b.trigger, b.rate = None, 0.0
    ways = [places(r[2], r[3], b.skill)]
    if r[1]:
        ways += [w for row in engine.ways_to(b.skill, r[1], b.who)[:6] if row[0] in ("passives", "supports", "runes") and (w := places(row[0], row[1], b.skill))][:2]
    found = pieces(b, None)
    if called.lower() in obtainable.gem_index():
        for s in helpers(called):
            lines = [x.strip("- ") for x in engine.skill_brief.said(obtainable.gem_index().get(s.lower()) or {"file": ""}) if re.search(r"more [\w ]*damage|magnitude|critical", x, re.I)] if s.lower() in obtainable.gem_index() else []
            if lines and not re.search(r"\bI$|II$", s):
                found.append(Piece("supports", s, lines, f"makes {called} stronger", [f"gem: +{s} on {called}"]))
    return worked(b, f"{name} ({called}, " + (f"{b.rate:g} a second while it holds)" if b.trigger else "whose own hits this can't count: work them out by hand)"), ways, found, say)


def of_stat(b: Bench, c: dict, say) -> Result:
    b.stat, b.trigger, b.rate = c["stat"], None, 0.0
    return worked(b, c["stat"], heart(b, c), pieces(b, c), say)


def of_own(b: Bench, name: str, idea: str, say) -> Result:
    """An engine nobody listed: its heart is what the caller puts on."""
    b.stat, b.trigger, b.rate = None, None, 0.0
    kinds = "|".join(try_out.KINDS)
    return worked(b, name, [[part.strip()] for part in re.split(r";\s+(?=(?:" + kinds + "):)", idea)], pieces(b, None), say)


def said(b: Bench, r: Result, most: int) -> list[str]:
    """One engine in words."""
    now, out = r.m, []
    out.append(f"On it from the start: {', '.join(r.heart) or 'nothing could be put on'}. That comes to {b.told(r.start, b.base)}.")
    if r.line:
        out.append(f"From here on \"{r.line}\" is typed in, for the gear this build doesn't have yet: {b.told(now, r.start)}. So these numbers are for comparing only; -o leaves that line out.")
    moved = lambda p: p.m and (abs(p.gain) >= FELT / 2 or abs(b.damage(p.m) / b.damage(now) - 1) >= FELT)  # noqa: E731
    place = lambda p: f" in place of {m[1]}" if (m := re.match(r"gem: (?!\+)(.+?) > ", p.way)) else ""  # noqa: E731
    line = lambda p: f"  {p}{place(p)}: {b.told(p.m, now)}" + (f". PoB leaves out: {'; '.join(p.unread)[:160]}" if p.unread else "") + (f". {p.held[1]:+.0%} damage if {p.held[0].removeprefix('condition')} holds" if p.held and abs(p.held[1]) >= FELT else "")  # noqa: E731
    same = lambda x, y: re.sub(r"[\d.()\u2013\u2014-]+", "#", x).lower() in re.sub(r"[\d.()\u2013\u2014-]+", "#", y).lower()  # noqa: E731
    good = sorted((p for p in r.pieces if moved(p) and p.gain > 0 and not p.fed), key=lambda p: -p.gain)
    held = sorted((p for p in r.pieces if p.held and p.held[1] >= FELT and p not in good[:most]), key=lambda p: -p.held[1])
    more = lambda p: [(what, x) for what, x in (("effective life", p.m["ehp"] / now["ehp"] - 1), (str(b.stat).removeprefix("maximum "), b.pool(p.m) / b.pool(now) - 1 if b.pool(now) else 0), ("area", p.m["area"] / now["area"] - 1)) if x >= (.08 if what in ("effective life", "area") else .03)]  # noqa: E731
    trade = sorted((p for p in r.pieces if p.m and not p.fed and p not in good[:most] and p not in held[:most] and more(p)), key=lambda p: -max(x for _, x in more(p)))
    taken = [p for p in r.pieces if not p.m and "only a rare" in p.why]       # a unique sits in the slot: that says nothing of the base
    for p in taken:
        p.does += ", not tried because a unique is worn in its slot here: judge it against that unique"
    blind = taken + [p for p in r.pieces if p.m and p not in good and p not in held and p not in trade and ("stronger" in p.does and not moved(p) or any(same(x, y) for x in p.unread for y in p.lines) or not moved(p) and not p.does.startswith("raises"))]
    worse_ = [p for p in r.pieces if p.m and p not in good and p not in held and p not in blind and p not in trade]
    out += [f"Helps on it ({len(good)}), each alone:", *map(line, good[:most])]
    if len(good) > most:
        out.append("  and less: " + ", ".join(f"{event_pairs.bare(p.name)} ({b.damage(p.m) / b.damage(now) - 1:+.0%} damage)" for p in good[most:most * 3]))
    if held:
        out += ["Pays only while a state holds (can this build keep it up? ailments.py, packages.py):", *(f"  {p}: {p.held[1]:+.0%} damage while {p.held[0].removeprefix('condition')}: {' / '.join(p.lines)[:170]}" for p in held[:most])]
    if trade:
        out += ["Gives up damage here for something else. Which does this build need more?", *map(line, trade[:most])]
        if len(trade) > most:
            out.append("  and less: " + ", ".join(f"{event_pairs.bare(p.name)} (" + ", ".join(f"{x:+.0%} {what}" for what, x in more(p)) + f" for {b.damage(p.m) / b.damage(now) - 1:+.0%} damage)" for p in trade[most:]))
    if r.pile:
        out += ["Piled up, the best first, each on top of those before it:", *(f"  {text}" for text, _ in r.pile), f"  all of it: {b.told(r.best[1], now)}"]
    if together := [x for x in r.pairs if x[0] >= 2 * FELT][:5]:
        out += ["Worth more together than apart:", *(f"  {p} with {q}: {b.told(m, now)}" for _, p, q, m in together)]
    r.open = [*((p, "helps") for p in good[:most]), *((p, "waits") for p in held[:most]), *((p, "trades") for p in trade[:most]), *((p, "unmeasured") for p in blind)]
    if blind:
        out += [f"NOT MEASURED, as Path of Building counts nothing of it ({len(blind)}). That is no verdict: work each out by hand, and say why one stays out:",
                *(f"  {p} ({p.does.split(', ')[0]}{', not tried: a unique sits in its slot' if p in taken else ''}): {' / '.join(dict.fromkeys([*p.unread, *p.lines]))[:230]}{by_hand(b, r, p)}" + (f" -> typed in as the glossary says ({p.spelled[0]}): {p.spelled[1]:+.0%} damage, {p.spelled[2]:+.0%} effective life while it lasts" if p.spelled else "") for p in sorted(blind, key=lambda p: ("with each use" not in p.does, not p.spelled, "raises" in p.does, str(p))))]
    idle = [p for p in worse_ if all(abs(x) < .005 for x in (b.damage(p.m) / b.damage(now) - 1, p.m["ehp"] / now["ehp"] - 1, b.pool(p.m) / b.pool(now) - 1 if b.pool(now) else 0))]
    worse_ = sorted((p for p in worse_ if p not in idle), key=lambda p: -p.gain)
    if idle:
        out.append("Made no difference here, which says it had nothing to work on, not that it is bad: " + ", ".join(event_pairs.bare(p.name) for p in idle))
    if worse_:
        out.append("Worse than what is in its place: " + ", ".join(f"{event_pairs.bare(p.name)} ({b.damage(p.m) / b.damage(now) - 1:+.0%} damage{'' if not b.pool(now) else f', {b.pool(p.m) / b.pool(now) - 1:+.0%} ' + b.stat.removeprefix('maximum ')})" for p in worse_[:most * 2]) + (f". And {', '.join(event_pairs.bare(p.name) for p in worse_[most * 2:])}" if len(worse_) > most * 2 else ""))
    if cant := [p for p in r.pieces if not p.m and p not in taken]:
        why = defaultdict(list)
        for p in cant:
            why[re.sub(r"^.*\(lvl \d+\): ", "", p.why)[:120]].append(str(p))
        out.append("Could not be put on: " + "; ".join(f"{', '.join(names[:8])} ({text})" for text, names in why.items()))
    return out


def unpushed(custom: dict, line: str) -> dict:
    """The typed lines without the one that stands for gear."""
    return {k: v for k, v in custom.items() if not line or line not in str(v) and line not in str(k)}


def by_hand(b: Bench, r: Result, p: Piece) -> str:
    """What a piece that gives the stat back is worth on this build, from the engine's own count."""
    if not b.stat or "with each use" not in p.does:
        return ""
    c = engine.concept(b.skill, b.stat, b.who)
    share = next((s for s, _, row in c["returns"] if row[:2] == (p.source, p.name)), 0)
    return f" (about {share:.0%} a use: {share * b.pool(r.best[1]):,.0f} on this build)" if share else ""


def chosen(b: Bench, stats: dict[str, dict]) -> list[str]:
    """Three engines: two stats and the hardest thing that goes off, or one stat and two such things where no stat refills itself with this skill."""
    first = next(iter(stats.values()))
    strong = first["loop"] >= engine.BIG or first["own"]
    off = list(dict.fromkeys(event_pairs.bare(r[3]) for r in engine.payoffs(b.skill) if r[0] >= .5 and r[5] in ("", b.who)))
    return [*[s for s in stats if s in STAT][:2 if strong or not off else 1], *off[:1 if strong else 2]]


def untried(skill: str) -> str:
    """What to say to a search for this skill in a job that never ran this tool, '' when it did or no job is open."""
    job = jobs.current()
    if not job or any(r.get("tool") == "engine_pieces.py" for r in runlog.rows(job["id"]) if r["kind"] == "run"):
        return ""
    return (f"NOT TRIED YET: the pieces of {skill}'s engines, which this search doesn't look for. First: python tools/engine_pieces.py <draft>. It measures each on a build made for it, names what Path of Building "
            "can't count, and says which engines are too close to turn one down.")


def jewels(b: Bench, name: str, build: Path) -> list[dict]:
    """The unique jewels on the version that was written, saved to be decided like the other pieces. No unique list of pieces holds them, as no two copies are alike."""
    import unique_jewels   # it loads much that only this needs
    job, rows, was = (jobs.current() or {}).get("id") or "no job", [], None
    before = {x["id"]: x for x in of_job(b.skill, job)}
    with Pob() as pob:
        info = pob.load(build)
        was = info["base"]
        found, missed = unique_jewels.find(pob, info, pob.view())
    owed = unique_jewels.worth_saying(found, was)

    def row(jewel: str, standing: str, said: str, damage: float | None = None, life: float | None = None) -> None:
        key = hashlib.sha256("|".join((job, b.skill, b.who, "jewels", jewel)).encode()).hexdigest()[:12]
        old = before.get(key, {})
        rows.append({"id": key, "at": stamp(), "job_id": job, "skill": b.skill, "ascendancy": b.who, "engine": name, "source": "jewels", "piece": jewel, "standing": standing, "damage": damage, "life": life, "said": said[:600],
                     "verdict": old.get("verdict") or "", "why": old.get("why") or "", "game_version": db.version("uniques")})
    for jewel, copies in owed.items():
        gain = copies[0].gain(was)
        row(jewel, "helps" if gain["damage"] > 0 else "trades", unique_jewels.line(copies[0], was), gain["damage"], gain["life"])
    for jewel, why in missed.items():
        row(jewel, "unmeasured", why)
    print("\n## Unique jewels on it, each with the lines that do most\n" + ("\n".join(f"  {n}: {unique_jewels.line(c, was)}" for n, cs in owed.items() for c in cs[:3]) or "  none gives clearly more than what is there")
          + (f"\n  not measured: {', '.join(missed)}" if missed else ""))
    if rows:
        records.save("engine-pieces", *rows)
    return [x for x in rows if not x["verdict"]]


def keep(b: Bench, name: str, r: Result) -> list[dict]:
    """Saves the pieces of the engine that was chosen. Those on the written build are in; what was decided before in this job stays decided. The ones still open."""
    job = (jobs.current() or {}).get("id") or "no job"
    before, rows = {x["id"]: x for x in of_job(b.skill, job)}, []
    now = r.m
    for p, standing in r.open:
        key = hashlib.sha256("|".join((job, b.skill, b.who, p.source, p.name)).encode()).hexdigest()[:12]
        old, on = before.get(key, {}), b.has(r.best[0], p)
        rows.append({"id": key, "at": stamp(), "job_id": job, "skill": b.skill, "ascendancy": b.who, "engine": name, "source": p.source, "piece": event_pairs.bare(p.name), "standing": standing,
                     "damage": b.damage(p.m) / b.damage(now) - 1 if p.m else None, "life": p.m["ehp"] / now["ehp"] - 1 if p.m else None, "said": " / ".join(dict.fromkeys([*p.unread, *p.lines]))[:300],
                     "verdict": "in" if on else old.get("verdict") or "", "why": "on the version that was written" if on else old.get("why") or "", "game_version": db.version("uniques")})
    for said in r.heart:
        piece, _, at = said.removesuffix(" (on it already)").partition(" in ")
        key = hashlib.sha256("|".join((job, b.skill, b.who, "heart", piece)).encode()).hexdigest()[:12]
        rows.append({"id": key, "at": stamp(), "job_id": job, "skill": b.skill, "ascendancy": b.who, "engine": name, "source": "heart", "piece": event_pairs.bare(piece), "standing": "helps", "damage": None, "life": None,
                     "said": at, "verdict": "in", "why": "what the engine can't be without", "game_version": db.version("uniques")})
    if rows:
        records.save("engine-pieces", *rows)
    return [x for x in rows if not x["verdict"]]


SOCKET = re.compile(r"(Helmet|Body Armour|Gloves|Boots|Weapon [12]) \d+")


def kept_by_search(x: dict, skill: str) -> dict[str, str]:
    """What a search has to leave on this loadout, as --keep says it: the heart of the engine chosen in this job. Path of Building counts little of what it gives
    back, so a search takes it off for a few percent of damage and the engine with it. piece -> words; only what is still worn or taken."""
    nodes, out = make_build.tree_data()["nodes"], {}
    taken = {str(nodes[i].get("name")).lower() if isinstance(i, int) else str(i).lower() for i in x["passives"] if not isinstance(i, int) or i in nodes}
    for r in of_job(skill):
        if r["source"] != "heart" or r["verdict"] != "in":
            continue
        name = r["piece"]
        worn = [slot for slot, raw in x["items"].items() if name.lower() in str(raw).lower()]
        if name.lower() in taken:
            out[name] = f"passive: {name}"
        elif worn:
            slot = m[1] if (m := SOCKET.fullmatch(r["said"])) else ""
            out[name] = f"rune: {slot}" if slot in worn else f"item: {worn[0]}"
    return out


def stamp() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="microseconds")


def of_job(skill: str, job: str = "") -> list[dict]:
    """The pieces saved for this skill in this job, as they stand now."""
    job = job or (jobs.current() or {}).get("id") or "no job"
    return [r for r in records.kept("engine-pieces") if r["job_id"] == job and r["skill"].lower() == skill.lower()]


def listed(rows: list[dict]) -> list[str]:
    order = ("helps", "waits", "trades", "unmeasured")
    words = {"helps": "Helps, measured", "waits": "Pays while a state holds", "trades": "Gives up damage for something else", "unmeasured": "Not measured: nobody knows yet what it does here"}
    out = []
    for what in order:
        if mine := [r for r in rows if r["standing"] == what]:
            out += [f"{words[what]}:", *(f"  {r['piece']}" + (f" ({r['damage']:+.0%} damage, {r['life']:+.0%} effective life)" if r["damage"] is not None and what != "unmeasured" else "") + f": {r['said'][:150]}" for r in mine)]
    return out


def undecided(skill: str) -> str:
    """Why a search for this skill waits, '' when nothing of the chosen engine is open in this job."""
    left = [r for r in of_job(skill) if not r["verdict"]]
    return (f"{len(left)} pieces of the engine you chose ({left[0]['engine']}) are neither in nor out: {', '.join(r['piece'] for r in left[:12])}{' ...' if len(left) > 12 else ''}. "
            f"Say which, with why: python tools/engine_pieces.py decide \"{skill}\"") if left else ""


def decide(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="engine_pieces.py decide", description="Says in or out of each piece of the engine you chose; without --in and --out it lists the open ones.")
    ap.add_argument("skill")
    ap.add_argument("--in", dest="ins", action="append", default=[], metavar="PIECES", help='"<piece>; <piece>": they go on the build')
    ap.add_argument("--out", dest="outs", action="append", default=[], metavar="PIECES = WHY", help='"<piece>, <piece> = <why>; <piece> = <why>": a reason about this build, in your words')
    a = ap.parse_args(argv)
    rows = of_job(a.skill)
    if not rows:
        print(f"nothing saved for {a.skill} in this job. First: python tools/engine_pieces.py <draft> --engine \"<the one you chose>\" -o idea.xml", file=sys.stderr)
        return 1
    by, said, odd = {r["piece"].lower(): r for r in rows}, {}, []
    for verdict, text in [*(("in", t) for x in a.ins for t in x.split(";")), *(("out", t) for x in a.outs for t in x.split(";"))]:
        names, _, why = (t.strip() for t in text.partition("="))
        found = [names] if names.lower() in by else [n.strip() for n in names.split(",")]      # a name can have a comma of its own
        for n in filter(None, found):
            if n.lower() not in by:
                odd.append(f"no piece {n!r} in the list")
            elif verdict == "out" and len(why) < 8:
                odd.append(f"{n}: out needs a reason: \"{n} = <why>\"")
            else:
                said[n.lower()] = {**by[n.lower()], "at": stamp(), "verdict": verdict, "why": why}
    if said:
        # A second engine written in the same job lists some pieces again: what was said of a piece holds for each of its rows.
        records.save("engine-pieces", *({**r, **{k: said[r["piece"].lower()][k] for k in ("at", "verdict", "why")}} for r in rows if r["piece"].lower() in said))
    now = [said.get(r["piece"].lower(), r) for r in rows]
    left = [r for r in now if not r["verdict"]]
    print(f"{rows[0]['skill']}, {rows[0]['engine']}: {sum(r['verdict'] == 'in' for r in now)} in, {sum(r['verdict'] == 'out' for r in now)} out, {len(left)} open" + (", so a search can start" if not left else ""))
    if left:
        print("\n".join(listed(left)))
    if odd:
        print("NOT SAVED: " + "; ".join(odd), file=sys.stderr)
    return 1 if odd else 0


def main() -> int:
    if sys.argv[1:2] == ["decide"]:
        return decide(sys.argv[2:])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout", help="can be left out when the file has only one")
    ap.add_argument("--skill", default="", help="the skill the engine is for, when it isn't the first one")
    ap.add_argument("--engine", action="append", default=[], metavar="STAT OR PIECE", help="can be given more than once")
    ap.add_argument("--with", dest="idea", metavar="CHANGES", help="what an engine of your own can't be without, in try_out.py's words; --engine then names it")
    ap.add_argument("--most", type=int, default=15, help="lines of each list (default 15)")
    ap.add_argument("-o", "--out", type=Path, metavar="FILE", help="write the best version; with several engines, of the first one named")
    a = ap.parse_args()
    if not tree_path.here():
        print("NOT COMPLETE: this copy has no passive tree yet (python tools/setup_toolkit.py)")
        return 1
    if a.idea and len(a.engine) != 1:
        ap.error("--with goes with one --engine, the name you give it")
    if a.out and a.out.exists():
        print(f"NOTHING TRIED OR WRITTEN: {a.out} exists already, and this never writes over a build", file=sys.stderr)
        return 2
    began, results = time.time(), []
    with tempfile.TemporaryDirectory(prefix="poe2-pieces-") as tmp:
        try:
            b = Bench(a.build, a.loadout, tmp, a.skill)
        except (*try_out.CANT, OSError) as e:
            print(e, file=sys.stderr)
            return 1
        try:
            stats, known = {c["stat"]: c for c in engine.top(b.skill, b.who, len(engine.STATS))}, triggers(b)
            asked = a.engine or chosen(b, stats)
            if odd := [x for x in asked if x not in stats and x not in known and not a.idea]:
                print(f"no engine {odd[0]!r} for {b.skill}. Stats: {', '.join(stats)}. Pieces that go off: {', '.join(known)}", file=sys.stderr)
                return 1
            print(f"# The pieces of {b.skill}'s engines on {b.who or b.plan['class']}, each tried on a build made on that engine\nAs it came: {b.base['dps']:,.0f} damage, {b.base['ehp']:,.0f} effective life, {b.base['points']} of {b.points} points")
            for name in asked:
                print(f"\n## {name}", flush=True)
                r = of_own(b, name, a.idea, print) if a.idea else (of_stat(b, stats[name], print) if name in stats else of_trigger(b, name, print))
                if name in known and not a.idea and not b.trigger:
                    print(r.name)
                print("\n".join(said(b, r, a.most)), flush=True)
                results.append((name, b.damage(r.best[1]), r))
            if len(results) > 1:
                top = max(d for _, d, _ in results)
                print("\n## Side by side, each with its own pieces piled on\n" + "\n".join(f"  {name}: {d:,.0f} damage, {r.best[1]['ehp']:,.0f} effective life" for name, d, r in results))
                if near := [name for name, d, _ in results if top / CLOSE < d < top]:
                    print(f"UNDECIDED: {', '.join(near)} within {CLOSE:g} times of the best. Gear and tree made for one engine move it further than that, so don't turn one down on these numbers: "
                          "write each with -o and give each quick_build.py search --quick, then choose.")
            if a.out:
                best = results[0][2].best[0]
                best["loadouts"][0]["custom"] = unpushed(best["loadouts"][0]["custom"], results[0][2].line)
                make_build.make({k: v for k, v in best.items() if k not in try_out.OWN}, a.out)
                print(f"Wrote {a.out}: {results[0][0]} with its pile")
                left = keep(b, results[0][0], results[0][2]) + jewels(b, results[0][0], a.out)
                print(f"{len(left)} of its pieces are open. Say in or out of each, out with a reason about this build; the concept is settled when none is open, and a search doesn't start before: python tools/engine_pieces.py decide \"{b.skill}\" --in \"...\" --out \"<piece>, <piece> = <why>; ...\"")
        finally:
            b.crew.close()
    print(f"\n{time.time() - began:.0f} s. " + ("" if a.out else "Next, the engine you choose: --engine \"<its name>\" -o idea.xml, or your own when it isn't here: --engine \"<name>\" --with \"<its pieces>\" -o idea.xml. That saves its pieces, and each is then in or out before a search starts (decide)."))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
