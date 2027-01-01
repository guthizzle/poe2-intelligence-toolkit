#!/usr/bin/env python3
"""Tune the gear a loadout wears, one modifier, support, rune or choice of yours at a time, towards a goal you write yourself.

  python tools/gear_tune.py build.xml --loadout "Full juice (lvl 95)" -o tuned.xml
  python tools/gear_tune.py build.xml --loadout "..." -o tuned.xml --goal "[Living Bomb].hit + 0.8 * [Living Bomb].ignite_dps * [Living Bomb].ignite_s"
  python tools/gear_tune.py build.xml --loadout "..." -o tuned.xml --hold "life_leech - life_cost_ps >= 500" --hold "speed <= 2.4" --free move
  python tools/gear_tune.py build.xml --loadout "..." -o tuned.xml --slots "Ring 1,Boots" --supports "Cyclone" --runes
  python tools/gear_tune.py build.xml --loadout "..." -o tuned.xml --pick "item: Belt = Headhunter | item: Belt = Darkness Enthroned"

Use it where you would write a script around Pob.swap: a build that is good already, a goal or a limit PoB's Full DPS doesn't show, or
choices of your own mixed with modifiers. gear_search.py is for gear from nothing: it rebuilds every rare. This one starts from what is worn, so
it can't throw a good set away, and changes only what helps.

  --goal, --hold, --keep, --ban   what to raise, lines that must hold, what stays and what it never takes, a single modifier or support
             too: tools/aims.py has the words, the same for every search
  --free     needs to let go of, by name: fire, cold, lightning, chaos, rarity, attributes, spirit, mana, life-cost, recovery, ehp, move
  --slots    only these; without it every rare that isn't Kalandra's Touch, and plain jewels
  --supports the skills whose supports may change, or "main". One with a job PoB doesn't show: --keep "support: <name>"
  --runes    try other runes too, and fill empty sockets, in uniques as well
  --bases    try other bases too, with the same modifiers
  --desecrated   try desecrated modifiers too (one on an item at most)
  --corruptions  try other corruptions on corrupted items, uniques too; "--corruptions all": a first one on every other item as well
  --legacies     try the Legacies of a worn Mageblood, two at a time
  --pick     choices of yours, "a | b | c", in try_out.py's words for item, rune and gem. What is worn stays unless one is better

Catalyst quality on rings and amulets is always tried. What it keeps without being told: elemental resistances at 75, attributes, Spirit, mana that lasts a juiced boss, and what the loadout has now of
chaos resistance (to 75), rarity (to 100), effective life (97%) and movement speed. New modifiers are ones that roll normally at
--ilvl or that an essence or alloy puts on (one of those on an item at most), at the middle of their range, or the top with --best-rolls: use that when the worn gear is at the top, or nothing will look better.
A copy that is really for sale goes in with try_out.py "item: Belt = listing <id>": its lines stay, only what a free prefix or suffix, a rune or a catalyst adds is tried.
A modifier it can't place (corrupted, a line PoB alone knows) stays. When no single change helps it tries two at once, such as a
resistance moved to another slot, then takes a big gain that breaks a need and mends the rest round it. It prints every step. It sees only what the goal counts: check with tools/build_check.py.
"""
from __future__ import annotations

import argparse
import math
import os
import re
import sys
import time
from collections import Counter
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import job_guide  # noqa: E402
import affix_check  # noqa: E402
import aims  # noqa: E402
import fight_average  # noqa: E402
import gear_search  # noqa: E402
import juice_boss  # noqa: E402
import make_build  # noqa: E402
import mana_fight  # noqa: E402
import mana_fix  # noqa: E402
import obtainable  # noqa: E402
import skill_test  # noqa: E402
import support_check  # noqa: E402
import try_out  # noqa: E402
from formula import BadFormula, Formula, Hold  # noqa: E402
from gear_search import worn_mods  # noqa: E402
from pob_headless import PobError  # noqa: E402

WORTH = 0.002      # a smaller gain in score isn't worth a change
SHORT = 3.0        # score lost for falling short of a need by all of it, beside FELL
FELL = 0.15        # and for falling short at all: more than most single changes give
FACTORS = {"dps", "hit_dps", "dot_dps", "ehp"}
PART = 40          # of the changes that look best, how many each PoB measures before the best is taken
HOPE = 0.04        # a change that looks this much worse than what is worn isn't measured
KICKS = 4          # when nothing helps any more: how many times it takes a big gain that breaks a need and mends the rest round it
AT_ONCE = 8        # changes of one round that may be made together
GAINS = 25         # gains that fall short of a need which are tried beside another change
SWAPS = {"Weapon 1 Swap": "Weapon 1", "Weapon 2 Swap": "Weapon 2"}
TUNED = (*gear_search.RARE, *SWAPS)   # the other weapon set's too: the main skill may use that one
FREE = ("fire", "cold", "lightning", "chaos", "rarity", "attributes", "spirit", "mana", "life-cost", "recovery", "ehp", "move")


def twins(items: dict[str, str]) -> dict[str, str]:
    """{slot of the second set: slot of the first} where both sets hold the same weapon, which then changes in both."""
    return {s: first for s, first in SWAPS.items() if items.get(s) and items[s] == items.get(first)}


class Needs:
    """What the loadout must keep: the usual needs, measured from what it has now, and the caller's lines."""

    def __init__(self, first: dict, holds: list[Hold], free: set[str], life: float = 0, rarity: float | None = None, fight: dict | None = None):
        self.first, self.holds, self.free, self.fight = first, holds, free, fight
        at_least = {"fire": ("fire_res", 75), "cold": ("cold_res", 75), "lightning": ("lightning_res", 75), "chaos": ("chaos_res", min(75, first["chaos_res"])),
                    "rarity": ("rarity", min(100, first["rarity"]) if rarity is None else rarity), "ehp": ("ehp", life or 0.97 * first["ehp"]),
                    "move": ("move", first["move"]), "spirit": ("spirit_unreserved", min(0, first["spirit_unreserved"]))}
        self.at_least = {n: x for n, x in at_least.items() if n not in free}
        self.nets = {n: min(0.0, 0.98 * at(self.full(first))) for n, at in (("mana", mana_fix.mana_net), ("life-cost", mana_fix.life_net)) if n not in free}
        if "recovery" not in free and (back := gear_search.recovery(first)) > 0:
            self.nets["recovery"] = gear_search.RECOVERY * back

    def full(self, m: dict) -> dict:
        return {**m, "mana_regen": m["mana_regen"] + mana_fight.spare(m, self.fight)}

    def short(self, m: dict) -> dict[str, float]:
        """{need: how far short, as a share of it}."""
        out = {}
        for name, (key, goal) in self.at_least.items():
            if m[key] < goal - 1e-6 * max(1, abs(goal)):
                out[name] = (goal - m[key]) / max(abs(goal), 30 if name == "spirit" else 1)
        if "attributes" not in self.free and (gap := sum(max(0, m[f"req_{a}"] - m[a]) for a in ("str", "dex", "int"))) > 0:
            out["attributes"] = 0.2 + gap / 200
        if self.nets:
            full = self.full(m)
            for name, at in (("mana", mana_fix.mana_net), ("life-cost", mana_fix.life_net), ("recovery", gear_search.recovery)):
                if name in self.nets and (gap := self.nets[name] - at(full)) > 0.5:
                    out[name] = gap / max(100.0, abs(m["mana_cost_ps"] if name == "mana" else m["life_cost_ps"] or self.nets[name]))
        for h in self.holds:
            if gap := h.short(m):
                out[h.said] = gap
        return out


class Judge:
    def __init__(self, goal: Formula, needs: Needs):
        self.goal, self.needs = goal, needs

    def score(self, m: dict | None) -> float:
        if not m or (value := self.goal.of(m)) <= 0:
            return -1e9
        return math.log(value) - sum(FELL + SHORT * min(1.0, x) for x in self.needs.short(m).values())


class Move:
    """One change: items by slot, gems by (group, place), and words for it."""

    def __init__(self, said: str, items: dict[str, str] | None = None, gems: dict[tuple[int, int], str] | None = None, parts: tuple = ()):
        self.said, self.items, self.gems, self.parts = said, items or {}, gems or {}, parts   # parts: names of the probes it is made of
        self.where = {*self.items, *self.gems}

    def change(self) -> dict:
        return {"items": [{"slot": s, "raw": r} for s, r in self.items.items()],
                "gems": [{"group": g, "index": i, **({"name": n} if n else {"remove": True})} for (g, i), n in self.gems.items()]}

    def beside(self, other: Move) -> Move | None:
        """Both at once, unless they change the same thing."""
        if self.where & other.where:
            return None
        return Move(f"{self.said}; {other.said}", {**self.items, **other.items}, {**self.gems, **other.gems})


def step(old: dict, new: dict) -> dict:
    """What a change did to PoB's numbers, to add to others: a factor for damage and life, a difference for the rest."""
    out = {k: new[k] / v if k in FACTORS and v else new[k] - v for k, v in old.items() if isinstance(v, (int, float))}
    return out | {(s, k): new["skills"][s][k] / v if v else new["skills"][s][k] for s, row in (old.get("skills") or {}).items() if s in (new.get("skills") or {})
                  for k, v in row.items() if isinstance(v, (int, float))}


def after(now: dict, *steps: dict) -> dict:
    """The numbers as they should be with these changes together. An estimate: PoB has the last word."""
    out = {**now, **({"skills": {s: dict(r) for s, r in now["skills"].items()}} if now.get("skills") else {})}
    for d in steps:
        for k, x in d.items():
            if isinstance(k, tuple):
                row = out["skills"][k[0]]
                row[k[1]] = row[k[1]] * x if row[k[1]] else x
            else:
                out[k] = out[k] * x if k in FACTORS and out[k] else out[k] + x
    return out


# --- an item as it is worn --------------------------------------------------------
def replaced(lines: list[str], out: list[int], new: tuple[str, ...]) -> str:
    """The item with the lines at these places taken out and the new ones in the first one's place."""
    at = min(out) if out else len(lines)
    kept = [x for i, x in enumerate(lines[:at]) if i not in out]
    text = [*kept, *new, *(x for i, x in enumerate(lines[at:], at) if i not in out)]
    return "\n".join(x for x in text if not re.match(r"(Unique ID|Prefix|Suffix):", x))   # another roll is another item


def wearable(name: str) -> int:
    """The highest modifier level a character of the loadout's level can wear (items/level-requirements): 80% of it, rounded down, is asked for. 82 without a level in the name."""
    level = re.search(r"\(lvl (\d+)\)", name or "")
    return min(82, (5 * (int(level[1]) + 1) - 1) // 4) if level else 82


def raised(raw: str, ilvl: int) -> str:
    return re.sub(r"(?m)^Item Level: (\d+)$", lambda x: f"Item Level: {max(int(x[1]), ilvl)}", raw)


class Tune:
    ailing, ending = [], set()      # settings that say an ailment is on, and the supports left out for that

    def __init__(self, a: argparse.Namespace, say=lambda line: print(line, file=sys.stderr, flush=True)):
        self.a, self.say, self.began = a, say, time.time()
        self.w = mana_fix.Workers(min(os.cpu_count() or 2, 8), str(a.build), a.loadout, None)
        try:
            self._open()
        except BaseException:
            self.w.close()
            raise

    def _open(self) -> None:
        a = self.a
        self.aims = aims.of(a)
        goal, holds = self.aims.formula, self.aims.holds
        self.end = self.began + 60 * a.minutes
        self.pob = self.w.pobs[0]
        self.w.watch(self.aims.skills)
        self.first = self.now = self.w.base
        fight = mana_fight.outlook(self.pob, {**self.w.info, "base": self.first}, 1, a.boss) if "mana" not in a.free else None
        self.judge = Judge(goal, Needs(self.first, holds, a.free, a.life, a.rarity, fight))
        self.aims.check(self.first, self.pob.view().get("custom"))
        self.best = self.judge.score(self.first)
        seen = self.pob.describe()
        self.items, self.groups = dict(seen["items"]), {g["index"]: [x["name"] for x in g["gems"]] for g in seen["groups"]}
        self.first_worn, self.first_gems = dict(self.items), {k: list(v) for k, v in self.groups.items()}
        self.asked_for = {(g["index"], i) for g in seen["groups"] for i, x in enumerate(g["gems"], 1) if x["support"]}
        self.gear = gear_search.Rares(a.ilvl or wearable(self.w.info.get("loadout") or a.loadout), obtainable.turned_in(a.build, a.loadout), a.desecrated, crafted=True)
        self.aims.refuse_missing(items=self.items, supports=[(x[0], n) for x in self.groups.values() if x for n in x[1:]])
        keep = self.aims.slots(self.items)
        wanted = [x.strip() for x in (a.slots or "").split(",") if x.strip()]
        if unknown := set(wanted) - set(self.items):
            raise BadFormula(f"nothing is worn in {', '.join(sorted(unknown))}; there are {', '.join(sorted(self.items))}")
        keep = {*keep, *(s for s, first in twins(self.items).items() if not wanted or first in wanted)}   # it changes with the other: see moves
        self.open = [s for s, raw in sorted(self.items.items()) if s not in keep and (not wanted or s in wanted) and worn_mods(raw)
                     and (s in TUNED or s.startswith("Jewel ") and "Radius" not in raw)]
        self.socketed = [s for s, raw in sorted(self.items.items()) if s not in keep and (not wanted or s in wanted) and s in TUNED and affix_check.sockets_of(raw)] if a.runes else []
        anything = [s for s, raw in sorted(self.items.items()) if s not in keep and (not wanted or s in wanted) and (s in TUNED or s.startswith("Jewel "))]
        self.corruptible = [s for s in anything if gear_search.other_corruptions(self.items[s], a.corruptions == "all")] if a.corruptions else []
        self.catalysed = [s for s in anything if s == "Amulet" or s.startswith("Ring ")]
        self.legacied = [s for s in anything if gear_search.legacies(self.items[s])] if a.legacies else []
        self.supported = self._skills(seen["groups"])
        loadout = next((x for x in make_build.plan_of(a.build)["loadouts"] if x["name"] == a.loadout), {"config": {}}) if self.supported else {"config": {}}
        self.ailing = sorted(k for k, v in loadout["config"].items() if v and skill_test.AILING.match(k))   # PoB would count these on with a support that ends them
        self.ending: set[str] = set()
        self.picks = [self._pick(p) for text in a.pick for p in text.split("|") if p.strip()]
        self.uncounted = {(u["where"].partition(":")[0], u["line"]) for u in self.pob.unread() if u["kind"] == "item"}   # PoB sees no loss in these, so none is traded away unasked
        self.faults = {s: set(gear_search.cannot_exist(self.items[s], self.gear.turned)) for s in self.items}
        self.known: dict[tuple, dict] = {}         # {gear: {change: PoB's numbers}}: see ask
        self.done: list[str] = []
        self.barred: set[str] = set()
        self.held: set[tuple[str, str]] = set()    # modifiers that stay for now: see shake
        self.seen: list[tuple[float, Move, dict]] = []
        self.steps: dict[str, dict | None] = {}    # {a probe's name: what it did}

    def _skills(self, groups: list[dict]) -> list[int]:
        if not self.a.supports:
            return []
        out = []
        for name in (x.strip() for x in self.a.supports.split(",")):
            found = [g["index"] for g in groups if g["enabled"] and g["gems"] and (g["main"] if name.lower() == "main" else g["gems"][0]["name"].lower() == name.lower())][:1]
            if not found:
                raise BadFormula(f"no enabled skill is called {name!r}; there are {', '.join(g['gems'][0]['name'] for g in groups if g['gems'])}")
            out += [k for k in found if self.groups[k] not in [self.groups[o] for o in out]]
        return out

    # --- the changes there are
    def rolls(self, text: str) -> tuple[str, ...]:
        return gear_search.rolled(text, self.a.best_rolls)

    def modifiers(self, slot: str) -> list[Move]:
        """Each modifier of the item for each other one its base can roll there, and one more where there is room."""
        lines, base, mods = worn_mods(self.items[slot])
        row = self.gear.bases.get(base)
        if not row:
            return []
        most = 2 if row["item_class"] == "Jewel" else 3
        full = len(mods) >= 2 * most     # a side with one too many leaves no room on the other
        count = {s: sum(m["side"] == s for m in mods) for s in ("prefix", "suffix")}
        sure = all(m["side"] in count for m in mods) and not affix_check.upgraded_corruption(lines, [row["mod_pool"]]) and "Corrupted" not in lines
        made = [m for m in mods if m["kind"] == "essence" or any("{crafted}" in lines[i] for i in m["lines"])]
        out = []
        for new in self.gear.families.get(row["mod_pool"], []):
            side, groups = new["generation_type"], set(new["groups"])
            if any(groups & m["groups"] for m in mods) or self.aims.no("modifier", new["text"], slot):
                continue   # one of a kind is all an item can have, and a better roll of the same line isn't another choice
            dark = [m for m in mods if m["kind"] == "desecrated" or any("{desecrated}" in lines[i] for i in m["lines"])] if new["domain"] == "desecrated" else made if new.get("crafted") else []   # an item has one of each at most
            added = self._line(slot, lines, [], "", new, "Jewel" if row["item_class"] == "Jewel" else slot)
            for m in mods:
                if m["side"] == side and not self.stays(slot, lines, m) and (not dark or dark == [m]):
                    gone = Move(f"{slot}: -{m['text']}", {slot: replaced(lines, m["lines"], ())})
                    out.append(self._line(slot, lines, m["lines"], m["text"], new))
                    out[-1].parts = (gone, added)
            if sure and not full and count[side] < most and not dark:
                out.append(self._line(slot, lines, [], "", new))
        return out

    def stays(self, slot: str, lines: list[str], mod: dict) -> bool:
        if "Listed " in "".join(lines[1:2]) or any("{fractured}" in lines[i] for i in mod["lines"]):
            return True   # a copy somebody sells is as it is (listings.as_typed), and nothing in the game takes a fractured line off
        said = [re.sub(r"\{[^}]*\}", "", lines[i]) for i in mod["lines"]]
        return (slot, mod["text"]) in self.held or any(self.aims.line_stays(slot, x) or (slot, x) in self.uncounted and not self.aims.no("modifier", x, slot) for x in said)

    def corruptions(self, slot: str) -> list[Move]:
        """Another corruption in the place of the one it has, or with --corruptions all a first one."""
        raw, at = self.items[slot], gear_search.enchanted(self.items[slot])
        old = gear_search.untagged(raw.strip().split("\n")[at[0]]) if at else ""
        if old and self.aims.line_stays(slot, old):
            return []
        return [Move(f"{slot}: corruption {old + ' > ' if old else ''}{line}", {slot: gear_search.with_corruption(raw, line)})
                for line in gear_search.other_corruptions(raw, self.a.corruptions == "all", self.a.best_rolls) if not self.aims.no("modifier", line, slot)]

    def legacies(self, slot: str) -> list[Move]:
        """Other Legacies on the Mageblood, one or two at a time: a second of one kind raises them all."""
        raw, out = self.items[slot], []
        now = Counter(gear_search.legacies(raw))
        for picks in gear_search.other_legacies(raw):
            gone, come = now - Counter(picks), Counter(picks) - now
            out.append(Move(f"{slot}: {', '.join(gone.elements())} > {', '.join(come.elements())}", {slot: gear_search.with_legacies(raw, picks)}))
        return out

    def bases(self, slot: str) -> list[Move]:
        """The same modifiers and runes on each other base of its kind that can have them."""
        lines, base, mods = worn_mods(self.items[slot])
        row = self.gear.bases.get(base)
        if not row or row["item_class"] == "Jewel" or "Corrupted" in lines or lines[1].startswith("Listed ") or gear_search.one_of_many(self.items[slot]):
            return []
        runes = tuple(x[6:] for x in lines if x.startswith("Rune: ") and x != "Rune: None")
        anoint = next((m[1] for x in lines if (m := re.search(r"\}Allocates (.+)$", x))), "")
        out = []
        for b in self.gear.bases.values():
            if b["item_class"] == row["item_class"] and b is not row and b["drop_level"] <= self.w.level and self.gear.families.get(b["mod_pool"]):
                try:
                    raw = "\n".join([gear_search.shell(self.pob, b["name"], runes, anoint), *(lines[i] for m in mods for i in m["lines"])])
                except PobError:
                    continue   # PoB lacks the base, or a rune doesn't work on it
                out.append(Move(f"{slot}: base {base} > {b['name']}", {slot: raw}))
        return out

    def catalysts(self, slot: str) -> list[Move]:
        """Catalyst quality on a ring or amulet, or another kind of it."""
        raw = self.items[slot]
        old = (affix_check.catalyst_of(raw) or ("",))[0]
        return [Move(f"{slot}: catalyst {old + ' > ' if old else ''}{kind}", {slot: text}) for kind, text in affix_check.catalysed(raw).items() if kind != old]

    def _line(self, slot, lines, places, old, new, name="") -> Move:
        text = self.rolls(new["text"])
        raw = raised(replaced(lines, places, text), new["ilvl"])
        return Move(f"{name or slot}: {old + ' > ' if old else '+'}{' / '.join(text)}", {slot: affix_check.add_modifier_tags(raw) if affix_check.catalyst_of(raw) else raw})

    def supports(self, group: int) -> list[Move]:
        gems = self.groups[group]
        active, bodies = support_check.load(support_check.DEFAULT_SRC)
        same = [k for k, x in self.groups.items() if x == gems]   # a skill counted in two forms is two groups in PoB and one gem in the game
        names, once = support_names(self.a.lineage, self.a.payoff), {g for k, x in self.groups.items() for g in x if k not in same}
        if self.ailing and not any(skill_test.ends_ailments(g) for g in gems[1:]):
            self.ending = self.ending | {n for n in names if skill_test.ends_ailments(n)}
            names = {n: f for n, f in names.items() if n not in self.ending}
        family = [names.get(g, re.sub(r" (I|II|III|IV|V)$", "", g)) for g in gems]
        out = []
        for i, old in enumerate(gems, 1):
            if (group, i) not in self.asked_for or old in self.a.keep_gems or self.aims.support_stays(gems[0], old):
                continue
            others = {f for k, f in enumerate(family, 1) if k != i}
            gone, last = Move(f"{gems[0]}: -{old}", gems={(g, i): "" for g in same}), len(gems) + 1
            out += [Move(f"{gems[0]}: {old} > {n}", gems={(g, i): n for g in same}, parts=(gone, Move(f"{gems[0]}: +{n}", gems={(g, last): n for g in same}))) for n, f in names.items()
                    if n != old and not self.aims.no("support", n, gems[0]) and f not in others and not (n in lineage_only() and n in once) and not mana_fix.WAITS.search(bodies.get(n, ""))
                    and not support_check.blocked_by(n, bodies.get(n, ""), active.get(gems[0]) or set())]
        return out

    def runes(self, slot: str) -> list[Move]:
        """Another rune in each socket, and one in the first that is empty."""
        base, mine = self.items[slot].strip().split("\n")[2].strip(), affix_check.sockets_of(self.items[slot])
        row = self.gear.bases.get(base)
        elsewhere = {gear_search.limits()[r] for s, raw in self.items.items() if s != slot for r in re.findall(r"^Rune: (.+)$", raw, re.M) if r in gear_search.limits()}
        out = []
        for i, old in enumerate(mine if row else [], 1):
            if old == "None" and "None" in mine[:i - 1]:
                continue
            once = elsewhere | {gear_search.limits()[r] for k, r in enumerate(mine, 1) if k != i and r in gear_search.limits()}
            for n in gear_search.rune_names(row, self.w.level or 100):
                if n != old and not self.aims.no("rune", n) and gear_search.limits().get(n) not in once and (raw := self._runed(slot, self.items[slot], i, n)):
                    out.append(Move(f"{slot}: rune {old} > {n}", {slot: raw}))
        return out

    @lru_cache(None)
    def _runed(self, slot: str, raw: str, i: int, rune: str) -> str | None:
        runes = affix_check.sockets_of(raw)
        try:
            if not self.pob.socket_item(raw, [rune])["lines"]:
                return None
            runes[i - 1] = rune
            return self.pob.socket_item(raw, runes)["raw"]
        except PobError:
            return None

    def _pick(self, text: str) -> str:
        for part in re.split(r";\s+(?=\w+:)", text.strip()):
            if part.partition(":")[0].strip() not in ("item", "gem", "rune"):
                raise BadFormula(f"{part!r}: a pick is an item:, gem: or rune: change; for passives, skills and settings use try_out.py")
        self._picked(text.strip())   # say now what can't be made
        return text.strip()

    def _picked(self, text: str) -> Move | None:
        """One of the caller's choices on the gear as it is now; None once it can't be made any more, as when it is worn already."""
        x = {"items": dict(self.items), "jewels": {s.split()[1]: r for s, r in self.items.items() if s.startswith("Jewel ")},
             "skills": [{"gems": list(g), "group": k} for k, g in self.groups.items() if g]}
        for part in re.split(r";\s+(?=\w+:)", text):
            kind, _, what = (t.strip() for t in part.strip().rstrip(";").partition(":"))
            {"item": lambda: try_out.change_item(x, what, self.pob), "gem": lambda: try_out.change_gem(x, what), "rune": lambda: try_out.change_rune(x, what, self.pob)}[kind]()
        items = {s: r for s, r in {**x["items"], **{f"Jewel {k}": r for k, r in x["jewels"].items()}}.items() if r != self.items.get(s)}
        items |= {s: "" for s in self.items if s not in x["items"] and not s.startswith("Jewel ")}
        gems = {}
        for g in x["skills"]:
            was = self.groups[g["group"]]
            if len(g["gems"]) != len(was):
                raise try_out.BadChange(f"{text!r}: only one gem for another works here (gem: OLD > NEW)")
            gems |= {(g["group"], i): n for i, (n, o) in enumerate(zip(g["gems"], was), 1) if n != o}
        return Move(text, items, gems) if items or gems else None

    def moves(self) -> list[Move]:
        out = [m for s in self.open if worn_mods(self.items.get(s, "")) for m in (*self.modifiers(s), *(self.bases(s) if self.a.bases and not self.aims.base_stays(s) else ()))]
        out += [m for s in self.corruptible if s in self.items for m in self.corruptions(s)] + [m for s in self.legacied if s in self.items for m in self.legacies(s)]
        out += [m for s in self.socketed if s in self.items and not self.aims.runes_stay(s) for m in self.runes(s)]
        out += [m for s in self.catalysed if s in self.items for m in self.catalysts(s)]
        out += [m for g in self.supported for m in self.supports(g)]
        for p in self.picks:
            try:
                if m := self._picked(p):
                    out.append(m)
            except (try_out.BadChange, PobError, KeyError):
                continue   # an earlier change took away what it starts from
        for m in out:
            m.items |= {s: m.items[first] for s, first in twins(self.items).items() if first in m.items}
            m.where |= set(m.items)
        return out

    # --- trying them
    @property
    def late(self) -> bool:
        return time.time() > self.end

    def legal(self, m: Move) -> bool:
        return all(not raw or not set(gear_search.cannot_exist(raw, self.gear.turned)) - self.faults.get(s, set()) for s, raw in m.items.items())

    def probe(self, moves: list[Move]) -> None:
        """Measure what each modifier or support gives and what each worn one is worth, alone. A swap is about the two together,
        so N new ones for each of six worn ones take N + 6 tries and not 6 N."""
        new = {p.said: p for m in moves for p in (m.parts or (m,)) if p.said not in self.steps}
        for p, r in zip(new.values(), self.ask(list(new.values()))):
            self.steps[p.said] = step(self.now, r) if r else None

    def ask(self, moves: list[Move]) -> list[dict | None]:
        """PoB's numbers for each change to the gear as it is now. The same gear comes back often in a search, so an answer is kept with the gear it was asked of."""
        worn = tuple(sorted(self.items.items())), tuple((g, *gems) for g, gems in sorted(self.groups.items()))
        known = self.known.setdefault(worn, {})
        keys = [(tuple(sorted(m.items.items())), tuple(sorted(m.gems.items()))) for m in moves]
        new = dict((k, m) for k, m in zip(keys, moves) if k not in known)
        known.update(zip(new, self.w.map([m.change() for m in new.values()])))
        return [known[k] for k in keys]

    def looks(self, m: Move) -> dict | None:
        """The numbers this change should give, from the probes."""
        steps = [self.steps.get(p.said) for p in m.parts or (m,)]
        return after(self.now, *steps) if all(steps) else None

    def tried(self, moves: list[Move]) -> list[tuple[float, Move, dict]]:
        got = self.ask(moves)
        return sorted(((self.judge.score(r), m, r) for m, r in zip(moves, got) if r), key=lambda x: -x[0])

    def take(self, got: list[tuple[float, Move, dict]]) -> bool:
        """Make the best legal change that is worth it, and with it the others of this round that still help beside it."""
        good = []
        for score, m, _ in got:
            if score <= self.best + WORTH or len(good) == AT_ONCE:
                break
            if not any(m.where & x.where for x in good) and self.legal(m):
                good.append(m)
        if not good:
            return False
        rows = [good[0]]
        for m in good[1:]:
            rows.append(rows[-1].beside(m))
        ends = [self.judge.score(r) for r in (self.ask(rows) if len(rows) > 1 else [])] or [0]
        n = max(range(len(ends)), key=lambda i: ends[i])
        self.now = self.w.apply(rows[n].change())
        before, self.best = self.best, self.judge.score(self.now)
        for s, raw in rows[n].items.items():
            self.items[s] = raw
            if not raw:
                del self.items[s]
        for (g, i), name in rows[n].gems.items():
            self.groups[g][i - 1] = name
        self.done += [m.said for m in good[:n + 1]]
        touched = {*rows[n].items, *(self.groups[g][0] for g, _ in rows[n].gems)}
        self.steps = {k: v for k, v in self.steps.items() if k.split(": ")[0] not in touched}
        self.say(f"{time.time() - self.began:4.0f} s  {self.told(self.now)}  {rows[n].said}")
        if self.best <= before + WORTH / 2:     # made for good it isn't what the try showed: don't go round in circles
            self.barred |= {m.said for m in good[:n + 1]}
        return True

    def told(self, m: dict) -> str:
        value, was = self.judge.goal.of(m), self.judge.goal.of(self.first)
        short = self.judge.needs.short(m)
        return f"goal {value:,.4g} ({100 * (value / was - 1):+.1f}%), {m['ehp']:,.0f} effective life" + (f", short of {', '.join(short)}" if short else "")

    def pairs(self, seen: list[tuple[float, Move, dict]]) -> list[Move]:
        """The most promising two at once: a gain that falls short of a need, beside what makes good for it."""
        goal, short, late = self.judge.goal, self.judge.needs.short, min(self.end, time.time() + 6)
        now, held = goal.of(self.now), set(short(self.now))
        gains = [x for x in sorted(seen, key=lambda x: -goal.of(x[2])) if goal.of(x[2]) > now * (1 + WORTH) and set(short(x[2])) - held][:GAINS]
        others = [(m, step(self.now, n)) for _, m, n in seen if goal.of(n) > 0.85 * now]
        out = []
        for _, a, m in gains:
            out += [(self.judge.score(after(m, d)), i, a, b) for i, (b, d) in enumerate(others) if not a.where & b.where]
            if time.time() > late:
                break
        best = sorted(out, key=lambda x: -x[0])[:PART * len(self.w.pobs)]
        return [a.beside(b) for s, _, a, b in best if s > self.best - HOPE]

    def round(self) -> bool:
        """The best change there is now, or False. Probes of what didn't change are used again until nothing more comes of them."""
        moves = [m for m in self.moves() if m.said not in self.barred]
        fresh = not self.steps
        self.probe(moves)
        looks = [(m, n) for m in moves if (n := self.looks(m))]
        seen = sorted(((self.judge.score(n), m, n) for m, n in looks), key=lambda x: -x[0])
        self.seen = seen
        likely = [m for s, m, _ in seen if s > self.best - HOPE]
        each = PART * len(self.w.pobs)
        for i in range(0, min(len(likely), 2 * each), each):
            if self.late or self.take(self.tried(likely[i:i + each])):
                return not self.late
        if self.take(self.tried(self.pairs(seen))):
            return True
        self.steps.clear()
        return not fresh   # once more with probes on the gear as it is now, then that's all

    def climb(self) -> None:
        while not self.late and self.round():
            pass

    def shake(self) -> bool:
        """Where no change helps alone: take a modifier that raises the goal most although a need breaks, hold it, and let the rest mend
        that. Kept when it ends better. False when none of a few such tries does."""
        value, tried = self.judge.goal.of, set()
        kicks = [m for _, m, n in sorted(self.seen, key=lambda x: -value(x[2])) if value(n) > value(self.now) * (1 + 5 * WORTH) and len(m.items) == 1 and not m.gems and self.legal(m)]
        for m in kicks:
            (slot, raw), = m.items.items()
            if self.late or len(tried) == KICKS:
                break
            old, new = worn_mods(self.items[slot]), worn_mods(raw)
            fresh = {x["text"] for x in new[2]} - {x["text"] for x in old[2]} if old and new else set()
            if not fresh or (slot, *fresh) in tried:
                continue
            tried.add((slot, *fresh))
            before, was = (dict(self.items), {k: list(v) for k, v in self.groups.items()}, self.best, list(self.done)), self.now
            self.now, self.items[slot] = self.w.apply(m.change()), raw
            self.best, self.held = self.judge.score(self.now), {(slot, t) for t in fresh}
            self.done.append(m.said)
            self.steps.clear()
            try:
                self.climb()
                self.held = set()
                self.steps.clear()
                self.climb()
            except PobError:
                self.items, self.groups, _, self.done = before
                self.now = was
                raise
            if self.best > before[2] + WORTH:
                self.say(f"{time.time() - self.began:4.0f} s  {self.told(self.now)}  better than before {m.said}")
                return True
            back = Move("back", {s: before[0].get(s, "") for s in before[0].keys() | self.items.keys() if before[0].get(s) != self.items.get(s)},
                        {(g, i): n for g, gems in before[1].items() for i, n in enumerate(gems, 1) if self.groups[g][i - 1] != n})
            self.now = self.w.apply(back.change())
            self.items, self.groups, _, self.done = before
            self.best = self.judge.score(self.now)
            self.steps.clear()
        return False

    def run(self) -> None:
        self.say(f"   0 s  {self.told(self.now)}  as it is")
        try:
            self.climb()
            while not self.late and self.shake():
                pass
        except PobError as e:   # a PoB process died, such as when memory ran out: what was found so far still counts
            self.say(f"STOPPED EARLY, so this isn't the best there is: {e}")
        self.say(f"{time.time() - self.began:4.0f} s  {'out of time' if self.late else 'nothing better is left'} after {self.w.checks:,} tries")

    def write(self, out: Path) -> dict:
        """The build with what changed in this loadout, and PoB's numbers for the written file."""
        plan = make_build.plan_of(self.a.build)
        x = next(p for p in plan["loadouts"] if p["name"] == self.a.loadout)
        before = self.first_worn
        for slot in before.keys() | self.items.keys():
            raw = self.items.get(slot)
            if raw == before.get(slot):
                continue
            where, key = (x["jewels"], slot.split()[1]) if slot.startswith("Jewel ") else (x["items"], slot)
            x["skills"] = [g for g in x["skills"] if g.get("from") != slot]
            if raw:
                where[key] = raw
            else:
                where.pop(key, None)
        for k, gems in self.groups.items():
            old = self.first_gems[k]
            if gems != old:
                for g in x["skills"]:
                    if [try_out.name_of(n) for n in g["gems"]] == old:
                        g["gems"] = [{**n, "name": m} if isinstance(n, dict) else m for n, m in zip(g["gems"], gems)]
        rows, warned = make_build.make(plan, out)
        for line in make_build.no_charm_slot(warned):
            print(f"NOTE: {line}")
        return next(r for r in rows if r["loadout"] == self.a.loadout)


@lru_cache(None)
def support_names(lineage: bool, payoff: bool = True) -> dict[str, str]:
    sure = {n for n in obtainable.allowed("supports", conditional=payoff) if payoff or not obtainable.fed_by(n)}
    return {n: f for n, f in mana_fix.support_gems(5, lineage, False).items() if n in sure}


@lru_cache(None)
def lineage_only() -> frozenset[str]:
    return frozenset(support_names(True).keys() - support_names(False).keys())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout", help="which one, where the file has several")
    ap.add_argument("-o", "--out", type=Path, help="the new file; without it the steps are only shown")
    aims.option(ap)
    ap.add_argument("--free", default="", help=f"needs to let go of, with commas between: {', '.join(FREE)}")
    ap.add_argument("--slots")
    ap.add_argument("--supports", help="skills whose supports may change, with commas between, or main")
    ap.add_argument("--keep-gems", default="", help=argparse.SUPPRESS)
    ap.add_argument("--lineage", action="store_true", help="lineage supports too")
    ap.add_argument("--payoff", action="store_true", help="supports that need something first too, such as fully broken armour: PoB takes it as given")
    ap.add_argument("--runes", action="store_true")
    ap.add_argument("--desecrated", action="store_true", help="desecrated modifiers too, one on an item at most")
    ap.add_argument("--corruptions", nargs="?", const="worn", default="", choices=("worn", "all"), help="another corruption in the place of the one an item has, uniques too; all: a first one on the others as well")
    ap.add_argument("--legacies", action="store_true", help="the Legacies of a worn Mageblood")
    ap.add_argument("--extra-life", type=float, default=0, help="life a second PoB doesn't count, such as a life flask's; below 0 for a cost it leaves out")
    ap.add_argument("--bases", action="store_true", help="other bases too, with the same modifiers")
    ap.add_argument("--pick", action="append", default=[], metavar="\"A | B\"")
    ap.add_argument("--life", type=float, default=0, help="the least effective life (default: 97%% of what it has)")
    ap.add_argument("--rarity", type=float, help="the least item rarity (default: what it has, to 100)")
    ap.add_argument("--ilvl", type=int, help="the highest level of a new modifier (default: what the loadout's level can wear, 82 at most)")
    ap.add_argument("--best-rolls", action="store_true", help="new modifiers at the top of their range, not the middle")
    ap.add_argument("--boss", default="full-juice-city", choices=sorted(juice_boss.PRESETS), help="the boss the mana must last")
    ap.add_argument("--minutes", type=float, default=2)
    fight_average.option(ap)
    a = ap.parse_args()
    job_guide.say("build", "make")
    if a.average:
        return fight_average.again(main, a)
    a.free = {x.strip() for x in a.free.split(",") if x.strip()}
    a.keep_gems = {x.strip() for x in a.keep_gems.split(",") if x.strip()}
    if a.free - set(FREE):
        ap.error(f"--free knows {', '.join(FREE)}, not {', '.join(sorted(a.free - set(FREE)))}")
    if a.out and a.out.exists():
        print(f"{a.out} exists already. Give another name: this never writes over a build.", file=sys.stderr)
        return 2
    import toolkit
    job_guide.by_turns("gear", a.build)
    toolkit.turn("gear_tune.py")
    mana_fix.EXTRA["life"] = a.extra_life
    try:
        if not a.loadout:
            names = [x["name"] for x in make_build.plan_of(a.build)["loadouts"]]
            if len(names) != 1:
                raise BadFormula(f"say which loadout with --loadout: {', '.join(names)}")
            a.loadout = names[0]
        t = Tune(a)
    except (BadFormula, PobError, OSError, try_out.BadChange, make_build.BadPlan) as e:
        print(e, file=sys.stderr)
        return 1
    if away := t.aims.others("item", "base", "modifier", "rune", "support"):
        print(f"Not for tuning gear, so it had no part in it: {'; '.join(away)}")
    if kept := sorted(f"{slot}: {line}" for slot, line in t.uncounted if slot in t.open):
        print(f"PoB can't count these, so they stay (let one go with --ban \"modifier=...\"): {'; '.join(kept)}")
    try:
        t.run()
        if t.ending:
            print(f"Not tried: {', '.join(sorted(t.ending))}. No skill with one puts an elemental ailment on, and this loadout counts {', '.join(t.ailing)} as on. Turn that off to try them")
        if not t.done:
            print(f"Out of time after {t.w.checks:,} tries, before anything better was found: no file written. Give it more --minutes." if t.late else "Nothing better found: no file written.")
            return 0
        print(f"{len(t.done)} changes. Before: {t.told(t.first)}. After: {t.told(t.now)}")
        for k, label in (("dps", "Full DPS"), ("ehp", "effective life"), ("move", "movement speed"), ("rarity", "rarity"), ("chaos_res", "chaos resistance")):
            if abs(t.now[k] - t.first[k]) > 1e-6:
                print(f"  {label}: {t.first[k]:,.4g} to {t.now[k]:,.4g}")
        for line in t.done:
            print(f"  {line}")
        if a.out:
            made = t.write(a.out)
            print(f"Wrote {a.out}: {made['dps']:,.0f} Full DPS, {made['ehp']:,.0f} effective life")
            if any(abs(made[k] - t.now[k]) > 0.005 * max(1, abs(t.now[k])) for k in ("dps", "ehp")):
                print(f"WARNING: while tuning it was {t.now['dps']:,.0f} and {t.now['ehp']:,.0f}. The file's numbers are the ones that count.")
        return 0
    finally:
        t.w.close()


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
