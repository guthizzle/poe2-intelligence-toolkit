"""What a crafted item sells for, what a start costs and how many buyers there are, for tools/route_finder.py. Reads the databases only.

A price is what the item should SELL for within a day, in two steps. What ones like it typically ask, learned from saved listings (tools/value_model.py), times what own items of that kind brought of it,
each on its own day (tools/quick_sale.py, which item_value.py uses too). Then never more than the third cheapest ask that is at least as good, as a buyer takes those first.
Until 2027-01-02 the price was the lowest of six such ceilings, one of them raised by a quarter, and nine tenths of that on a slot never sold in: five of seven crafts failed review on it. A ceiling says
what an item can't bring, not what it brings. tools/price_error.py --planned measures it on own sales, each with only the listings and sales from before it. Not a command. Stdlib only.
"""
from __future__ import annotations

import bisect
import hashlib
import json
import math
import multiprocessing
import re
import statistics
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from itertools import islice
from pathlib import Path

import asking_prices as asking
import craft_rules
import craft_sim
import db
import item_value
import line_worth
import listings
import metrics
import mods
import paths
import price_match
import prices
import records
import quick_sale
import sales
import value_model

USUAL = 0.9    # what a sale brings of the second cheapest ask, where only asks are known and no item (craft_targets.py)
UNDER = 0.97   # of a rival's ask: who wants to sell first goes just under it
CHANGES = {"additional Crafted Modifier": "Astrid's Creativity", "+1 Suffix Modifier allowed": "Serle's Triumph"}   # runes beside craft_opener that change what can be crafted
MARKS = {"D": "abyss", "C": "craft"}
DEFENCE = {"Armour": "ar", "Evasion": "ev", "Energy Shield": "es"}
PRICED_SINCE = "2027-01-02T08:06:00"   # when the way an item is priced last changed. Crafts found before it are never shown again: set it with every such change
MAIN = "dps", "es", "ar", "ev"   # what an item is strong in
NEARLY = 0.9   # a weapon a little weaker is what a buyer takes when it's cheaper
RIVAL, STEEP = 0.95, 8   # and from this share of the damage on it caps the price, its ask raised by the damage it lacks to this power (asks rise by the 3rd to 8th)
TAKEN = 3      # buyers take the cheapest first, so the third one as good is the most it can ask. On own weapon sales no dear one was then twice too high, while the second cheapest left a sixth of them at under half of what they brought
ALIKE = 1.03   # as strong, allowing for rounding
ENOUGH = 12    # listings of a base from which their strength says something
THIN = 25      # listings of a base from which its page names it as a base to buy
KNOWN = 60     # listings of a base from which on the two rules below hold: of 23 own armour sales they made no price worse there, and on bases with 14 to 24 listings three
FEW = 60       # listings of a slot with a line: with fewer, what it adds is taken from the same item without it. Movement speed is on most boots, and boots without it say nothing of boots with it
HARDER, HARDEST = 0.06, 1.5   # of its armour, evasion or energy shield: how far apart the stronger twins are that an item is held beside, and the strongest
WORN = {"amulets", "rings", "belts", "gloves", "boots", "helmets", "body"}
GOLD = 2.0     # divines for a million gold (owner, 2026-12-29)
WHITE = 0.5    # divines for a white base of a much crafted kind: ten Sekhema Sandals of item level 82 asked 0.43 to 0.51 in December 2026
NEAR = 8       # kinds of half-finished start for each number of good lines, the cheapest
UNSOLD = 1.0   # a day, for what the owner hasn't sold enough of to know: a judgement
HITS = re.compile(r"^adds .* (physical|fire|cold|lightning) damage$|increased physical damage", re.I)   # lines that are in a weapon's damage per second
ASIDE = re.compile(r"to Level of|increased Attack Speed|increased Critical Hit Chance")   # what else decides what such a weapon can become: the levels, and whether speed and crit can still come
ANY_HITS = "as much damage, from whatever lines"   # how such a start's price is told, which the page and the trade search read
STEP = 1.04    # a dearer weapon is a start of its own only with this much more damage than the cheaper ones
LUCKY, LIVE = 3, 24   # good lines from which a rare start is a lucky find: one counts only if it was for sale in the last hours that its kind was looked at. The two best crafts of 2026-12-30 started from
# items seen 2.5 days before, and a search found neither
FRESH = 3      # days: a start is costed from listings no older than this beside the newest of the slot, from older ones only when there are too few
BOUGHT = {"magic": 14_000, "rare": 58_000, "normal": 10_000}   # gold to buy an item [crafting/gold-costs]; staves, the dearest slot read


def strength(shown: dict) -> dict[str, float]:
    """{"dps"} of a weapon or {"es", "ar", "ev"} of armour at 20% quality, as the trade site counts them: as it is sold, with an iron rune in each
    free socket, or shown["bare"] as it is found."""
    damage = shown.get("dps")
    return {"dps": round(damage[1])} if damage and damage[1] else {DEFENCE[k]: round(v) for k, v in shown.get("def", ()) if v}


STRETCH = re.compile(r"(\d+)% increased Effect of (Pre|Suf)fixes")


def stretched(lines: list) -> list:
    """The lines as the game shows them on a jewel with "% increased Effect of Suffixes" or Prefixes: every line of that side has it in its numbers already."""
    more = {found[2].lower() + "fix": 1 + int(found[1]) / 100 for text, *_ in lines if (found := STRETCH.fullmatch(text))}
    return [[re.sub(r"\d+(?:\.\d+)?", lambda m: str(int(float(m[0]) * more[side])), text), side, *rest] if side in more else [text, side, *rest] for text, side, *rest in lines] if more else lines


def as_item(base: str, shown: dict) -> dict:
    """An item of the engine (finder.js show) as the price model reads it."""
    stats = {"quality": 20}
    if shown["dps"][1]:
        stats |= {"pdps": shown["dps"][0], "edps": shown["dps"][1] - shown["dps"][0]}
    stats |= {DEFENCE[k]: v for k, v in shown["def"]}
    own = [text.replace("\n", " / ") for text, *_ in stretched(shown["lines"])]
    return item_value.prepared(base, own,   # a locked line counts like any other: asks for them run a tenth higher, and a plan ended by fracturing a finished item for that
                               price_match.features(own, stats), False) | {"marks": [(text, bool(x[3])) for text, x in zip(own, shown["lines"])]}


ASKED_LATELY, SOME = 7, 5   # days; listings read, at least


@lru_cache(None)
def line_asks(pool: str, base: str = "") -> dict[tuple[str, bool], list[tuple[float, float]]]:
    """What an item of this base costs for one line alone: {(line, whether it is locked): [(roll asked for, second cheapest ask)]}, from the searches of the base or its whole slot that asked for nothing else, cheapest first.
    The model counts a locked line like a loose one, as finished items ask only a tenth more for it; but a mace with nothing good but a locked +4 Melee asked 45 where a loose one asked 6, and
    every plan to lock one lost money (2027-01-01)."""
    weapon = value_model.slot(pool) not in WORN and not pool.startswith(("rings", "amulets", "belts", "jewels"))   # a slot of weapons holds swords and maces, whose searches were apart
    alike = lambda other: other == pool if weapon else value_model.slot(other) == value_model.slot(pool)  # noqa: E731
    known, oldest = listings.bases(), (datetime.now(timezone.utc) - timedelta(days=ASKED_LATELY)).strftime("%Y-%m-%dT%H:%MZ")
    reads, out = defaultdict(list), {}
    for words, least, locked, search, at, of, amount, unit, _ in records.connect("listings", "line-searches").execute(
            "select distinct l.words, l.least, l.locked, s.search, s.time, s.base, s.price_amount, s.price_unit, s.listing_id from line_search l join listing_seen s on s.search = l.id "
            "where s.time >= ? and s.state = 'listed' and coalesce(l.item, '') in ('', ?)", (oldest, base)):
        if (ask := asking.in_divines(amount, unit, at)) is not None:
            reads[words, least, bool(locked), search, at].append((ask, known.get(of, "")))
    for (words, least, locked, *_), asks in reads.items():
        if len(asks) >= SOME and alike(asks[0][1]):
            own = out.setdefault((shape(words), locked), {})
            own[least] = min(sorted(asks)[1][0], own.get(least, math.inf))
    return {k: sorted(v.items()) for k, v in out.items()}


def half(rows: list[dict], n: int, by: int) -> list[dict]:
    """One of two halves of the listings, the same at every run. by: another way to cut."""
    return [r for r in rows if int(hashlib.sha1(r["id"].encode()).hexdigest()[4 * by:4 * by + 4], 16) % 2 == n]


STAY = 200   # files of what was learned that stay


def once(kind: str, of: object, make, keep, back):
    """What was worked out from the same data by the same code, kept in the private folder: every base of a slot learns from the same listings, and each search of one took
    half a minute for it. keep and back turn it into JSON and back."""
    folder = paths.data_dir() / "price-model" / "crafts"
    if not paths.data_dir().is_dir() or prices.PRICES != paths.prices():   # a test with data of its own
        return make()
    code = hashlib.sha256(Path(__file__).read_bytes() + item_value.code().encode())
    code.update(json.dumps(of, default=str, sort_keys=True).encode())
    file = folder / f"{kind}-{code.hexdigest()[:24]}.json"
    try:
        return back(json.loads(file.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError):
        out = make()
        paths.write_json(file, keep(out), None)
        for old in item_value.oldest(folder, "*.json")[:-STAY]:
            old.unlink(missing_ok=True)
        return out


def dearer(rows: list[dict]) -> dict[str, float]:
    """How much dearer the weapons of each base are than those of the slot's other bases with about as much damage and the same highest +level, a base with few listings pulled to 1. Greatswords ask
    1.6 times as much, Balanced Longswords 0.8: a craft on the second was priced by the first (2026-12-30)."""
    top = lambda r: max((v for k, v in r["features"].items() if "to level of" in k), default=0)  # noqa: E731
    seen = sorted((top(r), math.log(r["features"]["dps"]), math.log(r["div"]), r["base"]) for r in rows if r["div"] > 0)
    off = defaultdict(list)
    for level, power, ask, base in seen:
        i, j = (bisect.bisect_left(seen, (level, power + d)) for d in (-0.08, 0.08))
        if len(others := [x[2] for x in seen[i:j] if x[3] != base]) >= 4:
            off[base].append(ask - statistics.median(others))
    return {b: math.exp(statistics.median(l) * len(l) / (len(l) + 8)) for b, l in off.items()}


def learned(rows: list[dict]) -> value_model.Model:
    return once("model", rows, lambda: value_model.Model(rows), value_model.Model.light, lambda kept: value_model.Model.relit(kept, rows))


def alone(asks: dict, marks: list[tuple[str, bool]]) -> float:
    """What the best of these lines costs by itself. asks: line_asks(). marks: [(line, whether it is locked)]."""
    return max((ask for text, locked in marks for least, ask in asks.get((shape(text), locked), ()) if spans(text)[0][0] >= least), default=0.0)


class Pricer:
    """rows: what the model learns from. market: the listings a buyer could take instead, all of `rows` unless given.
    parts: one model for each half of the rows, and the lower price counts. A plan is picked for its high prices, so a price only one half supports is mostly luck."""

    def __init__(self, base: str, rows: list[dict], parts: bool = False, market: list[dict] | None = None, model: value_model.Model | None = None, sold: dict | None = None):
        """sold: what sales taught at some moment (quick_sale.saved), instead of the newest."""
        self.base = base
        self.models = [learned(half(rows, n, 2)) for n in (0, 1)] if parts else [model or learned(rows)]
        self.same = sorted((r for r in market or rows if r["base"] == base and not r["corrupted"]), key=lambda r: r["div"])
        kind = sales.classes().get(base)   # a slot of one-handed weapons holds swords and maces: who wants one doesn't take the other
        self.slot = [r for r in sorted(market or rows, key=lambda r: r["div"]) if r["features"].get("dps") and not r["corrupted"] and sales.classes().get(r["base"]) == kind]
        dear = dearer(self.slot)
        self.fair = {b: min(1.0, dear.get(base, 1.0) / dear[b]) for b in dear}   # what an ask on another base comes to on this one; never more than it asks
        self.pool = listings.bases().get(base, "")
        self.known = line_worth.Worth.learned(market or rows) if self.pool.startswith("jewels") else item_value.line_worth()   # as it was at the start: new listings land while a search runs, and each process learned them anew
        self.asks = line_asks(self.pool, base)
        self.kept = quick_sale.saved() if sold is None else sold
        self.levelled: dict[tuple, list[tuple[float, float]]] = {}
        self.told: list[float] = []   # what the model says of each of them, asked for once

    def warm(self) -> None:
        """Works out what every item() needs, before copies of this process share it."""
        self._undercut(math.inf)
        for m in self.models:
            m.where  # noqa: B018

    def item(self, item: dict) -> tuple[float, float | None]:
        """(what it should sell for, what the TAKEN cheapest listing as good asks, if there are so many). With nothing better on sale it is worth no less than without one of
        its lines: a focus fell from 19 div to 3 by a line of more Spell Damage, as all it then beat were cheap ones (2027-01-01)."""
        price, cap = self._priced(item)
        f = item["features"]
        if cap is None and not f.get("dps") and any(f.get(k) for k in MAIN):   # armour and foci: own sales of gloves came closer by it, those of caster staves and jewels didn't
            price = max([price, *(self._priced(item | {"features": {k: v for k, v in f.items() if k != gone}})[0] for gone in f if gone not in MAIN and "to level of" not in gone and self.known.pays(self.pool, gone))])
        return max(price, alone(self.asks, item.get("marks", ()))), cap

    def typical(self, item: dict) -> float:
        """What ones like it ask, before what sales bring of that."""
        return min(m.estimate(i) for i in self._harder(item) for m in self.models)

    def _priced(self, item: dict) -> tuple[float, float | None]:
        typical = self.typical(item)
        f = item["features"]
        sells = typical * quick_sale.share(item, typical, self.known, self.kept)["share"]
        cap = self._rival(f)
        return min(sells, cap or math.inf, self._as_strong(f), self._undercut(typical), self._one_short(f)), cap

    def _harder(self, item: dict) -> list[dict]:
        """The item, and the same with more of its armour, evasion or energy shield: it is worth no more than those. The model has few listings of the strongest and drops off there, so a robe with 850
        energy shield stood at twice one with 975, and a plan earned 9 div by a rune that took some away (2027-01-01)."""
        f = item["features"]
        main = None if f.get("dps") else max((k for k in MAIN if k != "dps" and f.get(k)), key=f.get, default=None)
        if not main or len(self.same) < KNOWN:
            return [item]
        steps = range(math.floor(math.log(f[main]) / HARDER) + 1, math.ceil(math.log(f[main] * HARDEST) / HARDER))   # the same rungs for every item, so that one a little weaker is held beside all a stronger one is
        return [item, *(item | {"features": f | {main: math.exp(n * HARDER)}} for n in steps)]

    def _one_short(self, features: dict[str, float]) -> float:
        """What the second cheapest listing as good but for one line asks, times what that line is surely worth. A robe with 975 energy shield and a line few have stood at 39 div, as nothing on sale had that
        line, while robes with more energy shield asked 14 without it (2027-01-01)."""
        if features.get("dps") or len(self.same) < KNOWN or not any(k in MAIN for k in features):
            return math.inf   # jewellery: no total there says how good the rest is
        known = lambda k: (self.known.of(self.pool, k) or (0, 0, 0))[2]  # noqa: E731
        paid = [(k, price_match.GOOD * v, math.exp(max(self.known.surely(self.pool, k), 0.0)) if k not in MAIN and known(k) < FEW else math.inf) for k, v in features.items() if self.known.pays(self.pool, k)]
        found = []
        for r in self.same:
            lost = [x for x in paid if r["features"].get(x[0], 0) < x[1]]
            if not lost or len(lost) == 1 and "to level of" not in lost[0][0]:
                found.append(r["div"] * (lost[0][2] if lost else 1.0))
        return sorted(found)[1] if len(found) > 1 else math.inf

    def _undercut(self, worth: float) -> float:
        """The second cheapest ask among listings of the base that are worth at least as much, whatever lines they have: a buyer takes that one. Without it a
        plan was paid 5.3 for a helmet while clearly better ones asked 5 (2026-12-30). On 120 own sales it is as close as without it."""
        if not self.told:
            self.told = [min(m.estimate(r) for m in self.models) for r in self.same]
        asks = [r["div"] for r, told in zip(self.same, self.told) if told >= worth]   # self.same is sorted by ask
        return asks[1] if len(asks) > 1 else math.inf

    def _rival(self, features: dict[str, float]) -> float | None:
        """What the TAKEN cheapest listing as good asks. Of a weapon: one on any base of its class with the same +levels or more and as much damage, or nearly as much for less. The damage line its number leaves out counts like a level: staves with it were planned at under half of what they brought."""
        if features.get("dps"):
            dps, levels = features["dps"], {k: v if k != line_worth.BESIDE else price_match.GOOD * v for k, v in features.items() if "to level of" in k or k == line_worth.BESIDE}
            asks: list[float] = []
            for least, its in self._with_levels(levels, True):   # cheapest first, and a weaker one only counts for more: once a third is found no dearer one can beat it
                if len(asks) >= TAKEN and least >= asks[TAKEN - 1]:
                    break
                if its >= RIVAL * dps:
                    bisect.insort(asks, least * max(1.0, dps / its) ** STEEP)
        else:
            asks = [r["div"] for r in self.same if price_match.as_good(self.known, self.pool, features, r["features"])]   # self.same is sorted by ask
        return asks[TAKEN - 1] if len(asks) >= TAKEN else None

    def _as_strong(self, features: dict[str, float]) -> float:
        """The second dearest ask among the listings with no more damage or defence than this. Saved searches often asked for a least amount, so a weak
        item has nothing like it among the listings, and the model alone gives it nearly the price of the strong ones. Binds on 2 of 115 own sales."""
        main = max((k for k in MAIN if features.get(k)), key=features.get, default=None)
        if self.pool.startswith("foci"):
            return math.inf   # who buys a focus reads its spell lines: by its energy shield one was capped at a fifth of what its like asked
        weapon = main == "dps"   # one with as few +levels on another base of the slot is as good to a buyer; one base alone has few near it
        pool = self.slot if weapon else self.same
        if not main or len(pool) < ENOUGH:
            return math.inf
        rows = reversed(self._with_levels({k: v for k, v in features.items() if "to level of" in k}, False)) if weapon else ((o["div"], o["features"].get(main, 0)) for o in reversed(pool))
        asks = [ask for ask, its in islice((x for x in rows if x[1] <= ALIKE * features[main]), 2)]   # dearest first
        return asks[-1] if asks else 0.0

    def _with_levels(self, levels: dict[str, float], more: bool) -> list[tuple[float, float]]:
        """(what it asks, counted on this base, its damage) of each weapon of the slot with the same +levels or more, or with no more than those; cheapest first. Kept: a search asks for hundreds of
        thousands of prices with the same few +levels, and going through the slot each time took two thirds of all its time (2027-01-02)."""
        key = more, *sorted(levels.items())
        if key not in self.levelled:
            fits = (lambda f: all(f.get(k, 0) >= v for k, v in levels.items())) if more else (lambda f: all(v <= levels.get(k, 0) for k, v in f.items() if "to level of" in k))
            self.levelled[key] = sorted((r["div"] * self.fair.get(r["base"], 1.0), r["features"]["dps"]) for r in self.slot if fits(r["features"]))
        return self.levelled[key]

    def __call__(self, shown: dict) -> tuple[float, float | None]:
        return self.item(as_item(self.base, shown)) if shown["ready"] and shown["lines"] else (0.0, None)


_pricer: Pricer | None = None


def _start(*args) -> None:
    global _pricer
    metrics.worker()
    _pricer = args[0] if len(args) == 1 else Pricer(*args)


def _one(shown: dict) -> tuple[float, float | None]:
    return _pricer(shown)


def _alone(shown: dict) -> float:
    return min(m.estimate(as_item(_pricer.base, shown)) for m in _pricer.models)


class Pool:
    """A Pricer on several cores."""

    def __init__(self, base: str, rows: list[dict], parts: bool = False, market: list[dict] | None = None, cores: int = 4):
        args = base, rows, parts, market
        if fork := multiprocessing.get_start_method() == "fork":   # a copy of this process has all it knows: learned once here, not once by each
            args = (Pricer(*args),)
            args[0].warm()
        self.pool = ProcessPoolExecutor(cores, mp_context=multiprocessing.get_context("fork") if fork else None, initializer=_start, initargs=args)

    def __call__(self, shown: list[dict]) -> list[tuple[float, float | None]]:
        return list(self.pool.map(_one, shown, chunksize=40))

    def alone(self, shown: list[dict]) -> list[float]:
        """What the model says by itself, whatever listings ask: where that is far from an ask, one of the two is wrong."""
        return list(self.pool.map(_alone, shown, chunksize=40))


class Unpriced:
    """Stands for a Pool where nothing here says what an item sells for: everything counts as worth nothing."""

    def __init__(self):
        self.pool = self

    def __call__(self, shown: list[dict]) -> list[tuple[float, None]]:
        return [(0.0, None)] * len(shown)

    def alone(self, shown: list[dict]) -> list[float]:
        return [0.0] * len(shown)

    def shutdown(self, **_) -> None:
        pass


def plain(base: str) -> list[dict]:
    """The saved listings of one base with their asks, also of jewels, which the price model leaves out: what a craft can start from."""
    return [{**{k: i[k] for k in ("id", "base", "div", "time", "ilvl", "mods")}, "corrupted": bool(listings.stats_of(i).get("corrupted"))} for i in listings.saved(None) if i["base"] == base and i["div"] and i["mods"]]


def every() -> list[dict]:
    """Every saved listing a craft can be priced by: jewels too, which the price of a single item leaves out."""
    return item_value.saved(None, without=("tablet",))


def saved(pool: str) -> list[dict]:
    """Every saved listing of the slot, a weapon without a rune at what it has with iron runes in its sockets."""
    return _of_slot(pool, every(), _shown)


def _shown() -> dict[str, dict]:
    return {str(i["id"]): i for i in listings.saved(None)}


_once_rows, kept_shown = lru_cache(None)(every), lru_cache(None)(_shown)


def _of_slot(pool: str, every: list[dict], shown_now) -> list[dict]:
    slot = value_model.slot(pool)
    rows = [r for r in every if value_model.slot(r["pool"]) == slot]
    shown = shown_now() if any("dps" in r["features"] for r in rows) else {}
    return [with_runes(r, listings.stats_of(shown[str(r["id"])])) if str(r["id"]) in shown else r for r in rows]


@lru_cache(None)
def kept(pool: str) -> list[dict]:
    """saved(), read once: for what looks at many finished crafts, as each reading takes seven seconds. Don't change the rows."""
    return _of_slot(pool, _once_rows(), kept_shown)


@lru_cache(None)
def sockets(base: str) -> int:
    row = db.game().execute("select c.sockets from item_base b join craft_class c on c.class = b.class where b.name = ?", (base,)).fetchone()
    return (row[0] if row else None) or 1


def with_runes(r: dict, stats: dict) -> dict:
    """A crafted weapon is counted with iron runes in its sockets, and who buys one without, or with others, puts them in: half the one-hand swords on sale have none, and counted as they stood they
    looked 25 to 40 damage a second weaker than the same sword made here; staves with elemental runes looked stronger or weaker than they would be (2027-01-01)."""
    if not stats.get("pdps") or "dps" not in r["features"] or (rate := rates().get(r["base"])) is None:
        return r
    marks = [(m, t) for m, t, _ in map(listings.split_mod, r["mods"].split(" | "))]
    number = lambda words, only: sum(float(x) for m, t in marks if only(m) for x in re.findall(rf"(?<![\d.])(\d+(?:\.\d+)?)% increased {words}", t) if not t.startswith("Bonded"))  # noqa: E731
    rune, own = (lambda m: m == "R"), (lambda m: m != "R")
    had = number("Physical Damage", rune)
    if had >= GREATER * sockets(r["base"]):
        return r
    full = stats["pdps"] * (100 + price_match.BASE_QUALITY) / (100 + min(stats.get("quality", 0), price_match.BASE_QUALITY))
    dps = r["features"]["dps"] + full * (GREATER * sockets(r["base"]) - had) / (100 + had + number("Physical Damage", own))
    fast, faster = number("Attack Speed", lambda m: True), number("Attack Speed", rune)
    dps -= sum((float(a) + float(b)) / 2 for m, t in marks if m == "R" and not t.startswith("Bonded") for a, b in re.findall(r"Adds (\d+) to (\d+) (?:Fire|Cold|Lightning|Chaos) Damage", t)) * rate * (1 + fast / 100)
    return r | {"features": r["features"] | {"dps": dps * (100 + fast - faster) / (100 + fast)}}


@lru_cache(None)
def rates() -> dict[str, float]:
    return {b["name"]: b["rate"] for b in craft_sim.bases().values() if b.get("rate")}


def own_sales(pool: str) -> list[dict]:
    """The owner's sales of the slot at half a divine or more, as the price model reads them."""
    slot, kinds, book, out = value_model.slot(pool), listings.bases(), prices.Book(), []
    for r in sales.saved():
        if value_model.slot(kinds.get(r["base"], "")) == slot and (div := sales.in_divines(r["price"], prices.when(r["time"]), book) or 0) >= 0.5:
            stats = r.get("stats") or sales.worked_out(r["base"], r["mods"])
            features = price_match.features(listings.own_mods(r["mods"]), stats)
            out.append(with_runes({**item_value.prepared(r["base"], r["mods"], features, r["corrupted"]), "div": div, "time": prices.when(r["time"]), "id": r["id"] or f"{r['name']} {r['time']}", "mods": " | ".join(r["mods"])}, stats))
    return out


LIKE, AROUND = 3, 0.15   # so many listings like an item before there is a price for it; of a weapon: so near in the log of its damage
LATELY = 5               # days: an ask older than this says little of today


def alike(base: str, pool: str, features: dict[str, float]) -> int:
    """How many listings of the last days a price for such an item rests on: weapons of its class with the same +levels and about as much damage; else what has all but one of the lines somebody pays for, at four fifths of the roll."""
    since, kinds = datetime.now(timezone.utc) - timedelta(days=LATELY), sales.classes()
    rows = [r for r in kept(pool) if r["time"] >= since and not r["corrupted"]]
    if dps := features.get("dps"):
        levels = {k: v for k, v in features.items() if "to level of" in k}
        return sum(1 for r in rows if kinds.get(r["base"]) == kinds.get(base) and r["features"].get("dps") and abs(math.log(r["features"]["dps"] / dps)) <= AROUND and all(r["features"].get(k) == v for k, v in levels.items()))
    known = item_value.line_worth()
    paid = {k: 0.8 * v for k, v in features.items() if known.pays(pool, k)}
    return sum(1 for r in rows if sum(r["features"].get(k, 0) < v for k, v in paid.items()) <= (len(paid) > 1))


def sure(base: str, lines: list[str] = (), dps: float | None = None) -> dict:
    """How sure the price of a finished item is: {"level": "fair", "rough" or "none", "words"}. lines: its own, as the game writes them. With level "none" there is no price yet, and the words say what search would give one."""
    pool, got = listings.bases()[base], quick_sale.share({"base": base, "features": {}}, DEARLY, item_value.line_worth())
    n, name, near = got["sales"], got["kind"].lower(), math.exp(got["off"])
    if lines:
        features = price_match.features(list(lines), sales.worked_out(base, list(lines)))
        features |= {"dps": dps} if dps else {}
        if (many := alike(base, pool, features)) < LIKE:
            what = f"{base} or its like at about {dps:.0f} damage a second with the same +levels" if dps else f"{base} or its like with " + ", ".join(t for t in lines)
            return {"level": "none", "words": f"can't price this yet: {many or 'none'} like it seen on sale in the last {LATELY} days. It needs a search for {what}"}
        seen = f"{many} like it seen on sale in the last {LATELY} days. "
    else:
        seen = ""
    if n >= quick_sale.SURE:
        return {"level": "fair", "words": f"{seen}What like ones typically ask, cut to what {n} of your own {name} brought of it. Half of such prices were within {near:.1f} times, and never more than the third cheapest as good asks"}
    if n >= quick_sale.FEW:
        return {"level": "rough", "words": f"{seen}What like ones typically ask, cut to what the {n} {name} you have sold brought of it. Rough: so few say little, so sell one before making more"}
    return {"level": "rough", "words": f"{seen}You have sold {n or 'no'} {name}{' so far' * (n > 0)}, so it is counted at {got['share']:.0%} of what like ones typically ask, as your other kinds brought in the middle. Rough: half of such prices are further off than {near:.1f} times, so sell one before making more"}


DEARLY = 20.0   # divines: about what a craft is made for


def paid(base: str) -> dict:
    """What a sale takes off a rival's ask, and what the prices here rest on: {"share", "sales", "counted"}. Pricer has what sales bring in its prices already."""
    got = quick_sale.share({"base": base, "features": {}}, DEARLY, item_value.line_worth())
    return {"share": UNDER, "sales": got["sales"], "counted": got["share"]}


NUMBERS = re.compile(r"\((-?[\d.]+)-(-?[\d.]+)\)|(?<![\d.(-])(\d+(?:\.\d+)?)")


def spans(text: str) -> list[tuple[float, float]]:
    return [(float(a), float(b)) if a else (float(c), float(c)) for a, b, c in NUMBERS.findall(text)]


def doubles(pool: list[dict]) -> list[dict]:
    """The pool's modifiers of two lines, as whole() needs them: the shape and range of each line. The best tier first."""
    out = []
    for m in pool:
        if m["src"] in ("roll", "essence", "abyss") and m["text"].count("\n") == 1:
            a, b = m["text"].split("\n")
            if len(spans(a)) == len(spans(b)) == 1:
                singles, beside = ([spans(x["text"])[0] for x in pool if x["side"] == m["side"] and "\n" not in x["text"] and shape(x["text"]) == shape(t) and len(spans(x["text"])) == 1] for t in (a, b))
                out.append({"side": m["side"], "level": m["level"], "a": (shape(a), *spans(a)[0]), "b": (shape(b), *spans(b)[0]), "singles": singles, "beside": beside})
    return sorted(out, key=lambda m: -m["level"])


class Places(dict):
    """How many lines of each side a rare holds. each: what its kind of item allows before the base's own rules; a magic one holds one a side."""
    each = 3


def places(base_lines: list[str], each: int = 3) -> Places:
    """How many lines of each side a rare can have, from its base's implicit lines ("-1 Prefix Modifier allowed"). each: what the kind of item allows, 2 on a jewel."""
    out = Places(prefix=each, suffix=each)
    out.each = each
    for n, side in re.findall(r"([+-]\d+) (Prefix|Suffix) Modifiers? allowed", "\n".join(base_lines)):
        out[side.lower()] += int(n)
    return out


def polished(shown: dict, cost: dict[str, float]) -> tuple[dict, dict | None]:
    """A finished item as it would be sold, and the catalysts that takes: {"use", "times", "quality", "cost"} or None. Quality can lift "+3 to Level of all Spell Skills" to +4."""
    texts = {line[0] for line in shown["lines"]}
    for catalyst, old, new, needs, quality, uses in craft_rules.tables().execute("select catalyst, line, becomes, needs, quality, uses from craft_quality"):
        if old in texts and needs in texts and catalyst in cost:
            return {**shown, "lines": [[new if line[0] == old else line[0], *line[1:]] for line in shown["lines"]]}, {"use": catalyst, "times": uses, "quality": quality, "cost": uses * cost[catalyst]}
    return shown, None


def _three(b: dict, own: list[dict], pairs: list[dict], value) -> dict | None:
    """Both lines of a modifier added to another modifier's: three modifiers shown as two lines. Takes its part out of both and returns it."""
    def part(x: dict, of: tuple, singles: list[tuple[float, float]]) -> int | None:
        rest = next(((lo, hi) for lo, hi in singles if lo + of[1] <= value(x) <= hi + of[2]), None)
        return rest and round(min(max((of[1] + of[2]) / 2, value(x) - rest[1]), value(x) - rest[0]))

    for m in pairs:
        for a in own:
            if a is not b and a.get("many") and a["side"] == b["side"] == m["side"] and shape(a["text"]) == m["a"][0] and shape(b["text"]) == m["b"][0]:
                one, two = part(a, m["a"], m["singles"]), part(b, m["b"], m["beside"])
                if one and two:
                    said = [x["text"].replace(f"{value(x):g}", f"{n:g}", 1) for x, n in ((a, one), (b, two))]
                    for x, n in ((a, one), (b, two)):
                        x["text"] = x["text"].replace(f"{value(x):g}", f"{value(x) - n:g}", 1)
                        x.pop("many")
                    return {**b, "text": "\n".join(said), "made": "roll", "locked": False}
    return None


def whole(own: list[dict], pairs: list[dict]) -> list[dict]:
    """The trade site shows a modifier of two lines as two, and adds its first number to a line of the same words ("many": more than one tier there).
    Put back as the modifiers they are."""
    own = [dict(x) for x in own]
    value = lambda x: spans(x["text"])[0][0]  # noqa: E731
    for b in list(own):
        fits = [(m, a) for m in pairs if m["side"] == b["side"] and m["b"][0] == shape(b["text"]) and m["b"][1] <= value(b) <= m["b"][2]
                for a in own if a is not b and a["side"] == b["side"] and shape(a["text"]) == m["a"][0]]
        if alone := next((a for m, a in fits if not a.get("many") and m["a"][1] <= value(a) <= m["a"][2]), None):
            own.remove(alone)
            b["text"] = alone["text"] + "\n" + b["text"]
            continue
        if b.get("many") and (split := _three(b, own, pairs, value)):
            own.append(split)
            continue
        for m, a in fits:
            rest = next(((lo, hi) for lo, hi in m["singles"] if lo + m["a"][1] <= value(a) <= hi + m["a"][2]), None)
            if a.get("many") and rest:
                both, words = value(a), a["text"]
                part = round(min(max((m["a"][1] + m["a"][2]) / 2, both - rest[1]), both - rest[0]))
                a["text"] = words.replace(f"{both:g}", f"{both - part:g}", 1)
                b["text"] = words.replace(f"{both:g}", f"{part:g}", 1) + "\n" + b["text"]
                break
    return [{k: v for k, v in x.items() if k != "many"} for x in own]


def lines(row: dict, pairs: list[dict] = ()) -> list[dict]:
    """A saved listing's own lines as the engine takes them. pairs: doubles() of its pool."""
    out = []
    for mark, text, tier in map(listings.split_mod, row["mods"].split(" | ")):
        if mark not in listings.ADDED:
            out.append({"text": text.replace(" / ", "\n"), "side": "prefix" if tier.startswith("P") else "suffix", "made": MARKS.get(mark, "roll"), "locked": mark == "F", "many": "+" in tier})
    return whole(out, pairs)


GREATER = 18   # percent of a Greater Iron Rune, which the finished item gets
IRON = 20   # percent the best iron rune gives: more than that takes two sockets


def socketed(row: dict) -> dict:
    """What a saved listing shows of its sockets: {"runes": the ones that change what can be crafted, "sockets": how many it has at least}."""
    opens = dict(craft_rules.tables().execute("select opens, rune from craft_opener"))
    runes, used = [], 0
    for mark, text, _ in map(listings.split_mod, row["mods"].split(" | ")):
        if mark == "R" and not text.startswith("Bonded"):
            name = opens.get((re.match(r"Can roll (\w+) modifiers", text) or ["", ""])[1].lower()) or next((n for words, n in CHANGES.items() if words in text), None)
            iron = re.match(r"(\d+)% increased (Armour, Evasion and Energy Shield|Physical Damage)$", text)
            runes += [name] if name else []
            used += math.ceil(int(iron[1]) / IRON) if iron else 1
    return {"runes": sorted(set(runes)), "sockets": used}


def rarity(own: list[dict]) -> str:
    """Listings don't say it: one line a side at most reads as magic."""
    return "magic" if len(own) <= 2 and len({x["side"] for x in own}) == len(own) else "rare"


def white(base: str, level: int, junk: list[float]) -> tuple[float, str, int]:
    """What a white base costs, how that is known, and its item level. junk: asks for ones with nothing good on them; a white one can't be dearer. Without any, the usual price.
    With no white ones of this level saved, those of 75 or more count: only a few of the best tiers need more, and the craft is worked out at 75 then."""
    plain = [i for i in listings.saved(None) if i["base"] == base and i["div"] and not listings.stats_of(i).get("corrupted") and all(listings.split_mod(m)[0] in listings.ADDED for m in i["mods"].split(" | ") if m)]
    for least in dict.fromkeys((level, min(level, 75))):
        asks = sorted(i["div"] for i in plain if int(i["ilvl"] or 0) >= least)
        if len(asks) >= 3:
            return asks[1], f"second cheapest of {len(asks)} saved white ones", least
    if len(junk) > 1 and sorted(junk)[1] > WHITE and min(junk) > WHITE:
        return sorted(junk)[1], "assumed: as dear as the cheapest with nothing good on them", level
    return WHITE, "assumed: what a white Sekhema Sandals of item level 82 asks, the one much crafted base with saved white listings", level


def starts(look, rows: list[dict], base: str, bank: float, level: int = 82, aim=None, pairs: list[dict] = (), pool: list[dict] = (), most: dict | None = None, worth=None, fresh: float = 0) -> list[dict]:
    """What a craft can start from: {"rarity", "lines", "runes", "sockets", "ilvl", "cost", "listed", "seen", "why"}. A white base comes first. Then half-finished
    ones: for every set of good lines a saved listing has, the second cheapest listing with at least those, that very item at its own ask, as many as NEAR for each
    rarity and number of good lines. (Magic and rare counted together, spoiled rares for 0.2 divines hid the magic one for 2 that was the best craft of its base. A better roll at the price of a worse one made a spear of 600 damage cost what one of 500 did, and swapping a worthless line "earned" 50 divines.)
    With too few of this base, other bases of the slot tell the price, when all their lines are in this base's `pool`. Listings of the last days (FRESH) come first.
    aim: what is wanted; a listing that already is that is no start. most: places().
    fresh: only half-finished ones of this very base that were for sale in the last so many hours.
    worth: what engine items sell for on this base. An ask borrowed from another base never counts for less, as some bases are dear by themselves."""
    most = most or places([])
    rolls = {shape(m["text"]) for m in pool} if most == places([]) else set()   # a base that holds more or fewer lines is a market of its own
    fixed = sanctified()   # nothing can be crafted on those
    mine = [r for r in rows if (r["base"] == base or rolls) and not r["corrupted"] and r["div"] <= bank and r.get("id") not in fixed]
    blood = {shape(m["text"]) for m in pool if m["src"] == "blood"} - {shape(m["text"]) for m in pool if m["src"] == "roll"}
    made = {shape(m["text"]) for m in pool if m["src"] == "essence"} - {shape(m["text"]) for m in pool if m["src"] != "essence"}
    # A bloodmark's line can't be removed, whatever the site calls it. A fractured line that only an essence gives is still the item's one crafted line: of 490 amulets with a fractured +20% quality
    # one had another crafted line, and that base has a socket. A loop of essences on such an amulet looked like 75 div a craft, and the game refuses its first step (2026-12-31).
    held = lambda own: [x | ({"locked": True} if shape(x["text"]) in blood else {}) | ({"made": "craft"} if x["locked"] and shape(x["text"]) in made else {}) for x in own]  # noqa: E731
    asked = [{"rarity": rarity(own), "lines": own, **socketed(r), "ilvl": int(r.get("ilvl") or level)} for r, own in ((r, held(lines(r, pairs))) for r in mine)]
    fits = lambda i: all(sum(x["side"] == s for x in i["lines"]) <= most[s] + (s == "suffix" and "Serle's Triumph" in i["runes"]) for s in ("prefix", "suffix"))  # noqa: E731
    offers, junk = [], []
    usable = [(r, i) for r, i in zip(mine, asked) if fits(i) and (r["base"] == base or all(shape(x["text"]) in rolls for x in i["lines"]))]   # the others: what the site showed can't be told apart
    for (r, item), shown in zip(usable, look([i for _, i in usable])):
        good = frozenset((x[4], x[3]) for x in shown["lines"] if x[4] != "x")
        if r["base"] != base and any(r["features"].get(k, 0) * ALIKE < v for k, v in strength(shown.get("bare", shown)).items()):
            continue   # a weaker base: its price is no price for the same lines on this one
        if not good:
            if r["base"] == base:
                junk.append(r["div"])
        elif not (aim and aim.met(shown)):
            stuck = sum(x[3] and x[4] == "x" for x in shown["lines"])   # worthless lines nothing can remove
            offers.append({"shown": shown, "own": r["base"] == base, "div": r["div"], "time": r["time"], "item": item, "good": good, "like": (item["rarity"], stuck, tuple(item["runes"]), item["sockets"] > 1, band(item["ilvl"])),
                           "dps": r.get("features", {}).get("dps", 0), "bare": strength(shown.get("bare", shown)).get("dps", 0), "sides": tuple(sum(x[1] == s for x in shown["lines"]) for s in ("prefix", "suffix")),
                           "rest": frozenset((x[4], x[3]) for x in shown["lines"] if ASIDE.search(x[0]))})
    if fresh:
        offers = [o for o in offers if o["own"] and datetime.now(timezone.utc) - o["time"] <= timedelta(hours=fresh)]
    cost, why, least = white(base, level, junk)
    out = [{"rarity": "normal", "lines": [], "ilvl": least, "cost": cost, "listed": 0, "seen": None, "why": why}] if not fresh else []
    newest = max((r["time"] for r in rows), default=None)
    new = lambda l: [o for o in l if (newest - o["time"]).days < FRESH]  # noqa: E731
    live = lambda o: newest - o["time"] <= timedelta(hours=LIVE)  # noqa: E731
    offers = [o for o in offers if o["item"]["rarity"] != "rare" or len(o["good"]) < LUCKY or live(o)]
    found, taken = defaultdict(list), set()
    for good, like in dict.fromkeys((o["good"], o["like"]) for o in sorted(offers, key=lambda o: o["div"])):
        near = sorted((o for o in offers if o["like"] == like and o["good"] >= good), key=lambda o: o["div"])
        own = [o for o in near if o["own"]]
        as_good = next((l for l in (new(own), new(near), own, near) if len(l) > 1), [o for o in near if live(o) and o["item"]["rarity"] == "rare" and len(good) >= LUCKY])   # a lucky find is often the only one: that very item
        if as_good and id(as_good[min(1, len(as_good) - 1)]) not in taken:
            pick = as_good[min(1, len(as_good) - 1)]
            taken.add(id(pick))
            here, old = all(o["own"] for o in as_good), "" if len(new(as_good)) > 1 or len(as_good) == 1 else f", all older than {FRESH} days, so look before you count on it"
            found[pick["item"]["rarity"], len(pick["good"])].append({**pick["item"], "cost": pick["div"], "listed": len(as_good), "seen": f"{pick['time']:%Y-%m-%dT%H:%MZ}",
                                     **({} if here else {"shown": pick["shown"]}), "why": (f"the second cheapest of {len(as_good)} saved listings with at least these good lines" if len(as_good) > 1 else "the only saved listing with at least these good lines") + ("" if here else ", on other bases of the slot") + old})
    # What such a start costs today: one for 4 divines was five days old, and those at least as good asked 17 and 20 when somebody looked again.
    today = [o for o in offers if o["own"] and live(o) and (o["item"]["rarity"] == "magic" or len(o["good"]) >= LUCKY)]
    for s in (s for (kind, n), l in found.items() for s in l if "shown" not in s and s["why"][:8] != "the very" and s["seen"] < f"{newest - timedelta(hours=LIVE):%Y-%m-%dT%H:%MZ}"):
        if now := sorted((o["div"], o["time"]) for o in today if o["item"]["rarity"] == s["rarity"] and covers(o["item"]["lines"], [x for x, y in zip(s["lines"], look([s])[0]["lines"]) if y[4] != "x"])):
            if (ask := now[min(1, len(now) - 1)][0]) > s["cost"]:
                s |= {"cost": ask, "listed": len(now), "seen": f"{now[0][1]:%Y-%m-%dT%H:%MZ}", "why": f"the {'second cheapest' if len(now) > 1 else 'only one'} of {len(now)} listed within {LIVE} hours of the newest and at least as good. An older one asked {s['cost']:.3g}"}
    for o in sorted((o for o in today if id(o) not in taken), key=lambda o: o["div"])[:NEAR]:
        if any(s["cost"] <= o["div"] and s["rarity"] == o["item"]["rarity"] and len(s["lines"]) <= len(o["item"]["lines"]) and covers(s["lines"], o["item"]["lines"]) for l in found.values() for s in l):
            continue   # one as good is there for no more
        found[o["item"]["rarity"] + " today", len(o["good"])].append({**o["item"], "cost": o["div"], "listed": 1, "seen": f"{o['time']:%Y-%m-%dT%H:%MZ}", "why": "that very item, at what it asks"})
    strongest: dict[tuple, float] = {}
    for x in sorted((o for o in offers if o["bare"] and o["item"]["rarity"] == "rare" and (o["own"] or o["dps"] * ALIKE >= o["bare"])), key=lambda o: o["div"]):   # which lines give a weapon its damage is all one to a buyer: with exact lines there is
        # one like it in a week, with as much damage and the same places free there are several today
        kind = x["like"], x["sides"], x["rest"]
        near = [o for o in offers if o["like"] == x["like"] and o["sides"] == x["sides"] and o["rest"] == x["rest"] and o["dps"] * ALIKE >= x["bare"]]
        as_good = sorted(new(near), key=lambda o: o["div"])
        if len(as_good) < (1 if live(x) and len(x["good"]) >= LUCKY else 2) or x["bare"] < STEP * strongest.get(kind, 0):
            continue
        strongest[kind] = x["bare"]
        cost_ = max(as_good[min(1, len(as_good) - 1)]["div"], x["div"])
        found["damage"].append({**x["item"], "cost": cost_, "listed": len(as_good), "seen": f"{max(o['time'] for o in as_good[:3]):%Y-%m-%dT%H:%MZ}",
                                "why": f"the {'second cheapest' if len(as_good) > 1 else 'only one'} of {len(as_good)} saved listings with {ANY_HITS}, the same levels, attack speed or crit where it has them, and the same places free, on other bases of the slot too"})
    borrowed = [s for l in found.values() for s in l if "shown" in s]
    for s, price in zip(borrowed, worth([s.pop("shown") for s in borrowed]) if worth and borrowed else ()):
        if price > s["cost"]:
            s["cost"], s["why"] = price, s["why"] + f". It asked {s['cost']:.3g} div; counted at {price:.3g}, what this base makes of it"
    for s in borrowed:
        s.pop("shown", None)
    out += [s for k, l in found.items() for s in sorted(l, key=lambda s: s["cost"])[:NEAR * (3 if k == "damage" else 1)]]
    for s in out:
        s["gold"] = BOUGHT[s["rarity"]]
        s["cost"] += s["gold"] / 1e6 * GOLD
    return out


def sanctified() -> frozenset[str]:
    """The saved listings that say they are sanctified."""
    return frozenset(r["id"] for r in listings.saved(None) if listings.stats_of(r).get("sanctified"))


def covers(have: list[dict], want: list[dict]) -> bool:
    """Whether an item has every one of these lines, of the same kind and with as high a roll. A level more is as good."""
    size = lambda text: statistics.fmean(map(float, re.findall(r"\d+(?:\.\d+)?", text)) or [0]) if re.search(r"\d", text) else 0  # noqa: E731
    return all(any(shape(x["text"]) == shape(y["text"]) and size(x["text"]) >= size(y["text"]) * .98 for x in have) for y in want)


def least_level(level: int) -> int:
    """The lowest item level that rolls the same as this one, as band() tells them apart."""
    return max([x for x in (65, 75, 82) if x <= level], default=level)


def band(level: int) -> int:
    """Item levels between which the same lines can roll, nearly: the best tiers come at 65, 75 and 82 (finder.js has the same)."""
    return sum(level >= x for x in (65, 75, 82))


def gold() -> dict[str, float]:
    """The exchange's gold fee of each material, in divines."""
    return {n: g / 1e6 * GOLD for n, g in craft_rules.tables().execute("select name, gold from craft_material where gold is not null")}


def pace(sales: list[dict], base: str, least: float = 5) -> tuple[float, str, str]:
    """How many a day the owner sells: (number, "sales" or "assumed", in words). Only own sales at 5 divines or more count: a listing that is gone may have been
    taken down, so saved listings and what others count from them never say how fast a thing sells. Five sales over three days are enough, of the base or else of its slot.
    least: count own sales from this price on instead, for a craft that sells for less, as tablets and jewels do."""
    for mine, of in (([r["time"] for r in sales if r["base"] == base and r["div"] >= least], base), ([r["time"] for r in sales if r["div"] >= least], "its slot")):
        days = (max(mine) - min(mine)).total_seconds() / 86400 if mine else 0
        if len(mine) >= 5 and days >= 3:
            return len(mine) / days, "sales", f"{len(mine)} own sales of {of} at {least:g} divines or more in {days:.0f} days"
    return UNSOLD, "assumed", f"no pace known: too few own sales of {base} and its slot. Counted as {UNSOLD:g} a day"


def middle(text: str) -> str:
    """A modifier's text with the middle of each range."""
    def half_way(m: re.Match) -> str:
        x = (float(m[1]) + float(m[2])) / 2
        return f"{x:.2f}".rstrip("0").rstrip(".") if "." in m[1] + m[2] else str(round(x))
    return re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", half_way, text)


def shape(text: str) -> str:
    return mods.shape(middle(text))
