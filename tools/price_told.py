#!/usr/bin/env python3
"""What our tools said each of the owner's items was worth while it was for sale, so that a sale is held against the price of its own day.

For tools: `freeze(items, ...)` saves today's price of every item on sale that has none from the last day, `near(rows, id, moment)` finds what was said about an item
around a moment, and `as_it_was(moment)` gives the saved listings as they stood then, to work out a price nobody wrote down. tools/price_error.py calls all three;
its `--rebuild` fills the days before prices were saved. No command of its own.

A sale says what an item was worth that day, never what one like it is worth now. So only the share counts: what it sold for against what we said that day. Today's
price times that share is the answer for today. Rows are in the table `price_told`, beside the answers item_value.py gave when somebody asked. Stdlib only.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import records

AGAIN = timedelta(hours=24)     # a price is saved once a day for as long as an item is up
AROUND = timedelta(hours=36)    # how far from the moment asked about a saved price still counts
ENOUGH = 2500                   # saved listings behind a price: with fewer the miss tells how little we knew, not what a sale is worth (26 December 2026 had 2,743)
ITSELF, LATER = "itself", "later"   # `how`: saved by itself while the item was up, or worked out later from the listings of that day


def rows() -> list[dict]:
    """Every price saved about an item of the owner's, oldest first. Each has its "moment"."""
    return sorted(({**r, "moment": datetime.fromisoformat(r["time"])} for r in records.rows("estimates") if r.get("item")), key=lambda r: r["moment"])


def by_item(found: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in found:
        out.setdefault(r["item"], []).append(r)
    return out


def near(of: list[dict], moment: datetime) -> dict | None:
    """The price that counts for a moment: the last one before it, else the first one after, neither further than AROUND. One saved while the item was up goes
    before one worked out later."""
    close = [r for r in of if abs(r["moment"] - moment) <= AROUND]
    return min(close, key=lambda r: (r["how"] != ITSELF, r["moment"] > moment, abs(r["moment"] - moment)), default=None)


def row(item: dict, at: datetime, said: float, rough: bool, behind: int, how: str, sells: float | None = None) -> dict:
    """item: {"id", "base", "mods"}. said: divines. sells: what we said it sells for within a day. rough: nothing as good was saved, so the price is a guess past
    the listings. behind: how many saved listings it rests on. The empty fields are those of an answer somebody asked for."""
    return {"time": f"{at:%Y-%m-%dT%H:%MZ}", "base": item["base"], "mods": item["mods"], "estimate": round(said, 4), "sells": sells and round(sells, 4), "item": item["id"], "how": how,
            "behind": behind, "rough": rough, "because": "", "factors": {}, "changed": [], "verdict": None}


def save(new: list[dict]) -> int:
    if new:
        records.save("estimates", *new)
    return len(new)


def freeze(items: list[dict], price, behind: int, now: datetime, known: list[dict] | None = None) -> int:
    """Saves what we say now about each item that was for sale within the last day and has no saved price from that time. items: {"id", "base", "mods", "item", "at": last seen
    for sale, or sold}. price(item): (divines, rough, what it sells for within a day) or None. Returns how many were saved."""
    have = by_item(rows() if known is None else known)
    due = [i for i in items if now - i["at"] <= AGAIN and not any(r["how"] == ITSELF and now - r["moment"] < AGAIN for r in have.get(i["id"], ()))]
    return save([row(i, now, said[0], said[1], behind, ITSELF, said[2]) for i in due if (said := price(i["item"]))])


def as_it_was(moment: datetime, found: list[dict]) -> list[dict]:
    """The saved listings as they stood at a moment, as listings.saved() gives them: only looks from before it, each at the price of then. found: listings.history()."""
    out = []
    for i in found:
        looks = [o for o in i["looks"] if o["time"] < moment]
        if up := [o for o in looks if o["state"] != "gone"]:
            last = up[-1]
            out.append({**i, "looks": looks, **{k: last[k] for k in ("time", "price", "div", "search")}, "searches": {o["search"] for o in up}, "gone": None, "checked": None})
    return out
