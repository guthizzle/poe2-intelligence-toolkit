#!/usr/bin/env python3
"""Enablers with their payoffs: what brings a state about (Surrounded, Blinded, Ignited, Low Life ...), what that switches on, and which of them pay on a build.

  python tools/packages.py list                              every state that a unique, passive, gem, modifier or rune brings about
  python tools/packages.py list surrounded                   one state: what brings it about, how much of the time, what it switches on
  python tools/packages.py rank build.xml --loadout "..."    each enabler put on this build with its payoffs, measured in Path of Building, the best first
  python tools/packages.py tried ["<build>"]                 what the searches tried on a build, and why each lost

A search that tries one change at a time never finds these: the enabler alone loses to a good rare, and its payoffs alone count nothing, because Path of Building
leaves out every line whose state is switched off. `rank` puts both on together:

1. The enabler is worn (or its passive taken) and the state is ticked for its share of the time on a boss and in packs (table "condition_uptime"). A share nobody
   settled counts as half, and says so.
2. Up to --steps notables or payoffs are taken with it, for as many of the passives that do least then: the tree never grows.
3. The build without it gets the same number of tree changes. The gain shown is over that build, so a tree that could be better anyway wins nothing here.

Then the uniques that wait for the same state are tried beside it. What it costs in resistances, attributes, Spirit, mana or life back is named, not mended:
other gear has to give it.

An enabler can be a unique, a passive, a support, a skill cast beside the main one for its state alone (a curse, a mark, a quick spell: the casts take their time from the damage),
a modifier or base on a rare you wear (in place of the modifier missed least) or a rune. Where no row settles the share, it is worked out from a chance on hit and the glossary's
duration, or from how often the skill is cast again. Left out: corruptions, skills that need a corpse, combo or other weapon, and warcries.
The rest of the gear and tree isn't made again around it, so a package that loses by little can still win a whole search: `quick_build.py search` tries the best one
that way by itself, keeps it only when the build then scores better, and saves how it went (`tried`).
Payoffs marked "by its words" are lines Path of Building can't read, so the gain leaves them out.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import tempfile
import threading
import time
import uuid
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ailments  # noqa: E402
import build_check  # noqa: E402
import build_xml  # noqa: E402
import db  # noqa: E402
import fight_rows  # noqa: E402
import gem_fit  # noqa: E402
import gear_search  # noqa: E402
import gear_tune  # noqa: E402
import make_build  # noqa: E402
import mana_fix  # noqa: E402
import obtainable  # noqa: E402
import prices  # noqa: E402
import records  # noqa: E402
import skill_test  # noqa: E402
import support_check  # noqa: E402
import tree_path  # noqa: E402
import tree_search  # noqa: E402
import upgrades  # noqa: E402
from conditions import SCENES, called, missing, share, states, things, uptimes  # noqa: E402, F401
from pob_headless import Pob, PobError  # noqa: E402
from uptimes import cast_share, plain, without  # noqa: E402

REACH = 6           # passives at most to a notable
FAR = 12            # passives at most to an enabler or a payoff: what a whole package pays for
STEPS = 3           # changes of the tree that come with an enabler
DEEP = 8            # packages that get their payoffs measured one on top of the other, beside the best of each state whose share is settled
NEAR = 12           # passives a step tries: so many of those that gave most in the first look, and of those that gave most a point
ONLY = {"Minions from Supported|Commanding Minions": "Minion", "Curses from Supported": "Curse"}     # a support that works for these skills alone
FELT = 0.02         # of the damage: a state that adds less, or a package that gains less, isn't worth making gear for
MOSTLY = 0.4        # of the fight the state has to hold for a search to count on it, always at its share
MENDED = 0.6        # of the effective life lost with a resistance: what other gear is thought to win back, so that a near miss gets its search
MENDS = 0.2         # of the score: how far behind a package may be before its gear is made again
NEARLY = 0.95       # of the fight: a state that holds so long already needs no second enabler
SPIRIT = 50         # how much missing Spirit other gear is thought to give back; an amulet rolls about as much
SKILLS = 9          # skill gems a character can use at once (unverified: from memory, no library page says it)
HIT = re.compile(r"(?:(\d+(?:\.\d+)?)% (?:global )?chance to|\balways|^crushes|^blind)\b.*\bon hit\b", re.I)
ON_CRIT = re.compile(r"(\d+(?:\.\d+)?)% chance to gain .*when you deal a critical hit", re.I)
AT_TIMES = re.compile(r"full life|ambush|boosted|companion|minion|totem|block|warcr|chilled|drenched|primed|\b(if|while|when|instead)\b", re.I)      # a hit alone isn't enough
NOT_ALONE = re.compile(r"corpse|shapeshift|consum|glory|combo|\bfrozen\b.*target", re.I)      # a skill that needs something else first
OWN_HITS = {"enemy-shocked": "shock", "enemy-chilled": "chill", "enemy-ignited": "ignite", "enemy-bleeding": "bleed", "enemy-poisoned": "poison", "enemy-frozen": "freeze",
            "enemy-electrocuted": "electrocute", "enemy-pinned": "pin", "enemy-heavy-stunned": "heavy stun"}      # states the build's own hits bring about, as tools/ailments.py works them out
LOSES = 0.6         # an enabler that costs more than this share of the damage by itself, state on, isn't looked at further


# --- what there is to try ---------------------------------------------------------
class Package:
    """A state with what brings it about on this build: a unique, a passive, a support, or nothing more than what the build has."""

    def __init__(self, state: dict, rows: list[dict], items: list[dict] = (), take: tuple = (), slot: str = "", gems: list[dict] = (), where: str = "", near: float = 1.0, skill: str = "", kept: tuple = ()):
        self.skill, self.kept, self.time = skill, tuple(kept), 0.0       # a skill cast beside the main one and its share of your time; the words that keep a changed rare as it has to be
        self.state, self.rows, self.items, self.take, self.slot, self.gems, self.where = state, rows, list(items), tuple(take), slot, list(gems), where
        self.name = rows[0]["thing"] if rows else ""
        self.shares = {scene: share(state["id"], [r["id"] for r in rows], scene, near) for scene in SCENES}
        self.steps: list[tuple[str, tuple]] = []        # (payoff's name, the passives taken for it)
        self.beside: list[tuple[str, str]] = []         # (payoff unique or support, where it goes)
        self.pays: set[str] = set()                     # which of the steps wait for the state; the others are as good without it
        self.back: list[int] = []
        self.on = self.off = None                       # PoB's numbers with the state on and off
        self.gain: dict[str, float] = {}
        self.why = self.own = ""                        # own: the skill whose hits do it with nothing added

    @property
    def unproven(self) -> str:
        """What its share on a boss rests on when nothing proves it: "a guess", "an estimate", else ""."""
        row = self.shares["boss"][1]
        return "a guess" if not row else "an estimate" if row["basis"] == "estimate" else ""

    def change(self, take=(), back=(), items=(), gems=()) -> dict:
        new = {i["slot"] for i in items}
        take = sorted({*self.take, *(i for _, path in self.steps for i in path), *take})
        out = {"items": [*(i for i in self.items if i["slot"] not in new), *items], "gems": [*self.gems, *gems], "add": take, "remove": sorted(back)}
        return {k: v for k, v in out.items() if v}

    @property
    def slots(self) -> set[str]:
        return {i["slot"] for i in self.items}

    @property
    def keeps(self) -> list[str]:
        """What a search has to leave alone so that the package stays one, in the words of tools/aims.py."""
        names = [self.name] * bool(self.take) + [n for n, _ in self.steps if n in self.pays]
        return [*self.kept, *(f"item: {s}" for s in sorted(self.slots - ({self.slot} if self.kept else set()))), *(f"passive: {n}" for n in dict.fromkeys(names)), *(f"support: {g['name']}" for g in self.gems)]

    def at(self, scene: str, on: dict | None = None, off: dict | None = None, part: float | None = None) -> dict:
        """The numbers over a whole fight in this scene. part: for another share of it."""
        on, off, part = on or self.on, off or self.off, self.shares[scene][0] if part is None else part
        m = on if part >= 1 or not off else {**on, **{k: part * on[k] + (1 - part) * off[k] for k in ("dps", "ehp", "move")}}
        return {**m, "dps": m["dps"] * (1 - self.time)} if self.time else m


def by_hits(line: str, rule: str, tags: set[str], hits: float, crit: float) -> tuple[float, str] | None:
    """(share of a boss fight, why) of a state that hits bring about by chance: how likely one of the hits within its duration did. None when this line says no such thing."""
    text = mana_fix.middle(line.replace("\u2014", "-"))
    m, on_crit = HIT.search(text), ON_CRIT.search(text)
    if not (m or on_crit) or not on_crit and AT_TIMES.search(text) or "spell" in text.lower() and "Spell" not in tags or re.search(r"attack|this weapon", text, re.I) and "Attack" not in tags:
        return None
    seconds = lasts(rule)
    if not seconds or hits <= 0:
        return None
    chance = min(1.0, float(on_crit[1]) / 100 * crit / 100 if on_crit else float(m[1] or 100) / 100)
    return 1 - (1 - chance) ** (hits * seconds), f"{chance:.0%} a hit, {hits:.1f} hits a second, and it lasts {seconds:g} s"


def lasts(rule: str) -> float | None:
    """The seconds a state lasts by the glossary, on an enemy where it says both."""
    m = re.search(r"(\d+(?:\.\d+)?) seconds on non-players", rule or "") or re.search(r"\blasts?\b[^.]*?(\d+(?:\.\d+)?) seconds?|duration of (\d+(?:\.\d+)?) seconds?", rule or "", re.I)
    return float(next(x for x in m.groups() if x)) if m else None


def lapsed(plan: dict, p: Package) -> dict:
    """The plan in the moments when the state doesn't hold."""
    if p.skill:
        plan = {**plan, "loadouts": [{**plan["loadouts"][0], "skills": [g for g in plan["loadouts"][0]["skills"] if g["gems"][:1] != [p.skill]]}]}
    x, lines = plan["loadouts"][0], [r["line"] for r in p.rows if r["does"] in ("makes", "eases")]
    return {**plan, "loadouts": [{**x, "items": {s: without(raw, lines) if s == p.slot else raw for s, raw in x["items"].items()}, "config": {k: v for k, v in x["config"].items() if k != p.state["setting"]}}]}


def best_roll(raw: str, lines: list[str]) -> str:
    """The unique's text with the enabling lines at the end of their range: a roll that doesn't do it isn't the one to buy."""
    want = {plain(x) for x in lines}
    return "\n".join(re.sub(r"\{range:[\d.,]+\}", "{range:1}", x) if plain(x) in want else x for x in raw.split("\n"))


class Rank:
    def __init__(self, build: Path, loadout: str | None, scene: str = "boss", steps: int = STEPS, deep: int = DEEP, only: str = "", say=lambda line: None, most: int = 99):
        self.build, self.scene, self.steps, self.deep, self.say, self.only, self.most = Path(build), scene, steps, deep, say, only.lower(), most      # most: states followed in any case
        self.folder = tempfile.TemporaryDirectory(prefix="poe2-packages-")
        self.local, self.open = threading.local(), []
        first = self.pob(None, loadout)
        self.loadout = loadout = self.local.loadout
        self.view, self.was = first.view(), first.eval()
        if self.was["dps"] <= 0:
            raise PobError("this loadout deals no damage in Path of Building, so nothing can be compared")
        self.off = {o["var"] for o in first.conditions()["options"]}
        self.need = {"rarity": self.was["rarity"], "chaos": self.was["chaos_res"], "recovery": gear_search.recovery(self.was)}
        self.nodes = make_build.tree_data()["nodes"]
        self.pool = ThreadPoolExecutor(min(4, os.cpu_count() or 1))
        self.plain = upgrades.leaves(first, self.build, loadout, lambda tries: list(self.pool.map(lambda t: self.pob(None).eval(**t), tries)), self.was, self.need, most=FAR + 2 * steps)
        self.taken = {n["id"] for n in self.view["nodes"]}
        self.end = skill_test.in_hand(first, self.was)      # " Swap" when the main skill is used with the second weapon set
        self.hands = {"Weapon 1": "", "Weapon 2": "", **{i["slot"].removesuffix(" Swap"): i["type"] for i in self.view["items"] if "Weapon" not in i["slot"] or i["slot"].endswith("Swap") == bool(self.end)}}
        self.worn = {re.sub(r"\^x?\w{6}|\^\d", "", i["lines"][0]).strip().lower() for i in self.view["items"] if i["lines"]}
        self.near = fight_rows.close(build_check.tags(self.main))[0]
        self.texts = first.describe()["items"]
        self.tags = build_check.tags(self.main)
        self.at = self.local.level if self.local.level < skill_test.ENDGAME else 0       # no unique it can't wear yet
        self.level, self.bases = self.local.level, {b["name"]: b for b in db.where(gear_search.ROOT / "data/item-bases/bases.jsonl")}
        self.hits = next((x["hits_ps"] for x in first.parts() if x["main"] and x["picked"]), self.was["speed"]) * self.was["hit"] / 100
        groups = [g for g in first.describe()["groups"] if g["enabled"] and g["gems"]]
        self.groups = {g["index"]: [m["name"] for m in g["gems"]] for g in groups}
        self.gems = {g["name"].lower() for group in groups for g in group["gems"] if g["enabled"]}
        self.sockets_used = sum(not g.get("from") for g in make_build.plan_of(self.build, loadout)["loadouts"][0]["skills"])
        self.sockets = self.places(groups)
        self.ways = self.reachable()
        self.by_hits = self.own_hits(first)
        self.states = states()
        self.skipped: dict[str, list[str]] = defaultdict(list)

    # PoB
    def pob(self, setting: str | None, loadout: str | None = None, skill: str = "") -> Pob:
        """This thread's Path of Building with the build open, and with this state ticked and this skill socketed when asked for."""
        mine = self.local.__dict__.setdefault("pobs", {})
        want = "+".join(x for x in (setting, skill) if x)
        key = "on" if want else "off"
        if key not in mine:
            mine[key] = [Pob(), None]
            self.open.append(mine[key][0])
        pob, now = mine[key]
        if now != (want or self.build):
            file = self.build
            if want:
                file = Path(self.folder.name) / f"{want}.xml"
                if not file.exists():
                    part = file.with_suffix(f".{threading.get_ident()}")
                    tree_search.turn_on(self.build, part, self.loadout, [setting] if setting else [])
                    if skill:
                        socket_skill(part, self.loadout, skill)
                    os.replace(part, file)
            pob.load(file)
            self.local.loadout = loadout or getattr(self, "loadout", None) or pob.loadouts()[0]
            seen = pob.loadout(self.local.loadout)["context"]
            self.local.level = seen["level"]
            self.main = getattr(self, "main", seen["main_skill"])
            if seen["main_skill"] != self.main:      # the copy has no notes beside it that say which skill is played
                pob.show(self.main)
            mine[key][1] = want or self.build
        return pob

    def numbers(self, pob: Pob) -> dict[int, int]:
        """The number each group of this build has in that Path of Building: it puts a weapon's own attack behind the others or between them, as it comes."""
        if not hasattr(self, "groups"):
            return {}
        left = {g["index"]: [m["name"] for m in g["gems"]] for g in pob.describe()["groups"] if g["gems"]}
        out = {}
        for k, gems in self.groups.items():
            here = k if left.get(k) == gems else next((i for i, x in left.items() if x == gems), None)
            if here is not None:
                out[k] = here
                del left[here]
        return out

    def swap(self, pob: Pob, change: dict) -> dict:
        turned = self.numbers(pob) if change.get("gems") else {}      # every time: an item tried before may have moved them
        return pob.swap(**{**change, **({"gems": [{**g, "group": turned.get(g["group"], g["group"])} for g in change["gems"]]} if change.get("gems") else {})})

    def on(self, p: Package) -> Pob:
        return self.pob(p.state["setting"], skill=p.skill)

    def both(self, p: Package, change: dict) -> tuple[dict, dict | None]:
        """PoB's numbers with the state on, and with it off when that is part of the fight."""
        return self.swap(self.on(p), change), self.lapsed(p, change) if p.shares[self.scene][0] < 1 else None

    def lapsed(self, p: Package, change: dict) -> dict:
        """The numbers while the state doesn't hold."""
        lines = [r["line"] for r in p.rows if r["does"] in ("makes", "eases")]
        items = [{**i, "raw": without(i["raw"], lines)} if i in p.items[:1] and not p.kept else i for i in change.get("items", ())]
        return self.swap(self.pob(None), {**change, **({"items": items} if items else {})})

    def worth(self, p: Package, change: dict) -> tuple[float, float]:
        """(damage, speed and effective life in one, the damage alone) over a fight, as gear_search.py weighs them."""
        m = p.at(self.scene, *self.both(p, change))
        return upgrades.worth(m, self.was), m["dps"]

    # what to try
    def held(self, slot: str) -> str:
        """The slot as the main skill uses it: a weapon in the set it is used with. One in the other set isn't held when it hits."""
        return slot.removesuffix(" Swap") + self.end if slot.startswith("Weapon") else slot

    def wear(self, pob: Pob, name: str, slot: str, kind: str, lines=()) -> list[dict]:
        """The item changes that put this unique on, with the runes of what it takes the place of."""
        items = [{**i, "slot": self.held(i["slot"])} for i in skill_test.put_on(pob, name, slot, kind, self.hands)]
        if items:
            raw, runes = best_roll(items[0]["raw"], list(lines)), re.findall(r"^Rune: (.+)$", self.texts.get(self.held(slot), ""), re.M)
            if runes and kind not in ("Belts", "Amulets", "Rings", "Quivers"):
                raw = pob.socket_item(raw, runes)["raw"]
            items[0]["raw"] = raw
        return items

    def on_a_rare(self, pob: Pob, r: dict) -> list[tuple[str, str, str, tuple]]:
        """(slot, the item's text, the words for it, what a search has to keep) for each worn rare that can have this modifier or rune: a modifier takes the place of the one missed
        least, one that comes with a base brings the base, and a rune takes the last socket."""
        out, con = [], db.game()
        mod = con.execute("select kind, text, item_level from modifier where id = ?", (r["thing"],)).fetchone() if r["kind"] == "modifier" else None
        pools = {x for x, in con.execute("select pool from pool_modifier where modifier_id = ?", (r["thing"],))}
        bases = [x for x, in con.execute("select b.name from base_line l join item_base b on b.id = l.base_id where l.modifier_id = ? and b.release_state = 'released'", (r["thing"],))]
        for slot, raw in self.texts.items():
            worn = gear_search.worn_mods(raw) if not upgrades.LEFT_ALONE.search(slot) and "Corrupted" not in raw and "Mirrored" not in raw else None
            base = worn and self.bases.get(worn[1])
            if not base or slot != self.held(slot):
                continue
            now = re.findall(r"^Rune: (.+)$", raw, re.M)
            if mod and mod[0] in ("prefix", "suffix") and base["mod_pool"] in pools:
                m = {"text": mod[1], "ilvl": mod[2] or 1}
                ways = [(upgrades.with_mod(raw, m, lines), text) for lines, text in [*([([], "")] * (len(worn[2]) < 6)), *upgrades.affixes(raw)]]
                ways = [w for w in ways if upgrades.faults(w[0]) <= upgrades.faults(raw)]
                if ways:
                    text, old = max(ways, key=lambda w: upgrades.worth(pob.swap(items=[{"slot": slot, "raw": w[0]}]), self.was))
                    out.append((slot, text, f"in place of {old}" if old else "in a free place", (f"modifier: {slot} = {mana_fix.middle(mod[1])}",)))
            elif mod and mod[0] == "implicit":
                mods = "\n".join(worn[0][i] for m in worn[2] for i in m["lines"])
                for b in bases:
                    if (new := self.bases.get(b)) and new["item_class"] == base["item_class"] and new["mod_pool"] == base["mod_pool"] and new["drop_level"] <= self.level and b != worn[1]:
                        out.append((slot, gear_search.shell(pob, b, tuple(x for x in now if x != "None"), "") + "\n" + mods, f"on the base {b} in place of {worn[1]}", (f"base: {slot}",)))
            elif r["kind"] == "rune or other" and now and r["thing"] in gear_search.rune_names(base, self.level) and self.says_here(r, slot, base):
                lines = [x for x in upgrades.split(pob.item_text(base=worn[1], runes=[x for x in [*now[:-1], r["thing"]] if x != "None"])["raw"])[1] if "{rune}" in x]
                out.append((slot, upgrades.runed(raw, [*now[:-1], r["thing"]], lines), f"in the socket of {now[-1] if now[-1] != 'None' else 'nothing'}", (f"rune: {slot}",)))
        return out

    def own_hits(self, pob: Pob) -> dict[str, tuple[float, str]]:
        """State -> (its share of the boss fight, the skill that does it) for each that the build's hits bring about with nothing added."""
        m = ailments.on_boss(pob, pob.loadout(self.loadout))
        all_ = {**m["enemy"], **m["held"]}
        return {state: (e["share"], e["by"][0]) for state, kind in OWN_HITS.items() if (e := all_[kind])["share"] > 0 and e["by"]}

    def says_here(self, r: dict, slot: str, base: dict) -> bool:
        """Whether a rune has this line in this kind of item, and the character can use it: a Bonded line needs Wisdom of the Maji."""
        bonded = any("benefits of Bonded modifiers" in s for n in self.view["nodes"] for s in n.get("stats") or [])
        for target, grants, extra in db.game().execute("select target, grants, bonded from socketable where name = ?", (r["thing"],)):
            if target in (slot, slot + "s", base["class_name"]) and r["line"] in "\n".join([grants or "", (extra or "") * bonded]):
                return True
        return False

    def castable(self, r: dict) -> bool:
        """Whether this is a skill the character could cast beside the main one for the state alone: no buff that stays on, no minion, nothing that needs a corpse or another weapon."""
        row, tags = obtainable.gem_index().get(r["thing"].lower()) or {}, build_check.tags(r["thing"])
        if r["thing"] not in obtainable.allowed("skills") or row.get("source") != "gem" or self.sockets_used >= SKILLS or tags & {"Persistent", "Minion", "Meta", "Trigger", "Shapeshift", "Companion", "Channelling"} or NOT_ALONE.search(gem_text(r["thing"])):
            return False
        needs = {{"Warstaff": "Quarterstaff"}.get(w, w) for w in skill_test.weapons_for(r["thing"])}
        return not needs or bool(needs & {w.replace("One Handed", "One Hand").replace("Two Handed", "Two Hand") for w in self.hands.values()})

    def settle(self, p: Package) -> None:
        """The share of a boss fight where no row has it: a skill's from how long its effect lasts and what the cast takes, a chance on hit from the hits the main skill deals."""
        if p.skill:
            c = next((c for c in self.on(p).costs() if c["name"] == p.skill), None)
            if not c or c["triggered"]:
                p.why = "no skill to cast here"
                return
            seconds = c["duration"] if p.state["id"] in ("enemy-cursed", "enemy-marked") else lasts(p.state["rule"])
            if seconds:
                part, p.time = cast_share({**c, "duration": seconds})
                row = {"basis": "worked out", "needs": f"cast it again every {max(seconds, c['cooldown'] or 0):.0f} s, which takes {p.time:.0%} of your time", "why": "", "near": 0}
                p.shares = {s: (part, row) for s in SCENES}
        elif not p.shares["boss"][1] and (not p.gems or self.groups[p.gems[0]["group"]][0] == self.main):
            rows = [r for r in p.rows if r["does"] == "makes"]
            local = any(re.search("Local|Implicit", r["thing"]) and p.slot.startswith("Weapon") for r in rows)
            if (found := [x for r in rows if (x := by_hits(r["line"], p.state["rule"], self.tags, self.hits, self.was["crit"]))]) and (not local or "Attack" in self.tags):
                part, why = max(found)
                p.shares["boss"] = part, {"basis": "worked out", "needs": why, "why": why, "near": 0}

    def reachable(self) -> dict[int, tuple]:
        """Passive -> the passives that lead to it from the tree, itself last; none further than FAR, no keystone, no jewel socket."""
        graph, have = self.plain.graph, self.plain.taken
        came, edge, out = {}, sorted(have), {}
        for _ in range(FAR):
            new = []
            for i in edge:
                for j in sorted(graph.get(i, ())):
                    if j not in have and j not in came:
                        came[j] = i
                        new.append(j)
            edge = new
        for i in came:
            path = [i]
            while came[path[-1]] not in have:
                path.append(came[path[-1]])
            if not (self.nodes[i].get("isKeystone") or self.nodes[i].get("isJewelSocket")):
                out[i] = tuple(reversed(path))
        return out

    def name(self, i: int) -> str:
        return str(tree_path.view(self.nodes[i]).get("name", i))

    def places(self, groups: list[dict]) -> list[tuple[list[int], list[str], int]]:
        """(groups that hold the same gems, those gems, the place of the support that is missed least) for each skill that counts in Full DPS.
        A support that Path of Building gives nothing or less than nothing for is there for something it can't see, so it stays."""
        out, names = [], self.groups
        for g in groups:
            gems = names[g["index"]]
            if g["full_dps"] and gems not in [x[1] for x in out] and skill_test.held(gems) < len(gems):
                same, spots = [k for k, x in names.items() if x == gems], range(skill_test.held(gems), len(gems))
                lost = self.pool.map(lambda i: self.swap(self.pob(None), {"gems": [{"group": k, "index": i + 1, "remove": True} for k in same]}), spots)
                if missed := [(x, i) for x, i in zip((upgrades.worth(m, self.was) for m in lost), spots) if x < 0]:
                    out.append((same, gems, max(missed)[1]))
        return out

    def socket(self, name: str) -> list[tuple[list[dict], str]]:
        """(the gem changes that put this support in the place of the one missed least, the words for it) for each skill that can have it."""
        active, bodies = support_check.load(support_check.DEFAULT_SRC)
        needs = {what for words, what in ONLY.items() if re.search(words, gem_text(name))}
        if name not in gear_tune.support_names(True, False) or name in gear_tune.lineage_only() and name.lower() in self.gems:
            return []
        out = []
        for same, gems, i in self.sockets:
            rest = {upgrades.family(x) for k, x in enumerate(gems) if k != i}
            if needs <= build_check.tags(gems[0]) and name in fits(gems[0]) and name not in gems and upgrades.family(name) not in rest and not mana_fix.WAITS.search(bodies.get(name, "")) and not support_check.blocked_by(name, bodies.get(name, ""), active.get(gems[0]) or set()):
                out.append(([{"group": k, "index": i + 1, "name": name} for k in same], f"on {gems[0]} in place of {gems[i]}"))
        return out

    def same(self, r: dict) -> set[int]:
        """Every place on the tree of the passive this row names."""
        return places().get(r["node"], {r["node"]})

    def has(self, r: dict) -> bool:
        """Whether the build wears, took or uses this already."""
        return r["kind"] == "unique" and r["thing"].lower() in self.worn or r["kind"] == "passive" and bool(self.same(r) & self.taken) or r["kind"] == "gem" and r["thing"].lower() in self.gems

    def packages(self) -> list[Package]:
        """One for each thing that brings a switched-off state about here, and one for what the build has already."""
        rows, out = defaultdict(list), []
        for r in things("enabler"):
            rows[r["condition_id"]].append(r)
        slots = defaultdict(list)
        for name, slot, kind in skill_test.uniques(self.at):
            slots[name].append((slot, kind))
        pob = self.pob(None)
        for state_id, found in rows.items():
            state = self.states[state_id]
            if self.only and self.only not in (state_id, state["name"].lower()):
                continue
            if state["setting"] not in self.off and (state["setting"] or any(self.has(r) for r in found)):
                if any(self.has(r) for r in found):
                    self.skipped["already counted on this build"].append(called(state) + (f" ({next(r['thing'] for r in found if self.has(r))})" if not state["setting"] else ""))
                continue
            if not state["setting"]:      # Path of Building sees such a state only by the skill that makes it
                found = [r for r in found if r["kind"] == "gem" and self.castable(r)]
            stops = [r["thing"] for r in found if r["does"] == "prevents" and self.has(r)]
            if stops:
                self.by_hits.pop(state_id, None)
            by_thing = defaultdict(list)
            for r in found:
                if r["does"] != "prevents":
                    by_thing[r["kind"], r["thing"]].append(r)
            mine = [r for r in found if r["does"] in ("makes", "eases") and self.has(r)]
            settled = 0.0
            if mine:
                out.append(Package(state, mine, near=self.near))
                settled = out[-1].shares[self.scene][0] if out[-1].shares[self.scene][1] else 0.0
            if state_id in self.by_hits and self.by_hits[state_id][0] > settled:
                p = Package(state, [], near=self.near)
                settled, p.own = self.by_hits[state_id]
                p.name = f"the hits of {p.own}"
                p.shares = {s: (settled, {"basis": "worked out", "needs": f"{p.own}'s own hits do it, on the juiced boss", "why": "", "near": 0}) for s in SCENES}
                out.append(p)
            for (kind, thing), its in by_thing.items():
                if any(self.has(r) for r in its):
                    continue
                if not any(r["does"] != "turns" for r in its) and not mine:
                    self.skipped["turns a state round that nothing here brings about"].append(f"{thing} ({called(state)})")
                elif stops:
                    self.skipped[f"{', '.join(stops)} prevents it"].append(f"{thing} ({called(state)})")
                elif settled and all(r["does"] == "makes" for r in its) and ((known := share(state_id, [r["id"] for r in its], self.scene, self.near))[1] and known[0] <= settled or settled > NEARLY):
                    self.skipped["the build has the state already"].append(f"{thing} ({called(state)})")
                elif kind == "passive":
                    way = min((self.ways[i] for r in its for i in self.same(r) if i in self.ways), key=len, default=None)
                    if way:
                        out.append(Package(state, its, take=way, near=self.near))
                    else:
                        self.skipped[f"another ascendancy, or more than {FAR} passives away"].append(f"{thing} ({called(state)})")
                elif kind == "unique":
                    tried = False
                    for slot, cls in slots.get(thing, ()):
                        try:
                            items = self.wear(pob, thing, slot, cls, [r["line"] for r in its])
                        except PobError:
                            continue
                        if items:
                            tried = True
                            out.append(Package(state, its, items=items, slot=self.held(slot), near=self.near))
                    if not tried:
                        self.skipped["can't be worn here, or no longer drops"].append(f"{thing} ({called(state)})")
                elif kind == "gem" and (ways := self.socket(thing)):
                    out.append(Package(state, its, gems=ways[0][0], where=ways[0][1], near=self.near))
                elif kind == "gem" and self.castable(its[0]):
                    out.append(Package(state, its, skill=thing, near=self.near))
                elif kind == "gem":
                    self.skipped["a skill or support that nothing here can use, or one that is no quick cast: see `list`"].append(f"{thing} ({called(state)})")
                elif ways := self.on_a_rare(pob, its[0]):
                    for slot, raw, where, kept in ways:
                        out.append(Package(state, its, items=[{"slot": slot, "raw": raw}], slot=slot, where=where, kept=kept, near=self.near))
                else:
                    self.skipped["a modifier, base or rune that nothing worn here can have, or a corruption, which is a gamble"].append(f"{thing} ({called(state)})")
        return out

    # measuring
    def first_look(self, p: Package) -> None:
        """The enabler on its own, with the state on for its share of the time."""
        back = self.plain.given_back(set(p.take)) or []
        p.back = back
        self.settle(p)
        p.on, p.off = self.both(p, p.change(back=back))
        p.alone = upgrades.worth(p.at(self.scene), self.was)
        if p.on["dps"] <= 0:
            p.why = "the build can't use its skill with it"

    def gives(self, state: str, skill: str = "") -> list[tuple[float, int]]:
        """(what it adds, passive) for each notable and each payoff in reach with this state on. Only what waits for the state is measured again: the others give what they gave."""
        waits = self.waits(state)
        pob = self.pob(self.states[state]["setting"], skill=skill)
        base = pob.eval()
        return [*((x, i) for x, i in self.notables if i not in waits), *((upgrades.worth(pob.eval(add=list(self.ways[i])), base), i) for i in sorted(waits & self.ways.keys()))]

    def likely(self, gives: list[tuple[float, int]], got: set[int]) -> list[int]:
        """The passives a step tries: those that add most, and those that add most a point."""
        left = [(x, i) for x, i in gives if x > 1e-4 and i not in got]
        by_point = sorted(left, key=lambda r: -r[0] / len(self.ways[r[1]]))
        return list(dict.fromkeys(i for pair in zip(sorted(left, reverse=True)[:NEAR], by_point[:NEAR]) for _, i in pair))

    def payoffs(self, state: str, kind: str) -> list[dict]:
        return [r for r in self.paid if r["condition_id"] == state and r["kind"] == kind]

    def unread(self, state: str) -> list[str]:
        """What waits for this state with a damage line Path of Building can't read, for a skill with these tags: the gain leaves it out."""
        near = {r["node"] for r in self.payoffs(state, "passive") if self.same(r) & self.ways.keys()}
        return list(dict.fromkeys(f"{r['thing']} ({r['line']})" for r in self.paid if r["condition_id"] == state and not r["pob"] and r["kind"] in ("unique", "passive") and not self.has(r)
                                  and (r["kind"] == "unique" and r["obtainable"] or r["node"] in near) and gem_fit.helps(r["line"]) and gem_fit.fits_line(r["line"], frozenset(self.tags)) is not None))

    def waits(self, state: str) -> set[int]:
        """The passives that count for more once this state holds."""
        return {i for r in self.payoffs(state, "passive") for i in self.same(r)}

    def grow(self, p: Package, gives: list[tuple[float, int]], leaves) -> None:
        """Up to `steps` passives with what leads to them, one on top of the other, for as many of those that do least."""
        for _ in range(self.steps):
            got = {i for _, path in p.steps for i in path} | set(p.take)
            tries = []
            for i in self.likely(gives, got):
                way = tuple(j for j in self.ways[i] if j not in got)
                back = leaves.given_back(got | set(way))
                if back is not None:
                    x, dps = self.worth(p, p.change(take=way, back=back))
                    if dps > p.dps:      # effective life bought with damage would make the two sides differ in what they are
                        tries.append((x, dps, i, way, back))
            best = max(tries, default=None)
            if not best or best[0] <= p.first + 0.002:
                break
            p.first, p.dps, i, way, p.back = best
            p.steps.append((self.name(i), way))
            p.pays |= {self.name(i)} if p.state["id"] and self.waits(p.state["id"]) & set(way) else set()

    def dress(self, p: Package) -> None:
        """The supports and uniques that wait for the state and add something beside it, one in each place."""
        for r in self.payoffs(p.state["id"], "gem"):
            for gems, where in self.socket(r["thing"]):
                if where not in {w for _, w in p.beside} | {p.where} and not {g["group"] for g in gems} & {g["group"] for g in p.gems} and (x := self.worth(p, p.change(back=p.back, gems=gems)))[0] > p.first + 0.01:
                    p.first, p.dps = x
                    p.gems += gems
                    p.beside.append((r["thing"], where))
        for r in self.payoffs(p.state["id"], "unique"):
            if self.has(r) or r["thing"] == p.name:
                continue
            for name, slot, cls in skill_test.uniques(self.at):
                if name != r["thing"] or name in {n for n, _ in p.beside} or self.held(slot) in {i["slot"] for i in p.items}:
                    continue
                try:
                    items = self.wear(self.pob(None), name, slot, cls)
                except PobError:
                    continue
                if items and {i["slot"] for i in items}.isdisjoint(i["slot"] for i in p.items) and (x := self.worth(p, p.change(back=p.back, items=items)))[0] > p.first + 0.01:
                    p.first, p.dps = x
                    p.items += items
                    p.beside.append((name, self.held(slot)))

    def run(self) -> list[Package]:
        """Every package, the best first; `why` says what an enabler lacks that wasn't followed to its payoffs."""
        self.paid = things("payoff")
        found = self.packages()
        self.say(f"{len(found)} enablers to try on {self.loadout}")
        by_state = defaultdict(list)
        for p in found:
            by_state[p.state["id"]].append(p)
        gives: dict[str, list] = {}
        ends = [i for i, way in self.ways.items() if self.nodes[i].get("isNotable") and len(way) <= REACH]
        self.notables = list(zip([upgrades.worth(m, self.was) for m in self.pool.map(lambda i: self.pob(None).eval(add=list(self.ways[i])), ends)], ends))

        def look(state: str) -> None:
            for p in by_state[state]:
                self.first_look(p)
            left = [p for p in by_state[state] if p.on["dps"] > (1 - LOSES) * self.was["dps"]]
            gives[state] = self.gives(state, "" if self.states[state]["setting"] else left[0].skill) if left else []
            for p in by_state[state]:      # what the best payoffs would add if they simply added up
                p.could = p.alone + sum(sorted((x for x, i in gives[state]), reverse=True)[:self.steps]) * p.shares[self.scene][0]

        def plain() -> Package:
            p = Package({"id": "", "setting": None, "name": "", "who": "player"}, [])
            p.shares = {s: (1.0, None) for s in SCENES}
            p.first, p.dps, p.on, p.off = 0.0, self.was["dps"], self.was, None
            pob = self.pob(None)
            self.both, real = (lambda q, change: (pob.swap(**change), None) if q is p else real(q, change)), self.both
            self.grow(p, self.notables, self.plain)
            p.on = pob.swap(**p.change(back=p.back)) if p.steps else self.was
            return p

        def deep(state: str) -> None:
            leaves = upgrades.Leaves(self.plain.graph, self.plain.start, self.plain.taken, [i for i in self.plain.order if i not in self.waits(state)])
            for p in chosen[state]:
                p.back = leaves.given_back(set(p.take)) or []
                p.first, p.dps = self.worth(p, p.change(back=p.back))
                self.grow(p, gives[state], leaves)
                self.dress(p)
                p.on = self.swap(self.on(p), p.change(back=p.back))
                p.off = self.lapsed(p, p.change(back=p.back))

        rest = self.pool.submit(plain)      # a task never waits for another one, so the four can't block each other
        list(self.pool.map(look, by_state))
        self.without = rest.result()
        left = sorted((p for p in found if p.on["dps"] > (1 - LOSES) * self.was["dps"]), key=lambda p: -p.could)
        seen, chosen, first = set(), defaultdict(list), {}
        for p in left:      # the best of each state whose share is settled is followed in any case: what it is worth shows only with its payoffs
            if p.shares[self.scene][1] and p.shares[self.scene][0] and (len(first) < self.most or p.state["id"] in first):
                first.setdefault(p.state["id"], p)
        for p in [*first.values(), *left]:
            key = p.state["id"], p.name
            if key not in seen and (p in first.values() or len(seen) < len(first) + self.deep):      # one ring slot is enough for a ring
                seen.add(key)
                chosen[p.state["id"]].append(p)
        self.say(f"the best {len(seen)} with their payoffs")
        list(self.pool.map(deep, chosen))
        done = {id(p) for ps in chosen.values() for p in ps}
        for p in found:
            for scene in SCENES:
                m = p.at(scene)
                p.gain[scene] = m["dps"] / (self.without.on if id(p) in done else self.was)["dps"] - 1
            p.life = p.at(self.scene)["ehp"] / self.without.on["ehp"] - 1
            p.breaks = upgrades.broken(p.on, self.was, self.need)
            mends = any("resistance" in x for x in p.breaks)
            p.deep = id(p) in done
            p.adds = p.at(self.scene)["dps"] / max(self.lapsed(p, p.change(back=p.back))["dps"], 1) - 1 if p.deep and p.on["dps"] > 0 else 0.0
            p.score = upgrades.worth(p.at(self.scene), self.without.on)
            p.hope = p.score - 0.35 * MENDED * mends * math.log(max(1 + p.life, 0.01)) if p.score > -1e8 else p.score
            p.why = p.why or ("" if p.deep else "its best payoffs would add too little" if p.on["dps"] > (1 - LOSES) * self.was["dps"] else "costs too much by itself")
        return sorted(found, key=lambda p: (-p.deep, -(p.adds > 0.002), -p.score))

    def worth_trying(self, found: list[Package]) -> list[Package]:
        """Those a search should make gear and tree around: the state holds most of the fight, it adds damage, and what the enabler costs is no more than new gear can mend.
        The most promising first, and one at most whose share nobody settled."""
        best = sorted((p for p in found if p.deep and p.adds > FELT and p.shares[self.scene][0] >= MOSTLY and p.gain[self.scene] > FELT and p.hope > -MENDS and p.on["spirit_unreserved"] >= -SPIRIT), key=lambda p: -p.hope)
        # a search is minutes: of the skills that do the same, such as two curses, only the best gets one
        best = [p for i, p in enumerate(best) if not (p.skill and any(q.skill and q.state is p.state for q in best[:i]))]
        guessed = [p for p in best if p.unproven == "a guess"]
        return [p for p in best if p not in guessed[1:]]

    def put_on(self, plan: dict, p: Package) -> dict:
        """This plan of one loadout with the package in it: enabler, payoffs, the passives given back for them, and the state ticked where Path of Building doesn't see it itself."""
        x = json.loads(json.dumps(plan["loadouts"][0]))
        upgrades.put_in(x, [upgrades.Step("unique", "", p.name, {i["slot"]: i["raw"] for i in p.items}), upgrades.Step("support", "", p.name, gems={(g["group"], g["index"]): g["name"] for g in p.gems})], self.groups)
        change = p.change(back=p.back)
        gone = set(change.get("remove", ()))
        x["passives"] = [i for i in x["passives"] if i not in gone] + [i for i in change.get("add", ()) if i not in x["passives"]]
        x["attributes"] = {k: [i for i in v if i not in gone] if isinstance(v, list) else v for k, v in x["attributes"].items()}
        if p.skill:
            x = with_skill({"loadouts": [x]}, p.skill)["loadouts"][0]
        if p.state["setting"] and abs(self.swap(self.pob(None), change)["dps"] / p.on["dps"] - 1) > 0.001:
            x["config"] = {**x["config"], p.state["setting"]: True}
        return {**plan, "loadouts": [x]}

    def close(self) -> None:
        self.pool.shutdown()
        for p in self.open:
            p.close()
        self.folder.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def socket_skill(file: Path, loadout: str, skill: str) -> None:
    """Puts a group with this skill behind all others, so that every other group keeps its number."""
    tree = build_xml.parse(file)
    sets = tree.getroot().findall("Skills/SkillSet")
    mine = next((x for x in sets if x.get("title") == loadout), sets[0] if len(sets) == 1 else None)
    if mine is None:
        raise PobError(f"no skills in this file are called '{loadout}'")
    ET.SubElement(ET.SubElement(mine, "Skill", enabled="true", includeInFullDPS="false", label="", mainActiveSkill="1", mainActiveSkillCalcs="1", set1="true", set2="true"), "Gem",
                  nameSpec=skill, level="20", quality="20", enabled="true", enableGlobal1="true", enableGlobal2="true", count="1")
    build_xml.write(tree, file)


def with_skill(plan: dict, skill: str) -> dict:
    x = plan["loadouts"][0]
    return {**plan, "loadouts": [{**x, "skills": [*x["skills"], {"gems": [skill], "level": 20, "quality": 20, "full_dps": False}]}]}


@lru_cache(None)
def fits(skill: str) -> set[str]:
    try:
        return set(support_check.fits(skill))
    except SystemExit:      # an item's own skill is no gem
        return set()


@lru_cache(None)
def gem_text(name: str) -> str:
    return "\n".join(t for t, in db.game().execute("select l.text from gem_line l join gem g on g.id = l.gem_id where g.name = ?", (name,)))


@lru_cache(None)
def places() -> dict[int, set[int]]:
    """Each place of a passive on the main tree -> all its places."""
    by = defaultdict(set)
    for passive, node in db.game().execute("select passive_id, node from passive_node"):
        by[passive].add(node)
    return {n: found for found in by.values() for n in found}


# --- telling ----------------------------------------------------------------------
def percent(x: float) -> str:
    return f"{x:+.0%}"


def price(book: prices.Book, name: str) -> str:
    paid = obtainable.dearest(book, name)
    return "price unknown" if not paid else "owned" if paid[1].startswith("owned") else f"{paid[0]:.3g} div ({paid[1]})"


def said(p: Package) -> str:
    """A modifier by its text, since its name says nothing, and a skill as one more button."""
    if p.skill:
        return f"{p.name} cast beside the main skill, {p.time:.0%} of your time"
    return " / ".join(dict.fromkeys(mana_fix.middle(r["line"]) for r in p.rows)) if p.rows and p.rows[0]["kind"] == "modifier" else p.name


def told(p: Package, book: prices.Book) -> list[str]:
    what = f"skill {p.name}, cast beside the main one" if p.skill else f"{said(p)} in {p.slot}, {p.where}" if p.kept else f"{p.name} in {p.slot}, {price(book, p.name)}" if p.slot else f"passive {p.name}, {len(p.take)} point{'s' * (len(p.take) > 1)}" if p.take else f"support {p.name} {p.where}" if p.where else f"nothing to buy, {p.name} do it" if p.own else f"nothing to buy: {', '.join(sorted({r['thing'] for r in p.rows}))} on this build does it"
    out = [f"{called(p.state).capitalize()}: {what}"]
    out.append("   damage " + ", ".join(f"{percent(p.gain[s])} {'on a boss' if s == 'boss' else 'in packs'}" for s in SCENES) + f"; effective life {percent(p.life)}")
    holds = [f"{p.shares[s][0]:.0%} {'on a boss' if s == 'boss' else 'in packs'} ({row['basis'] + ': ' + row['needs'] if (row := p.shares[s][1]) else 'a guess, nobody settled it'})" for s in SCENES]
    out.append("   holds " + ", ".join(holds))
    pays = [f"{name} ({len(way)} point{'s' * (len(way) > 1)})" for name, way in p.steps if name in p.pays] + [f"{name} ({slot}, {price(book, name)})" if slot in p.slots else f"{name} {slot}" for name, slot in p.beside]
    if pays:
        out.append("   payoffs: " + ", ".join(pays))
    if also := [name for name, _ in p.steps if name not in p.pays]:
        out.append("   beside it, though it needs no state: " + ", ".join(also))
    if p.breaks:
        out.append("   other gear must give back: " + ", ".join(p.breaks))
    return out


def as_json(p: Package) -> dict:
    return {"state": p.state["id"], "setting": p.state["setting"], "enablers": [r["id"] for r in p.rows], "name": said(p), "slot": p.slot, "skill": p.skill, "time": p.time, "take": list(p.take), "back": p.back,
            "payoffs": [{"name": n, "take": list(w), "waits": n in p.pays} for n, w in p.steps] + [{"name": n, "slot": s} for n, s in p.beside], "gain": p.gain, "life": p.life,
            "share": {s: p.shares[s][0] for s in SCENES}, "guess": [s for s in SCENES if not p.shares[s][1]], "breaks": p.breaks, "why": p.why}


def save(build: str, loadout: str, scene: str, p: Package, was: dict, now: dict, kept: bool, why: str) -> None:
    """One package a search made gear and tree around, against the same build without it."""
    parts = [{"does": "enabler", "kind": r["kind"], "name": said(p) if r["kind"] == "modifier" else r["thing"], "place": p.slot or p.where, "node": r["node"]} for r in {r["thing"]: r for r in p.rows}.values()]
    parts += [{"does": "payoff", "kind": "passive", "name": n, "place": "", "node": way[-1]} for n, way in p.steps if n in p.pays]
    parts += [{"does": "payoff", "kind": "unique" if place in p.slots else "gem", "name": n, "place": place, "node": None} for n, place in p.beside]
    records.save("package-tries", {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "build": fight_rows.key(build), "loadout": loadout, "state": p.state["id"], "scene": scene,
                                   "share": p.shares[scene][0], "dps_without": was["dps"], "dps_with": now["dps"], "life_without": was["ehp"], "life_with": now["ehp"], "kept": kept, "why": why,
                                   "game_version": db.version("uniques"), "parts": parts})


def save_look(build: Path, r: Rank, found: list[Package]) -> None:
    """That this build's enablers were looked at, and the best of them: the final check asks for it (review_checks.enablers)."""
    best = next((p for p in found if p.deep and p.adds > FELT and p.gain["boss"] > 0), None)
    records.save("package-looks", {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "build": fight_rows.key(build), "loadout": r.loadout, "skill": r.main, "looked": len(found),
                                   "state": best and best.state["id"], "best": best and (said(best) or "what the build has"), "gain": best and best.gain["boss"], "share": best and best.shares["boss"][0],
                                   "unproven": best and best.unproven or "", "game_version": db.version("uniques")})


GLANCE = 4          # packages a glance follows to their payoffs, and the states it follows beside them


def best_of(build: Path, loadout: str | None) -> tuple[Rank, Package | None, list[Package]]:
    """The enabler that does most for a build in the gear it wears, as a glance sees it: fewer payoffs than `rank`, so that every skill of a comparison gets one."""
    with Rank(build, loadout, steps=1, deep=GLANCE, most=GLANCE) as r:
        found = r.run()
    good = [p for p in found if p.deep and p.adds > FELT and p.gain["boss"] > FELT and p.life > -LOSES]
    return r, max(good, key=lambda p: p.score, default=None), found


def glance(build: Path, loadout: str, save: bool = False) -> str:
    """One line on the best enabler, for a tool that compares skills or ideas."""
    r, best, found = best_of(build, loadout)
    if save:
        save_look(build, r, found)
    if not best:
        return f"Enablers: none of {len(found)} adds damage here with what it switches on"
    return f"Enablers: {glanced(best)}, the best of {len(found)}. All of them: python tools/packages.py rank \"{build}\" --loadout \"{loadout}\""


def cmd_glance(build: Path, loadout: str | None) -> None:
    _, best, found = best_of(build, loadout)
    print(json.dumps({"said": glanced(best) if best else f"none of {len(found)} adds damage here", "gain": best.gain["boss"] if best else 0}, ensure_ascii=False))


def glanced(p: Package) -> str:
    return f"{said(p)} ({called(p.state)}) {percent(p.gain['boss'])} damage, {percent(p.life)} effective life, its state at {p.shares['boss'][0]:.0%} of a boss fight" + (f", UNPROVEN ({p.unproven})" if p.unproven else "")


def cmd_tried(words: str) -> None:
    rows = [r for r in sorted(records.rows("package-tries"), key=lambda r: r["at"], reverse=True) if words.lower() in r["build"].lower()]
    for r in rows[:30]:
        names = {side: ", ".join(p["name"] for p in r["parts"] if p["does"] == side) for side in ("enabler", "payoff")}
        print(f"{r['at'][:10]} {r['build']}, {r['loadout']}: {names['enabler']}" + (f" with {names['payoff']}" if names["payoff"] else "") + f" ({r['state']}). {'KEPT' if r['kept'] else 'lost'}: "
              f"damage {percent(r['dps_with'] / r['dps_without'] - 1)}, effective life {percent(r['life_with'] / r['life_without'] - 1)}. {r['why']}")
    print(f"{len(rows)} tried" + (f" on builds called {words!r}" if words else "") + ". A search tries the best one by itself: python tools/quick_build.py search")


def cmd_list(words: str) -> None:
    all_ = states()
    if not words:
        count, pays = defaultdict(list), defaultdict(int)
        for r in things("enabler"):
            if r["does"] != "prevents":
                count[r["condition_id"]].append(r["thing"])
        for r in things("payoff"):
            pays[r["condition_id"]] += 1
        for i in sorted(count, key=lambda i: -pays[i]):
            names = list(dict.fromkeys(count[i]))
            print(f"{i}: switches on {pays[i]} lines. Brought about by {', '.join(names[:6])}" + (f" and {len(names) - 6} more" if len(names) > 6 else ""))
        print(f"{len(count)} states something brings about, of {len(all_)}. One of them: python tools/packages.py list <state>")
        return
    hits = [s for s in all_.values() if words.lower() in (s["id"], s["name"].lower())] or [s for s in all_.values() if words.lower() in s["id"].replace("-", " ")]
    if not hits:
        sys.exit(f"no state is called {words!r}: python tools/packages.py list")
    book = prices.Book()
    for s in hits:
        print(f"{called(s).capitalize()} ({s['id']}, setting {s['setting'] or 'none in Path of Building'})\n  {' / '.join((s['rule'] or 'no rule in the glossary').split(chr(10)))}")
        for scene in SCENES:
            part, row = share(s["id"], [], scene)
            print(f"  {scene}, with nothing for it: " + (f"{part:.0%}, {row['why']}" if row else "unknown"))
        for side, title in (("enabler", "Brought about by"), ("payoff", "Switches on")):
            print(f"  {title}:")
            for r in things(side, "where c.condition_id = ?", (s["id"],)):
                note = [r["kind"], *([r["does"]] if side == "enabler" else []), *([r["ascendancy"]] if r["ascendancy"] else []), *([price(book, r["thing"])] if r["kind"] == "unique" else []), *([] if r["pob"] else ["by its words"])]
                print(f"    {r['thing']} ({', '.join(note)}): {r['line']}")
                for scene in SCENES if side == "enabler" else ():
                    if row := uptimes().get((s["id"], r["id"], scene)):
                        print(f"      {scene} {row['share']:.0%}: {row['needs']}. {row['why']}")
    print("What pays on a build: python tools/packages.py rank <build.xml> --loadout \"...\"")


def cmd_rank(a: argparse.Namespace) -> None:
    import toolkit
    toolkit.turn("packages.py rank")
    begun = time.monotonic()
    with Rank(a.build, a.loadout, a.scene, a.steps, a.deep, a.state, say=lambda line: print(f"[{time.monotonic() - begun:3.0f} s] {line}", file=sys.stderr)) as r:
        found = r.run()
    if not a.state:
        save_look(a.build, r, found)
    if a.json:
        print(json.dumps([as_json(p) for p in found], ensure_ascii=False, indent=1))
        return
    book, seen = prices.Book(), set()
    print(f"{r.loadout}: {r.was['dps']:,.0f} damage a second as it is, {r.without.on['dps']:,.0f} after the same number of tree changes without an enabler"
          + (f" ({', '.join(n for n, _ in r.without.steps)})" if r.without.steps else "") + ". Gains are over that.\n")
    pays = [p for p in found if p.deep and p.adds > 0.002]
    for p in pays[:a.show]:
        if (p.state["id"], p.name) not in seen:
            seen.add((p.state["id"], p.name))
            print("\n".join(told(p, book)))
            if left := r.unread(p.state["id"]):
                print(f"   not in the gain, since Path of Building can't read it: {'; '.join(left[:3])}{f' and {len(left) - 3} more' if len(left) > 3 else ''}")
    rest = [p for p in [*pays[a.show:], *(p for p in found if p not in pays)] if (p.state["id"], p.name) not in seen]
    if more := [p for p in pays[a.show:] if (p.state["id"], p.name) not in seen]:
        print("\nThe state counts here too, and what the enabler costs is more: " + "; ".join(f"{p.name or 'what the build has'} ({called(p.state)}) {percent(p.gain[a.scene])} damage, {percent(p.life)} life" for p in more))
    if lost := sorted((p for p in rest if p.on["dps"] > 0 and p not in pays), key=lambda p: -p.gain[a.scene]):
        said = list(dict.fromkeys(f"{p.name or 'what the build has'} ({called(p.state)}) {percent(p.gain[a.scene])}" for p in lost))
        print("The state adds nothing here, or too little to follow (what the enabler does by itself): " + "; ".join(said if a.all else said[:8]) + (f" and {len(said) - 8} more (--all)" if len(said) > 8 and not a.all else ""))
    if dead := [p.name for p in rest if p.on["dps"] <= 0]:
        r.skipped["the build can't use its skill with it"] += dead
    for why, names in r.skipped.items():
        names = list(dict.fromkeys(names))
        print(f"Not tried, {why}: {', '.join(names if a.all else names[:5])}" + (f" and {len(names) - 5} more (--all)" if len(names) > 5 and not a.all else ""))
    print(f"{len(found)} enablers measured in {time.monotonic() - begun:.0f} s. The gain is of a first look on this gear: quick_build.py search makes gear and tree around the best before anyone relies on it")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list", help="the states, or one with all that brings it about and waits for it")
    p.add_argument("state", nargs="*")
    p = sub.add_parser("tried", help="what the searches tried, and why each lost")
    p.add_argument("build", nargs="?", default="")
    p = sub.add_parser("glance", help="the best one alone, in half a minute, as JSON for a tool that compares skills (skill_test.py)")
    p.add_argument("build", type=Path)
    p.add_argument("--loadout")
    p = sub.add_parser("rank", help="which enablers pay on a build")
    p.add_argument("build", type=Path)
    p.add_argument("--loadout")
    p.add_argument("--scene", choices=SCENES, default="boss", help="what to rank by")
    p.add_argument("--state", default="", help="only this one")
    p.add_argument("--steps", type=int, default=STEPS, help="changes of the tree that come with an enabler")
    p.add_argument("--deep", type=int, default=DEEP, help="packages measured with their payoffs")
    p.add_argument("--show", type=int, default=10)
    p.add_argument("--all", action="store_true", help="name everything that wasn't tried")
    p.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.cmd != "tried" and (gone := missing()):
        sys.exit(gone)
    try:
        {"list": lambda: cmd_list(" ".join(a.state)), "tried": lambda: cmd_tried(a.build), "rank": lambda: cmd_rank(a), "glance": lambda: cmd_glance(a.build, a.loadout)}[a.cmd]()
    except (PobError, make_build.BadPlan) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
