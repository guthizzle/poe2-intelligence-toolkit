"""What currency and materials sold for on the Currency Exchange: tools/exchange_feed.py. Reads the hours already saved and fetches none."""
from __future__ import annotations

import time

from harness.core import Answer, Problem, Tool, next_call, source, tracked_version, warn

SHOWN = 25
FETCH = "`python tools/exchange_feed.py {}` reads the official feed, a second for each hour, and keeps it."


def _source(at: str) -> list[dict]:
    return [source("exchange_feed", "price", "official Currency Exchange feed, saved hours", tracked_version(), "observed", at=at)]


def get_exchange_prices(items: list[str], hours: int = 6) -> Answer:
    import exchange_feed as feed
    got = feed.get_exchange_prices(items, hours, fetch=False)
    if not got["hours_read"]:
        raise Problem("not_found", f"None of the last {hours} hours is saved.", retry=next_call("fetch_data", kind="prices"))
    if not got["items"]:
        raise Problem("not_found", f"Not sold for divine, chaos or exalted orbs in the {got['hours_read']} saved hours to {got['until']}. Rares and uniques never trade there: get_market_history.",
                      retry=next_call("get_market_history", item=items[0][:200]) if items else None)
    warnings = [warn("partial_data", f"Only {got['hours_read']} of the last {hours} hours are saved. fetch_data prices adds the last six.")] if got["hours_read"] < hours else []
    return Answer(got | {"unit": "divine each"}, _source(got["until"]), warnings)


def get_exchange_moves(days: int = 1, hours: int = 6, group: str = "", least: int = 100) -> Answer:
    import exchange_feed as feed
    try:
        got = feed.get_exchange_moves(days, hours, group, least, fetch=False)
    except feed.Unknown as e:
        raise Problem("not_found", f"{e}. Not saved yet. {FETCH.format(f'moves --days {days} --hours {hours}')}") from None
    many, now = len(got["items"]), feed.stamp(int(time.time()) // feed.HOUR * feed.HOUR)
    old = [warn("partial_data", f"The hours since {got['until']} aren't saved, so this ends there. {FETCH.format(f'moves --days {days} --hours {hours}')}")] if got["until"] < now else []
    return Answer(got | {"items": got["items"][:SHOWN]}, _source(got["until"]), old, {"reason": f"the {SHOWN} biggest of {many} moves are shown", "next": None} if many > SHOWN else None, cut="items")


def _number(text: str, default: int, most: int) -> dict:
    return {"type": "integer", "description": text, "default": default, "minimum": 1, "maximum": most}


TOOLS = [
    Tool("get_exchange_prices", "What currency, runes, omens and other materials really sold for in the last hours, many at once: the middle of the hourly averages of completed trades, and how many sold.",
         {"type": "object", "additionalProperties": False, "required": ["items"], "properties": {
             "items": {"type": "array", "items": {"type": "string"}, "description": "Exact names, such as Fracturing Orb."}, "hours": _number("Finished hours to look back.", 6, 168)}},
         get_exchange_prices, ({"items": ["Chaos Orb", "Fracturing Orb"]},)),
    Tool("get_exchange_moves", "Which materials rose and fell since so many days ago, beside the market's middle move, and the divines traded in each group (fragments, omens, breach-catalyst, liquid-emotions, expedition ...) then and now.",
         {"type": "object", "additionalProperties": False, "required": [], "properties": {
             "days": _number("How long ago to compare with.", 1, 14), "hours": _number("Hours on each side.", 6, 24),
             "group": {"type": "string", "description": "Only one group; empty for all.", "default": ""}, "least": _number("Divines an item must have traded on both sides.", 100, 100000)}},
         get_exchange_moves, ({"days": 1},)),
]
