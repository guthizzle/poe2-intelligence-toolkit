"""Gear for agents that call tools: get_top_player_gear, what top players wear (tools/top_gear.py, read from poe.ninja), and get_owned_better, what the player owns that
beats what a loadout wears (tools/owned_better.py, in Path of Building), and get_stonefist_gloves, what gloves become on a Martial Artist (tools/stonefist.py). Reads only."""
from __future__ import annotations

from harness.components.fights import BUILD, EXAMPLE, LOADOUT, played, schema
from harness.core import Answer, Problem, Tool, next_call, source, tracked_version, warn

NAME = "get_top_player_gear"
PAGE = 40   # more never fit in one answer
OLD = 14   # days after which a reading says it is old: every second week is when the next one is due


def get_top_player_gear(slot: str, who: str = "", line: str = "", rarity: str = "Rare", offset: int = 0) -> Answer:
    import datetime as dt

    import top_gear
    seen = top_gear.read_on()
    if not seen:
        raise Problem("unavailable", "No gear of top players is saved in this copy. python tools/top_gear.py plan says how to read it.")
    found = top_gear.top_player_gear(slot, who, line, rarity)
    if not found:
        raise Problem("not_found", f"Nobody read wears a {rarity.lower()} item that fits. slot takes a slot (Gloves), a kind (quarterstaff) or a base (Secured Wraps).",
                      retry=next_call(NAME, slot=slot) if who or line else None)
    items = [{k: i[k] for k in ("who", "ascendancy", "level", "skill", "name", "base", "item_level", "day")} | {k: True for k in ("corrupted", "sanctified") if i[k]}
             | {"lines": [text if kind == "explicit" else f"{text} ({kind})" for kind, text in i["lines"]]} | ({"above_natural": high} if (high := top_gear.above_natural(i)) else {})
             for i in found[offset:offset + PAGE]]
    days = {what: day for what, (day, _) in seen.items()}
    said = [warn("partial_data", f"Read from {' and '.join(f'{n} characters of ' + ('creators' if w == 'creators' else 'the top of the ladder') for w, (_, n) in seen.items())}. Wearers aren't buyers.")]
    if (dt.date.today() - dt.date.fromisoformat(min(days.values()))).days > OLD:
        said.append(warn("partial_data", f"This is old: read on {min(days.values())}. Say so."))
    go_on = lambda at: next_call(NAME, slot=slot, who=who or None, line=line or None, rarity=rarity, offset=at)  # noqa: E731
    return Answer({"read_on": days, "total": len(found), "items": items}, [source("worn_item", "worn gear", "records database", tracked_version(), "observed", at=min(days.values()))],
                  said, cut="items", page=lambda kept: go_on(offset + kept))


def get_owned_better(build: str, loadout: str = "") -> Answer:
    import owned_better
    found = played(build, loadout, lambda pob, info, file, name: {"build": file.name, "loadout": name, "better": [
        {"slot": b.slot, "item": b.item["name"], "base": b.item["base"], "instead_of": b.worn, "dps_change": round(b.dps, 3), "effective_life_change": round(b.life, 3), "says": b.says()}
        for b in owned_better.find(pob, info, pob.view())]})
    return Answer(found, [source("Path of Building", "calculated", found["build"], tracked_version(), "calculated")])


def get_stonefist_gloves(text: str = "", build: str = "", loadout: str = "") -> Answer:
    import stonefist
    row = lambda c: {"modifier": c.was, "becomes": c.becomes, "side": c.side, **({"comes_from": c.comes_from} if c.comes_from else {})}  # noqa: E731
    try:
        if not build:
            found = [row(c) for c in stonefist.find(text)]
            if not found:
                raise Problem("not_found", "No glove modifier has all these words, before or after the change.")
            return Answer({"total": len(found), "changes": found}, [source("stonefist_change", "data", "db/game.sqlite", tracked_version(), "game-data")], cut="changes")
        got = played(build, loadout, lambda pob, info, file, name: {"build": file.name, "loadout": name, "says": stonefist.says(stonefist.worn(pob), stonefist.takes_it(pob))})
    except SystemExit as e:
        raise Problem("unavailable", str(e), retry=next_call("fetch_data", kind="stonefist")) from None
    return Answer(got, [source("Path of Building", "calculated", got["build"], tracked_version(), "calculated")],
                  [warn("partial_data", "A changed roll stands as far along its range as the old one did in its own: our guess.")])


TOOLS = [Tool(
    "get_stonefist_gloves",
    "What glove modifiers become on a Martial Artist with Way of the Stonefist, which Path of Building leaves out. With text, the modifiers holding those words before or after; "
    "with build, that build's rare gloves changed over and measured. Uniques aren't in it. Fill it with fetch_data stonefist.",
    schema([], build=BUILD, loadout=LOADOUT, text={"type": "string", "description": "Words of the modifier or of what it becomes, such as area of effect.", "default": ""}),
    get_stonefist_gloves, ({"text": "to strength"},)), Tool(
    "get_owned_better",
    "Gear the player already owns that clearly beats what a loadout wears, slot by slot, measured in Path of Building with nothing the build keeps broken. One piece at a time. Empty when nothing does.",
    schema(["build"], build=BUILD, loadout=LOADOUT), get_owned_better, ({"build": EXAMPLE},)), Tool(
    NAME,
    "What creators and the top ladder characters wear in a slot: each item with its rolls, who wears it the day it was read, and rolls above anything natural. "
    "Use it instead of looking players up on poe.ninja or YouTube. It doesn't say what an item is worth (get_item_value).",
    {"type": "object", "additionalProperties": False, "required": ["slot"], "properties": {
        "slot": {"type": "string", "description": "A slot, kind of item or base: Gloves, quarterstaff, Secured Wraps."},
        "who": {"type": "string", "description": "Only this creator, ascendancy or skill, such as fubgun or Deadeye.", "default": ""},
        "line": {"type": "string", "description": "Only items with a line that has these words, such as projectile skills.", "default": ""},
        "rarity": {"type": "string", "description": "Rare for what can be crafted, Unique for uniques.", "enum": ["Rare", "Unique", "Magic"], "default": "Rare"},
        "offset": {"type": "integer", "description": "Items to skip, for the next page.", "minimum": 0, "default": 0}}},
    get_top_player_gear,
    ({"slot": "Gloves"}, {"slot": "Ring", "line": "rarity"}),
)]
