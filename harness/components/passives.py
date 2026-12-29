"""The passive tree: get_jewel_reach says which passives a radius jewel affects in every socket of a build's tree, with what it costs in points.

Worked out by tools/tree_path.py from the pinned Path of Building tree. It opens no Path of Building and changes nothing.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET

from harness.components.fights import BUILD, EXAMPLE, LOADOUT, file_of, schema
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


TOOLS = [
    Tool("get_jewel_reach", "Which notables and small passives a radius jewel (Time-Lost and the like) reaches in every jewel socket of a build's tree, cheapest first: the points to the socket, the points to each "
                            "notable and to all of them. With around_keystones, what From Nothing reaches around every keystone. Counts points only, not what a passive is worth.",
         schema(["build"], build=BUILD, loadout=LOADOUT, radius={"type": "string", "description": "the jewel's radius. Small unless its text says otherwise", "enum": RADII, "default": "small"},
                around_keystones={"type": "boolean", "description": "for From Nothing: what lies around each keystone, one point each without a way there", "default": False},
                offset={"type": "integer", "description": "sockets to skip, when an answer was cut", "minimum": 0, "default": 0}),
         get_jewel_reach, ({"build": EXAMPLE}, {"build": EXAMPLE, "around_keystones": True})),
]
