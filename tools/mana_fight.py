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
              and @speed: one use at the speed it has in PoB, however gear changes it, with no cooldown to wait for.
              Never add time for a change of weapons: it is instant since 0.3.0 [R-0714]
  =<mana>     what one use costs, when PoB shows none (crossbow shots)
  +<mana>     mana one use gives back (Well of Power)
"keep <skill>*<times>" is pressed only when fewer than so many of it still lie there, and before anything else: "keep Despair, keep Tornado*3, Spark".
Only the skill that deals the most damage counts as damage; the others take time and mana. (When you never press that skill,
because another sets it off, every press counts.) Without --cycle the main skill is used all the
time, and a skill whose areas have a limit (toads) is laid out and then renewed. Save a build's cycle once, and every tool reads it:
  python tools/fights.py plan <build.xml> --loadout "<name>" --cycle "Engage*2, Falling Thunder+234" --why "..."
Mana and Life Remnants count as one every so many seconds, half of them picked up (`remnants_found` in schema/fights.sql).
Half of all scraps Scrap Collector drops are collected (`scraps_found`), never fewer than the throws need; each pays what collecting a Remnant pays.
POE2_ASSUME="scraps_found=0.25" before any command that plays fights assumes another share (any setting of `fights.py rows` can be assumed so).
extra mana is mana a second PoB leaves out, such as a mana flask whose effect is always on. A cost in life is played out the same way,
against the life that comes back at the boss's reduced recovery.

With Mind Over Matter the same mana is shield and fuel, so that fight is played once more with the boss taking half the pool
every 2 seconds (`boss_hit_takes`, `boss_hit_every`): quote the damage it keeps there beside any average. Mana a use gives back
that PoB doesn't know (charges spent, Well of Power) must be in --cycle as +<mana>, or this reads too low.

A boss with a mana draining aura is fought twice: kept clear of the drain (stand next to the boss), and caught in it once,
which empties the whole pool. Exit code 0 when it lasts without waiting for mana while clear of the drain, 1 when it doesn't.

A flask that runs by itself (Lavianga's Spirits) counts as mana that comes back, unless extra_mana says it already.
What it leaves out: mana on kill (a boss has no kills), flask charges gained in the fight, and how well you play. A mana flask
starts full, with its own modifiers and those of the character for recovery.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fight_play  # noqa: E402
import fight_rows  # noqa: E402
import juice_boss  # noqa: E402
import mana_fix  # noqa: E402
import pob_facts  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

Pool, play, play_areas = fight_play.Pool, fight_play.play_cycle, fight_play.play_areas
STEP = re.compile(r"^(?:keep\s+(?=\S))?(?P<skill>[^*@=+]+?)\s*(?:\*(?P<n>\d+))?\s*(?:@(?P<s>[\d.]+|speed))?\s*(?:=(?P<cost>[\d.]+))?\s*(?:\+(?P<gain>[\d.]+))?$")


def flask_of(items: dict, texts: str, known: dict | None = None) -> dict | None:
    """The mana flask worn, with PoB's numbers for its slot (known) or else its base's: {"name", "mana", "seconds", "per_use", "charges", "instant"}. None without one you can drink."""
    for slot, raw in items.items():
        if "Flask" not in slot or "cannot be Used" in raw or not (found := pob_facts.flask_in(raw, "mana")):
            continue
        name, base = found
        fast = 0.2 if "Mageblood" in texts else 0.0   # [R-0621]
        if has := (known or {}).get(slot):
            return {"name": name, **has, "per_use": max(1, has["per_use"]), "instant": min(1.0, has["instant"] + fast)}
        q = re.search(r"Quality: (\d+)", raw)
        return {"name": name, "mana": base["amount"] * (1 + int(q[1] if q else 0) / 100), "seconds": float(base["seconds"]), "per_use": base["charges_used"],
                "charges": base["charges"], "instant": fast}
    return None


def runs_itself(items: dict, texts: str, halved: bool = False) -> dict:
    """{"mana", "life": a second, "flasks": names} from flasks nobody presses: Lavianga's Spirits (its effect is always on) and, with
    Reverie, a plain life flask. PoB counts neither. Before increased flask recovery, which the caller puts on with
    flask_times: it changes with every passive a search tries. Mind Over Matter halves the mana (mechanics/flasks-charms) [S-0092]."""
    out = {"mana": 0.0, "life": 0.0, "flasks": []}
    for slot, raw in items.items():
        if "Flask" not in slot:
            continue
        constant = "applies its Effect constantly" in raw
        cut = re.search(r"(\d+)% reduced Amount Recovered", raw)
        for kind in ("mana", "life"):
            if not (found := pob_facts.flask_in(raw, kind)) or not (constant or kind == "life" and "UNIQUE" not in raw and "Life Flasks apply their Effects constantly" in texts):
                continue
            q, less = re.search(r"Quality: (\d+)", raw), re.search(r"(\d+)% less Life Flask Recovery", texts) if not constant else None
            out[kind] += (found[1]["amount"] * (1 + int(q[1] if q else 0) / 100) * (1 - int(cut[1] if cut else 0) / 100) * (1 - int(less[1] if less else 0) / 100)
                          / found[1]["seconds"] * (0.5 if halved and kind == "mana" else 1))
            out["flasks"].append(raw.strip().splitlines()[1].strip())
            break
    return out


def flask_times(alone: dict, base: dict) -> dict:
    """runs_itself's amounts with the character's increased flask recovery on top (PoB's "mana_flask" and "life_flask"). Careful: PoB multiplies it with the
    flask's own lines; adding both in one sum, as mechanics/flasks-charms reads it, would give Lavianga's Spirits three to four times as much from it."""
    return {**alone, "mana": alone["mana"] * (base.get("mana_flask") or 1), "life": alone["life"] * (base.get("life_flask") or 1)}


REMNANT = re.compile(r"Spawn a Remnant on (Critically )?Hitting a target( affected by an Elemental Ailment)?, no more than once every ([\d.]+) seconds?")


OWN_THROWS = 0.2   # grenades a second that a cooldown of 5 to 10 s gives back at most: these need no Ordnance
SCRAPS = re.compile(r"Gain an Ordnance after collecting (\d+) Scrap Parts")


DROPS = re.compile(r"([\d.]+)% Surpassing Chance to spawn a Scrap Part Remnant")
TWICE = r"Grenades (?:fired by Supported Skills )?have ([\d.]+)% chance to activate a second time"


def scraps(groups: list[dict], lines: list[str], throws_ps: float, own_ps: float, pools: dict[str, float], bangs: float = 1, found: float = 0) -> dict:
    """{"mana", "life": a second, "said"} from the scraps of Scrap Collector, for what pays on collecting any Remnant. Each throw past its own cooldown takes an
    Ordnance, and that takes so many scraps, so this is the least a loop picks up while it runs. Beyond it `found`, the share of all that drop (the setting
    scraps_found), as scraps are collected at full Ordnance too. bangs: explosions of one grenade,
    each with its own chance of a scrap, before those that go off twice. throws_ps: grenades thrown a second. own_ps: those the cooldown gives back.
    "a_throw": the share of maximum mana one grenade gets back, for a search in which the pool and the speed change."""
    out: dict = {"mana": 0.0, "life": 0.0, "said": [], "a_throw": 0.0}
    add = lambda what, texts: sum(float(m[1]) for t in texts if (m := re.search(what, t, re.I))) / 100  # noqa: E731
    for g in groups:
        for gem in g["gems"]:
            need = SCRAPS.search("\n".join(gem["lines"]))
            if gem["support"] or not need or throws_ps <= own_ps:
                continue
            drop = DROPS.search("\n".join(gem["lines"]))
            helped = [*lines, *(t for x in g["gems"] if x["support"] for t in x["lines"])]
            twice = add(TWICE, [*lines, *{t for o in groups for x in o["gems"] if x["support"] for t in x["lines"]}])
            fell = throws_ps * bangs * (1 + twice) * (float(drop[1]) / 100 if drop else 0) * (1 + add(r"([\d.]+)% chance (?:for Supported Skills )?to create an additional Remnant", helped))
            again = 1 + add(r"([\d.]+)% chance for Remnants you create to grant their effects twice", lines)
            least = (throws_ps - own_ps) * int(need[1]) / again
            many = max(least, fell * found * again)
            why = f"that pay for the throws, no more counted ({fell:.0f} a second drop)" if many == least else f"picked up, {found:.0%} of the {fell:.0f} a second that drop"
            for kind in ("mana", "life"):
                if ps := many * pools[kind] * add(rf"Recover ([\d.]+)% of Maximum {kind} when you collect a Remnant", lines):
                    out[kind] += ps
                    if kind == "mana":
                        out["a_throw"] = ps / throws_ps / pools["mana"]
                    out["said"].append(f"{gem['name']}: {ps:.0f} {kind.title()} a second from the {many:.1f} scraps a second {why}")
            return out
    return out


def remnants(groups: list[dict], lines: list[str], hits_ps: float, crits_ps: float, ailing: float, pools: dict[str, float]) -> dict:
    """{"mana", "life": a second, "said"} from Mana and Life Remnants, which PoB leaves out, on a boss. groups: Pob.gem_text's, at their real level. lines: the
    passives' and items'. ailing: share of the fight the boss has an elemental ailment. pools: {"mana", "life"}, for what gives a share of them."""
    out: dict = {"mana": 0.0, "life": 0.0, "said": []}
    add = lambda what, texts: sum(float(m[1]) for t in texts if (m := re.search(what, t, re.I))) / 100  # noqa: E731
    for g in groups:
        helped = [*lines, *(t for x in g["gems"] if x["support"] for t in x["lines"])]
        for gem in g["gems"]:
            text = "\n".join(gem["lines"])
            when, gives = REMNANT.search(text), re.search(r"Each Remnant grants ([\d.]+) (Mana|Life)", text)
            if gem["support"] or not when or not gives:
                continue
            rate = (crits_ps if when[1] else hits_ps) * (ailing if when[2] else 1)
            if rate <= 0:
                continue
            kind = gives[2].lower()
            each = float(gives[1]) * (1 + add(r"^(?:Remnants (?:you create )?have|Remnants from Supported Skills have\s+)\s*([\d.]+)% increased effect", helped)) * (
                1 + add(r"([\d.]+)% chance for Remnants you create to grant their effects twice", helped)) + pools[kind] * add(rf"Recover ([\d.]+)% of Maximum {kind} when you collect a Remnant", helped)
            many = (1 + add(r"([\d.]+)% chance (?:for Supported Skills )?to create an additional Remnant", helped)) * (2 if any("Remnants you create reappear once" in t for t in helped) else 1)
            ps = each * many * fight_rows.setting("remnants_found") / (float(when[3]) + 1 / rate)
            out[kind] += ps
            out["said"].append(f"{gem['name']}: about {ps:.0f} {gives[2]} a second, {fight_rows.setting('remnants_found'):.0%} of the Remnants picked up (our estimate)")
    return out


def overflow(size: float, cost: float, own_ps: float, seconds: float) -> str:
    """What Mana Remnants' overflow is worth [keyword/overflow]: only their own mana goes past the maximum, up to 1.5 times it. cost and seconds: one use of the
    skill held down. own_ps: what these Remnants alone give a second."""
    top = f"Overflow: Mana Remnants alone can lift the pool to {1.5 * size:,.0f}, everything else stops at {size:,.0f}"
    if cost <= 0 or own_ps * seconds >= cost:
        return f"{top}; on a boss it builds up, as they give more than the skill costs"
    return f"{top}; one use costs {cost:,.0f}, so {math.ceil(0.5 * size / cost)} uses take a full one away, and on a boss they give back only {own_ps * seconds:,.0f} between two: count on it between packs, not on a boss"


def tough_at(pob: Pob, levels: list[float]) -> list[dict]:
    """Effective life and the biggest physical hit survived with this much mana left: PoB only says it for a full pool, and with Mind Over Matter the throw just
    paid for is missing from it. A straight line through two sizes of pool, as mana counts one for one."""
    full, less = pob.with_settings(), pob.with_settings({"customMods": "-500 to maximum Mana"})
    span = full["mana"] - less["mana"]
    at = lambda k, m: full[k] - (full[k] - less[k]) * (full["mana"] - m) / span if span > 0 else full[k]  # noqa: E731
    return [{"mana": round(m), "ehp": round(at("ehp", m)), "phys_max_hit": round(at("phys_max_hit", m))} for m in levels]


def remnants_of(pob: Pob, info: dict, lines: list[dict]) -> dict:
    """What Remnants give the loadout PoB is on, against the juiced boss. lines: charge_budget.lines_of's rows."""
    told = pob.gem_text()["groups"]
    groups = [g for g in told if any(REMNANT.search("\n".join(x["lines"])) for x in g["gems"])]
    pools, texts = {"mana": info["base"]["mana"], "life": info["base"]["life"]}, [r["line"] for r in lines if not r["gem"]]
    loop = [g for g in told if any(SCRAPS.search("\n".join(x["lines"])) for x in g["gems"])]
    thrown = [r for r in pob.parts() if r["counted"] and r["stored"] and r["count"] == 1 and "Grenade" in r["name"]] if loop else []
    scrap = scraps(told if loop else [], texts, max((r["speed"] * r.get("in_turn", 1) for r in thrown), default=0.0), OWN_THROWS, pools,
                   1 + sum(r["count"] for r in pob.parts() if r["counted"] and r["count"] > 1 and "Grenade" in r["name"]), fight_rows.setting("scraps_found")) if loop else scraps([], [], 0, 0, pools)
    if not groups:
        return {**scrap, "scrap_mana": scrap["mana"]}
    import ailments
    rows = [r for r in pob.parts() if r["picked"] and r["plain"] > 0 and (r.get("counted") or r.get("main"))]
    enemy = ailments.on_boss(pob, info)["enemy"]
    found = remnants(groups, texts, sum(r["hits_ps"] for r in rows), sum(r["hits_ps"] * r["crit"] / 100 for r in rows),
                    max(enemy[k]["share"] for k in ("ignite", "shock", "chill", "freeze", "electrocute")), pools)
    return {k: (found[k] if k in found else 0.0) + scrap[k] for k in scrap} | {"scrap_mana": scrap["mana"]}


def presses(cycle: str) -> list[str]:
    """The skills a cycle names, in its order, those it only keeps up last."""
    steps = [x.strip() for x in cycle.split(",")]
    return list(dict.fromkeys(m["skill"] for x in sorted(steps, key=lambda x: x.startswith("keep ")) if (m := STEP.match(x))))


class NoSuchSkill(ValueError):
    """The cycle presses a skill the loadout doesn't have, such as one a swapped staff granted."""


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
        keep = part.startswith("keep ")
        if c and keep and not c.get("duration"):
            raise ValueError(f"PoB shows no duration for {c['name']}, so it can't be kept up")
        if not c:
            raise NoSuchSkill(f"the loadout has no skill '{m['skill']}'; it has {', '.join(sorted(by))}")
        # PoB's speed of a skill with a cooldown is how often that lets it go off: the use itself is over sooner, and the cooldown runs on beside other skills
        seconds = float(m["s"]) if m["s"] and m["s"] != "speed" else c["cast"] if c.get("cooldown") and c.get("cast") else c.get("strikes", 1) / c["speed"] if c["speed"] else 0.0   # a use of many strikes lasts for all of them
        price = lambda now, held: now or held * seconds   # a held skill costs by the second  # noqa: E731
        cost = float(m["cost"]) if m["cost"] else price(c["mana"], c.get("mana_ps", 0.0))
        if not cost and c["crossbow"]:
            raise ValueError(f"PoB shows no cost for {c['name']}: give it as {c['name']}=<mana a shot>")
        if not seconds and m["s"] in (None, "speed"):   # @0 is a use that takes no time of its own
            raise ValueError(f"PoB shows no speed for {c['name']}: give it as {c['name']}@<seconds>")
        deals = c["name"] == main or main not in text     # damage a pressed skill sets off counts as its own
        out += [{"skill": c["name"], "seconds": seconds, "cooldown": 0.0 if m["s"] else c.get("cooldown", 0.0), "lands": seconds * fight_rows.lands(c), "stored": max(1, int(c.get("stored") or 1)), "cost": cost, "life": price(next((x["cost"] for x in c.get("prices") or () if x["resource"] == "Life"), 0.0), c.get("life_ps", 0.0)), "gain": float(m["gain"] or 0),
                 "leech": leech if deals else 0.0, "deals": deals and not (keep and c["name"] != main), **({"keep": int(m["n"] or 1), "lasts": c["duration"]} if keep else {})}] * (1 if keep else int(m["n"] or 1))
    return out


plan_of = fight_rows.plan_of   # how a loadout is played, as saved with fights.py plan


def fight(pob: Pob, info: dict, boss: dict, scored: dict, plan: dict | None = None) -> dict:
    """The fight of the loadout PoB is on. scored: what juice_boss.live_ttk says about it.

    {"how", "flask", "free": with endless mana, "struck": with boss hits taken from mana (only with Mind Over Matter; "keeps": share of its damage), "clear", "unpressed": without a flask you press, "caught": None when the boss drains nothing, "lasts"}"""
    need_s = scored["ttk_exact_s"]     # seconds of PoB's full damage the boss takes
    import charge_budget    # it reads cycles with this module
    plan, casts = plan or {}, pob.costs()
    base = juice_boss.leeched(info["base"], pob.parts([scored["damage_skill"]]), boss, scored["damage_skill"]) if info["base"]["life_leech"] or info["base"]["mana_leech"] else info["base"]
    if base.get("life_on_hit") or base.get("mana_on_hit"):
        import fights   # it reads fights with this module
        base = fights.all_hits(pob.parts(), base)
    items = pob.describe()["items"] or {}
    flask = flask_of(items, "\n".join(items.values()), pob.describe().get("flasks"))
    seen = pob.view()
    alone = flask_times(runs_itself(items, "\n".join(items.values()), any(n["name"] == "Mind Over Matter" for n in seen["nodes"])), info["base"])
    found = remnants_of(pob, info, charge_budget.lines_of(pob)[0])
    gain = base["mana_regen"] + (float(plan["extra_mana"]) if plan.get("extra_mana") else alone["mana"] + found["mana"])
    size, drain = base["mana_unreserved"], boss["mana"]
    longest, bleeds = fight_rows.setting("longest"), False
    pattern = None if plan.get("cycle") else mana_fix.laid(casts, gain, size)
    if pattern:
        main = max((c for c in casts if c["name"] == pattern["skill"]), key=lambda c: c["mana"])
        others = list({c["name"]: c for c in casts if c["curse"] and not c["limit"] and not c["triggered"] and c["mana"] > 0 and c["duration"] > 0
                       and c["speed"] > 0}.values())
        delay = 0.0 if any("no Activation Delay" in t for t in (*items.values(), *(x for n in seen["nodes"] for x in n["stats"]))) else fight_rows.setting("curse_delay")
        run = lambda pool, life=None: fight_play.play_areas(pool, main, others, need_s, delay, fight_rows.setting("curse_worth"))
        how = f"lay {pattern['areas']:g} {pattern['skill']} areas" + (f" and {len(others)} other curses" if others else "") + ", then renew them"
    else:
        dealt = scored["damage_skill"]
        pressed = {c["name"] for c in casts if not c["triggered"]}
        text = plan.get("cycle") or (dealt if dealt in pressed else info["context"]["main_skill"])
        cycle = read_cycle(text, casts, dealt, base["mana_leech"])
        import fights
        held = None if plan.get("cycle") else fights.compounding(pob.parts())
        if held:        # one use pays once, whatever PoB charges for each hit, and its damage is the played-out one
            rage = fights.rage_of(pob, info["base"])
            use = fights.held_burns.played(fight_rows.compounds(held["id"]), rage)
            kill_s = fights.held_down(held, need_s * info["base"]["dps"], longest, int(fight_rows.setting("fights_in_check")), int(fight_rows.setting("seed")), ("low",), max(info["base"].get("hit") or 100, 1) / 100, rage)["cases"]["low"]["time_s"]
            cycle = [{**x, "seconds": use["holds_s"], "cooldown": fights.held_burns.period(use, held["cooldown"]), "lands": 0.0} for x in cycle[:1]]
            need_s = kill_s * use["holds_s"] / fights.held_burns.period(use, held["cooldown"])
        bleeds = any(x["life"] for x in cycle)
        run = lambda pool, life=None: fight_play.play_cycle(pool, cycle, need_s, life)
        how = text + ("" if plan.get("cycle") else " all the time (no cycle given)")
        if (own := found["mana"] - found["scrap_mana"]) > 0 and (most := max(cycle, key=lambda c: c["cost"], default=None)):
            found["said"] = [*found["said"], overflow(size, most["cost"], own, most["seconds"])]
    siphon, fits = drain["flask_siphon"], fight_rows.setting("flask_fits")
    mana = lambda flask=None, **how: Pool(size, gain, flask, siphon=siphon and bool(flask), refill_at=fits, longest=longest, **how)  # noqa: E731
    lost = min(0.0, base["life_regen"])     # a build that loses life by itself loses all of it: only what comes back is cut
    back = lost + (base["life_regen"] - lost + base["life_leech"] + found["life"]) * (1 - boss.get("life_recovery_less_pct", 0) / 100)
    blood = lambda: Pool(base["life"], back, longest=longest) if bleeds else None  # noqa: E731
    out = {"how": how, "pool": round(size), "mana_back_ps": round(gain, 1), "flask": flask and flask["name"],
           "runs_itself": alone["flasks"], "remnants": [] if plan.get("extra_mana") else found["said"],
           "replaced": round(alone["mana"] + found["mana"], 1) if plan.get("extra_mana") else 0, "life_back_ps": round(back, 1) if bleeds else None,
           "free": run(Pool(1e9, 0, longest=longest)), "clear": run(mana(flask), blood()), "unpressed": run(mana(), blood()), "caught": None}
    if any(n["name"] == "Mind Over Matter" for n in seen["nodes"]):
        hit = run(mana(struck=(fight_rows.setting("boss_hit_takes"), fight_rows.setting("boss_hit_every"))), blood())
        out["struck"] = {**hit, "keeps": round(min(1.0, out["free"]["time_s"] / hit["time_s"]), 2) if hit["killed"] and hit["time_s"] else 0.0}
    rate = max(drain["ring_drain_pct_s"], drain["ground_drain_pct_s"])
    if rate:
        at = fight_rows.setting("drain_catches_at")
        out["caught"] = {**run(mana(flask, caught=(at, at + 100 / rate)), blood()), "seconds_to_empty": round(100 / rate, 1)}
    out["lasts"] = out["clear"]["killed"] and out["clear"]["first_dry_s"] is None and not out["clear"].get("life_waited_s")
    return out


def outlook(pob: Pob, info: dict, share: float = 1.0, preset: str = "full-juice-city") -> dict:
    """What `spare` needs to know of the loadout PoB is on: {"flask", "work": the damage in PoB's numbers that kills this boss, "sure",
    "itself": mana a second from flasks that run by themselves, "found": what Remnants and scraps bring a second, as a share of the pool}."""
    import charge_budget    # it reads cycles with this module
    items = pob.describe()["items"] or {}
    flask = flask_of(items, "\n".join(items.values()), pob.describe().get("flasks"))
    t = juice_boss.live_ttk(pob, info, juice_boss.build_boss(juice_boss.PRESETS[preset], "expected"))
    texts, pool = "\n".join(items.values()), info["base"]["mana"]
    alone = runs_itself(items, texts, any(n["name"] == "Mind Over Matter" for n in pob.view()["nodes"]))["mana"]
    found = remnants_of(pob, info, charge_budget.lines_of(pob)[0])["mana"] / pool if pool else 0.0
    return {"itself": alone, "found": found, "flask": flask, "work": t["ttk_exact_s"] * info["base"]["dps"] if t else 0.0, "sure": share * fight_rows.setting("counted_on")}


def spare(m: dict, seen: dict | None) -> float:
    """Mana a second a build may spend beyond what comes back and still last its boss fight, from its pool and flask
    and from what comes by itself: constant flasks, Remnants, scraps.

    A quick estimate for searches that measure thousands of versions, on the careful side; fight() has the last word."""
    if not seen or not seen["work"] or m["dps"] <= 0:
        return 0.0
    seconds, f = min(fight_rows.setting("longest"), max(fight_rows.setting("short_fight"), seen["work"] / m["dps"])), seen["flask"]
    drunk = f["mana"] * min(f["charges"] // f["per_use"], max(0.0, seconds - f["seconds"]) / f["seconds"]) if f else 0.0
    steady = seen.get("itself", 0.0) * (m.get("mana_flask") or 1) + seen.get("found", 0.0) * m.get("mana", 0.0)
    return seen["sure"] * ((max(0.0, m["mana_unreserved"]) + drunk) / seconds + steady)


def said(r: dict) -> str:
    """One fight in words."""
    blood = f"; waits {r['life_waited_s']} s for life to pay with, {r['lowest_life']} at the lowest" if "life_waited_s" in r else ""
    if not r["killed"]:
        return f"no kill within {fight_rows.setting('longest'):g} s, waiting {r['waited_s']} s for mana{blood}"
    dry = "never waits for mana" if r["first_dry_s"] is None else f"runs dry at {r['first_dry_s']} s and waits {r['waited_s']} s in all"
    return f"kill in {r['time_s']} s, {dry}; {r['mana_left']} mana left, {r['lowest_mana']} at the lowest, {r['flask_uses']} flask uses{blood}"


def said_struck(r: dict) -> str:
    """The fight in which boss hits come out of the mana, in words."""
    takes, every = fight_rows.setting("boss_hit_takes"), fight_rows.setting("boss_hit_every")
    return (f"the boss takes {takes:.0%} of the mana every {every:g} s: keeps {r['keeps']:.0%} of its damage, "
            f"{r['hits_past_mana']} of {r['boss_hits']} hits reach past the mana; {said(r)}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--preset", default="giga-juice", choices=sorted(juice_boss.PRESETS))
    ap.add_argument("--set", action="append", help="change the boss, as in juice_boss.py")
    ap.add_argument("--case", default="expected", choices=("expected", "worst"))
    ap.add_argument("--low-end", action="store_true", help="the boss with every unproven input at its weakest reading")
    ap.add_argument("--cycle", help="what you press, over and over (see above)")
    ap.add_argument("--extra-mana", type=float, help="mana a second PoB leaves out, all of it: it replaces what is counted here from flasks that run by themselves and what lies on the ground")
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
            if any(n["name"] == "Mind Over Matter" for n in pob.view()["nodes"]):
                r["tough"] = tough_at(pob, [r["pool"], r["clear"]["average_mana"], r["clear"]["lowest_mana"]])
    except (PobError, ValueError, OSError) as e:
        print(f"could not fight with {a.build.name}: {e}", file=sys.stderr)
        return 2
    r = {"preset": a.preset, "boss_effective_hp": boss["effective_hp"], "seconds_at_full_dps": t["ttk_s"], **r, "skills_survived": t.get("skills_survived")}
    if a.json:
        print(json.dumps(r, indent=1))
        return 0 if r["lasts"] else 1
    print(f"{a.build.name}{', ' + a.loadout if a.loadout else ''} against {a.preset}{' (low end)' if a.low_end else ''}, {boss['effective_hp']:,} effective HP")
    print(f"  {r['how']}; {r['pool']} mana, {r['mana_back_ps']} back a second, {r['flask'] or 'no mana flask to drink'}")
    if r["replaced"]:
        print(f"  NOTE: the extra mana you gave stands in for the {r['replaced']:g} a second counted here from flasks that run by themselves and what lies on the ground: add that to yours if it is on top")
    for line in r["remnants"]:
        print(f"  {line}")
    print(f"  at PoB's full DPS:      {r['seconds_at_full_dps']} s")
    print(f"  with endless mana:      {r['free']['time_s']} s")
    print(f"  clear of the drain:     {said(r['clear'])}" if r["caught"] else f"  the fight:              {said(r['clear'])}")
    if r["caught"]:
        print(f"  caught until empty ({r['caught']['seconds_to_empty']} s): {said(r['caught'])}")
    if r.get("struck"):
        print(f"  Mind Over Matter, {said_struck(r['struck'])}")
    for when, x in zip(("full", "on average while you attack", "at the lowest, right after a use"), r.get("tough") or []):
        print(f"  Mind Over Matter, mana {when} ({x['mana']:,}): {x['ehp']:,} effective life, biggest plain physical hit {x['phys_max_hit']:,}")
    if r["skills_survived"]:
        print("  biggest boss skill survived, as % of its plain hit (if it crits): "
              + ", ".join(f"{k} {v['pct']}% ({v['crit_pct']}%)" for k, v in r["skills_survived"].items()))
    print("LASTS" if r["lasts"] else "RUNS DRY")
    return 0 if r["lasts"] else 1


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
