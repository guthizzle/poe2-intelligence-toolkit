#!/usr/bin/env python3
"""Works out crafting rolls from item tooltips: which orb was used on what, and what landed. Agents want tools/rolls.py, which answers from them.

It has no command: tools/browsed.py runs `Watcher` while Firefox is open, on top of tools/screen_reader.py. While the inventory is open and the
mouse rests on something, the tooltip is read once. An item seen again with one more line, or one line changed, was crafted on; the orb is the
last one whose tooltip was seen. Lines are compared as sums ("249% increased Physical Damage" that becomes 300% gained 51%), so it doesn't
matter that the game adds equal lines up when it shows no details.

A roll is `sure` when no rune adds modifiers to the item, and the item level, every line before and after, and the orb are known. The item level shows only with the details open (Alt):
once per item is enough, also after the roll. Essences, bones, forgemarks and rune sockets are no rolls. Rows go in the tables `craft_roll`,
`craft_roll_mod` and `craft_roll_omen` of tools/records.py. Windows only for reading; stdlib only.
"""
from __future__ import annotations

import functools
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from difflib import SequenceMatcher, get_close_matches

import db
import map_times
import mods
import records
from reveals import RUNES
from rolls import ORBS
from screen_reader import Look, Sign, alike, plain

# The plate above the inventory, two hexadecimal digits a point, measured on a frame of patch 1.0.
INVENTORY = Sign((1500, 56, 192, 28), bytes.fromhex(
    "8fa6a6aa858c8b9c939da4a67e8083997b6e85a08b929e94938a718597977d7e7e9c9aa1a7b28f94a393787a7b765b72d7c3d2ccd3d9ddb4cdcfd7cdd2d7dcd5dfd7e3e1ded7e0da"
    "d7d2d2d0c3b6c1c1c1bec0c9bdb1bbc4c1afa6b9b6bc9973e5e5eaeae4e9eb93ccbee8d8bea4e6cecdaebbc3dbd9abc2a7becbb09eaeb69baab0a8bfa7c3c1c6dabfc0bfd3c5b9bd"
    "d8dee2eeefede693ce9690ddb6b5b8a7e687c4a286cf92ea78e6a1c7da8eb29388d08198cccacfc9d2c0b8bbcdcec4a4beceebe5e4ddd68cbda1c17fabdb6bb0df85ba9ecf817ee8"
    "79e09eb7d68dac6c7ccaa190cac9cfc0bfb6a1a9b7cdb4afa8c5cbccc3cac3849994c6b7a4cc9bd0c186a0aac8dfa0d89dc7ca9f9caab797ab8ba197c0c0c7c9b7a79aadb4bdb387"
    "81987e78717d78847a9b89816f7b77887799a2a7a5a19394a3a1a59b9f91858d9190958f938787978c847e7e73685d77"))
OPEN = 0.8
IDLE, RESTING = 1.0, 0.25             # seconds between looks: inventory closed, and open
APART = 0.8                           # seconds between two readings, at least
WIDE, BELOW = 1120, 150               # the tooltip stands above the item: this wide a strip round the mouse, down to this far under it
HIDDEN = 5.0                          # a tall tooltip can hide the plate: seconds the inventory still counts as open
NEAR = 70                             # the same place in the inventory
SETTLE = 300                          # seconds after the inventory was last open until rolls without an item level are saved as they are
KNOWN_FOR = 1800                      # seconds an orb counts as the one in hand
NUMBER = re.compile(r"(?<![A-Za-z\d.(])(?<!\d-)(\d+(?:\.\d+)?)(?:\s?\(\s*-?(\d+(?:\.\d+)?)\s*[-\u2013\u2014]+\s*(\d+(?:\.\d+)?)\s*\))?")
Totals = dict[str, tuple[float, ...]]


# ---------------------------------------------------------------- what the game's data says
def shape(text: str) -> str:
    return re.sub(r"[^a-z]", "", re.sub(r"\[([^\]|]*\|)?([^\]]*)\]", r"\2", text).lower())


def spans(text: str) -> list[tuple[float, float]]:
    """The least and most of each number in a modifier's text: "Adds (1-2) to 5" is (1, 2), (5, 5)."""
    return [(min(a, b), max(a, b)) for x in re.finditer(r"\((-?[\d.]+)-(-?[\d.]+)\)|(\d+(?:\.\d+)?)", text)
            for a, b in [(abs(float(x[1])), abs(float(x[2]))) if x[1] else (float(x[3]), float(x[3]))]]


def fold(text: str) -> str:
    """Letters a reader mixes up count as one."""
    return plain(text).translate(str.maketrans("01l", "oii"))


@functools.lru_cache(1)
def folded() -> dict[str, str]:
    return {fold(b["name"]): b["name"] for b in bases().values()}


@functools.lru_cache(1)
def bases() -> dict[str, dict]:
    return {plain(b["name"]): b for b in db.rows(mods.ROOT / "data/item-bases/bases.jsonl") if b["release_state"] == "released" and b["mod_pool"]}


@functools.lru_cache(1)
def materials() -> dict[str, str]:
    """Every orb and omen by its name on the exchange. A copy without that list still knows the orbs that count."""
    listed = mods.ROOT / "data/trade/items.tsv"
    return {plain(n): n for n in ORBS} | {plain(r["type"]): r["type"] for r in (db.rows(listed) if listed.exists() else ()) if r["group"] == "currency"}


@functools.lru_cache(8)
def pool_mods(pool: str) -> dict[str, dict]:
    """Every line an item of this kind can have by crafting: id -> the modifier, with `lines` {shape: spans}."""
    found = [m for source in ("item", "desecrated") for m in mods.load(pool, source)]
    found += [m for m in db.rows(mods.MODS) if set(RUNES) & set(m["spawn_tags"]) and not m["pools"] and m["generation_type"] in ("prefix", "suffix")]
    return {m["id"]: {**m, "lines": {shape(x): spans(x) for x in m["text"].split("\n")}} for m in found}


@functools.lru_cache(32)
def shapes(base: str) -> dict[str, int]:
    """Each line that can stand on this base -> how many numbers it has."""
    b = bases()[plain(base)]
    out = {s: len(n) for m in pool_mods(b["mod_pool"]).values() for s, n in m["lines"].items()}
    return out | {shape(x): len(spans(x)) for i in b["implicits"] for x in i["text"].split("\n")}


# ---------------------------------------------------------------- from words to an item
@dataclass
class Item:
    base: str
    pool: str
    rarity: str
    name: str = ""
    rune: bool = False                 # a rune in it adds modifiers ("Can roll Marksman modifiers"), so its rolls say nothing about the ordinary list
    level: int | None = None
    totals: Totals = field(default_factory=dict)
    mods: list[str] | None = None      # modifier ids; None when they can't be told apart
    unread: list[str] = field(default_factory=list)
    place: tuple[int, int] = (0, 0)
    at: float = 0.0
    waiting: list[dict] = field(default_factory=list)   # rolls that only lack the item level


def pieces(words: list[list]) -> list[tuple[float, float, float, str]]:
    """Words as pieces of text (y, left, right, text) from top to bottom: a wide gap in a row starts another piece."""
    rows: list[list] = []
    for w in sorted(words, key=lambda w: w[2]):
        if rows and abs(w[2] - sum(x[2] for x in rows[-1]) / len(rows[-1])) < 7:
            rows[-1].append(w)
        else:
            rows.append([w])
    out = []
    for row in rows:
        y, now = sum(w[2] for w in row) / len(row), None
        for text, middle, _, _, left in sorted(row, key=lambda w: w[4]):
            right = 2 * middle - left
            if now and left - now[1] < 26:
                now = [now[0], right, f"{now[2]} {text}"]
                continue
            if now:
                out.append((y, *now))
            now = [left, right, str(text)]
        out.append((y, *now))
    return out


@functools.lru_cache(512)
def base_in(text: str, near: bool = False) -> str | None:
    """The base named in a line, the longest one; `near` forgives what a reader gets wrong."""
    said = fold(text)
    found = max((k for k in folded() if k in said), key=len, default=None)
    if not found and near:
        words = text.split()
        for size in range(min(4, len(words)), 0, -1):
            for i in range(len(words) - size + 1):
                if hit := get_close_matches(fold("".join(words[i:i + size])), folded(), 1, 0.88):
                    return folded()[hit[0]]
    return folded()[found] if found else None


def closest(said: str, known, least: float = 0.86) -> str | None:
    """The known text a reading stands for; None when nothing is near or two are about equally near."""
    if said in known:
        return said
    near = sorted(((SequenceMatcher(None, said, k).ratio(), k) for k in known if abs(len(k) - len(said)) <= 0.2 * len(k) + 1), reverse=True)[:2]
    return near[0][1] if near and near[0][0] >= least and (len(near) < 2 or near[0][0] - near[1][0] >= 0.02) else None


def material_of(words: list[list]) -> str | None:
    """The orb or omen whose tooltip this is."""
    found = pieces(words)
    if not any("stacksize" in plain(p[3]) for p in found):
        return None
    top = min(p[0] for p in found if "stacksize" in plain(p[3]))
    over = [p[3] for p in sorted((p for p in found if p[0] < top), reverse=True)[:3]]
    named = next((materials()[hit] for text in over if (hit := closest(plain(text), materials(), 0.9))), None)
    return named or (over[0].title() if over else None)   # a name not known is still another thing than the orb looked at before


LABEL = re.compile(r"^(?:\w+ )?(prefix|suffix)\b\s*", re.IGNORECASE)
TIER = re.compile(r"\s+[T7]\s?[\dIOl]{1,2}$")      # T4, or 74 as it is read


def item_of(words: list[list]) -> Item | None:
    """The item whose tooltip this is, with every line of it. None for anything else, and for what can't be crafted on."""
    found = pieces(words)
    said = " ".join(plain(p[3]) for p in found)
    if "stacksize" in said or "unidentified" in said or "corrupted" in said or "mirrored" in said:
        return None
    head = next((n for n, p in enumerate(found) if "requires" in plain(p[3]) or ":" in p[3]), len(found))   # the title stands above these
    for near in (False, True) if "requires" in said or "itemlevel" in said else (False,):
        start = next(((n, b) for n, p in enumerate(found[:head]) if (b := base_in(p[3], near))), None)
        if start:
            break
    else:
        return None
    n, base = start
    y, left, right, title = found[n]
    middle = (left + right) / 2
    over = [p for p in found[:n] if 0 < y - p[0] < 45 and p[1] <= middle <= p[2]]
    extra = fold(title).partition(fold(base))
    b = bases()[plain(base)]
    item = Item(base, b["mod_pool"], "rare" if over else "magic" if extra[0].removeprefix(fold("superior")) or extra[2] else "normal", over[-1][3] if over else title)

    lines, after, last = [], False, y
    for row in sorted({p[0] for p in found[n + 1:]}):   # the lines are centred under the title
        body = next((p[3] for p in found if p[0] == row and p[1] <= middle <= p[2]), "")
        if row - last > 75:
            break
        body = TIER.sub("", LABEL.sub("", body)).strip()
        if not re.search(r"[A-Za-z]{3}", body):
            continue                   # what a sale or a gamble costs, or nothing
        last = row
        if level := re.search(r"item\s*leve[l1I]\D{0,3}(\d{1,3})", body, re.IGNORECASE):
            item.level = int(level[1])
        elif "canroll" in plain(body):
            item.rune = True
        elif "requires" in plain(body):
            after, lines = True, []
        elif ":" not in body:
            lines.append(body)
    said_so = _lines(item, lines, strict=after)
    if item.level:                     # the details are open
        item.mods = _by_range(item, said_so) if not item.unread else None
    elif item.rarity == "normal":
        item.mods = []
    elif item.rarity == "magic" and not item.unread:
        item.mods = _by_name(item, extra)
    return item


Said = tuple[str, list[tuple[float, tuple[float, float] | None]]]   # a line's shape, and each number with the range behind it


def _lines(item: Item, lines: list[str], strict: bool) -> list[Said]:
    """What each line says, also added to the item's sums. A long line may be cut in two or three. strict: a line that is nothing known is unread."""
    known, out, i = shapes(item.base), [], 0
    while i < len(lines):
        for size in (3, 2, 1):
            text = " ".join(lines[i:i + size]).replace(",", "")
            hit = closest(shape(text), known) if i + size <= len(lines) else None
            numbers = [(float(x[1]), (float(x[2]), float(x[3])) if x[2] else None) for x in NUMBER.finditer(text)]
            if hit and len(numbers) == known[hit]:
                values, had = tuple(v for v, _ in numbers), item.totals.get(hit)
                item.totals[hit] = tuple(a + b for a, b in zip(had, values, strict=True)) if had else values
                out.append((hit, numbers))
                i += size
                break
        else:
            if strict and not re.search(r"grants ?skill|inspect|compare|socket|modifiers? allowed", lines[i], re.IGNORECASE):
                item.unread.append(lines[i])
            i += 1
    return out


def _by_range(item: Item, said: list[Said]) -> list[str] | None:
    """With the details open a line shows its range, "79(75-79)% increased Physical Damage", which tells the modifier and its tier. A line without
    one is a modifier only when it never varies; else it comes from a rune. The value itself may be misread, as the pointer can cover a digit."""
    def fits(line: Said, shape_: str, of: list[tuple[float, float]]) -> bool:
        return line[0] == shape_ and all(v == low if low == high else seen is not None and (seen == (low, high) or low <= v <= high and (seen[0] == low or seen[1] == high))
                                         for (v, seen), (low, high) in zip(line[1], of, strict=True))
    out, i = [], 0
    own = [(shape(x), spans(x)) for m in bases()[plain(item.base)]["implicits"] for x in m["text"].split("\n")]
    while i < len(said):
        if not out and any(fits(said[i], *x) for x in own):
            i += 1
            continue
        found = [m for m in pool_mods(item.pool).values() if len(m["lines"]) <= len(said) - i
                 and all(fits(line, *x) for line, x in zip(said[i:], m["lines"].items(), strict=False))]
        most = max((len(m["lines"]) for m in found), default=0)
        found = [m for m in found if len(m["lines"]) == most]
        if len(found) > 1 or not found and any(seen for _, seen in said[i][1]):
            return None
        out += [m["id"] for m in found]
        i += most or 1
    return out


def _by_name(item: Item, parts: tuple[str, str, str]) -> list[str] | None:
    """A magic item names its modifiers: "Reinforced Stocky Mitts of the Brute"."""
    out = []
    for side, said in (("prefix", parts[0].removeprefix(fold("superior"))), ("suffix", parts[2])):
        if not said:
            continue
        fits = [m for m in pool_mods(item.pool).values() if m["generation_type"] == side and SequenceMatcher(None, fold(m["affix"] or ""), said).ratio() > 0.85
                and all(s in item.totals and (len(item.totals) == 1 or _within(item.totals[s], n)) for s, n in m["lines"].items())]
        if len(fits) != 1:
            return None
        out.append(fits[0]["id"])
    return out or None


# ---------------------------------------------------------------- which modifiers explain a change
def _within(numbers: tuple[float, ...], of: list[tuple[float, float]]) -> bool:
    return len(numbers) == len(of) and all(a - 0.01 <= x <= b + 0.01 for x, (a, b) in zip(numbers, of, strict=True))


def cover(pool: str, change: Totals, count: int, taken: frozenset = frozenset()) -> list[tuple[str, ...]]:
    """Every set of `count` modifiers that gives exactly these lines."""
    if not change or not count:
        return [()] if not change and not count else []
    first, out = min(change), set()
    for m in pool_mods(pool).values():
        if first in m["lines"] and not taken & set(m["groups"]) and all(s in change and _within(change[s], n) for s, n in m["lines"].items()):
            rest = {s: v for s, v in change.items() if s not in m["lines"]}
            out |= {tuple(sorted((m["id"], *more))) for more in cover(pool, rest, count - 1, taken | set(m["groups"]))}
    return sorted(out)


def _only(found: list) -> tuple[str, ...] | None:
    return found[0] if len(found) == 1 else None


def difference(before: Totals, after: Totals) -> Totals:
    out = {}
    for s in before.keys() | after.keys():
        a, b = before.get(s), after.get(s)
        d = tuple(y - x for x, y in zip(a or (0,) * len(b), b or (0,) * len(a), strict=True))
        if any(abs(v) > 0.01 for v in d) or not (a and b):
            out[s] = d
    return out


@dataclass
class Step:
    kind: str                          # as in rolls.ORBS
    landed: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()
    solved: bool = False


def step_between(a: Item, b: Item) -> Step | None:
    """What one use of an orb did to turn `a` into `b`; None when it can't be the same item."""
    if a.base != b.base or (a.rarity, b.rarity) not in KINDS_OF or (a.level and b.level and a.level != b.level):
        return None
    if a.rarity == b.rarity == "rare" and SequenceMatcher(None, plain(a.name), plain(b.name)).ratio() < 0.8:
        return None
    here = abs(a.place[0] - b.place[0]) < NEAR and abs(a.place[1] - b.place[1]) < NEAR
    change = difference(a.totals, b.totals)
    gone = any(v < -0.01 for d in change.values() for v in d)
    if not change and a.rarity == b.rarity:
        return Step("same", solved=True)
    if a.unread or b.unread:
        return Step("unread") if a.rarity == b.rarity == "rare" else None
    kind = KINDS_OF[a.rarity, b.rarity]
    if a.rarity == "normal":
        if gone or not here:
            return None
    elif a.rarity == "magic" and gone:
        return None                    # an annulled or another magic item: nothing landed
    elif a.rarity == "rare":
        kind = "chaos" if gone else "exalt"
    if a.mods is not None and b.mods is not None:
        landed, removed = [*b.mods], []
        for m in a.mods:
            if m in landed:
                landed.remove(m)
            else:
                removed.append(m)
        if not landed and not removed and a.rarity == b.rarity:
            return Step("same", solved=True)
        return Step("annul" if removed and not landed else kind, tuple(landed), tuple(removed), True)
    pool, taken = a.pool, frozenset(g for m in a.mods or () for g in pool_mods(a.pool)[m]["groups"])
    if kind == "chaos":
        found = [(new, (old,)) for old in a.mods or () for back in [_without(a, old, change)] if back is not None
                 for new in cover(pool, back, 1 if back else 0, frozenset(g for m in a.mods if m != old for g in pool_mods(pool)[m]["groups"]))]
    else:
        found = [(new, ()) for new in cover(pool, change, 4 if kind == "alchemy" else 1, taken)]
        if not found and kind == "exalt":
            found = [(new, ()) for new in cover(pool, change, 2, taken)]
    one = found[0] if len(found) == 1 else None
    return Step("annul" if one[1] and not one[0] else kind, *one, True) if one else Step(kind)


KINDS_OF = {("normal", "normal"): "same", ("magic", "magic"): "augment", ("rare", "rare"): "exalt", ("normal", "magic"): "transmute",
            ("magic", "rare"): "regal", ("normal", "rare"): "alchemy"}


def _without(a: Item, mod: str, change: Totals) -> Totals | None:
    """What came in place of `mod`: the change with that modifier's own numbers put back. None when another one shares its line, so they aren't known."""
    lines = pool_mods(a.pool)[mod]["lines"]
    if any(s not in a.totals or s in pool_mods(a.pool)[m]["lines"] for s in lines for m in a.mods or () if m != mod):
        return None
    back = dict(change)
    for s in lines:
        back[s] = tuple(x + y for x, y in zip(change.get(s, (0,) * len(a.totals[s])), a.totals[s], strict=True))
    return {s: v for s, v in back.items() if any(abs(x) > 0.01 for x in v)}


# ---------------------------------------------------------------- following the items on the bench
class Bench:
    """The items seen lately. Give it each tooltip; it saves a row when one shows that an orb was used."""

    def __init__(self, version: str = "", clock=time.time) -> None:
        self.version, self.clock = version, clock
        self.items: list[Item] = []
        self.orbs: list[tuple[float, str]] = []

    def material(self, name: str) -> None:
        self.orbs = [*[o for o in self.orbs if o[1] != name][-19:], (self.clock(), name)]

    def item(self, new: Item) -> str:
        """What happened to it since it was seen last: "new", "same", or the kind of roll."""
        new.at = self.clock()
        steps = [(old, step) for old in reversed(self.items) if (step := step_between(old, new))]
        old, step = next((x for x in steps if x[1].kind == "same"), steps[0] if steps else (None, None))
        if not step:
            self.items = [*self.items[-39:], new]
            return "new"
        if step.kind == "unread":
            return "unread"            # looked at again a moment later; the item as it was known stays
        self.items.remove(old)
        level = new.level or old.level
        if new.mods is None and old.mods is not None and step.solved:
            new.mods = [m for m in old.mods if m not in step.removed] + list(step.landed)
        if step.kind != "same":
            new.waiting = [*old.waiting, self.roll(old, new, step)]
        else:
            new.waiting = old.waiting
        new.level = level
        self.items.append(new)
        if level:
            self.save(new)
        return step.kind

    def orb(self, old: Item, kind: str) -> tuple[str, str]:
        """The orb that was used, and how that is known. None when something else was looked at in between."""
        orbs = [(t, n) for t, n in self.orbs if not n.startswith("Omen ")]
        since = [n for t, n in orbs if t >= old.at]
        if since:
            return (since[-1], "seen") if all(ORBS.get(n, ("",))[0] == kind for n in since) else ("", "")
        last = next((n for t, n in reversed(orbs) if self.clock() - t < KNOWN_FOR and ORBS.get(n, ("",))[0] == kind), "")
        return last, "worked out" if last else ""

    def roll(self, old: Item, new: Item, step: Step) -> dict:
        now = datetime.fromtimestamp(new.at, timezone.utc)
        orb, how = self.orb(old, step.kind)
        side = lambda ids: [pool_mods(old.pool)[m]["generation_type"] for m in ids]
        left = [m for m in old.mods or () if m not in step.removed]
        full = 3 if new.rarity == "rare" else 1
        room = [s for s in ("prefix", "suffix") if side(left).count(s) < full]
        sure = step.solved and old.mods is not None and bool(orb) and not new.unread and not (old.rune or new.rune)
        return {"id": f"{now:%Y%m%dT%H%M%S%f}"[:18], "at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "base": old.base, "item_level": "", "rarity_before": old.rarity, "currency": orb,
                "currency_how": how, "side": room[0] if old.mods is not None and len(room) == 1 else "", "rarity_after": new.rarity, "sure": "yes" if sure else "no",
                "source": "screen", "unread": " / ".join(new.unread) if step.solved else " / ".join(sorted(difference(old.totals, new.totals))),
                "attempt_id": "", "game_version": self.version,
                "mods": [("before", m) for m in old.mods or ()] + [("landed", m) for m in step.landed] + [("removed", m) for m in step.removed],
                "omens": [n for t, n in self.orbs if n.startswith("Omen ") and t >= old.at], "pool": old.pool}

    def save(self, item: Item) -> None:
        for row in item.waiting:
            parts, omens, pool = row.pop("mods"), row.pop("omens"), row.pop("pool")
            records.add("rolls", row | {"item_level": item.level or "", "sure": row["sure"] if item.level else "no"})
            records.add("roll-mods", *({"at": row["at"], "roll_id": row["id"], "part": part, "modifier_id": m, "side": pool_mods(pool)[m]["generation_type"],
                                        "kind": "desecrated" if pool_mods(pool)[m]["domain"] == "desecrated" else "rolled"} for part, m in parts))
            records.add("roll-omens", *({"at": row["at"], "roll_id": row["id"], "omen": o} for o in omens))
        item.waiting = []

    def settle(self) -> int:
        """Saves what still waited for an item level: not countable, but kept. How many rolls that were."""
        waited = sum(len(item.waiting) for item in self.items)
        for item in self.items:
            self.save(item)
        return waited


class Watcher:
    """What tools/browsed.py runs in the background."""
    name = "crafting rolls"

    def __init__(self) -> None:
        self.bench: Bench | None = None
        self.place, self.before, self.read_at, self.shut = (0, 0), b"", 0.0, -KNOWN_FOR
        self.nothing = 0
        self.seen: Counter = Counter()

    def report(self) -> None:
        """A line in the log for each time the inventory was in use, so that a day without rolls can be explained."""
        waited = self.bench.settle() if self.bench else 0
        print(f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%SZ} crafting: {self.seen['texts']} texts read, {self.seen['orbs']} orbs, {self.seen['items']} items, "
              f"{self.seen['rolls']} rolls, {waited} of them without an item level", file=sys.stderr, flush=True)
        self.seen.clear()
        db.forget()                    # an open database couldn't be replaced by an update on Windows

    def step(self, look: Look | None) -> float:
        now = time.monotonic()
        open_ = look and alike(look.grey(INVENTORY.strip, (48, 7)), INVENTORY.shape) >= OPEN
        if not look or not open_ and now - self.shut > HIDDEN:
            if self.seen["texts"] and now - self.shut > SETTLE:
                self.report()
            if now - self.shut > KNOWN_FOR:
                self.bench = None
            return IDLE
        self.shut = now if open_ else self.shut
        x, y = look.pointer()
        moved = abs(x - self.place[0]) + abs(y - self.place[1]) > 6
        self.place = x, y
        if moved:
            self.nothing = 0
            return RESTING
        if now - self.read_at < (APART if self.nothing < 3 else 4 * APART):
            return RESTING
        where = (max(0, min(1920 - WIDE, x - WIDE // 2)), 0, WIDE, min(1080, y + BELOW))
        seen = look.grey(where, (56, 40))
        if self.before and alike(seen, self.before) > 0.98:
            return RESTING             # read already, and nothing changed
        self.before, self.read_at = seen, now
        self.take(look.words(where), (x, y))
        return RESTING

    def take(self, words: list[list], place: tuple[int, int]) -> str:
        self.bench = self.bench or Bench(map_times.game_version())
        self.seen["texts"] += 1
        if orb := material_of(words):
            self.bench.material(orb)
            self.seen["orbs"] += 1
            return orb
        item = item_of(words)
        self.nothing = 0 if item else self.nothing + 1
        self.shut = time.monotonic() if item else self.shut
        if not item:
            return ""
        item.place = place
        said = self.bench.item(item)
        self.seen["items"] += 1
        self.seen["rolls"] += said not in ("new", "same", "unread")
        if said == "unread":
            self.before = b""          # try once more
            self.nothing += 1
        return said
