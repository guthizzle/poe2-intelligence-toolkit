"""A screen of packs cleared in time: use by use, with area, poison that kills on its own, and what spreads or explodes on a kill. No PoB and no facts:
pack_clear.py brings the numbers, schema/fights.sql the assumptions. Everything stands still but you."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

TICK = 0.05
IGNITE, IGNITE_S = 0.2, 5.0          # share of the fire damage a second, seconds [mechanics/ignite]
OVERKILL = 0.2                       # share of its maximum Life a kill must go over for Herald of Ash [gem/herald-of-ash]
WILD = 0.5                           # seconds beside a burning enemy before Wildfire spreads to it [gem/wildfire]


@dataclass(slots=True)
class Skill:
    """What you press. A target is a monster within `radius` of the one you aim at, or `targets` of the nearest without a radius."""
    seconds: float
    hit: float
    crit_hit: float
    crit: float                      # share
    hits: float = 1.0                # on each target, one use
    radius: float = 0.0
    targets: int = 1
    reach: float = 2.0
    lo: float = 1.0
    hi: float = 1.0
    poison: float = 0.0              # a second, one application
    poison_crit: float = 0.0
    poison_chance: float = 0.0
    poison_crit_chance: float = 0.0
    poison_s: float = 0.0
    poison_most: int = 0             # 0: no limit
    necrotic: bool = False           # doesn't spread
    first: int = 0                   # uses on an enemy without your poison that only poison it
    extra: float = 0.0               # chance of one more area on another enemy at least `extra_gap` away
    extra_gap: float = 2.0
    line: float = 0.0                # metres of a line in front of you, instead of an area around the target
    half: float = 0.0                # half its width
    lines: float = 1.0               # how many at once; a part of one is the chance of one more
    fan: float = 0.0                 # degrees between two of them: the first at the target, the others to its sides in turn
    walking: bool = False            # used on the way, centred on you
    splash: float = 0.0              # around each target of a Strike or a line, metres
    grows: float = 0.0               # more area for each kill, share
    grows_most: float = 0.0


@dataclass(slots=True)
class Burst:
    """What a dying enemy does to those around it."""
    name: str
    does: str                        # explode: a share of its life; plague: the poison damage it took, up to that share; spread: its poisons; burn: an ignite from a share of the hit's Overkill
    chance: float
    radius: float
    share: float = 0.0
    most: int = 0                    # enemies a spread reaches
    needs: str = ""                  # poison, regular poison, hit (killed by the hit itself)
    grows: float = 0.0               # plague: more area at full plague, share
    wild: float = 0.0                # burn: metres an ignite jumps to the next enemy after WILD seconds, 0 without Wildfire


@dataclass(slots=True)
class Store:
    """What fills up from the poison you deal and is let go around you once it is full (Plague Bearer)."""
    name: str
    share: float                     # of the poison damage a second
    most: float
    hit: float                       # when full
    radius: float                    # when full
    seconds: float                   # to let it go
    poison: float = 0.0              # a second, Necrotic, on everyone it hits; it never fills the store again
    poison_s: float = 0.0


@dataclass(slots=True)
class Monster:
    x: float
    y: float
    life: float
    full: float
    pack: int
    poisons: list = field(default_factory=list)      # [damage a second, end, regular, fills a store]
    took: float = 0.0                # poison damage taken
    alive: bool = True
    burn: tuple = ()                 # damage a second, end, since, metres it jumps, whose it is


def doomed(m: Monster, t: float, most: int) -> bool:
    """Whether the poisons on it kill it without another hit."""
    rows = sorted((p for p in m.poisons if p[1] > t), reverse=True)
    burnt = m.burn[0] * max(0.0, m.burn[1] - t) if m.burn else 0.0
    return burnt + sum(p[0] * (p[1] - t) for p in (rows[:most] if most else rows)) >= m.life


def screen(rng: random.Random, *, packs: int, size: int, spread: float, magic: float, magic_life: float, life: float, wide: float, high: float) -> list[Monster]:
    out = []
    for k in range(packs):
        x, y = rng.uniform(2, wide - 2), rng.uniform(2, high - 2)
        for _ in range(size):
            full = life * (magic_life if rng.random() < magic else 1.0)
            out.append(Monster(x + rng.gauss(0, spread), y + rng.gauss(0, spread), full, full, k))
    return out


def clear(skill: Skill, bursts: list[Burst], monsters: list[Monster], *, speed: float, high: float, seed: int | str, store: Store | None = None, held: float = 0.0, body: float = 0.3, longest: float = 60.0) -> dict:
    """Clears these monsters from the left edge. {"seconds" until all are dead, "busy" until nothing needs another use, "uses", "first": share dead or dying
    after the first use that hits, "let_go": how often the store was, "held": what is in it at the end, "by": kills by hit, poison, and each burst}."""
    rng = random.Random(seed)
    x, y, t, ready, uses, kills, struck = 0.0, high / 2, 0.0, 0.0, 0, 0, False
    busy = first = None
    let_go = 0
    by: dict[str, int] = {}
    left = len(monsters)

    def near(cx, cy, r):
        return [m for m in monsters if m.alive and math.hypot(m.x - cx, m.y - cy) <= r + body]

    def poison(m, dps, end, regular, fills=True):
        m.poisons.append([dps, end, regular, fills])

    def light(m, dps, end, wild, name):
        if not m.burn or m.burn[1] <= t or m.burn[0] < dps:
            m.burn = (dps, end, t, wild, name)

    def die(m, how):
        nonlocal left, kills
        m.alive = False
        left -= 1
        kills += 1
        by[how] = by.get(how, 0) + 1
        on = [p for p in m.poisons if p[1] > t]
        for b in bursts:
            if b.needs == "poison" and not on or b.needs == "regular poison" and not any(p[2] for p in on) or b.needs == "hit" and how != "hit" or rng.random() >= b.chance:
                continue
            if b.does == "spread":
                around = sorted(near(m.x, m.y, b.radius), key=lambda o: math.hypot(o.x - m.x, o.y - m.y))
                for o in around[:b.most]:
                    for p in on:
                        if p[2]:
                            poison(o, *p)
                continue
            if b.does == "burn":
                if -m.life >= OVERKILL * m.full:
                    for o in near(m.x, m.y, b.radius):
                        light(o, -m.life * b.share * IGNITE, t + IGNITE_S, b.wild, b.name)
                continue
            size = b.share * m.full
            radius = b.radius
            if b.does == "plague":
                share = min(m.took, size) / size if size else 0.0
                size, radius = size * share, radius * math.sqrt(1 + b.grows * share)
            for o in near(m.x, m.y, radius):
                hurt(o, size, b.name)

    def hurt(m, damage, how):
        if m.alive:
            m.life -= damage
            if m.life <= 0:
                die(m, how)

    def ahead(cx, cy, n=int(skill.lines)):
        """Who stands on one of n lines from you, each once however many lines cross under it."""
        to = math.atan2(cy - y, cx - x)
        ways = [to + math.radians(skill.fan) * ((k + 1) // 2) * (1 if k % 2 else -1) for k in range(n)]
        ways = [(math.cos(w), math.sin(w)) for w in ways]
        return [m for m in monsters if m.alive and any(-body <= (m.x - x) * dx + (m.y - y) * dy <= skill.line + body and abs((m.x - x) * dy - (m.y - y) * dx) <= skill.half + body for dx, dy in ways)]

    def strike(cx, cy):
        grown = skill.radius * math.sqrt(1 + min(skill.grows_most, skill.grows * kills))
        found = ahead(cx, cy, int(skill.lines) + (skill.lines % 1 > 0 and rng.random() < skill.lines % 1)) if skill.line else near(cx, cy, grown) if skill.radius else sorted(near(cx, cy, skill.reach), key=lambda o: math.hypot(o.x - cx, o.y - cy))[:skill.targets]
        if skill.splash and found and (skill.line or not skill.radius):
            found = [*found, *(o for o in {id(o): o for m in found for o in near(m.x, m.y, skill.splash)}.values() if o not in found)]
        for m in found:
            for _ in range(int(skill.hits) + (rng.random() < skill.hits % 1)):
                crit = rng.random() < skill.crit
                if rng.random() < (skill.poison_crit_chance if crit else skill.poison_chance):
                    poison(m, skill.poison_crit if crit else skill.poison, t + skill.poison_s, not skill.necrotic)
                hurt(m, (skill.crit_hit if crit else skill.hit) * rng.uniform(skill.lo, skill.hi), "hit")

    def walk(to, stop=0.0):
        nonlocal x, y
        far = math.hypot(to.x - x, to.y - y)
        if far > stop:
            step = min(speed * TICK, far - stop)
            x, y = x + (to.x - x) * step / far, y + (to.y - y) * step / far

    met: dict[int, int] = {}          # uses spent on poisoning this one first
    while left and t < longest:
        if t >= ready - 1e-9:
            open_ = [m for m in monsters if m.alive and not doomed(m, t, skill.poison_most)]
            if first is None and struck:
                first = 1 - len(open_) / len(monsters)
            if not open_:
                busy = t if busy is None else busy
            else:
                busy = None
                aim = min(open_, key=lambda m: math.hypot(m.x - x, m.y - y))
                far = math.hypot(aim.x - x, aim.y - y)
                if store and held >= store.most and far <= store.radius + body:
                    held, let_go, uses, ready, struck = 0.0, let_go + 1, uses + 1, t + store.seconds, True
                    for m in near(x, y, store.radius):
                        poison(m, store.poison, t + store.poison_s, False, False)
                        hurt(m, store.hit, store.name)
                elif skill.walking:
                    if near(x, y, skill.radius):
                        uses, ready, struck = uses + 1, t + skill.seconds, True
                        strike(x, y)
                    walk(aim)
                elif far > skill.reach + body:
                    walk(aim, skill.reach)
                else:
                    if skill.line:
                        aim = max((m for m in open_ if math.hypot(m.x - x, m.y - y) <= skill.reach + body), key=lambda m: len(ahead(m.x, m.y)))
                    elif catches := skill.radius or skill.splash:      # aim where the most are caught
                        aim = max((m for m in open_ if math.hypot(m.x - x, m.y - y) <= skill.reach + body), key=lambda m: sum(math.hypot(m.x - o.x, m.y - o.y) <= catches + body for o in open_))
                    uses += 1
                    ready = t + skill.seconds
                    if met.get(id(aim), 0) < skill.first and not any(p[1] > t for p in aim.poisons):
                        met[id(aim)] = met.get(id(aim), 0) + 1
                        for m in {id(m): m for m in (aim, *(near(aim.x, aim.y, skill.splash) if skill.splash else ()))}.values():
                            poison(m, 0.0, t + skill.poison_s, not skill.necrotic)
                    else:
                        struck = True
                        strike(aim.x, aim.y)
                        if rng.random() < skill.extra:
                            others = [m for m in near(x, y, skill.reach + skill.extra_gap) if math.hypot(m.x - aim.x, m.y - aim.y) >= skill.extra_gap]
                            if others:
                                o = rng.choice(others)
                                strike(o.x, o.y)
        elif skill.walking and (coming := [m for m in monsters if m.alive and not doomed(m, t, skill.poison_most)]):
            walk(min(coming, key=lambda m: math.hypot(m.x - x, m.y - y)))
        t += TICK
        for m in [m for m in monsters if m.alive and m.burn and m.burn[1] > t]:
            if m.burn[3] and t - m.burn[2] >= WILD:
                for o in near(m.x, m.y, m.burn[3]):
                    if o is not m:
                        light(o, m.burn[0], m.burn[1], m.burn[3], m.burn[4])
            hurt(m, m.burn[0] * TICK, m.burn[4])
        for m in monsters:
            if not m.alive or not m.poisons:
                continue
            m.poisons = sorted((p for p in m.poisons if p[1] > t), reverse=True)
            work = m.poisons[:skill.poison_most] if skill.poison_most else m.poisons
            damage = TICK * sum(p[0] for p in work)
            if store:
                held = min(store.most, held + store.share * TICK * sum(p[0] for p in work if p[3]))
            m.took += damage
            hurt(m, damage, "poison")
    return {"seconds": t, "busy": busy if busy is not None else t, "uses": uses, "let_go": let_go, "first": first if first is not None else 1.0, "by": by, "left": left, "held": held}


def clears(skill: Skill, bursts: list[Burst], *, n: int, seed: int, speed: float, store: Store | None = None, **field_) -> dict:
    """The average of n screens."""
    wide, high = field_["wide"], field_["high"]
    runs = []
    for k in range(n):
        runs.append(clear(skill, bursts, screen(random.Random(f"{seed}.{k}"), **{**field_, "wide": wide, "high": high}), speed=speed, high=high, seed=f"{seed}.{k}", store=store, held=runs[-1]["held"] if runs else 0.0))
    mean = lambda key: sum(r[key] for r in runs) / n  # noqa: E731
    dead = sum(sum(r["by"].values()) for r in runs) or 1
    names = {k for r in runs for k in r["by"]}
    return {**{k: mean(k) for k in ("seconds", "busy", "uses", "let_go", "first", "left")}, "by": dict(sorted(((k, sum(r["by"].get(k, 0) for r in runs) / dead) for k in names), key=lambda x: -x[1])),
            "packs_ps": (field_["packs"] - mean("left") / field_["size"]) / mean("busy") if mean("busy") else 0.0}
