"""get_atlas_tree: the atlas trees as the game draws them, from the tables atlas_node, atlas_option and atlas_link, which tools/get.py fills."""
from __future__ import annotations

import json

from harness.core import Answer, Problem, Tool, next_call, source, tracked_version

TREES = {"Main": "Core", "Temple": "Incursion", "Breach": "Breach", "Delirium": "Delirium", "Ritual": "Ritual", "Abyss": "Abyss", "Expedition": "Expedition"}


def get_atlas_tree(tree: str, text: str | None = None) -> Answer:
    import db
    con = db.game()
    if not con.execute("select 1 from atlas_node limit 1").fetchone():
        raise Problem("unavailable", "The table atlas_node is still empty in this copy.", "missing_data", retry=next_call("fetch_data", kind="atlas_tree"))
    links: dict[str, list[str]] = {}
    options: dict[str, list[dict]] = {}
    for a, b in con.execute("select node_id, to_id from atlas_link"):
        links.setdefault(a, []).append(b)
    said: dict[tuple[str, int], list[str]] = {}
    for a, option, line in con.execute("select node_id, option, text from atlas_line order by node_id, option, n"):
        said.setdefault((a, option), []).append(line)
    for a, place, name in con.execute("select node_id, place, name from atlas_option order by node_id, place"):
        options.setdefault(a, []).append({"name": name, "text": said.get((a, place), [])})
    nodes = []
    for i, name, kind, free, needs in con.execute("select id, name, kind, free, needs from atlas_node where tree = ? order by kind = 'start' desc, rowid", (TREES[tree],)):
        nodes.append({"id": i, "name": name, "kind": kind, "text": said.get((i, 0), []), "links": links.get(i, []), **({"free": True} if free else {}),
                      **({"needs": needs} if needs else {}), **({"options": options[i]} if i in options else {})})
    want = (text or "").lower()
    found = [n for n in nodes if want in json.dumps(n, ensure_ascii=False).lower()]
    if not found:
        raise Problem("not_found", f"No node of the {tree} tree contains {text[:80]!r}.", choices=sorted({n["name"] for n in nodes if n["kind"] == "notable"}))
    cost = sum(n["kind"] != "start" and "free" not in n for n in nodes)
    return Answer({"tree": tree, "points_to_take_all": cost, "total": len(found), "nodes": found},
                  [source("atlas_node", "data", "db/game.sqlite", tracked_version(), "game-data")], cut="nodes", budget=30000)


TOOLS = [Tool(
    "get_atlas_tree",
    "The nodes of one atlas tree (the endgame map tree or a league's): name, the game's text, the options of a choice, what has to be done before it opens, and the ids "
    "each is linked to. With text, only nodes containing it. Fill it with fetch_data atlas_tree. For the order to take points in for a farm run "
    "python tools/atlas_trees.py plan.",
    {"type": "object", "additionalProperties": False, "required": ["tree"], "properties": {
        "tree": {"type": "string", "description": "which tree", "enum": list(TREES)},
        "text": {"type": "string", "description": "part of a node's name, text, option or condition (\"Wombgift\")"}}},
    get_atlas_tree, ({"tree": "Breach", "text": "Wombgift"}, {"tree": "Main", "text": "Essence"}))]
