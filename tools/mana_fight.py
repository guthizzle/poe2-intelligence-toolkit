#!/usr/bin/env python3
"""Does the mana last a whole boss fight? One use at a time, against a boss from tools/juice_boss.py.

  python tools/mana_fight.py <build.xml> --loadout "<name>"                       against giga-juice, the hardest boss
  python tools/mana_fight.py <build.xml> --loadout "<name>" --preset full-juice-city
  python tools/mana_fight.py <build.xml> --loadout "<name>" --cycle "Engage*2, Falling Thunder+234"

PoB's mana per second is wrong for a skill that spends charges, strikes many times for one cost, or lies on the ground, so
the fight is played out: every use pays its cost at once and waits when the pool is short, mana comes back between uses, and
a mana flask is drunk when its mana fits. The fight ends when the damage done is the boss's life.

--cycle is what you press, over and over, from the first press: "<skill>*<times>", with after it, in this order,
  @<seconds>  how long one use lasts, when that isn't one over PoB's speed (Eviscerate@1.68: 36 strikes at 21.42 a second)
  =<mana>     what one use costs, when PoB shows none (crossbow shots)
  +<mana>     mana one use gives back (Well of Power)
Only the skill that deals the most damage counts as damage; the others take time and mana. (When you never press that skill,
because another sets it off, every press counts.) Without --cycle the main skill is used all the
time, and a skill whose areas have a limit (toads) is laid out and then renewed. Keep a build's cycle beside it, in
"<full file name>.fight.json", and every tool reads it from there:
  {"<loadout, or *>": {"cycle": "Engage*2, Falling Thunder+234", "extra_mana": 0, "why": "..."}}
extra_mana is mana a second PoB leaves out, such as a mana flask whose effect is always on.

A boss with a mana draining aura is fought twice: kept clear of the drain (stand next to the boss), and caught in it once,
which empties the whole pool. Exit code 0 when it lasts without waiting for mana while clear of the drain, 1 when it doesn't.

A flask that runs by itself (Lavianga's Spirits) counts as mana that comes back, unless extra_mana says it already.
What it leaves out: mana on kill (a boss has no kills), flask charges gained in the fight, increased flask recovery, and how
well you play. A mana flask starts full.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import juice_boss  # noqa: E402
import mana_fix  # noqa: E402
from pob_headless import POB, Pob, PobError  # noqa: E402

DT = 0.01
HORIZON_S = 90          # a fight longer than this is called unwinnable on mana
CAUGHT_AT_S = 1.0       # when the drain catches you
AREA_DELAY_S = 1.5      # a curse area works this long after its cast (gem text) [R-0602]
OTHER_CURSE_WORTH = 0.1137  # share of full damage each further curse is worth to the toads, measured in PoB; the first share is the rest
SHORT_FIGHT_S = 8       # spare() plans for a fight of at least this length, however strong the build
SURE = 0.8              # the share of pool and flasks spare() counts on
REFILL_AT = 0.9         # drink when this share of the flask fits in the pool
STEP = re.compile(r"^(?P<skill>[^*@=+]+?)\s*(?:\*(?P<n>\d+))?\s*(?:@(?P<s>[\d.]+))?\s*(?:=(?P<cost>[\d.]+))?\s*(?:\+(?P<gain>[\d.]+))?$")


class Pool:
    """The mana pool through time."""

    def __init__(self, size: float, gain: float, flask: dict | None = None, caught_s: float = 0.0, siphon: bool = False):
        self.size, self.gain, self.flask = size, gain, flask
        self.mana, self.t, self.low = size, 0.0, size
        self.charges, self.uses, self.left = (flask or {}).get("charges", 0), 0, 0.0
        self.caught = (CAUGHT_AT_S, CAUGHT_AT_S + caught_s)
        self.siphon = siphon
        self.first_dry, self.waited = None, 0.0

    def pass_time(self, seconds: float, extra: float = 0.0) -> None:
        """extra: mana that comes back spread over these seconds."""
        n = max(1, round(seconds / DT))
        h = seconds / n
        for _ in range(n):
            f = self.flask
            if self.siphon:
                self.charges = max(0.0, self.charges - h)          # 3 charges every 3 s
            if self.caught[0] <= self.t < self.caught[1]:
                self.mana = 0.0                                    # drained faster than anything refills, and nothing recovers
            else:
                if f and self.left <= 0 and self.size - self.mana >= f["mana"] * REFILL_AT and self.charges >= f["per_use"]:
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
            self.low = min(self.low, self.mana)

    def pay(self, cost: float) -> bool:
        """Wait until the use can be paid, then pay it. False when that never happens."""
        while self.mana < cost - 1e-9:
            if self.first_dry is None:
                self.first_dry = self.t
            self.pass_time(DT)
            self.waited += DT
            if self.t >= HORIZON_S:
                return False
        self.mana -= cost
        self.low = min(self.low, self.mana)
        return True

    def result(self, killed: bool) -> dict:
        return {"killed": killed, "time_s": round(self.t, 1), "first_dry_s": None if self.first_dry is None else round(self.first_dry, 1),
                "waited_s": round(self.waited, 1), "lowest_mana": round(self.low), "mana_left": round(self.mana), "flask_uses": self.uses}


def play(pool: Pool, cycle: list[dict], need_s: float) -> dict:
    """cycle: {"seconds", "cost", "gain", "leech" (mana a second), "deals"}. need_s: seconds of PoB's full damage the boss takes."""
    done, i = 0.0, 0
    while pool.t < HORIZON_S:
        step = cycle[i % len(cycle)]
        i += 1
        if not pool.pay(step["cost"]):
            return pool.result(False)
        part = 1.0
        if step["deals"] and done + step["seconds"] >= need_s:
            part = (need_s - done) / step["seconds"]
        pool.pass_time(step["seconds"] * part, (step["gain"] + step["leech"] * step["seconds"]) * part)
        done += step["seconds"] * part if step["deals"] else 0
        if part < 1 or done >= need_s:
            return pool.result(True)
    return pool.result(False)


def play_areas(pool: Pool, main: dict, others: list[dict], need_s: float) -> dict:
    """Areas with a limit: two first, then the other curses, the rest, and from then on renew what is about to end."""
    lay = math.ceil(main["limit"] / main["areas"])
    todo = [main] * min(2, lay) + others + [main] * max(0, lay - 2)
    areas, up, done, busy = [], {c["name"]: 0.0 for c in others}, 0.0, 0.0
    first = max(0.0, 1 - OTHER_CURSE_WORTH * len(others))
    while pool.t < HORIZON_S:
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
                pool.first_dry = pool.t if pool.first_dry is None else pool.first_dry
                pool.waited += DT
        live = sum(x - main["duration"] + AREA_DELAY_S <= pool.t for x in areas)
        cursed = sum(up[c["name"]] > pool.t and up[c["name"]] - c["duration"] + AREA_DELAY_S <= pool.t for c in others)
        pool.pass_time(DT)
        done += DT * min(1.0, live / lay) * (first + OTHER_CURSE_WORTH * cursed)
        if done >= need_s:
            return pool.result(True)
    return pool.result(False)


def flask_of(items: dict, texts: str) -> dict | None:
    """The mana flask worn, from PoB's base table: {"name", "mana", "seconds", "per_use", "charges", "instant"}. None without one you can drink."""
    bases = (POB / "src/Data/Bases/flask.lua").read_text(encoding="utf-8")
    for slot, raw in items.items():
        if "Flask" not in slot or "cannot be Used" in raw:
            continue
        for name, amount, secs, per, most in re.findall(r'name = "([^"]+ Mana Flask)".*?flask = \{ mana = (\d+), duration = ([\d.]+), chargesUsed = (\d+), chargesMax = (\d+)', bases, re.S):
            if name in raw:
                q = re.search(r"Quality: (\d+)", raw)
                return {"name": name, "mana": float(amount) * (1 + int(q[1] if q else 0) / 100), "seconds": float(secs), "per_use": int(per),
                        "charges": int(most), "instant": 0.2 if "Mageblood" in texts else 0.0}   # Mageblood [R-0621]
    return None


def runs_itself(items: dict, texts: str, halved: bool = False) -> dict:
    """{"mana", "life": a second, "flasks": names} from flasks nobody presses: Lavianga's Spirits (its effect is always on) and, with
    Reverie, a plain life flask. PoB counts neither. On the careful side: increased flask recovery is left out, and Mind Over
    Matter halves the mana (mechanics/flasks-charms) [S-0092]."""
    bases, out = (POB / "src/Data/Bases/flask.lua").read_text(encoding="utf-8"), {"mana": 0.0, "life": 0.0, "flasks": []}
    rows = re.findall(r'name = "([^"]+ (?:Mana|Life) Flask)".*?flask = \{ (mana|life) = (\d+), duration = ([\d.]+)', bases, re.S)
    for slot, raw in items.items():
        if "Flask" not in slot:
            continue
        constant = "applies its Effect constantly" in raw
        cut = re.search(r"(\d+)% reduced Amount Recovered", raw)
        for name, kind, amount, secs in rows:
            if name not in raw or not (constant or kind == "life" and "UNIQUE" not in raw and "Life Flasks apply their Effects constantly" in texts):
                continue
            q, less = re.search(r"Quality: (\d+)", raw), re.search(r"(\d+)% less Life Flask Recovery", texts) if not constant else None
            out[kind] += (float(amount) * (1 + int(q[1] if q else 0) / 100) * (1 - int(cut[1] if cut else 0) / 100) * (1 - int(less[1] if less else 0) / 100)
                          / float(secs) * (0.5 if halved and kind == "mana" else 1))
            out["flasks"].append(raw.strip().splitlines()[1].strip())
            break
    return out


def read_cycle(text: str, casts: list[dict], main: str, leech: float) -> list[dict]:
    """The steps of --cycle, priced by PoB. Raises ValueError on a skill the loadout doesn't have or a cost nobody knows."""
    by = {}
    for c in casts:
        if c["name"] not in by or (c["mana"], c["speed"]) > (by[c["name"]]["mana"], by[c["name"]]["speed"]):
            by[c["name"]] = c
    out = []
    for part in (x.strip() for x in text.split(",")):
        m = STEP.match(part)
        if not m:
            raise ValueError(f"can't read '{part}' in the cycle")
        c = by.get(m["skill"])
        if not c:
            raise ValueError(f"the loadout has no skill '{m['skill']}'; it has {', '.join(sorted(by))}")
        cost = float(m["cost"]) if m["cost"] else c["mana"]
        if not cost and c["crossbow"]:
            raise ValueError(f"PoB shows no cost for {c['name']}: give it as {c['name']}=<mana a shot>")
        if not m["s"] and not c["speed"]:
            raise ValueError(f"PoB shows no speed for {c['name']}: give it as {c['name']}@<seconds>")
        deals = c["name"] == main or main not in text     # damage a pressed skill sets off counts as its own
        out += [{"skill": c["name"], "seconds": float(m["s"]) if m["s"] else 1 / c["speed"], "cost": cost, "gain": float(m["gain"] or 0),
                 "leech": leech if deals else 0.0, "deals": deals}] * int(m["n"] or 1)
    return out


def plan_of(path: str | Path, loadout: str | None) -> dict:
    """What "<build file>.fight.json" says about this loadout, {} when nothing."""
    side = Path(f"{path}.fight.json")
    if not side.exists():
        return {}
    said = json.loads(side.read_text(encoding="utf-8"))
    return said.get(loadout or "", said.get("*", {}))


def fight(pob: Pob, info: dict, boss: dict, scored: dict, plan: dict | None = None) -> dict:
    """The fight of the loadout PoB is on. scored: what juice_boss.live_ttk says about it.

    {"how", "flask", "free": with endless mana, "clear", "unpressed": without a flask you press, "caught": None when the boss drains nothing, "lasts"}"""
    need_s = scored["ttk_exact_s"]     # seconds of PoB's full damage the boss takes
    plan, base, casts = plan or {}, info["base"], pob.costs()
    items = pob.describe()["items"] or {}
    flask = flask_of(items, "\n".join(items.values()))
    alone = runs_itself(items, "\n".join(items.values()), any(n["name"] == "Mind Over Matter" for n in pob.view()["nodes"]))
    gain = base["mana_regen"] + (float(plan["extra_mana"]) if plan.get("extra_mana") else alone["mana"])
    size, drain = base["mana_unreserved"], boss["mana"]
    pattern = None if plan.get("cycle") else mana_fix.laid(casts, gain, size)
    if pattern:
        main = max((c for c in casts if c["name"] == pattern["skill"]), key=lambda c: c["mana"])
        others = list({c["name"]: c for c in casts if c["curse"] and not c["limit"] and not c["triggered"] and c["mana"] > 0 and c["duration"] > 0
                       and c["speed"] > 0}.values())
        run = lambda pool: play_areas(pool, main, others, need_s)
        how = f"lay {pattern['areas']:g} {pattern['skill']} areas" + (f" and {len(others)} other curses" if others else "") + ", then renew them"
    else:
        dealt = scored["damage_skill"]
        pressed = {c["name"] for c in casts if not c["triggered"]}
        text = plan.get("cycle") or (dealt if dealt in pressed else info["context"]["main_skill"])
        cycle = read_cycle(text, casts, dealt, base["mana_leech"])
        run = lambda pool: play(pool, cycle, need_s)
        how = text + ("" if plan.get("cycle") else " all the time (no cycle given)")
    siphon = drain["flask_siphon"]
    out = {"how": how, "pool": round(size), "mana_back_ps": round(gain, 1), "flask": flask and flask["name"],
           "runs_itself": alone["flasks"],
           "free": run(Pool(1e9, 0)), "clear": run(Pool(size, gain, flask, siphon=siphon)), "unpressed": run(Pool(size, gain)), "caught": None}
    rate = max(drain["ring_drain_pct_s"], drain["ground_drain_pct_s"])
    if rate:
        out["caught"] = {**run(Pool(size, gain, flask, caught_s=100 / rate, siphon=siphon)), "seconds_to_empty": round(100 / rate, 1)}
    out["lasts"] = out["clear"]["killed"] and out["clear"]["first_dry_s"] is None
    return out


def outlook(pob: Pob, info: dict, sure: float = SURE, preset: str = "full-juice-city") -> dict:
    """What `spare` needs to know of the loadout PoB is on: {"flask", "work": the damage in PoB's numbers that kills this boss, "sure"}."""
    items = pob.describe()["items"] or {}
    flask = flask_of(items, "\n".join(items.values()))
    t = juice_boss.live_ttk(pob, info, juice_boss.build_boss(juice_boss.PRESETS[preset], "expected"))
    return {"flask": flask, "work": t["ttk_exact_s"] * info["base"]["dps"] if t else 0.0, "sure": sure}


def spare(m: dict, seen: dict | None) -> float:
    """Mana a second a build may spend beyond what comes back and still last its boss fight, from its pool and flask.

    A quick estimate for searches that measure thousands of versions, on the careful side; fight() has the last word."""
    if not seen or not seen["work"] or m["dps"] <= 0:
        return 0.0
    seconds, f = min(HORIZON_S, max(SHORT_FIGHT_S, seen["work"] / m["dps"])), seen["flask"]
    drunk = f["mana"] * min(f["charges"] // f["per_use"], max(0.0, seconds - f["seconds"]) / f["seconds"]) if f else 0.0
    return seen.get("sure", SURE) * (max(0.0, m["mana_unreserved"]) + drunk) / seconds


def said(r: dict) -> str:
    """One fight in words."""
    if not r["killed"]:
        return f"no kill within {HORIZON_S} s, waiting {r['waited_s']} s for mana"
    dry = "never waits for mana" if r["first_dry_s"] is None else f"runs dry at {r['first_dry_s']} s and waits {r['waited_s']} s in all"
    return f"kill in {r['time_s']} s, {dry}; {r['mana_left']} mana left, {r['lowest_mana']} at the lowest, {r['flask_uses']} flask uses"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--preset", default="giga-juice", choices=sorted(juice_boss.PRESETS))
    ap.add_argument("--set", action="append", help="change the boss, as in juice_boss.py")
    ap.add_argument("--case", default="expected", choices=("expected", "worst"))
    ap.add_argument("--low-end", action="store_true", help="the boss with every unproven input at its weakest reading")
    ap.add_argument("--cycle", help="what you press, over and over (see above)")
    ap.add_argument("--extra-mana", type=float, help="mana a second PoB leaves out")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    p = juice_boss.apply_sets(juice_boss.PRESETS[a.preset], a.set)
    boss = juice_boss.build_boss({**p, **juice_boss.LOW_END} if a.low_end else p, a.case)
    plan = {**plan_of(a.build, a.loadout), **{k: v for k, v in (("cycle", a.cycle), ("extra_mana", a.extra_mana)) if v is not None}}
    try:
        with Pob() as pob:
            info = pob.load(a.build)
            if a.loadout:
                if a.loadout not in pob.loadouts():
                    ap.error(f"no loadout '{a.loadout}'; it has {', '.join(pob.loadouts()) or 'none'}")
                info = pob.loadout(a.loadout)
            t = juice_boss.live_ttk(pob, info, boss)
            if not t:
                print("PoB gives this loadout no damage", file=sys.stderr)
                return 2
            r = fight(pob, info, boss, t, plan)
    except (PobError, ValueError, OSError) as e:
        print(f"could not fight with {a.build.name}: {e}", file=sys.stderr)
        return 2
    r = {"preset": a.preset, "boss_effective_hp": boss["effective_hp"], "seconds_at_full_dps": t["ttk_s"], **r, "skills_survived": t.get("skills_survived")}
    if a.json:
        print(json.dumps(r, indent=1))
        return 0 if r["lasts"] else 1
    print(f"{a.build.name}{', ' + a.loadout if a.loadout else ''} against {a.preset}{' (low end)' if a.low_end else ''}, {boss['effective_hp']:,} effective HP")
    print(f"  {r['how']}; {r['pool']} mana, {r['mana_back_ps']} back a second, {r['flask'] or 'no mana flask to drink'}")
    print(f"  at PoB's full DPS:      {r['seconds_at_full_dps']} s")
    print(f"  with endless mana:      {r['free']['time_s']} s")
    print(f"  clear of the drain:     {said(r['clear'])}" if r["caught"] else f"  the fight:              {said(r['clear'])}")
    if r["caught"]:
        print(f"  caught until empty ({r['caught']['seconds_to_empty']} s): {said(r['caught'])}")
    if r["skills_survived"]:
        print("  biggest boss skill survived, as % of its plain hit (if it crits): "
              + ", ".join(f"{k} {v['pct']}% ({v['crit_pct']}%)" for k, v in r["skills_survived"].items()))
    print("LASTS" if r["lasts"] else "RUNS DRY")
    return 0 if r["lasts"] else 1


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
