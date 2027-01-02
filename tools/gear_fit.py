"""Which modifier goes on which item, so that a set reaches its targets and holds the lines wanted most. Used by make_gear.py; no command of its own.

Pure: no PoB, no files, no chance, so the same wishes always give the same set. An item has a list of bases, each with the modifiers it can roll; a modifier
has a side, groups that exclude each other, a tier (1 is the best it can have here), what it adds to each target and what it is worth as a wish."""
from __future__ import annotations

from dataclasses import dataclass, field

SHORT = 100.0     # what missing all of a target costs, beside 10 for the line wanted most: a target comes first
AT_ALL = 12.0     # and what being short of it at all does, or the last few percent would never be worth a modifier


@dataclass(frozen=True)
class Line:
    key: str                    # the modifier's id, or a rune's name
    side: str                   # prefix, suffix, rune
    groups: frozenset[str]
    tier: int                   # 1 is the best; 0 never counts against the grade, as it has only one
    adds: tuple[float, ...]     # to each target
    worth: float
    asked: float = 0.0          # the part of worth that a wish gives, not a measurement
    once: str = ""              # an item has one of each such kind at most: desecrated, crafted. For a rune: the kind a character wears one of
    row: dict = field(default_factory=dict, compare=False, hash=False)


@dataclass(frozen=True)
class Base:
    name: str
    adds: tuple[float, ...]     # its implicits
    worth: float
    lines: tuple[Line, ...]
    sides: dict = field(compare=False, hash=False)      # {"prefix": 3, "suffix": 3}
    runes: tuple[Line, ...] = ()
    holes: int = 0


@dataclass
class Item:
    bases: list[Base]
    tiers: tuple[int, ...]      # how good its best, second best... modifier may be
    times: int = 1              # 2: another slot copies it
    base: Base | None = None
    lines: list[Line] = field(default_factory=list)
    runes: list[Line] = field(default_factory=list)

    def room(self, new: Line, without: int = -1) -> bool:
        rest = [x for i, x in enumerate(self.lines) if i != without]
        if len(rest) >= len(self.tiers) or sum(x.side == new.side for x in rest) >= self.base.sides[new.side] or any(x.groups & new.groups for x in rest):
            return False
        if new.once and any(x.once == new.once for x in rest):
            return False
        have = sorted([x.tier for x in rest if x.tier] + ([new.tier] if new.tier else []))
        free = len(rest) + 1 - len(have)      # those with one tier only take the worst places
        return all(t >= least for t, least in zip(reversed(have), reversed(self.tiers[:len(self.tiers) - free])))

    def adds(self, n: int) -> list[float]:
        return [self.times * (self.base.adds[k] + sum(x.adds[k] for x in self.lines) + sum(x.adds[k] for x in self.runes)) for k in range(n)]

    def worth(self) -> float:
        return self.times * (self.base.worth + sum(x.worth for x in self.lines) + sum(x.worth for x in self.runes))


class Fit:
    def __init__(self, items: dict[str, Item], have: list[float], want: list[float]):
        """have: what the character has of each target without these items. want: how much it has to be."""
        self.items, self.have, self.want = items, have, want
        self.n = len(want)
        for x in items.values():
            x.base = x.base or x.bases[0]

    def total(self, but: str = "") -> list[float]:
        rows = [x.adds(self.n) for s, x in self.items.items() if s != but]
        return [h + sum(r[k] for r in rows) for k, h in enumerate(self.have)]

    def missing(self, total: list[float]) -> float:
        cost = 0.0
        for have, want in zip(total, self.want):
            if want > 0 and have < want - 1e-9:
                cost += AT_ALL + SHORT * min(1.5, (want - have) / want)
        return cost

    def score(self) -> float:
        return sum(x.worth() for x in self.items.values()) - self.missing(self.total())

    def solve(self) -> None:
        for _ in range(12):
            was = self.score()
            for slot in self.items:
                self.rebuild(slot)
            self.runes()
            for slot in self.items:
                self.swaps(slot)
            self.pairs()
            if self.score() <= was + 1e-6:
                return

    def value(self, rest: list[float], x: Item) -> float:
        return x.worth() - self.missing([a + b for a, b in zip(rest, x.adds(self.n))])

    def rebuild(self, slot: str) -> None:
        """The item from nothing on each of its bases, the best line first; kept when that is better than it was."""
        x, rest = self.items[slot], self.total(slot)
        best = self.value(rest, x), x.base, x.lines, x.runes
        for base in x.bases:
            x.base, x.lines, x.runes = base, [], self.fitting(base, x.runes)
            now = self.value(rest, x)
            while True:
                got = None
                for new in base.lines:
                    if x.room(new):
                        x.lines.append(new)
                        v = self.value(rest, x)
                        x.lines.pop()
                        if v > now + 1e-6 and (got is None or v > got[0] + 1e-9):
                            got = v, new
                if not got:
                    break
                now = got[0]
                x.lines.append(got[1])
            if now > best[0] + 1e-6:
                best = now, x.base, x.lines, x.runes
        _, x.base, x.lines, x.runes = best

    @staticmethod
    def fitting(base: Base, runes: list[Line]) -> list[Line]:
        known = {r.key: r for r in base.runes}
        return [known[r.key] for r in runes if r.key in known][:base.holes]

    def swaps(self, slot: str) -> None:
        x, rest = self.items[slot], self.total(slot)
        now = self.value(rest, x)
        while True:
            got = None
            for i in (*range(len(x.lines)), -1):
                for new in x.base.lines:
                    if not x.room(new, i):
                        continue
                    was = list(x.lines)
                    x.lines = [*was[:i], new, *was[i + 1:]] if i >= 0 else [*was, new]
                    v = self.value(rest, x)
                    if v > now + 1e-6 and (got is None or v > got[0] + 1e-9):
                        got = v, x.lines
                    x.lines = was
            if not got:
                return
            now, x.lines = got

    def worn_once(self, but: tuple[str, int]) -> set[str]:
        return {r.once for s, x in self.items.items() for j, r in enumerate(x.runes) if r.once and (s, j) != but}

    def runes(self) -> None:
        """Every socket the rune that does most, one at a time."""
        for slot, x in self.items.items():
            for i in range(x.base.holes):
                rest, was = self.total(slot), list(x.runes)
                best = (self.value(rest, x), was) if len(was) > i else None
                taken = self.worn_once((slot, i))
                for r in x.base.runes:
                    if r.once and r.once in taken:
                        continue
                    x.runes = [*was[:i], r, *was[i + 1:]]
                    v = self.value(rest, x)
                    if best is None or v > best[0] + 1e-6:
                        best = v, x.runes
                x.runes = best[1] if best else was

    def pairs(self) -> None:
        """A need moves from one item to another when that frees a better line: neither change helps alone."""
        slots = list(self.items)
        for a in slots:
            for b in slots:
                if a != b:
                    self.pair(a, b)

    def pair(self, a: str, b: str) -> None:
        x, y = self.items[a], self.items[b]
        rest = [t - q for t, q in zip(self.total(a), y.adds(self.n))]
        now = x.worth() + y.worth() - self.missing([r + p + q for r, p, q in zip(rest, x.adds(self.n), y.adds(self.n))])
        wishes = sorted((z for z in x.base.lines if z.worth > 0), key=lambda z: -z.worth)[:12]
        needs = [z for z in y.base.lines if any(z.adds)]
        ys = []       # every way to give y one need more, once
        for j in (*range(len(y.lines)), -1):
            for z in needs:
                if y.room(z, j):
                    new = [*y.lines[:j], z, *y.lines[j + 1:]] if j >= 0 else [*y.lines, z]
                    was, y.lines = y.lines, new
                    ys.append((y.worth(), y.adds(self.n), new))
                    y.lines = was
        best = None
        for i, old in enumerate(x.lines):
            if not any(old.adds):
                continue
            for w in wishes:
                if not x.room(w, i):
                    continue
                was, x.lines = x.lines, [*x.lines[:i], w, *x.lines[i + 1:]]
                worth, base = x.worth(), [r + p for r, p in zip(rest, x.adds(self.n))]
                new, x.lines = x.lines, was
                for yw, ya, lines in ys:
                    v = worth + yw - self.missing([p + q for p, q in zip(base, ya)])
                    if v > now + 1e-6 and (best is None or v > best[0] + 1e-9):
                        best = v, new, lines
        if best:
            _, x.lines, y.lines = best
