"""Invents craft routes from the game's rules, the weights and saved prices, for tools/craft.py. It reads no list of crafts and no notes.

1. What sells: every modifier the base can roll is put on good saved listings, and what that does to the price says which lines are worth something.
2. Every way: from every kind of start on sale, the engine (projects/craft-planner/finder.js) tries every orb, omen, essence, bone and forgemark at every point.
3. The plan: at each point the best of going on, changing course or selling as it stands. What a miss still brings or can become counts in every step before it.
4. The check: the plan is played on fresh dice with real items. Prices are first learned from half of the listings. The other half, which the plan has never seen,
   judges it. Without this a search always promises too much: it picks what luck priced too high.

Nothing is assumed to be owned. Not a command. Stdlib only.
"""
from __future__ import annotations

import bisect
import functools
import json
import math
import random
import re
import statistics
import subprocess
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

import craft_buyers
import craft_market as market
import craft_rules
import craft_sim
import listings
import metrics
import mods
import value_model

ENGINE = mods.ROOT / "projects/craft-planner/finder.js"
WORTH = 1.35       # a line that makes the item less than this many times dearer is called junk
STEP = 2.0         # lines of one kind whose effect differs by less than this count as the same
FINER = 1.4        # the same with an aim, which has fewer lines to tell apart
GAIN = 0.3         # divines a step has to bring over selling now: finding and buying one more material takes the owner 10 seconds or so, and plans of 45 places had steps that earned 0.1
NAMED = 5          # so many kinds of line a side are told apart, as a weapon has five that give damage; other good ones count by how good they are
SEEN = 3           # saved listings of the slot with a line before its worth is believed: the model guesses high for a line it hardly met
ALSO = "another good line"   # a line that adds to the price but isn't among the few named for its side
RUNE = "Greater Iron Rune"   # what a finished weapon or armour gets in its free sockets
SANCTIFY, SPREAD = "Omen of Sanctification", (0.78, 1.22)   # what it multiplies each line by [crafting/omens]
LEARN = 4          # rounds after the last digging, of playing the plan and correcting the prices and odds of the places it really comes to
LEARN_AIM = 14     # rounds in all with an aim, half in a first look
LEARN_OWN = 24     # the same for a piece somebody keeps: each round also finds a better worth for a finished one
RIVALS = 800       # plays of each step that is played against its rivals: two steps 5 div apart at a place met by one craft in twenty can be told apart
TRIES = 100        # plays of each start a round
ENOUGH = 12        # saved listings of a base that are needed to price what comes out
SHORT = 500        # places: a search of no more than this is a first look, with few rounds
EXPLORE = 400      # places looked at first when there is an aim: the digging then does the work. Counted, not timed, so that a search finds the same again
WIDE = 300         # the same without one; the rest of a search digs where the plan leads. 1,500 looked at widely left a plan that made 1.6 divines where 300 and digging made 11
FIRST = 4          # rounds of digging in a first look
CLOSE = 3          # starts followed to an aim for each number of lines they still miss
DIG = 100          # places opened that way a round
DOUBT = 0.35       # how far a price from one example is lowered; from n examples by this over the root of n. A plan picks what looks dear, so what few examples show is mostly luck
TOTALS = {   # what an aim can ask as a total -> its name in finder.js, and the lines that add to it
    "energy shield": ("Energy Shield", r"(^|/ )(\+#|#% increased) .*energy shield( /|$)"), "evasion": ("Evasion", r"(^|/ )(\+#|#% increased) .*evasion( rating| and energy shield)?( /|$)"), "armour": ("Armour", r"(^|/ )(\+#|#% increased) .*armour(,? and .*)?( /|$)"),
    "elemental resistance": ("Elemental Resistance", r"to (all Elemental|Fire|Cold|Lightning)\b.* Resistance"), "damage per second": ("Damage per second", r"^adds # to # .*damage$|#% increased (physical damage|attack speed)")}
GUIDE = 4.0        # with an aim, how much sooner places with one more of its lines are looked at
TWICE = 2          # a start worked out at more than so many times its ask shows a price that is wrong, not a bargain
LONG = 3000        # uses after which a play is given up
KEEP = "for own use: "   # how the words of such an aim begin
OWN_TRIES = 200    # the same for a piece somebody keeps: how often a try finishes it steers everything there
USES = (6000, 40000)   # but no more tries once this many uses were played, in a round and in the check: a plan that rolls until it hits takes hundreds each, and nearly every try of it finishes
EASY = 0.1         # of what it sells for: as much may be lost for a plan with one step for all items that look the same
MANY = 12000       # crafts played to see what each place ends with, once the test told what damage is worth
SURELY, CURVE = 30, 100   # test items a place needs before their own average says more than their damage does, and test weapons before damage has a price
SHOWS = 5          # items that ended at a place in the test before one of them stands for it
FINISHED = 3       # tries of a round that must finish it before their cost is believed
PLAIN = 8          # examples an old price of a place is worth beside those a round brings


class Engine:
    def __init__(self):
        self.run = subprocess.Popen(["node", "--max-old-space-size=4000", str(ENGINE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")

    def __call__(self, do: str, **task):
        self.run.stdin.write(json.dumps({"do": do, **task}) + "\n")
        self.run.stdin.flush()
        answer = json.loads(self.run.stdout.readline() or '{"failed": "the engine stopped"}')
        if "failed" in answer:
            raise RuntimeError(f"finder.js, {do}: {answer['failed']}")
        return answer["ok"]

    def look(self, items: list[dict]) -> list[dict]:
        return self("look", items=items)


UNSEEN, UNSEEN_COST = 6, 1.0   # starts nobody listed that a search looks at, and what one is counted at until its price is known


def odd_key(text: str) -> str:
    """How finder.js names a line the base can't roll: sim.js norm()."""
    return "~" + re.sub(r"\s+", " ", re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)|\d+(?:\.\d+)?", "#", text.lower().replace("\n", " / "))).strip()


def by_hits(effect: dict, more: dict) -> dict:
    """What lines of damage are worth, by what they add to it: one power of the damage for all of them. Judged each by its few listings, Cold of 77 to 115 counted one day and the
    next day it was told to be replaced as worthless, while Lightning that adds as much was kept (2027-01-01)."""
    total = sum(x * x for x in more.values())
    power = sum(x * math.log(effect[k]) for k, x in more.items() if k in effect) / total if total else 0
    return {k: math.exp(power * x) for k, x in more.items()} if power > 0 else {}


def mids(text: str) -> float:
    """How high a line rolls: the sum of its numbers, the middle of each range."""
    return sum((float(a) + float(b)) / 2 if b else float(a or c) for a, b, c in re.findall(r"\((-?[\d.]+)-(-?[\d.]+)\)|(-?\d+(?:\.\d+)?)", text))


def never_less(sell: dict[str, float]) -> dict[str, float]:
    """The prices with each item at least as dear as the same one with a worse line in one place: a class of a line is its kind and how much it is worth (P13 over P12 over x), and a few listings
    can't make the better item the cheaper one."""
    part = re.compile(r"([PSv]\d?)(\d+)((?:\.\d+)?)$")

    def plain(k: str) -> tuple:
        head, *sides = k.replace("_", "").split("|")
        return head, tuple(tuple(sorted(s.split(","))) for s in sides)
    at: dict[tuple, float] = {}
    for k, v in sell.items():
        at[plain(k)] = max(at.get(plain(k), 0.0), v)
    sizes = sorted({(m[1], int(m[2]), m[3]) for head, sides in at for side in sides for x in side if (m := part.match(x.rstrip("!~")))})
    lower = {f"{a}{n}{e}": ["x", *(f"{b}{o}{g}" for b, o, g in sizes if b == a and o < n and (e or "0") >= (g or "0"))] for a, n, e in sizes}

    def high(key: tuple) -> int:
        return sum(1 + int(m[2]) for side in key[1] for x in side if (m := part.match(x.rstrip("!~"))))
    for key in sorted(at, key=high):
        head, sides = key
        for s, side in enumerate(sides):
            for i, x in enumerate(side):
                name = x.rstrip("!~")
                for worse in lower.get(name, ()):
                    for marks in {x[len(name):], x[len(name):].replace("~", "")}:
                        other = head, (*sides[:s], tuple(sorted((*side[:i], worse + marks, *side[i + 1:]))), *sides[s + 1:])
                        at[key] = max(at[key], at.get(other, 0.0))
    return {k: at[plain(k)] for k in sell}


def worthwhile(engine: Engine, pricer: market.Pricer, base: str, rows: list[dict], pool: list[dict], level: int, pairs: list[dict], room: dict[str, int], odd: tuple[str, ...] = ()) -> dict:
    """Which of the pool's modifiers matter: {"classes": {modifier: class}, "names": {class: words}}. Each one is put on up to six good listings in place of
    their worst line on that side, or of the line of the same kind."""
    good = sorted((r for r in rows if r["base"] == base and not r["corrupted"]), key=lambda r: -r["div"])
    good = good[: max(6, len(good) // 4)]
    good = good[:: max(1, len(good) // 6)][:6]
    met = Counter(s for r in rows for s in {market.shape(x["text"]) for x in market.lines(r, pairs)})   # with double lines read as one: apart, "increased Physical Damage / +Accuracy" was never met, and a craft threw such a line away (2026-12-30)
    texts: dict[tuple[str, str], dict] = {}
    for m in pool:
        if m["level"] <= level and met[market.shape(m["text"])] >= SEEN:
            texts.setdefault((m["side"], m["text"]), m)
    single = {(m["side"], market.shape(m["text"])): m["family"] for m in pool if "\n" not in m["text"]}

    def kin(m: dict) -> str:
        """A double line counts with the single one it holds, by what it does to the damage: as a kind of its own it took the place of another that counts."""
        parts = [p for p in m["text"].split("\n") if market.HITS.search(p) or "increased Physical Damage" in p] if "\n" in m["text"] else []
        return next((f for p in parts if (f := single.get((m["side"], market.shape(p))))), m["family"])
    kinds = defaultdict(list)
    for (side, text), m in texts.items():
        kinds[side, kin(m)].append(text)
    same = {(side, market.shape(text)): kin(m) for (side, text), m in texts.items()}
    asked, tags = [], []
    price = lambda shown: pricer.models[0].estimate(market.as_item(base, shown)) if shown["lines"] else 0.0  # noqa: E731
    for n, r in enumerate(good):
        own = market.lines(r, pairs)
        left = [price(s) for s in engine.look([{"rarity": "rare", "lines": own[:k] + own[k + 1:]} for k in range(len(own))])]
        for (side, family), found in kinds.items():
            mine = [k for k, x in enumerate(own) if x["side"] == side]
            out = next((k for k in mine if same.get((side, mods.shape(own[k]["text"]))) == family), max(mine, key=left.__getitem__) if mine and len(mine) >= room[side] else None)
            rest = [x for k, x in enumerate(own) if k != out]
            for text in (None, *found):
                asked.append({"rarity": "rare", "lines": rest + ([{"text": market.middle(text), "side": side}] if text else [])})
                tags.append((n, side, family, text))
    seen = engine.look(asked)
    prices = [price(s) for s in seen]
    bare = {t[:3]: p for t, p in zip(tags, prices) if t[3] is None}
    effect, hits = defaultdict(list), defaultdict(list)
    for t, p in zip(tags, prices):
        if t[3] is not None and bare[t[:3]]:
            effect[t[1], t[3]].append(math.log(p / bare[t[:3]]))
    effect = {k: math.exp(statistics.median(v)) for k, v in effect.items()}
    weak = {t[:3]: (s.get("dps") or (0, 0))[1] for t, s in zip(tags, seen) if t[3] is None}
    for t, s in zip(tags, seen):
        if t[3] is not None and weak[t[:3]] and s["dps"][1] > weak[t[:3]] and market.HITS.search(t[3]):
            hits[t[1], t[3]].append(math.log(s["dps"][1] / weak[t[:3]]))
    effect |= by_hits(effect, {k: statistics.median(v) for k, v in hits.items()})
    for (side, _), found in kinds.items():   # a higher roll of a line is never worth less: +57 to Spirit stood in a class under +47, as few listings have it
        for shape in {market.shape(t) for t in found}:
            most = 0.0
            for t in sorted((t for t in found if market.shape(t) == shape), key=mids):
                if (side, t) in effect:
                    most = effect[side, t] = max(most, effect[side, t])
    best = {k: max(effect.get((k[0], t), 1) for t in found) for k, found in kinds.items()}
    named = {}
    for side in ("prefix", "suffix"):
        top = sorted((k for k in best if k[0] == side and best[k] >= WORTH), key=lambda k: -best[k])[:NAMED]
        named |= {k: f"{side[0].upper()}{n}" for n, k in enumerate(top)}
    classes, names, also = {}, {}, defaultdict(dict)
    for m in sorted(pool, key=lambda m: ("\n" in m["text"], m["level"])):
        times = effect.get((m["side"], m["text"]), 1)
        if kin(m) != m["family"]:   # as good as the single line of the same number, so that both go by one name
            ends = lambda t: [float(n) for n in re.findall(r"\d+", re.sub(r"\n.*|\+\(.*", "", t))[:2]]  # noqa: E731
            apart = lambda a, b: abs(sum(ends(a)) - sum(ends(b)))  # noqa: E731
            mine = next(p for p in m["text"].split("\n") if single.get((m["side"], market.shape(p))) == kin(m))
            near = min((o for o in pool if o["side"] == m["side"] and market.shape(o["text"]) == market.shape(mine) and ends(o["text"])[0] <= ends(mine)[-1]), key=lambda o: apart(o["text"], mine), default=None)   # the tier of the single line that gives most nearly as much
            if near and (code := classes.get(f"{near['id']}/{near['src']}")):
                classes[f"{m['id']}/{m['src']}"] = code
                if (said := re.match(r"\((\d+)-", names.get(code, ""))) and ends(mine)[0] < float(said[1]):
                    names[code] = f"({ends(mine)[0]:g}-" + names[code][said.end():]
            continue
        if times >= WORTH:
            size = int(math.log(times) / math.log(STEP))
            code = named.get((m["side"], kin(m)), "v") + str(size)
            if level := re.search(r"^\+(\d+) to Level of", m["text"]):   # a level more is another item to its buyer
                code += f".{level[1]}"
            classes[f"{m['id']}/{m['src']}"] = code
            if code[0] == "v" and "." not in code:   # lines of several kinds worth about as much, each named by its lowest tier
                also[code].setdefault((m["side"], kin(m)), m["text"].replace("\n", " / "))
            else:
                names.setdefault(code, m["text"].replace("\n", " / ") + ("" if "." in code else " or better"))
    names |= {f"{code}/{side}": f"{ALSO}: " + " | ".join(t for (s, _), t in kinds_.items() if s == side) for code, kinds_ in also.items() for side in {s for s, _ in kinds_}}
    names |= dict.fromkeys(also, ALSO)
    rolls = {market.shape(m["text"]) for m in pool}
    for n, text in enumerate(odd):   # one the base can get, that no price shows any worth for, and that is needed all the same
        for m in pool:
            if m["text"] == text and (k := f"{m['id']}/{m['src']}") not in classes:
                classes[k], names[f"N{n}"] = f"N{n}", text
    for n, text in enumerate(t for t in odd if market.shape(t) not in rolls):   # the item has it though its base can't roll it: nothing brings it back, so it is told apart, and the prices of items with and without it say whether it stays
        classes[odd_key(text)], names[f"K{n}"] = f"K{n}", text.replace("\n", " / ")
    return {"classes": classes, "names": names, "effect": {k: round(v, 2) for k, v in effect.items() if v >= WORTH}}


def aimed(pool: list[dict], wants: list[str], found: dict, totals: list[tuple[str, float]] = ()) -> dict:
    """The lines an aim asks for, told apart as worthwhile() does. A want is words of the line with the least roll it may have, "42% increased
    maximum Energy Shield" or "Adds 20 to 33 Fire damage to Attacks" (their average counts), or a line without a number. A modifier that has it as one of its two parts counts, whatever the other part does. found: from worthwhile(), so that tiers
    worth far more than others stay apart. Every other line is alike: a miss is judged by what such an item usually brings (look_around)."""
    effect, missing = found["effect"], []
    classes, names = {}, {}
    for n, want in enumerate(wants):
        low = lambda text: statistics.fmean([a for a, _ in market.spans(text)] or [0])  # noqa: E731
        least, words_ = low(want), market.shape(want).lower()
        # A modifier of two parts counts when one of them is the line: "(110-154)% increased Physical Damage / 15% reduced Attack Speed" is 110% increased Physical Damage.
        size = {id(m): max((low(part) for part in dict.fromkeys((m["text"], *m["text"].split("\n"))) if market.shape(part).lower() == words_), default=None) for m in pool}
        fits = [m for m in pool if size[id(m)] is not None]
        if not fits:
            fits = [m for m in pool if words_ in market.shape(m["text"]).lower()]
            size = {id(m): low(m["text"]) for m in fits}
        tiers = [m for m in fits if size[id(m)] >= least] or [m for m in fits if size[id(m)] == max(size[id(x)] for x in fits)]
        if not tiers:
            missing.append(want)
        for m in tiers:
            code = f"A{n}." + str(int(math.log(effect.get((m["side"], m["text"]), 1)) / math.log(FINER)))
            classes[f"{m['id']}/{m['src']}"] = code
            names[code] = market.shape(want if size[id(m)] != low(m["text"]) else m["text"]).replace("|", "/") + f", {least:g} or more"
    for name, _ in totals:   # every kind of line that adds to a total, and its larger rolls apart
        kinds = defaultdict(list)
        for m in pool:
            if re.search(next(r for n, r in TOTALS.values() if n == name), odd_key(m["text"])[1:], re.I):
                kinds[m["side"], m["family"]].append(m)
        if not kinds:
            missing.append(name)
        for n, mine in enumerate(kinds.values()):
            size = {m["id"]: max(statistics.fmean([a for a, _ in market.spans(m["text"].split("\n")[0])] or [1]), 0.1) for m in mine}
            for m in mine:
                code = f"T{name[0]}{n}.{int(math.log(size[m['id']] / min(size.values())) / math.log(FINER))}"
                if classes.setdefault(f"{m['id']}/{m['src']}", code) == code:
                    names[code] = "towards " + name
    if missing:
        raise SystemExit("this base can't roll: " + "; ".join(missing) + ". Word it as the game does")
    return {"classes": classes, "names": names, "effect": effect}


class Aim:
    """A finished item somebody wants made. must: lines it has to have. of: more lines, at least `least` of them. sells: what a finished one really sells for;
    without it the saved listings say. totals: [(name, least)], what its lines have to come to together at 20% quality with iron runes in its free sockets. Anything unfinished is priced by the listings, and never above that.
    own: somebody wants to wear it. A failed one is sold for what it brings and a new start is bought, until one is finished. `sells` is then what finishing one costs
    on average, worked out as the plan gets better: the price at which a try neither makes nor loses anything (what a try costs, divided by its chance to finish).
    no_sales: with own, a failed one counts as worth nothing, for a base whose failures hardly sell at what listings ask."""

    def __init__(self, must: list[str], of: list[str] = (), least: int = 0, sells: float | None = None, totals: list[tuple[str, float]] = (), own: bool = False, no_sales: bool = False):
        self.own, self.no_sales, self.left_out = own, no_sales, ""   # left_out: why it leaves lines out, in words
        self.must, self.of, self.least, self.sells, self.totals = list(must), list(of), least, sells, list(totals)

    def has(self, shown: dict) -> dict[str, int]:
        """Which of its lines an item has, and how large."""
        return {line[4].partition(".")[0]: int(line[4].partition(".")[2] or 0) for line in shown["lines"] if line[4] != "x"}

    def short(self, shown: dict) -> int:
        """How many of its totals an item doesn't reach."""
        return sum(shown["totals"][name] < least for name, least in self.totals)

    def met(self, shown: dict) -> bool:
        have = self.has(shown)
        return shown["ready"] and not self.short(shown) and all(f"A{n}" in have for n in range(len(self.must))) and sum(f"A{n}" in have for n in range(len(self.must), len(self.must) + len(self.of))) >= self.least

    def lacks(self, shown: dict) -> int:
        """How many of its lines an item still needs."""
        have = self.has(shown)
        return sum(f"A{n}" not in have for n in range(len(self.must))) + self.short(shown) + max(0, self.least - sum(f"A{n}" in have for n in range(len(self.must), len(self.must) + len(self.of))))

    def args(self) -> str:
        """The options of tools/craft.py that name this aim."""
        asks = [("--want", x) for x in self.must] + [("--any", x) for x in self.of] + [("--total", f"{least:g} {next(k for k, (n, _) in TOTALS.items() if n == name)}") for name, least in self.totals]
        return " ".join([f'{o} "{x}"' for o, x in asks] + ([f"--least {self.least}"] if self.of else []) + (["--own"] if self.own else []) + (["--misses-worthless"] if self.no_sales else []) + ([f"--sells {self.sells:.3g}"] if self.sells else []))

    def __str__(self) -> str:
        return (KEEP if self.own else "") + "; ".join([f"{least:g} {name}" for name, least in self.totals] + self.must + ([f"{self.least} of: " + ", ".join(self.of)] if self.of else []))


def good_of(shown: dict) -> Counter:
    """The lines of an item that count, by class."""
    return Counter(line[4] for line in shown["lines"] if line[4] != "x")


def words(shown: dict, most: market.Places | None = None) -> str:
    """A place in words: its good lines, and how much else is on it."""
    good, junk = [], Counter()
    for text, side, _, locked, code in shown["lines"]:
        mark = " (locked)" if locked else ""
        if code != "x":
            good.append(text.replace("\n", " / ") + mark)
        else:
            junk[side] += 1
    most = most or market.places([])
    more = {"normal": None, "magic": 1 - most.each, "rare": 0}[shown["rarity"]]
    runes = shown.get("runes", [])
    sides = Counter([*(line[1] for line in shown["lines"]), *shown.get("taken", ())])   # a bone's hidden line has its place already
    places = {s: 0 if more is None else max(0, n + more) + (s == "suffix" and more == 0 and "Serle's Triumph" in runes) for s, n in most.items()}
    free = [f"{n - sides[s]} open {s}{'es' if n - sides[s] > 1 else ''}" for s, n in places.items() if n > sides[s]]
    return "; ".join(filter(None, [", ".join(good) or "nothing good", f"{sum(junk.values())} other line{'s' if sum(junk.values()) > 1 else ''}" if junk else "", " and ".join(free), ("socketed: " + ", ".join(runes)) if runes else "",
                                   "" if shown["ready"] else "a bone's line to reveal"]))


@functools.lru_cache(maxsize=None)
def twin(key: str, locks: bool = False) -> str:
    """A place's key without what changes only what can still be done to the item: locks, and what made a line. locks: a good line's lock stays, where searches found what it adds (craft_market.line_asks)."""
    head, *sides = key.split("|")
    return "|".join([head, *(",".join(sorted(re.sub(r"^x[zy]\d*", "x", re.sub(r"\+.*|[_~]" + ("" if locks and part[:1] != "x" else "|!"), "", part)) for part in side.split(","))) for side in sides)])


def level(shown: dict) -> tuple:
    """The +levels of an item: weapons of the same damage with other ones are priced apart."""
    return tuple(sorted(x[0] for x in shown["lines"] if "to Level of" in x[0]))


def smooth(sold: list[tuple[float, float]], near: int = 15):
    """What a weapon of so much damage sells for: the average of the `near` test weapons on either side of it, never less than a weaker one's."""
    sold, top, out = sorted(sold), 0.0, []
    for n in range(0, len(sold), 5):
        part = sold[max(0, n - near):n + near + 1]
        top = max(top, statistics.fmean(b for _, b in part))
        out.append((statistics.fmean(d for d, _ in part), top))
    def at(hits: float) -> float:
        n = bisect.bisect([d for d, _ in out], hits)
        if n in (0, len(out)):
            return out[min(n, len(out) - 1)][1]
        (a, x), (b, y) = out[n - 1], out[n]
        return x + (y - x) * (hits - a) / ((b - a) or 1)
    return at


def polish_words(last: dict) -> str:
    """The catalysts a finished amulet still needs, as craft_page.POLISH reads them back: how many is a guess."""
    return f"; then about {last['times']} {last['use']}s (a guess) to {last['quality']}% quality, so that +3 counts as +4 ({last['cost']:.1f} div)"


def by_damage(sold: list[tuple[float | None, float]], most: int = 5) -> list[tuple[int, float]]:
    """What the items of one place sell for by their damage: up to `most` groups of the same size, weakest first, as (damage, price). Nothing when they bring about the same.
    One price for a whole place sold a crossbow with a high lightning roll for 64 div that brings 135 (2026-12-31)."""
    sold = sorted((d, b) for d, b in sold if d)
    n = min(most, len(sold) // SHOWS)
    if n < 2:
        return []
    parts = [sold[len(sold) * i // n:len(sold) * (i + 1) // n] for i in range(n)]
    out = [(round(statistics.fmean(d for d, _ in x)), statistics.fmean(b for _, b in x)) for x in parts]
    for i in range(1, n):   # more damage never sells for less: two groups that say so are chance
        out[i] = (max(out[i][0], out[i - 1][0] + 1), max(out[i][1], out[i - 1][1]))
    return out if out[-1][1] >= 1.25 * out[0][1] else []


class Finder:
    """Everything loaded for one base. say: gets a line of progress. held: the copied item in hand, which may have lines this base can't roll by itself."""

    def __init__(self, base: str, level: int = 82, say=lambda text: None, honest: bool = True, aim: Aim | None = None, held: str = ""):
        self.aim, self.guide = aim, GUIDE if aim else 1.0
        self.base, self.level, self.say, self.clock = base, level, say, time.time()
        self.pool = listings.bases().get(base) or ""
        self.slot = value_model.slot(self.pool)
        known = craft_sim.bases().get(base.lower())
        self.kind = known and known["kind"]
        if not self.kind:
            raise SystemExit(f"{base} isn't a base this finder knows")
        self.places = market.places(known["implicits"], 2 if self.kind == "Jewel" else 3)
        self.lines = craft_sim.pool(self.pool)["mods"]
        self.pairs = market.doubles(self.lines)
        self.line_asks = market.line_asks(self.pool, base)
        self.rows = market.saved(self.pool)
        self.own = sum(r["base"] == base for r in self.rows)
        self.stated = bool(aim and (aim.sells or aim.own)) and (self.own < ENOUGH or aim.no_sales)   # nothing here prices such an item: only the finished one counts, at the price the caller gave, and a miss as nothing
        if self.stated:
            self.rows = market.plain(base)
            self.own = len(self.rows)
        elif self.own < ENOUGH:
            raise SystemExit(f"only {self.own} saved listings of {base}: too few to price what comes out. Save one search for it first (governance/jobs/price.md), or name the finished item and its price (--want, --total, --sells), or say that you keep it (--own)")
        self.priced_at = max((r["time"] for r in self.rows), default=datetime.now(timezone.utc))
        self.cost, self.cost_at = craft_sim.material_prices()["div"], craft_sim.material_prices()["at"]
        gold = market.gold()
        self.cost = {n: p + gold.get(n, 0) for n, p in self.cost.items()}
        with metrics.step("what sales bring"):
            sales = market.own_sales(self.pool)
            self.sales, self.sales_made = market.paid(base), sales
        self.share = self.sales["share"]
        # Own sales say what of an ask is paid (market.paid). They are no listings: one of last week stood here at last week's price, for a buyer who could no longer have it.
        self.sold = {str(r["id"]) for r in sales}
        self.known = self.rows
        self.engine = Engine()
        self.open({})
        # The halves guard against a search that picks items for their luckily high prices. A named item isn't picked for its price, and the lower of two halves
        # put a kind of item that had really sold at little over half of what it brought; all listings together came close.
        honest = honest and not aim
        self.learn = market.half(self.known, 0, 1) if honest else self.known
        with metrics.step("which lines are worth something"):
            odd = tuple(x["text"] for x in self.engine("read", text=held)["lines"] if not x["hidden"]) if held else ()
            if self.kind == "Amulet":   # what a last step needs (craft_market.polished) counts as a line: a craft lived off a +20% quality line that its shopping list called "whatever it is" (2026-12-30)
                odd += tuple(dict.fromkeys(t for t, in craft_rules.tables().execute("select needs from craft_quality") if t not in odd))
            self.found = {"classes": {}, "names": {}, "effect": {}} if self.stated else worthwhile(self.engine, market.Pricer(base, self.learn), base, self.learn, self.lines, level, self.pairs, self.places, odd)
            if aim:
                kept = {k: v for k, v in self.found["classes"].items() if k[0] == "~"}
                self.found = aimed([m for m in self.lines if m["level"] <= level], aim.must + aim.of, self.found, aim.totals)
                self.found["classes"] |= kept
                self.found["names"] |= {code: "a line of its own" for code in kept.values()}
        self.open(self.found["classes"])
        self.near, self.misses, self.wins, self.asks = [], {}, [], []
        self.priciest = statistics.median(sorted(r["div"] for r in self.rows)[-20:] or [0.0])   # for an aim nobody has on sale: what the dear ones of the slot ask
        self.costing = bool(aim and aim.own and not aim.sells)   # what finishing one costs is looked for. An item in hand (`next`) comes with that number
        if self.costing:
            aim.sells = max(10 * self.priciest, 1000.0)   # far too much: the first plan then does whatever finishes one, and what that costs is the next price
        self.prices, self.judge = (market.Unpriced(), market.Unpriced()) if self.stated else (market.Pool(base, self.learn, not aim, market=self.known), market.Pool(base, market.half(self.known, 1, 1) if honest else self.known, market=self.known))
        self.note(f"{self.own} listings of {base}, {len(self.rows)} of its slot; {self.sales['sales']} own sales of its kind: {self.sales['counted']:.2f} of what like ones ask is counted; lines that count: "
                  + ", ".join(dict.fromkeys(n for c, n in self.found["names"].items() if c[0] != "v")))

        self.rivals = self.listed_like_it() if aim else []

    def listed_like_it(self) -> list[float]:
        """What saved listings of the base ask that already are what the aim wants. Nobody pays more than the second cheapest of them, whatever was hoped for."""
        mine = [r for r in self.rows if not r["corrupted"]]
        shown = self.engine.look([{"rarity": market.rarity(own), "lines": own, **market.socketed(r)} for r, own in ((r, market.lines(r, self.pairs)) for r in mine)])
        self.near = sorted(((r["div"], self.aim.has(s)) for r, s in zip(mine, shown)), key=lambda x: x[0])
        asks = sorted(r["div"] for r, s in zip(mine, shown) if r["base"] == self.base and self.aim.met(s))
        self.alike = sorted(r["div"] for r, s in zip(mine, shown) if self.aim.met(s))   # on any base of the slot
        if self.aim.own:
            self.note(f"{len(asks)} saved listings already are what you want" + (f", from {asks[0]:g} divines" if asks else ""))
        elif self.aim.sells and len(asks) > 1 and asks[1] < self.aim.sells:
            self.note(f"{len(asks)} saved listings already are what is aimed at, from {asks[0]:g} divines: counted at {asks[1]:g} instead of {self.aim.sells:g}")
            self.aim.sells = asks[1]
        return asks

    def sold_like_it(self) -> list[tuple[str, float, list[str]]]:
        """(base, divines, its lines that count) of the owner's sales in this slot that had every line of the aim, on any base. A total is left out of it, as it needs the item's own base."""
        if self.aim.totals or not self.sales_made:
            return []
        side = {market.shape(m["text"]): m["side"] for m in self.lines}   # a sale doesn't say which lines are prefixes: without this none of its prefixes counted
        shown = self.engine.look([{"rarity": "rare", "lines": [x | {"side": side.get(market.shape(x["text"]), x["side"])} for x in market.lines(r, self.pairs)]} for r in self.sales_made])
        return [(r["base"], r["div"], [x[0].replace("\n", " / ") for x in s["lines"] if x[4] != "x"]) for r, s in zip(self.sales_made, shown) if self.aim.met(s)]

    def prize(self) -> dict | None:
        """What an item that is the aim brings, before any is priced: the middle of those priced so far, or else the second cheapest saved one."""
        if not self.aim:
            return None
        brings = self.aim.sells or (statistics.median(self.wins) if self.wins else self.rivals[min(1, len(self.rivals) - 1)] * self.share if self.rivals else self.priciest)
        return {"must": len(self.aim.must), "of": len(self.aim.of), "least": self.aim.least, "brings": brings, "costing": self.costing}

    def nearest(self, starts: list[dict]) -> list[dict]:
        """The starts worth following to an aim: cheaper than what it brings, and for each number of lines still missing the cheapest few.
        Followed all together, a loop of fifty rounds is never worked through for any of them."""
        kinds, most = defaultdict(list), self.prize()["brings"]
        for s, shown in zip(starts, self.engine.look(starts)):
            if s["cost"] < most:
                kinds[self.aim.lacks(shown)].append(s)
        return [s for n in sorted(kinds)[:3] for s in sorted(kinds[n], key=lambda s: s["cost"])[:CLOSE]] or starts

    def miss(self, have: dict[str, int]) -> float:
        """What the second cheapest saved listing with at least these lines of the aim asks, on any base of the slot: those saved of one
        base are mostly the dear ones somebody searched for."""
        key = tuple(sorted(have.items()))
        if key not in self.misses:
            asks = [div for div, other in self.near if all(other.get(n, -1) >= size for n, size in have.items())]
            self.misses[key] = asks[1] if len(asks) > 1 else math.inf
        return self.misses[key]

    def named(self, lines: str, cost: float) -> dict:
        """A start from its lines in words, "; " between them: a rare one, "magic: <lines>" or "white". The side comes from the pool: where both have such a line, the one whose tiers hold the roll."""
        out, (rarity, _, rest) = [], lines.partition(":")
        rarity = {"white": "normal", "magic": "magic"}.get(rarity.strip().lower(), "rare")
        for part in filter(None, map(str.strip, (rest if rarity != "rare" else lines).split(";"))):
            held, made = "(locked)" in part, "(crafted)" in part   # an item holds one crafted line, so what it has decides if an essence still fits
            text = part.replace("(locked)", "").replace("(crafted)", "").strip().replace(" / ", "\n")
            fits = [m for m in self.lines if m["side"] in ("prefix", "suffix") and market.shape(m["text"]).lower() == market.shape(text).lower()]
            if not fits:
                raise SystemExit(f"{self.base} can't have {text!r}. Word it as the game does")
            rolls = [a for a, _ in market.spans(text)]
            m = next((m for m in fits if all(lo <= x <= hi for x, (lo, hi) in zip(rolls, market.spans(m["text"])))), fits[0])
            out.append({"text": text, "side": m["side"], "made": "craft" if made else {"abyss": "abyss", "essence": "craft"}.get(m["src"], "roll"), "locked": held})
        if any(sum(x["side"] == s for x in out) > (n if rarity == "rare" else rarity == "magic") for s, n in self.places.items()):
            raise SystemExit(f"more lines of one side than a {rarity} item of this base holds: " + ", ".join(f"{x['text']} ({x['side']})" for x in out))
        newest = max((r["time"] for r in self.rows), default=None)
        saved = [r for r in self.rows if out and r["base"] == self.base and not r["corrupted"] and r["div"] <= cost * 1.01 and newest - r["time"] <= timedelta(hours=market.LIVE)
                 and market.rarity(own := market.lines(r, self.pairs)) == rarity and market.covers(own, out)]
        level = min((int(r.get("ilvl") or self.level) for r in saved), default=self.level)   # what is on sale, not the best there could be: the plan would ask for an item level none of them has
        return {"rarity": rarity, "lines": out, "runes": [], "sockets": 0, "ilvl": min(level, self.level), "cost": cost, "listed": len(saved), "seen": f"{max(r['time'] for r in saved):%Y-%m-%dT%H:%MZ}" if saved else None,
                "why": "that very item, at what it asks" + (f": {len(saved)} as good {'was' if len(saved) == 1 else 'were'} listed for no more within {market.LIVE} hours of the newest" if saved else "")}

    def unseen(self, have: list[dict], most: int = UNSEEN) -> list[dict]:
        """Starts no saved listing offers: magic ones with two of the lines that pay most, and rare ones with one of those locked. What was never searched for was never saved, and so a craft
        that had sold seven times was called a loss for want of its start (2027-01-02). Each is counted at UNSEEN_COST: how far its profit carries says what such a start may cost, and then somebody
        looks for it (craft_starts.py --craft)."""
        tiers = defaultdict(list)
        for m in self.lines:
            if m["src"] == "roll" and m["side"] in self.places and (m["level"] or 0) <= self.level and re.search(r"\d", m["text"]):
                tiers[m["side"], market.shape(m["text"])].append(m)
        line = lambda m, locked=False: {"text": market.middle(m["text"]), "side": m["side"], "made": "roll", "locked": locked}  # noqa: E731
        start = lambda rarity, lines: {"rarity": rarity, "lines": lines, "runes": [], "sockets": 0, "ilvl": self.level, "cost": UNSEEN_COST, "listed": 0, "seen": None, "why": "assumed: nobody looked for such a start yet, so its price is a guess"}  # noqa: E731
        worth = lambda starts: self.value(self.prices, self.engine.look([s | {"rarity": "rare"} for s in starts])) if starts else []  # noqa: E731
        picks = [l[-2] if len(l) > 3 else l[-1] for l in (sorted(l, key=lambda m: m["level"] or 0) for l in tiers.values())]   # the best tier of a line with many is hardly ever for sale
        ranked = [m for v, m in sorted(zip(worth([start("rare", [line(m)]) for m in picks]), picks), key=lambda x: -x[0])]
        side = {s: [m for m in ranked if m["side"] == s][:most] for s in self.places}
        pairs = [start("magic", [line(a), line(b)]) for a in side.get("prefix", ()) for b in side.get("suffix", ())]
        pairs = [s for _, s in sorted(zip(worth(pairs), pairs), key=lambda x: -x[0])][:most]
        locked = [start("rare", [line(m, True)]) for m in ranked[:max(1, most // 2)]] if self.places["prefix"] > 2 else []
        return [s for s in pairs + locked if not any(h["rarity"] == s["rarity"] and market.covers(h["lines"], s["lines"]) for h in have)]

    def note(self, text: str) -> None:
        self.say(f"[{time.time() - self.clock:4.0f} s] {text}")

    def open(self, classes: dict) -> None:
        self.engine("open", sim=str(craft_sim.exported(self.pool)), base=self.base, cost=self.cost, classes=classes, ilvl=self.level, finish=RUNE, guide=self.guide, goals=self.aim.totals if self.aim else [])

    def value(self, pool: market.Pool, shown: list[dict]) -> list[float]:
        """What each would really sell for: to the one buyer who pays most for it, who gives nothing for lines only another buyer wants (craft_buyers)."""
        seen = [craft_buyers.one_buyer(self.slot, s["lines"]) if s["ready"] else [s["lines"]] for s in shown]
        if any(len(ways) > 1 for ways in seen):
            split = [i for i, ways in enumerate(seen) if len(ways) > 1]
            parts = [self.engine.look([{"rarity": shown[i]["rarity"], "runes": shown[i]["runes"], "sockets": shown[i]["sockets"], "lines": [{"text": t, "side": s, "made": m, "locked": k} for t, s, m, k, _ in own]} for own in seen[i]]) for i in split]
            priced = iter(self.value(pool, [p for own in parts for p in own]))
            best = {i: max(next(priced) for _ in own) for i, own in zip(split, parts)}
            rest = iter(self.value(pool, [s for i, s in enumerate(shown) if i not in best]))
            return [best[i] if i in best else next(rest) for i in range(len(shown))]
        ready = [market.polished(s, self.cost) for s in shown] if self.kind == "Amulet" else [(s, None) for s in shown]
        found = [p - (last["cost"] if last else 0) for (p, _), (_, last) in zip(pool([s for s, _ in ready]), ready)]
        if any(last for _, last in ready):   # a cheap one is sold as it is: made up first it came to less than nothing, and every amulet's search stopped there (2027-01-01)
            found = [max(f, p) for f, (p, _) in zip(found, pool(shown))]
        if self.aim:   # a miss brings no more than the second cheapest saved listing with at least the lines it has of the aim: what else is on it is luck, and a plan would live off the prices the model gets wrong
            for i, s in enumerate(shown):
                if not self.aim.met(s):
                    found[i] = min(found[i], self.miss(self.aim.has(s)) * self.share)
        for i, own in enumerate(map(good_of, shown)):   # what has no more good lines than an item on sale brings no more than that item asks: a worthless line swapped is no gain
            if own and (asks := [ask for lines, ask in self.asks if not own - lines]):
                found[i] = max(min(found[i], min(asks) * self.share), market.alone(self.line_asks, [(x[0], True) for x in shown[i]["lines"] if x[3]]) * self.share)   # but for a lock that searches found to be worth more: those items on sale don't have it
        if self.aim and not self.aim.sells and (paid := self.own_middle()):
            found = [paid if self.aim.met(s) else min(v, paid) for s, v in zip(shown, found)]
        return [self.aim.sells if self.aim.met(s) else min(v, self.aim.sells) for s, v in zip(shown, found)] if self.aim and self.aim.sells else found

    def own_middle(self) -> float | None:
        """What a finished one counts for once the owner has sold five of what is aimed at: the middle of those sales, or the second cheapest saved listing that is what is aimed at, on any base
        of the slot, where that asks less. What was paid says more than what a model makes of the asks."""
        if not hasattr(self, "_middle"):
            got = self.sold_like_it()
            self._middle = min([statistics.median(p for _, p, _ in got), *self.alike[1:2]]) if len(got) >= 5 else None
        return self._middle

    def resold(self, start: dict, price: float) -> float:
        """What a start sells for as it is: nobody pays more for it than what one like it is for sale at. An item in hand costs nothing, and its own price stands."""
        return min(price, start["cost"] * self.share) if start["cost"] else price

    def plays(self, tries: int, uses: int, seed: int, **task) -> dict:
        """The engine's plays for a piece somebody keeps, a few at a time until there are enough tries or uses."""
        out, used = [], Counter()
        while len(out) < tries and sum(o["uses"] for o in out) < uses:
            got = self.engine("play", tries=TRIES // 5, seed=seed * 1000 + len(out), most=LONG, **task)
            out += got["out"]
            used.update(got["used"])
        return {"out": out, "used": dict(used)}

    def finishing(self, out: list[dict], values: list[float], start: float) -> dict | None:
        """What it costs until one is finished when every failure is sold and begun again, from tries of one plan. None when too few of them finish.
        {"cost" on average, "paid" before the failures are sold, "chance" a try, "error" of the cost, "nets": what each try costs and whether it finishes}"""
        nets = [(start + o["spent"] - (0.0 if self.aim.met(o) else v), self.aim.met(o)) for o, v in zip(out, values)]
        chance = sum(m for _, m in nets) / len(nets)
        if chance * len(nets) < FINISHED:
            return None
        cost = statistics.fmean(x for x, _ in nets) / chance
        return {"cost": cost, "paid": (start + statistics.fmean(o["spent"] for o in out)) / chance, "chance": chance, "nets": nets,
                "error": statistics.stdev(x - cost * m for x, m in nets) / chance / math.sqrt(len(nets))}

    def look_around(self, starts: list[dict], places: int, dear: float = 0.0, keep: int = 4) -> list[int]:
        """Explore from these starts, solve, play, correct the prices and odds, and again. Returns the starts that promise most, best first."""
        self.starts, prior = starts, defaultdict(list)
        self.besides = {}
        self.asks = [(good_of(shown), s["cost"]) for s, shown in zip(starts, self.engine.look(starts)) if s["listed"]]
        with metrics.step("explore"):
            seen = self.engine("explore", starts=starts, most=EXPLORE if self.aim else min(places, WIDE), seconds=60)
        self.keys, best = seen["from"], []
        real: dict[str, list[float]] = defaultdict(list)

        asks, sure = self.line_asks, {}   # sure: what a place brings for one of its lines alone, by real searches: no luck of few examples
        locks = any(locked for _, locked in asks)
        own, done = self.costing, set()   # with own: the places where it is finished
        missed: set[str] = set()   # with an aim, places that aren't it yet: their middle price counts, or one lucky line on an example would end the search there

        def learn(items: list[dict]) -> None:
            for s, v in zip(items, self.value(self.prices, items)):
                if self.aim:
                    (self.wins.append(v) or done.add(s["key"]) if self.aim.met(s) else missed.add(s["key"]))
                prior[s["key"]].append(v)
                least = min(v, market.alone(asks, [(x[0], bool(x[3])) for x in s["lines"]]) * self.share) if s["ready"] else 0.0
                sure[s["key"]] = min(least, sure.get(s["key"], least))
        learn(seen["items"])
        self.note(f"{seen['opened']} places looked at, {seen['places']} seen")
        near = [k for _, k in sorted(zip((self.aim.lacks(s) for s in self.engine.look(starts)), self.keys), key=lambda x: x[0])] if self.aim else []   # each start gets a round of digging of its own first: together, none gets far enough to close its loop
        tried: dict[int, list[tuple[float, int, float]]] = defaultdict(list)   # start: (what its plays made, plan, what that plan promised)
        grow, half = FIRST if places <= SHORT else max(FIRST, (places - WIDE) // DIG), 1 if places > SHORT else 2
        rounds = LEARN_OWN if own else LEARN_AIM // half if self.aim else grow + LEARN // half
        for turn in range(rounds):
            self.sell, seen_, met_ = {}, prior, real
            if not self.aim:   # what is locked, or came from a bone or an essence, changes no price: each such twin by its own few examples let a plan "gain" 30 div by locking a finished item (2026-12-30)
                seen_, met_ = defaultdict(list), defaultdict(list)
                for k, v in prior.items():
                    seen_[twin(k, locks)] += v
                    met_[twin(k, locks)] += real.get(k, [])
            for k in prior:
                v, r = (seen_[k], met_.get(k, [])) if self.aim else (seen_[twin(k, locks)], met_[twin(k, locks)])
                few = min(len(v), PLAIN)
                self.sell[k] = (statistics.median(v + r) if k in missed else (statistics.fmean(v) * few + sum(r)) / (few + len(r))) * (1 if self.stated or k in done and self.own_middle() else 1 - DOUBT / math.sqrt(few + len(r)))
            if not self.aim:
                self.sell |= {k: max(v, sure.get(k, 0.0)) for k, v in self.sell.items()}
            for k, s in zip(self.keys, starts):
                self.sell[k] = self.resold(s, self.sell[k])
            if own:
                self.sell |= dict.fromkeys(done, self.aim.sells)
            costs = []
            with metrics.step("solve"):
                solved = self.engine("solve", sell=self.sell, starts=self.keys, prize=self.prize(), dear=dear, least=0.02 if self.aim else GAIN, time=craft_rules.goal("use"))
            worth = solved["worth"]
            best = sorted(range(len(starts)), key=lambda i: starts[i]["cost"] - worth[self.keys[i]])
            with metrics.step("play and learn"):
                for i in dict.fromkeys(best[:keep] + sorted(tried, key=lambda i: -max(tried[i])[0])[:1]):
                    out = (self.plays(OWN_TRIES, USES[0], 100 + turn, start=starts[i], learn=True) if own else
                           self.engine("play", start=starts[i], tries=TRIES, seed=100 + turn, learn=True, most=LONG if self.aim else 300))["out"]
                    values = self.value(self.prices, out)
                    for s, v in zip(out, values):
                        real[s["key"]].append(v)
                        if own and self.aim.met(s):
                            done.add(s["key"])
                    if own:
                        if got := self.finishing(out, values, starts[i]["cost"]):
                            costs.append(got["cost"] + got["error"])
                        tried[i].append((-got["cost"] - got["error"] if got else -math.inf, solved["plan"], worth[self.keys[i]]))   # lucky plays look cheap, so a wide guess counts for less
                        continue
                    tried[i].append((statistics.fmean(v - o["spent"] for v, o in zip(values, out)) - starts[i]["cost"], solved["plan"], worth[self.keys[i]]))
            if costs:
                self.aim.sells = min(costs)
            elif own:   # nothing was worth doing at that, or lucky plays made it look cheaper than it is
                self.aim.sells *= 1.5 if any(score > -math.inf for found in tried.values() for score, *_ in found) else 3
            if own:
                self.note(f"round {turn + 1}: " + (f"{min(costs):.3g} until finished" if costs else "too few finish it"))
            if turn < (rounds - 1 if self.aim else grow):
                learn(self.engine("dig", sell=self.sell, prize=self.prize(), starts=self.keys, only=near[turn] if turn < len(near) else None, costs=[s["cost"] for s in starts], dear=dear, most=DIG)["items"])
        # Of each start's plans, the one that made most in play. Its few plays flatter it, so it is judged on fresh dice later.
        self.plans = {i: max(found) for i, found in tried.items()}
        if own:   # a round has few tries here, so the best few plans of each start play again and the cheapest of those counts
            for i, found in tried.items():
                again = []
                for score, plan, promised in sorted(found, reverse=True)[:4]:
                    if score > -math.inf:
                        out = self.plays(1500, USES[1] // 2, 77, start=starts[i], plan=plan)["out"]
                        got = self.finishing(out, self.value(self.prices, out), starts[i]["cost"])
                        again.append((-got["cost"] if got else -math.inf, plan, promised))
                self.plans[i] = max(again, default=self.plans[i])
        best = sorted(self.plans, key=lambda i: -self.plans[i][0])
        if not own:   # the round that played best was mostly the luckiest: its plan, the runner-up and the last one play again on the same dice
            for i in best[:keep]:
                again = []
                for _, plan, promised in {x[1]: x for x in [*sorted(tried[i], reverse=True)[:2], tried[i][-1]]}.values():
                    out = self.engine("play", start=starts[i], plan=plan, tries=4 * TRIES, seed=77, most=LONG if self.aim else 300)["out"]
                    again.append((statistics.fmean(v - o["spent"] for v, o in zip(self.value(self.prices, out), out)) - starts[i]["cost"], plan, promised))
                score, plan, promised = max(again)
                easy = self.engine("plain", start=starts[i], plan=plan)["plan"]
                out = self.engine("play", start=starts[i], plan=easy, tries=4 * TRIES, seed=77, most=LONG if self.aim else 300)["out"]
                values = self.value(self.prices, out)
                net = statistics.fmean(v - o["spent"] for v, o in zip(values, out)) - starts[i]["cost"]
                self.plans[i] = (net, easy, promised) if score - net <= EASY * statistics.fmean(values) else (score, plan, promised)   # what a plan earns by telling apart items that look the same, nobody can earn
            best = sorted(best[:keep], key=lambda i: -self.plans[i][0]) + best[keep:]
            if places > SHORT:
                for i in best[:keep]:   # each of them is judged and saved: with only the first one played out, the second kept faults that were mended in it
                    if self.plans[i][0] > 0.5 * self.plans[best[0]][0]:
                        self.sharpen(i)
        self.note("best starts: " + "; ".join(f"{self.plans[i][0]:+.1f}" for i in best[:keep]))
        return [i for i in best if self.plans[i][0] > -math.inf] or best[:1]

    def sharpen(self, i: int) -> None:
        """Play the near rivals of each step against each other on real items. A plan picks a step by the average of a few examples of where it leads, and those can be 40 div apart: one told the
        owner to put a cheaper orb on the better item (2026-12-30). self.besides keeps what the best other step made there, so that the page can say why this one."""
        self.besides = getattr(self, "besides", {}) | {i: (beside := {})}
        with metrics.step("play rivals"):
            if new := self.engine("ahead", start=self.starts[i], plan=self.plans[i][1])["items"]:
                found = dict(zip((x["key"] for x in new), self.value(self.prices, new)))
                self.engine("priced", sell=found, plan=self.plans[i][1])
                self.sell = found | self.sell
            for turn in range(2):
                changed = False
                for p in self.engine("rivals", start=self.starts[i], plan=self.plans[i][1]):
                    if p["key"] in beside and beside[p["key"]]["mine"] == p["steps"][0]["step"]:
                        continue
                    made = []
                    for x, s in zip(self.engine("against", start=self.starts[i], plan=self.plans[i][1], key=p["key"], steps=[s["step"] for s in p["steps"]], tries=RIVALS), p["steps"]):
                        nets = [v - o["spent"] for v, o in zip(self.value(self.prices, x["out"]), x["out"])]
                        made.append((statistics.fmean(nets), nets, x["plan"], s))
                    if len(made) < 2:
                        continue
                    own, top = made[0], max(made, key=lambda m: m[0])
                    apart = [a - b for a, b in zip(top[1], own[1])]
                    even = [m for m in made if own[3]["cost"] - m[3]["cost"] >= 1 and own[0] - m[0] <= statistics.stdev(a - b for a, b in zip(own[1], m[1])) / math.sqrt(len(own[1]))]
                    if even and top is own or top in even:   # it does as well and costs a div or more less: 6.7 was spent where 0.9 brought the same (2026-12-31)
                        top = min(even, key=lambda m: m[3]["cost"])
                        self.plans[i], changed = (self.plans[i][0] + p["met"] * (top[0] - own[0]), top[2], self.plans[i][2] + p["met"] * (top[0] - own[0])), True
                        own = top
                    elif top is not own and top[0] - own[0] > max(GAIN, 2 * statistics.stdev(apart) / math.sqrt(len(apart))):   # more than luck
                        self.plans[i], changed = (self.plans[i][0] + p["met"] * (top[0] - own[0]), top[2], self.plans[i][2] + p["met"] * (top[0] - own[0])), True
                        own = top
                    other = max((m for m in made if m is not own), key=lambda m: m[0])
                    gap = [a - b for a, b in zip(own[1], other[1])]
                    beside[p["key"]] = {"mine": own[3]["step"], "use": other[3]["use"], "omens": other[3]["omens"], "less": own[0] - other[0], "error": statistics.stdev(gap) / math.sqrt(len(gap)), "all": [[m[3]["step"], round(m[0], 2)] for m in made]}
                if not changed:
                    break

    def judged(self, i: int, tries: int = 1500, bank: float = math.inf) -> dict:
        """The plan from one start, played on fresh dice and priced by the listings it never saw, or by those it learned from when they say less."""
        s = self.starts[i]
        with metrics.step("play on fresh dice"):
            task = {"start": s, "plan": self.plans[i][1], "budget": 1e9 if self.costing else min(bank - s["cost"], 1e9)}
            played = self.plays(tries, USES[1], 9, **task) if self.costing else self.engine("play", tries=tries, seed=9, most=LONG, note=True, **task)
            out = played["out"]
            if s["cost"] and not self.costing:   # you buy one with the good lines, not this very item: whatever else is on it has to do as well
                for n, other in enumerate(self.others(s), 1):
                    out = out + self.engine("play", tries=tries // 2, seed=9 + n, most=LONG, **task | {"start": other})["out"]
            priced = [(self.value(pool, out), pool(out)) for pool in (self.judge, self.prices)]
        both = [math.sqrt(a * b) for a, b in zip(priced[0][0], priced[1][0])]
        brings, priced = min(priced, key=lambda found: sum(found[0]))   # the half that says less counts, for the sum. For each item both do: by one alone, weak weapons stood at twice what the other half and own sales say (2026-12-31)
        brings = [b * sum(brings) / (sum(both) or 1) for b in both]
        self.ended = defaultdict(list)
        for o, b in zip(out, brings):
            self.ended[o["key"]].append((b, o))
        self.tested = [(b, o["spent"] + s["cost"]) for b, o in zip(brings, out)]
        net = sorted(b - o["spent"] - s["cost"] for b, o in zip(brings, out))
        spent, n = sorted(o["spent"] + s["cost"] for o in out), len(out)
        backed = sum(b for b, (_, cap) in zip(brings, priced) if cap) / (sum(brings) or 1)
        mean = statistics.fmean(net)
        own = self.kept(out, brings, s["cost"]) if self.costing else {}
        return own | {"start": s, "promised": self.plans[i][2] - s["cost"], "profit": mean, "error": statistics.stdev(net) / n ** 0.5, "typical": net[n // 2], "loses": sum(x < 0 for x in net) / n,
                "spent": statistics.fmean(spent), "spent_bad": spent[int(0.9 * n)], "spent_worst": spent[-1], "lost_bad": net[n // 10], "brings": statistics.fmean(brings), "uses": statistics.fmean(o["uses"] for o in out),
                "backed": backed, "met": sum(map(self.aim.met, out)) / n if self.aim else None, "ends": dict(Counter(o["end"] for o in out)), "used": {k: v / n for k, v in played["used"].items()},
                "top": [{"brings": b, "lines": [x[0] for x in market.polished(o, self.cost)[0]["lines"]], "dps": o["dps"][1], "def": o["def"]} for b, o in sorted(zip(brings, out), key=lambda x: -x[0])[:5]]}

    def others(self, start: dict, most: int = 3) -> list[dict]:
        """The same start with other worthless lines in place of its own: what another seller's item with the same good lines would be."""
        dice, out, was = random.Random(7), [], self.engine.look([start])[0]
        junk = [n for n, x in enumerate(was["lines"]) if x[4] == "x" and not x[3] and x[2] == "roll"]
        if not junk or len(was["lines"]) != len(start["lines"]):
            return []
        family = {market.shape(m["text"]): m["family"] for m in self.lines}
        pool = [m for m in self.lines if m["src"] == "roll" and m["level"] <= self.level and f"{m['id']}/roll" not in self.found["classes"]]
        for _ in range(12):
            lines, taken = [dict(x) for x in start["lines"]], {family.get(market.shape(x["text"])) for n, x in enumerate(start["lines"]) if n not in junk}
            for n in junk:
                fits = [m for m in pool if m["side"] == lines[n]["side"] and m["family"] not in taken]
                if not fits:
                    break
                m = dice.choices(fits, [m.get("weight") or 1 for m in fits])[0]
                taken.add(m["family"])
                lines[n]["text"] = market.middle(m["text"])
            other = start | {"lines": lines}
            if self.engine.look([other])[0]["key"] == was["key"]:   # else the plan would call it another place
                out.append(other)
            if len(out) == most:
                break
        return out

    def kept(self, out: list[dict], values: list[float], start: float) -> dict:
        """For a piece somebody keeps: "finish", what it costs until one is finished, with its middle and what 1 in 10 pays more than. {} when no try finishes it."""
        got, dice = self.finishing(out, values, start), random.Random(3)
        if not got:
            return {}
        def once() -> float:
            total = 0.0
            while True:
                net, met = dice.choice(got["nets"])
                total += net
                if met:
                    return total
        runs = sorted(once() for _ in range(2000))
        return {"finish": got["cost"], "finish_error": got["error"], "finish_paid": got["paid"], "finish_typical": runs[1000], "finish_bad": runs[1800], "finish_starts": 1 / got["chance"]}

    def by_hits(self, i: int) -> dict[str, list[tuple[float, dict]]]:
        """What the weapons that end at each place are worth, from MANY more crafts than the test priced: each by its damage and +levels, as the test's own weapons with about as much sold. A place
        few of the test's items ended at stood at what two or three examples made of it, and as a plan picks what looks dear, a staff worth 12 div was called worth 17 (2027-01-01)."""
        known, out = defaultdict(list), defaultdict(list)
        for l in getattr(self, "ended", {}).values():
            for b, o in l:
                if hits := market.strength(o).get("dps"):
                    known[level(o)].append((hits, b))
        self.curves = curves = {k: smooth(l) for k, l in known.items() if len(l) >= CURVE}
        if not curves:
            return {}
        for o in self.engine("play", start=self.starts[i], plan=self.plans[i][1], tries=MANY, seed=31, most=LONG)["out"]:
            if (hits := market.strength(o).get("dps")) and (curve := curves.get(level(o))):
                out[o["key"]].append((curve(hits), o))
        return out

    def plan(self, i: int, least: float = 0.01) -> list[dict]:
        """The places of a plan, most met first, each with what to do, what it is worth and where it leads."""
        out, paid = self.engine("plan", start=self.starts[i], plan=self.plans[i][1], least=least, most=800), self.starts[i]["cost"]
        new = [p for p in out if not p["do"] and p["item"]["ready"] and p["key"] not in self.sell]   # met only in the test, so nothing priced it: one with 990 damage was shown at 0 (2026-12-30)
        self.sell |= {p["key"]: v for p, v in zip(new, self.value(self.prices, [p["item"] for p in new]) if new else [])}
        usually = self.by_hits(i) if not self.aim else {}
        for p in out:
            keys = p.get("same", [p["key"]])
            got = [x for k in keys for x in getattr(self, "ended", {}).get(k, ())]
            if len(got) < SURELY:
                got = [x for k in keys for x in usually.get(k, ())] or got
            if not p["do"] and len(got) >= SHOWS:   # one place holds weapons of 520 and of 620 damage: what it sells for is the average of those met, shown on the one nearest to that
                self.sell[p["key"]] = usual = statistics.fmean(b for b, _ in got)
                p["item"] = min(got, key=lambda x: abs(x[0] - usual))[1]
                p["rolled"] = by_damage([(market.strength(o).get("dps"), b) for b, o in got])
            p["sells"], p["looks"] = self.sell.get(p["key"], 0.0), words(p["item"], self.places)
            if not p["do"] and (last := market.polished(p["item"], self.cost)[1]) and p["sells"] > 2 * last["cost"]:
                p["looks"] += polish_words(last)
            p.setdefault("worth", p["sells"])   # met only after the plan was made
            p["role"] = "sell" if self.aim and self.aim.own and not p["do"] and self.aim.met(p["item"]) else "salvage" if self.aim and self.aim.own and not p["do"] else "go on" if p["do"] else "sell" if p["sells"] >= paid else "salvage"
        if usually:   # the steps on the way are worth what those ends make them
            at = {p["key"]: p for p in out}
            for p in out:
                p["worth"] = p["worth"] if p["do"] else p["sells"]
            for _ in range(400):
                most = 0.0
                for p in reversed([p for p in out if p["do"]]):
                    to = [(at[k]["worth"], q) for k, q in p["to"] if k in at]
                    if share := sum(q for _, q in to):
                        new = sum(w * q for w, q in to) / share - p["do"]["cost"]
                        most, p["worth"] = max(most, abs(new - p["worth"])), new
                if most < 1e-6:
                    break
        now = {k: p["worth"] for p in out for k in p.get("same", [p["key"]])}
        shows = {p["key"]: p for p in out if p["do"] and p["do"]["use"] == "Reveal" and p["met"] >= 0.002}
        for x in self.engine("offered", groups=[[k, *(x for x in p.get("same", ()) if x != k)] for k, p in shows.items()], plan=self.plans[i][1]) if shows and not self.aim else []:
            ends = [e for line in x["lines"] for e in line["ends"]]
            sells = [self.curves[level(e)](market.strength(e)["dps"]) for e in ends] if usually and all(level(e) in self.curves and market.strength(e).get("dps") for e in ends) else [(a + b) / 2 for a, b in zip(self.value(self.judge, ends), self.value(self.prices, ends))]
            worth = iter([max(v, now.get(e["key"], now.get(e["like"], e["on"])) if e["on"] is not None else 0.0) for v, e in zip(sells, ends)])
            shows[x["key"]]["order"] = [(line["text"], line["none"], sorted((market.strength(e).get("dps") or 0, next(worth)) for e in line["ends"])) for line in x["lines"]]   # all of them: a list cut to the likely ones sent the rest the wrong way (2027-01-01)
        first = out[0]["key"] if out else ""
        return sorted(out, key=lambda p: (p["key"] != first, -p["met"]))

    def whole(self, i: int, least: float, spent: float) -> dict:
        """The whole plan for the page (projects/craft-planner/app/plan.js): every kind of item it knows, with its worth, its price and its step. Worked out once more with the prices the test came to, so
        that the steps, the worth of each item and the profit on top all rest on the same prices. Call it after judged(). least: the lower of the two profits found, which the plan may not beat: picking the best
        step at prices that are each a little off always looks better than it is."""
        was, sell = self.sell, {}
        met = {k: statistics.fmean(b for b, _ in got) for k, got in self.ended.items() if len(got) >= SHOWS}
        share = min(1.0, statistics.median(v / was[k] for k, v in met.items() if was.get(k))) if any(was.get(k) for k in met) else 1.0
        sell = {k: met.get(k, v * share) for k, v in was.items()} | met
        start = self.starts[i]
        key = self.engine.look([start])[0]["key"]

        def solved() -> tuple[dict, float]:
            plan = self.engine("solve", sell=sell, starts=[key], anew=True, least=GAIN, time=craft_rules.goal("use"))["plan"]
            out = self.engine("table", start=start, plan=plan)
            return out, out["states"][0][1] - start["cost"]
        known: set[str] = set()
        for _ in range(3):   # every item the plan leads to gets the price of items that stand there, by both halves of the listings: one alone had a top line worth nothing at a reveal
            sell = never_less(sell)
            out, gain = solved()
            new = [(k, x) for k, l in out["shows"] if k not in known for x in l]
            if not new:
                break
            by = defaultdict(list)
            for (k, _), a, b in zip(new, *(self.value(pool, [x for _, x in new]) for pool in (self.judge, self.prices))):
                by[k].append(math.sqrt(max(a, 0) * max(b, 0)))
            known |= by.keys()
            sell |= {k: statistics.fmean(v) for k, v in by.items()}
        share = 1.0
        for _ in range(3):
            sell = never_less(sell)
            out, gain = solved()
            if gain <= least + 0.02 * abs(least) or gain + spent <= 0:
                break
            less = max(0.5, (least + spent) / (gain + spent))
            sell, share = {k: v * less for k, v in sell.items()}, share * less
        out.pop("shows")
        return out | {"item": start, "share": round(share, 4)}

    def sanctified(self, start: dict, tries: int = 300) -> dict | None:
        """The last step an item can take: the Omen of Sanctification with a Divine Orb. What it brings then on average, what that costs, and how often a line of
        +levels goes up or down. Priced like an item that isn't sanctified; None while a line is still to reveal. [crafting/omens]"""
        if any(x.get("hidden") for x in start["lines"]) or SANCTIFY not in self.cost:
            return None
        dice, rolled, up, down = random.Random(5), [], 0, 0
        for _ in range(tries):
            own = []
            for x in start["lines"]:
                times = dice.uniform(*SPREAD)
                own.append(x | {"text": re.sub(r"\d+(?:\.\d+)?", lambda n: f"{round(float(n[0]) * times, 2 if '.' in n[0] else None):g}", x["text"])})  # noqa: B023
                if "to Level of" in x["text"]:
                    was, now = (float(re.search(r"\d+", t["text"])[0]) for t in (x, own[-1]))
                    up, down = up + (now > was), down + (now < was)
            rolled.append(start | {"lines": own})
        brings = self.value(self.prices, self.engine.look(rolled))
        return {"brings": statistics.fmean(brings), "typical": statistics.median(brings), "all": brings, "cost": self.cost[SANCTIFY] + self.cost.get("Divine Orb", 1.0), "up": up / tries, "down": down / tries}

    def close(self) -> None:
        self.engine.run.kill()
        for p in (self.prices, self.judge):
            p.pool.shutdown(cancel_futures=True)


def find(base: str, level: int = 82, bank: float = 1000.0, places: int = 1500, keep: int = 4, dears: tuple[float, ...] = (0.0,), say=print, aim: Aim | None = None, own: tuple[str, float] | None = None, rarity: str = "", deep: int = 0, fresh: float = 0, unseen: bool = False) -> tuple[Finder, list[dict]]:
    """The best plans for a base, judged, best first. own: a start named by its lines and its cost, instead of what saved listings offer. rarity: only starts of this kind.
    deep: so many of the best starts are searched once more, each alone."""
    f = Finder(base, level, say, aim=aim)
    starts, done = [f.named(*own)] if own else market.starts(f.engine.look, f.rows, base, bank, level, aim, f.pairs, f.lines, f.places, lambda shown: [p for p, _ in f.prices(shown)], fresh), []
    if not (starts := [s for s in starts if rarity in ("", s["rarity"])]):
        f.note(f"no {rarity} start on sale" + f" in the last {fresh:g} hours" * bool(fresh))
        return f, []
    if aim:
        starts = f.nearest(starts)
    if not own:   # the model gives some items far more than they are offered for: then it is wrong about that kind, and any small change to one would look like a profit
        looks = f.engine.look(starts)
        told = [max(a, b, math.sqrt(max(c, 0) * max(d, 0))) for a, b, c, d in zip(*(f.value(pool, looks) for pool in (f.prices, f.judge)), *(pool.alone(looks) for pool in (f.prices, f.judge)))]   # the model alone, too: the price is held down to what such a start asks, which hid that they disagree (2026-12-30)
        kept = starts if f.stated else [s for s, v in zip(starts, told) if v <= TWICE * s["cost"] + 1 or s["rarity"] == "magic"]   # a magic item is worn by nobody: it is bought to craft on, for less than its lines are worth on a rare
        f.note(f"{len(starts) - len(kept)} kinds of start left out: the prices worked out for them are over {TWICE} times what they are on sale for")
        starts = kept or starts[:1]
    if not own:   # nobody sells both to one buyer, so such a start pays for something the finished item has no use for
        told = f.engine.look(starts)
        starts = [s for s, shown in zip(starts, told) if not craft_buyers.clash(f.slot, [x[0] for x in shown["lines"] if x[4] != "x"])] or starts[:1]
    f.note(f"{len(starts)} kinds of start on sale up to {bank:g} divines")
    def search(starts: list[dict], keep: int, dears: tuple[float, ...] = dears) -> list[dict]:
        done = []
        for dear in dears:
            for i in f.look_around(starts, places, dear, keep)[:keep]:
                r = f.judged(i, 1500 if places > SHORT or aim else 400, bank)   # a first look: the long search of the best tells the exact figure
                plan = f.plan(i, 0.0005 if places > SHORT or aim else 0.01)   # what an owner walks through has every result, also rare ones
                if plan and not f.costing:
                    r["promised"] = plan[0]["worth"] - starts[i]["cost"]   # with the reveals counted finely, as the test meets them
                    if 0 < (share := (r["promised"] + r["spent"]) / (r["brings"] or 1)) < 1:   # the lower profit is the one shown, so the middle and the chance of a loss go with prices as low
                        net = sorted(share * b - s for b, s in f.tested)
                        r |= {"typical": net[len(net) // 2], "loses": sum(x < 0 for x in net) / len(net), "lost_bad": net[len(net) // 10]}
                done.append(r | {"plan": plan, "dear": dear} | ({"whole": f.whole(i, min(r["profit"], r["promised"]), r["spent"])} if r["profit"] > 0 and plan and not f.costing and not any(p.get("dps") for p in plan) else {}))
                if aim and aim.own:
                    f.note((f"{r['finish']:.2f} until finished, {r['finish_starts']:.1f} starts" if "finish" in r else "never finished") + f": {words(f.engine.look([starts[i]])[0], f.places)}")
                    continue
                f.note(f"{r['profit']:+.2f} a try (promised {r['promised']:+.2f}), loses {r['loses']:.0%}, spends {r['spent']:.2f}, 1 in 10 over {r['spent_bad']:.1f}: {words(f.engine.look([starts[i]])[0], f.places)}")
        return done

    done = search(starts, keep)
    if unseen and not own and (more := f.unseen(starts)):   # a search of their own: at a guessed price they would push the ones on sale out of this one
        f.note(f"{len(more)} starts that nobody listed, each counted at {UNSEEN_COST:g} div until somebody looks for one")
        done += search(more, keep)
    for r in sorted((r for r in done if r["profit"] > 0), key=lambda r: -r["profit"])[:0 if len(starts) == 1 and not unseen or f.costing else deep]:
        # A search shared by many starts stops before it sees what to do with their misses: one that made 25 sold them, and by itself it made 40 by desecrating them once more.
        f.note(f"alone, as deep as all of them together: {words(f.engine.look([r['start']])[0], f.places)}")
        done += search([r["start"]], 1, (r["dear"],))
    done = list({id(r["start"]): r for r in sorted(done, key=lambda r: r["profit"])}.values())
    if aim and aim.own:
        done.sort(key=lambda r: r.get("finish", math.inf))
        aim.sells = done[0].get("finish", aim.sells)   # what `next` on a real item needs to know
        return f, done
    return f, sorted(done, key=lambda r: -r["profit"])
