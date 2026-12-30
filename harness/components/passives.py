"""The passive tree: get_jewel_reach says which passives a radius jewel affects in every socket of a build's tree, with what it costs in points.
get_small_passive_worth compares small passives with whole clusters, per point. get_respec_order says in which order to give passives back and take new ones.

The first is worked out by tools/tree_path.py from the pinned Path of Building tree, the others by tools/small_passives.py and tools/respec_order.py in Path of Building. Neither changes anything.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET

from harness.components.fights import BUILD, EXAMPLE, LOADOUT, file_of, played, schema
from harness.core import HARD_CAP, Answer, Problem, Tool, next_call, source, tracked_version

RADII = ["small", "medium", "large", "very large"]


def get_jewel_reach(build: str, loadout: str = "", radius: str = "small", around_keystones: bool = False, offset: int = 0) -> Answer:
    import tree_path as tp
    file = file_of(build)
    tree = tp.load_all()
    try:
        b = tp.Build(str(file), tree["nodes"], loadout or None)
    except SystemExit as e:   # that is how the command says it
        raise Problem("invalid", str(e)) from None
    except ET.ParseError:
        raise Problem("invalid", f"{file.name} is no Path of Building file.") from None
    rows = tp.jewel_reach(tree, b.main, b.start, radius, around_keystones)
    return Answer({"build": file.name, "radius": radius, "around": "keystones" if around_keystones else "sockets", "total": len(rows), "reach": rows[offset:]},
                  [source("Path of Building's passive tree", "data", file.name, tracked_version(), "calculated")], cut="reach", budget=HARD_CAP,
                  page=lambda kept: next_call("get_jewel_reach", build=build, **({"loadout": loadout} if loadout else {}), radius=radius, around_keystones=around_keystones, offset=offset + kept))


def get_small_passive_worth(build: str, loadout: str = "", goal: str = "dps * area ** 0.5", reach: int = 6) -> Answer:
    import small_passives
    from formula import BadFormula
    try:
        found = played(build, loadout, lambda pob, info, file, name: {"build": file.name, "loadout": name, **small_passives.report(pob, info, goal, reach=reach)})
    except BadFormula as e:
        raise Problem("invalid", str(e)) from None
    return Answer(found, [source("Path of Building", "calculated", found["build"], tracked_version(), "calculated")])



def get_respec_order(build: str, loadout: str, from_loadout: str = "", character: str = "") -> Answer:
    import respec_order as ro
    if bool(from_loadout) == bool(character):
        raise Problem("invalid", "Name either from_loadout or character: the tree to start from.")

    def order(pob, info, file, name):
        try:
            p = ro.plan(pob, file, name, *ro.source_of(file, from_loadout, character), info["context"]["level"])
        except ro.NoOrder as e:
            raise Problem("invalid", str(e)) from None
        return {"build": file.name, "loadout": name, "from": from_loadout or character, "order": ro.told(p), "worn_gear_lacks": p.faults, "new_gear": p.gear,
                "steps": [{"do": s.kind, "id": s.id, "passive": p.names.get(s.id, ""), "weapon_set": s.weapon_set, "attribute": ro.ATTRIBUTES.get(s.pick, "")} for s in p.steps]}
    found = played(build, loadout, order)
    return Answer(found, [source("Path of Building", "calculated", found["build"], tracked_version(), "calculated")], cut="steps", budget=HARD_CAP)


TOOLS = [
    Tool("get_jewel_reach", "Which notables and small passives a radius jewel (Time-Lost and the like) reaches in every jewel socket of a build's tree, cheapest first: the points to the socket, the points to each "
                            "notable and to all of them. With around_keystones, what From Nothing reaches around every keystone. Counts points only, not what a passive is worth.",
         schema(["build"], build=BUILD, loadout=LOADOUT, radius={"type": "string", "description": "the jewel's radius. Small unless its text says otherwise", "enum": RADII, "default": "small"},
                around_keystones={"type": "boolean", "description": "for From Nothing: what lies around each keystone, one point each without a way there", "default": False},
                offset={"type": "integer", "description": "sockets to skip, when an answer was cut", "minimum": 0, "default": 0}),
         get_jewel_reach, ({"build": EXAMPLE}, {"build": EXAMPLE, "around_keystones": True})),
    Tool("get_small_passive_worth", "Whether small passives on their own beat whole clusters for this build: what each gives for every point, its way counted, beside the best clusters in reach. Path of Building measures it, "
                                    "so bonuses to small passives (Titan's Hulking Form) count. Lists the small passives the tree has taken alone, and whether each is worth it.",
         schema(["build"], build=BUILD, loadout=LOADOUT, goal={"type": "string", "description": "what to raise, a formula over Path of Building's numbers", "default": "dps * area ** 0.5"},
                reach={"type": "integer", "description": "how many points away a small passive may be", "minimum": 1, "maximum": 12, "default": 6}),
         get_small_passive_worth, ({"build": EXAMPLE, "loadout": "Endgame (lvl 90)", "reach": 2},)),
    Tool("get_respec_order", "In which order to give passives back and take new ones, from an earlier loadout or a saved character's tree to a loadout's: the tree stays joined, the points suffice, and what is worn "
                             "keeps its attributes at every step, counted by Path of Building. Says when the new gear has to be on.",
         schema(["build", "loadout"], build=BUILD, loadout=LOADOUT, from_loadout={"type": "string", "description": "the loadout of the same file to start from"},
                character={"type": "string", "description": "or a saved character (tools/characters.py) to start from"}),
         get_respec_order, ({"build": EXAMPLE, "loadout": "Endgame (lvl 90)", "from_loadout": "Bossing"},)),
]
