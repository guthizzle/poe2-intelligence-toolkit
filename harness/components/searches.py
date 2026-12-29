"""get_search_aims and save_search_aims: what a build search keeps, never takes and aims for, saved under a name.

A set is rows of the records database (search_aim, search_aim_line); tools/aims.py holds the words and their meaning. Any build search then takes
the name: tree_weights.py, tree_sets.py, gear_search.py, gear_tune.py, upgrades.py, spirit_setups.py and quick_build.py with --aims "<name>". Saving follows decision 0038.
"""
from __future__ import annotations

from harness.core import Answer, Problem, Tool, next_call, source, tracked_version

MINE = lambda: source("search_aim (what was saved)", "ledger", "db/records.sqlite", tracked_version(), "confirmed")  # noqa: E731
FIELDS = ("keep", "ban", "goal", "hold", "note")


def _row(r: dict) -> dict:
    return {"name": r["id"], **{k: r.get(k) or ([] if k in ("keep", "ban", "hold") else "") for k in FIELDS}}


def get_search_aims(name: str = "") -> Answer:
    import aims
    found = [_row(r) for r in aims.sets().values()]
    rows = [r for r in found if r["name"].lower() == name.lower()] if name else found
    if name and not rows:
        raise Problem("not_found", f"No aims are saved as {name[:80]!r}.", choices=[r["name"] for r in found], retry=next_call("get_search_aims"))
    return Answer({"sets": rows}, [MINE()], cut="sets")


def save_search_aims(name: str, keep: list[str] | None = None, ban: list[str] | None = None, goal: str = "", hold: list[str] | None = None, note: str = "",
                     check_only: bool = False) -> Answer:
    import aims
    try:
        row = aims.save(name, keep or [], ban or [], goal, hold or [], note, check_only=check_only)
    except aims.BadFormula as e:
        raise Problem("invalid", str(e)) from None
    return Answer({"saved": not check_only, "set": _row(row), "use": f"--aims \"{row['id']}\" on any build search"}, [MINE()])


def lines(what: str) -> dict:
    return {"type": "array", "description": what, "items": {"type": "string", "description": "one line"}}


TOOLS = [
    Tool("get_search_aims", "What build searches were told to keep, never take and aim for, saved under names. Give a name for one set.",
         {"type": "object", "additionalProperties": False, "required": [], "properties": {"name": {"type": "string", "description": "one set's name"}}},
         get_search_aims, ({},)),
    Tool("save_search_aims", "Save under a name what a build search keeps, never takes and aims for, so that every search of a job uses the same words (--aims \"<name>\"). Saving a name again replaces it.",
         {"type": "object", "additionalProperties": False, "required": ["name"], "properties": {
             "name": {"type": "string", "description": "the set's name, such as \"toads, maps\""},
             "keep": lines("what stays: \"passive: Resonance\", \"tree: Act 4 (lvl 41)\", \"item: Belt\", \"modifier: Boots = movement speed\", \"base: Weapon 1\", \"rune: Helmet\", \"anoint\", \"support: Cyclone = Momentum\""),
             "ban": lines("what it never takes: \"passive: Culling\", \"item: Mageblood\", \"modifier: ...\", \"rune: ...\", \"support: ...\""),
             "goal": {"type": "string", "description": "what to raise, over PoB's numbers: \"dps * area ^ 0.5\" or \"[Spark].dps\". Left out: Full DPS"},
             "hold": lines("lines that must be true at the end: \"move >= 1.3\", \"str >= 400\", \"ehp >= 40000\""),
             "note": {"type": "string", "description": "what the set is for"},
             "check_only": {"type": "boolean", "description": "say what would be saved and save nothing", "default": False}}},
         save_search_aims, ({"name": "Example", "keep": ["item: Belt"], "goal": "dps * area ^ 0.5", "hold": ["move >= 1.3"], "check_only": True},)),
]
