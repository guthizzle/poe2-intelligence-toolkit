"""What saved listings ask, looked up by the ids of bases and modifiers: tools/asking_prices.py and tools/market_report.py. Reads only."""
from __future__ import annotations

from harness.core import Answer, Problem, Tool, next_call, source, tracked_version, warn

MANY = 25
ASKS = "Asks, never sales: a listing that vanished may or may not have sold."
LINE = 'A line of the item: "part of its words:least number" (Level of all Melee:4), a whole line with its number, or a modifier\'s id.'


def _do(work, retry: dict | None = None):
    import asking_prices as asking
    try:
        return work()
    except asking.Unknown as e:
        raise Problem("not_found", str(e), retry=retry) from None


def _source(at: str | None) -> list[dict]:
    return [source("listing_seen", "price", "records database", tracked_version(), "observed", at=at)]


def _warnings(cheap: int, total: int) -> list[dict]:
    return [warn("averages_are_context", ASKS)] + ([warn("partial_data", f"{cheap} of {total} come from searches that read only the cheapest: go by `second`; `middle` is too low.")] if cheap else [])


def _none(retry: dict | None = None) -> Problem:
    return Problem("not_found", "No saved listing fits. That is no proof that nobody sells one.", retry=retry)


def get_asking_prices(base: str = "", lines: list[str] | None = None, days: int = 7, limit: int = 10, slot: str = "") -> Answer:
    import asking_prices as asking
    if bool(base) == bool(slot):
        raise Problem("invalid", "Give a base, or slot for every base of one kind of item.")
    a = _do(lambda: asking.asking_prices(base, lines or [], days, limit, slot))
    if not a["listings"] and not a["own_sales"]:
        raise _none(next_call("get_asking_prices", base=base) if lines else None)
    warnings = _warnings(a["cheapest_only"], a["listings"])
    if a["same_name"]:
        warnings.append(warn("partial_data", f"{a['same_name']} may be another base of the same name."))
    return Answer(a | {"unit": "divine"}, _source(a["newest"]), warnings, {"reason": f"the cheapest {limit} are shown", "next": None} if a["listings"] > limit else None, cut="asks")


def get_craft_asking_prices(craft: str = "", days: int = 7) -> Answer:
    import asking_prices as asking
    found = _do(lambda: asking.craft_asking_prices(craft, days, 3), next_call("get_crafts"))
    up = [a for a in found if a["listings"]]
    if not up:
        raise _none()
    warnings = _warnings(sum(a["cheapest_only"] for a in up), sum(a["listings"] for a in up))
    return Answer({"items": found, "unit": "divine"}, _source(min(a["newest"] for a in up)), warnings, cut="items")


def _report(rows: list[dict]) -> Answer:
    if not rows:
        raise _none()
    warnings = _warnings(sum(r["cheapest_only"] for r in rows), sum(r["listings"] for r in rows))
    return Answer({"rows": rows[:MANY], "unit": "divine"}, _source(max(r["newest"] for r in rows)), warnings, {"reason": f"the dearest {MANY} of {len(rows)} are shown", "next": None} if len(rows) > MANY else None, cut="rows")


def get_modifier_values(base: str, size: int = 1, tiers: bool = False, days: int = 7) -> Answer:
    import market_report
    return _report(_do(lambda: market_report.combination_values(base, size, tiers, days)))


def get_base_values(lines: list[str], days: int = 7) -> Answer:
    import market_report
    return _report(_do(lambda: market_report.base_values(lines, days)))


def get_tier_values(base: str, line: str, days: int = 7) -> Answer:
    import market_report
    rows = _do(lambda: market_report.tier_values(base, line, days))
    if not rows:
        raise Problem("not_found", f"No modifier with {line!r} in its text on this kind of item, in the tables or on a saved listing.")
    warnings = [warn("averages_are_context", ASKS)]
    if bare := sum(not r["listings"] for r in rows):
        warnings.append(warn("partial_data", f"{bare} of {len(rows)} tiers have no saved listing: nothing here prices those."))
    return Answer({"rows": rows, "unit": "divine"}, _source(max((r["newest"] for r in rows if r["newest"]), default=None)), warnings, cut="rows")


def get_listing_turnover(search: str) -> Answer:
    import listings
    rows = listings.get_listing_turnover(search)
    if not rows:
        raise Problem("not_found", f"No search with {search!r} in its id ran twice from the cheapest on.")
    return Answer({"rows": rows[-MANY:], "unit": "divine"}, _source(max(r["to"] for r in rows)), [warn("averages_are_context", "Gone from the search: sold, taken down, moved or the seller away. Never call it sold.")],
                  {"reason": f"the last {MANY} of {len(rows)} are shown", "next": None} if len(rows) > MANY else None, cut="rows")


def get_own_listing_values(item: str = "") -> Answer:
    import my_listings
    rows = my_listings.get_own_listing_values(item)
    if not rows:
        raise Problem("not_found", "No such item in the last read of the owner's listings.")
    at = my_listings.on_page()["read_at"]
    return Answer({"rows": rows, "read_at": at, "unit": "divine"}, _source(at), [warn("averages_are_context", "The estimates rest on asks. These are facts to judge a price by, no advice to change one.")], cut="rows")


def get_source_values(source: str, on: str = "", days: int = 7, limit: int = 40) -> Answer:
    import market_report
    rows = _do(lambda: market_report.source_values(source, days))
    rows = [r for r in rows if on.lower() in (r["on"] or "").lower()]
    if not rows:
        raise _none(next_call("get_source_values", source=source))
    priced = [r for r in rows if r["listings"]]
    keep = ("id", "affix", "side", "item_level", "text", "on", "listings", "second", "middle", "times", "newest", "sold", "sold_middle")
    return Answer({"rows": [{k: r[k] for k in keep} for r in rows[:limit]], "total": len(rows), "on_no_listing": len(rows) - len(priced), "unit": "divine"}, _source(max((r["newest"] for r in priced), default=None)),
                  _warnings(sum(r["cheapest_only"] for r in priced), sum(r["listings"] for r in priced)), {"reason": f"the first {limit} of {len(rows)} are shown", "next": None} if len(rows) > limit else None, cut="rows")


BASE = {"type": "string", "description": "The base's name, such as Gold Amulet, or its id."}
DAYS = {"type": "integer", "description": "Leave out listings last seen longer ago.", "default": 7, "minimum": 1, "maximum": 60}
LINES = {"type": "array", "items": {"type": "string"}, "description": LINE}
COLUMNS = ("Each row: how many listings it rests on and from when, the second cheapest and middle ask, `times` (asks with against without, within the same searches; the fair comparison), "
           "and apart from that the owner's own sales.")


def _schema(required: list[str], **props: dict) -> dict:
    return {"type": "object", "additionalProperties": False, "properties": props, "required": required}


TOOLS = [
    Tool("get_asking_prices", "What saved listings of one base, or of every base of a slot, with these modifiers ask now, the cheapest first, each with its date, and what the owner's own ones sold for. Give the lines that matter, not every line.",
         _schema([], base=BASE, slot={"type": "string", "description": "Every base of this kind of item instead: Gloves, Ring, Bow, Quarterstaff."}, lines=LINES, days=DAYS, limit={"type": "integer", "description": "Listings shown.", "default": 10, "minimum": 1, "maximum": 50}), get_asking_prices, ({"base": "Gold Amulet", "days": 60},)),
    Tool("get_craft_asking_prices", "What listings like the finished items of one saved craft ask now, from the craft's base and its wanted lines.",
         _schema([], craft={"type": "string", "description": "A craft's id from get_crafts; without one, the newest saved craft.", "default": ""}, days=DAYS), get_craft_asking_prices, ({},)),
    Tool("get_modifier_values", "What each modifier on one base is worth, or each combination of `size` modifiers, the dearest first. " + COLUMNS,
         _schema(["base"], base=BASE, size={"type": "integer", "description": "Modifiers in a combination; 1 for each by itself.", "default": 1, "minimum": 1, "maximum": 4},
                 tiers={"type": "boolean", "description": "Each tier apart instead of a modifier's tiers together.", "default": False}, days=DAYS), get_modifier_values, ({"base": "Gold Amulet", "days": 60},)),
    Tool("get_listing_turnover", "How many of the cheapest listings of a saved search were gone when the same search ran again, what those asked, and how many were repriced or new. Only from looks already saved.",
         _schema(["search"], search={"type": "string", "description": "The search's id, or part of it."}), get_listing_turnover, ({"search": "dreaming"},)),
    Tool("get_own_listing_values", "Every item the owner has for sale: its ask, hours at that price, our estimate with its range, what such an item sells for within a day, and what the owner's like ones sold for.",
         _schema([], item={"type": "string", "description": "Part of an item's name or base; without it, every item (up to a minute).", "default": ""}), get_own_listing_values, ({"item": "Chiming Staff"},)),
    Tool("get_tier_values", "What every tier of one modifier asks on a base or a kind of item, also the tiers no saved listing has and those only the Genesis Tree gives. `alone`: listings without another "
         "good line; `beside`: with one; each with how many and the second cheapest ask.",
         _schema(["base", "line"], base={"type": "string", "description": "The base's name or id, or a kind: rings, amulets, belts."}, line={"type": "string", "description": "Part of the modifier's text, such as increased Cast Speed."}, days=DAYS),
         get_tier_values, ({"base": "Gold Ring", "line": "increased Cast Speed", "days": 60},)),
    Tool("get_source_values", "Every modifier that comes one way (the Genesis Tree, an essence, a bone, a bloodvial, corrupting, a rune), each tier with its affix name for a loot filter, on each kind of item, "
         "with what listings that have it ask, the dearest first. One that no saved listing has comes last.",
         _schema(["source"], source={"type": "string", "enum": ["breach", "essence", "desecrated", "blood", "corrupted", "unlocked"], "description": "breach: the Genesis Tree. unlocked: by a rune that lets items roll it."},
                 on={"type": "string", "description": "Only this kind of item, such as Rings.", "default": ""}, days=DAYS,
                 limit={"type": "integer", "description": "Rows shown.", "default": 40, "minimum": 1, "maximum": 100}), get_source_values, ({"source": "breach", "days": 60},)),
    Tool("get_base_values", "Which bases with these modifiers ask the most. " + COLUMNS, _schema(["lines"], lines=LINES, days=DAYS), get_base_values, ({"lines": ["to Spirit:40"], "days": 60},)),
]
