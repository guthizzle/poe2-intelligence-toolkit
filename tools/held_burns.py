"""A skill held down whose Ignites from one use Compound (Flame Breath), played against a boss that makes you let go of it. Used by fights.py; no command of its own.

Each hit of one use Ignites: the Ignite on the target is removed and the new one is as strong as all of that use together [keyword/compounding-ignite]. PoB counts one Ignite of one hit.
The next use starts a new one; the strongest burn on the target deals its damage [mechanics/ignite].
You hold the skill for `fight_compound`.holds_s and then leave it for rests_s, or hold it until the boss makes you dodge: at random, once in `dodge_every_*` seconds on average, never before
the shortest time a use lasts. The cooldown runs from the start of a use. After free_s a use eats Rage, and none comes in before it ends: what a hit and its
Ignite deal follows the Rage you have, and it comes back between two uses. A build that regenerates none lets go when the free time is over. Pure: no PoB, no files.
"""
from __future__ import annotations

import random

STEP = 0.05     # seconds


def played(use: dict, rage: dict | None) -> dict:
    """The row as this build plays it: without Rage that comes back by itself it never holds on past the free time."""
    return use if rage and rage["back"] > 0 else {**use, "holds_s": use["free_s"], "rests_s": 0.0}


def period(use: dict, cooldown: float) -> float:
    """Seconds from one use to the next when nothing makes you let go sooner."""
    return max(cooldown, use["holds_s"] + use["rests_s"])


def play(hit: float, burn: float, rate: float, lasts: float, cooldown: float, use: dict, *, every: float, takes: float, seconds: float, life: float = 0.0, rage: dict | None = None, seed: str = "1") -> dict:
    """One fight. rage: {max, back a second, without: the share of the damage that is left at none}. hit: the average damage of a hit; burn: damage a second of the Ignite one hit leaves; rate: hits a second that land; lasts: seconds of an Ignite; use: a row of fight_compound."""
    rng, t, began, free, count = random.Random(seed), 0.0, None, 0.0, 0.0
    dodge = rng.expovariate(1 / every)
    now = before = (0.0, 0.0)        # a burn: (damage a second, when it ends): of this use, and of the one before
    hits = burned = held = lit = 0.0
    have = low = rage["max"] if rage else 0.0
    while t < seconds and not (life and hits + burned >= life):
        if began is None and t >= free:
            began, count, before, now = t, 0.0, now if now[1] > t else before, (0.0, 0.0)
        strong = 1 - (1 - rage["without"]) * (1 - have / rage["max"]) if rage else 1.0
        if began is None and rage:
            have = min(rage["max"], have + rage["back"] * STEP)
        if began is not None:
            age = t - began
            if rage and age > use["free_s"]:
                have = max(0.0, have - (use["rage_ps"] + rage.get("dearer", 0.0)) * STEP)
                low = min(low, have)
            if age >= use["wind_up"] / rate:
                count += rate * STEP
                hits += strong * hit * rate * STEP
                now = strong * burn * count, t + lasts
            held += STEP
            full = age >= use["holds_s"] or rage and have <= 0
            if full or t >= dodge and age >= use["least_s"]:
                free, began = max(began + cooldown, t + (takes if t >= dodge else 0.0), t + (use["rests_s"] if full else 0.0)), None
        if t >= dodge and began is None:
            dodge = t + rng.expovariate(1 / every)
        strongest = max(now[0] if now[1] > t else 0.0, before[0] if before[1] > t else 0.0)
        burned += strongest * STEP
        lit += STEP * (strongest > 0)
        t += STEP
    return {"time_s": t, "hits": hits, "burned": burned, "killed": bool(life) and hits + burned >= life, "held": held, "lit": lit, "rage": low}


def fights(row: dict, use: dict, *, every: float, takes: float, seconds: float, life: float, n: int, seed: int, lands: float = 1.0, rage: dict | None = None) -> dict:
    """n fights of a row of Pob.parts, in the shape of fight_play.fights."""
    use = played(use, rage)
    crit, burn = row["crit"] / 100, row["ailments"]["ignite"]
    rate = row["hits_ps"] * lands       # PoB has the misses in the damage of a hit, and an Attack that misses leaves no Ignite
    hit = row["plain"] * (1 - crit) + row["crit_hit"] * crit
    hit /= lands
    each = (burn["plain"] * burn["on_hit"] / 100 * (1 - crit) + burn["crit"] * burn["on_crit"] / 100 * crit)
    all_ = [play(hit, each, rate, burn["seconds"], row["cooldown"], use, every=every, takes=takes, seconds=seconds, life=life, rage=rage, seed=f"{seed}.{i}") for i in range(n)]
    time = sum(f["time_s"] for f in all_)
    luck = sorted((f["hits"] + f["burned"]) / f["time_s"] for f in all_)
    return {"dps": sum(f["hits"] + f["burned"] for f in all_) / time, "low_luck": luck[int(0.1 * n)], "high_luck": luck[min(n - 1, int(0.9 * n))], "time_s": time / n, "killed": sum(f["killed"] for f in all_) / n,
            "dps_by": {row["name"]: sum(f["hits"] for f in all_) / time, "ignite": sum(f["burned"] for f in all_) / time}, "hits_ps": {row["name"]: row["hits_ps"] * sum(f["held"] for f in all_) / time},
            "uses_ps": {}, **({"lowest_rage": min(f["rage"] for f in all_)} if rage else {}), "up": {"ignite": sum(f["lit"] for f in all_) / time}}
