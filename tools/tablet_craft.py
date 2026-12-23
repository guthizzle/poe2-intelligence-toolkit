#!/usr/bin/env python3
"""Which tablet type is worth rolling: profit per 100 blanks for every type, and the stash searches.

  python tools/tablet_craft.py list [--haircut 0.675] [--duds 1.0]
        every type ranked by profit per 100 blanks, at the low, middle and high odds
  python tools/tablet_craft.py show Ritual
        one type in full: what to do with each magic result, what sells for what, stash searches
  python tools/tablet_craft.py risk Ritual --blanks 100 [--blank 3c] [--runs 20000]
        how a batch really ends: worst tenth, middle, best tenth, and the chance of a loss
  python tools/tablet_craft.py strings
        test every stash search against the real text of every mod in data/item-mods

Reads projects/profit-crafting/tablets.json (odds, searches, price names); prices come from the newest
rows in data/prices. The model is the owner's method: Transmute + Augment, then for each suffix take whichever
pays most of selling it magic, Regal + Exalt, or Alchemy. Only suffixes are modelled, because outside
Irradiated Tablets no prefix was worth much alone; Irradiated is in tools/craft_profit.py.
Prices are asks. --haircut is what a sale brings compared with the ask (default sale_pace.SOLD_AT, the same in every craft tool); --duds is the share of worthless
rares that sell at all. Odds are counted from listings, not published. Stdlib only.
"""
from __future__ import annotations

import argparse
import itertools
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from craft_profit import load as load_crafts, cost as craft_cost, market as craft_market, value as craft_value  # noqa: E402
from prices import Book  # noqa: E402
import sale_pace  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "projects/profit-crafting/tablets.json"
OTHER = "anything else"


class Tablet:
    def __init__(self, name: str, t: dict, book: Book, odds: str = "mid", haircut: float = sale_pace.SOLD_AT, duds: float = 1.0,
                 blank: str | None = None):
        self.name, self.t, self.cut, self.duds, self.book = name, t, haircut, duds, book
        self.p = {k: m["p"][{"low": 0, "mid": 1, "high": 2}[odds]] for k, m in t["suffixes"].items()}
        self.p[OTHER] = 1 - sum(self.p.values())
        ref = lambda x: book.ref(x) * haircut  # noqa: E731
        self.blank = book.ref(t["blank"]) if blank is None else money(book, blank)
        self.dud = ref(t["dud"]) * duds
        self.rare1 = {k: ref(m["rare"]) if "rare" in m else self.dud for k, m in t["suffixes"].items()}
        self.magic = {k: ref(m["magic"]) for k, m in t["suffixes"].items() if m.get("magic")}
        self.pairs = {frozenset(k.split("+")): ref(x) for k, x in t["pairs"].items()}
        orb = lambda n: book.price(f"currency/{n}")  # noqa: E731
        self.start = self.blank + orb("Orb of Transmutation") + orb("Orb of Augmentation")
        self.alch_cost, self.finish_cost = orb("Orb of Alchemy"), orb("Regal Orb") + orb("Exalted Orb")
        self.plan = {s: self.best(s) for s in self.p}

    def rare(self, a: str, b: str) -> float:
        """What a rare with these two suffixes sells for."""
        one = max(self.rare1.get(a, self.dud), self.rare1.get(b, self.dud))
        return max(self.pairs.get(frozenset((a, b)), 0), one)

    def second(self, a: str) -> dict[str, float]:
        """Chances of the second suffix; 'anything else' is many mods, so it can come twice."""
        left = {k: v for k, v in self.p.items() if k != a or a == OTHER}
        total = sum(left.values())
        return {k: v / total for k, v in left.items()}

    def alch(self) -> float:
        return sum(pa * pb * self.rare(a, b) for a, pa in self.p.items() for b, pb in self.second(a).items())

    def best(self, s: str) -> tuple[str, float]:
        """(action, money back after its orbs) for a magic tablet with this suffix."""
        options = {"alchemy": self.alch() - self.alch_cost,
                   "regal + exalt": self.finish(s)}
        if s in self.magic:
            options["sell magic"] = self.magic[s]
        return max(options.items(), key=lambda o: o[1])

    def finish(self, s: str) -> float:
        """Average sale after Regal + Exalt on a magic tablet that has this suffix, orbs paid."""
        return sum(p * self.rare(s, b) for b, p in self.second(s).items()) - self.finish_cost

    def profit(self) -> float:
        return sum(p * self.plan[s][1] for s, p in self.p.items()) - self.start

    def most(self) -> float:
        """The blank price at which the profit is nothing."""
        return self.blank + self.profit()

    def roll(self, rng: random.Random) -> float:
        s = rng.choices(list(self.p), list(self.p.values()))[0]
        act = self.plan[s][0]
        if act == "sell magic":
            return self.magic[s] - self.start
        if act == "alchemy":
            s = rng.choices(list(self.p), list(self.p.values()))[0]
        nxt = self.second(s)
        got = self.rare(s, rng.choices(list(nxt), list(nxt.values()))[0])
        return got - (self.alch_cost if act == "alchemy" else self.finish_cost) - self.start

    def results(self) -> dict[str, float]:
        """Chance per blank of each result worth more than a dud."""
        out: dict[str, float] = {}

        def add(k: str, p: float) -> None:
            out[k] = out.get(k, 0) + p

        def rare(a: str, b: str, p: float) -> None:
            pair = frozenset((a, b))
            if pair in self.pairs:
                add("rare: " + " + ".join(sorted(pair)), p)
            else:
                top = max((a, b), key=lambda s: self.rare1.get(s, self.dud))
                add(f"rare: {top}" if self.rare1.get(top, 0) > self.dud else "rare: dud", p)

        for s, p in self.p.items():
            act = self.plan[s][0]
            if act == "sell magic":
                add(f"magic: {s}", p)
            elif act == "regal + exalt":
                for b, q in self.second(s).items():
                    rare(s, b, p * q)
            else:
                for a, pa in self.p.items():
                    for b, q in self.second(a).items():
                        rare(a, b, p * pa * q)
        return out

    def market(self) -> str:
        """The columns of sale_pace.HEAD: how many of its best-paying result are for sale, and its materials' trade."""
        s, named = self.t["suffixes"], {"rare: dud": (self.dud, self.t["dud"]["price"])}
        named |= {f"magic: {k}": (v, s[k]["magic"]["price"]) for k, v in self.magic.items()}
        named |= {f"rare: {k}": (v, s[k]["rare"]["price"]) for k, v in self.rare1.items() if "rare" in s[k]}
        named |= {"rare: " + " + ".join(sorted(k.split("+"))): (self.pairs[frozenset(k.split("+"))], x["price"]) for k, x in self.t["pairs"].items()}
        orbs = [f"currency/{n}" for n in ("Orb of Transmutation", "Orb of Augmentation", "Orb of Alchemy", "Regal Orb", "Exalted Orb")]
        return sale_pace.market(self.book, [(p * named[k][0], named[k][1]) for k, p in self.results().items()], orbs)


def money(book: Book, text: str) -> float:
    """'3c' (Chaos Orbs) or '0.12' (divines), in divines."""
    return float(text[:-1]) * book.price("currency/Chaos Orb") if text.lower().endswith("c") else float(text)


def data() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))["types"]


def cmd_list(a) -> None:
    book, rows = Book(), []
    for name, t in data().items():
        lo, mid, hi = (Tablet(name, t, book, o, a.haircut, a.duds) for o in ("low", "mid", "high"))
        rows.append((name, mid.start, lo.profit(), mid.profit(), hi.profit(), mid.market()))
    for c in load_crafts(book)["crafts"]:
        if c["id"] == "tablet-transmute":
            k = craft_cost(c)
            rows.append(("Irradiated", k, None, craft_value(c, a.haircut) - k, None, craft_market(c, book)))
    print(f"{book.stamp()}\n{sale_pace.assumption(a.haircut)}\nper 100 blanks, {a.duds:.0%} of duds sold (Irradiated: all)\n"
          + "\n".join(sale_pace.LEGEND.splitlines()[:2]))
    print(f"{'type':12}{'spend':>8}{'low':>9}{'middle':>9}{'high':>9}{'return':>9}{sale_pace.HEAD}")
    f = lambda x: f"{100 * x:+9.1f}" if x is not None else f"{'':9}"  # noqa: E731
    for name, k, lo, mid, hi, supply in sorted(rows, key=lambda r: -r[3]):
        print(f"{name:12}{100 * k:8.1f}{f(lo)}{f(mid)}{f(hi)}{mid / k:+9.0%}{supply}")


def pick(name: str) -> tuple[str, dict]:
    for k, t in data().items():
        if k.lower() == name.lower():
            return k, t
    sys.exit(f"no type {name!r}; have: {', '.join(data())}")


def cmd_show(a) -> None:
    book = Book()
    name, t = pick(a.type)
    x = Tablet(name, t, book, "mid", a.haircut, a.duds, a.blank)
    print(f"{name} Tablet\n{book.stamp()}\n{sale_pace.assumption(a.haircut)}\nblank {x.blank:.3f} div, profit per 100: {100 * x.profit():+.1f}")
    low, chaos = Tablet(name, t, book, "low", a.haircut, a.duds, a.blank), book.price("currency/Chaos Orb")
    print("most to pay for a blank, in chaos: " + ", ".join(
        f"{x0.most() / chaos:.1f} ({odds} odds)" for x0, odds in ((x, "middle"), (low, "low"))) + "; above it the craft loses")
    print("after Transmute + Augment")
    for s, (act, v) in x.plan.items():
        print(f"  {s:24}{x.p[s]:7.1%}  {act:14} worth {v:.3f}")
    print("results per blank")
    for k, p in sorted(x.results().items(), key=lambda r: r[1]):
        print(f"  {k:44}{p:7.2%}")
    print("buying magic tablets that already have the suffix, then Regal + Exalt")
    for s, m in t["suffixes"].items():
        key = f"{name} Tablet magic, 10 uses, {s}"
        if key.lower() in book.rows:
            ask = book.price(key, 3)
            print(f"  {s:32} costs {ask:.3f}, profit each {x.finish(s) - ask:+.3f}")
    print("stash searches")
    for s in t["searches"]:
        print(f"  {s['for']}: {s['text']}")


def cmd_risk(a) -> None:
    name, t = pick(a.type)
    rng, book = random.Random(a.seed), Book()
    x = Tablet(name, t, book, a.odds, a.haircut, a.duds, a.blank)
    ends = sorted(sum(x.roll(rng) for _ in range(a.blanks)) for _ in range(a.runs))
    print(f"{name}, {a.blanks} blanks costing {a.blanks * x.start:.1f} div, {a.odds} odds: worst tenth {ends[a.runs // 10]:+.1f}, "
          f"middle {ends[a.runs // 2]:+.1f}, best tenth {ends[a.runs * 9 // 10]:+.1f}, chance of a loss "
          f"{sum(e < 0 for e in ends) / a.runs:.0%}")


def pool(name: str) -> list[tuple[str, str, str]]:
    """[(kind, affix, text)] of every mod the type can roll."""
    out, kind = [], ""
    path = ROOT / f"data/item-mods/pools/tablet-{name.lower()}-tablet.md"
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            kind = line.split()[1]
        c = [x.strip() for x in line.split("|")]
        if len(c) > 7 and c[2].startswith("T1"):
            out.append((kind, c[4], re.sub(r"\((\d+)-\d+\)", r"\1", c[5])))
    return out


def matches(search: str, text: str) -> bool:
    """The stash search: every quoted part must be found, and | means either."""
    return all(re.search(p, text.lower()) for p in re.findall(r'"([^"]+)"', search))


def cmd_strings(a) -> None:
    bad = 0
    for name, t in data().items():
        mods = pool(name)
        suffixes = [m for m in mods if m[0] == "suffix"]
        prefixes = [m for m in mods if m[0] == "prefix"]
        want_text = {k: m["text"].lower() for k, m in t["suffixes"].items()}
        for k, w in want_text.items():
            if sum(w in m[2].lower() for m in suffixes) != 1:
                sys.exit(f"{name}: {k!r} does not name exactly one suffix")
        key = lambda m: next((k for k, w in want_text.items() if w in m[2].lower()), OTHER)  # noqa: E731
        base = f"{name} Tablet\n{t['implicit']}\n10 uses remaining\n"
        for s in t["searches"]:
            groups = [frozenset(x.split("+")) for x in s["hits"]]
            fails = 0
            cases = []
            for p in prefixes:  # magic: the affix names are part of the item's name
                for q in suffixes:
                    cases.append((f"{p[1]} {name} Tablet {q[1]}\n{base}{p[2]}\n{q[2]}", {key(q)}))
            for p2 in itertools.combinations(prefixes, 2):
                for q2 in itertools.combinations(suffixes, 2):
                    cases.append((base + "\n".join(m[2] for m in p2 + q2), {key(q) for q in q2}))
            for text, have in cases:
                fails += matches(s["text"], text) != any(g <= have for g in groups)
            bad += fails
            print(f"{name:11}{s['text']:62}{'ok' if not fails else f'{fails} WRONG'} ({len(cases)} tablets)")
    sys.exit(1 if bad else 0)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.set_defaults(f=cmd_list)
    q = sub.add_parser("show"); q.add_argument("type"); q.set_defaults(f=cmd_show)
    r = sub.add_parser("risk"); r.add_argument("type"); r.set_defaults(f=cmd_risk)
    r.add_argument("--blanks", type=int, default=100); r.add_argument("--runs", type=int, default=20000)
    r.add_argument("--odds", choices=("low", "mid", "high"), default="mid"); r.add_argument("--seed", type=int, default=1)
    for x in (p, q, r):
        x.add_argument("--haircut", type=float, default=sale_pace.SOLD_AT)
        x.add_argument("--duds", type=float, default=1.0)
    for x in (q, r):
        x.add_argument("--blank", metavar="PRICE", help="what a blank costs now, '3c' or divines, instead of the saved price")
    s = sub.add_parser("strings"); s.set_defaults(f=cmd_strings)
    a = ap.parse_args()
    try:
        a.f(a)
    except KeyError as e:
        if not str(e.args[0]).startswith("no price for"):
            raise
        raise SystemExit(f"tablets can't be scored: {e.args[0]}. Add what you know with python tools/prices.py add") from None


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
