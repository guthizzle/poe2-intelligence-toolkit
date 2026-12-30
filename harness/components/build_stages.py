"""get_build_stages: the stages every build is made in, and what a character has at a level. The work is done in tools/build_stages.py, from the tables
build_stage and level_step."""
from __future__ import annotations

from harness.core import Answer, Tool, source, tracked_version


def get_build_stages(level: int = 0) -> Answer:
    import build_stages as bs
    found = {"stages": [{**s._asdict(), "loadout_name": bs.title(s.id)} for s in bs.stages()],
             "steps": [{"from_level": lv, "quest_points": q, "resistance_penalty": p} for lv, q, p in bs.steps()]}
    if level:
        found["at"] = {"level": level, "stage": bs.of("", level).id, "passive_points": bs.points(level), "resistance_penalty": bs.penalty(level)}
    return Answer(found, [source("Build stages", "data", "data/build-stages", tracked_version(), "measured")])


TOOLS = [
    Tool("get_build_stages", "The stages every build is made in: levels 1-20, 20-40, 40-60 and 60-80, then maps by tier, with the level each is judged at, the boss a map stage is judged against and how its "
                             "loadout is named. With a level: its stage, passive points and resistance penalty.",
         {"type": "object", "additionalProperties": False, "properties": {"level": {"type": "integer", "description": "a character level", "minimum": 1, "maximum": 100}}},
         get_build_stages, ({}, {"level": 43})),
]
