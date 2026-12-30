"""Crafts worked out by the route finder, for agents that call tools: tools/craft.py's saved routes. Reads only; finding a new route is the command's work."""
from __future__ import annotations

from harness.core import Answer, Problem, Tool, next_call, source, tracked_version, warn

NAME = "get_crafts"
MANY = 10
KEEP = ("craft", "name", "base", "start", "start_rarity", "start_cost", "start_most", "start_listed", "start_seen", "profit", "promised", "typical", "loses", "spent", "spent_bad", "sells_day", "buyers_pool", "profit_day", "proof", "priced_at")
FIND = 'python tools/craft.py find "<base>" --bank <divines> works a base out (about 100 seconds) and saves it'


def get_crafts(craft: str = "", money: int | None = None, slot: str = "") -> Answer:
    import math

    import craft as crafts
    try:
        rows = [crafts.route(craft)] if craft else crafts.best(money if money is not None else math.inf, slot, MANY + 1)
    except SystemExit:
        near = [r["craft"] for r in crafts.best()][:MANY]
        raise Problem("not_found", f"No saved craft {craft[:80]!r}. {FIND}.", choices=near, retry=next_call(NAME)) from None
    if not rows:
        raise Problem("not_found", f"No saved craft fits. {FIND}.", retry=next_call(NAME) if slot or money is not None else None)
    more = {"reason": f"only the {MANY} with the most profit an hour are listed", "next": None} if len(rows) > MANY else None
    old = min(r["priced_at"] for r in rows)
    warnings = [] if all(r["proof"] == "sales" for r in rows) else [warn("partial_data", "A craft whose proof isn't \"sales\" is unproven: no own sale of that base backs its price. Say so.")]
    if not craft:
        warnings.append(warn("partial_data", "Crafts with the same buyers_pool share its buyers, so their profit a day doesn't add up."))
    data = {"crafts": [{k: r[k] for k in KEEP} for r in rows[:MANY]], "unit": "divine"}
    if craft:
        data |= {"steps": crafts.steps(rows[0]), "rests_on": [f"{b['what']} [{b['basis']}]: {b['says']}" for b in rows[0]["basis"]]}
    return Answer(data, [source("craft_run", "craft", "records database", tracked_version(), "calculated", at=old)], warnings, more, cut="steps" if craft else "crafts")


TOOLS = [Tool(
    NAME,
    "Crafts worked out from the game's rules, weights and saved prices. Without `craft`: the newest ones that make money and that this much money can carry "
    "through bad luck, the surest profit a day first, those priced beyond anything listed last. With a craft's id: what to buy, each step, what to do after every miss, and what each number rests on. "
    "Use it before advising any craft; notes and older lists of crafts are not evidence.",
    {"type": "object", "additionalProperties": False, "properties": {
        "craft": {"type": "string", "description": "A craft's id from the list, for its steps.", "default": ""},
        "money": {"type": "integer", "description": "Divine orbs at hand. Crafts that need more than this in 1 try of 10 are left out.", "minimum": 0},
        "slot": {"type": "string", "description": "An item kind or part of a base name, such as staff, amulets, gloves or Dreaming.", "default": ""}}},
    get_crafts,
    ({},),
)]
