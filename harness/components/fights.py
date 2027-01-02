"""The fight simulations: simulate_fight, simulate_mana and simulate_charges play a saved build on a boss, get_fight_rules reads what they assume, and
get_fight_plan and save_fight_plan keep how a build is played.

What happens in a fight is worked out in tools/fight_play.py, from PoB's numbers and the rows of schema/fights.sql. The build file is never changed.
"""
from __future__ import annotations

from pathlib import Path

from harness.core import ROOT, Answer, Problem, Tool, next_call, source, tracked_version, warn

SECONDS = 60.0          # how long PoB may take for one answer
EXAMPLE = "tools/tests/made-up-build.xml"
BOSSES = ["giga-juice", "full-juice-city", "tier-15", "tier-10", "tier-5", "full-juice-6mod", "citadel-pinnacle", "no-juice"]


def file_of(build: str) -> Path:
    import paths
    try:
        path = next((p for p in (Path(build), ROOT / build, paths.data_dir() / build) if p.is_file() and b"<PathOfBuilding" in p.open("rb").read(1000)), None)
    except (OSError, ValueError):   # no name a file can have
        path = None
    if not path:
        raise Problem("not_found", f"There is no build file {build}. Give its path, or its path from the private folder on.", retry=next_call("get_build"))
    return path


def played(build: str, loadout: str, work):
    """Opens the build in Path of Building and gives work(pob, info, file, loadout)."""
    file = file_of(build)
    from pob_headless import Pob, PobError
    try:
        with Pob(timeout=SECONDS) as pob:
            info, have = pob.load(file), pob.loadouts()
            if loadout and loadout not in have:
                raise Problem("not_found", f"The build has no loadout '{loadout}'.", choices=have, all_choices=True)
            return work(pob, pob.loadout(loadout) if loadout else info, file, loadout or None)
    except PobError as e:
        raise Problem("unavailable", f"Path of Building could not work it out: {e}") from None
    except (ValueError, KeyError) as e:
        raise Problem("invalid", f"This build can't be played out: {e}") from None


def sources(file: Path) -> list[dict]:
    return [source("Path of Building", "calculated", file.name, tracked_version(), "calculated"), RULES()]


RULES = lambda: source("fight rules (schema/fights.sql)", "data", "db/game.sqlite", tracked_version(), "likely")  # noqa: E731
PLANS = lambda: source("fight_plan (what was saved)", "ledger", "db/records.sqlite", tracked_version(), "confirmed")  # noqa: E731
A_MODEL = warn("pob_not_game", "This is a model of a fight from PoB's numbers, not a recording. Pass on what it assumes.")


def plan_with(file: Path, loadout: str | None, **asked) -> dict:
    import fight_rows
    return {**fight_rows.plan_of(file, loadout), **{k: v for k, v in asked.items() if v not in (None, "")}}


def simulate_fight(build: str, loadout: str = "", boss: str = "giga-juice", seconds: float = 0, cycle: str = "", counts: str = "", monster: str = "", level: int = 0) -> Answer:
    import fights

    def work(pob, info, file, name):
        return fights.against(pob, info, plan_with(file, name, cycle=cycle, counts=counts), boss, seconds, monster=monster, level=level), file
    r, file = played(build, loadout, work)
    rounded = lambda d: {k: round(v, 2) if abs(v) < 1000 else round(v) for k, v in d.items() if v}  # noqa: E731
    likely = r["cases"]["likely"]
    data = {"presses": r["how"], "against": r["against"], "average_dps": round(likely["dps"]), "low": round(r["cases"]["low"]["dps"]), "high": round(r["cases"]["high"]["dps"]), "pob_dps": round(r["pob_dps"]), "pob_leaves_out": r["pob_leaves_out"],
            "kill_seconds": round(likely["time_s"], 1) if r["boss_life"] and likely["killed"] == 1 else None, "one_fight_in_ten_below": round(likely["low_luck"]), "one_in_ten_above": round(likely["high_luck"]),
            "dps_by": rounded(likely["dps_by"]), "hits_a_second": rounded(likely["hits_ps"]), "set_off_a_second": rounded(likely["uses_ps"]), "share_of_time_on_the_boss": rounded(likely["up"]),
            "assumed": r["assumed"], "left_out": r["left_out"], "fights": r["fights"], "seed": r["seed"]}
    return Answer(data, sources(file), [A_MODEL])


def simulate_mana(build: str, loadout: str = "", boss: str = "giga-juice", cycle: str = "", extra_mana: float = 0) -> Answer:
    import juice_boss
    import mana_fight

    def work(pob, info, file, name):
        b = juice_boss.build_boss(juice_boss.PRESETS[boss], "expected")
        t = juice_boss.live_ttk(pob, info, b)
        if not t:
            raise ValueError("PoB gives this loadout no damage")
        return mana_fight.fight(pob, info, b, t, plan_with(file, name, cycle=cycle, extra_mana=extra_mana)), file
    r, file = played(build, loadout, work)
    return Answer({"presses": r.pop("how"), "lasts": r.pop("lasts"), "against": boss, **{{"clear": "the_fight", "free": "with_endless_mana", "unpressed": "without_a_pressed_flask", "caught": "caught_in_a_mana_drain"}.get(k, k): v for k, v in r.items()}},
                  sources(file), [A_MODEL])


def simulate_charges(build: str, loadout: str = "", cycle: str = "", count: list[str] | None = None) -> Answer:
    import ailments
    import charge_budget

    def work(pob, info, file, name):
        told = plan_with(file, name, cycle=cycle).get("cycle") or info["context"]["main_skill"]
        return charge_budget.budget(pob, info, told, count or [], ailments.on_boss(pob, info)["enemy"]), file
    r, file = played(build, loadout, work)
    text, fine = charge_budget.report(r)
    return Answer({"enough": fine, "a_round_takes_seconds": round(r["seconds"], 2), "report": [x for x in text.splitlines() if x.strip()]}, sources(file), [A_MODEL])


def simulate_pack_clear(build: str, loadout: str = "", skill: str = "", add: list[str] | None = None, leave_out: list[str] | None = None) -> Answer:
    import pack_clear

    def work(pob, info, file, name):
        return pack_clear.measure(pob, info, skill, add or (), leave_out or ()), file
    r, file = played(build, loadout, work)
    short = lambda v: round(v, 2) if isinstance(v, float) else {k: round(x, 2) for k, x in v.items()} if isinstance(v, dict) else v  # noqa: E731
    return Answer({"compare_only": "the screen of packs is our estimate, the same for every build", **{k: short(v) for k, v in r.items()}}, sources(file), [A_MODEL])


def get_fight_rules(skill: str = "") -> Answer:
    import fight_rows
    named = lambda r: skill.lower() in f"{r.get('name', '')} {r.get('gem', '')} {r.get('line', '')}".lower().replace("-", " ")  # noqa: E731
    ids = () if skill else ("pob_id", "gem", "game_version", "source", "why")   # all rules at once have to fit one answer: name a skill for the rest
    keep = lambda t: [{k: v for k, v in r.items() if v not in (None, "") and k not in ids} for r in fight_rows._table(t) if not skill or named(r)]  # noqa: E731
    found = {"hits_on_one_target": keep("fight_hit"), "triggers": keep("fight_trigger"), "echoes": keep("fight_echo"), "stages": keep("fight_stage"), "releases": keep("fight_release"), "compounds": keep("fight_compound"), "bursts": keep("pack_burst"), "lines": keep("fight_line"), "assumptions": [] if skill else fight_rows._table("fight_setting")}
    if not any(found.values()):
        raise Problem("not_found", f"No rule names '{skill}': a simulation counts its hits as PoB does, once each.", retry=next_call("get_fight_rules"))
    return Answer(found, [RULES()], budget=20000)


def get_fight_plan(build: str) -> Answer:
    import fight_rows
    file = file_of(build)
    found = {name: {k: v for k, v in r.items() if k in (*fight_rows.PLAN, "why") and v not in (None, "")} for name, r in fight_rows.plans(file).items()}
    return Answer({"build": file.name, "plans": found}, [PLANS()], [] if found else [warn("partial_data", "No plan is saved: the main skill is used all the time.")])


def save_fight_plan(build: str, cycle: str, why: str, loadout: str = "*", extra_mana: float = 0, ramp: str = "", ramp_from: float = 0, ramp_to: float = 0, ramp_seconds: float = 0,
                    counts: str = "", check_only: bool = False) -> Answer:
    import fight_rows
    import mana_fight
    file = file_of(build)
    if wrong := [x for x in cycle.split(",") if not mana_fight.STEP.match(x.strip())]:
        raise Problem("invalid", f"These steps of the cycle can't be read: {', '.join(wrong)}. A step is <skill>*<times>@<seconds>=<mana>+<mana back>, all but the skill optional.")
    plan = {"cycle": cycle, "extra_mana": extra_mana or None, "counts": counts}
    if ramp:
        plan |= {"ramp": ramp, "ramp_from": ramp_from, "ramp_to": ramp_to, "ramp_seconds": ramp_seconds}
    if not check_only:
        fight_rows.save_plan(file, loadout, plan, why)
    return Answer({"saved": not check_only, "build": file.name, "loadout": loadout, "plan": {k: v for k, v in plan.items() if v not in (None, "")}, "why": why}, [PLANS()])


def schema(required: list[str], **props) -> dict:
    return {"type": "object", "additionalProperties": False, "required": required, "properties": props}


BUILD = {"type": "string", "description": "path of the PoB build file, or its path from the private folder on"}
LOADOUT = {"type": "string", "description": "the loadout's name. Leave out for the one the file opens at"}
BOSS = {"type": "string", "description": "how juiced the boss is; giga-juice is the hardest", "enum": BOSSES, "default": "giga-juice"}
CYCLE = {"type": "string", "description": "what is pressed, over and over, such as \"Perforate, Cyclone@4\": <skill>*<times>@<seconds one use lasts>=<mana it costs>+<mana it gives back>; \"keep Tornado*3\" is pressed only when fewer than 3 still lie there. "
                                          "Leave out for the saved plan, or else the main skill all the time"}

TOOLS = [
    Tool("simulate_fight", "Average damage of a build over a boss fight, played hit by hit for what PoB can't count: triggers, explosions, bleeds, poisons, Haemocrystals, afterimages and other echoes of a Strike, delayed hits and several hits on one target. "
                           "Same build, same answer. Gives a range where a hit rate isn't known, and everything it assumed.",
         schema(["build"], build=BUILD, loadout=LOADOUT, boss=BOSS, seconds={"type": "integer", "description": "judge a fight of this length instead of a boss's life", "minimum": 0, "maximum": 300, "default": 0}, cycle=CYCLE,
                monster={"type": "string", "description": "a boss of the game by name instead, without map modifiers: for a campaign stage"}, level={"type": "integer", "description": "the level to fight that monster at. Leave out for where you first meet it", "minimum": 0, "maximum": 100, "default": 0},
                counts={"type": "string", "description": "parts of skills to count that PoB hasn't picked, such as \"Comet: Fire-Infused\"; left_out names them. \"Vivid Stampede@2.5\" gives the hits a second of a triggered skill PoB has no rate for"}),
         simulate_fight, ({"build": EXAMPLE, "loadout": "Endgame (lvl 90)", "seconds": 10},)),
    Tool("simulate_mana", "Whether mana, and life paid as a cost, lasts a whole boss fight, use by use, with and without a flask you press and when caught in a mana drain.",
         schema(["build"], build=BUILD, loadout=LOADOUT, boss=BOSS, cycle=CYCLE, extra_mana={"type": "integer", "description": "mana a second PoB leaves out", "default": 0}),
         simulate_mana, ({"build": EXAMPLE, "loadout": "Endgame (lvl 90)", "boss": "no-juice"},)),
    Tool("simulate_charges", "How many Power, Frenzy, Endurance and flask charges each use of a cycle finds on a boss, and whether every spender gets what it wants.",
         schema(["build"], build=BUILD, loadout=LOADOUT, cycle=CYCLE, count={"type": "array", "description": "sources to count although they wait for something the cycle doesn't show", "items": {"type": "string", "description": "name of the gem, item or passive"}}),
         simulate_charges, ({"build": EXAMPLE, "loadout": "Endgame (lvl 90)"},)),
    Tool("simulate_pack_clear", "How fast a build clears a screen of packs with one skill: packs a second, uses, how many monsters die for each use, and what kills them. Counts area, poison that kills on its own, and what spreads or explodes on a kill (get_fight_rules lists them under bursts).",
         schema(["build"], build=BUILD, loadout=LOADOUT, skill={"type": "string", "description": "the skill pressed. Leave out for the main skill"},
                add={"type": "array", "description": "spreads or explosions to count although the build doesn't have them, such as \"Bursting Plague\"", "items": {"type": "string", "description": "its name"}},
                leave_out={"type": "array", "description": "those of the build to leave out", "items": {"type": "string", "description": "its name"}}),
         simulate_pack_clear, ({"build": EXAMPLE, "loadout": "Endgame (lvl 90)"},)),
    Tool("get_fight_rules", "What the simulations assume beside PoB: how often a skill hits one target, what sets off a triggered skill and how often, what echoes a Strike, which lines change Bleeding and Poison, each with its basis and source.",
         schema([], skill={"type": "string", "description": "part of a skill's or line's name. Leave out for everything"}), get_fight_rules, ({"skill": "haemocrystals"}, {})),
    Tool("get_fight_plan", "How a saved build is played on a boss: what is pressed over and over, mana PoB leaves out, and what builds up.", schema(["build"], build=BUILD), get_fight_plan, ({"build": EXAMPLE},)),
    Tool("save_fight_plan", "Save how a build is played on a boss. Every simulation and the final build check read it. The newest one counts.",
         schema(["build", "cycle", "why"], build=BUILD, cycle=CYCLE, why={"type": "string", "description": "where the times and costs come from"},
                loadout={"type": "string", "description": "the loadout it is for, * for all of them", "default": "*"}, extra_mana={"type": "integer", "description": "mana a second PoB leaves out", "default": 0},
                ramp={"type": "string", "description": "a PoB setting that builds up in the fight, such as multiplierRage"}, ramp_from={"type": "integer", "description": "its value at the start", "default": 0},
                ramp_to={"type": "integer", "description": "its value in the end", "default": 0}, ramp_seconds={"type": "integer", "description": "how long that takes", "minimum": 0, "default": 0},
                counts={"type": "string", "description": "parts of skills to count that PoB hasn't picked, with @ the hits a second of what PoB has no rate for"}, check_only={"type": "boolean", "description": "say what would be saved and save nothing", "default": False}),
         save_fight_plan, ({"build": EXAMPLE, "cycle": "Spark", "why": "an example", "check_only": True},)),
]
