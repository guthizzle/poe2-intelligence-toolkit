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
other gear has to give it. It measures the uniques and passives; what gems, modifiers and runes do to a state stands in `list`.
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
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_check  # noqa: E402
import db  # noqa: E402
import fight_rows  # noqa: E402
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
from pob_headless import Pob, PobError  # noqa: E402

THING = {"unique_id": "unique", "node": "passive", "gem_id": "gem", "modifier_id": "modifier", "item": "rune or other"}
SCENES = ("boss", "pack")
UNKNOWN = 0.5       # the share of the time a state counts for when nobody settled it: our choice, and always said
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
SPIRIT = 50         # how much missing Spirit other gear is thought to give back; an amulet rolls about as much
LOSES = 0.6         # an enabler that costs more than this share of the damage by itself, state on, isn't looked at further


# --- the tables -------------------------------------------------------------------
def things(side: str, where: str = "", args: tuple = ()) -> list[dict]:
    """Rows of condition_enabler or condition_payoff, each with the kind of thing it is and its name."""
    con = db.game()
    rows = con.execute(f"""select c.*, coalesce(u.name, t.name, g.name, c.modifier_id, c.item, c.modifier_id) as thing, u.slot, t.ascendancy, u.obtainable
        from condition_{side} c left join unique_item u on u.id = c.unique_id left join tree_node t on t.node = c.node left join gem g on g.id = c.gem_id
        {where} order by c.condition_id, c.id""", args)
    names = [d[0] for d in rows.description]
    out = [dict(zip(names, r)) for r in rows]
    return [{**r, "kind": next(k for c, k in THING.items() if r[c] is not None)} for r in out]


def states() -> dict[str, dict]:
    con = db.game()
    rows = con.execute("select c.id, c.name, c.who, c.setting, c.label, coalesce(k.text, c.rule) as rule from condition c left join keyword k on k.id = c.keyword_id")
    names = [d[0] for d in rows.description]
    return {r[0]: dict(zip(names, r)) for r in rows}


def missing() -> str:
    """Why nothing can be said here, when this copy has no table of states yet."""
    return "" if db.game().execute("select 1 from condition limit 1").fetchone() else "this copy has no table of states yet: python tools/get.py conditions (on Windows it comes with your saved tables)"


def called(s: dict) -> str:
    return s["name"] if s["who"] == "player" else f"enemy {s['name'].lower()}"


@lru_cache(None)
def uptimes() -> dict[tuple[str, str | None, str], dict]:
    con = db.game()
    rows = con.execute("select condition_id, enabler_id, scene, share, near, needs, basis, why from condition_uptime")
    names = [d[0] for d in rows.description]
    return {r[:3]: dict(zip(names, r)) for r in map(tuple, rows)}


def share(state: str, enablers: list[str], scene: str, far: bool = False) -> tuple[float, dict | None]:
    """(how much of the time the state holds with these enablers, the row that says so). Without a row it is UNKNOWN. far: the main skill hits from afar."""
    known = uptimes()
    rows = [r for e in enablers if (r := known.get((state, e, scene)))]
    best = max(rows, key=lambda r: r["share"], default=None if enablers else known.get((state, None, scene)))
    if best and far and best["near"]:
        near = fight_rows.setting("ranged_near")
        best = {**best, "share": best["share"] * near, "needs": f"{best['needs']}; counted at {near:.0%} of that, as the main skill isn't melee"}
    return (best["share"], best) if best else (UNKNOWN, None)


# --- what there is to try ---------------------------------------------------------
class Package:
    """A state with what brings it about on this build: a unique, a passive, a support, or nothing more than what the build has."""

    def __init__(self, state: dict, rows: list[dict], items: list[dict] = (), take: tuple = (), slot: str = "", gems: list[dict] = (), where: str = "", far: bool = False):
        self.state, self.rows, self.items, self.take, self.slot, self.gems, self.where = state, rows, list(items), tuple(take), slot, list(gems), where
        self.name = rows[0]["thing"] if rows else ""
        self.shares = {scene: share(state["id"], [r["id"] for r in rows], scene, far) for scene in SCENES}
        self.steps: list[tuple[str, tuple]] = []        # (payoff's name, the passives taken for it)
        self.beside: list[tuple[str, str]] = []         # (payoff unique or support, where it goes)
        self.pays: set[str] = set()                     # which of the steps wait for the state; the others are as good without it
        self.back: list[int] = []
        self.on = self.off = None                       # PoB's numbers with the state on and off
        self.gain: dict[str, float] = {}
        self.why = ""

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
        return [*(f"item: {s}" for s in sorted(self.slots)), *(f"passive: {n}" for n in dict.fromkeys(names)), *(f"support: {g['name']}" for g in self.gems)]

    def at(self, scene: str, on: dict | None = None, off: dict | None = None) -> dict:
        """The numbers over a whole fight in this scene."""
        on, off, part = on or self.on, off or self.off, self.shares[scene][0]
        return on if part >= 1 or not off else {**on, **{k: part * on[k] + (1 - part) * off[k] for k in ("dps", "ehp", "move")}}


def without(raw: str, lines: list[str]) -> str:
    """The unique's text without these lines: Path of Building ticks some states by itself for whoever wears the item, and a fight has moments without."""
    want = {plain(x) for x in lines}
    return "\n".join(x for x in raw.split("\n") if plain(x) not in want)


def plain(x: str) -> str:
    return re.sub(r"\W+", " ", re.sub(r"\{[^}]*\}", "", x)).strip().lower()


def lapsed(plan: dict, p: Package) -> dict:
    """The plan in the moments when the state doesn't hold."""
    x, lines = plan["loadouts"][0], [r["line"] for r in p.rows if r["does"] in ("makes", "eases")]
    return {**plan, "loadouts": [{**x, "items": {s: without(raw, lines) if s == p.slot else raw for s, raw in x["items"].items()}, "config": {k: v for k, v in x["config"].items() if k != p.state["setting"]}}]}


def best_roll(raw: str, lines: list[str]) -> str:
    """The unique's text with the enabling lines at the end of their range: a roll that doesn't do it isn't the one to buy."""
    want = {plain(x) for x in lines}
    return "\n".join(re.sub(r"\{range:[\d.,]+\}", "{range:1}", x) if plain(x) in want else x for x in raw.split("\n"))


class Rank:
    def __init__(self, build: Path, loadout: str | None, scene: str = "boss", steps: int = STEPS, deep: int = DEEP, only: str = "", say=lambda line: None):
        self.build, self.scene, self.steps, self.deep, self.say, self.only = Path(build), scene, steps, deep, say, only.lower()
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
        self.hands = {"Weapon 1": "", "Weapon 2": "", **{i["slot"]: i["type"] for i in self.view["items"]}}
        self.worn = {re.sub(r"\^x?\w{6}|\^\d", "", i["lines"][0]).strip().lower() for i in self.view["items"] if i["lines"]}
        self.far = "Melee" not in build_check.tags(self.main)
        self.texts = first.describe()["items"]
        groups = [g for g in first.describe()["groups"] if g["enabled"] and g["gems"]]
        self.groups = {g["index"]: [m["name"] for m in g["gems"]] for g in groups}
        self.gems = {g["name"].lower() for group in groups for g in group["gems"] if g["enabled"]}
        self.sockets = self.places(groups)
        self.ways = self.reachable()
        self.states = states()
        self.skipped: dict[str, list[str]] = defaultdict(list)

    # PoB
    def pob(self, setting: str | None, loadout: str | None = None) -> Pob:
        """This thread's PoB with the build open and that state ticked, or as it is."""
        mine = self.local.__dict__.setdefault("pobs", {})
        key = "on" if setting else "off"
        if key not in mine:
            mine[key] = [Pob(), None]
            self.open.append(mine[key][0])
        pob, now = mine[key]
        if now != (setting or self.build):
            file = self.build
            if setting:
                file = Path(self.folder.name) / f"{setting}.xml"
                if not file.exists():
                    part = file.with_suffix(f".{threading.get_ident()}")
                    tree_search.turn_on(self.build, part, self.loadout, [setting])
                    os.replace(part, file)
            pob.load(file)
            self.local.loadout = loadout or getattr(self, "loadout", None) or pob.loadouts()[0]
            seen = pob.loadout(self.local.loadout)["context"]["main_skill"]
            self.main = getattr(self, "main", seen)
            if seen != self.main:      # the copy has no notes beside it that say which skill is played
                pob.show(self.main)
            mine[key][1] = setting or self.build
        return pob

    def both(self, p: Package, change: dict) -> tuple[dict, dict | None]:
        """PoB's numbers with the state on, and with it off when that is part of the fight."""
        return self.pob(p.state["setting"]).swap(**change), self.lapsed(p, change) if p.shares[self.scene][0] < 1 else None

    def lapsed(self, p: Package, change: dict) -> dict:
        """The numbers while the state doesn't hold."""
        lines = [r["line"] for r in p.rows if r["does"] in ("makes", "eases")]
        items = [{**i, "raw": without(i["raw"], lines)} if i in p.items[:1] else i for i in change.get("items", ())]
        return self.pob(None).swap(**{**change, **({"items": items} if items else {})})

    def worth(self, p: Package, change: dict) -> tuple[float, float]:
        """(damage, speed and effective life in one, the damage alone) over a fight, as gear_search.py weighs them."""
        m = p.at(self.scene, *self.both(p, change))
        return upgrades.worth(m, self.was), m["dps"]

    # what to try
    def wear(self, pob: Pob, name: str, slot: str, kind: str, lines=()) -> list[dict]:
        """The item changes that put this unique on, with the runes of what it takes the place of."""
        items = skill_test.put_on(pob, name, slot, kind, self.hands)
        if items:
            raw, runes = best_roll(items[0]["raw"], list(lines)), re.findall(r"^Rune: (.+)$", self.texts.get(slot, ""), re.M)
            if runes and kind not in ("Belts", "Amulets", "Rings", "Quivers"):
                raw = pob.socket_item(raw, runes)["raw"]
            items[0]["raw"] = raw
        return items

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
                lost = self.pool.map(lambda i: self.pob(None).swap(gems=[{"group": k, "index": i + 1, "remove": True} for k in same]), spots)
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
        for name, slot, kind in skill_test.uniques():
            slots[name].append((slot, kind))
        pob = self.pob(None)
        for state_id, found in rows.items():
            state = self.states[state_id]
            if self.only and self.only not in (state_id, state["name"].lower()):
                continue
            if state["setting"] not in self.off:
                if state["setting"] and any(self.has(r) for r in found):
                    self.skipped["already counted on this build"].append(called(state))
                continue
            stops = [r["thing"] for r in found if r["does"] == "prevents" and self.has(r)]
            by_thing = defaultdict(list)
            for r in found:
                if r["does"] != "prevents":
                    by_thing[r["kind"], r["thing"]].append(r)
            mine = [r for r in found if r["does"] in ("makes", "eases") and self.has(r)]
            settled = 0.0
            if mine:
                out.append(Package(state, mine, far=self.far))
                settled = out[-1].shares[self.scene][0] if out[-1].shares[self.scene][1] else 0.0
            for (kind, thing), its in by_thing.items():
                if any(self.has(r) for r in its):
                    continue
                if not any(r["does"] != "turns" for r in its) and not mine:
                    self.skipped["turns a state round that nothing here brings about"].append(f"{thing} ({called(state)})")
                elif stops:
                    self.skipped[f"{', '.join(stops)} prevents it"].append(f"{thing} ({called(state)})")
                elif settled and all(r["does"] == "makes" for r in its) and share(state_id, [r["id"] for r in its], self.scene, self.far)[0] <= settled:
                    self.skipped["the build has the state already"].append(f"{thing} ({called(state)})")
                elif kind == "passive":
                    way = min((self.ways[i] for r in its for i in self.same(r) if i in self.ways), key=len, default=None)
                    if way:
                        out.append(Package(state, its, take=way, far=self.far))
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
                            out.append(Package(state, its, items=items, slot=slot, far=self.far))
                    if not tried:
                        self.skipped["can't be worn here, or no longer drops"].append(f"{thing} ({called(state)})")
                elif kind == "gem" and (ways := self.socket(thing)):
                    out.append(Package(state, its, gems=ways[0][0], where=ways[0][1], far=self.far))
                else:
                    self.skipped["a skill, modifier or rune, or a support that no skill here can have: not measured, see `list`"].append(f"{thing} ({called(state)})")
        return out

    # measuring
    def first_look(self, p: Package) -> None:
        """The enabler on its own, with the state on for its share of the time."""
        back = self.plain.given_back(set(p.take)) or []
        p.back = back
        p.on, p.off = self.both(p, p.change(back=back))
        p.alone = upgrades.worth(p.at(self.scene), self.was)
        if p.on["dps"] <= 0:
            p.why = "the build can't use its skill with it"

    def gives(self, state: str) -> list[tuple[float, int]]:
        """(what it adds, passive) for each notable and each payoff in reach with this state on. Only what waits for the state is measured again: the others give what they gave."""
        waits = self.waits(state)
        pob = self.pob(self.states[state]["setting"])
        base = pob.eval()
        return [*((x, i) for x, i in self.notables if i not in waits), *((upgrades.worth(pob.eval(add=list(self.ways[i])), base), i) for i in sorted(waits & self.ways.keys()))]

    def likely(self, gives: list[tuple[float, int]], got: set[int]) -> list[int]:
        """The passives a step tries: those that add most, and those that add most a point."""
        left = [(x, i) for x, i in gives if x > 1e-4 and i not in got]
        by_point = sorted(left, key=lambda r: -r[0] / len(self.ways[r[1]]))
        return list(dict.fromkeys(i for pair in zip(sorted(left, reverse=True)[:NEAR], by_point[:NEAR]) for _, i in pair))

    def payoffs(self, state: str, kind: str) -> list[dict]:
        return [r for r in self.paid if r["condition_id"] == state and r["kind"] == kind]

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
            for name, slot, cls in skill_test.uniques():
                if name != r["thing"] or name in {n for n, _ in p.beside} or slot in {i["slot"] for i in p.items}:
                    continue
                try:
                    items = self.wear(self.pob(None), name, slot, cls)
                except PobError:
                    continue
                if items and {i["slot"] for i in items}.isdisjoint(i["slot"] for i in p.items) and (x := self.worth(p, p.change(back=p.back, items=items)))[0] > p.first + 0.01:
                    p.first, p.dps = x
                    p.items += items
                    p.beside.append((name, slot))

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
            gives[state] = self.gives(state) if left else []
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
            pob = self.pob(self.states[state]["setting"])
            leaves = upgrades.Leaves(self.plain.graph, self.plain.start, self.plain.taken, [i for i in self.plain.order if i not in self.waits(state)])
            for p in chosen[state]:
                p.back = leaves.given_back(set(p.take)) or []
                p.first, p.dps = self.worth(p, p.change(back=p.back))
                self.grow(p, gives[state], leaves)
                self.dress(p)
                p.on = pob.swap(**p.change(back=p.back))
                p.off = self.lapsed(p, p.change(back=p.back))

        rest = self.pool.submit(plain)      # a task never waits for another one, so the four can't block each other
        list(self.pool.map(look, by_state))
        self.without = rest.result()
        left = sorted((p for p in found if p.on["dps"] > (1 - LOSES) * self.was["dps"]), key=lambda p: -p.could)
        seen, chosen, first = set(), defaultdict(list), {}
        for p in left:      # the best of each state whose share is settled is followed in any case: what it is worth shows only with its payoffs
            if p.shares[self.scene][1] and p.shares[self.scene][0]:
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
        """Those a search should make gear and tree around: the state holds most of the fight by a settled share, it adds damage, and what the enabler costs is no more than new
        gear can mend. The most promising first."""
        return sorted((p for p in found if p.deep and p.adds > FELT and p.shares[self.scene][1] and p.shares[self.scene][0] >= MOSTLY and p.gain[self.scene] > FELT and p.hope > -MENDS and p.on["spirit_unreserved"] >= -SPIRIT), key=lambda p: -p.hope)

    def put_on(self, plan: dict, p: Package) -> dict:
        """This plan of one loadout with the package in it: enabler, payoffs, the passives given back for them, and the state ticked where Path of Building doesn't see it itself."""
        x = json.loads(json.dumps(plan["loadouts"][0]))
        upgrades.put_in(x, [upgrades.Step("unique", "", p.name, {i["slot"]: i["raw"] for i in p.items}), upgrades.Step("support", "", p.name, gems={(g["group"], g["index"]): g["name"] for g in p.gems})], self.groups)
        change = p.change(back=p.back)
        gone = set(change.get("remove", ()))
        x["passives"] = [i for i in x["passives"] if i not in gone] + [i for i in change.get("add", ()) if i not in x["passives"]]
        x["attributes"] = {k: [i for i in v if i not in gone] if isinstance(v, list) else v for k, v in x["attributes"].items()}
        if abs(self.pob(None).swap(**change)["dps"] / p.on["dps"] - 1) > 0.001:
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


def told(p: Package, book: prices.Book) -> list[str]:
    what = f"{p.name} in {p.slot}, {price(book, p.name)}" if p.slot else f"passive {p.name}, {len(p.take)} point{'s' * (len(p.take) > 1)}" if p.take else f"support {p.name} {p.where}" if p.where else f"nothing to buy: {', '.join(sorted({r['thing'] for r in p.rows}))} on this build does it"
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
    return {"state": p.state["id"], "setting": p.state["setting"], "enablers": [r["id"] for r in p.rows], "name": p.name, "slot": p.slot, "take": list(p.take), "back": p.back,
            "payoffs": [{"name": n, "take": list(w), "waits": n in p.pays} for n, w in p.steps] + [{"name": n, "slot": s} for n, s in p.beside], "gain": p.gain, "life": p.life,
            "share": {s: p.shares[s][0] for s in SCENES}, "guess": [s for s in SCENES if not p.shares[s][1]], "breaks": p.breaks, "why": p.why}


def save(build: str, loadout: str, scene: str, p: Package, was: dict, now: dict, kept: bool, why: str) -> None:
    """One package a search made gear and tree around, against the same build without it."""
    parts = [{"does": "enabler", "kind": r["kind"], "name": r["thing"], "place": p.slot or p.where, "node": r["node"]} for r in {r["thing"]: r for r in p.rows}.values()]
    parts += [{"does": "payoff", "kind": "passive", "name": n, "place": "", "node": way[-1]} for n, way in p.steps if n in p.pays]
    parts += [{"does": "payoff", "kind": "unique" if place in p.slots else "gem", "name": n, "place": place, "node": None} for n, place in p.beside]
    records.save("package-tries", {"id": uuid.uuid4().hex[:12], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "build": fight_rows.key(build), "loadout": loadout, "state": p.state["id"], "scene": scene,
                                   "share": p.shares[scene][0], "dps_without": was["dps"], "dps_with": now["dps"], "life_without": was["ehp"], "life_with": now["ehp"], "kept": kept, "why": why,
                                   "game_version": db.version("uniques"), "parts": parts})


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
        {"list": lambda: cmd_list(" ".join(a.state)), "tried": lambda: cmd_tried(a.build), "rank": lambda: cmd_rank(a)}[a.cmd]()
    except (PobError, make_build.BadPlan) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
