"""What a crafted item sells for, what a start costs and how many buyers there are, for tools/route_finder.py. Reads the databases only.

A price is the lower of two: what the model learned from saved listings says (tools/value_model.py), and what the second cheapest listing asks that is at least as
good on the same base, because a buyer takes that one. Times what the owner's own sales of that slot brought of it. On 49 own staff sales (2026-12-29) this was
typically 1.2 times off, where the model alone was 1.5. Not a command. Stdlib only.
"""
from __future__ import annotations

import hashlib
import math
import re
import statistics
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import craft_rules
import db
import item_value
import listings
import metrics
import mods
import price_match
import prices
import sold
import value_model
import wearers

USUAL = 0.75   # what a sale brings of the price here on a slot without own sales: the middle of the slots that have some, 2026-12-29
TRUST = 5      # own sales that count for as much as that
MARKS = {"D": "abyss", "C": "craft"}
DEFENCE = {"Armour": "ar", "Evasion": "ev", "Energy Shield": "es"}
PRICED_SINCE = "2026-12-29T07:24:21"   # when the way an item is priced last changed. Crafts found before it are never shown again: set it with every such change
MAIN = "dps", "es", "ar", "ev"   # what an item is strong in
ALIKE = 1.03   # as strong, allowing for rounding
ENOUGH = 12    # listings of a base from which their strength says something
LONELY = 0.6   # of the model's price for an item no listing is like: 7 such own sales brought 0.53 of it in the middle, 2026-12-29
GOLD = 2.0     # divines for a million gold (owner, 2026-12-29)
OURS = 0.5     # the most of a day's buyers one seller gets, a judgement
BOUGHT = {"magic": 14_000, "rare": 58_000, "normal": 10_000}   # gold to buy an item [crafting/gold-costs]; staves, the dearest slot read


def as_item(base: str, shown: dict) -> dict:
    """An item of the engine (finder.js show) as the price model reads it."""
    stats = {"quality": 20}
    if shown["dps"][1]:
        stats |= {"pdps": shown["dps"][0], "edps": shown["dps"][1] - shown["dps"][0]}
    stats |= {DEFENCE[k]: v for k, v in shown["def"]}
    own = [text.replace("\n", " / ") for text, *_ in shown["lines"]]
    marked = [("F:" if line[3] else "") + text for line, text in zip(shown["lines"], own)]
    return item_value.prepared(base, marked, price_match.features(own, stats), False)


def half(rows: list[dict], n: int, by: int) -> list[dict]:
    """One of two halves of the listings, the same at every run. by: another way to cut."""
    return [r for r in rows if int(hashlib.sha1(r["id"].encode()).hexdigest()[4 * by:4 * by + 4], 16) % 2 == n]


class Pricer:
    """rows: what the model learns from. market: the listings a buyer could take instead, all of `rows` unless given.
    parts: one model for each half of the rows, and the lower price counts. A plan is picked for its high prices, so a price only one half supports is mostly luck."""

    def __init__(self, base: str, rows: list[dict], parts: bool = False, market: list[dict] | None = None, model: value_model.Model | None = None):
        self.base = base
        self.models = [value_model.Model(half(rows, n, 2)) for n in (0, 1)] if parts else [model or value_model.Model(rows)]
        self.same = sorted((r for r in market or rows if r["base"] == base and not r["corrupted"]), key=lambda r: r["div"])

    def item(self, item: dict) -> tuple[float, float | None]:
        """(price, what the second cheapest listing as good asks, if there is one). Better than anything listed: no more than the second dearest ask among
        the listings it beats, and less than the model's price when it beats none, as nothing then shows that anybody pays so much."""
        price, cap = self._asked(min(m.estimate(item) for m in self.models), item["features"])
        return min(price, self._as_strong(item["features"])), cap

    def _as_strong(self, features: dict[str, float]) -> float:
        """The second dearest ask among the listings with no more damage or defence than this. Saved searches often asked for a least amount, so a weak
        item has nothing like it among the listings, and the model alone gives it nearly the price of the strong ones. Binds on 2 of 115 own sales."""
        main = max((k for k in MAIN if features.get(k)), key=features.get, default=None)
        if not main or len(self.same) < ENOUGH:
            return math.inf
        asks = sorted(o["div"] for o in self.same if o["features"].get(main, 0) <= ALIKE * features[main])
        return asks[max(len(asks) - 2, 0)] if asks else 0.0

    def _asked(self, estimate: float, features: dict[str, float]) -> tuple[float, float | None]:
        if better := self._second(self.same, lambda o: price_match.as_good(features, o)):
            return min(estimate, better), better
        worse = self._second(self.same[::-1], lambda o: price_match.as_good(o, features))
        return min(estimate, worse) if worse else LONELY * estimate, None

    @staticmethod
    def _second(rows: list[dict], fits) -> float | None:
        """The ask of the second listing that fits, or of the only one."""
        found = None
        for r in rows:
            if fits(r["features"]):
                if found is not None:
                    return r["div"]
                found = r["div"]
        return found

    def __call__(self, shown: dict) -> tuple[float, float | None]:
        return self.item(as_item(self.base, shown)) if shown["ready"] and shown["lines"] else (0.0, None)


_pricer: Pricer | None = None


def _start(*args) -> None:
    global _pricer
    metrics.worker()
    _pricer = Pricer(*args)


def _one(shown: dict) -> tuple[float, float | None]:
    return _pricer(shown)


class Pool:
    """A Pricer on several cores."""

    def __init__(self, base: str, rows: list[dict], parts: bool = False, market: list[dict] | None = None, cores: int = 4):
        self.pool = ProcessPoolExecutor(cores, initializer=_start, initargs=(base, rows, parts, market))

    def __call__(self, shown: list[dict]) -> list[tuple[float, float | None]]:
        return list(self.pool.map(_one, shown, chunksize=40))


def saved(pool: str) -> list[dict]:
    """Every saved listing of the slot."""
    slot = value_model.slot(pool)
    return [r for r in item_value.saved(None) if value_model.slot(r["pool"]) == slot]


def own_sales(pool: str) -> list[dict]:
    """The owner's sales of the slot at half a divine or more, as the price model reads them."""
    slot, kinds, book, out = value_model.slot(pool), listings.bases(), prices.Book(), []
    for r in sold.saved():
        if value_model.slot(kinds.get(r["base"], "")) == slot and (div := sold.in_divines(r["price"], prices.when(r["time"]), book) or 0) >= 0.5:
            stats = r.get("stats") or sold.worked_out(r["base"], r["mods"])
            features = price_match.features(listings.own_mods(r["mods"]), stats)
            out.append({**item_value.prepared(r["base"], r["mods"], features, r["corrupted"]), "div": div, "time": prices.when(r["time"]), "id": r["id"] or f"{r['name']} {r['time']}", "mods": " | ".join(r["mods"])})
    return out


def brings(rows: list[dict], sales: list[dict]) -> dict:
    """The share of our price that sales bring: {"share", "sales", "low", "high"}. Items that never sold aren't in it."""
    pricers, found = {}, []
    model = value_model.Model(rows) if sales else None
    for r in sales:
        if r["base"] not in pricers:
            pricers[r["base"]] = Pricer(r["base"], rows, model=model)
        found.append(r["div"] / pricers[r["base"]].item(r)[0])
    middle = statistics.median(found) if found else USUAL
    share = math.exp((len(found) * math.log(middle) + TRUST * math.log(USUAL)) / (len(found) + TRUST))
    low, _, high = statistics.quantiles(found, n=4) if len(found) > 3 else (USUAL / 1.6, 0, USUAL * 1.6)
    return {"share": min(share, 1.0), "sales": len(found), "low": low, "high": high}


def lines(row: dict) -> list[dict]:
    """A saved listing's own lines as the engine takes them."""
    out = []
    for mark, text, tier in map(listings.split_mod, row["mods"].split(" | ")):
        if mark not in listings.ADDED:
            out.append({"text": text.replace(" / ", "\n"), "side": "prefix" if tier.startswith("P") else "suffix", "made": MARKS.get(mark, "roll"), "locked": mark == "F"})
    return out


def rarity(own: list[dict]) -> str:
    """Listings don't say it: one line a side at most reads as magic."""
    return "magic" if len(own) <= 2 and len({x["side"] for x in own}) == len(own) else "rare"


def starts(look, rows: list[dict], base: str, bank: float, least: int = 3) -> list[dict]:
    """Every kind of start that at least three saved listings offer, at the second cheapest ask: {"rarity", "lines", "cost", "listed", "seen", "why"}.
    A white base comes first; nobody saves white listings, so its price is assumed from the cheapest magic ones."""
    mine = [r for r in rows if r["base"] == base and not r["corrupted"] and r["div"] <= bank]
    asked = [{"rarity": rarity(own), "lines": own} for own in map(lines, mine)]
    kinds = defaultdict(list)
    for r, item, shown in zip(mine, asked, look(asked)):
        kinds[shown["key"]].append((r["div"], r["time"], item))
    magic = sorted(r["div"] for r, i in zip(mine, asked) if i["rarity"] == "magic")
    white = magic[len(magic) // 10] if magic else min(0.05, bank)
    out = [{"rarity": "normal", "lines": [], "cost": white, "listed": 0, "seen": None, "why": "assumed: as dear as the cheapest magic ones" if magic else "assumed"}]
    for found in kinds.values():
        if len(found) >= least:
            found.sort(key=lambda x: x[0])
            cost, seen, item = found[1]
            out.append({**item, "cost": cost, "listed": len(found), "seen": f"{seen:%Y-%m-%dT%H:%MZ}", "why": f"second cheapest of {len(found)} saved listings like it"})
    for s in out:
        s["gold"] = BOUGHT[s["rarity"]]
        s["cost"] += s["gold"] / 1e6 * GOLD
    return out


def gold() -> dict[str, float]:
    """The exchange's gold fee of each material, in divines."""
    return {n: g / 1e6 * GOLD for n, g in craft_rules.tables().execute("select name, gold from craft_material where gold is not null")}


def own_pace(rows: list[dict], base: str) -> float:
    """The owner's sales of a base at 5 divines or more, a day, over the days from the first to the last. 0 below five sales or three days."""
    mine = [r["time"] for r in rows if r["base"] == base and r["div"] >= 5]
    days = (max(mine) - min(mine)).total_seconds() / 86400 if mine else 0
    return len(mine) / days if len(mine) >= 5 and days >= 3 else 0.0


def buyers(base: str) -> dict:
    """Buyers a day for finished ones of this base at 5 divines or more, from ladder wearers and counted sales on seven bases: an estimate. {"day", "slow", "wear", "seen"}"""
    seen, worn = wearers.load()
    found = [(d["m"][base], kind) for kind, d in worn.items() if kind.startswith("Rare ") and isinstance(d, dict) and base in d.get("m", {})]
    if not found:
        return {"day": 0.0, "slow": 0.0, "wear": 0, "seen": seen}
    wear, _ = max(found)
    rates = sorted(sold5 / wearers.worn(worn, kind, [b])[0] for b, kind, sold5 in craft_rules.tables().execute("select base, kind, from_5 from sale_count"))
    slow, middle = rates[1], statistics.median(rates)
    return {"day": wear * middle, "slow": wear * slow, "wear": wear, "seen": seen}


def middle(text: str) -> str:
    """A modifier's text with the middle of each range."""
    def half_way(m: re.Match) -> str:
        x = (float(m[1]) + float(m[2])) / 2
        return f"{x:.2f}".rstrip("0").rstrip(".") if "." in m[1] + m[2] else str(round(x))
    return re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", half_way, text)


def shape(text: str) -> str:
    return mods.shape(middle(text))
