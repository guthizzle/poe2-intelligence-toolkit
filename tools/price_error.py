#!/usr/bin/env python3
"""How far off our prices are, by kind of item and by modifier, measured on the owner's own listings and sales.

  python tools/price_error.py          works it out and writes sales/price-error.json in the private folder, which the Money tab reads
  python tools/price_error.py --check  also prices a fifth of the items at a time from the others: does the correction really help?
  python tools/price_error.py --top    also tests the top end again (4 minutes; once a week will do)
  python tools/price_error.py --planned [--since 2026-12-27]    what a craft would have been planned at for each rare that sold, with only the listings and sales from before it, beside what it
        brought (a minute and a half). Run it before and after a change to how crafts are priced
  python tools/price_error.py --rebuild    works out our prices for the days on which none was saved, from the listings of those days (3 minutes; once)

`tools/my_listings.py check` runs it after every read of the owner's listings. Real worth here means: the price at which it sells within a day.
What counts (the owner, 2026-12-28: what hasn't sold within a day is overpriced, outside certain situations):
  sold 2 to 24 hours after its price was set     that price is what it is worth, give or take 1.4 times
  sold within 2 hours                            worth that or more
  up for a day at a price or below, unsold       worth less than that price
  sold after more than a day                     worth less than that price, and about that
Our price is the one of that day (tools/price_told.py), saved by itself while the item was up: a sale says what it was worth then, not what one like it is worth now. Only
the share, what it went for against what we said that day, is carried over to today's prices.
What doesn't, each counted under "left_out": items without a price from that day, or from a day with too few listings saved to price anything; items unsold for under a day; items of 100 divines and more unsold for under three days, as few can
buy them; what we price under 1 divine, where a sale says more about the owner's patience; sales of which nobody knows how long they were
up; tablets, jewels, uniques, magic and plain items, which this model doesn't price. Magic ones are what a craft throws away: sold for next to nothing within minutes,
they had pulled every price down (2027-01-02).

Each item's worth against our price is taken to be a start for all, times a slope with the price, times its kind, times its modifiers, and
chance with room for a few that are far off. Few cases pull little: that is why a modifier needs 5 items to be named. "low" and "high" hold 8 in
10 of what the items with it are worth on average, as a share of our price. A single item can be further off: "one_low", "one_high".
It leans low, as many items were priced to sell fast. Asks saved from the market can't be used the same way: those still up are the ones that
didn't sell. Over a day old they ask about 1.18 times what fresh ones do, and tools/value_model.py takes that out. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import statistics
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone
from itertools import groupby
from pathlib import Path

import browsed
import item_value
import listings
import metrics
import money
import price_match
import price_told
import prices
import quick_sale
import records
import sales
import trade_rows
import value_model

DAY, FAST = 24, 2           # hours
DEAR, WAIT = 100, 72        # from this many divines on, an unsold item counts only after so many hours
LEARNED = 20                # items of earlier days before a price of an earlier day gets corrected
RARE = 3                    # lines from which an item is a rare one: a magic one has two at most
KINDS, KNOWN_FROM = 4, 3    # kinds sold before they say something of one that wasn't, and our price from which an item does
FEWEST = 5                  # items before a kind or a modifier gets a number
GIVE = 0.35                 # log: how far a price at which it sold may be from what it is worth
SPREAD = {"start": 1.0, "slope": 0.3, "kind": 0.5, "mod": 0.4}   # log: how far each is expected to stray
TAILS = 3.0                 # degrees of freedom of the chance part: low leaves room for items far off
ROUNDS, SETTLE, EVERY = 2500, 700, 4
BANDS = (1, 5, 20)          # divines, our price: the lower edges of the bands the page can show
TOP, TOP_DAYS = 300, 7      # divines; days a test of the top stands
GEAR = ("Rings", "Amulets", "Belts", "Body Armours", "Helmets", "Gloves", "Boots")
NAMES = {"dps": "Damage per second", "life": "+# to maximum Life", "res": "Resistances", "es": "Energy Shield", "ar": "Armour", "ev": "Evasion",
         "extra damage": "Gain #% of Damage as Extra Damage"}
SQRT2 = math.sqrt(2)


def file() -> Path:
    return sales.folder() / "price-error.json"


# --- what is known of each item --------------------------------------------------
def own_looks() -> dict[str, dict]:
    """{listing id: base, stats, mods, looks {time: [price, when that price was set]}} of every item the owner had for sale, from every search for them."""
    browsed.collect_own()
    return {r["id"]: r for rows in prices.saved("own-prices").values() for r in rows}


def steps(looks: dict[str, list[str]], sale: dict | None) -> list[dict]:
    """Each price it had: "price", "at" when that was set, "hours" it stood, "sold" at it. A sale ends the last one; else the last look does."""
    out: list[dict] = []
    for t, (price, set_) in sorted(looks.items()):
        if out and out[-1]["price"] == price:
            out[-1]["end"] = prices.when(t)
        else:
            if out:
                out[-1]["end"] = max(out[-1]["end"], prices.when(set_))
            out.append({"price": price, "at": prices.when(set_), "end": prices.when(t), "sold": False})
    if out and sale:
        out[-1] |= {"end": sale["at"], "sold": True}
    return [{**s, "hours": max((s["end"] - s["at"]).total_seconds() / 3600, 0.0)} for s in out]


def limit(stood: list[tuple[float, float]]) -> float | None:
    """The lowest price at or under which it stood unsold for a day (three for a dear one), from [(divines, hours)]."""
    need, total = WAIT if stood and min(d for d, _ in stood) >= DEAR else DAY, 0.0
    for div, hours in sorted(stood):
        total += hours
        if total >= need:
            return div
    return None


def verdict(own: list[dict], sale: dict | None, gap: float | None) -> dict:
    """What an item's history says: "sold" (divines) with "how" ("about", or "least" for a very fast one), "under" (divines), or "why" it
    doesn't count. own: its steps with "div". gap: for a sale never seen listed, the hours since the last look for listings."""
    if not own:
        return {"why": "sold, but nobody knows how long it was up"} if gap is None or gap > DAY else {"sold": sale["div"], "how": "about", "under": None}
    under, last = limit([(s["div"], s["hours"]) for s in own if not s["sold"]]), own[-1]
    if last["sold"]:
        if last["hours"] >= DAY:
            under = min(under or math.inf, sale["div"])
        return {"sold": sale["div"], "how": "least" if last["hours"] < FAST else "about", "under": under}
    if under is None:
        dear = min(s["div"] for s in own) >= DEAR and sum(s["hours"] for s in own) >= DAY
        return {"why": f"{DEAR} div or more, unsold for under {WAIT // 24} days: few can buy it" if dear else "unsold, but not up for a day yet"}
    return {"sold": None, "how": None, "under": under}


def readable(base: str) -> str | None:
    """The base in a name that can hold a magic item's affixes."""
    bases = listings.bases()
    return base if base in bases else max((b for b in bases if b in base), key=len, default=None)


def item_of(base: str, own: list[str], stats: dict[str, float]) -> dict | None:
    """The item as the model reads it. None for what it doesn't price."""
    name = readable(base)
    if not name or listings.bases()[name].startswith(("tablet", "jewels")) or not listings.own_mods(own) or item_value.is_unique(own):
        return None
    return {**item_value.prepared(name, own, price_match.features(listings.own_mods(own), stats), bool(stats.get("corrupted"))), "div": None}


def numbers(stats: str) -> dict[str, float]:
    return {k: float(v) for k, _, v in (z.partition("=") for z in stats.split()) if v}


def cases(book: prices.Book, seen_all: list[dict] | None = None, lines: bool = True) -> tuple[list[dict], Counter]:
    """(every item of the owner's that says something about our prices, why the others don't). Each has "at": when it sold, or was last seen unsold.
    seen_all: a list that gets every item we price, also those that say nothing yet. lines: also which lines of it are worth money ("mods"), which takes most of the time."""
    done, looks, out, why = {x["id"]: x for x in money.sales(book)}, own_looks(), [], Counter()
    reads = sorted({t for x in looks.values() for t in x["looks"]})
    info = {x["item_id"]: x["item"] for x in sales.every(visits=True)}
    for i in {**looks, **{k: 0 for k in done if k in info}}:
        sale, seen = done.get(i), looks.get(i)
        if seen:
            base, own, stats, rarity = seen["base"], seen["mods"].split(" | "), numbers(seen["stats"]), ""
        else:
            x = info[i]
            base, rarity = x["baseType"], (x.get("rarity") or "").lower()
            own = [mark + trade_rows.plain(m) for kind, mark in trade_rows.MOD_KINDS for m in x.get(kind + "Mods") or []]
            stats = numbers(x.get("stats") or "")
            if (name := readable(base)) and not {"pdps", "edps", "es", "ar", "ev"} & set(stats):
                stats |= sales.worked_out(name, own)
            stats["corrupted"] = float(bool(x.get("corrupted")))
        item = None if rarity in ("unique", "normal") else item_of(base, own, stats)
        if not item or item["lines"] < RARE:
            why["tablets, jewels, uniques, magic and plain items: we don't price those this way"] += 1
            continue
        own_steps = [s | {"div": sale["div"] if s["sold"] else sales.in_divines(s["price"], s["at"], book)} for s in steps(seen["looks"], sale)] if seen else []
        before = max((t for t in reads if sale and prices.when(t) < sale["at"]), default=None)
        at = sale["at"] if sale else max(map(prices.when, seen["looks"]))
        if seen_all is not None:
            seen_all.append({"id": i, "base": item["base"], "mods": own, "item": item, "at": at})
        said = verdict([s for s in own_steps if s["div"]], sale, (sale["at"] - prices.when(before)).total_seconds() / 3600 if before else None)
        if "why" in said:
            why[said["why"]] += 1
        else:
            out.append({**said, "id": i, "at": at, "item": item, "own": own, "stats": stats, "kind": sales.kind(item["base"]), "mods": quick_sale.wanted(item, item_value.line_worth()) if lines else []})
    return out, why


# --- the fit ---------------------------------------------------------------------
def below(x: float) -> float:
    """Log of the chance that a standard normal is below x."""
    return math.log(max(0.5 * math.erfc(-x / SQRT2), 1e-300))


def evidence(c: dict, worth: float) -> float:
    """Log of how well a worth (log divines) fits what happened to the item."""
    out = 0.0
    if c["how"] == "about":
        out -= ((math.log(c["sold"]) - worth) / GIVE) ** 2 / 2
    elif c["how"] == "least":
        out += below((worth - math.log(c["sold"])) / GIVE)
    if c["under"]:
        out += below((math.log(c["under"]) - worth) / GIVE)
    return out


def fit(rows: list[dict], rounds: int = ROUNDS, settle: int = SETTLE, seed: int = 1) -> list[dict]:
    """Draws of what our prices have to be multiplied by: {"start", "slope", "off", "kind": {}, "mod": {(kind, line): }}, in logs. Gibbs sampling.
    rows: cases() with "said", our price."""
    chance = random.Random(seed)
    groups: dict[str, dict] = {"kind": defaultdict(list), "mod": defaultdict(list)}
    for n, c in enumerate(rows):
        groups["kind"][c["kind"]].append(n)
        for m in c["mods"]:
            groups["mod"][c["kind"], m].append(n)
    groups["mod"] = {k: v for k, v in groups["mod"].items() if len(v) >= 3}
    everyone, said = list(range(len(rows))), [math.log(c["said"]) for c in rows]
    size = [x - quick_sale.CENTRE for x in said]
    worth = [math.log(c["sold"] or c["under"] * 0.6) for c in rows]
    middle, loose, spread, keep = list(said), [1.0] * len(rows), 0.8, []
    now = {"start": 0.0, "slope": 0.0, "kind": dict.fromkeys(groups["kind"], 0.0), "mod": dict.fromkeys(groups["mod"], 0.0)}

    def drawn(old: float, ids: list[int], stray: float, by: list[float] | None = None) -> float:
        """A new value for one part, given all others; moves the middles along."""
        weight, pull = 1 / stray ** 2, 0.0
        for n in ids:
            x = by[n] if by else 1.0
            weight += x * x * loose[n] / spread ** 2
            pull += x * (worth[n] - middle[n] + x * old) * loose[n] / spread ** 2
        new = chance.gauss(pull / weight, weight ** -0.5)
        for n in ids:
            middle[n] += (new - old) * (by[n] if by else 1.0)
        return new

    for turn in range(rounds):
        for n, c in enumerate(rows):
            sure = loose[n] / spread ** 2
            if c["how"] == "about" and not c["under"]:
                both = 1 / GIVE ** 2 + sure
                worth[n] = chance.gauss((math.log(c["sold"]) / GIVE ** 2 + middle[n] * sure) / both, both ** -0.5)
                continue
            for _ in range(2):
                new = worth[n] + chance.gauss(0, 0.6)
                gain = evidence(c, new) - evidence(c, worth[n]) - ((new - middle[n]) ** 2 - (worth[n] - middle[n]) ** 2) * sure / 2
                if math.log(1 - chance.random()) < gain:
                    worth[n] = new
        now["start"] = drawn(now["start"], everyone, SPREAD["start"])
        now["slope"] = drawn(now["slope"], everyone, SPREAD["slope"], size)
        for part in ("kind", "mod"):
            for k, ids in groups[part].items():
                now[part][k] = drawn(now[part][k], ids, SPREAD[part])
        miss = [(a - b) ** 2 for a, b in zip(worth, middle)]
        spread = math.sqrt((sum(x * y for x, y in zip(miss, loose)) / 2 + 1) / chance.gammavariate(len(rows) / 2 + 2, 1))
        loose = [chance.gammavariate((TAILS + 1) / 2, 2 / (TAILS + x / spread ** 2)) for x in miss]
        if turn >= settle and (turn - settle) % EVERY == 0:
            keep.append({"start": now["start"], "slope": now["slope"], "off": spread, "kind": dict(now["kind"]), "mod": dict(now["mod"])})
    return keep


def factor(draw: dict, c: dict) -> float:
    """Log of what our price for this item has to be multiplied by, in one draw. Under 1 divine nothing was measured, so it is taken as 1."""
    return (draw["start"] + draw["slope"] * (max(math.log(c["said"]), 0.0) - quick_sale.CENTRE) + draw["kind"].get(c["kind"], 0.0)
            + sum(draw["mod"].get((c["kind"], m), 0.0) for m in c["mods"]))


def middle_80(values: list[float]) -> tuple[float, float]:
    values = sorted(values)
    return values[int(0.1 * (len(values) - 1))], values[round(0.9 * (len(values) - 1))]


def said(values: list[float]) -> dict:
    """{"low", "high", "way"} of the page, from logs."""
    low, high = map(math.exp, middle_80(values))
    return {"low": round(low, 2), "high": round(high, 2), "way": "high" if high < 1 else "low" if low > 1 else "even"}


def average(draws: list[dict], rows: list[dict]) -> list[float]:
    return [statistics.fmean(factor(d, c) for c in rows) for d in draws]


def one(draws: list[dict], rows: list[dict], seed: int = 2) -> tuple[float, float]:
    """The range that holds 8 in 10 single items, as a share of our price."""
    chance = random.Random(seed)
    t = lambda: chance.gauss(0, 1) / math.sqrt(chance.gammavariate(TAILS / 2, 2 / TAILS))  # noqa: E731
    low, high = middle_80([factor(d, c) + d["off"] * t() for d in draws for c in rows[:: max(1, len(rows) // 20)]])
    return round(math.exp(low), 2), round(math.exp(high), 2)


def shown(item: dict, line: str) -> str:
    """A line's name without its roll and in the game's words."""
    if line in NAMES:
        return NAMES[line]
    return re.sub(r"\d+(?:\.\d+)?", "#", item["words"][line]) if line in item["words"] else line


def by_kind(draws: list[dict], rows: list[dict]) -> list[dict]:
    out, kinds = [], defaultdict(list)
    for c in rows:
        kinds[c["kind"]].append(c)
    for kind, own in sorted(kinds.items(), key=lambda x: -len(x[1])):
        mods_, names = defaultdict(list), {}
        for c in own:
            for m in c["mods"]:
                mods_[m].append(c)
                names.setdefault(m, shown(c["item"], m))
        enough = [(m, of) for m, of in mods_.items() if len(of) >= FEWEST]
        listed = [{"name": names[m], "n": len(of), **said(average(draws, of))} for m, of in sorted(enough, key=lambda x: -len(x[1]))]
        out.append({"name": kind, "n": len(own), **(said(average(draws, own)) if len(own) >= FEWEST else {}), "mods": listed, "thin": len(mods_) - len(enough)})
    return out


def bands(draws: list[dict], rows: list[dict]) -> list[dict]:
    """The same by the size of our price: cheap items are further off."""
    out = []
    for low, high in zip(BANDS, (*BANDS[1:], math.inf)):
        own = [c for c in rows if low <= c["said"] < high]
        out.append({"from": low, **({"to": high} if high < math.inf else {}), "n": len(own), **(said(average(draws, own)) if len(own) >= FEWEST else {})})
    return out


def helps(rows: list[dict], parts: int = 5) -> dict:
    """How far off our price is from what items sold for, before and after the correction, each fifth corrected by the other four."""
    order, off = list(range(len(rows))), {"before": [], "after": []}
    random.Random(3).shuffle(order)
    for p in range(parts):
        test = set(order[p::parts])
        draws = fit([c for n, c in enumerate(rows) if n not in test], 900, 300)
        for n in test:
            c = rows[n]
            if c["how"] == "about":
                off["before"].append(abs(math.log(c["said"] / c["sold"])))
                off["after"].append(abs(math.log(c["said"] / c["sold"]) + statistics.fmean(factor(d, c) for d in draws)))
    return {"n": len(off["before"]), **{k: [round(math.exp(q), 2) for q in (statistics.median(v), middle_80(v)[1])] for k, v in off.items() if v}}


# --- the top end -----------------------------------------------------------------
def top_test(model: value_model.Model) -> list[dict]:
    """For each kind of armour and jewellery, and for weapons together: what the dearest listings ask against our price with all of those hidden."""
    of = [sales.kind(i["base"]) if sales.kind(i["base"]) in GEAR else "Weapons" if i["share"] is not None else "" for i in model.items]
    out = []
    for kind in (*GEAR, "Weapons"):
        dear = [n for n, i in enumerate(model.items) if of[n] == kind and i["div"] >= TOP]
        row = {"kind": kind, "from": TOP, "n": len(dear)}
        if len(dear) < FEWEST:
            say = f"We have {len(dear) or 'no'} listing{'' if len(dear) == 1 else 's'} that dear, too few to test. Go by our range."
        else:
            blind = model.without(set(dear))
            shares = [math.log(model.items[n]["div"] / blind.estimate(model.items[n])) for n in dear]
            middle, (low, high) = math.exp(statistics.median(shares)), middle_80(shares)
            row |= {"low": round(math.exp(low), 1), "high": round(math.exp(high), 1), "middle": round(middle, 1)}
            say = f"With ones like it not saved yet, half of them asked over {middle:.1f} times our price. Go by the range until one like it is saved."
        out.append({**row, "say": say})
    return out


# --- what is up now --------------------------------------------------------------
def whole(div: float, book: prices.Book, under: float = math.inf) -> str | None:
    """A price the game takes: a whole number of one currency, under the present ask."""
    for name, key, least in (("divine", None, 3), ("chaos", "currency/Chaos Orb", 1), ("exalted", "currency/Exalted Orb", 1)):
        try:
            rate = book.price(key) if key else 1.0
        except KeyError:
            continue
        n = round(div / rate)
        if n * rate >= under:
            n = math.ceil(under / rate - 1e-9) - 1
        if n >= least:
            return f"{n:,} {name}".replace(",", "")
    return None


def likely(draws: list[dict], c: dict, ask: float, seed: int = 4) -> float:
    """What it should sell for within a day, given that it didn't at this ask: the middle of the draws below it."""
    chance = random.Random(seed)
    t = lambda: chance.gauss(0, 1) / math.sqrt(chance.gammavariate(TAILS / 2, 2 / TAILS))  # noqa: E731
    all_ = [math.log(c["said"]) + factor(d, c) + d["off"] * t() for d in draws for _ in range(4)]
    return math.exp(statistics.median([x for x in all_ if x < math.log(ask)] or [math.log(ask * 0.6)]))


def past(top: dict | None) -> bool:
    """Whether a price rests on the rule for defence past what the base can roll: such items say nothing about the others."""
    return bool(top) and top["times"] > 1.1


def unsold(draws: list[dict], others: list[dict], model: value_model.Model, book: prices.Book) -> tuple[list[dict], Counter]:
    """(the owner's items up for a day at their present price, dearest gap first; why others aren't in it)."""
    out, why = [], Counter()
    for i in sales.for_sale():
        read, first, since = prices.when(i["read_at"]), prices.when(i["first"]), prices.when(i["prices"][-1]["at"])
        ask = sales.in_divines(f"{i['price']['amount']:g} {i['price']['unit']}", read, book)
        up, whole_time = ((read - t).total_seconds() / 3600 for t in (since, first))
        if ask is None:
            why["no exchange price for the currency it asks"] += 1
        elif up < DAY:
            why["price cut within the last day" if whole_time >= DAY else "not up for a day yet"] += 1
        elif ask >= DEAR and up < WAIT:
            why[f"{DEAR} div or more, and up for under {WAIT // 24} days: few can buy it"] += 1
        else:
            item = item_of(i["base"], i["mods"], numbers(i.get("stats") or ""))
            got = item and item_value.quick(item, others, model)
            worth = likely(draws, {"said": got[0], "kind": sales.kind(item["base"]), "mods": quick_sale.wanted(item, item_value.line_worth())}, ask) if got and not past(got[1]) and draws else None
            out.append({"id": i["id"], "name": i.get("name") or i["base"], "kind": sales.kind(i["base"]), "ask": round(ask, 2), "hours": round(up),
                        "likely": worth and whole(worth, book, ask), "gap": ask - worth if worth else 0})
    out.sort(key=lambda x: (-x["gap"], -x["ask"]))
    return [{k: v for k, v in x.items() if k != "gap"} for x in out], why


# --- what is kept for tools/quick_sale.py -------------------------------------------------------
def kept_fit(draws: list[dict], rows: list[dict]) -> dict:
    """The middle of the draws, for quick_sale.sells()."""
    mean = lambda get: round(statistics.fmean(map(get, draws)), 4)  # noqa: E731
    by: dict[str, dict] = defaultdict(dict)
    for kind, m in draws[0]["mod"]:
        by[kind][m] = mean(lambda d: d["mod"][kind, m])  # noqa: B023
    # A quarter of all draws of Student's t with 3 degrees of freedom lies beyond 0.765
    return {"n": len(rows), "most": round(max(c["said"] for c in rows)), "start": mean(lambda d: d["start"]), "slope": mean(lambda d: d["slope"]), "half": round(0.765 * statistics.fmean(d["off"] for d in draws), 4),
            "seen": [round(q, 4) for q in middle_80([math.log(c["sold"] / c["said"]) for c in rows if c["sold"]])],   # what 8 in 10 sales really went at
            "kinds": {k: mean(lambda d: d["kind"][k]) for k in draws[0]["kind"]}, "mods": by, "counts": dict(Counter(c["kind"] for c in rows if c["sold"] and c["said"] >= KNOWN_FROM)), **other_kinds(rows)}  # noqa: B023


def other_kinds(rows: list[dict]) -> dict:
    """What a kind that was hardly ever sold is taken to bring: {"others", "others_off"}, in logs, the middle of what each kind brought of our price and how far apart the kinds are. One sale is pulled half way to even."""
    kinds = defaultdict(list)
    for c in rows:
        if c["said"] >= KNOWN_FROM:
            kinds[c["kind"]].append(math.log((c["sold"] or c["under"]) / c["said"]))
    each = [statistics.median(v) * len(v) / (len(v) + 1) for v in kinds.values()]
    if len(each) < KINDS:
        return {}
    middle = statistics.median(each)
    return {"others": round(min(middle, 0.0), 4), "others_off": round(statistics.median(abs(x - middle) for x in each), 4)}


def told(rows: list[dict], known: list[dict], why: Counter) -> list[dict]:
    """The cases that have a price of ours from their own day, with it as "said", and "past" when it was a guess beyond the saved listings. Why the others don't goes to `why`."""
    have, out = price_told.by_item(known), []
    for c in rows:
        r = price_told.near(have.get(c["id"], []), c["at"])
        if not r:
            why["no price of ours from that day"] += 1
        elif r["behind"] < price_told.ENOUGH:
            why[f"from before {price_told.ENOUGH:,} listings were saved, when we couldn't price much yet"] += 1
        else:
            out.append({**c, "said": r["estimate"], "sells": r["sells"], "past": bool(r["rough"])})
    return out


def _of_day(job: tuple) -> list[dict]:
    """The prices of one day's items, from the listings saved before that day. A process of its own works out each day."""
    day, items, found = job
    others = item_value.saved(None, price_told.as_it_was(day, found))
    if len(others) < price_told.ENOUGH:
        return []
    model, out = value_model.Model(others, item_value.line_worth()), []
    for i in items:
        if got := item_value.quick(i["item"], others, model):
            out.append(price_told.row(i, i["at"], got[0], past(got[1]), len(others), price_told.LATER))
    return out


def corrected(new: list[dict], known: list[dict], rows: list[dict]) -> list[dict]:
    """The prices of earlier days with what each would have sold for within a day, corrected only with what had sold or stood unsold before that day. rows: cases()."""
    items, seen, out = {c["id"]: c["item"] for c in rows}, [c for c in told(rows, known + new, Counter()) if c["said"] >= 1 and not c["past"]], []
    for day, of in groupby(sorted(new, key=lambda r: r["time"]), key=lambda r: r["time"][:10]):
        before = [c for c in seen if f"{c['at']:%Y-%m-%d}" < day]
        kept = kept_fit(fit(before), before) if len(before) >= LEARNED else None
        for r in of:
            share = quick_sale.sells(items[r["item"]], r["estimate"], item_value.line_worth(), kept) if kept and r["item"] in items else None
            out.append({**r, "sells": round(r["estimate"] * share["middle_share"], 4) if share else None})
    return out


def rebuild() -> int:
    """Saves our price of its own day for every item that has none, worked out from the listings saved before that day. Which lines are worth money is taken as known today."""
    items: list[dict] = []
    rows, _ = cases(prices.Book(), items)
    known = price_told.rows()
    have, days = price_told.by_item(known), defaultdict(list)
    for i in items:
        if not price_told.near(have.get(i["id"], []), i["at"]):
            days[i["at"].replace(hour=0, minute=0, second=0, microsecond=0)].append(i)
    item_value.line_worth()   # learned once, before the processes start
    found = listings.history()
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1), initializer=metrics.worker) as pool:
        new = [r | {"moment": prices.when(r["time"])} for of in pool.map(_of_day, [(d, own, found) for d, own in sorted(days.items(), reverse=True)]) for r in of]
    return price_told.save([{k: v for k, v in r.items() if k != "moment"} for r in corrected(new, known, rows)])


def write(check: bool = False, top: bool = False) -> dict:
    now, book, before = datetime.now(timezone.utc), prices.Book(), quick_sale.saved() or {}
    others, model = item_value.learned()
    if not model:
        raise SystemExit(f"{len(others)} saved listings are too few to price anything (tools/listings.py)")
    seen_all: list[dict] = []
    rows, why = cases(book, seen_all)

    def price(item: dict) -> tuple[float, bool, float | None] | None:
        got = item_value.quick(item, others, model)
        share = got and quick_sale.sells(item, got[0], item_value.line_worth())
        return got and (got[0], past(got[1]), got[0] * share["middle_share"] if share else None)
    price_told.freeze(seen_all, price, len(others), now)
    rows = told(rows, price_told.rows(), why)
    counted = [c for c in rows if c["said"] >= 1 and not c["past"]]
    why["we price it under 1 div"] = len(rows) - len(counted)
    draws = fit(counted) if len(counted) >= FEWEST else []
    whole_ = {"n": len(counted), "sold": sum(bool(c["sold"]) for c in counted), "unsold": sum(bool(c["under"]) for c in counted),
              "unsold_below": sum(bool(c["under"]) and c["under"] < c["said"] for c in counted)}
    if draws:
        low, high = one(draws, counted)
        whole_ |= said(average(draws, counted)) | {"one_low": low, "one_high": high, "bands": bands(draws, counted)}
    tested = before.get("top_at")
    tests = before.get("top", [])
    if top:
        tests, tested = top_test(model), money.stamp(now)
    up, up_why = unsold(draws, others, model, book)
    listed = lambda c: [{"why": k, "n": n} for k, n in c.most_common() if n]  # noqa: E731
    out = {"made_at": money.stamp(now), "overall": whole_, "kinds": by_kind(draws, counted) if draws else [], "top": tests, "top_at": tested, "left_out": listed(why),
           "unsold": up, "unsold_left_out": listed(up_why), "check": helps(counted) if check and draws else before.get("check")}
    learned = kept_fit(draws, counted) if draws else {"n": len(counted), "most": None}
    records.save("price-errors", {"at": f"{now:%Y-%m-%dT%H:%M:%SZ}", **learned, **{k: out[k] for k in ("top", "top_at", "check")}})
    file().parent.mkdir(parents=True, exist_ok=True)
    file().write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    return {**out, "top_old": not tested or now - prices.when(tested) > timedelta(days=TOP_DAYS)}


# --- what crafts are planned at ---------------------------------------------------
LEARNERS = 15   # items that sold or stood unsold earlier, before a planned price is held against a sale


_history: list[dict] = []


def _with_history(found: list[dict]) -> None:
    metrics.worker()
    _history[:] = found


def _planned(job: tuple) -> list[dict]:
    """What the finder's Pricer says of the items that sold in one half day, from the listings and sales before it."""
    import craft_market
    at, kept, of = job
    then, out = price_told.as_it_was(at, _history), []
    every = item_value.saved(None, then, without=("tablet",))
    if len(every) < price_told.ENOUGH:
        return []
    shown = {str(i["id"]): i for i in then}
    for slot in {value_model.slot(c["item"]["pool"]) for c in of}:
        mine = [craft_market.with_runes(c["item"] | {"mods": " | ".join(c["own"])}, c["stats"]) | {k: c[k] for k in ("id", "at", "kind", "hours")} | {"div": c["sold"]} for c in of if value_model.slot(c["item"]["pool"]) == slot]
        its = {tuple(sorted(i["words"].values())) for i in mine}   # an item's own listing says nothing of it
        rows = [craft_market.with_runes(r, listings.stats_of(shown[str(r["id"])])) for r in every if value_model.slot(r["pool"]) == slot and tuple(sorted(r["words"].values())) not in its]
        if len(rows) < craft_market.KNOWN:
            continue
        model, pricers = value_model.Model(rows), {}
        for i in mine:
            p = pricers.setdefault(i["base"], craft_market.Pricer(i["base"], rows, model=model, sold=kept))
            p.asks = {}   # searches for one line were made later
            price, cap = p.item(i)
            out.append({k: i[k] for k in ("id", "base", "div", "at", "kind", "hours")} | {"said": price, "typical": p.typical(i), "cap": cap})
    return out


def planned(since: str = "") -> list[dict]:
    """Every rare that sold, with what a craft ending in it would have been planned at the half day before: {"said", "div": what it brought, "typical": what like ones asked, "hours": how long it was up}."""
    rows, _ = cases(prices.Book())
    past_, sold = told(rows, price_told.rows(), Counter()), {c["id"]: c for c in rows if c["sold"]}
    hours = {i: round(own[-1]["hours"]) for i, x in own_looks().items() if i in sold and (own := steps(x["looks"], sold[i]))}
    days, work = defaultdict(list), []
    for c in sold.values():
        if f"{c['at']:%Y-%m-%d}" >= since:
            days[c["at"].replace(hour=c["at"].hour // 12 * 12, minute=0, second=0, microsecond=0)].append(c | {"hours": hours.get(c["id"])})
    for at, of in sorted(days.items()):
        before = [c for c in past_ if c["at"] < at and c["said"] >= 1 and not c["past"]]
        if len(before) >= LEARNERS:
            work.append((at, kept_fit(fit(before), before), of))
    pool = ProcessPoolExecutor(min(4, os.cpu_count() or 1), initializer=_with_history, initargs=(listings.history(),))   # which measures each worker too
    with pool:
        return [x for got in pool.map(_planned, work[::-1]) for x in got]


def off(rows: list[dict]) -> str:
    miss = [math.log(r["div"] / r["said"]) for r in rows]
    size = sorted(map(abs, miss))
    return (f"{len(rows)} sales: brought {math.exp(statistics.median(miss)):.2f} of the planned price in the middle, {sum(r['div'] for r in rows) / sum(r['said'] for r in rows):.2f} of all of it. Typically {math.exp(statistics.median(size)):.2f} times off, "
            f"8 in 10 within {math.exp(size[int(0.8 * (len(size) - 1))]):.2f}. Planned at over 1.5 times what it brought: {sum(m < -math.log(1.5) for m in miss) / len(miss):.0%}, at over 2 times: {sum(m < -math.log(2) for m in miss) / len(miss):.0%}")


def show_planned(rows: list[dict], least: float = 8.0) -> None:
    for r in sorted(rows, key=lambda r: (r["kind"], r["at"])):
        if max(r["said"], r["div"]) >= least:
            print(f"  {r['at']:%d %b %H:%M}  {r['kind']}, {r['base']}: planned {r['said']:.1f}, brought {r['div']:.1f}" + (f" after {r['hours']} hours" if r["hours"] is not None else "") + f"; like ones asked {r['typical']:.0f}")
    dear = [r for r in rows if r["typical"] >= least]
    for name, of in [(f"where like ones asked {least:g} div or more", dear), *((k, [r for r in dear if r["kind"] == k]) for k in sorted({r["kind"] for r in dear}))]:
        if len(of) >= 3:
            print(f"{name}: {off(of)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="test the correction on items it hasn't seen")
    ap.add_argument("--top", action="store_true", help="test the top end again")
    ap.add_argument("--rebuild", action="store_true", help="first work out our prices for days on which none was saved")
    ap.add_argument("--planned", action="store_true", help="what crafts would have been planned at for each rare that sold, beside what it brought")
    ap.add_argument("--since", default="", help="with --planned: only sales from this day on")
    a = ap.parse_args()
    if a.planned:
        show_planned(planned(a.since))
        return 0
    if a.rebuild:
        print(f"{rebuild()} prices of earlier days worked out and saved")
    out = write(a.check, a.top)
    o = out["overall"]
    print(f"{o['n']} items: {o['sold']} sold, {o['unsold']} stood unsold for a day, {o['unsold_below']} of those for less than we said" + (f". On average worth {o['low']} to {o['high']} times our price, a single item "
          f"{o['one_low']} to {o['one_high']} times" if "low" in o else ". Too few for a number"))
    for b in o.get("bands", []):
        print(f"  we say {b['from']}" + (f" to {b['to']}" if "to" in b else " or more") + f" div, {b['n']}: " + (f"{b['low']} to {b['high']} times" if "low" in b else "not enough data"))
    for k in out["kinds"]:
        print(f"  {k['name']}, {k['n']}: " + (f"{k['low']} to {k['high']} times" if "low" in k else "not enough data"))
        for m in k["mods"]:
            print(f"    {m['name']}, {m['n']}: {m['low']} to {m['high']} times")
    for t in out["top"]:
        print(f"  {t['kind']} from {t['from']} div, {t['n']}: " + (f"asks were {t['low']} to {t['high']} times our price. " if "low" in t else "") + t["say"])
    if out["top_old"]:
        print("  the test of the top end is over a week old, or was never made: --top")
    for x in (*out["left_out"], *out["unsold_left_out"]):
        print(f"  left out: {x['n']}, {x['why']}")
    print(f"{len(out['unsold'])} items up for more than a day")
    if c := out["check"]:
        print(f"On {c['n']} sales it hadn't seen: typically {c['before'][0]} times off, 8 in 10 within {c['before'][1]}; corrected {c['after'][0]} and {c['after'][1]}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
