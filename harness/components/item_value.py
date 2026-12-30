"""What one rare is worth, factor by factor: tools/item_value.py for agents that call tools."""
from __future__ import annotations

from harness.core import Answer, Problem, Tool, next_call, rel, source, warn

NAME = "get_item_value"


def get_item_value(item_text: str, changes: list[str] | None = None, without_matches: bool = False) -> Answer:
    import item_value
    import listings
    import price_match
    import prices
    from harness.components.market import read_item, version
    if said := item_value.not_a_rare(item_text):
        raise Problem("invalid", said, retry=next_call("get_market_history", item=said.partition(" is a unique")[0]))
    item = read_item(item_text)
    split = [c.partition(" because ") for c in changes or []]
    features = price_match.features(listings.own_mods(item["mods"]), listings.shown_stats(item_text.lstrip("\ufeff")))
    try:
        got = item_value.value(item, features, None, [c[0] for c in split], [c[2] for c in split], without_matches)
    except ValueError as e:
        raise Problem("invalid", f"{e}. A change reads \"damage=90 because <the evidence>\".", retry=next_call(NAME, item_text=item_text)) from None
    warnings = [warn("partial_data", f"Not in the data: {'; '.join(got['missing'])}. {item_value.DECIDE}")] if got["missing"] else []
    if got["price"] and got["price"]["too_rough_to_list_by"]:
        warnings.append(warn("partial_data", f"Such estimates are typically {got['price']['typically_off_by']} times off: too rough to list by. "
                                             "Get listings like it first; `search` is the one that settles it."))
    if got["clash"]:
        warnings.append(warn("partial_data", "The factors disagree by more than three times: read what each rests on before you use the estimate."))
    if got["price"] is None:
        warnings.append(warn("partial_data", "This copy has no saved listings and no orb prices, so there is no estimate."))
    seen = max((f["seen"][1] for f in got["factors"] if f["seen"]), default=None)
    sources = [source("D-prices/listings", "price", rel(prices.PRICES), version(), "observed", at=seen)] if seen else []
    return Answer({**got, "unit": "divine", "basis": "asking prices, not sales"}, sources, warnings, cut="lines")


TOOLS = [Tool(
    NAME,
    "What a rare item is worth, reasoned from every factor, also when nobody has listed one like it: true matches, what each of its "
    "lines does to the price on other items, listings of equal damage, and what it takes to make. Returns an estimate with a range, each "
    "factor's own price, what it rests on, how old that is and how far to trust it, and what is missing. Disagree with one factor? "
    "Call again with changes, each with its evidence. Reads saved data only and never searches the trade site.",
    {"type": "object", "additionalProperties": False, "required": ["item_text"], "properties": {
        "item_text": {"type": "string", "description": "The text the game copies with Ctrl+C on the item."},
        "changes": {"type": "array", "items": {"type": "string"},
                    "description": "Your own numbers, each with its evidence: \"damage=90 because ...\" for a factor (matches, similar, damage, cost), "
                                   "\"melee skills=x3 because ...\" for what one line multiplies the price by, \"price=150 because ...\" for your verdict."},
        "without_matches": {"type": "boolean", "description": "Hide listings that have the item's main line, to see what the other factors say.", "default": False}}},
    get_item_value,
    ({"item_text": "Rarity: Rare\nDoom Pole\nDreaming Quarterstaff\n--------\n+4 to Level of all Melee Skills"},),
)]
