#!/usr/bin/env python3
"""How fast a build travels, in metres a second, read from its own Blink, dash and movement speed.

  python tools/map_speed.py <build.xml> [--loadout "<name>"] [--stop 0.5] [--skill "Spark"]

It walks 8 km: Blink or Rending Dash, whichever is faster, running in the gaps. Travel Skills share their cooldown (keyword/travel-skills),
so a build never gets both. The first number is travel alone the fastest way it has, dodge rolling included when it has no Blink: the
one a "10 m/s build" is judged by. The next two run and use the travel skill, and stop for every pack, one each 20 m and each 40 m, for as long as
tools/pack_clear.py says its main skill needs there (--skill for another, --stop for a time of your own). The final check (build_check.py) prints the first number for maps and endgame.

From Path of Building: cooldown, cast time, movement speed and the metres of one Blink, a Gemling's quality bonus included.
Not from it: running at 3.7 m/s before movement speed, Rending Dash's 9 m, and 0.09 s lost per skill, measured on Blink alone
(mechanics/map-speed, mechanics/blink-speed). Calculated, never timed in game: doors, corners and loot aren't in it.
The roll is dodge rolling without a pause, for a build without Blink: PoB's own formula, which assumes no gap between rolls, with the
distance and roll speed read from the worn items (a Gemling's Cast on Dodge quality isn't counted). A build with Rending Dash rolls
between its dashes when that is faster; a dash waiting for a roll to end isn't counted.
A search keeps such a speed with --hold "travel >= 10", in metres a second (tools/aims.py). The last line is that same line written out.
Shroud comes back on every kill, so it is ready again after each pack. --warp <metres> adds one Lightning Warp into each next pack.
It knows no other way to travel: for Stampede, Shield Charge or Rampage use the table in mechanics/map-speed. It says so
when the build has one.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pob_headless import Pob, PobError  # noqa: E402

RUN = 3.7           # metres a second with no movement speed (R-0340)
LAG = 0.09          # seconds lost per skill used (R-0386: 0.06 to 0.13 on Blink)
DASHES = {"Rending Dash": (9.0, False), "Shroud": (4.5, True)}   # metres (R-0355, gem/shroud), and whether a kill gives it back at once
WARP = "Lightning Warp"     # teleports into a marked enemy, as far as that one stands
OTHERS = {"Stampede", "Shield Charge", "Rampage", "Whirling Blades"}
STOP, PACKS = 0.5, (20, 40)
LENGTH = 8000
SPRINT = 0.5        # movement speed a sprint adds to everything else (mechanics/map-speed)
ROLL = 4.6          # metres of one dodge roll, one second long, before movement speed (R-0711)


def pace(move: float, jumps: list[tuple], every: float = 0, stop: float = 0, warp: tuple[float, float] = (0.0, 0.0)) -> float:
    """Metres a second. move: PoB's movement speed multiplier. jumps: (cooldown, time to use, metres, uses it can store: 1, whether a kill
    gives it back), the first one first. warp: (metres, time to use) of a teleport into the next pack, once a pack. Using one starts the cooldown of all, unless another use is stored; stored uses come back one after another."""
    t = x = 0.0
    pack = every or float("inf")
    ready = [0.0] * len(jumps)
    back = [[] for _ in jumps]     # when each spent use of a jump that stores several is there again
    while x < LENGTH:
        if x >= pack:
            t, pack = t + stop + LAG, pack + every
            for i, j in enumerate(jumps):
                if len(j) > 4 and j[4]:
                    ready[i], back[i] = t, []
            if warp[0]:
                t, x = t + warp[1] + LAG, x + min(warp[0], every)
            continue
        now = next((i for i, at in enumerate(ready) if t >= at - 1e-9), None)
        if now is not None:
            cooldown, use, metres, stored = (*jumps[now], 1)[:4]
            back[now] = [b for b in back[now] if b > t]
            back[now].append(max([t, *back[now]]) + max(cooldown, use) + LAG)
            ready = [max(t + use + LAG, back[now][0]) if i == now and len(back[now]) >= stored else t + use + LAG if i == now else t + max(cooldown, use) + LAG for i in range(len(jumps))]
            t, x = t + use + LAG, x + metres
            continue
        # run until a jump is ready or a pack is reached
        wait = min([at - t for at in ready] + [(min(pack, LENGTH) - x) / (RUN * move)])
        wait = max(wait, 1e-6)
        t, x = t + wait, x + RUN * move * wait
    return x / t


def travel(base: dict, skills: list[dict], groups: list[dict]) -> dict:
    """{"jumps": (name, cooldown, time to use, metres, stored uses, whether a kill gives it back), "warp": time to use, "others"} from PoB's numbers, Pob.costs() and Pob.gem_text()."""
    metres = {}
    for gem in (g for group in groups for g in group["gems"]):
        for line in gem["lines"]:
            if m := re.search(r"^Teleports ([\d.]+) metres", line):
                metres[gem["name"]] = float(m[1]), False
    jumps = []
    for name, (far, back) in [*metres.items(), *DASHES.items()]:
        row = next((s for s in skills if s["name"] == name and s["cooldown"] and s["cast"]), None)
        if row:
            jumps.append((name, row["cooldown"], row["cast"], far, max(1, int(row.get("stored") or 1)), back))
    return {"move": base["move"], "jumps": jumps, "warp": next((s["cast"] for s in skills if s["name"] == WARP and s["cast"]), 0.0), "others": sorted({s["name"] for s in skills} & OTHERS)}


def speeds(found: dict, stop: float = STOP, warp: float = 0.0) -> list[float]:
    """Travel alone, then with a pack every 20 and every 40 metres, each with the best single jump, since they share a cooldown.
    warp: metres of one Lightning Warp into the next pack."""
    ways = [[j[1:]] for j in found["jumps"]] or [[]]
    return [max(pace(found["move"], way, every, stop, (warp, found.get("warp", 0.0))) for way in ways) for every in (0, *PACKS)]


def roll(move: float, items: dict[str, str]) -> float:
    """Metres a second from dodge rolling without a pause (PoB, CalcTriggers.lua): distance x root(move) in 1 s / root(move x roll speed)."""
    text = "\n".join(dict(items).values())     # PoB gives an empty list when nothing is worn
    metres = ROLL + sum(float(m) for m in re.findall(r"\+([\d.]+) metres? to Dodge Roll distance$", text, re.M))
    faster = sum((float(a) + float(b or a)) / 2 for a, b in re.findall(r"([\d.]+)(?:[-\u2013\u2014]([\d.]+)\))?% faster Dodge Roll", text))   # a range counts at its middle
    return metres * move * math.sqrt(1 + faster / 100)


def sprint(move: float) -> float:
    """Metres a second sprinting, which any skill or a heavy hit ends (mechanics/map-speed)."""
    return RUN * (move + SPRINT)


def rolls(found: dict) -> bool:
    return not any(name.startswith("Blink") for name, *_ in found["jumps"])


def fastest(found: dict, items: dict[str, str]) -> tuple[float, str]:
    """(metres a second, how) of the quickest way from pack to pack: running with its travel skill, or dodge rolling, which Blink takes
    the place of. Sprinting isn't one: any skill ends it."""
    ways = [(speeds(found)[0], said(found))]
    if rolls(found):
        rolling = roll(found["move"], items)
        ways.append((rolling, "dodge rolling without a pause (PoB's formula)"))
        if found["jumps"]:   # both in turn: rolls while the dash cools down
            ways.append((speeds({**found, "move": rolling / RUN})[0], f"{said({**found, 'move': rolling / RUN}).replace('running between', 'dodge rolling between')} (PoB's formula)"))
    return max(ways)


def as_formula(found: dict) -> str:
    """fastest() in the words of tools/formula.py, so that a search can keep it with --hold while movement speed, roll distance and cooldown change."""
    run = f"{RUN} * move"
    if rolls(found):
        run = f"max({RUN} * move, roll)"
    ways = [f"({far:g} + {run} * max([{name}].cooldown - [{name}].cast, 0)) / (max([{name}].cooldown, [{name}].cast) + {LAG})" for name, _, _, far, *_ in found["jumps"]]
    return f"max({', '.join([run, *ways])})" if ways else run


def said(found: dict) -> str:
    """How it travels, in words."""
    ways = [f"{name} {far:g} m every {max(cooldown, use) + LAG:.2f} s{f', {stored[0]} stored' if stored and stored[0] > 1 else ''}{', and again after each kill' if stored[1:] and stored[1] else ''}" for name, cooldown, use, far, *stored in found["jumps"]]
    return ", ".join([*ways, f"{'running' if not ways else 'running between'} at {RUN * found['move']:.1f} m/s"])


def stop_of(pob, info: dict, skill: str = "") -> tuple[float, str]:
    """(seconds you stand at a pack, how that is known): the presses pack_clear.py needs for one, walking left out."""
    import pack_clear
    try:
        r = pack_clear.measure(pob, info, skill)
    except ValueError:
        return STOP, "a guess: PoB has no damage for the skill"
    if r["left"] > 0.5:
        return STOP, f"a guess: {r['skill']} alone doesn't clear the test screen"
    return r["uses"] * r["use_s"] / r["packs"], f"{r['uses'] / r['packs']:.1f} uses of {r['skill']}, from tools/pack_clear.py on our own test screen"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--stop", type=float, help="seconds spent on each pack. Left out: what tools/pack_clear.py works out for the main skill")
    ap.add_argument("--skill", default="", help="the skill you clear with, for --stop")
    ap.add_argument("--warp", type=float, default=0.0, metavar="METRES", help="how far one Lightning Warp into the next pack takes you: that pack has to be marked and under the Cull threshold")
    a = ap.parse_args()
    try:
        with Pob() as pob:
            info = pob.load(a.build)
            info = pob.loadout(a.loadout) if a.loadout else info
            base = info["base"]
            found = travel(base, pob.costs(), pob.gem_text()["groups"])
            if a.warp and not found["warp"]:
                ap.error(f"this loadout has no {WARP}")
            items = pob.describe()["items"]
            stop, whence = (a.stop, "as you said") if a.stop is not None else stop_of(pob, info, a.skill)
    except (PobError, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    alone, near, far = speeds(found, stop, a.warp)
    best, how = fastest(found, items)
    print(f"{best:.1f} m/s travelling the fastest way it has (calculated, not timed in game): {how}")
    if best > alone:
        print(f"Without rolling: {alone:.1f} m/s, {said(found)}")
    print(f"With {stop:.2g} s for each pack ({whence}): {near:.1f} m/s with a pack every {PACKS[0]} m, {far:.1f} every {PACKS[1]} m")
    if found["warp"]:
        print(f"In those two one {WARP} a pack carries you {a.warp:g} m in {found['warp']:.2f} s" if a.warp else f"{WARP} isn't counted: --warp <metres> adds one into each next pack")
    if best <= alone:
        print(f"Dodge rolling without a pause: {roll(base['move'], items):.1f} m/s (PoB's formula, not timed in game). Blink takes the roll away")
    print(f"Sprinting: {sprint(base['move']):.1f} m/s, until a skill is used; a hit builds up Heavy Stun (mechanics/map-speed, not timed in game)")
    print(f"To keep it in a search: --hold \"{as_formula(found)} >= {math.floor(best * 10) / 10}\"")
    if found["others"]:
        print(f"Not counted: {', '.join(found['others'])}. If the build travels by it, use the table in mechanics/map-speed")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
