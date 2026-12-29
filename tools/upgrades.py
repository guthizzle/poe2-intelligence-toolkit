#!/usr/bin/env python3
"""What to improve next on a loadout: every legal single change ranked, changes that need others beside them, and a buying order.

  python tools/upgrades.py build.xml --loadout "Midgame (lvl 86)"
  python tools/upgrades.py build.xml --loadout "..." --slot Amulet,Gloves --max-divines 20 --steps 3 -o better.xml
  python tools/upgrades.py build.xml --loadout "..." --budget 20 --price "Amulet: +3 to Level=12" -o better.xml

gear_search.py makes a whole new set of gear. This keeps yours and says what each change is worth:

- another modifier on a rare or a plain jewel, in the place of the one that is missed least (or in a free place)
- a corruption enchantment, a rune, the amulet's passive, a unique
- attribute passives that give another attribute, where the build has some to spare

Then it takes the changes that gain damage but break something the build must keep (resistances, attributes, Spirit, rarity), and
looks for the fewest other changes that put it right. Last it puts the best together, one after another, each measured on top of the
ones before: the buying order. -o saves the build with that order applied.

--budget 20 makes a plan for 20 divines instead: the set of changes that gains most together for that money, over all slots, and what
buying the best affordable single change again and again would have come to. Only changes with a price can be in it. --price gives one
that no saved price covers: words of the change as printed, then "=" and divines. What has no price is listed with what it would add.

Every rare it offers passes affix_check.py, at middle rolls of the best tier its item level (--ilvl) allows. Nothing is offered that
loses a capped resistance, an attribute the gear or gems need, Spirit, rarity below --rarity (or what it is now), chaos resistance
below --chaos (or now) or mana that lasted, give or take 5% of what it spends. A build that already runs dry keeps what mana it gets
back; a skill that comes to cost more is shown.

What the player owns (owned.py) is tried too, at a price of 0. Any other price is a saved one, with what it is for, or "unknown". It never searches the trade site. The rares are ones to look for or craft
(craft.py), not listings. It sees only what PoB counts, and it doesn't touch gems, supports, flasks, charms, jewels with a radius
or which passives are taken (tree_weights.py does those). A unique worn for something PoB doesn't show belongs in --keep.
"""
from __future__ import annotations

import argparse
import itertools
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parent.parent))
import affix_check  # noqa: E402
import db  # noqa: E402
import gear_search as gs  # noqa: E402
import listings  # noqa: E402
import make_build  # noqa: E402
import mana_fix  # noqa: E402
import obtainable  # noqa: E402
import owned  # noqa: E402
import skill_test  # noqa: E402
import tree_path  # noqa: E402
from harness.components import market  # noqa: E402
from pob_headless import PobError  # noqa: E402

LEFT_ALONE = re.compile(r"Flask|Charm")
DERIVED = re.compile(r"(Unique ID|Prefix|Suffix|Crafted|Evasion|Armour|Energy Shield|Runic Ward|LevelReq):")   # PoB works these out again
SCREEN = 10        # modifiers of a slot, and corruption enchantments, that are tried in every place
LEADS = 6          # changes that break something and get others fitted beside them
REPAIRS = 7        # at most this many modifiers changed for one of those
MENDS = {"resistance": r"Resistance", "rarity": r"Rarity of Items", "str": r"to Strength|all Attributes", "dex": r"to Dexterity|all Attributes",
         "int": r"to Intelligence|all Attributes", "Spirit": r"Spirit", "life recovery": r"Life Regen|Leech|Life per", "mana": r"Mana"}   # what breaks: the lines that mend it
A_LINE = {"fire_res": 38, "cold_res": 38, "lightning_res": 38, "chaos_res": 22, "rarity": 17, "str": 30, "dex": 30, "int": 30}         # about what one modifier gives
LINE = 0.2         # the gain one more modifier in the wrong place costs, while choosing what to change next
SETS = 60          # sets of changes measured for a plan with a budget; the rest are left on the sum of what each gains alone
SOCKETED = ("runes", "soul-cores", "idols", "abyssal-bones")
EMOTION = re.compile(r"liquid-emotions/(?:diluted |concentrated |potent )?liquid \w+")   # the Ancient ones anoint nothing in a recipe
PER_SLOT = 3       # single changes shown for one slot
WORTH = 0.003      # as in gear_search.py
NEARLY = 0.05      # of the mana spent: a build this close to lasting is judged as one that lasts
RES = (("fire", "fire_res"), ("cold", "cold_res"), ("lightning", "lightning_res"))
ATTRS = {"Strength": "str", "Dexterity": "dex", "Intelligence": "int"}


# --- item texts -----------------------------------------------------------------
def split(raw: str) -> tuple[list[str], list[str], list[str]]:
    """(the lines above "Implicits:", the implicits with runes and enchantments, the modifiers)."""
    lines = [x.strip() for x in raw.strip().split("\n") if x.strip()]
    at = next((i for i, x in enumerate(lines) if x.startswith("Implicits:")), None)
    if at is None:
        return lines, [], []
    n = int(lines[at].split(":")[1])
    return [x for x in lines[:at] if not DERIVED.match(x)], lines[at + 1:at + 1 + n], lines[at + 1 + n:]


def join(head: list[str], implicits: list[str], mods: list[str]) -> str:
    return "\n".join([*head, f"Implicits: {len(implicits)}", *implicits, *mods])


def class_of(base: str) -> str:
    return owned.bases().get(base, "")


def base_of(raw: str) -> str:
    lines = raw.strip().split("\n")
    return lines[2].strip() if len(lines) > 2 else ""


def with_mod(raw: str, mod: dict, places: list[int]) -> str:
    """The item with this modifier where the lines numbered in places were ([] adds it)."""
    head, implicits, body = split(raw)
    head = [re.sub(r"\d+", str(max(int(x.split(":")[1]), mod["ilvl"])), x) if x.startswith("Item Level:") else x for x in head]
    return join(head, implicits, [x for i, x in enumerate(body) if i not in places] + mana_fix.middle(mod["text"]).split("\n"))


def corrupted(raw: str, text: str) -> str:
    head, implicits, body = split(raw)
    return join(head, ["{enchant}" + x for x in mana_fix.middle(text).split("\n")] + implicits, [*body, "Corrupted"])


def anointed(raw: str, passive: str) -> str:
    head, implicits, body = split(raw)
    return join(head, ["{enchant}Allocates " + passive] + [x for x in implicits if "Allocates " not in x], body)


def runed(raw: str, runes: list[str], lines: list[str]) -> str:
    """The item with these runes, whose own lines PoB gave."""
    head, implicits, body = split(raw)
    return join([x for x in head if not x.startswith("Rune:")] + [f"Rune: {r}" for r in runes], lines + [x for x in implicits if "{rune}" not in x], body)


def affixes(raw: str) -> list[tuple[list[int], str]]:
    """(line numbers in the body, text) of each modifier of a rare."""
    _, _, body = split(raw)
    pools = [p for p in obtainable.bases().get(base_of(raw), []) if p]
    pairs = affix_check.body_of(body)
    where = [next(i for i, x in enumerate(body) if x is line) for line, _ in pairs]
    return [([where[i] for i in lines], text) for lines, _, _, text, _ in affix_check.affixes(pairs, pools, raw)]


@lru_cache(None)
def faults(raw: str) -> int:
    return sum(level == "FAIL" for level, _ in affix_check.check_item(raw))


@lru_cache(None)
def enchantments() -> dict[str, list[dict]]:
    """The corruption enchantments each pool can get, every one as likely as the next."""
    out: dict[str, list[dict]] = {}
    for m in db.where(gs.ROOT / "data/item-mods/mods.jsonl", generation_type="corrupted"):
        if m["domain"] in ("item", "misc"):
            for pool in m["pools"] or []:
                out.setdefault(pool, []).append(m)
    return out


# --- a change --------------------------------------------------------------------
class Step:
    """One thing to do: new texts for slots, or attribute passives to turn."""

    def __init__(self, kind: str, slot: str, says: str, items: dict[str, str] | None = None, attributes: tuple = (), name: str = ""):
        self.kind, self.slot, self.says, self.items, self.attributes, self.name = kind, slot, says, items or {}, attributes, name

    @property
    def gives(self) -> str:
        """What it adds, wherever it goes."""
        return re.split(r" in (?:place of|a free place)", self.says)[0]

    def clashes(self, other: Step) -> bool:
        return bool(set(self.items) & set(other.items)) or bool(self.attributes and other.attributes)


def changes(steps: list[Step]) -> dict:
    items = {s: raw for step in steps for s, raw in step.items.items()}
    picks = [{"id": i, "to": to} for step in steps for i, to in step.attributes]
    return {**({"items": [{"slot": s, "raw": r} for s, r in items.items()]} if items else {}), **({"attributes": picks} if picks else {})}


def turned(rows: list[tuple[int, str, str]]) -> str:
    return "; ".join(f"{n} attribute passive{'s' * (n > 1)} from {a} to {b}" for n, a, b in rows)


def broken(m: dict | None, was: dict, need: dict) -> list[str]:
    """What the build kept before the change and doesn't after it."""
    if not m or m["dps"] <= 0:
        return ["it can't use its skill"]
    out = [f"{n} resistance {m[k]:.0f}%" for n, k in RES if m[k] < min(75, was[k])]
    out += [f"chaos resistance {m['chaos_res']:.0f}%"] if m["chaos_res"] < need["chaos"] else []
    out += [f"rarity {m['rarity']:.0f}%"] if round(m["rarity"]) < round(need["rarity"]) else []
    out += [f"{m[a]:.0f} {a} of {m['req_' + a]:.0f}" for a in ATTRS.values() if m[a] < m["req_" + a] and m[a] - m["req_" + a] < was[a] - was["req_" + a]]
    out += [f"Spirit {m['spirit_unreserved']:.0f}"] if m["spirit_unreserved"] < min(0, was["spirit_unreserved"]) else []
    out += ["life recovery"] if gs.recovery(m) < 0.98 * need["recovery"] - 1 else []
    if mana_fix.mana_net(was) >= -NEARLY * was["mana_cost_ps"]:
        short = mana_fix.mana_net(m) < min(0, mana_fix.mana_net(was)) - NEARLY * m["mana_cost_ps"] or mana_fix.life_net(was) >= 0 > mana_fix.life_net(m)
    else:   # it runs dry already: a skill that costs more is shown, but no mana is given up
        short = income(m) < (1 - NEARLY) * income(was)
    return out + ([f"mana {mana_fix.mana_net(m):.0f} a second"] if short else [])


def income(m: dict) -> float:
    """Mana back a second, regenerated and leeched."""
    return m["mana_regen"] + m["mana_leech"]


def missing(m: dict, was: dict, need: dict) -> float:
    """How far a build is from what it must keep, in modifiers. Falling a little short still takes a modifier, so it counts as half of one more."""
    floor = {k: min(75, was[k]) for _, k in RES} | {"chaos_res": need["chaos"], "rarity": need["rarity"]} | {a: m["req_" + a] for a in ATTRS.values()}
    return sum(0.5 + (floor[k] - m[k]) / size for k, size in A_LINE.items() if m[k] < floor[k])


def worth(m: dict | None, was: dict) -> float:
    """Damage first, then movement speed and effective life, as gear_search.py weighs them. What it breaks isn't in it."""
    if not m or m["dps"] <= 0:
        return -1e9
    log = mana_fix.math.log
    return log(m["dps"] / was["dps"]) + 0.5 * log(max(m["move"], 0.1) / max(was["move"], 0.1)) + 0.35 * log(max(m["ehp"], 1) / max(was["ehp"], 1))


class Found:
    def __init__(self, steps: list[Step], m: dict, was: dict, need: dict):
        self.steps, self.m, self.worth, self.breaks = steps, m, worth(m, was), broken(m, was, need)


# --- the search -------------------------------------------------------------------
class Upgrades(gs.Search):
    def __init__(self, build: Path, loadout: str, a: argparse.Namespace):
        super().__init__(build, loadout, argparse.Namespace(**{**vars(a), "keep": [f"item: {a.keep}"] if a.keep else [], "ban": [], "goal": None, "hold": [], "aims": None}))
        self.was = self.first
        self.need |= {"rarity": min(a.rarity, self.was["rarity"]), "chaos": min(a.chaos, self.was["chaos_res"])}
        self.raw = {s: w.raw for s, w in self.worn.items()}
        only = {x.strip().lower() for x in (a.slot or "").split(",") if x.strip()}
        if odd := only - {s.lower() for s in self.raw}:
            raise PobError(f"no item in {', '.join(sorted(odd))}. This loadout has: {', '.join(sorted(self.raw))}")
        keep = {x.strip().lower() for x in (a.keep or "").split(",") if x.strip()}
        self.open = [s for s in sorted(self.raw) if not LEFT_ALONE.search(s) and "Radius" not in self.raw[s] and s.lower() not in keep and (not only or s.lower() in only)]
        self.screened: dict[str, list[dict]] = {}
        self.nodes = [n for n in self.pob.view()["nodes"] if n.get("attribute")]
        self.found: list[Found] = []
        self.told_prices = [(words.lower().strip(), float(x)) for words, _, x in (p.rpartition("=") for p in a.price or [])]

    def measure(self, tries: list[list[Step]]) -> list[Found]:
        got = self.w.map([changes(t) for t in tries])
        return [Found(t, m, self.was, self.need) for t, m in zip(tries, got) if m]

    # single changes
    def pool(self, slot: str) -> str | None:
        base = self.gear.bases.get(base_of(self.raw[slot]))
        return base["mod_pool"] if base else None

    def fixed(self, slot: str) -> bool:
        return "Corrupted" in self.raw[slot] or "Mirrored" in self.raw[slot]

    def swaps(self, slot: str, mods: list[dict], on: Step | None = None) -> list[Step]:
        """Each modifier in every place where the item stays one that can exist. on: a step that changed the item already."""
        raw, out = on.items[slot] if on else self.raw[slot], []
        have, level = affixes(raw), faults(raw)
        room = (4 if slot.startswith("Jewel") else 6) - len(have)
        for m in mods:
            says = mana_fix.middle(m["text"]).replace("\n", " / ")
            for lines, text in [([], "")] * (room > 0) + have:
                new = with_mod(raw, m, lines)
                if text != says and faults(new) <= level:
                    out.append(Step("rare", slot, (on.says + "; " if on else "") + says + (f" in place of {text}" if text else " in a free place"), {slot: new}))
        return out

    def screen(self, slot: str) -> list[dict]:
        """The slot's modifiers by what each adds on top of the item (a seventh modifier: only to choose which to try properly)."""
        if slot not in self.screened:
            rows = self.gear.families.get(self.pool(slot) or "", [])
            got = self.w.map([changes([Step("", slot, "", {slot: with_mod(self.raw[slot], m, [])})]) for m in rows])
            self.screened[slot] = [m for _, m in sorted(zip([worth(m, self.was) for m in got], rows), key=lambda r: -r[0])]
        return self.screened[slot]

    def is_rare(self, slot: str) -> bool:
        return self.raw[slot].startswith("Rarity: RARE") and bool(self.gear.families.get(self.pool(slot) or ""))

    def enchants(self, slot: str) -> list[Step]:
        rows = enchantments().get(self.pool(slot) or "", [])
        kinds = len({m["family"] for m in rows})
        return [Step("corruption", slot, f"corrupted with {mana_fix.middle(m['text'])} (1 of {kinds} enchantments it can get)".replace("\n", " / "),
                     {slot: corrupted(self.raw[slot], m["text"])}) for m in rows]

    def rune_steps(self, slot: str) -> list[Step]:
        base, raw = self.gear.bases.get(base_of(self.raw[slot])), self.raw[slot]
        now = re.findall(r"^Rune: (.+)$", raw, re.M)
        if not base or not now:
            return []
        out = []
        for i, old in enumerate(now):
            if old in now[:i]:
                continue   # the same rune in another socket gives the same tries
            once = {gs.limits()[r] for s, text in self.raw.items() for j, r in enumerate(re.findall(r"^Rune: (.+)$", text, re.M)) if r in gs.limits() and (s, j) != (slot, i)}
            for n in gs.rune_names(slot, base):
                if n == old or gs.limits().get(n) in once or not self.cheap("runes", n):
                    continue
                runes = [*now[:i], n, *now[i + 1:]]
                try:
                    lines = [x for x in split(self.pob.item_text(base=base["name"], runes=[r for r in runes if r != "None"])["raw"])[1] if "{rune}" in x]
                except PobError:
                    continue
                out.append(Step("rune", slot, f"{n} in the socket of {old if old != 'None' else 'nothing'}", {slot: runed(raw, runes, lines)}, name=n))
        return out

    def anoints(self) -> list[Step]:
        if "Amulet" not in self.open or self.fixed("Amulet"):
            return []
        nodes, taken = make_build.tree_data()["nodes"], {n["name"] for n in self.pob.view()["nodes"]}
        names = {nodes[i]["name"] for i in tree_path.main_graph(nodes) if nodes[i].get("isNotable")}
        return [Step("anoint", "Amulet", f"anointed with {n}", {"Amulet": anointed(self.raw["Amulet"], n)}, name=n)
                for n in sorted(names & set(obtainable.allowed("notables")) - taken)]

    def unique_steps(self) -> list[Step]:
        types = {i["slot"]: i["type"] for i in self.pob.view()["items"]}
        out = []
        for name, plain, kind in skill_test.uniques():
            if (mine := owned.unique(name)) and "pob" in mine:
                continue   # owned_steps() tries that very copy
            for slot in (plain, plain + " Swap"):
                if slot not in self.open or name.lower() in " ".join(self.raw.values()).lower():
                    continue
                swap = " Swap" if slot.endswith(" Swap") else ""
                hands = {"Weapon 1": "", "Weapon 2": "", **{s.removesuffix(" Swap"): t for s, t in types.items() if s.endswith("Swap") == bool(swap) or "Weapon" not in s}}
                try:
                    items = {c["slot"] + (swap if "Weapon" in c["slot"] else ""): c["raw"] for c in skill_test.put_on(self.pob, name, plain, kind, hands)}
                except PobError:
                    continue
                if items and self.cheap_unique(name):
                    emptied = [s for s, raw in items.items() if not raw and self.raw.get(s)]
                    worn = self.raw[slot].strip().split("\n")
                    says = name + (f" in place of {worn[1].strip()}" if "UNIQUE" in worn[0] else "") + (f", with {' and '.join(emptied)} empty" if emptied else "")
                    lost = [r for r in re.findall(r"^Rune: (.+)$", self.raw[slot], re.M) if r != "None"]
                    says += f" (counted without runes; {', '.join(lost)} goes)" if lost else ""
                    out.append(Step("unique", slot, says, items, name=name))
        return out

    def owned_steps(self) -> list[Step]:
        """What the player owns (owned.py), in the slots it goes in, with its own rolls and its own runes."""
        types = {i["slot"]: i["type"] for i in self.pob.view()["items"]}
        worn = " ".join(raw.split("\n")[1] for raw in self.raw.values() if "\n" in raw).lower()
        out = []
        for x in owned.everything():
            if "pob" not in x or x["rarity"] not in ("rare", "unique") or x["name"].lower() in worn:
                continue
            for slot in owned.slots(x["base"], x["item_class"]):
                if slot not in self.open:
                    continue
                kind, other = class_of(x["base"]), types.get("Weapon 2", "")
                items = {slot: x["pob"]}
                if slot == "Weapon 2" and types.get("Weapon 1") in skill_test.TWO_HANDS and not (types["Weapon 1"] == "Bow" and kind == "Quivers"):
                    continue
                if slot == "Weapon 1" and other and kind in skill_test.TWO_HANDS and not (kind == "Bows" and other == "Quiver"):
                    items["Weapon 2"] = ""
                old = self.raw[slot].strip().split("\n")
                says = f"{x['name']}, {x['base']} (yours)" + (f" in place of {old[1].strip()}" if len(old) > 1 else "") + (", with Weapon 2 empty" if "Weapon 2" in items and slot != "Weapon 2" else "")
                out.append(Step("owned", slot, says, items, name=owned.says(x)))
        return out

    def turns(self, m: dict) -> list[Step]:
        """Attribute passives turned from one that has some to spare to another: as many as it can spare."""
        out = []
        for a, ka in ATTRS.items():
            mine = [n["id"] for n in self.nodes if n["name"] == a]
            n = min(int((m[ka] - m["req_" + ka]) // 5), len(mine))
            out += [Step("attributes", "Tree", turned([(n, a, b)]), attributes=tuple((i, b) for i in mine[:n])) for b in ATTRS if b != a and n > 0]
        return out

    def level_out(self, m: dict) -> Step | None:
        """The attribute passives to turn so that no attribute is short, as far as the others can spare."""
        left = {a: [n["id"] for n in self.nodes if n["name"] == a] for a in ATTRS}
        spare = {a: min(max(0, int((m[k] - m["req_" + k]) // 5)), len(left[a])) for a, k in ATTRS.items()}
        picks, says = [], []
        for b, k in ATTRS.items():
            short = max(0, -int((m[k] - m["req_" + k]) // 5))
            for a in sorted(ATTRS, key=lambda a: -spare[a]):
                n = min(short, spare[a]) if a != b else 0
                if n:
                    picks += [(left[a].pop(), b) for _ in range(n)]
                    says.append((n, a, b))
                    short, spare[a] = short - n, spare[a] - n
        return Step("attributes", "Tree", turned(says), attributes=tuple(picks)) if picks else None

    def singles(self) -> None:
        steps = [*self.anoints(), *self.unique_steps(), *self.owned_steps(), *self.turns(self.was)]
        for slot in self.open:
            if not self.fixed(slot):
                steps += self.enchants(slot) + self.rune_steps(slot) + (self.swaps(slot, self.screen(slot)[:SCREEN]) if self.is_rare(slot) else [])
        self.all_runes = [s for s in steps if s.kind == "rune"]
        self.found = self.measure([[s] for s in steps])

    # changes that need others
    def repair(self, lead: Found, priced: bool = False) -> Found | None:
        """Other changes that give back what the lead breaks: attribute passives first, then one modifier at a time where it costs least.
        priced: with runes that have a price instead of modifiers, for a plan with a budget."""
        def score(f: Found) -> float:
            return f.worth - LINE * missing(f.m, self.was, self.need)

        now, first = lead, lead.steps[0]
        for _ in range(REPAIRS):
            if not now.breaks or self.late:
                break
            if not any(s.attributes for s in now.steps) and (step := self.level_out(now.m)):
                got = self.measure([[*now.steps, step]])
            else:
                mends = re.compile("|".join(p for k, p in MENDS.items() if any(k in x for x in now.breaks)) or "$^", re.I)
                tries = []
                if priced:
                    used = {x for s in now.steps for x in s.items}
                    tries = [[*now.steps, s] for s in self.all_runes if s.slot not in used and mends.search("\n".join(split(s.items[s.slot])[1])) and self.cost(s)[0] is not None]
                for slot in self.open if not priced else []:
                    if self.is_rare(slot) and not self.fixed(slot) and slot not in first.items:
                        on = next((s for s in now.steps if slot in s.items), None)
                        tries += [[*(s for s in now.steps if s is not on), s] for s in self.swaps(slot, [m for m in self.gear.families[self.pool(slot)] if mends.search(m["text"])], on)]
                got = self.measure(tries)
            best = max(got, key=score, default=None)
            if not best or score(best) <= score(now):
                return None   # what mends it costs more than it gives
            now = best
        return None if now.breaks else now

    def groups(self, priced: bool = False) -> list[Found]:
        """What each change that breaks something comes to with the others it needs, if that beats the slot's own best."""
        alone: dict[str, float] = {}
        for f in self.found:
            if not f.breaks:
                alone[f.steps[0].slot] = max(alone.get(f.steps[0].slot, 0.0), f.worth)
        leads = sorted((f for f in self.found if f.breaks and (not priced or self.cost(f.steps[0])[0] is not None) and f.worth > alone.get(f.steps[0].slot, 0.0) + WORTH and f.m["dps"] > self.was["dps"]), key=lambda f: -f.worth)
        out, seen = [], set()
        for f in leads:
            key = (f.steps[0].slot, f.steps[0].name or f.steps[0].gives)
            if key in seen or len(seen) >= LEADS or self.late:
                continue
            seen.add(key)
            if (made := self.repair(f, priced)) and made.worth > WORTH:
                out.append(made)
        return sorted(out, key=lambda f: -f.worth)

    def order(self, options: list[Found], steps: int) -> list[Found]:
        """The best options one after another, each measured on top of those before it."""
        taken: list[Found] = []
        for _ in range(steps):
            have = [s for f in taken for s in f.steps]
            free = [o for o in options if not any(a.clashes(b) for a in o.steps for b in have)]
            got = [f for f in self.measure([[*have, *o.steps] for o in free]) if not f.breaks]
            best = max(got, key=lambda f: f.worth, default=None)
            if not best or best.worth <= (taken[-1].worth if taken else 0) + WORTH:
                break
            best.steps = best.steps[len(have):]
            taken.append(best)
        return taken

    def ranked(self) -> list[Found]:
        """The best single changes that break nothing: at most PER_SLOT a slot, one for each new modifier."""
        out, count, seen = [], {}, set()
        for f in sorted((f for f in self.found if not f.breaks and f.worth > WORTH), key=lambda f: -f.worth):
            s = f.steps[0]
            key = (s.slot, s.gives)
            if key not in seen and count.get((s.slot, s.kind), 0) < PER_SLOT:
                seen.add(key)
                count[s.slot, s.kind] = count.get((s.slot, s.kind), 0) + 1
                out.append(f)
        return out

    # a plan for a budget
    def bill(self, f: Found | list[Step]) -> float | None:
        """What the steps cost together, or None when one has no price."""
        costs = [self.cost(s)[0] for s in (f.steps if isinstance(f, Found) else f)]
        return None if None in costs else sum(costs)

    def priced(self, groups: list[Found], budget: float) -> list[Found]:
        """Every change that helps, breaks nothing and can be paid; not one that another for the same slots beats for less."""
        rows = [(self.bill(f), f) for f in [f for f in self.found if not f.breaks and f.worth > WORTH] + groups]
        rows = sorted(((c, f) for c, f in rows if c is not None and c <= budget), key=lambda r: (r[0], -r[1].worth))
        out: list[Found] = []
        for _, f in rows:
            slots = self.touched(f)
            if not any(self.touched(o) <= slots and o.worth >= f.worth for o in out):
                out.append(f)
        return out

    @staticmethod
    def touched(f: Found) -> frozenset:
        return frozenset(x for s in f.steps for x in ([*s.items] or ["Tree"]))

    def together(self, sets: list[list[Found]]) -> list[tuple[list[Found], Found]]:
        """Each set of options with what it measures, without those that break something."""
        return [(c, f) for c, f in zip(sets, self.tried([[s for o in c for s in o.steps] for c in sets])) if f and not f.breaks]

    def tried(self, tries: list[list[Step]]) -> list[Found | None]:
        return [Found(t, m, self.was, self.need) if m else None for t, m in zip(tries, self.w.map([changes(t) for t in tries]))]

    def plan(self, options: list[Found], budget: float) -> tuple[list[Found], Found | None]:
        """The set of options that measures best for the money. First by the sum of what each gains alone, the best SETS of those
        measured; then one more, or one in the place of another, as long as that measures better."""
        sets: list[list[Found]] = [[]]
        for o in sorted(options, key=lambda f: -f.worth):
            more = [[*c, o] for c in sets if self.fits([*c, o], budget)]
            sets = sorted(sets + more, key=lambda c: -sum(f.worth for f in c))[:50 * SETS]
        got = self.together([c for c in sets if c][:SETS] + [c for c in (self.shopping(options, budget, by_price=x) for x in (False, True)) if c])
        best = max(got, key=lambda r: r[1].worth, default=([], None))
        while best[1] and not self.late:
            has = best[0]
            nexts = [[*(x for x in has if x is not out), o] for o in options if o not in has for out in [None, *has]]
            better = max(self.together([c for c in nexts if self.fits(c, budget)]), key=lambda r: r[1].worth, default=best)
            if better[1].worth <= best[1].worth + 1e-6:
                break
            best = better
        return best

    def fits(self, c: list[Found], budget: float) -> bool:
        return sum(self.bill(o) for o in c) <= budget + 1e-9 and not any(a.clashes(b) for x, y in itertools.combinations(c, 2) for a in x.steps for b in y.steps)

    def shopping(self, options: list[Found], budget: float, by_price: bool = False) -> list[Found]:
        """Without a plan: the change that adds most now (or most for its price), bought again and again until the money is gone."""
        have: list[Found] = []
        worth_now = 0.0
        while True:
            got = [(c, f) for c, f in self.together([[*have, o] for o in options if o not in have and self.fits([*have, o], budget)]) if f.worth > worth_now + WORTH]
            if not got:
                return have
            have, f = max(got, key=lambda r: (r[1].worth - worth_now) / (self.bill(r[0][-1]) + 0.01) if by_price else r[1].worth)
            worth_now = f.worth

    def in_order(self, chosen: list[Found]) -> list[Found]:
        """The plan's options with the most gain for the money first, each measured on top of those before."""
        out, have, left, worth_now = [], [], list(chosen), 0.0
        while left:
            got = [(o, f) for o, f in zip(left, self.tried([[*have, *o.steps] for o in left])) if f]
            o, f = max(got, key=lambda r: (not r[1].breaks, (r[1].worth - worth_now) / (self.bill(r[0]) + 0.01)))
            left.remove(o)
            have, worth_now, f.steps = f.steps, f.worth, o.steps
            out.append(f)
        return out

    # prices
    def price(self, s: Step) -> str:
        return self.cost(s)[1]

    def cost(self, s: Step) -> tuple[float | None, str]:
        """(divines or None, the same in words with where it comes from)."""
        for words, x in self.told_prices:
            if words in f"{s.slot}: {s.says}".lower():
                return x, f"{x:.3g} div (--price)"
        if s.kind == "attributes":
            return 0.0, "the gold to change them"
        if s.kind == "owned":
            return 0.0, "0, " + s.name
        if s.kind == "unique":
            paid = obtainable.dearest(self.book, s.name)
            if paid and paid[1].startswith("owned"):
                return 0.0, f"0, {paid[1]}"
            return (paid[0], f"{paid[0]:.3g} div ({paid[1]}, any roll)") if paid else (None, "unknown")
        if s.kind == "rune":
            return self.saved(next((k for k in self.book.rows if k.split("/")[0] in SOCKETED and k.endswith("/" + s.name.lower())), None))
        if s.kind == "anoint":
            rows = [self.saved(next((k for k in self.book.rows if EMOTION.fullmatch(k) and k.endswith(" " + e.lower())), None)) for e in recipes().get(s.name, [])]
            if not rows or any(x is None for x, _ in rows):
                return None, "unknown"
            return sum(x for x, _ in rows), f"{sum(x for x, _ in rows):.3g} div for {', '.join(recipes()[s.name])}"
        return rare_price(next(iter(s.items.values()))) if s.kind == "rare" else (None, "unknown")

    def saved(self, key: str | None) -> tuple[float | None, str]:
        if not key:
            return None, "unknown"
        row = self.book.rows[key]
        return (x := self.book.price(row["key"])), f"{x:.3g} div ({row['time']:%Y-%m-%d})"


@lru_cache(None)
def recipes() -> dict[str, list[str]]:
    """The emotions that anoint each passive."""
    return {r["name"]: r["anoint"] for r in db.rows(gs.ROOT / "data/passives-1_0/passives.jsonl") if r.get("anoint")}


@lru_cache(None)
def rare_price(raw: str) -> tuple[float | None, str]:
    """What saved listings with these modifiers ask, or unknown."""
    head, _, body = split(raw)
    try:
        said = market.said(listings.cmd_value, base=base_of(raw), mod=[re.sub(r"\{[^}]*\}", "", x) for x in body], item=None, must=[], max_age=market.LISTING_HOURS, show=0)
    except SystemExit:
        return None, "unknown"
    got = market.valuation(said)
    return (got["median_ask"], f"about {got['median_ask']:.3g} div ({got['confidence']} confidence, {got['strong_matches']} saved listings)") if got else (None, "unknown")


# --- saying it ---------------------------------------------------------------------
def percent(new: float, old: float) -> str:
    return f"{100 * (new / old - 1):+.1f}%" if old else "?"


def told(f: Found, was: dict, u: Upgrades) -> str:
    m = f.m
    extra = [f"movement speed {100 * (m['move'] - was['move']):+.0f} points"] if abs(m["move"] - was["move"]) > 0.005 else []
    extra += [f"chaos resistance {was['chaos_res']:.0f}% to {m['chaos_res']:.0f}%"] if abs(m["chaos_res"] - was["chaos_res"]) >= 5 else []
    extra += [f"mana {mana_fix.mana_net(was):.0f} to {mana_fix.mana_net(m):.0f} a second"] if mana_fix.mana_net(m) < min(0, mana_fix.mana_net(was) - 1) else []
    lines = [f"DPS {percent(m['dps'], was['dps'])}, effective life {percent(m['ehp'], was['ehp'])}" + "".join(f", {x}" for x in extra)]
    return "\n".join([lines[0], *(f"     {s.slot}: {s.says}. Price: {u.price(s)}" for s in f.steps)])


def as_json(f: Found, u: Upgrades) -> dict:
    return {"dps": f.m["dps"], "ehp": f.m["ehp"], "worth": round(f.worth, 4),
            "changes": [{"kind": s.kind, "slot": s.slot, "what": s.says, "price": u.price(s), "items": s.items, "attributes": [list(x) for x in s.attributes]} for s in f.steps]}


def gem_name(group: dict) -> str:
    first = group["gems"][0]
    return first if isinstance(first, str) else first["name"]


def as_plan(order: list[Found], simple: tuple | None, u: Upgrades) -> dict:
    if u.a.budget is None:
        return {}
    return {"budget": u.a.budget, "spent": round(sum(u.bill(f) for f in order), 3),
            "one_at_a_time": {"dps": simple[1].m["dps"], "worth": round(simple[1].worth, 4), "spent": round(sum(u.bill(f) for f in simple[0]), 3)} if simple else None}


def write(build: Path, loadout: str, steps: list[Step], out: Path) -> dict:
    """The build with these steps in this loadout, and PoB's numbers for the written file."""
    plan = make_build.plan_of(build)
    x = next(p for p in plan["loadouts"] if p["name"] == loadout)
    for step in steps:
        for slot, raw in step.items.items():
            # A skill the old item gave goes with it, unless the new one gives it too.
            x["skills"] = [g for g in x["skills"] if g.get("from") != slot or gem_name(g).lower() in raw.lower()]
            where, key = (x["jewels"], slot.split()[1]) if slot.startswith("Jewel ") else (x["items"], slot)
            if raw:
                where[key] = raw
            else:
                where.pop(key, None)
        for node, to in step.attributes:
            for ids in x["attributes"].values():
                if node in ids:
                    ids.remove(node)
            x["attributes"].setdefault(ATTRS[to], []).append(node)
    rows, _ = make_build.make(plan, out)
    return next(r for r in rows if r["loadout"] == loadout)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout", required=True)
    ap.add_argument("--slot", help='only these slots, with commas between: "Amulet,Gloves"')
    ap.add_argument("--keep", help="slots to leave as they are")
    ap.add_argument("--steps", type=int, default=5, help="how long the buying order may get")
    ap.add_argument("--ilvl", type=int, default=82)
    ap.add_argument("--rarity", type=int, default=100)
    ap.add_argument("--chaos", type=int, default=50)
    ap.add_argument("--max-divines", type=float, default=100, help="dearest unique or rune, by saved prices; one without a price is shown as unknown")
    ap.add_argument("--budget", type=float, help="divines: plan the best set of changes for that money")
    ap.add_argument("--price", action="append", help='what a change costs that has no saved price: "Amulet: +3 to Level=12"')
    ap.add_argument("--minutes", type=float, default=4)
    ap.add_argument("--show", type=int, default=12)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("-o", "--out", type=Path, help="save the build with the buying order applied")
    a = ap.parse_args()
    a.quick = a.no_corrupted = False
    a.two_rings = True  # it starts from what the character wears; Kalandra's Touch is one of the uniques it tries
    a.life, a.mana = 0, "endless"  # what the build has now is the measure here, not gear_search's own goals
    if a.budget is not None:
        a.max_divines = min(a.max_divines, a.budget)
    if any(not re.fullmatch(r".+=\s*\d+(\.\d+)?\s*", p) for p in a.price or []):
        print('--price takes words of the change, "=" and divines: "Amulet: +3 to Level=12"', file=sys.stderr)
        return 2
    if a.out and a.out.exists():
        print(f"{a.out} exists already. Give another name: this never writes over a build.", file=sys.stderr)
        return 2
    try:
        u = Upgrades(a.build, a.loadout, a)
    except (PobError, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    try:
        u.singles()
        ranked, groups = u.ranked(), u.groups()
        simple, options = None, []
        if a.budget is None:
            order = u.order(ranked + groups, a.steps)
        else:
            options = u.priced(groups + u.groups(priced=True), a.budget)
            order = u.in_order(u.plan(options, a.budget)[0])
            bought = u.shopping([o for o in options if len(o.steps) == 1], a.budget)
            simple = (bought, u.together([bought])[0][1]) if bought else None
        made, cant = None, "Nothing to save."
        if a.out and order:
            try:
                made = write(a.build, a.loadout, [s for f in order for s in f.steps], a.out)
            except make_build.BadPlan as e:
                cant = f"Not saved: {e}. --json gives the texts of the new items."
        was = u.was
        if a.json:
            print(json.dumps({"loadout": a.loadout, "dps": was["dps"], "ehp": was["ehp"], "singles": [as_json(f, u) for f in ranked[:a.show]],
                              "groups": [as_json(f, u) for f in groups], "order": [as_json(f, u) for f in order], **as_plan(order, simple, u), "tries": u.w.checks}, indent=1))
            return 0
        print(f"{a.loadout}: {was['dps']:,.0f} Full DPS, {was['ehp']:,.0f} effective life" + (f". Already short of: {', '.join(x)}" if (x := gs.lacks(was, u.need)) else ""))
        print("\nOne change each, nothing else touched:")
        for i, f in enumerate(ranked[:a.show], 1):
            print(f"{i:3}. {told(f, was, u)}")
        if not ranked:
            print("  none that helps")
        print("\nWorth more, but only with other changes beside it:")
        for i, f in enumerate(groups[:4], 1):
            print(f"{i:3}. {told(f, was, u)}")
        if not groups:
            print("  none found" + (" in the time (--minutes)" if u.late else ""))
        if a.budget is None:
            print("\nTogether, in the order to get them (numbers add up from the top):")
        else:
            print(f"\nThe plan for {a.budget:g} div: spends {sum(u.bill(f) for f in order):.3g} div on the best of {len(options)} changes with a price, most gain for the money first (numbers add up from the top):")
        for i, f in enumerate(order, 1):
            print(f"{i:3}. {told(f, was, u)}")
        if a.budget is not None:
            if not order:
                print("  nothing with a known price helps for that money")
            elif simple:
                print(f"Buying the best single change you can pay, again and again: DPS {percent(simple[1].m['dps'], was['dps'])}, effective life {percent(simple[1].m['ehp'], was['ehp'])} for {sum(u.bill(f) for f in simple[0]):.3g} div")
            print("What would help but has no saved price is in the lists above: give it one with --price to have it weighed.")
        if made and abs(made["dps"] - order[-1].m["dps"]) > 0.005 * made["dps"]:
            print(f"WARNING: the written file shows {made['dps']:,.0f} Full DPS, not {order[-1].m['dps']:,.0f}: something of this build can't be written as a plan (make_build.py --from says what)")
        if a.out:
            print(f"\nSaved {a.out}" if made else "\n" + cant)
        print(f"\n{u.w.checks:,} tries, PoB's numbers. Rares are middle rolls at item level {a.ilvl}: what to look for, not a listing. \"unknown\" means no saved price fits; don't guess one.")
        return 0 if made or not (a.out and order) else 1
    finally:
        u.w.close()


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
