"""Which base and which modifiers a saved item's words mean: the ids behind the foreign keys of db/records.sqlite. tools/records.py asks it when it reads a save in.

A line gets a modifier's id only when the game's tables say that the item's base can have that modifier, and by which way (`WAYS`). Every other line keeps its words and
says in `unlinked` why it has no id. Nothing is put on a near match. The game's tables come from tools/db.py. Not a command. Stdlib only.
"""
from __future__ import annotations

import functools
import re
import sqlite3
from collections import defaultdict
from typing import NamedTuple

import mod_weights

RULES = 3   # raise it with every change to how words are matched: each copy then matches its saved rows again
KINDS = {"": "own", "F": "fractured", "D": "desecrated", "C": "crafted", "I": "implicit", "E": "enchant", "R": "rune"}   # the mark of a saved line -> what it is
UNLOCKED = {"berserking", "marksman", "soul", "decay", "chronomancy"}   # what a socketed rune's "Can roll ... modifiers" allows
BREACH = {"genesis_tree_caster", "genesis_tree_minion", "breach_desecration"}   # only what the Genesis Tree gives birth to: rings, amulets and belts
BORN = {"Ring", "Amulet", "Belt"}
WAYS = {"pool": "an ordinary modifier of this base", "desecrated": "from a bone, on this base", "blood": "from a bloodvial, on this base", "essence": "an essence or alloy gives it",
        "unlocked": "a rune lets items roll it", "breach": "from the Genesis Tree", "corrupted": "from corrupting this base", "base": "the base's own line", "rune": "a rune, core or idol gives it",
        "anointed": "a passive the amulet allocates"}
SIDES = {"P": "prefix", "S": "suffix"}
SPAN = re.compile(r"(-?)\((-?[\d.]+)-(-?[\d.]+)\)|(?<![\w.])(-?\d+(?:\.\d+)?)")
NUMBER = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?")
MARKED = re.compile(r"(?:([A-Z]):)?(.*?)(?: \{([^}]*)\})?", re.S)


class Part(NamedTuple):
    """One line of a modifier: its words with # for numbers, and the least and most of each number."""
    shape: str
    spans: tuple[tuple[float, float], ...]


class Mod(NamedTuple):
    id: str
    domain: str
    side: str
    parts: tuple[Part, ...]
    labels: frozenset[str]


class Line(NamedTuple):
    """One line of an item: the words as shown, the stat (words with #), its numbers, and the modifier behind it."""
    n: int
    kind: str
    side: str | None
    tier: int | None
    text: str
    stat: str
    value: float | None
    value_2: float | None
    modifier_id: str | None
    came_from: str | None
    in_range: int | None      # 0: beyond what the tier gives by itself, as catalysts and sanctifying do
    unlinked: str | None


def _part(text: str) -> Part:
    def span(m: re.Match) -> tuple[float, float]:
        if m[4]:
            return float(m[4]), float(m[4])
        ends = [float(x) * (-1 if m[1] else 1) for x in (m[2], m[3])]
        return min(ends), max(ends)
    return Part(mod_weights.shape(text), tuple(span(m) for m in SPAN.finditer(text)))


def _fits(part: Part, numbers: tuple[float, ...]) -> bool:
    return len(numbers) == len(part.spans) and all(a <= x <= b for x, (a, b) in zip(numbers, part.spans))


class Links:
    """The game's bases and modifiers, ready to be matched. con: db.game()."""

    def __init__(self, con: sqlite3.Connection):
        self.by_name: dict[str, list[tuple]] = defaultdict(list)
        self.bases = {}
        for row in con.execute("select id, name, class, pool, release_state from item_base"):
            self.bases[row[0]] = row
            self.by_name[row[1].lower()].append(row)
        self.longest = sorted(self.by_name, key=len, reverse=True)
        self.unplaced = {i for i, in con.execute("select modifier_id from modifier_label where kind = 'essence' and modifier_id not in (select modifier_id from essence where modifier_id is not null)")}   # an essence's, with no word on which items
        labels, self.pools = defaultdict(set), defaultdict(dict)
        for i, label in con.execute("select modifier_id, label from modifier_label where kind = 'rolls_on'"):
            labels[i].add(label)
        for i, pool, tier in con.execute("select modifier_id, pool, tier from pool_modifier"):
            self.pools[pool][i] = tier
        self.given: dict[str, set[str]] = defaultdict(set)
        for i, kind in con.execute("select e.modifier_id, c.class from essence e join essence_class c on c.essence_id = e.id where e.modifier_id is not null"):
            self.given[i].add(kind)
        self.with_line: dict[str, list[Mod]] = defaultdict(list)
        for i, domain, kind, text in con.execute("select id, domain, kind, text from modifier where kind != 'implicit'"):
            m = Mod(i, domain, kind, tuple(_part(x) for x in text.replace(" (Local)", "").split("\n")), frozenset(labels[i]))
            for s in {p.shape for p in m.parts}:
                self.with_line[s].append(m)
        self.passives = {n.lower() for n, in con.execute("select name from passive")}
        self.implicits: dict[str, dict[str, str | None]] = defaultdict(dict)   # base -> its own lines -> the modifier behind each
        for i, m, text in con.execute("select base_id, modifier_id, text from base_line where kind = 'implicit'"):
            self.implicits[i] |= {mod_weights.shape(x).rstrip("s"): m for x in text.replace(" (Local)", "").split("\n")}   # "Has 1 Charm Slot", "Has 2 Charm Slots"
        self.runes = {mod_weights.shape(x) for grants, bonded in con.execute("select grants, bonded from socketable") for t in (grants, bonded and f"Bonded: {bonded}", bonded) if t for x in t.split(" / ")}

    # ------------------------------------------------------------ the base
    @functools.lru_cache(None)
    def base(self, name: str | None) -> tuple[str | None, str | None, str | None]:
        """(base id, the unique's name, why there is no id). A magic item's name holds its base, a unique's stands before it: "Northpaw, Suede Bracers"."""
        if not name:
            return None, None, None
        if not self.bases:
            return None, None, "this copy has no game tables yet (python tools/setup_toolkit.py)"
        unique, comma, rest = name.rpartition(", ")
        said = (rest if comma else name).lower()
        found = self.by_name.get(said) or next((self.by_name[n] for n in self.longest if n in said and re.search(rf"(?<!\w){re.escape(n)}(?!\w)", said)), None)
        if not found:
            return None, unique or None, "no such base in the game's tables"
        real = [b for b in found if b[4] == "released"] or found
        return (real[0][0], unique or None, None) if len(real) == 1 else (None, unique or None, f"{len(real)} bases share this name")

    # ------------------------------------------------------------ the lines
    def way(self, m: Mod, base: tuple) -> str | None:
        """How this base can come to have the modifier; None when it can't."""
        _, _, kind, pool, _ = base
        if m.id in self.pools.get(pool, ()):
            return "corrupted" if m.side == "corrupted" else {"desecrated": "desecrated", "conquerors": "blood"}.get(m.domain, "pool") if m.side in SIDES.values() else None
        if kind in self.given.get(m.id, ()):
            return "essence"
        if m.labels & UNLOCKED:
            return "unlocked"
        return "breach" if m.labels & BREACH and kind in BORN else None

    def lines(self, base_id: str | None, saved: tuple[str, ...], unique: bool = False) -> list[Line]:
        """Every line of an item. A unique's own lines belong to it, so no modifier is looked for. saved: its lines as listings keep them, "F:+45 to maximum Life {P1}"; a mark says what it is, a tier what the trade site calls it."""
        rows = []
        for entry in saved:
            mark, words, tier = MARKED.fullmatch(entry).groups()
            side, level = SIDES.get((tier or "")[:1]), re.fullmatch(r"[PS](\d+)", tier or "")
            for text in words.split(" / "):
                rows.append([KINDS.get(mark or "", "own"), tier or "", side, int(level[1]) if level else None, text, mod_weights.shape(text), tuple(float(x) for x in NUMBER.findall(text))])
        base = self.bases.get(base_id)
        unique = unique or not any(r[1] for r in rows) and any(r[0] == "own" and r[5] not in self.with_line for r in rows)   # saved by its base's name, as item_value.is_unique tells them
        found = self._match(base, rows, unique) if base else {}
        out = []
        for n, (kind, _, side, level, text, stat, numbers) in enumerate(rows, 1):
            link, why = found.get(n - 1), None
            if link is None:
                if not base:
                    why = "the base isn't known"
                elif kind == "implicit" and stat.rstrip("s") in self.implicits[base[0]]:
                    link = (self.implicits[base[0]][stat.rstrip("s")], "base", None)
                elif kind == "rune" and stat in self.runes:
                    link = (None, "rune", None)
                elif kind == "enchant" and text.lower().removeprefix("allocates ") in self.passives:
                    link = (None, "anointed", None)
                elif unique and kind == "own":
                    why = "a unique's own line"
                else:
                    why = "no such line in the game's tables" if stat not in self.with_line else self._why(base, kind, side, stat)
            i, way, ok = link or (None, None, None)
            out.append(Line(n, kind, side or (i and self.side_of(i)), level, text, stat, *(*numbers, None, None)[:2], i, way, ok, why))
        return out

    @functools.lru_cache(None)
    def side_of(self, modifier_id: str) -> str | None:
        return next((m.side for ms in self.with_line.values() for m in ms if m.id == modifier_id and m.side in SIDES.values()), None)

    def _why(self, base: tuple, kind: str, side: str | None, stat: str) -> str:
        able = self._able(base, kind, side, stat) or self._able(base, kind, None, stat)
        if not able:
            return "the game has this line, but not on this base"
        return "several modifiers fit" if any(len(m.parts) == 1 for m, _ in able) else "only part of a modifier with more lines"

    @functools.lru_cache(None)
    def _able(self, base: tuple, kind: str, side: str | None, stat: str) -> tuple[tuple[Mod, str], ...]:
        """The modifiers with such a line that this base can have, as this kind of line."""
        if kind in ("implicit", "rune"):
            return ()
        got = [(m, w) for m in self.with_line.get(stat, ()) if (w := self.way(m, base) or ("essence" if kind == "crafted" and m.id in self.unplaced else None)) and (w == "corrupted") == (kind == "enchant") and (not side or m.side == side)]
        first = {"desecrated": ("desecrated", "breach"), "crafted": ("essence",)}.get(kind, ("pool",))   # where such a line usually comes from
        return tuple(sorted(got, key=lambda x: x[1] not in first))

    def _match(self, base: tuple, rows: list[list], unique: bool) -> dict[int, tuple[str, str, int]]:
        """Line -> (modifier, way, in range). A modifier with several lines goes first, when all of them stand on the item under one mark and tier."""
        out: dict[int, tuple] = {}
        # First those whose numbers its tier gives, then those a catalyst or sanctifying has raised. Last the same without the side: some items hold a line on the other one.
        for strict, sided in ((True, True), (False, True), (True, False), (False, False)):
            for at, (kind, tier, side, level, _, stat, numbers) in enumerate(rows):
                if at in out or unique and kind == "own" or not sided and not side:
                    continue
                able = self._able(base, kind, side if sided else None, stat)
                if not able:
                    continue
                whole = []
                for m, way in able:
                    if len(m.parts) < 2:
                        continue
                    spots = self._spots(m, at, rows, out, strict)
                    if spots and (tier or not any(len(o.parts) == 1 for o, _ in able)):
                        whole.append((m, way, spots))
                if one := self._only(base, [(m, w) for m, w, _ in whole], level, strict):
                    out |= dict.fromkeys(next(s for m, _, s in whole if m.id == one[0]), (*one, int(strict)))
                    continue
                single = [(m, w) for m, w in able if len(m.parts) == 1 and (_fits(m.parts[0], numbers) or not strict and len(numbers) == len(m.parts[0].spans))]
                one = self._only(base, single, level, strict)
                if one and not (strict and self._raised(base, able, one[0], level)):
                    out[at] = (*one, int(strict))
        return out

    def _raised(self, base: tuple, able: tuple, found: str, level: int | None) -> bool:
        """The number belongs to a better tier than the site names, and the named one is there: a catalyst or sanctifying raised it out of its own range."""
        pool = self.pools.get(base[3], {})
        return level is not None and (pool.get(found) or level) < level and any(len(m.parts) == 1 and pool.get(m.id) == level for m, _ in able)

    @staticmethod
    def _spots(m: Mod, at: int, rows: list[list], taken: dict, strict: bool) -> tuple[int, ...] | None:
        """The places of all lines of the modifier, this one among them; None when one is missing."""
        spots: list[int] = []
        for p in m.parts:
            fits = [i for i, r in enumerate(rows) if i not in taken and i not in spots and r[:2] == rows[at][:2] and r[5] == p.shape
                    and (_fits(p, r[6]) or not strict and len(r[6]) == len(p.spans))]
            if not fits:
                return None
            spots.append(at if at in fits else min(fits, key=lambda i: abs(i - at)))
        return tuple(spots) if at in spots else None

    def _only(self, base: tuple, able: list[tuple[Mod, str]], level: int | None, strict: bool) -> tuple[str, str] | None:
        """The one modifier left, or None. The site's tier decides between several; a raised line needs that tier to say which one it was."""
        if not able:
            return None
        pool = self.pools.get(base[3], {})
        named = [(m, w) for m, w in able if level is not None and pool.get(m.id) == level]
        if not named and level is not None and not any(m.id in pool for m, _ in able) and len({w for _, w in able}) == 1:   # no pool counts its tiers: the best one is 1
            ranked = sorted(able, key=lambda x: [-b for p in x[0].parts for _, b in p.spans])
            named = ranked[level - 1:level] if not strict else []
        if not strict:
            alone = {m.id for m, _ in able}
            able = named or (able if len(alone) == 1 else [])
        elif len(able) > 1:
            able = named or able
        if len(able) > 1:   # the way such a line usually comes
            able = [x for x in able if x[1] == able[0][1]]
        return (able[0][0].id, able[0][1]) if len(able) == 1 else None

