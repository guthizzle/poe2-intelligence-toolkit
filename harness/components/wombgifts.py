"""get_wombgift_rates and get_wombgift_tree: the wombgift tables of db/game.sqlite, which tools/get.py fills.

get_wombgift_rates has what a gift costs and gives, each number with its evidence. get_wombgift_tree has the Genesis Tree's nodes and links.
"""
from __future__ import annotations


from harness.core import Answer, Problem, Tool, next_call, source, tracked_version, warn, words

GIFTS = ["Lavish", "Ornate", "Signet", "Banded", "Revelatory"]
KINDS = ["points", "hiveblood", "birth", "refined birth", "lowest level", "gift level", "orb share", "quality share", "chance", "stack", "special share", "suffix count",
         "modifier weight"]
TRUST = {"game": "game-data", "log": "likely", "estimate": "unverified"}


def table(name: str, kind: str):
    """The game database once that table has rows."""
    import db
    con = db.game()
    if not con.execute(f"select 1 from {name} limit 1").fetchone():
        raise Problem("unavailable", f"The table {name} is still empty in this copy.", "missing_data", retry=next_call("fetch_data", kind=kind))
    return con


def get_wombgift_rates(gift: str | None = None, kind: str | None = None, item: str | None = None, level: int | None = None, limit: int = 40) -> Answer:
    con = table("wombgift_rate", "wombgift_rates")
    rows = [dict(zip(("kind", "gift", "item", "level", "value", "evidence", "basis"), r))
            for r in con.execute("select kind, gift, item, level, value, evidence, basis from wombgift_rate order by rowid")]
    whole = {}
    for r in rows:   # a share or count says something only against the others of its kind
        if r["kind"] in ("birth", "refined birth") or r["kind"].endswith(" share"):
            whole[r["kind"]] = whole.get(r["kind"], 0) + r["value"]
    want = words(item or "")
    if level is None and kind != "hiveblood":   # one line instead of a hundred, unless levels were asked for
        rows = [r for r in rows if r["kind"] != "hiveblood" or r["level"] in (65, 75, 82)]
    found = [r for r in rows if gift in (None, r["gift"]) or r["gift"] in ("", "any") and r["kind"] != "lowest level"] if not item else rows
    found = [r for r in found if kind in (None, r["kind"]) and (level is None or r["level"] in (None, level)) and (not item or set(want) <= set(words(r["item"]))) and
             (not item or gift in (None, r["gift"]) or r["gift"] in ("", "any"))]
    if not found:
        raise Problem("not_found", "No wombgift rate fits.", choices=sorted({r["item"] for r in rows if r["item"] and (not want or want[-1] in words(r["item"]))}))
    for r in found:
        if r["kind"] in whole:
            r["share"] = round(r["value"] / whole[r["kind"]], 4)
    weakest = [e for e in ("game", "log", "estimate") if any(r["evidence"] == e for r in found)]
    where = {"game": source("wombgift_rate (client tables)", "data", "db/game.sqlite", tracked_version(), TRUST["game"]),
             "log": source("S-0605", "library", "research/sorted/endgame_genesis-tree-tables.md", tracked_version(), TRUST["log"]),
             "estimate": source("endgame/wombgift-odds", "library", "research/curated/endgame/wombgift-odds.md", tracked_version(), TRUST["estimate"], reviewed="pending")}
    said = [warn("partial_data", "Rows marked estimate were never published: say so, and don't rank gifts on them alone.")] if "estimate" in weakest else []
    more = {"reason": f"{len(found) - limit} more rows", "next": next_call("get_wombgift_rates", gift=gift, kind=kind, item=item, level=level, limit=min(200, len(found)))} if len(found) > limit else None
    return Answer({"total": len(found), "rates": found[:limit]}, [where[e] for e in weakest], said, more)


def get_wombgift_tree(gift: str, text: str | None = None) -> Answer:
    con = table("wombgift_node", "wombgift_tree")
    links: dict[str, list[str]] = {}
    for a, b in con.execute("select node_id, to_id from wombgift_link"):
        links.setdefault(a, []).append(b)
    said: dict[str, list[str]] = {}
    for a, line in con.execute("select node_id, text from wombgift_line order by node_id, n"):
        said.setdefault(a, []).append(line)
    nodes = [{"id": i, "name": n, "kind": k, "start": bool(s), "text": said.get(i, []), "links": links.get(i, [])}
             for i, n, k, s in con.execute("select id, name, kind, start from wombgift_node where gift = ? order by start desc, rowid", (gift,))]
    if not nodes:
        raise Problem("not_found", f"{gift} gifts have no tree of their own.", choices=GIFTS[:4])
    found = [n for n in nodes if (text or "").lower() in " ".join([n["id"], n["name"], *n["text"]]).lower()]
    if not found:
        raise Problem("not_found", f"No node of the {gift} tree contains {text[:80]!r}.", choices=sorted({n["name"] for n in nodes if n["kind"] == "notable"}))
    points = con.execute("select value from wombgift_rate where kind = 'points' and gift = ?", (gift,)).fetchone()
    return Answer({"gift": gift, "points": int(points[0]) if points else None, "total": len(found), "nodes": found},
                  [source("wombgift_node", "data", "db/game.sqlite", tracked_version(), "game-data")], cut="nodes", budget=24000)  # a whole tree fits


TOOLS = [Tool(
    "get_wombgift_rates",
    "What a Breach wombgift costs and gives: Genesis Tree points, Hiveblood by level, logged catalyst births, an item's lowest level, and the odds that are only "
    "estimates. Every row says its evidence: game, log or estimate. share is the row's part of its kind. An item name searches every gift. Fill it with fetch_data wombgift_rates. "
    "For what a tree is worth in chaos run python tools/wombgifts.py rank.",
    {"type": "object", "additionalProperties": False, "required": [], "properties": {
        "gift": {"type": "string", "description": "only this gift", "enum": GIFTS},
        "kind": {"type": "string", "description": "only this kind of number", "enum": KINDS},
        "item": {"type": "string", "description": "only rows about this item (\"Reaver Catalyst\")"},
        "level": {"type": "integer", "description": "gift level, for its Hiveblood", "minimum": 1, "maximum": 100},
        "limit": {"type": "integer", "description": "most rows to return", "default": 40, "minimum": 1, "maximum": 200}}},
    get_wombgift_rates, ({"gift": "Lavish"}, {"item": "Reaver Catalyst"}, {"gift": "Signet", "kind": "hiveblood", "level": 70})), Tool(
    "get_wombgift_tree",
    "The Genesis Tree's nodes for one gift: id, name, text, and the ids each is linked to. A plan must be a connected set from the start node, within the points. "
    "With text, only nodes containing it. Fill it with fetch_data wombgift_tree.",
    {"type": "object", "additionalProperties": False, "required": ["gift"], "properties": {
        "gift": {"type": "string", "description": "whose tree", "enum": GIFTS[:4]},
        "text": {"type": "string", "description": "part of a node's id, name or text (\"Additional Item\")"}}},
    get_wombgift_tree, ({"gift": "Banded", "text": "Ravaging"}, {"gift": "Lavish", "text": "Catalyst"}))]
