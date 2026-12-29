"""The hideout tools: get_decorations and get_hideout read the databases, save_decorations, save_hideout and set_hideout_piece write to the
records database, check_hideout and make_hideout_file work on a layout.

These setters are the only agent tools that write what the owner has (decision 0038). Each save is a new file of rows in the private folder, so nothing
is overwritten, and check_only says what would be saved without saving it. The work is done in tools/decorations.py and tools/hideout.py.
"""
from __future__ import annotations

from harness.core import Answer, Problem, Tool, next_call, source, tracked_version, warn

EXAMPLE = "harness/tests/example.hideout"
PAGE = 60


def from_tools(work, *args, **kw):
    """The tools stop with a message a person can act on; an agent gets the same words."""
    try:
        return work(*args, **kw)
    except LookupError as e:
        raise Problem("not_found", str(e), retry=next_call("get_hideout")) from None
    except SystemExit as e:
        raise Problem("invalid", str(e)) from None


def game_list() -> list[dict]:
    import datasets
    import decorations
    if not (datasets.DATA / decorations.FILE).exists():
        raise Problem("unavailable", "The game's decorations aren't in this copy yet.", "missing_data", retry=next_call("fetch_data", kind="decorations"))
    return decorations.table()


GAME = lambda: source("decoration (client tables)", "data", "db/game.sqlite", tracked_version(), "game-data")  # noqa: E731
MINE = lambda table: source(f"{table} (what was saved)", "ledger", "db/records.sqlite", tracked_version(), "confirmed")  # noqa: E731


def get_decorations(text: str = "", category: str = "", have: str = "any", offset: int = 0) -> Answer:
    import decorations
    game_list()
    found = from_tools(decorations.pick, text, category, have)
    if not found:
        raise Problem("not_found", "No decoration fits. All words must be in its name or category." + (" Nothing is saved as owned under these words." if have == "owned" else ""),
                      choices=sorted({r["category"] for r in decorations.table() if r["category"]}), all_choices=True)
    rows = [{"id": r["id"], "name": r["name"], "category": r["category"], "paid": str(r["paid"]) == "1", "looks": int(r["variations"]), "status": r["status"] or None, "comes_with": r["hideouts"] or None,
             "sizes": r["sizes"][:12]} for r in found[offset:offset + PAGE]]
    said = [] if decorations.owned() else [warn("source_unavailable", "Nothing is saved about what the owner has, so no status is known.")]
    return Answer({"total": len(found), "decorations": rows}, [GAME(), MINE("decoration_owned, decoration_size")], said, cut="decorations", budget=12000,
                  more={"reason": "more decorations", "next": next_call("get_decorations", text=text or None, category=category or None, have=have, offset=offset + PAGE)} if len(found) > offset + PAGE else None,
                  page=lambda kept: next_call("get_decorations", text=text or None, category=category or None, have=have, offset=offset + kept))


def save_decorations(names: list[str], status: str = "owned", category: str = "", note: str = "", check_only: bool = False) -> Answer:
    import decorations
    game_list()
    rows = from_tools(decorations.owning, [{"name": n, "status": status, "category": category, "note": note} for n in names])
    if not check_only:
        decorations.save("owned", "owned", decorations.OWN, rows)
    return Answer({"saved": not check_only, "rows": [dict(zip(decorations.OWN, r)) for r in rows]}, [GAME(), MINE("decoration_owned")], cut="rows", budget=12000)


def get_hideout(layout: str | None = None, text: str = "", offset: int = 0) -> Answer:
    import hideout
    if not layout:
        rows = [{"layout": n, "hideout": r[0]["hideout"], "pieces": len(r), "saved_at": r[0]["saved_at"]} for n, r in sorted(from_tools(hideout.saved).items())]
        return Answer({"layouts": rows}, [MINE("hideout_piece")], cut="layouts")
    it = from_tools(hideout.read, layout)
    pieces = [v for v in from_tools(it.view) if all(w in v["name"].lower() for w in text.lower().split())]
    if not pieces:
        raise Problem("not_found", f"No piece of it has {text[:80]!r} in its name.", choices=sorted({p["name"] for p in it.pieces}))
    go_on = lambda at: next_call("get_hideout", layout=layout, text=text or None, offset=at)  # noqa: E731
    return Answer({"layout": it.name, "hideout": it.hideout, "total": len(pieces), "pieces": pieces[offset:offset + 100]}, [MINE("hideout_piece")], cut="pieces", budget=12000,
                  more={"reason": "more pieces", "next": go_on(offset + 100)} if len(pieces) > offset + 100 else None, page=lambda kept: go_on(offset + kept))


def looked_at(it) -> dict:
    import hideout
    game_list()
    wrong, unknown = from_tools(hideout.check, it)
    return {"layout": it.name, "hideout": it.hideout, "pieces": len(it.pieces), "wrong": wrong[:60], "not_checked": unknown[:30]}


def careful(found: dict) -> list[dict]:
    return [warn("partial_data", "Not everything could be checked: see not_checked.")] if found["not_checked"] else []


def save_hideout(layout: str, file: str, check_only: bool = False) -> Answer:
    import hideout
    if not file.lower().endswith(".hideout"):
        raise Problem("invalid", "file must be a .hideout file, as the game exports it.")
    it = from_tools(hideout.read, file)
    it.name = layout
    found = looked_at(it)
    if not check_only:
        hideout.save(it)
    return Answer({"saved": not check_only, **found}, [GAME(), MINE("hideout_piece")], careful(found))


def set_hideout_piece(layout: str, action: str, name: str = "", number: int = 0, right: int | None = None, up: int | None = None, facing: int | None = None,
                      look: int | None = None, save_as: str = "", check_only: bool = False) -> Answer:
    import hideout
    game_list()
    it = from_tools(hideout.read, layout)
    if layout.lower().endswith(".hideout") and not (save_as or check_only):
        raise Problem("invalid", "This is a file, so the changed layout needs a name: give save_as.")
    piece = from_tools(hideout.change, it, action, name, number, right, up, facing, look)
    it.name = save_as or it.name
    found = looked_at(it)
    if not check_only:
        hideout.save(it)
    return Answer({"saved": not check_only, "action": action, "piece": piece, **found}, [GAME(), MINE("hideout_piece")], careful(found))


def check_hideout(layout: str) -> Answer:
    import hideout
    found = looked_at(from_tools(hideout.read, layout))
    return Answer(found, [GAME(), MINE("hideout_piece, decoration_owned, decoration_size")], careful(found))


def make_hideout_file(layout: str, check_only: bool = False) -> Answer:
    import hideout
    it = from_tools(hideout.read, layout)
    found = looked_at(it)
    file = None if check_only else from_tools(hideout.write, it).name
    return Answer({"written": not check_only, "file": file, "folder": "hideout, in the private folder", **found}, [GAME(), MINE("hideout_piece")], careful(found))


LAYOUT = {"type": "string", "description": "a saved layout's name, or the path of a .hideout file"}
CHECK = {"type": "boolean", "description": "say what would be saved and save nothing", "default": False}
OFFSET = {"type": "integer", "description": "skip this many", "minimum": 0, "maximum": 5000, "default": 0}


def schema(required: list[str], **props) -> dict:
    return {"type": "object", "additionalProperties": False, "required": required, "properties": props}


TOOLS = [
    Tool("get_decorations", "Hideout decorations: every one that exists in PoE2, whether the owner has it, whether it is paid, its looks and measured sizes. A person is about 18 high in the same units.",
         schema([], text={"type": "string", "description": "words that must all be in the name or category"}, category={"type": "string", "description": "part of a category's name"},
                have={"type": "string", "description": "all of them, only what the owner has, or only what is missing", "enum": ["any", "owned", "missing"], "default": "any"}, offset=OFFSET),
         get_decorations, ({"text": "colonnade"}, {"category": "Utility"})),
    Tool("save_decorations", "Save that the owner has decorations, has them placed, or no longer has them. One unknown name and nothing is saved. unread is for something seen whose name couldn't be read.",
         schema(["names"], names={"type": "array", "description": "decoration names or ids, up to 50", "items": {"type": "string", "description": "a name or id"}},
                status={"type": "string", "description": "what is true of all of them", "enum": ["owned", "in use", "gone", "unread"], "default": "owned"},
                category={"type": "string", "description": "needed only where several decorations share a name"}, note={"type": "string", "description": "how this is known"}, check_only=CHECK),
         save_decorations, ({"names": ["Stash"], "check_only": True},)),
    Tool("get_hideout", "Saved hideout layouts, or one layout's numbered pieces: right and up from the waypoint as the player sees them, facing in degrees (0 looks at the viewer, 90 right), and look.",
         schema([], layout={**LAYOUT, "description": LAYOUT["description"] + ". Leave out to list the saved ones"}, text={"type": "string", "description": "only pieces with these words in their name"}, offset=OFFSET),
         get_hideout, ({}, {"layout": EXAMPLE})),
    Tool("save_hideout", "Save a .hideout file as a layout in the records database. The older saves of that name are kept, and the newest one counts.",
         schema(["layout", "file"], layout={"type": "string", "description": "the name to save it under"}, file={"type": "string", "description": "path of the .hideout file"}, check_only=CHECK),
         save_hideout, ({"layout": "Example", "file": EXAMPLE, "check_only": True},)),
    Tool("set_hideout_piece", "Put, move or remove one piece of a layout, save the layout and check it. What you leave out of a move stays as it is. Numbers come from get_hideout; removing one moves the later ones down.",
         schema(["layout", "action"], layout=LAYOUT, action={"type": "string", "description": "what to do", "enum": ["put", "move", "remove"]},
                name={"type": "string", "description": "the decoration, needed to put one"}, number={"type": "integer", "description": "which piece, to move or remove it", "minimum": 1, "maximum": 5000},
                right={"type": "integer", "description": "units right of the waypoint", "minimum": -1000, "maximum": 1000}, up={"type": "integer", "description": "units up from the waypoint", "minimum": -1000, "maximum": 1000},
                facing={"type": "integer", "description": "degrees: 0 looks at the viewer, 90 right, 180 away", "minimum": 0, "maximum": 359}, look={"type": "integer", "description": "which look, from 0", "minimum": 0, "maximum": 100},
                save_as={"type": "string", "description": "save under this name and leave the old layout as it is"}, check_only=CHECK),
         set_hideout_piece, ({"layout": EXAMPLE, "action": "put", "name": "Stash", "right": 30, "up": 0, "check_only": True},)),
    Tool("check_hideout", "Check a layout against the game's own shapes: wrong names or looks, pieces the owner doesn't have, pieces that touch, and anything too near map portals, visitors, people or the edge. "
                          "To see it drawn, run python tools/hideout.py preview.",
         schema(["layout"], layout=LAYOUT), check_hideout, ({"layout": EXAMPLE},)),
    Tool("make_hideout_file", "Check a saved layout and write the .hideout file that the owner imports in game.",
         schema(["layout"], layout=LAYOUT, check_only=CHECK), make_hideout_file, ({"layout": EXAMPLE, "check_only": True},)),
]
