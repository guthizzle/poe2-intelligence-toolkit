"""The fights themselves (logic): what is pressed, hit, set off and left behind on one enemy, second by second.

Nothing here knows a skill, a build or a rule of the game: numbers come in as arguments, from PoB and from the rows tools/fight_rows.py reads,
and the same arguments with the same seed always give the same answer. tools/fights.py puts them together and is the one to run.

  fight(...)       one fight: hits, critical hits, Bleeding, Poison, Ignite and triggered skills against a boss's life or for a time
  fights(...)      many of them, with the average, the spread and what each part dealt
  press_times(...) when each use of a cycle starts, waiting for mana and life where they run short
  Pool, play_cycle, play_areas   whether mana (and life paid as a cost) lasts a fight, step by step
  play_round(...)  the average of a buff or an area over a round of several presses
  play_charges(...)  how many charges each use of a cycle finds
"""
from __future__ import annotations

import bisect
import heapq
import math
import random
from dataclasses import dataclass, field

STEP = 0.01   # seconds a pool moves at a time


# ---------------------------------------------------------------- damage
@dataclass(slots=True)
class Ailment:
    """One application: damage a second after an average plain and an average critical hit, the chances, how long, how many count (0: all)."""
    plain: float
    crit: float
    on_hit: float
    on_crit: float
    seconds: float
    most: int = 1


@dataclass(slots=True)
class Blow:
    """One part of a skill. It hits when `skill` is pressed, `each` times for one use and `speed` uses a second for as long as it is held, or by
    itself `rate` times a second, or only when a trigger sets it off."""
    name: str
    skill: str | None
    plain: float
    crit_hit: float = 0.0
    crit: float = 0.0                 # share of hits
    lo: float = 1.0                   # the smallest and the biggest roll of a hit, 1 is the average
    hi: float = 1.0
    lucky: float = 0.0                # share of hits that roll twice and keep the better
    lands: float = 1.0                # how many hits reach the target for each one PoB counts
    delay: float = 0.0
    again: float = 0.0                # seconds between hits of one use on the same target
    each: float = 0.0                 # hits of one use
    speed: float = 0.0                # uses a second
    rate: float = 0.0                 # hits a second of a skill nobody presses
    up: list = field(default_factory=list)   # with rate: (from when, share of it that lies there), as `lying` gives it. Empty: always all
    most: int = 0                     # uses that can lie there for `delay` at once: one beyond them does nothing (0: no limit)
    steady: float = 0.0               # damage over time PoB gives beside hits and ailments, all the time
    ailments: dict[str, Ailment] = field(default_factory=dict)
    let_go: float = 0.0               # seconds at the end of a use in which a held skill lets go: all its hits land then
    phys: float = 0.0                 # the Physical share of its damage, which Fully Broken Armour raises
    leaves: float = 0.0               # Impales a hit leaves, and the share of the hit that each stores
    stores: float = 0.0
    takes: float = 0.0                # Impales a hit takes out, the strongest first
    erupts: float = 0.0               # more of what is taken out, on a Poisoned target
    breaks: float = 0.0               # Armour a hit breaks


@dataclass(slots=True)
class Impales:
    """What holds for Impales and Armour Break on this enemy."""
    most: int                         # Impales it can hold
    armour: float = 0.0               # until it is Fully Broken; 0: it has none, or it is already counted as broken
    broken_s: float = 0.0             # how long that lasts; then the Armour is back
    broken_more: float = 0.0          # more Physical damage from hits meanwhile


@dataclass(slots=True)
class Trigger:
    """A skill that others set off."""
    name: str
    event: str                        # use, hit, crit, poison, ignite, hit bleeding, energy
    by: frozenset[str]                # names of the blows that can
    chance: float
    cooldown: float
    stored: int = 1
    delay: float = 0.0
    blow: int = -1                    # the Blow it deals, by place in the list
    hits: float = 1.0                 # PoB's hits of one trigger
    share: float = 0.0                # instead of a blow: this share of the bleed damage still to come, for each ball
    balls: int = 1
    balls_aggravated: int = 0
    most: int = 0                     # balls that can lie there at once
    lands: float = 1.0                # share of the balls that hit
    gains: dict[str, tuple[float, float]] = field(default_factory=dict)   # event "energy": what one use of each skill you press gives, and its uses a second
    cost: float = 0.0                 # Energy one trigger spends
    most_energy: float = 0.0          # Energy it can hold


@dataclass(slots=True)
class Change:
    """A line that changes Bleeding or Poison (fight_line)."""
    does: str
    event: str
    chance: float = 1.0
    age: float = 0.0
    seconds: float = 0.0
    size: float = 1.0                 # damage a second of what comes back, against what ran out


@dataclass(slots=True)
class Echo:
    """Copies of a use: more hits of the same skill, at the same moment, that deal `damage` of it."""
    name: str
    of: frozenset[str]                # the skills that echo
    copies: float
    damage: float
    after: str | None = None          # pressing this makes the next use echo, within `lasts` seconds. None: every use echoes
    lasts: float = 0.0
    needs: str | None = None          # a skill whose effect must be up: pressed at most `needs_s` seconds before
    needs_s: float = 0.0
    wait: float = 0.0                 # shortest time between two uses that echo


class Stack:
    """Every application of one ailment on the target, of which the strongest `most` count (0: all of them)."""

    def __init__(self, most: int, double: float = 1.0, keep: bool = False):
        self.most, self.double, self.keep = most, double, keep
        self.rows: list[list] = []      # [damage a second, end, aggravated, start]
        self.rate, self.dealt, self.up = 0.0, 0.0, 0.0

    def worth(self, r: list) -> float:
        return r[0] * self.double if r[2] else r[0]

    def add(self, r: list) -> None:
        if self.most and not self.keep:   # one that is weaker and ends sooner than `most` others can never count again
            me, left = self.worth(r), []
            for x in self.rows:
                if x[1] <= r[1] and self.worth(x) <= me and x[0] <= r[0]:
                    if self.most == 1:
                        continue
                    if sum(y[1] >= x[1] and y[0] >= x[0] and self.worth(y) >= self.worth(x) for y in self.rows if y is not x) + 1 >= self.most:
                        continue
                left.append(x)
            self.rows = left
        self.rows.append(r)
        self.count()

    def count(self) -> None:
        w = [self.worth(r) for r in self.rows]
        self.rate = 0.0 if not w else max(w) if self.most == 1 else sum(w) if not self.most or len(w) <= self.most else sum(heapq.nlargest(self.most, w))

    def next_end(self) -> float:
        return min((r[1] for r in self.rows), default=math.inf)

    def expire(self, t: float) -> list[list]:
        gone = [r for r in self.rows if r[1] <= t + 1e-9]
        if gone:
            self.rows = [r for r in self.rows if r[1] > t + 1e-9]
            self.count()
        return gone

    def left(self, t: float) -> float:
        """The most damage one of them still has to deal."""
        return max(((r[1] - t) * self.worth(r) for r in self.rows), default=0.0)


def _count(x: float, rng: random.Random) -> int:
    """2.4 is 2, and 3 in four of ten cases."""
    whole = int(x)
    return whole + (rng.random() < x - whole) if x != whole else whole


def fight(blows: list[Blow], triggers: list[Trigger], presses: list[tuple[float, float, str]], changes: list[Change] = (), *, life: float = 0.0,
          seconds: float = 0.0, double: float = 2.0, ramp: tuple[float, float] | None = None, seed: int | str = 1, echoes: list[Echo] = (),
          power: list[tuple[float, float]] = (), impales: Impales | None = None) -> dict:
    """One fight, until the boss's `life` is dealt or `seconds` have passed. presses: (start, how long the use lasts, skill).
    ramp: (share of the damage at the start, seconds until all of it), for what builds up. power: (from when, times the damage) one after
    another, as stage_times gives it. impales: None when nothing in the build leaves any. Returns the time, the damage, and what dealt it."""
    rng = random.Random(seed)
    always = any(c.does == "aggravate" and c.event == "bleed" for c in changes)
    on_hit = [c for c in changes if c.does == "aggravate" and c.event == "hit"]
    on_crit = [c for c in changes if c.does == "aggravate" and c.event == "crit"]
    back = [c for c in changes if c.does == "return"]
    single = any(c.does == "one at a time" for c in changes)
    most = {k: [b.ailments[k].most for b in blows if k in b.ailments] for k in ("bleed", "poison", "ignite")}
    stacks = {k: Stack(0 if 0 in m else max(m), double, keep=k == "poison" and bool(back)) for k, m in most.items() if m}
    if back and "poison" in stacks:
        stacks["necrotic"] = Stack(0)
    bleed = stacks.get("bleed")
    every = list(stacks.values())
    steady = sum(b.steady for b in blows)
    dealt = {b.name: 0.0 for b in blows} | {t.name: 0.0 for t in triggers} | {e.name: 0.0 for e in echoes} | ({"Impales taken out": 0.0} if impales else {})
    held, armour, broken_until = [], impales.armour if impales else 0.0, -math.inf   # damage each Impale stores
    hits = dict.fromkeys(dealt, 0)
    uses = {t.name: 0 for t in triggers}
    ready = [[t.stored, 0.0] for t in triggers]       # uses at hand, and since when the next one recovers
    woken, up, again = [[-math.inf] * len(echoes) for _ in range(3)]   # until when the next use echoes, until when what it needs is up, when it can again
    lying = [0] * len(blows)
    balls = [0] * len(triggers)
    energy, asked = [0.0] * len(triggers), [False] * len(triggers)   # held, and whether one already waits for the cooldown
    queue: list[tuple] = []
    n = total = now = 0.0
    n = 0

    def push(t: float, what: str, at: int, data=None) -> None:
        nonlocal n
        n += 1
        heapq.heappush(queue, (t, n, what, at, data))

    for start, lasts, skill in presses:
        push(start, "press", 0, (lasts, skill))
    for i, b in enumerate(blows):
        if b.rate > 0:
            push(1 / b.rate, "clock", i)

    def grown(t: float) -> float:
        now_at = power[max(0, bisect.bisect_right(power, (t, math.inf)) - 1)][1] if power else 1.0
        return now_at * (1.0 if not ramp or t >= ramp[1] else ramp[0] + (1 - ramp[0]) * t / ramp[1])

    def drift(until: float) -> bool:
        """Damage over time up to then. True when it kills the boss, with `now` at that moment."""
        nonlocal now, total
        while now < until:
            stop = min([until, *(s.next_end() for s in every)]) if every else until
            rate, dt = steady * grown(now) + sum(s.rate for s in every), max(0.0, stop - now)
            if life and rate > 0 and total + rate * dt >= life:
                dt = (life - total) / rate
                stop, until = now + dt, now
            total += rate * dt
            for s in every:
                s.dealt += s.rate * dt
                s.up += dt if s.rows else 0.0
            now = stop
            if life and total >= life * (1 - 1e-12):
                return True
            for k, s in stacks.items():
                gone = s.expire(now)
                if k == "poison" and back:
                    for r in gone:
                        for c in back:
                            if rng.random() < c.chance:
                                stacks["necrotic"].add([r[0] * c.size, now + c.seconds, False, now])
        return False

    def spend_use(i: int, t: float) -> bool:
        """Take a use of this trigger, when one is at hand."""
        x, have = triggers[i], ready[i]
        if x.cooldown <= 0:
            return True
        if have[0] < x.stored:
            back_now = min(x.stored - have[0], int((t - have[1]) / x.cooldown + 1e-9))
            have[0] += back_now
            have[1] += back_now * x.cooldown
        if have[0] <= 0:
            return False
        if have[0] == x.stored:
            have[1] = t
        have[0] -= 1
        return True

    def feed(i: int, t: float, gain: float) -> None:
        """Energy comes in, and whatever it pays for goes off as soon as the cooldown lets it."""
        x, b = triggers[i], blows[triggers[i].blow]
        energy[i] = min(x.most_energy, energy[i] + gain)
        while energy[i] >= x.cost - 1e-9:
            if not spend_use(i, t):
                if not asked[i]:
                    asked[i] = True
                    push(ready[i][1] + x.cooldown, "again", i)
                return
            energy[i] -= x.cost
            uses[x.name] += 1
            for k in range(_count(x.hits * b.lands, rng)):
                push(t + x.delay + b.delay + k * b.again, "hit", x.blow)

    def set_off(event: str, name: str, t: float) -> None:
        for i, x in enumerate(triggers):
            if x.event != event or name not in x.by or (x.chance < 1 and rng.random() >= x.chance) or not spend_use(i, t):
                continue
            uses[x.name] += 1
            if x.share:
                fly = x.balls + (x.balls_aggravated if bleed and any(r[2] for r in bleed.rows) else 0)
                fly = min(fly, x.most - balls[i]) if x.most else fly
                balls[i] += fly
                push(t + x.delay, "burst", i, fly)
            else:
                b = blows[x.blow]
                for k in range(_count(x.hits * b.lands, rng)):
                    push(t + x.delay + b.delay + k * b.again, "hit", x.blow)

    def copies_of(skill: str, t: float) -> list[Echo]:
        """What echoes this use, once for each copy."""
        out = []
        for i, e in enumerate(echoes):
            if skill == e.after:
                woken[i] = t + e.lasts
            if skill == e.needs:
                up[i] = t + e.needs_s
            if skill in e.of and t >= again[i] and (not e.after or t <= woken[i]) and (not e.needs or t <= up[i]):
                woken[i], again[i] = -math.inf, t + e.wait
                out += [e] * _count(e.copies, rng)
        return out

    def impale(b: Blow, size: float, t: float) -> float:
        """What the hit deals with broken Armour counted. It takes Impales out, or leaves some, and breaks Armour for the next one."""
        nonlocal total, armour, broken_until
        more = 1 + impales.broken_more if t < broken_until else 1.0
        if b.takes and held:
            out = 0.0
            for _ in range(min(len(held), _count(b.takes, rng))):
                out += held.pop()
                hits["Impales taken out"] += 1
            out *= (1 + b.erupts) * more
            total += out
            dealt["Impales taken out"] += out
        if b.leaves:
            for _ in range(min(impales.most - len(held), _count(b.leaves, rng))):
                bisect.insort(held, size * b.stores)
        if b.breaks and impales.armour and t >= broken_until:
            armour -= b.breaks
            if armour <= 0:
                armour, broken_until = impales.armour, t + impales.broken_s
        return size * (1 + b.phys * (more - 1))

    def strike(i: int, t: float, echo: Echo | None = None) -> bool:
        nonlocal total
        b, name, part = blows[i], echo.name if echo else blows[i].name, echo.damage if echo else 1.0
        crit = b.crit > 0 and rng.random() < b.crit
        roll = rng.random()
        if b.lucky and rng.random() < b.lucky:
            roll = max(roll, rng.random())
        size = part * (b.crit_hit if crit else b.plain) * (b.lo + (b.hi - b.lo) * roll) * grown(t)
        if impales:
            size = impale(b, size, t)
        total += size
        dealt[name] += size
        hits[name] += 1
        if life and total >= life:
            return True
        if bleed:
            if bleed.rows:
                set_off("hit bleeding", b.name, t)
            for c in (*on_hit, *(on_crit if crit else ())):
                if bleed.rows and (c.chance >= 1 or rng.random() < c.chance):
                    for r in bleed.rows:
                        r[2] = r[2] or t - r[3] >= c.age
                    bleed.count()
        for kind, a in b.ailments.items():
            if rng.random() < (a.on_crit if crit else a.on_hit) and not (single and kind == "poison" and stacks[kind].rows):
                stacks[kind].add([part * (a.crit if crit else a.plain) * (b.lo + (b.hi - b.lo) * roll) * grown(t), t + a.seconds, always and kind == "bleed", t])
                if kind != "bleed":
                    set_off(kind, b.name, t)
        set_off("hit", b.name, t)
        if crit:
            set_off("crit", b.name, t)
        return False

    end = seconds or (presses[-1][0] + presses[-1][1] if presses else 0.0)
    dead = False
    while queue and not dead:
        t, _, what, i, data = heapq.heappop(queue)
        if t > end:
            break
        if drift(t):
            dead = True
        elif what == "hit":
            dead = strike(i, t, data)
        elif what == "press":
            lasts, skill = data
            copies = copies_of(skill, t) if echoes else ()
            for j, x in enumerate(triggers):
                if skill in x.gains:
                    push(t + lasts, "feed", j, x.gains[skill][0] * max(1, int(x.gains[skill][1] * lasts + 0.25)))
            for j, b in enumerate(blows):
                if b.skill != skill:
                    continue
                if b.most:
                    push(t + lasts, "lay", j)
                else:
                    many = _count(b.each * max(1, int(b.speed * (lasts - b.let_go) + 0.25)), rng)   # held for longer than one use, it goes on
                    for k in range(many):
                        when = t + (lasts if b.let_go else lasts * (k + 1) / many) + b.delay
                        for m in range(_count(b.lands, rng)):
                            push(when + m * b.again, "hit", j)
                            for e in copies:
                                push(when + m * b.again, "hit", j, e)
                set_off("use", b.name, t)
        elif what == "feed":
            feed(i, t, data)
        elif what == "again":
            asked[i] = False
            feed(i, t, 0.0)
        elif what == "lay":
            if lying[i] < blows[i].most:
                lying[i] += 1
                push(t + blows[i].delay, "erupt", i)
        elif what == "erupt":
            lying[i] -= 1
            for _ in range(_count(blows[i].each * blows[i].lands, rng)):
                dead = dead or strike(i, t)
        elif what == "clock":
            push(t + 1 / blows[i].rate, "clock", i)
            if blows[i].up and rng.random() >= blows[i].up[bisect.bisect_right(blows[i].up, (t, math.inf)) - 1][1]:
                continue
            for m in range(_count(blows[i].lands, rng)):
                push(t + blows[i].delay + m * blows[i].again, "hit", i)
        elif what == "burst":
            balls[i] -= data
            x = triggers[i]
            landed = sum(rng.random() < x.lands for _ in range(data))
            size = x.share * bleed.left(t) if bleed else 0.0
            total += size * landed
            dealt[x.name] += size * landed
            hits[x.name] += landed
            dead = bool(life) and total >= life
    if not dead:
        dead = drift(end)
    return {"killed": dead, "time_s": now, "damage": total, "hits": hits, "uses": uses, "dealt": dealt | {k: s.dealt for k, s in stacks.items()} | ({"steady": max(0.0, total - sum(dealt.values()) - sum(s.dealt for s in every))} if steady else {}),
            "up": {k: s.up / now if now else 0.0 for k, s in stacks.items()}}


def fights(*args, n: int, seed: int = 1, **how) -> dict:
    """n fights with the seeds that follow from `seed`: average damage a second, its spread, the time, and shares and rates of each part."""
    all_ = [fight(*args, seed=f"{seed}.{i}", **how) for i in range(n)]
    time = sum(f["time_s"] for f in all_) or 1.0
    each = sorted(f["damage"] / f["time_s"] if f["time_s"] else 0.0 for f in all_)
    spread = lambda q: each[min(n - 1, int(q * n))]  # noqa: E731
    total = sum(f["damage"] for f in all_)
    rate = lambda what: {k: sum(f[what].get(k, 0) for f in all_) / time for k in all_[0][what]}  # noqa: E731
    return {"dps": total / time, "low_luck": spread(0.1), "high_luck": spread(0.9), "time_s": time / n, "killed": sum(f["killed"] for f in all_) / n,
            "dps_by": rate("dealt"), "hits_ps": rate("hits"), "uses_ps": rate("uses"), "up": {k: sum(f["up"][k] * f["time_s"] for f in all_) / time for k in all_[0]["up"]}}


def stage_times(presses: list[tuple[float, float, str]], spent: dict[str, float], *, skill: str, grows: str, step: float, every: float, lasts: float, factors: list[float],
                seconds: float) -> list[tuple[float, float]]:
    """(from when, times the damage) of a buff that gains stages: "time": one each `every` seconds; "mana spent": one for each `step` mana spent, at most one each
    `every` seconds. spent: mana of one use. It starts without stages at every press of `skill`; when that isn't pressed it is placed again as it ends."""
    pressed, top = any(p[2] == skill for p in presses), len(factors) - 1
    out, stage, begun, last, mana = [(0.0, factors[0])], 0, 0.0, 0.0, 0.0
    events = [(t, name) for t, _, name in presses] if grows == "mana spent" else [(k * every, "") for k in range(1, int(seconds / every) + 1)]
    if grows == "time":
        events = sorted([*events, *((t, name) for t, _, name in presses if name == skill)])
    for t, name in events:
        over = lasts and t - begun >= lasts
        if name == skill or over and not pressed:
            stage, mana, begun, last = 0, 0.0, t if name == skill else begun + lasts * int((t - begun) / lasts), t
            out.append((begun, factors[0]))
        elif over:
            if stage:
                out.append((begun + lasts, factors[0]))
            stage, mana = 0, 0.0
            continue
        mana += spent.get(name, 0.0) if name != skill else 0.0
        if stage < top and (grows == "time" and not name or grows == "mana spent" and mana >= step and t - last >= every):
            stage, last, mana = stage + 1, t, max(0.0, mana - step) if grows == "mana spent" else 0.0
            out.append((t, factors[stage]))
    return sorted(out, key=lambda x: x[0])


def press_times(cycle: list[dict], seconds: float, pool: "Pool | None" = None, life: "Pool | None" = None) -> list[tuple[float, float, str]]:
    """The uses of a cycle one after another, up to `seconds`, each waiting until its cost is there. cycle: as play_cycle takes it, with "skill"."""
    out, t, ready, presses = [], 0.0, {}, Presses(cycle)
    while t < seconds and cycle:
        step = presses.next(t, ready)
        if (gap := cooled(step, t, ready)) > 0:
            spend_time(gap, pool, life)
            t += gap
            if t >= seconds:
                break
        if pool or life:
            if not pay(step, pool, life, seconds):
                break
            t = (pool or life).t
            spend_time(step["seconds"], pool, life, (step["gain"] + step["leech"] * step["seconds"]))
        presses.used(step, t)
        if step["skill"]:
            out.append((t, step["seconds"], step["skill"]))
        t += step["seconds"]
    return out


# ---------------------------------------------------------------- mana, and life paid as a cost
class Pool:
    """A pool of mana, or of life that skills cost, through time. caught: from when to when a drain keeps it empty.
    struck: (share of the full pool a boss hit takes, seconds between hits), for a pool that takes the hits before life."""

    def __init__(self, size: float, gain: float, flask: dict | None = None, caught: tuple[float, float] = (0.0, 0.0), siphon: bool = False, refill_at: float = 0.9,
                 longest: float = 90.0, struck: tuple[float, float] = (0.0, 0.0)):
        self.size, self.gain, self.flask, self.refill_at, self.longest = size, gain, flask, refill_at, longest
        self.mana, self.t, self.low = size, 0.0, size
        self.charges, self.uses, self.left = (flask or {}).get("charges", 0), 0, 0.0
        self.caught = caught
        self.struck, self.next_hit, self.hits, self.past = struck, struck[1], 0, 0
        self.siphon = siphon
        self.first_dry, self.waited, self.held = None, 0.0, 0.0

    def pass_time(self, seconds: float, extra: float = 0.0) -> None:
        """extra: mana that comes back spread over these seconds."""
        n = max(1, round(seconds / STEP))
        h = seconds / n
        for _ in range(n):
            f = self.flask
            if self.siphon:
                self.charges = max(0.0, self.charges - h)          # 3 charges every 3 s
            if self.caught[0] <= self.t < self.caught[1]:
                self.mana = 0.0                                    # drained faster than anything refills, and nothing recovers
            else:
                if f and self.left <= 0 and self.size - self.mana >= f["mana"] * self.refill_at and self.charges >= f["per_use"]:
                    self.charges -= f["per_use"]
                    self.uses += 1
                    self.mana = min(self.size, self.mana + f["mana"] * f["instant"])
                    self.left = f["seconds"]
                over_time = f["mana"] * (1 - f["instant"]) / f["seconds"] if f and self.left > 0 else 0.0
                self.mana = min(self.size, self.mana + (self.gain + over_time) * h + extra / n)
                if self.mana >= self.size:
                    self.left = 0.0                                # a flask stops when the pool is full
            self.left -= h
            self.t += h
            if self.struck[0] and self.t >= self.next_hit - 1e-9:
                self.next_hit += self.struck[1]
                self.hits += 1
                self.past += self.mana < self.size * self.struck[0]    # the rest of this hit goes to life
                self.mana = max(0.0, self.mana - self.size * self.struck[0])
            self.low = min(self.low, self.mana)
            self.held += self.mana * h

    def pay(self, cost: float) -> bool:
        """Wait until the use can be paid, then pay it. False when that never happens."""
        return pay({"cost": cost}, self, None, self.longest)

    def wait(self) -> None:
        if self.first_dry is None:
            self.first_dry = self.t
        self.waited += STEP

    def take(self, cost: float) -> None:
        self.mana -= cost
        self.low = min(self.low, self.mana)

    def result(self, killed: bool) -> dict:
        return {"killed": killed, "time_s": round(self.t, 1), "first_dry_s": None if self.first_dry is None else round(self.first_dry, 1),
                "waited_s": round(self.waited, 1), "lowest_mana": round(self.low), "average_mana": round(self.held / self.t if self.t else self.size), "mana_left": round(self.mana), "flask_uses": self.uses,
                **({"boss_hits": self.hits, "hits_past_mana": self.past} if self.struck[0] else {})}


class Presses:
    """What is pressed next. Steps follow one another, over and over; one with "keep": n is pressed only when fewer than n of it still lie there (each "lasts"
    seconds), and before anything else. With nothing to do it waits, which is a step without a skill."""

    def __init__(self, cycle: list[dict]):
        self.kept, self.free, self.i = [s for s in cycle if s.get("keep")], [s for s in cycle if not s.get("keep")], 0
        self.ends: dict[str, list[float]] = {s["skill"]: [] for s in self.kept}

    def due(self, s: dict) -> float:
        """From when this kept skill has to be pressed so that no moment is without it."""
        ends = sorted(self.ends[s["skill"]], reverse=True)
        return ends[s["keep"] - 1] - s["seconds"] if len(ends) >= s["keep"] else 0.0

    def next(self, t: float, ready: dict[str, list[float]]) -> dict:
        if self.kept:
            back = lambda s: r[-s["stored"]] if s.get("cooldown") and len(r := ready.get(s["skill"], [])) >= s["stored"] else 0.0  # noqa: E731
            when = [max(self.due(s), back(s)) for s in self.kept]
            for s, at in zip(self.kept, when):
                if at <= t + 1e-9:
                    return s
            if not self.free:
                return {"skill": "", "seconds": max(STEP, min(when) - t), "cost": 0.0, "life": 0.0, "gain": 0.0, "leech": 0.0, "deals": False}
        self.i += 1
        return self.free[(self.i - 1) % len(self.free)]

    def used(self, s: dict, t: float) -> None:
        if s.get("keep"):
            self.ends[s["skill"]] = [e for e in self.ends[s["skill"]] if e > t] + [t + s["seconds"] + s["lasts"]]

    def deals(self, s: dict, t: float) -> bool:
        """Whether PoB's damage counts while this step runs: a kept damage skill deals it whatever is pressed, once all of it lies there."""
        own = [k for k in self.kept if k["deals"]]
        return all(sum(e > t for e in self.ends[k["skill"]]) >= k["keep"] for k in own) if own else s["deals"]


def unrolled(cycle: list[dict], seconds: float) -> list[dict]:
    """The steps as they are pressed over so long, for what only reads a plain list. A cycle that keeps nothing up stays as it is."""
    if not any(s.get("keep") for s in cycle):
        return cycle
    out, t, ready, presses = [], 0.0, {}, Presses(cycle)
    while t < seconds:
        s = presses.next(t, ready)
        t += cooled(s, t, ready)
        presses.used(s, t)
        t += s["seconds"]
        if s["skill"]:
            out.append(dict(s))
        elif out:
            out[-1]["seconds"] += s["seconds"]
    return out


def lying(presses: list[tuple[float, float, str]], skill: str, lasts: float, keep: int) -> list[tuple[float, float]]:
    """(from when, share of `keep` that lie there) of a skill that is kept up."""
    puts = [t + s for t, s, name in presses if name == skill]
    return [(0.0, 0.0), *((t, min(1.0, sum(p <= t < p + lasts for p in puts) / keep)) for t in sorted({*puts, *(p + lasts for p in puts)}))]


def cooled(step: dict, t: float, ready: dict[str, list[float]]) -> float:
    """How long a use still waits for its cooldown at t, and notes the use. ready: skill -> when each of its last uses came back.
    The cooldown starts when the use takes effect, "lands" seconds after it began."""
    if not step.get("cooldown"):
        return 0.0
    back = ready.setdefault(step["skill"], [])
    gap = max(0.0, back[-step["stored"]] - t) if len(back) >= step["stored"] else 0.0
    back.append(max(t + gap + step.get("lands", 0.0), back[-1] if back else 0.0) + step["cooldown"])
    return gap


def spend_time(seconds: float, pool: Pool | None, life: Pool | None, mana: float = 0.0) -> None:
    if pool:
        pool.pass_time(seconds, mana)
    if life:
        life.pass_time(seconds)


def pay(step: dict, pool: Pool | None, life: Pool | None, longest: float) -> bool:
    """Wait until both pools can pay for a use, then pay it: a point of life must stay. False when that never happens."""
    mana, blood = step["cost"] if pool else 0.0, step.get("life", 0.0) if life else 0.0
    while (short := bool(pool) and pool.mana < mana - 1e-9) or (blood and life.mana < blood + 1):
        (pool if short else life).wait()
        spend_time(STEP, pool, life)
        if (pool or life).t >= longest:
            return False
    if pool:
        pool.take(mana)
    if blood:
        life.take(blood)
    return True


def play_cycle(pool: Pool, cycle: list[dict], need_s: float, life: Pool | None = None) -> dict:
    """cycle: {"seconds", "cost", "life", "gain", "leech" (mana a second), "deals"}. need_s: seconds of PoB's full damage the boss takes."""
    done, ready, presses = 0.0, {}, Presses(cycle)

    def end(killed: bool) -> dict:
        return {**pool.result(killed), **({"life_waited_s": round(life.waited, 1), "lowest_life": round(life.low)} if life else {})}
    while pool.t < pool.longest:
        step = presses.next(pool.t, ready)
        if (gap := cooled(step, pool.t, ready)) > 0:
            spend_time(gap, pool, life)
        if not pay(step, pool, life, pool.longest):
            return end(False)
        presses.used(step, pool.t)
        part, deals = 1.0, presses.deals(step, pool.t)
        if deals and done + step["seconds"] >= need_s:
            part = (need_s - done) / step["seconds"]
        spend_time(step["seconds"] * part, pool, life, (step["gain"] + step["leech"] * step["seconds"]) * part)
        done += step["seconds"] * part if deals else 0
        if part < 1 or done >= need_s:
            return end(True)
    return end(False)


def play_areas(pool: Pool, main: dict, others: list[dict], need_s: float, delay: float, worth: float) -> dict:
    """Areas with a limit: two first, then the other curses, the rest, and from then on renew what is about to end.
    delay: seconds an area lies there before it works. worth: the share of full damage each further curse is worth."""
    lay = math.ceil(main["limit"] / main["areas"])
    todo = [main] * min(2, lay) + others + [main] * max(0, lay - 2)
    areas, up, done, busy = [], {c["name"]: 0.0 for c in others}, 0.0, 0.0
    first = max(0.0, 1 - worth * len(others))
    while pool.t < pool.longest:
        areas = [x for x in areas if x > pool.t]
        if pool.t >= busy:
            c = todo[0] if todo else next((c for c in others if up[c["name"]] < pool.t + 0.5), None)
            if c is None and (len(areas) < lay or min(areas) < pool.t + 0.5):
                c = main
            if c and pool.mana >= c["mana"]:
                pool.pay(c["mana"])
                busy = pool.t + 1 / c["speed"]
                if c is main:
                    areas = sorted(areas)[-(lay - 1):] if lay > 1 else []
                    areas.append(pool.t + c["duration"])
                else:
                    up[c["name"]] = pool.t + c["duration"]
                todo = todo[1:]
            elif c:
                pool.wait()
        live = sum(x - main["duration"] + delay <= pool.t for x in areas)
        cursed = sum(up[c["name"]] > pool.t and up[c["name"]] - c["duration"] + delay <= pool.t for c in others)
        pool.pass_time(STEP)
        done += STEP * min(1.0, live / lay) * (first + worth * cursed)
        if done >= need_s:
            return pool.result(True)
    return pool.result(False)


# ---------------------------------------------------------------- buffs and areas over a round, and charges
def play_round(presses: dict[str, dict], damage, mana: float, gain: float, fill=None, seconds: float = 60, idle: float = 0.25) -> float:
    """The average of `damage` over a round played for `seconds` from the first press.

    presses: what you press, the most urgent first: {"use": seconds it takes, "mana": 0, "lasts": how long it stays, "most": how
    many can be up (1), "cooldown": 0, "delay": seconds until it works (0), "early": renewed this long before it ends (0),
    "overlap": the old one stays until it ends when it is renewed}.
    Each is pressed when fewer than `most` are up, and waits when the mana is short.
    fill(up, spent): what to press when nothing needs renewing, or None to wait; without it you wait.
    damage(up, spent): the share of the peak. up: how many of each are up and working. spent: the mana spent since the oldest
    of each that is still up was pressed. gain: mana a second.
    One way to play is one guess, and a small change can upset its rhythm: let a rule take the best of a few (other `early`,
    `fill` or order), so that more of something good never looks worse."""
    laid: dict[str, list[tuple[float, float, float]]] = {p: [] for p in presses}   # (works from, ends, mana spent before it)
    ready = dict.fromkeys(presses, 0.0)
    now, pool, total, paid = 0.0, mana, 0.0, 0.0

    def seen() -> tuple[dict[str, int], dict[str, float]]:
        up = {p: sum(a <= now < b for a, b, _ in rows) for p, rows in laid.items()}
        return up, {p: max((paid - s for a, b, s in rows if a <= now < b), default=0.0) for p, rows in laid.items()}

    def on(until: float) -> None:
        """Time goes by: the damage changes only where something starts or ends."""
        nonlocal now, pool, total
        for x in sorted({x for rows in laid.values() for r in rows for x in r[:2] if now < x < until} | {until}):
            if now < seconds:
                total += (min(x, seconds) - now) * damage(*seen())
            pool, now = min(mana, pool + gain * (x - now)), x

    while now < seconds:
        pick = next((p for p, x in presses.items() if ready[p] <= now
                     and sum(b - x.get("early", 0) > now + x["use"] for _, b, _ in laid[p]) < x.get("most", 1)), None)
        pick = pick or (fill(*seen()) if fill else None)
        if not pick or ready[pick] > now:
            on(now + idle)
            continue
        x = presses[pick]
        price = x.get("mana", 0)
        if price > mana or price > pool and gain <= 0:
            on(seconds)   # it can never be pressed again
            break
        if price > pool:
            on(now + (price - pool) / gain)
        on(now + x["use"])
        pool, paid = pool - price, paid + price
        ready[pick] = now + x.get("cooldown", 0)
        live, most = sorted((r for r in laid[pick] if r[1] > now), key=lambda r: r[1]), max(1, int(x.get("most", 1)))
        # The only one of its kind goes on working while it is renewed, without a new delay.
        delay = 0 if most == 1 and not x.get("overlap") and live and live[-1][0] <= now else x.get("delay", 0)
        laid[pick] = [*(live if x.get("overlap") else live[max(0, len(live) - most + 1):]), (now + delay, now + x.get("lasts", 0), paid)]
    return total / seconds


def play_charges(found: dict, steps: list[dict], most: int, every_charge: bool, lasts: float, rounds: int, warm_up: int = 50, seed: int = 1) -> dict:
    """The cycle, round after round. every_charge: an extra chance is rolled for each charge gained, not once for each gain.
    found["on_break"]: gains of a skill when its hit breaks the enemy's Armour; found["armour"]: what uses that up or renews it (charge_budget.armour)."""
    armour, needs = found.get("armour") or {"uses": (), "sunders": (), "totems": {}, "lasts": 0.0}, found.get("needs") or {}
    first: dict[str, float] = {}   # when a skill that needs charges could first be used, from none
    broken_until, up_until = 0.0, dict.fromkeys(armour["totems"], 0.0)
    rng = random.Random(seed)
    held, t = 0.0, 0.0
    due = {id(x): x["every"] for x in found["timed"] + found["drain"]}
    got: dict[str, float] = {}
    at_use: dict[str, dict[int, int]] = {s: {} for s in found["spend"]}
    wasted = spent = drained = ran_out = 0.0
    last, start = 0.0, 0.0

    def gain(n: float, source: str, skill: str, which: int) -> None:
        nonlocal held, wasted, last
        chance = sum(x["chance"] for x in found["extra"] if x["only"] in (None, skill) and x["set"] in (0, which))
        more = 0
        for _ in range(int(n) if every_charge else 1):
            more += int(chance) + (rng.random() < chance % 1)
        got[source] = got.get(source, 0) + n + more
        wasted += max(0.0, held + n + more - most)
        held, last = min(most, held + n + more), t

    for i in range(rounds + warm_up):
        if i == warm_up:
            got.clear()
            wasted = spent = drained = ran_out = 0.0
            start = t
            for uses in at_use.values():
                uses.clear()
        for step in steps:
            usable = held >= needs.get(step["skill"], 0)
            for name, totem in armour["totems"].items():
                if up_until[name] > t and broken_until > t:
                    broken_until = t + armour["lasts"] if totem["sunders"] else 0.0 if totem["uses"] else broken_until
            if step["skill"] in at_use:
                uses = at_use[step["skill"]]
                uses[int(held)] = uses.get(int(held), 0) + 1
                pays = held if step["skill"] not in needs else needs[step["skill"]] if usable else 0.0
                spent, held = spent + pays, held - pays
                if usable and step["skill"] in needs:
                    first.setdefault(step["skill"], t)
            end = t + step["seconds"]
            for x in found["timed"]:
                while due[id(x)] <= end:
                    gain(x["n"], x["from"], x.get("skill", ""), step["set"])
                    due[id(x)] += x["every"]
            for x in found["drain"]:
                while due[id(x)] <= end:
                    drained, held = drained + min(1, held), max(0.0, held - 1)
                    due[id(x)] += x["every"]
            t = end
            if held and t - last > lasts:
                ran_out, held = ran_out + held, 0.0
            if usable and step["skill"] in up_until:
                up_until[step["skill"]] = t + armour["totems"][step["skill"]]["lasts"]
            breaks = [x for x in found.get("on_break", ()) if x["skill"] == step["skill"]]
            if breaks and t >= broken_until:
                for x in breaks:
                    gain(x["n"], x["from"], step["skill"], step["set"])
                broken_until = t + armour["lasts"]
            elif step["skill"] in armour["uses"]:
                broken_until = 0.0
            elif step["skill"] in armour["sunders"] and broken_until > t:
                broken_until = t + armour["lasts"]
            for x in found["per_use"]:
                if x["skill"] == step["skill"]:
                    gain(x["n"], x["from"], step["skill"], step["set"])
    secs = t - start
    return {"first": first, "gained": {s: n / secs for s, n in got.items()}, "wasted": wasted / secs, "spent": spent / secs, "drained": drained / secs, "ran_out": ran_out / secs,
            "at_use": {s: {n: c / sum(u.values()) for n, c in sorted(u.items())} for s, u in at_use.items()}}
