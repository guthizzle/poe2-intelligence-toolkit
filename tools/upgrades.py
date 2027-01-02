#!/usr/bin/env python3
"""What to improve next on a loadout: every legal single change ranked, changes that need others beside them, and a buying order.

  python tools/upgrades.py build.xml --loadout "Tiers 11-15 (lvl 86)"
  python tools/upgrades.py build.xml --loadout "..." --slot Amulet,Gloves --max-divines 20 --steps 3 -o better.xml
  python tools/upgrades.py build.xml --loadout "..." --budget 20 --price "Amulet: +3 to Level=12" -o better.xml

--listed looks at real pieces instead: the saved listings of the last day that do most worn together, over all slots (--slot: these) and within
--budget for the whole set (tools/listed_set.py).

gear_search.py makes a whole new set of gear. This keeps yours and says what each change is worth:

- another modifier on a rare or a plain jewel, in the place of the one that is missed least (or in a free place)
- a corruption enchantment, a rune, the amulet's passive, a unique
- a support in the place of another, or one more, on the skills that count in Full DPS
- a notable with the passives that lead to it, for as many of the passives that do least
- a weapon in an empty weapon swap for the skill it grants (Sigil of Power)
- attribute passives that give another attribute, where the build has some to spare

--kinds rare,support,... tries only those.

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

A unique is not offered away when it has a line that PoB can't read or that moves no number: PoB can't say what it is worn for. Those are
listed with the line; --replace "Ring 1" tries them anyway.

--corruptions "Weapon 1" compares every enchantment a corruption can put on the item worn there, a unique too, corrupted already or not: what each does,
the best first, and what the one it has now is worth. Corrupting is a gamble: this says which outcome to buy, not what a Vaal Orb brings.

--target finished.xml [--target-loadout "..."] doesn't search: it puts everything that build has and this one lacks (items, jewels, gems,
passives) in the order to get it, so that no step loses what the build must keep.

What the player owns (owned.py) is tried too, at a price of 0. Any other price is a saved one, with what it is for, or "unknown". It never searches the trade site. The rares are ones to look for or craft
(craft.py), not listings. --reckon says what item_value.py makes of those in the buying order that no saved listing is like: rough, so
--budget doesn't count it as a price.
It sees only what PoB counts (--average counts a fight instead), and it doesn't touch flasks, charms, keystones or jewels with a radius.
For a whole new tree use tree_weights.py, for more Spirit spirit_setups.py. --keep, --ban, --goal and --hold: tools/aims.py.
"""
from __future__ import annotations

import argparse
import copy
import itertools
import json
import re
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parent.parent))
import affix_check  # noqa: E402
import aims  # noqa: E402
import db  # noqa: E402
import fight_average  # noqa: E402
import gear_search as gs  # noqa: E402
import gear_tune  # noqa: E402
import listing_value  # noqa: E402
import listings  # noqa: E402
import make_build  # noqa: E402
import mana_fix  # noqa: E402
import obtainable  # noqa: E402
import owned  # noqa: E402
import prices  # noqa: E402
import skill_test  # noqa: E402
import support_check  # noqa: E402
import tree_path  # noqa: E402
import try_out  # noqa: E402
from harness.components import market  # noqa: E402
from harness.core import Problem  # noqa: E402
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
DAY = re.compile(r"\d{4}-\d\d-\d\d")   # when a price in words was asked
EMOTION = re.compile(r"liquid-emotions/(?:diluted |concentrated |potent )?liquid \w+")   # the Ancient ones anoint nothing in a recipe
KINDS = ("rare", "corruption", "rune", "anoint", "unique", "owned", "support", "passive", "swap", "attributes")
SUPPORTS = 15      # supports of a skill that are tried in every place
REACH = 5          # passives at most to a notable
GIVE_BACK = 10     # passives that can be given back for others
HARMLESS = re.compile(r"Light Radius|Attribute Requirements|^Has \d+ Charm|Charm Slot|^Corrupted|^Grants Skill|Stun Threshold", re.I)   # moves no number and nobody wears a unique for it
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

    def __init__(self, kind: str, slot: str, says: str, items: dict[str, str] | None = None, attributes: tuple = (), name: str = "",
                 gems: dict[tuple[int, int], str] | None = None, take: tuple = (), tree: Leaves | None = None,
                 price: tuple[float, str] | None = None):
        self.kind, self.slot, self.says, self.items, self.attributes, self.name = kind, slot, says, items or {}, attributes, name
        self.price = price      # of a listing: (divines, what it asks and when that was seen)
        self.gems, self.take, self.tree = gems or {}, take, tree   # gems: {(group, place): name}; take: passives, paid with those that do least

    @property
    def gives(self) -> str:
        """What it adds, wherever it goes."""
        return re.split(r" in (?:place of|a free place)", self.says)[0]

    def clashes(self, other: Step) -> bool:
        return bool(set(self.items) & set(other.items)) or bool(self.attributes and other.attributes) or bool(set(self.take) & set(other.take)) \
            or bool({g for g, _ in self.gems} & {g for g, _ in other.gems}) and (bool(set(self.gems) & set(other.gems)) or family(self.name) == family(other.name))


def family(gem: str) -> str:
    return re.sub(r" (I|II|III|IV|V)$", "", gem)


class Leaves:
    """The passives of the tree in the order to give them back: at each step the end of a branch that does least."""

    def __init__(self, graph: dict[int, set[int]], start: int, taken: set[int], order: list[int]):
        self.graph, self.start, self.taken, self.order = graph, start, taken, order
        self.loose = taken - self.reached(taken)   # what a jewel or an ascendancy joins in its own way

    def reached(self, tree: set[int]) -> set[int]:
        found, todo = {self.start}, [self.start]
        while todo:
            todo += (fresh := (self.graph.get(todo.pop(), set()) & tree) - found)
            found |= fresh
        return found

    def whole(self, tree: set[int]) -> bool:
        return tree - self.loose <= self.reached(tree)

    def given_back(self, take: set[int]) -> list[int] | None:
        """As many passives as are taken, and what is left still hangs together. None when there aren't enough."""
        out: list[int] = []
        for i in self.order:
            if len(out) == len(take):
                break
            if self.whole((self.taken | take) - {*out, i}):
                out.append(i)
        return out if len(out) == len(take) else None


def points(steps: list[Step]) -> tuple[set[int], list[int]]:
    """(passives taken, passives given back) by these steps together."""
    take = {i for s in steps for i in s.take}
    tree = next((s.tree for s in steps if s.tree), None)
    back = tree.given_back(take) if tree else []
    if back is None:
        raise ValueError("not enough passives to give back")
    return take, back


def possible(steps: list[Step]) -> bool:
    """Whether the tree has enough passives to give back for all that these steps take."""
    try:
        points(steps)
    except ValueError:
        return False
    return True


def changes(steps: list[Step]) -> dict:
    items = {s: raw for step in steps for s, raw in step.items.items()}
    take, back = points(steps)
    picks = [{"id": i, "to": to} for step in steps for i, to in step.attributes if i not in back]
    gems = [{"group": g, "index": i, "name": n} for step in steps for (g, i), n in step.gems.items()]
    return {**({"items": [{"slot": s, "raw": r} for s, r in items.items()]} if items else {}), **({"attributes": picks} if picks else {}),
            **({"gems": gems} if gems else {}), **({"add": sorted(take), "remove": back} if take else {})}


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
    out += [f"{line} (--hold)" for line, x in m.get("short", {}).items() if x > was.get("short", {}).get(line, 0) + 1e-6]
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
        self.steps, self.m, self.was, self.worth, self.breaks = steps, m, was, worth(m, was), broken(m, was, need)


def leaves(pob, build: Path, loadout: str, run, was: dict, need: dict, kept=lambda i: False, most: int = GIVE_BACK) -> Leaves:
    """What this tree can give back, cheapest first: `most` passives, each the end of a branch. Jewel sockets, keystones, passives of one weapon set
    and those PoB can't count stay, and so does what `kept` says. run: a list of changes to a list of PoB's numbers."""
    nodes, view = make_build.tree_data()["nodes"], pob.view()["nodes"]
    plan = make_build.plan_of(build, loadout)
    graph, start, _, _ = make_build.graphs(nodes, plan["class"], plan["ascendancy"])
    taken = {n["id"] for n in view if n["id"] in graph and not n.get("granted")} | {start}
    stay = {n["id"] for n in view if n.get("weapon_set")} | {i for i in taken if nodes[i].get("isJewelSocket") or nodes[i].get("isKeystone") or nodes[i].get("isFreeAllocate") or kept(i)}
    stay |= {int(n[1]) for u in pob.unread() if u["kind"] == "passive" and (n := re.search(r"\((\d+)\)$", u["where"]))}
    order: list[int] = []
    while len(order) < most:
        left = taken - set(order)
        ends = [i for i in left - stay - {start} if len(graph[i] & left) == 1]
        rows = run([{"remove": [*order, i]} for i in ends])
        if not order:
            stay |= {i for i, m in zip(ends, rows) if m and nodes[i].get("isNotable") and all(m[k] == x for k, x in was.items() if isinstance(x, (int, float)))}
        best = max(((worth(m, was), i) for i, m in zip(ends, rows) if m and i not in stay and not broken(m, was, need)), default=None)
        if not best:
            break
        order.append(best[1])
    return Leaves(graph, start, taken, order)


# --- the search -------------------------------------------------------------------
class Upgrades(gs.Search):
    reckon: frozenset | set = frozenset()   # the rares that item_value.py gives a price: one takes seconds, so only the buying order's

    def __init__(self, build: Path, loadout: str, a: argparse.Namespace):
        super().__init__(build, loadout, a)
        self.was = self.seen([self.first])[0]
        self.need |= {"rarity": min(a.rarity, self.was["rarity"]), "chaos": min(a.chaos, self.was["chaos_res"])}
        self.raw = {s: w.raw for s, w in self.worn.items()}
        only = {x.strip().lower() for x in (a.slot or "").split(",") if x.strip()}
        if odd := only - {s.lower() for s in self.raw}:
            raise PobError(f"no item in {', '.join(sorted(odd))}. This loadout has: {', '.join(sorted(self.raw))}")
        keep = self.aims.slots(self.raw)
        self.kinds = set(KINDS if not a.kinds else [k.strip() for k in a.kinds.split(",")])
        self.only = only
        self.open = [s for s in sorted(self.raw) if not LEFT_ALONE.search(s) and "Radius" not in self.raw[s] and s not in keep and (not only or s.lower() in only)]
        self.groups_now = self.pob.describe()["groups"]
        self.screened: dict[str, list[dict]] = {}
        self.nodes = [n for n in self.pob.view()["nodes"] if n.get("attribute")]
        self.idle: list[str] = []   # supports that move no number, so they stay
        self.found: list[Found] = []
        self.told_prices = [(words.lower().strip(), float(x)) for words, _, x in (p.rpartition("=") for p in a.price or [])]

    def measure(self, tries: list[list[Step]]) -> list[Found]:
        return [f for f in self.tried(tries) if f]

    def seen(self, rows: list[dict | None]) -> list[dict | None]:
        """PoB's numbers with the caller's goal as their DPS, and how far each line of --hold is missed."""
        want = self.need.get("aims")
        return [m and {**gs.aimed(m, self.need), "short": want.short(m) if want else {}} for m in rows]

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
                if lines and any(self.aims.line_stays(slot, x) for x in text.split("\n")) or self.aims.no("modifier", says, slot):
                    continue
                if text != says and faults(new) <= level:
                    out.append(Step("rare", slot, (on.says + "; " if on else "") + says + (f" in place of {text}" if text else " in a free place"), {slot: new}))
        return out

    def screen(self, slot: str) -> list[dict]:
        """The slot's modifiers by what each adds on top of the item (a seventh modifier: only to choose which to try properly)."""
        if slot not in self.screened:
            rows = self.gear.families.get(self.pool(slot) or "", [])
            got = self.seen(self.w.map([changes([Step("", slot, "", {slot: with_mod(self.raw[slot], m, [])})]) for m in rows]))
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
        if not base or not now or self.aims.runes_stay(slot):
            return []
        out = []
        for i, old in enumerate(now):
            if old in now[:i]:
                continue   # the same rune in another socket gives the same tries
            once = {gs.limits()[r] for s, text in self.raw.items() for j, r in enumerate(re.findall(r"^Rune: (.+)$", text, re.M)) if r in gs.limits() and (s, j) != (slot, i)}
            for n in gs.rune_names(base):
                if n == old or gs.limits().get(n) in once or self.aims.no("rune", n) or not self.cheap("runes", n):
                    continue
                runes = [*now[:i], n, *now[i + 1:]]
                try:
                    lines = [x for x in split(self.pob.item_text(base=base["name"], runes=[r for r in runes if r != "None"])["raw"])[1] if "{rune}" in x]
                except PobError:
                    continue
                out.append(Step("rune", slot, f"{n} in the socket of {old if old != 'None' else 'nothing'}", {slot: runed(raw, runes, lines)}, name=n))
        return out

    def anoints(self) -> list[Step]:
        if "Amulet" not in self.open or self.fixed("Amulet") or self.aims.anoint_stays():
            return []
        nodes, taken = make_build.tree_data()["nodes"], {n["name"] for n in self.pob.view()["nodes"]}
        names = {nodes[i]["name"] for i in tree_path.main_graph(nodes) if nodes[i].get("isNotable")}
        return [Step("anoint", "Amulet", f"anointed with {n}", {"Amulet": anointed(self.raw["Amulet"], n)}, name=n)
                for n in sorted(names & gs.anointable() - taken)]

    def unique_steps(self) -> list[Step]:
        types = {i["slot"]: i["type"] for i in self.pob.view()["items"]}
        out = []
        for name, plain, kind in skill_test.uniques():
            if (mine := owned.unique(name)) and "pob" in mine:
                continue   # owned_steps() tries that very copy
            for slot in (plain, plain + " Swap"):
                if slot not in self.open or name.lower() in " ".join(self.raw.values()).lower() or self.aims.no("item", name):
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

    # gems and passives
    def supports(self) -> list[Step]:
        """Another support in the place of each, and one more, on every skill that counts in Full DPS. One that moves no number stays: it is there for something else."""
        active, bodies = support_check.load(support_check.DEFAULT_SRC)
        names, out, done = gear_tune.support_names(True, False), [], []
        self.gems = {g["index"]: [m["name"] for m in g["gems"]] for g in self.groups_now if g["enabled"] and g["gems"]}
        place = lambda s: next(iter(s.gems))[1] - 1  # noqa: E731
        for g in self.groups_now:
            gems = self.gems.get(g["index"])
            if not gems or not g["full_dps"] or gems in done:
                continue
            done.append(gems)
            rows: list[list[Step]] = []
            skill, first, same = gems[0], skill_test.held(gems), [k for k, x in self.gems.items() if x == gems]   # one skill counted in two forms is two groups
            elsewhere = {n for k, x in self.gems.items() if k not in same for n in x} & gear_tune.lineage_only()
            if self.only and skill.lower() not in self.only:
                continue
            for n in names:
                if n in gems or n in elsewhere or self.aims.no("support", n, skill) or mana_fix.WAITS.search(bodies.get(n, "")) or support_check.blocked_by(n, bodies.get(n, ""), active.get(skill) or set()):
                    continue
                if n in gear_tune.lineage_only() and not self.cheap("lineage-support-gems", n):
                    continue
                tries = []
                for i in range(first, min(len(gems) + 1, first + 5)):
                    old = gems[i] if i < len(gems) else ""
                    if old and self.aims.support_stays(skill, old) or family(n) in {family(x) for k, x in enumerate(gems) if k != i}:
                        continue
                    tries.append(Step("support", skill, n + (f" in place of {old}" if old else " as one more support (it needs a free socket)"), name=n, gems={(k, i + 1): n for k in same}))
                rows.append(tries)
            # the place that is missed least shows which supports are worth trying in every place
            alone = {i: worth(m, self.was) for i, m in zip(range(first, len(gems)), self.seen(self.w.map([{"gems": [{"group": k, "index": i + 1, "remove": True} for k in same]} for i in range(first, len(gems))])))}
            idle = {i for i, x in alone.items() if x == 0} if skill.lower() not in (self.a.replace or "").lower() else set()
            self.idle += [f"{gems[i]} on {skill}" for i in sorted(idle)]
            alone[len(gems)] = 0.0
            rows = [[s for s in t if place(s) not in idle] for t in rows]
            weakest = [max(t, key=lambda s: alone.get(place(s), -9)) for t in rows if t]
            good = sorted((f for f in self.tried([[s] for s in weakest]) if f), key=lambda f: -f.worth)[:SUPPORTS]
            keep = {f.steps[0].name for f in good}
            out += [s for t in rows for s in t if s.name in keep]
        return out

    def tree(self) -> Leaves:
        """What the tree can give back, cheapest first. What --keep names stays."""
        stay = (lambda i: True) if "" in self.aims.trees() else lambda i: self.aims.names_passive(i, "\n".join([str(make_build.tree_data()["nodes"][i].get("name")), *tree_path.stats(make_build.tree_data()["nodes"][i])]))
        return leaves(self.pob, self.build, self.loadout, lambda tries: self.seen(self.w.map(tries)), self.was, self.need, stay)

    def passives(self, words: re.Pattern | None = None) -> list[Step]:
        """Every notable within REACH passives of the tree, or every passive with these words, with what leads to it."""
        nodes, tree = make_build.tree_data()["nodes"], self.tree()
        self.leaves, out = tree, []
        for i in sorted(tree.graph.keys() - tree.taken):
            text = "\n".join([str(nodes[i].get("name")), *tree_path.stats(nodes[i])])
            if nodes[i].get("isKeystone") or not (words.search(text) if words else nodes[i].get("isNotable")) or self.aims.names_passive(i, text, ban=True):
                continue
            path = make_build.way(tree.graph, tree.taken, {i}, set())
            if path and len(path) <= REACH and tree.given_back(set(path)) is not None:
                n = len(path)
                out.append(Step("passive", "Tree", f"{nodes[i]['name']} ({n} point{'s' * (n > 1)}, for as many of the passives that do least)", name=nodes[i]["name"], take=tuple(path), tree=tree))
        return out

    def weapon_swaps(self) -> list[Step]:
        """In an empty weapon swap: each base that grants a skill."""
        if any("Swap" in s for s in self.raw) or self.only and "weapon 1 swap" not in self.only:
            return []
        out = []
        for b in self.gear.bases.values():
            if not b.get("grants") or b["item_class"] not in ("Wand", "Staff", "Sceptre") or b["drop_level"] > self.w.level:
                continue
            try:
                raw = self.pob.item_text(base=b["name"], name="Weapon swap")["raw"].strip()
            except PobError:
                continue
            if skills := try_out.granted_by(raw):
                out.append(Step("swap", "Weapon 1 Swap", f"{b['name']} for {', '.join(skills)} from the weapon swap", {"Weapon 1 Swap": raw}, name=b["name"]))
        return out

    def uncounted(self) -> dict[str, list[str]]:
        """{the slot of a worn unique: its lines that PoB can't read or that move no number here}."""
        out: dict[str, list[str]] = {}
        uniques = {s for s in self.open if re.match(r"Rarity: (?:UNIQUE|RELIC)", self.raw[s])}
        for x in self.pob.unread():
            if x["kind"] == "item" and (slot := x["where"].split(":")[0]) in uniques and not HARMLESS.search(plain(x["line"])):
                out.setdefault(slot, []).append(plain(x["line"]))
        rows = []
        for slot in sorted(uniques):
            head, implicits, body = split(self.raw[slot])
            for part, lines in (("i", implicits), ("b", body)):
                for k, line in enumerate(lines):
                    if "{rune}" not in line and not HARMLESS.search(plain(line)) and chosen(line, head) and plain(line) not in out.get(slot, ()):
                        fewer = [x for j, x in enumerate(lines) if j != k]
                        rows.append((slot, plain(line), join(head, *((fewer, body) if part == "i" else (implicits, fewer)))))
        for (slot, line, _), m in zip(rows, self.w.map([{"items": [{"slot": s, "raw": raw}]} for s, _, raw in rows])):
            if m and all(m[k] == x for k, x in self.first.items() if isinstance(x, (int, float))):
                out.setdefault(slot, []).append(line)
        return out

    def singles(self) -> None:
        tries = {"anoint": self.anoints, "unique": self.unique_steps, "owned": self.owned_steps, "attributes": lambda: self.turns(self.was), "support": self.supports, "passive": self.passives, "swap": self.weapon_swaps}
        if self.only:   # one slot at a time was asked for: the tree is none
            tries.pop("passive")
        steps = [s for kind, find in tries.items() if kind in self.kinds for s in find()]
        self.spared = {s: lines for s, lines in self.uncounted().items() if s.lower() not in {x.strip().lower() for x in (self.a.replace or "").split(",")}}
        steps = [s for s in steps if s.kind not in ("unique", "owned") or not set(s.items) & set(self.spared)]
        for slot in self.open:
            if not self.fixed(slot):
                steps += [*(self.enchants(slot) if "corruption" in self.kinds else ()), *(self.rune_steps(slot) if "rune" in self.kinds else ()),
                          *(self.swaps(slot, self.screen(slot)[:SCREEN]) if "rare" in self.kinds and self.is_rare(slot) else ())]
        self.all_runes = [s for s in steps if s.kind == "rune"]
        self.found = self.measure([[s] for s in steps])

    def outcomes(self, slot: str) -> tuple[list[Found], Found | None]:
        """(every other corruption enchantment on this item, the best first; the item without the one it has, or None). Not for one that can't have any."""
        raw = self.raw[slot]
        lines = gs.other_corruptions(raw, True)
        steps = [[Step("corruption", slot, line, {slot: gs.with_corruption(raw, line)})] for line in lines]
        found = sorted(self.measure(steps), key=lambda f: -f.worth) if steps else []
        if not (at := gs.enchanted(raw)):
            return found, None
        rows = [x.strip() for x in raw.strip().split("\n")]
        rows[at[0]:at[0] + 1] = []
        rows = [f"Implicits: {int(x.split(':')[1]) - 1}" if x.startswith("Implicits:") else x for x in rows]
        return found, next(iter(self.measure([[Step("corruption", slot, "none", {slot: "\n".join(rows)})]])), None)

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
        costs = [self.cost(s)[0] for s in getattr(f, "steps", f)]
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
        return frozenset(x for s in f.steps for x in ([*s.items] or [f"{s.slot} {i}" for _, i in s.gems] or [f"Tree {i}" for i in s.take] or ["Tree"]))

    def together(self, sets: list[list[Found]]) -> list[tuple[list[Found], Found]]:
        """Each set of options with what it measures, without those that break something."""
        return [(c, f) for c, f in zip(sets, self.tried([[s for o in c for s in o.steps] for c in sets])) if f and not f.breaks]

    def tried(self, tries: list[list[Step]]) -> list[Found | None]:
        """What each set of steps measures, None for one that can't be."""
        can = [possible(t) for t in tries]
        got = iter(self.seen(self.w.map([changes(t) for t, ok in zip(tries, can) if ok])))
        return [Found(t, m, self.was, self.need) if ok and (m := next(got)) else None for t, ok in zip(tries, can)]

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
        x, said = self.cost(s)
        raw = next(iter(s.items.values()), "")
        return reckoned(raw) if x is None and s.kind == "rare" and raw in self.reckon else said

    def cost(self, s: Step) -> tuple[float | None, str]:
        """(divines or None, the same in words with where it comes from)."""
        for words, x in self.told_prices:
            if words in f"{s.slot}: {s.says}".lower():
                return x, f"{x:.3g} div (--price)"
        if s.price:
            return s.price
        if s.kind in ("attributes", "passive"):
            return 0.0, "the gold to change them"
        if s.kind == "support":
            if s.name in gear_tune.lineage_only():
                return self.saved(next((k for k in self.book.rows if k == f"lineage-support-gems/{s.name.lower()}"), None))
            level = {"": 1, "II": 2, "III": 3, "IV": 4, "V": 5}.get(s.name.removeprefix(family(s.name)).strip(), 1)
            return self.saved(next((k for k in self.book.rows if k == f"uncut-gems/uncut support gem (level {level})"), None))
        if s.kind == "owned":
            return 0.0, "0, " + s.name
        if s.kind == "unique":
            paid = obtainable.dearest(self.book, s.name, raw=next(iter(s.items.values()), ""))
            if paid and paid[1].startswith("owned"):
                return 0.0, f"0, {paid[1]}"
            rolls = ", any roll" if paid and paid[1].startswith("poe.ninja") else ""
            return (paid[0], f"{paid[0]:.3g} div ({paid[1]}{rolls})") if paid else (None, "unknown")
        if s.kind == "rune":
            paid = obtainable.rune_price(self.book, s.name)
            return (paid[0], f"{paid[0]:.3g} div ({paid[1]})") if paid else (None, "unknown")
        if s.kind == "anoint":
            rows = [self.saved(next((k for k in self.book.rows if EMOTION.fullmatch(k) and k.endswith(" " + e.lower())), None)) for e in recipes().get(s.name, [])]
            if not rows or any(x is None for x, _ in rows):
                return None, "unknown"
            return sum(x for x, _ in rows), f"{sum(x for x, _ in rows):.3g} div for {', '.join(recipes()[s.name])} ({min(DAY.search(w)[0] for _, w in rows)})"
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
        said = market.said(listing_value.cmd_value, base=base_of(raw), mod=[re.sub(r"\{[^}]*\}", "", x) for x in body], item=None, must=[], max_age=market.LISTING_HOURS, show=0)
    except SystemExit:
        return None, "unknown"
    got = market.valuation(said)
    return (got["median_ask"], f"about {got['median_ask']:.3g} div ({got['confidence']} confidence, {got['strong_matches']} saved listings)") if got else (None, "unknown")


def as_copied(raw: str, damage: tuple[str, ...] = ()) -> str:
    """An item as the game copies it, without its runes, which the price tools leave out. damage: a weapon's own lines (Pob.weapon_damage)."""
    head, implicits, body = split(raw)
    marks = [plain(x) + (" (enchant)" if "{enchant}" in x else " (implicit)") for x in implicits if "{rune}" not in x]
    shown = [re.sub(r"^Quality: (\d+)$", r"Quality: +\1%", x.replace("Evasion:", "Evasion Rating:")) for x in raw.split("\n") if re.match(r"(?:Evasion|Armour|Energy Shield|Quality):", x)]
    parts = [[head[0].replace("RARE", "Rare"), *head[1:3]], [*shown, *damage], marks, [plain(x) for x in body]]
    return "\n--------\n".join("\n".join(p) for p in parts if p)


@lru_cache(None)
def reckon(raw: str, damage: tuple[str, ...] = ()) -> dict | None:
    """item_value.py's price of a rare: {"divine", "low", "high", "confidence"..., "near": the closest saved listings}. None for a weapon without its damage lines, or what can't be read."""
    import item_value
    import price_match
    if not damage and (db.where(gs.ROOT / "data/item-bases/bases.jsonl", name=base_of(raw)) or [{}])[0].get("item_class") in gs.MARTIAL:
        return None
    text = as_copied(raw, damage)
    try:
        item = market.read_item(text)
        got = item_value.value(item, price_match.features(listings.own_mods(item["mods"]), listings.shown_stats(text)))
        return got["price"] and {**got["price"], "near": got["factors"][0]["listings"]}
    except (Problem, ValueError, SystemExit, KeyError):
        return None


def reckoned(raw: str) -> str:
    """What item_value.py makes of a rare with no saved listing like it, said as the rough thing it is."""
    got = reckon(raw)
    return f"unknown, reckoned {got['low']:.2g} to {got['high']:.2g} div (item_value.py)" if got else "unknown"


def plain(line: str) -> str:
    return re.sub(r"\{[^}]*\}", "", line).strip()


def chosen(line: str, head: list[str]) -> bool:
    """Whether a unique has this line in the version, variant and base it is worn in."""
    for tag, name in (("version", "Version"), ("base", "Base Variant"), ("variant", "(?:Alt )?Variant(?: Group| Two| Three| Four| Five)?")):
        if m := re.search(rf"\{{{tag}:([\d,]+)\}}", line):
            picked = {n for x in head for n in re.findall(rf"^Selected {name}: (?:\d+=)?(\d+)$", x)}
            if not picked & set(m[1].split(",")):
                return False
    return True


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
            "changes": [{"kind": s.kind, "slot": s.slot, "what": s.says, "price": u.price(s), "items": s.items, "attributes": [list(x) for x in s.attributes],
                         **({"gems": [[g, i, n] for (g, i), n in s.gems.items()]} if s.gems else {}), **({"passives": list(s.take)} if s.take else {})} for s in f.steps]}


def gem_name(group: dict) -> str:
    first = group["gems"][0]
    return first if isinstance(first, str) else first["name"]


def as_plan(order: list[Found], simple: tuple | None, u: Upgrades) -> dict:
    if u.a.budget is None:
        return {}
    return {"budget": u.a.budget, "spent": round(sum(u.bill(f) for f in order), 3),
            "one_at_a_time": {"dps": simple[1].m["dps"], "worth": round(simple[1].worth, 4), "spent": round(sum(u.bill(f) for f in simple[0]), 3)} if simple else None}


def put_in(x: dict, steps: list[Step], groups: dict[int, list[str]]) -> None:
    """These steps in a plan's loadout. groups: {PoB's number of a skill group: its gems}, for steps with gems."""
    for step in steps:
        for slot, raw in step.items.items():
            try_out.wear(x, slot, raw)
        for node, to in step.attributes:
            for ids in x["attributes"].values():
                if node in ids:
                    ids.remove(node)
            x["attributes"].setdefault(ATTRS[to], []).append(node)
    take, back = points(steps)
    x["passives"] = [p for p in x["passives"] if p not in back] + sorted(take)
    x["attributes"] = {k: [i for i in v if i not in back] if isinstance(v, list) else v for k, v in x["attributes"].items()}
    new: dict[int, list[str]] = {}
    for (g, i), n in sorted((k, n) for step in steps for k, n in step.gems.items()):
        new.setdefault(g, list(groups[g]))[i - 1:i] = [n]
    for g, names in new.items():
        for skill in x["skills"]:
            if [gem_name({"gems": [m]}) for m in skill["gems"]] == groups[g]:
                skill["gems"] = [m if i < len(skill["gems"]) and gem_name({"gems": [m := skill["gems"][i]]}) == n else n for i, n in enumerate(names)]


def write(build: Path, loadout: str, steps: list[Step], out: Path, groups: dict[int, list[str]] | None = None) -> dict:
    """The build with these steps in this loadout, and PoB's numbers for the written file."""
    plan = make_build.plan_of(build)
    put_in(next(p for p in plan["loadouts"] if p["name"] == loadout), steps, groups or {})
    rows, warned = make_build.make(plan, out)
    for line in make_build.no_charm_slot(warned):
        print(f"NOTE: {line}")
    return next(r for r in rows if r["loadout"] == loadout)


# --- the way to a finished build ------------------------------------------------------
class Piece:
    """One thing the finished build has and this one lacks: do(x) puts it in a loadout. step: the same as a Step, for its price."""

    def __init__(self, says: str, do, steps: list[Step]):
        self.says, self.do, self.steps = says, do, steps


def bare(raw: str) -> str:
    """An item's text without what PoB works out again, to tell whether two are the same."""
    head, implicits, body = split(raw)
    return "\n".join([*(x for x in head if not re.match(r"Item Level|Sockets", x)), *sorted(map(plain, implicits)), *sorted(map(plain, body))])


def called(raw: str) -> str:
    lines = raw.strip().split("\n")
    return f"{lines[1].strip()}, {lines[2].strip()}" if lines[0].endswith(("UNIQUE", "RARE", "RELIC")) and len(lines) > 2 else lines[1].strip()


def pieces(old: dict, new: dict) -> list[Piece]:
    """Everything that turns loadout old into loadout new, in parts that can each be done alone. Both spelled out, as make_build.plan_of() gives them."""
    out: list[Piece] = []
    names = lambda g: [gem_name({"gems": [m]}) for m in g["gems"]]  # noqa: E731

    def item(slots: list[str]) -> Piece:
        def do(x):
            for s in slots:
                try_out.wear(x, s, new["items"].get(s, ""))
                x["active"] = [a for a in x["active"] if a != s] + [s] * (s in new["active"])
                x["skills"] = [g for g in x["skills"] if g.get("from") != s] + [g for g in new["skills"] if g.get("from") == s]
        said = "; ".join(f"{s}: {called(new['items'][s])}" if new["items"].get(s) else f"{s}: nothing" for s in slots)
        return Piece(said, do, [item_step(s, new["items"][s]) for s in slots if new["items"].get(s)])

    differ = [s for s in sorted({*old["items"], *new["items"]}) if bare(old["items"].get(s, "")) != bare(new["items"].get(s, ""))]
    for hands in (["Weapon 1", "Weapon 2"], ["Weapon 1 Swap", "Weapon 2 Swap"]):   # a two-hander and what stands beside it change together
        if both := [s for s in hands if s in differ]:
            out.append(item(both))
            differ = [s for s in differ if s not in hands]
    out += [item([s]) for s in differ]

    own = lambda x: [g for g in x["skills"] if not g.get("from")]  # noqa: E731
    left = own(new)
    for g in own(old):
        twin = next((h for h in left if h["gems"] == g["gems"] and h.get("stat_set") == g.get("stat_set")), None) or next((h for h in left if names(h)[0] == names(g)[0] and h.get("stat_set") == g.get("stat_set")), None)
        if twin:
            left.remove(twin)
        if twin and names(twin) == names(g):
            continue
        what = names(g)

        def do(x, what=what, twin=twin):
            at = next(i for i, h in enumerate(x["skills"]) if names(h) == what and not h.get("from"))
            x["skills"][at:at + 1] = [twin] if twin else []
        gone, come = [n for n in what if twin and n not in names(twin)], [n for n in names(twin) if n not in what] if twin else []
        out.append(Piece(f"{what[0]}: {', '.join(come) or 'nothing'} in place of {', '.join(gone) or 'nothing'}" if twin else f"{what[0]}: taken out", do,
                         [Step("support", what[0], n, name=n) for n in come]))
    for g in left:
        out.append(Piece(f"{names(g)[0]}: a new skill" + (f" with {', '.join(names(g)[1:])}" if names(g)[1:] else ""), lambda x, g=g: x["skills"].append(g), [Step("skill", names(g)[0], n, name=n) for n in names(g)]))

    parts = ("passives", *make_build.SETS.values())
    was, now = {p for k in parts for p in old.get(k, [])}, {p for k in parts for p in new.get(k, [])}
    for node in sorted({*old["jewels"], *new["jewels"]}):
        a, b = old["jewels"].get(node, ""), new["jewels"].get(node, "")
        if bare(a) != bare(b) and int(node) in was & now:
            out.append(Piece(f"Jewel {node}: {called(b) if b else 'nothing'}", lambda x, node=node, b=b: x["jewels"].__setitem__(node, b) if b else x["jewels"].pop(node), [item_step(f"Jewel {node}", b)] if b else []))
    if was != now or old["attributes"] != new["attributes"]:
        def tree(x):
            for k in (*parts, "attributes"):
                if k in new or k in x:
                    x[k] = new.get(k, [])
            x["jewels"] = {n: j for n, j in x["jewels"].items() if int(n) in now} | {n: j for n, j in new["jewels"].items() if int(n) not in was}
            x["skills"] = [g for g in x["skills"] if not g.get("from") or g["from"] in x["items"] or "attack" in g["from"]] + [g for g in new["skills"] if g.get("from") and g["from"] not in new["items"] and "attack" not in g["from"]]
        nodes = make_build.tree_data()["nodes"]
        say = lambda ids: ", ".join(sorted({nodes[i]["name"] for i in ids if isinstance(i, int) and (nodes[i].get("isNotable") or nodes[i].get("isKeystone"))} | {i for i in ids if isinstance(i, str)})) or "small ones"  # noqa: E731
        out.append(Piece(f"The tree: {len(now - was)} passives in ({say(now - was)}), {len(was - now)} out ({say(was - now)})", tree,
                         [item_step(f"Jewel {n}", j) for n, j in new["jewels"].items() if int(n) not in was]))
    return out


def item_step(slot: str, raw: str) -> Step:
    lines = raw.strip().split("\n")
    return Step("unique" if lines[0].endswith(("UNIQUE", "RELIC")) else "rare" if lines[0].endswith("RARE") else "plain", slot, called(raw), {slot: raw}, name=lines[1].strip())


def way_to(build: Path, loadout: str | None, target: Path, target_loadout: str | None, need: dict, told_prices: list = ()) -> tuple[dict, dict, list[tuple[Piece, dict, list[str], str]], list[str]]:
    """(numbers now, numbers of the finished build under this one's settings, [(piece, numbers after it, what it breaks, its price)] in the order to get
    them, notes). Each time the piece that gains most without breaking what the build must keep; when every one breaks something, the one that breaks least."""
    plan, goal = try_out.one_loadout(build, loadout), try_out.one_loadout(target, target_loadout)
    x, y = plan["loadouts"][0], goal["loadouts"][0]
    if (plan["class"], plan["ascendancy"]) != (goal["class"], goal["ascendancy"]):
        raise make_build.BadPlan(f"the finished build is a {goal['ascendancy'] or goal['class']}, this one a {plan['ascendancy'] or plan['class']}")
    notes = [f"The finished build has {what} of its own; these numbers use yours: {', '.join(map(str, odd))}" for part, what in (("config", "settings"), ("custom", "typed lines"))
             if (odd := sorted(k for k in {*x[part], *y[part]} if x[part].get(k) != y[part].get(k)))]
    if (a := make_build.level_in(x["name"])) != (b := make_build.level_in(y["name"])):
        notes.append(f"Your loadout is level {a}, the finished one {b}: its tree may need points you don't have yet")
    book = Upgrades.__new__(Upgrades)
    book.told_prices, book.book = list(told_prices), prices.Book()
    left, out = pieces(x, y), []
    crew = skill_test.Crew()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            def one(pob, ps: list[Piece]) -> dict | None:
                z = copy.deepcopy(plan)
                try:
                    for p in ps:
                        p.do(z["loadouts"][0])
                    return try_out.measure(pob, z, tmp)
                except try_out.CANT as e:
                    return {"cant": str(e)}
            was = one(crew.pobs[0], [])
            if "cant" in was:
                raise make_build.BadPlan(f"the build itself can't be made again as a plan: {was['cant']}")
            need = need | {"recovery": max(0.0, gs.RECOVERY * gs.recovery(was)), "rarity": min(need["rarity"], was["rarity"]), "chaos": min(need["chaos"], was["chaos_res"])}
            plan["lost"], end = [], one(crew.pobs[0], left)
            while left:
                got = crew.each(one, [[*(p for p, *_ in out), p] for p in left])
                rows = [(p, m, broken(m, was, need) if "cant" not in m else [m["cant"]]) for p, m in zip(left, got)]
                p, m, bad = max(rows, key=lambda r: (not r[2], "cant" not in r[1], -missing(r[1], was, need) if r[2] and "cant" not in r[1] else 0, worth(r[1], was) if "cant" not in r[1] else 0))
                left.remove(p)
                paid = [f"{s.name}: {book.price(s)}" for s in p.steps if s.kind in ("unique", "rare", "support")]
                out.append((p, m, bad, "; ".join(paid) or "free"))
            return was, end, out, notes
    finally:
        crew.close()


def tell_way(a: argparse.Namespace) -> int:
    try:
        told_prices = [(words.lower().strip(), float(x)) for words, _, x in (p.rpartition("=") for p in a.price or [])]
        was, end, order, notes = way_to(a.build, a.loadout, a.target, a.target_loadout, {"rarity": a.rarity, "chaos": a.chaos}, told_prices)
    except (*try_out.CANT, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps({"now": was["dps"], "finished": end.get("dps"), "order": [{"what": p.says, "price": price, "breaks": bad, "dps": m.get("dps"), "ehp": m.get("ehp")} for p, m, bad, price in order], "notes": notes}, indent=1))
        return 0
    print(f"Now: {was['dps']:,.0f} Full DPS, {was['ehp']:,.0f} effective life. Finished: {end['dps']:,.0f}, {end['ehp']:,.0f}." if "dps" in end else f"The finished build can't be reached: {end['cant']}")
    print("In the order to get them (numbers add up from the top):" if order else "Nothing differs.")
    for n, (p, m, bad, price) in enumerate(order, 1):
        print(f"{n:3}. {p.says}\n     " + (f"DPS {percent(m['dps'], was['dps'])}, effective life {percent(m['ehp'], was['ehp'])}. Price: {price}" if "dps" in m else f"can't: {m['cant']}")
              + (f"\n     BREAKS {', '.join(bad)}: no order avoids it, so do it together with the next" if bad and "dps" in m else ""))
    print("\n".join(["", *notes, "PoB's numbers." if not a.average else ""]).rstrip())
    return 0


def tell_outcomes(u: Upgrades, slot: str) -> None:
    raw = u.raw[slot]
    found, without = u.outcomes(slot)
    if not found:
        print(f"{called(raw)} ({slot}) can't get a corruption enchantment")
        return
    now = f"has {gs.untagged(raw.strip().split(chr(10))[gs.enchanted(raw)[0]])}" if without else "has none"
    print(f"{called(raw)} ({slot}) {now}. Every enchantment a corruption can give it, instead of that, at middle rolls:")
    for f in found:
        print(f"  {f.steps[0].says}: DPS {percent(f.m['dps'], u.was['dps'])}, effective life {percent(f.m['ehp'], u.was['ehp'])}" + (f"; breaks {', '.join(f.breaks)}" if f.breaks else ""))
    if without:
        print(f"  without any: DPS {percent(without.m['dps'], u.was['dps'])}, effective life {percent(without.m['ehp'], u.was['ehp'])}")
    print("Not in it: a corruption that rolls the item's own values again, or adds a socket.")


def tell_listed(u: Upgrades) -> int:
    import listed_set
    a = u.a
    order, _, looked = listed_set.chosen(u, a.listed, a.budget, a.max_divines, u.w.info["context"]["level"])
    last = order[-1].m if order else u.was
    made = write(a.build, a.loadout, [s for f in order for s in f.steps], a.out) if a.out and order else None
    lacking = gs.lacks(listed_set.as_dry(last, u.was), u.need)
    if a.json:
        print(json.dumps({"loadout": a.loadout, "dps": u.was["dps"], "ehp": u.was["ehp"], "looked_at": looked, "order": [as_json(f, u) for f in order], "spent": round(sum(u.bill(f) for f in order), 3), "short_of": lacking}, indent=1))
        return 0
    print(f"{a.loadout}: {u.was['dps']:,.0f} Full DPS, {u.was['ehp']:,.0f} effective life" + (f". Already short of: {', '.join(x)}" if (x := gs.lacks(u.was, u.need)) else ""))
    print(f"\nThe best set from {looked:,} places for saved listings of the last {a.listed:g} hours" + (f", for {sum(u.bill(f) for f in order):.3g} div" + (f" of {a.budget:g}" if a.budget is not None else "") if order else "") + ", most gain for the money first (numbers add up from the top):")
    for i, f in enumerate(order, 1):
        print(f"{i:3}. {told(f, u.was, u)}")
    if not order:
        print("  nothing that beats what is worn" if looked else "  no saved listing fits: book a search first (governance/trade-access.md)")
    print(f"Still short of: {', '.join(lacking)}" if lacking else "Short of nothing that a loadout must keep.")
    print("Asking prices when last seen: a piece may be gone. The levels that modifiers ask for aren't in a listing. Two pieces that are worth it only together may look bad in this order.")
    if a.out:
        print(f"\nSaved {a.out}: {made['dps']:,.0f} Full DPS" if made else "\nNothing to save.")
    return 0


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout", help="can be left out when the file has only one")
    ap.add_argument("--slot", help='only these slots, with commas between: "Amulet,Gloves"')
    aims.option(ap)
    fight_average.option(ap)
    ap.add_argument("--kinds", metavar="KIND,..", help="only these kinds of change: " + ", ".join(KINDS))
    ap.add_argument("--listed", type=float, nargs="?", const=24.0, metavar="HOURS", help="instead of single changes: the saved listings of the last HOURS (24) that do most worn together, within --budget for all of them and --max-divines for each")
    ap.add_argument("--reckon", action="store_true", help="say what item_value.py makes of each rare in the buying order without a saved price; the first takes a minute")
    ap.add_argument("--replace", metavar="SLOTS", help="offer other items here too, though PoB can't count what the unique there does")
    ap.add_argument("--corruptions", metavar="SLOT", help="compare every corruption enchantment of the item worn here, and nothing else")
    ap.add_argument("--target", type=Path, metavar="FILE", help="a finished build: put what it has and this one lacks in the order to get it")
    ap.add_argument("--target-loadout", metavar="NAME")
    ap.add_argument("--steps", type=int, default=5, help="how long the buying order may get")
    ap.add_argument("--ilvl", type=int, default=82)
    ap.add_argument("--rarity", type=int, default=100)
    ap.add_argument("--chaos", type=int, default=50)
    ap.add_argument("--max-divines", type=float, default=100, help="dearest unique or rune, by saved prices; one without a price is shown as unknown")
    ap.add_argument("--budget", type=prices.money, help="divines: plan the best set of changes for that money; or 'half a mirror', at its saved price")
    ap.add_argument("--price", action="append", help='what a change costs that has no saved price: "Amulet: +3 to Level=12"')
    ap.add_argument("--minutes", type=float, default=4)
    ap.add_argument("--show", type=int, default=12)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("-o", "--out", type=Path, help="save the build with the buying order applied")
    return ap


def settled(a: argparse.Namespace) -> argparse.Namespace:
    """The arguments with what gear_search.py's own options would say."""
    a.quick = a.no_corrupted = False
    a.two_rings = True  # it starts from what the character wears; Kalandra's Touch is one of the uniques it tries
    a.life, a.mana = 0, "endless"  # what the build has now is the measure here, not gear_search's own goals
    if a.budget is not None:
        a.max_divines = min(a.max_divines, a.budget)
    return a


def main() -> int:
    ap = parser()
    a = ap.parse_args()
    if a.average:
        return fight_average.again(main, a)
    if odd := {k.strip() for k in (a.kinds or KINDS[0]).split(",")} - set(KINDS):
        ap.error(f"--kinds: no {', '.join(sorted(odd))}; there are {', '.join(KINDS)}")
    settled(a)
    if a.corruptions:
        a.slot = a.corruptions
    if any(not re.fullmatch(r".+=\s*\d+(\.\d+)?\s*", p) for p in a.price or []):
        print('--price takes words of the change, "=" and divines: "Amulet: +3 to Level=12"', file=sys.stderr)
        return 2
    if a.out and a.out.exists():
        print(f"{a.out} exists already. Give another name: this never writes over a build.", file=sys.stderr)
        return 2
    if a.target:
        return tell_way(a)
    try:
        a.loadout = a.loadout or try_out.one_loadout(a.build, None)["loadouts"][0]["name"]
        u = Upgrades(a.build, a.loadout, a)
    except (make_build.BadPlan, PobError, aims.BadFormula, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    try:
        if a.corruptions:
            slot = next(s for s in u.raw if s.lower() == a.corruptions.strip().lower())
            if a.json:
                found, without = u.outcomes(slot)
                print(json.dumps({"slot": slot, "outcomes": [{"line": f.steps[0].says, "dps": f.m["dps"], "ehp": f.m["ehp"], "breaks": f.breaks} for f in found],
                                  "now": {"dps": u.was["dps"], "ehp": u.was["ehp"]}, "without": without and {"dps": without.m["dps"], "ehp": without.m["ehp"]}}, indent=1))
            else:
                tell_outcomes(u, slot)
            return 0
        if a.listed:
            return tell_listed(u)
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
                made = write(a.build, a.loadout, [s for f in order for s in f.steps], a.out, getattr(u, "gems", {}))
            except make_build.BadPlan as e:
                cant = f"Not saved: {e}. --json gives the texts of the new items."
        was = u.was
        u.reckon = {raw for f in order for s in f.steps for raw in s.items.values()} if a.reckon else set()
        if a.json:
            print(json.dumps({"loadout": a.loadout, "dps": was["dps"], "ehp": was["ehp"], "singles": [as_json(f, u) for f in ranked[:a.show]],
                              "groups": [as_json(f, u) for f in groups], "order": [as_json(f, u) for f in order], **as_plan(order, simple, u), "not_offered_away": u.spared, "tries": u.w.checks}, indent=1))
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
        if back := points([s for f in order for s in f.steps])[1]:
            nodes = make_build.tree_data()["nodes"]
            print(f"Passives given back: {', '.join(nodes[i]['name'] + f' ({i})' for i in back)}")
        for slot, lines in u.spared.items():
            print(f"Not offered away: {called(u.raw[slot])} ({slot}). PoB doesn't count \"{'; '.join(lines)}\". --replace \"{slot}\" tries others there")
        if u.idle:
            print(f"Supports that move no number in PoB, so they stay: {'; '.join(u.idle)}. --replace \"<skill>\" tries others for them")
        if any(s.kind in ("support", "passive") for f in ranked[:a.show] + order for s in f.steps):
            print("Supports and passives are judged by PoB alone: read what each asks for first (python tools/mechanic.py).")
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
