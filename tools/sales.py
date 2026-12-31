"""The owner's sales as rows: read once from every place that saw them, with their account, their worth in divines and the damage the sales page leaves out.

What they say about our prices is tools/sold.py, price_error.py and money.py. No command of its own. Stdlib only.
"""
from __future__ import annotations

import re
import statistics
from datetime import timedelta
from functools import lru_cache
from pathlib import Path

import accounts
import db
import listings
import price_match
import prices
import trade_rows

ROOT = Path(__file__).resolve().parent.parent
ENOUGH = 10   # sales of one kind before they speak for that kind alone
CALLED = {"Staff": "Caster staves", "Warstaff": "Quarterstaves", "TowerAugmentation": "Tablets"}  # the game's own names say "Staves" and "Tablet"


def folder() -> Path:
    return prices.PRICES.parent / "sales"   # beside the prices, in the private folder


def every(visits: bool = False) -> list[dict]:
    """Every sale the owner's browsing saved, of any kind of item, as the sales page gives it, with its "account" (tools/accounts.py).
    visits: also those that booked visits read."""
    return accounts.sales(visits)


def from_history(reply: dict) -> list[dict]:
    """The rares of a sales page."""
    out = []
    for x in reply["result"]:
        item = x["item"]
        if x.get("league", prices.LEAGUE) != prices.LEAGUE or item.get("rarity", "").lower() != "rare" or item.get("baseType") not in listings.bases():
            continue
        shown = {k: float(v) for k, _, v in (s.partition("=") for s in item.get("stats", "").split()) if k in ("quality", "pdps", "edps", "es", "ar", "ev")}
        out.append({**({"stats": shown} if len(shown) > ("quality" in shown) else {}), "id": x["item_id"], "time": x["time"][:16] + "Z", "name": item.get("name", ""), "base": item["baseType"],
                    "mods": [mark + trade_rows.plain(m) for kind, mark in trade_rows.MOD_KINDS for m in item.get(f"{kind}Mods") or []],
                    "corrupted": bool(item.get("corrupted")), "account": accounts.of(x), "price": f"{x['price']['amount']:g} {x['price']['currency']}"})
    return out


def seen() -> list[dict]:
    """The rares that sold, as visits and that day's notes had them (`add`)."""
    return [r for _, rows in sorted(prices.saved("sales-seen").items()) for r in rows]


def saved() -> list[dict]:
    """Every sale of a rare once, oldest first: the same item at the same minute is one sale, whether a visit or the owner's browsing
    (tools/browsed.py) read it. One can also come from a copy of the item: the page's row is kept."""
    out: dict = {}
    rows = seen()
    rows += from_history({"result": every()})
    for r in sorted(rows, key=lambda r: bool(r["id"])):
        same = next((k for k, o in out.items() if not o["id"] and (o["name"], o["base"], o["price"]) == (r["name"], r["base"], r["price"])
                     and abs(prices.when(o["time"]) - prices.when(r["time"])) <= timedelta(hours=1)), None)
        key = r["id"] or r["name"], r["time"]
        old = out.pop(same or key, {})
        out[key] = {**r, "account": accounts.of(r), "asked": r.get("asked") or old.get("asked", "")}
    return sorted(out.values(), key=lambda r: r["time"])


def in_divines(price: str, at, book: prices.Book) -> float | None:
    amount, _, currency = price.partition(" ")
    if currency == "divine":
        return float(amount)
    rate = book.rate_at(listings.CURRENCY[currency], at) if currency in listings.CURRENCY else None
    return float(amount) * rate if rate else None


def for_sale() -> list[dict]:
    """What the owner has for sale by the last read of their listings (tools/my_listings.py check), each with its "read_at"."""
    return [r for rows in prices.saved("for-sale").values() for r in rows]


def twin(sale: dict, listing: dict) -> bool:
    """The listing is the sold item itself, seen while it was up under an id the sale didn't keep."""
    own = lambda mods_: sorted(text for text in listings.own_mods(mods_))  # noqa: E731
    return sale["base"] == listing["base"] and own(sale["mods"]) == own(listing["mods"].split(" | "))


@lru_cache
def base_properties() -> dict[str, dict]:
    return {b["name"]: b["properties"] or {} for b in db.rows(ROOT / "data/item-bases/bases.jsonl")}


def worked_out(base: str, mods: list[str]) -> dict[str, float]:
    """Damage per second and defences at 20% quality from the base and the modifiers: the sales page doesn't show them."""
    p, lines = base_properties().get(base, {}), [ln.lower() for m in mods for ln in listings.split_mod(m)[1].split(" / ")]
    more = 1 + price_match.BASE_QUALITY / 100

    def total(pattern: str) -> float:
        found = [re.search(pattern, ln) for ln in lines]
        return sum(statistics.mean(float(x) for x in f.groups()) for f in found if f)

    out = {"quality": float(price_match.BASE_QUALITY)}
    if p.get("physical_damage_max"):
        speed = 1000 / p["attack_time"] * (1 + total(r"^([\d.]+)% increased attack speed$") / 100)
        own = price_match.base_hit(p)
        flat = own["physical"] + total(r"^adds ([\d.]+) to ([\d.]+) physical damage$")
        out["pdps"] = flat * more * (1 + total(r"^([\d.]+)% increased physical damage$") / 100) * speed
        out["edps"] = (own["elemental"] + total(r"^adds ([\d.]+) to ([\d.]+) (?:fire|cold|lightning) damage$")) * speed
    for key, name, field in (("es", "energy shield", "energy_shield"), ("ar", "armour", "armour"), ("ev", "evasion", "evasion")):
        if p.get(field):
            words = rf"(?=[a-z, ]*{name})(?:armour|evasion|energy shield)(?: rating)?(?:(?:,| and|, and) (?:evasion|energy shield)(?: rating)?)*$"
            out[key] = (p[field]["max"] + total(rf"^\+([\d.]+) to (?:maximum )?{name}(?: rating)?$")) * more * (1 + total(rf"^([\d.]+)% increased {words}") / 100)
    return {k: v for k, v in out.items() if v}


def rated() -> list[dict]:
    """Each sale with "div" at that day's rates, its "pool" and what buyers compare of it ("features")."""
    book, out = prices.Book(), []
    for r in saved():
        stats = r.get("stats") or worked_out(r["base"], r["mods"])
        out.append({**r, "div": in_divines(r["price"], prices.when(r["time"]), book), "pool": listings.bases()[r["base"]], "features": price_match.features(listings.own_mods(r["mods"]), stats)})
    return out


@lru_cache
def classes() -> dict[str, str]:
    return {b["name"]: CALLED.get(b["item_class"], b["class_name"]) for b in db.rows(ROOT / "data/item-bases/bases.jsonl")}


def kind(base: str) -> str:
    """The class of an item, also when the name holds a magic item's affixes."""
    names = classes()
    return names.get(base) or names.get(max((n for n in names if n in base), key=len, default=""), "Other")
