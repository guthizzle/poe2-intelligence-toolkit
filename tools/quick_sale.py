"""What an item sells for within a day, as a share of what tools/item_value.py says for it. tools/price_error.py learns that from the owner's sales and from what stood
unsold, and saves it as rows of the kind "price-errors". No command of its own. Stdlib only.
"""
from __future__ import annotations

import math

import price_match
import prices
import sales

CENTRE = 1.5                # log of the price at which the slope does nothing
FEW, SURE = 2, 5            # own sales of a kind before it speaks for itself, and before that is more than rough. At five, sales that came between were planned at half of what they brought: what is learned of a kind is pulled to
# the others already (half of own sales, kept out of it: typically 1.43 times off, where five gave 1.55, 2027-01-02). What stood unsold only says "less": one sale and a few unsold junk ones had put a whole kind at a twelfth of its asks
UNSOLD, UNSOLD_OFF = math.log(0.58), math.log(1.9)   # the same for a kind never sold, where this copy has no sales at all: the middle of twelve kinds, 2027-01-02
LEAST = 0.1          # own sales within a day went at 0.14 to 0.58 of the price in the middle of each price band: far under that is the correction overreaching


def saved() -> dict | None:
    """What was learned last, None before the first time. "most", our dearest price it was measured on, is None when there were too few items to learn from.
    Only what this way of counting saved: an older copy of the toolkit that shares the private folder saved one with the magic throw-aways in it, and minutes later every price stood at half (2027-01-02)."""
    return max((r for rows in prices.saved("price-errors").values() for r in rows if "counts" in r), key=lambda r: r["at"], default=None)


def wanted(item: dict, known) -> list[str]:
    """The lines whose worth is measured: those somebody pays for, damage and defences. known: item_value.line_worth()"""
    return [k for k in item["features"] if known.pays(price_match.pool_of(item), k)]


def of_kind(kept: dict, kind: str) -> int:
    """How many sales of a kind it was learned from. A save from before they were counted has the kind or hasn't."""
    return kept["counts"].get(kind, 0) if "counts" in kept else FEW * (kind in kept["kinds"])


def share(item: dict, div: float, known, kept: dict | None = None) -> dict:
    """What an item we price at div brings, as a share of that price: "share", "off" (log: half of all items lie this near to it), "kind", "sales" (own ones of the kind it rests on),
    and "past", whether the price is beyond the dearest item it was measured on. The one rule that turns what like items ask into what one sells for: item_value.py, the finder and a craft's page all use it.

    A kind hardly ever sold counts at the middle of what each of the others brought, every kind with one vote: all items together are mostly the kind sold most. Held back one kind at a time,
    weapons priced at 15 and more were typically 1.24 times off by it, where nine tenths of the cheapest ask was 1.33 (2027-01-02)."""
    kept = kept or saved() or {}
    kind, others = sales.kind(item["base"]), kept.get("others", UNSOLD)
    if not kept.get("most") or (n := of_kind(kept, kind)) < FEW:
        return {"share": math.exp(others), "off": kept.get("others_off", UNSOLD_OFF), "kind": kind, "sales": of_kind(kept, kind) if kept.get("most") else 0, "past": div > (kept.get("most") or 0)}
    at = min(max(div, 1.0), kept["most"])   # further out nothing was measured
    log = kept["start"] + kept["slope"] * (math.log(at) - CENTRE) + kept["kinds"].get(kind, 0.0) + sum(kept["mods"].get(kind, {}).get(m, 0.0) for m in wanted(item, known))
    low, high = kept.get("seen", [-math.inf, 0.0])   # corrections add up past anything that ever sold, and nothing sells faster above what its like ask
    return {"share": math.exp(max(low, min(log, high, 0.0))), "off": kept["half"], "kind": kind, "sales": n, "past": div > kept["most"]}


def sells(item: dict, div: float, known, kept: dict | None = None) -> dict | None:
    """share() for an answer about one item: "middle_share", "low_share" and "high_share" of our price (half of all items lie between
    those two), and what that rests on. None without a saved result, under 1 divine, or above the dearest item it was measured on.
    known: item_value.line_worth(). kept: another result than the saved one."""
    kept = kept or saved()
    if not kept or not 1 <= div <= (kept["most"] or 0):
        return None
    got = share(item, div, known, kept)
    return {"middle_share": got["share"], "low_share": got["share"] * math.exp(-got["off"]), "high_share": min(1.0, got["share"] * math.exp(got["off"])), "sales": kept["n"],
            "of": f"gear, corrected for {got['kind']}, their lines and the size of the price" if got["sales"] >= FEW else f"gear: too few {got['kind']} sold to say, so the middle of the other kinds"}
