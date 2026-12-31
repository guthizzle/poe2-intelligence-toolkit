"""What an item sells for within a day, as a share of what tools/item_value.py says for it. tools/price_error.py learns that from the owner's sales and from what stood
unsold, and saves it as rows of the kind "price-errors". No command of its own. Stdlib only.
"""
from __future__ import annotations

import math

import price_match
import prices
import sales

CENTRE = 1.5                # log of the price at which the slope does nothing
LEAST = 0.1          # own sales within a day went at 0.14 to 0.58 of the price in the middle of each price band: far under that is the correction overreaching


def saved() -> dict | None:
    """What was learned last, None before the first time. "most", our dearest price it was measured on, is None when there were too few items to learn from."""
    return max((r for rows in prices.saved("price-errors").values() for r in rows), key=lambda r: r["at"], default=None)


def wanted(item: dict, known) -> list[str]:
    """The lines whose worth is measured: those somebody pays for, damage and defences. known: item_value.line_worth()"""
    return [k for k in item["features"] if known.pays(price_match.pool_of(item), k)]


def sells(item: dict, div: float, known, kept: dict | None = None) -> dict | None:
    """What an item we price at div sells for within a day: "middle_share", "low_share" and "high_share" of our price (half of all items lie between
    those two), and what that rests on. None without a saved result, under 1 divine, or above the dearest item it was measured on.
    known: item_value.line_worth(). kept: another result than the saved one."""
    kept = kept or saved()
    if not kept or not 1 <= div <= (kept["most"] or 0):
        return None
    kind = sales.kind(item["base"])
    log = (kept["start"] + kept["slope"] * (math.log(div) - CENTRE) + kept["kinds"].get(kind, 0.0)
           + sum(kept["mods"].get(kind, {}).get(m, 0.0) for m in wanted(item, known)))
    low, high = kept.get("seen", [-math.inf, 0.0])   # corrections add up past anything that ever sold, and nothing sells faster above what its like ask
    at = lambda x: math.exp(max(low, min(x, high, 0.0)))  # noqa: E731
    return {"middle_share": at(log), "low_share": at(log - kept["half"]), "high_share": at(log + kept["half"]),
            "sales": kept["n"], "of": f"gear, corrected for {kind}, their lines and the size of the price"}
