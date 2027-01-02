#!/usr/bin/env python3
"""Play a boss fight out hit by hit, for what PoB can't count: triggers, explosions, bleeds, poisons, Haemocrystals, several hits on one target.

  python tools/fights.py play <build.xml> --loadout "<name>"                      average damage against giga-juice, the hardest boss
  python tools/fights.py play <build.xml> --loadout "<name>" --seconds 30         ... over 30 s, whatever the boss's life
  python tools/fights.py play <build.xml> --loadout "<name>" --monster "Zicoatl"  ... against that boss as you first meet it, for a campaign stage (--level: another level)
  python tools/fights.py play <build.xml> --loadout "<name>" --cycle "Perforate, Cyclone@4"      what you press, over and over
  python tools/fights.py plan <build.xml> --loadout "<name>" --cycle "Engage*2, Spiral Volley" --why "..."    save how it is played, for every tool
  python tools/fights.py plan <build.xml>                                         show what is saved
  python tools/fights.py rows                                                     the hit rates, triggers, lines and assumptions it uses

No plan saved? Then the main skill is used all the time, and where something makes the next Strike echo (Echoing Strikes), a cycle that keeps it going.
PoB gives each hit, critical hit, Bleeding and Poison on this enemy, and how often a skill hits; the database (schema/fights.sql) gives what
PoB leaves out. Many fights are played with the same luck every time, so the same build always gives the same answer, and every assumption is
printed. Where a hit rate isn't known you get a range: low, likely and high reading of the same rows.
In a search: --average sim (gear_search, tree_weights, quick_build, gear_tune, try_out) judges every try by this simulation instead of PoB's peak.

What it leaves out: what the boss does to you, moving out of the way, flasks you press, and charges running short (charge_budget.py).
Whether mana lasts in every detail: mana_fight.py.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fight_rows  # noqa: E402
import held_burns  # noqa: E402
from fight_play import Ailment, Blow, Change, Echo, Impales, Pool, Trigger, fights, lying, press_times, stage_times, unrolled  # noqa: E402

CASES = ("low", "likely", "high")
MOVES = 0.02     # a range smaller than this share isn't worth three numbers


# ---------------------------------------------------------------- from PoB and the rows to a fight
def facts(pob, info: dict, plan: dict | None = None) -> dict:
    """What a fight needs of the loadout PoB is on beside its skills' numbers: plan, main skill, the lines that change ailments, trigger chances, pools."""
    import charge_budget
    import mana_fight
    plan, base = plan or {}, info["base"]
    said_by = charge_budget.lines_of(pob)[0]
    lines, items = list(dict.fromkeys(r["line"] for r in said_by)), pob.describe()["items"] or {}
    said = fight_rows.changes(lines)
    shielded = any(n["name"] == "Mind Over Matter" for n in pob.view()["nodes"])
    alone = mana_fight.runs_itself(items, "\n".join(items.values()), shielded)
    picked_up = mana_fight.remnants_of(pob, info, said_by)
    dry = {r["skill"] for r in said_by if r.get("gem") and "Insufficient Mana doesn't prevent the use of Supported Skills while Surrounded" in r["line"]}
    if dry and any(o["var"] == "conditionSurrounded" for o in pob.conditions()["options"]):
        dry = set()   # Defy II, but the build isn't Surrounded
    chances = {}
    for ident, row in fight_rows.triggers().items():
        if row["chance"] is None:
            found = [m for t in lines if (m := re.search(rf"([\d.]+)% chance to Trigger {re.escape(row['name'])}(?: per (\d+) (Strength|Dexterity|Intelligence))?", t, re.I))]
            chances[ident] = sum(float(m[1]) * (int(base[m[3][:3].lower()] // int(m[2])) if m[2] else 1) for m in found)
    return {"main": info["context"]["main_skill"], "plan": plan, "chances": chances, "shielded": shielded, "runs_itself": picked_up["mana"] - picked_up["scrap_mana"], "flask_mana": alone["mana"], "a_throw": picked_up["a_throw"], "without_mana": sorted(dry),
            "life_found": picked_up["life"], "remnants": picked_up["said"], "lines": lines, "energy": pob.energy(), **({"rage": rage_of(pob, base)} if fight_rows.compound_goal(info["context"]["main_skill"]) else {}),
            "changes": [{k: r[k] for k in ("does", "event", "chance", "age", "seconds", "text", "keeps_low", "keeps_likely", "keeps_high") if k in r} for r in said]}


def fed(rows: list[dict], told: dict) -> list[dict]:
    """The spells Energy sets off in this loadout (Spellslinger), each with what feeds it: {"id", "group", "by" (the Invocation), "gains": {skill you
    cast: (Energy of one use, uses a second)}, "cost" (of one trigger of the whole Invocation, on average), "most"}."""
    energy, out = told.get("energy") or {}, []
    speeds = {(r["name"], r["id"]): one_use(r)[1] for r in rows if r["picked"] and not r["triggered"]}
    for v in energy.get("invocations") or ():
        gains = {c["name"]: (v["per_second"] * c["base_cast"] * c["share"], speeds[c["name"], c["id"]]) for c in energy["casts"] if speeds.get((c["name"], c["id"]))}
        out += [{"id": s["id"], "name": s["name"], "group": v["group"], "by": v["name"], "gains": gains, "cost": v["cost"] * v["half"], "most": v["most"]} for s in v["spells"]]
    return out


def feeding(rows: list[dict], told: dict) -> dict:
    """`told` with something to press where the main skill is itself set off by Energy and no plan says what you cast: the spell that gives the most Energy a second."""
    mine = next((f for f in fed(rows, told) if f["name"] == told["main"]), None)
    if told["plan"].get("cycle") or not mine or not mine["gains"]:
        return told
    best = max(mine["gains"], key=lambda s: mine["gains"][s][0] * mine["gains"][s][1])
    return {**told, "plan": {**told["plan"], "cycle": best}, "own_feed": f"no plan is saved, and {told['main']} is set off by {mine['by']}, so you cast {best} all the time: of your spells it gives the most Energy"}


def with_triggered_mana(steps: list[dict], rows: list[dict], told: dict) -> list[dict]:
    """The steps, each with the mana of what its Energy sets off in its cost: a triggered spell pays its cost (mechanics/skill-costs)."""
    out = [dict(s) for s in steps]
    for f in fed(rows, told):
        r = next((r for r in rows if r["picked"] and (r["group"], r["id"]) == (f["group"], f["id"])), None)
        if not r or not r["mana"]:
            continue
        given = [f["gains"].get(s["skill"], (0.0, 0.0)) for s in steps]
        played = unrolled(steps, fight_rows.setting("longest"))
        got = sum(g * max(1, int(v * s["seconds"] + 0.25)) for s in played for g, v in [f["gains"].get(s["skill"], (0.0, 0.0))])
        length = sum(s["seconds"] for s in played)
        often = min(got / f["cost"], length / r["cooldown"] if r["cooldown"] else math.inf) if f["cost"] else 0.0
        for s, (g, v) in zip(out, given):
            if got:
                s["cost"] += r["mana"] * often * g * max(1, int(v * s["seconds"] + 0.25)) / got
    return out


def echoing(rows: list[dict], told: dict) -> list[dict]:
    """The rows of fight_echo this loadout has, when it uses a Strike for them."""
    have, presses = {r["id"]: r for r in rows if r["picked"]}, told["plan"].get("cycle") or told["main"]
    return fight_rows.echoes(set(have), told["lines"]) if any(r["strike"] and r["name"] in presses for r in have.values()) else []


def add_echoes(pob, info: dict, told: dict, rows: list[dict]) -> dict:
    """`told` with what repeats the Strikes of this build. "echoes": the rows of fight_echo the cycle sets off, with how many copies each
    reading counts. Where Energy sets off the main skill, what you cast for it (feeding). Where an echo needs a press and nobody saved how the build is played, the plan gets the best of the simple cycles (own_cycle)."""
    import charge_budget
    told = feeding(rows, told)
    have, found = {r["id"]: r for r in rows if r["picked"]}, echoing(rows, told)
    main = max((r for r in have.values() if r["name"] == told["main"]), key=lambda r: bool(r.get("main")), default=None)
    presses = told["plan"].get("cycle") or told["main"]
    told = {**told, "echoes": [], "asleep": []}
    if not found or not main:
        return told
    if all(r["sustained"] for r in have.values() if r["strike"] and r["name"] in presses):
        return {**told, "asleep": [f"{e['name']}: not counted, because no text says how often a Strike that is held, such as {main['name']}, is echoed" for e in found]}
    fed = next((e for e in found if e["per_charge"]), None)
    givers, finds = charge_budget.finder(pob, main["name"], fed["charge"], have[fed["pob_id"]]["name"]) if fed else ([], None)

    def with_cycle(cycle: str | None) -> dict:
        now = {**told, "plan": {**told["plan"], **({"cycle": cycle} if cycle else {})}, "echoes": [], "asleep": []}
        steps = cycle_of(rows, now)
        pressed = {s["skill"] for s in steps}
        for e in found:
            after, needs = have.get(e["pob_id"]), have.get(e["needs"])
            if e["needs"] and not needs or any(r and r["name"] not in pressed for r in (after, needs)):
                now["asleep"].append(f"{e['name']}: nothing in this cycle sets it off (" + ", ".join(r["name"] if r else e["needs"] for r in (after, needs) if r or e["needs"] and r is needs) + " isn't pressed)")
                continue
            uses = finds(steps) if e["per_charge"] else ({}, {})
            some, mean = [1 - u.get(0, 0) for u in uses], [sum(n * p for n, p in u.items()) for u in uses]
            of = {"low": (some[0], mean[0]), "likely": (sum(some) / 2, sum(mean) / 2), "high": (some[1], mean[1])}
            now["echoes"].append({"name": e["name"], "damage": e["damage"], "wait": e["wait_s"], "after": after and after["name"], "lasts": after and (after["duration"] or e["lasts_s"]) or 0,
                                  "needs": needs and needs["name"], "needs_s": needs and (needs["duration"] or e["lasts_s"]) or 0, "finds": of["likely"][1], "charge": e["charge"],
                                  "why": e["why"], "source": e["source"], "basis": e["basis"], **{c: e["echoes"] * of[c][0] + e["per_charge"] * e[c] * of[c][1] for c in CASES}})
        return now
    if told["plan"].get("cycle") or not main["strike"]:
        return with_cycle(None)
    wake, needs = [have[e["pob_id"]] for e in found if e["pob_id"]], [have[e["needs"]] for e in found if e["needs"] in have]
    tries = []
    for first in ([], givers[:1]) if givers else ([],):
        for n in range(1, int(fight_rows.setting("most_uses")) + 1) if wake else (1,):
            each = [*first, *(r["name"] for r in wake), f"{main['name']}*{n}"]
            lasts = max([sum(s["seconds"] for s in cycle_of(rows, {**told, "plan": {"cycle": ", ".join(each)}})), *(r["cooldown"] for r in wake)])
            again = max(1, math.ceil(min(r["duration"] or 10 for r in needs) / lasts)) if needs else 1   # used again while it lies there, it is called back
            tries.append(with_cycle(", ".join([*(r["name"] for r in needs), *each * again])))
    judged = lambda t: simulate(rows, t, info["base"], seconds=fight_rows.setting("search_length"), n=int(fight_rows.setting("fights_in_search")), cases=("likely",))["cases"]["likely"]["dps"]  # noqa: E731
    return {**max([told, *tries], key=judged), "own_cycle": True}


def leaves_out(rows: list[dict], told: dict) -> list[str]:
    """What PoB's number for this loadout doesn't have in it although the build does it, in a few words each."""
    out = [f"the {e['name']}" for e in echoing(rows, told)]
    if row := compounding(rows):
        out.append(f"that the Ignites of one use of {row['name']} add up")
    rules, counted = fight_rows.triggers(), [r for r in rows if r["picked"] and r.get("counted")]
    for r in counted:
        for h in fight_rows.hits_on(r["id"], r["part"], r["supports"], {k for k in ("crossbow", "shotgun") if r[k] and r["projectiles"] > 1}):
            if h["likely"] is None or h["likely"] > 1:
                out.append(f"that several hits of one {r['name']} can land on one target")
    for ident, rule in rules.items():
        linked = any(rule["linked"] in r["supports"] for r in counted) if rule["linked"] else any(r["id"] == ident and r["picked"] for r in rows)
        if linked and not any(r["id"] == ident for r in counted) and (rule["chance"] or told["chances"].get(ident)):
            out.append(rule["name"])
    by_energy = {(f["group"], f["id"]): f for f in fed(rows, told)}
    out += [f"that {by_energy[at]['by']} needs Energy for each {r['name']}, which goes off at its cooldown in it" for r in counted if (at := (r["group"], r["id"])) in by_energy]
    out += [f"how {e['name']}'s stages build up" for e in fight_rows.stages({r["id"] for r in rows if r["picked"]}) if told["plan"].get("ramp") != e["setting"]]
    if any(c["does"] == "return" for c in told["changes"]) and any("poison" in r["ailments"] for r in counted):
        out.append("Poison that comes back as Necrotic Poison")
    if any(r.get("impales") for r in counted):
        out.append("Impales")
    return list(dict.fromkeys(out))


def labels(rows: list[dict]) -> list[str]:
    """A name for each row: the skill's, with its part where a skill has several, and a number where even that repeats."""
    names = [r["name"] for r in rows]
    out: list[str] = []
    for r in rows:
        name = f"{r['name']}: {r['part']}" if names.count(r["name"]) > 1 and r["part"] and r["part"] != r["name"] else r["name"]
        n = sum(x == name or x.startswith(f"{name} #") for x in out)
        out.append(f"{name} #{n + 1}" if n else name)
    return out


def in_play(rows: list[dict], told: dict) -> tuple[list[dict], list[str], list[str]]:
    """Which rows deal damage in this fight, the skills that are pressed, and what is left out."""
    cycle, triggers = told["plan"].get("cycle"), fight_rows.triggers()
    skills = {r["name"] for r in rows}
    pressed = [s for s in skills if cycle and re.search(rf"(?:^|,)\s*(?:keep\s+)?{re.escape(s)}\s*(?:[*@=+,]|$)", cycle)] or [told["main"]]
    wanted = fight_rows.wanted(told["plan"].get("counts"))
    named = {(r["name"], r["part"]) for r in fight_rows._table("fight_hit") if r["part"]}
    by_energy = {(f["group"], f["id"]) for f in fed(rows, told)}
    any_counted = any(r.get("counted") for r in rows)
    impaled = any(r.get("impales") and r["picked"] and (r.get("counted") or r["name"] in pressed) for r in rows)
    out, seen, left = [], set(), []
    for r in sorted(rows, key=lambda r: (not r["picked"], not r.get("counted"), not r.get("main"))):
        hurts, me = r["plain"] > 0 or r["dot_dps"] > 0 or r["ailments"], (r["id"], r["part"], r["skill_part"])
        asked = f"{r['name']}: {r['part']}".lower() in wanted or r["name"].lower() in wanted
        use = (r.get("counted") or (r["group"], r["id"]) in by_energy or r.get("main") and not any_counted or asked or r["id"] in triggers or cycle and r["name"] in pressed or impaled and r["minion"] and r.get("extracts")) if r["picked"] else (
            asked or (r["id"], r["part"]) in named)
        if not hurts or me in seen and not r.get("counted"):
            continue
        if use:
            seen.add(me)
            out.append(r)
        elif not r["picked"]:
            left.append(f"{r['name']}: {r['part']}")
    return out, pressed, sorted(set(left))


def compose(rows: list[dict], told: dict, case: str, everything: list[dict] | None = None) -> tuple[list[Blow], list[Trigger], list[Change], list[str]]:
    """The blows, triggers and changes of a fight, and what was assumed. rows: from Pob.parts, those in play. case: which reading of the hit rates."""
    everything, rules, said = everything or rows, fight_rows.triggers(), []
    pressed, names, typed = told["pressed"], labels(rows), fight_rows.wanted(told["plan"].get("counts"))
    faster = max(1.0, told.get("poison_rate") or 1.0)
    changes = [Change(c["does"], c["event"], c.get("chance", 100) / 100, c.get("age", 0), c.get("seconds", 0), (1 + (faster - 1) * c.get(f"keeps_{case}", 1)) / faster) for c in told["changes"]]
    doubled = any(r["ailments"].get("bleed", {}).get("doubled") for r in rows)
    earned = [c for c in told["changes"] if c["does"] == "aggravate" and c["event"] != "bleed"]
    always = any(c["does"] == "aggravate" and c["event"] == "bleed" for c in told["changes"])
    half = 1.0
    if doubled and earned and not always:
        half = 1 / fight_rows.setting("aggravated")
        said.append("Bleeding deals double only once something aggravated it: " + "; ".join(c["text"] for c in earned))
    elif doubled:
        if not always:
            changes.append(Change("aggravate", "bleed"))
            said.append("Bleeding deals double all the time, as PoB is set: Aggravated or on a moving boss")
    elif earned:
        said.append("Bleeding deals double once something aggravated it: " + "; ".join(c["text"] for c in earned))
    if any(c["does"] == "return" for c in told["changes"]) and any("poison" in r["ailments"] for r in rows):
        said.append("a Poison that runs out can come back as Necrotic Poison; low and likely: without what makes Poison deal its damage faster, high: with it")
    blows, triggers, waits = [], [], {r["id"] for r in rows if r["limit"] > 0}
    first = {r["name"]: one_use(max((x for x in rows if x["name"] == r["name"]), key=lambda x: (bool(x.get("main")), one_use(x)[1])))[1] for r in rows}   # uses a second of a skill whose parts hit at different rates
    by_energy = {(f["group"], f["id"]): f for f in fed(everything, told)}
    for r, name in zip(rows, names):
        times, delay, again = 1.0, 0.0, 0.0
        for h in fight_rows.hits_on(r["id"], r["part"], r["supports"], {k for k in ("crossbow", "shotgun") if r[k] and r["projectiles"] > 1}):
            shots = max(1.0, r["projectiles"])
            n = {k: h[k] if h[k] is not None else max(1.0, shots * fight_rows.setting("shotgun_share")) if k == "likely" and h["basis"] == "estimate" else shots for k in CASES}
            times, delay, again = times * n[case], delay + h["delay_s"], max(again, h["again_s"])
            span = f"{n['low']:g} to {n['high']:g}, likely {n['likely']:g}" if n["low"] != n["high"] else f"{n['likely']:g}"
            said.append(f"{name}: {span} hits on the boss for each one PoB counts ({h['basis']}): {h['why']} [{h['source']}]")
        count = r.get("count") or 1
        blow = Blow(name, None, r["plain"], r["crit_hit"], r["crit"] / 100, r["lo"], r["hi"], lucky_share(r["lo"], r["hi"]), times, delay, again, steady=r["dot_dps"] * count)
        for kind, a in r["ailments"].items():
            k = half if kind == "bleed" else 1.0
            blow.ailments[kind] = Ailment(a["plain"] * k, a["crit"] * k, a["on_hit"] / 100, a["on_crit"] / 100, a["seconds"], a["most"])
        rule = rules.get(r["id"])
        chance = None if not rule else rule["chance"] if rule["chance"] is not None else told["chances"].get(r["id"]) or None
        hits = typed.get(f"{r['name']}: {r['part']}".lower()) or typed.get(r["name"].lower())
        if hits:
            blow.rate = hits
            said.append(f"{name}: hits {hits:g} times a second, as the plan says" + (f" ({told['plan']['why']})" if told["plan"].get("why") else ""))
        elif rule and rule["event"] == "time":
            blow.rate = r["mult"] * count / rule["cooldown_s"]
            said.append(f"{name}: goes off by itself every {rule['cooldown_s']:g} s ({rule['basis']}): {rule['why']} [{rule['source']}]")
        elif rule and chance and not rule["bleed_share"]:
            wait = max(r["cooldown"] or rule["cooldown_s"], fight_rows.setting("shortest_cooldown"))
            sets_off = frozenset(n for x, n in zip(rows, names) if rule["linked"] in x["supports"]) if rule["linked"] else frozenset()   # none named: any other skill
            if rule["linked"] and not sets_off:
                continue
            triggers.append(Trigger(name, rule["event"], sets_off, min(1.0, chance / 100), wait, max(r["stored"], rule["stored"]), rule["delay_s"], len(blows), r["mult"] * count))
            said.append(f"{name}: goes off on {_event(rule)} ({min(100, chance):g}%), every {wait:.2g} s with {max(r['stored'], rule['stored'])} stored ({rule['basis']}): {rule['why']} [{rule['source']}]")
        elif r["triggered"] and (f := by_energy.get((r["group"], r["id"]))):
            wait = max(r["cooldown"], next((x["cooldown"] for x in everything if x["group"] == r["group"] and x["name"] == f["by"]), 0.0))
            gains = {s: g for s, g in f["gains"].items() if s in pressed}
            triggers.append(Trigger(name, "energy", frozenset(), 1.0, wait, max(1, int(r["stored"])), 0.0, len(blows), r["mult"] * count, gains=gains, cost=f["cost"], most_energy=f["most"]))
            told_gains = ", ".join(f"{g:.3g} from each {s}" for s, (g, _) in gains.items()) or "none, because nothing you press here gives any"
            said.append(f"{name}: {f['by']} sets it off for {f['cost']:.3g} Energy, every {wait:.2g} s at most. Energy: {told_gains}. {f['by']} is pressed the moment it can, "
                        "which costs no time here, and the triggered spell pays its mana [mechanics/meta-gems-energy, mechanics/skill-costs]")
        elif rule and rule["bleed_share"]:
            pass   # its balls deal a share of the bleed, below
        elif r["name"] in told.get("kept", ()) and not r["detonation"]:
            blow.rate, blow.up = r["hits_ps"] * count, told["kept"][r["name"]]
        elif r["name"] in pressed and not r["minion"] and not r["triggered"]:
            blow.skill = r["name"]
            blow.let_go = (fight_rows.release(r["id"]) or {}).get("seconds", 0.0)
            if r["limit"] > 0 and r["detonation"] > 0:
                blow.each, blow.most, blow.delay = r["mult"] * count, int(r["limit"]), delay + r["detonation"]
                said.append(f"{name}: hits {r['detonation']:.2g} s after the use, with {r['limit']:g} waiting at most")
            else:
                blow.each, blow.speed = one_use(r)
                if used := first[r["name"]]:
                    blow.each, blow.speed = blow.each * blow.speed / used, used
                blow.each *= count
                if r["detonation"] > 0 and r["id"] not in waits:
                    blow.delay += r["detonation"]
                    said.append(f"{name}: hits {r['detonation']:.2g} s after the use")
        else:
            blow.rate = r["hits_ps"] * (count if r.get("counted") else max(count, r.get("bodies") or 1))
            if blow.rate:
                said.append(f"{name}: isn't pressed in this cycle, so it hits {blow.rate:.2f} times a second as PoB says")
        blows.append(blow)
    if any(r.get("impales") for r in rows):
        said += with_impales(blows, rows, names, case)
    own = {r["id"] for r in everything}
    for ident, rule in rules.items():   # what reads the bleed has no damage in PoB
        by = {n for r, n in zip(rows, names) if rule["linked"] in r["supports"]} if rule["linked"] else set(names) if ident in own else set()
        if not rule["bleed_share"] or not by:
            continue
        mine = next((r for r in everything if r["id"] == ident), {})
        wait = max(mine.get("cooldown") or rule["cooldown_s"], fight_rows.setting("shortest_cooldown"))
        triggers.append(Trigger(rule["name"], rule["event"], frozenset(by), rule["chance"] / 100, wait, max(mine.get("stored") or 0, rule["stored"]), rule["delay_s"], share=rule["bleed_share"] / 100,
                                balls=rule["balls"], balls_aggravated=rule["balls_aggravated"], most=rule["most_balls"] or 0, lands=rule[case]))
        said.append(f"{rule['name']}: {rule['balls']} every {wait:.2g} s on {_event(rule)}, each {rule['bleed_share']:g}% of the bleed damage still to come after {rule['delay_s']:g} s; "
                    f"{rule['low']:.0%} to {rule['high']:.0%} of them hit, likely {rule['likely']:.0%} ({rule['basis']}): {rule['why']} [{rule['source']}]")
    for t in triggers:
        if not t.by and t.event != "energy":
            t.by = frozenset(n for n in names if n != t.name)
    if any(b.steady for b in blows):
        said.append("damage over time from the ground or the skill itself counts all the time, as in PoB")
    return blows, triggers, changes, said


def with_impales(blows: list[Blow], rows: list[dict], names: list[str], case: str) -> list[str]:
    """Gives the blows their Impales and Armour Break, and says what was assumed."""
    said, set_to = [], fight_rows.setting
    for b, r, name in zip(blows, rows, names):
        b.phys, b.breaks = r.get("phys") or 0.0, r.get("breaks") or 0.0
        if r.get("impales"):
            b.leaves, b.stores = r["impales"], set_to("impale_share") * r["impale_magnitude"] * b.phys
            said.append(f"{name}: each hit leaves {b.leaves:g} Impale that stores {b.stores:.0%} of the hit ({b.phys:.0%} of it is Physical, Impale Magnitude {r['impale_magnitude']:.0%}); "
                        f"the boss holds {set_to('impales_most'):g} [mechanics/impale]")
        elif r.get("extracts"):
            b.takes = r["extracts"] * ((0.0 if case == "low" else set_to("minions_extract")) if r["minion"] else 1.0)
            b.erupts = set_to("impale_eruption") if b.ailments.get("poison") and b.ailments["poison"].on_hit >= 1 else 0.0
            said.append(f"{name}: each hit takes {r['extracts']:g} Impales out, {b.rate * r['extracts']:.1f} a second" + (f", {b.erupts:.0%} more because it poisons" if b.erupts else "")
                        + (f". {fight_rows.said('minions_extract')['why']}" if r["minion"] else "") + " [mechanics/impale]")
        if b.breaks and b.rate and not r.get("foe_broken"):
            said.append(f"{name}: breaks {b.breaks * b.rate:,.0f} Armour a second of the boss's {r['foe_armour']:,.0f}; Fully Broken, it takes 25% increased Physical damage from hits for {set_to('broken_armour_s'):g} s, then all over again [keyword/armour-break]")
    return said


def impales_of(rows: list[dict]) -> Impales | None:
    """What the enemy brings to it, None when no hit here leaves an Impale."""
    r = next((r for r in rows if r.get("impales")), None)
    return r and Impales(int(fight_rows.setting("impales_most")), 0.0 if r.get("foe_broken") else r.get("foe_armour") or 0.0, fight_rows.setting("broken_armour_s"),
                         fight_rows.setting("broken_armour_more") / (r.get("foe_takes") or 1.0))


def _event(rule: dict) -> str:
    who = "the linked skill" if rule["by"] == "linked" else "other skills"
    return {"use": f"each use of {who}", "hit": f"hits of {who}", "crit": f"critical hits of {who}", "poison": f"poisons of {who}", "ignite": f"ignites of {who}",
            "hit bleeding": f"hits of {who} while it bleeds"}[rule["event"]]


def at(line: list[tuple[float, float]], t: float) -> float:
    """The factor of a line of (from when, factor) at this moment."""
    return next((f for a, f in reversed(line) if a <= t), 1.0)


def lucky_share(lo: float, hi: float) -> float:
    """How many of the hits are Lucky, from PoB's rolls: 1 is its average, which then lies above the middle of the smallest and the biggest."""
    share = min(1.0, (1 - (lo + hi) / 2) * 6 / (hi - lo)) if hi > lo else 0.0
    return share if share > 0.01 else 0.0   # less is only rounding


def one_use(r: dict) -> tuple[float, float]:
    """(hits of one use, uses a second) as PoB counts them. A skill held until it lets go once (Snipe) takes longer than PoB's speed says; one that
    can't hit a target as often as it is used leaves some uses without a hit."""
    if not r["speed"] or r["held"] and r["hits_ps"] < r["speed"] * r["mult"]:
        return r["mult"], r["hits_ps"] / r["mult"] if r["mult"] else 0.0
    return r["hits_ps"] / r["speed"], r["speed"]


def paid(r: dict, pool: str, each: float) -> float:
    """What one step of the main skill costs. PoB's speed can count the strikes of one use (Eviscerate), which pays once: then a strike's share of it."""
    return r[pool] / r.get("strikes", 1) or r[f"{pool}_ps"] * each


def cycle_of(rows: list[dict], told: dict) -> list[dict]:
    """The steps of the plan's cycle, or the main skill over and over, with each one's cost."""
    import mana_fight
    casts = [{**r, "prices": [{"resource": "Life", "cost": r["life"]}] if r["life"] else [], **({"speed": one_use(r)[1]} if r["held"] else {})} for r in rows if r["picked"]]   # held: PoB's speed is one tick
    if text := told["plan"].get("cycle"):
        return mana_fight.read_cycle(text, casts, told["main"], 0.0)
    r = max((r for r in casts if r["name"] == told["main"]), key=lambda r: (bool(r.get("main")), r["speed"]), default=None)
    if not r or not one_use(r)[1]:
        return []
    each = r["cast"] if r["cooldown"] and r["cast"] else 1 / one_use(r)[1]
    return [{"skill": r["name"], "seconds": each, "cooldown": r["cooldown"], "lands": each * fight_rows.lands(r), "stored": max(1, int(r["stored"])), "cost": paid(r, "mana", each), "life": paid(r, "life", each), "gain": 0.0, "leech": 0.0, "deals": True}]


def all_hits(rows: list[dict], m: dict) -> dict:
    """PoB's numbers with what each hit gives (Life or Mana per Enemy Hit) counted for every part of the main skill that is in Full DPS, as often as it counts
    there: PoB has the hits of the part it looks at alone, not the 18 small grenades beside it."""
    main = next((r for r in rows if r.get("main") and r["picked"] and r["hits_ps"] > 0), None)
    if not main or not (m.get("mana_on_hit") or m.get("life_on_hit")):
        return m
    hits = sum(r["hits_ps"] * (r.get("count") or 1) for r in rows if r["picked"] and r.get("counted") and r["name"] == main["name"] and not r["minion"])
    times = max(0.0, hits / main["hits_ps"] - 1)
    return {**m, **{f"{res}_leech": m[f"{res}_leech"] + (m.get(f"{res}_on_hit") or 0.0) * times for res in ("mana", "life")}}


def compounding(rows: list[dict]) -> dict | None:
    """The main skill's row when its Ignites from one use Compound, which PoB doesn't count."""
    return next((r for r in rows if r.get("main") and r["picked"] and r["hits_ps"] > 0 and fight_rows.compounds(r["id"]) and (r.get("ailments") or {}).get("ignite", {}).get("seconds")), None)


def rage_of(pob, base: dict) -> dict | None:
    """Rage as such a use spends it: {max, back: regenerated a second, without: the share of the damage left at none, dearer: what lines add to the cost of a second}; None for a build
    that has none. Nobody has shown whether "+5 to Rage cost" is paid once or every second: the dearer reading counts."""
    c = pob.counts()
    if not c["rage_max"] or not c["rage"] or base["dps"] <= 0:
        return None
    dearer = sum(float(x) for n in pob.view()["nodes"] for t in n["stats"] or [] for x in re.findall(r"^Skills have \+([\d.]+) to Rage cost", t, re.I))
    return {"dearer": dearer, "max": c["rage_max"], "back": c["rage_ps"], "without": min(1.0, pob.with_settings({"multiplierRage": 0})["dps"] / base["dps"])}


def held_down(row: dict, life: float, seconds: float, n: int, seed: int, cases=CASES, lands: float = 1.0, rage: dict | None = None) -> dict:
    """The fight of such a skill (held_burns.py): low, likely and high are how often the boss makes you let go."""
    use, takes = held_burns.played(fight_rows.compounds(row["id"]), rage), fight_rows.setting("dodge_takes")
    gaps = {c: fight_rows.setting(f"dodge_every_{c}") for c in CASES}
    return {"how": f"{row['name']} held for {use['holds_s']:g} s, {use['rests_s']:g} s off, again and again" if use["rests_s"] else f"{row['name']} held for {use['holds_s']:g} s, again and again", "left_out": [], "fights": n, "seed": seed,
            "cases": {c: held_burns.fights(row, use, every=gaps[c], takes=takes, seconds=seconds, life=life, n=n, seed=seed, lands=lands, rage=rage) for c in cases},
            "assumed": [f"{row['name']}: every Ignite of one use is added to the next ({use['basis']}): {use['why']} [{use['source']}, keyword/compounding-ignite]",
                        f"you dodge once in {gaps['likely']:g} s on average ({gaps['low']:g} to {gaps['high']:g}), which ends the use, though never before {use['least_s']:g} s, and costs {takes:g} s",
                        (f"it costs {use['rage_ps'] + rage.get('dearer', 0):g} Rage a second after {use['free_s']:g} s, {rage['back']:.1f} a second come back between two uses, and the damage follows what is left of {rage['max']:.0f} (without any: {100 * rage['without']:.0f}%)"
                         if use["rests_s"] else "Rage is full all the time") + "; its Mana lasts (mana_fight.py)"]}


def simulate(rows: list[dict], told: dict, m: dict, *, life: float = 0.0, seconds: float = 0.0, n: int | None = None, seed: int | None = None, cases=CASES, recovery: float = 1.0) -> dict:
    """The fight for these rows of Pob.parts. m: PoB's numbers for the build (its pools). life: the boss's, in PoB's numbers. recovery: what the map leaves of
    life recovery. Pure: no PoB, so a search can ask it at every try."""
    if (row := compounding(rows)) and not told["plan"].get("cycle"):
        return held_down(row, life, seconds or fight_rows.setting("longest"), n or int(fight_rows.setting("fights")), seed if seed is not None else int(fight_rows.setting("seed")), cases, max(m.get("hit") or 100, 1) / 100, told.get("rage"))
    m = all_hits(rows, m)
    playing, pressed, left = in_play(rows, told)
    told = {**told, "pressed": pressed, "poison_rate": m.get("poison_rate")}
    n, seed = n or int(fight_rows.setting("fights")), seed if seed is not None else int(fight_rows.setting("seed"))
    longest, plan = seconds or fight_rows.setting("longest"), told["plan"]
    steps, said, pool, blood = with_triggered_mana(cycle_of(rows, told), rows, told), [], None, None
    for name, let_go in {r["name"]: e for r in rows if r["picked"] and r["held"] and (e := fight_rows.release(r["id"]))}.items():
        for s in steps:
            s["seconds"] += let_go["seconds"] if s["skill"] == name else 0.0
        said.append(f"{name}: {let_go['seconds']:g} s more for each use to let go ({let_go['basis']}): {let_go['why']} [{let_go['source']}]")
    if told.get("own_feed"):
        said.append(told["own_feed"])
    if told.get("a_throw") and not plan.get("extra_mana"):   # scraps pay by the throw, a share of the pool this try has
        thrown = {r["name"]: r.get("in_turn", 1) for r in rows if r["stored"] and "Grenade" in r["name"]}
        for s in steps:
            s["gain"] += told["a_throw"] * m["mana"] * thrown.get(s["skill"], 0)
    for name in sorted({s["skill"] for s in steps if s["cost"] and s["skill"].split(":")[0] in told.get("without_mana", ())}):
        said.append(f"{name}: used without the mana for it too, while Surrounded (gem/defy-ii)")
        for s in steps:
            s["cost"] = 0.0 if s["skill"] == name else s["cost"]
    if steps:
        if any(s["cost"] for s in steps):
            hit = (fight_rows.setting("boss_hit_takes"), fight_rows.setting("boss_hit_every")) if told.get("shielded") else (0.0, 0.0)
            if hit[0]:
                said.append(f"the boss hits: {hit[0]:.0%} of the full mana every {hit[1]:g} s, as Mind Over Matter takes hits from the mana that pays for skills (our estimate)")
            pool = Pool(m["mana_unreserved"], m["mana_regen"] + m["mana_leech"] + (float(plan["extra_mana"]) if plan.get("extra_mana") else told["runs_itself"] + told.get("flask_mana", 0.0) * (m.get("mana_flask") or 1)), longest=longest, struck=hit)
        if any(s["life"] for s in steps):
            blood = Pool(m["life"], (m["life_regen"] + m["life_leech"] + told.get("life_found", 0.0)) * recovery, longest=longest)
        presses = press_times(steps, longest, pool, blood)
        if pool and not plan.get("extra_mana") or blood:
            said += told.get("remnants") or []
        how = plan.get("cycle") or f"{told['main']} all the time"
        if told.get("own_cycle") and plan.get("cycle"):
            said.append("no plan is saved, so this is the best of the simple cycles that keep the echoes going")
        for p, word in ((pool, "mana"), (blood, "life")):
            if p and p.waited > 0.5:
                said.append(f"waits {p.waited:.1f} of {longest:g} s for {word}, with no flask pressed")
    else:
        presses, how = [], "nothing to press: everything runs by itself"
    for name, many in {r["name"]: r["in_turn"] for r in rows if r["picked"] and r.get("in_turn", 1) > 1}.items():
        said.append(f"{name}: each use throws {many:g} Grenades one after another, and the boss takes all of them, as the game's own text says; nobody has timed it yet [keyword/crossbows]")
    told["kept"] = {s["skill"]: lying(presses, s["skill"], s["lasts"], s["keep"]) for s in steps if s.get("keep")}
    for s in steps:
        if s.get("keep"):
            up = told["kept"][s["skill"]]
            share = sum(f * (min(b, longest) - a) for (a, f), (b, _) in zip(up, [*up[1:], (longest, 0)]) if a < longest) / longest
            said.append(f"keeps {s['keep']} {s['skill']} up, {s['lasts']:.1f} s each: {share:.0%} of them lie there on average; its hits are PoB's for as many as Full DPS counts")
    ramp = None
    if plan.get("ramp_seconds") and told.get("ramp_share"):
        ramp = (told["ramp_share"], float(plan["ramp_seconds"]))
        said.append(f"starts at {ramp[0]:.0%} of the damage and reaches all of it after {ramp[1]:g} s ({plan.get('ramp')})")
    power = []
    for e in told.get("stages") or []:
        if e["grows"] == "mana spent" and not plan.get("cycle") and any(r["name"] == told["main"] and r["triggered"] for r in rows):
            said.append(f"{e['name']}: keeps the stages PoB is set to all the time, because {told['main']} is triggered and nothing says what you press to spend Mana: save it with plan --cycle")
            continue
        costs = {s["skill"]: s["cost"] for s in steps}
        line = stage_times(presses, costs, skill=e["name"], grows=e["grows"], step=(e["mana_share"] or 0) * m["mana"], every=e["every_s"], lasts=e["lasts"], factors=e["factors"], seconds=longest)
        power = [(t, at(line, t) * at(power, t)) for t in sorted({t for t, _ in (*line, *power)})]
        full = sum(b - a for (a, f), (b, _) in zip(line, [*line[1:], (longest, 0)]) if f == e["factors"][-1]) / longest
        said.append(f"{e['name']}: builds up to {len(e['factors']) - 1} stages again and again and has them all {full:.0%} of {longest:g} s; without stages the damage is {e['factors'][0] / e['factors'][-1]:.0%} of that with all"
                    + ("" if e["name"] in pressed or not e["lasts"] else "; it isn't in the cycle, so it is placed again as it ends, taking no time") + f" ({e['basis']}): {e['why']} [{e['source']}]")
    out, assumed = {}, []
    strikes, awake = frozenset(r["name"] for r in playing if r.get("strike") and not r["sustained"] and r["name"] in pressed), told.get("echoes") or []
    for e in awake:
        copies = " to ".join(dict.fromkeys(f"{e[c]:.1f}" for c in ("low", "high")))
        said.append(f"{e['name']}: {copies} more hits at {e['damage']:.0%} of the damage on each Strike " + (f"after {e['after']}" if e["after"] else f"within {e['needs_s']:.0f} s of {e['needs']}" if e["needs"] else "")
                    + (f", which finds {e['finds']:.1f} {e['charge']} Charges" if e["charge"] else "") + (f", likely {e['likely']:.1f}" if e["low"] != e["high"] else "") + f" ({e['basis']}): {e['why']} [{e['source']}]")
    said += told.get("asleep") or []
    for case in cases:
        echoes = [Echo(e["name"], strikes, e[case], e["damage"], e["after"], e["lasts"], e["needs"], e["needs_s"], e["wait"]) for e in awake]
        blows, triggers, changes, assumed = compose(playing, told, case, rows)
        key = repr((blows, triggers, echoes))
        same = next((c for c in out if out[c]["key"] == key), None)
        out[case] = out[same] if same else {**fights(blows, triggers, presses, changes, n=n, seed=seed, life=life, seconds=longest, ramp=ramp, echoes=echoes, power=power, impales=impales_of(playing), double=fight_rows.setting("aggravated") if any(
            c.event != "bleed" and c.does == "aggravate" for c in changes) and not any(c.event == "bleed" for c in changes) else 1.0), "key": key}
    for r in out.values():
        r.pop("key", None)
    return {"how": how, "cases": out, "assumed": [*said, *assumed], "left_out": left, "fights": n, "seed": seed}


def named_boss(pob, base: dict, monster: str, level: int = 0) -> dict:
    """A boss of the game by its name, without map modifiers: {"name", "level", "life", "takes": its life in the damage PoB shows now}."""
    import boss_kills
    import db
    places = db.game().execute("select min(a.level) from area_boss b join area a on a.id = b.area_id where b.boss = ? collate nocase and a.level > 0", (monster,)).fetchone()
    level = level or places[0] or 0
    if not level:
        raise ValueError(f"no area is known where {monster} is the boss: give the level to fight it at")
    boss = boss_kills.known(monster, level, 0)
    if not boss:
        raise ValueError(f"no monster is called anything like {monster}")
    dps = pob.with_settings({"enemyLevel": level, **{f"enemy{e.capitalize()}Resist": v for e, v in boss["resist"].items()}})["dps"]
    if dps <= 0:
        raise ValueError("PoB gives this loadout no damage")
    return {"name": boss["name"], "level": level, "life": boss["life"], "takes": boss["life"] * base["dps"] / dps}


def against(pob, info: dict, plan: dict | None = None, preset: str = "giga-juice", seconds: float = 0.0, n: int | None = None, seed: int | None = None, monster: str = "", level: int = 0) -> dict:
    """Simulate the loadout PoB is on, against a boss preset of juice_boss.py, a boss of the game by name, or for so many seconds. What agents get."""
    import juice_boss
    told, rows = facts(pob, info, plan), pob.parts(every=True)
    told |= {"ramp_share": ramp_share(pob, info["base"]["dps"], told["plan"]), "stages": stages(pob, info["base"], told, rows)}
    told = add_echoes(pob, info, told, rows)
    life, recovery, m = 0.0, 1.0, info["base"]
    if monster and not seconds:
        met = named_boss(pob, info["base"], monster, level)
        life, preset = met["takes"], f"{met['name']}, level {met['level']}, {met['life']:,.0f} life"
    elif not seconds:
        boss = juice_boss.build_boss(juice_boss.PRESETS[preset], "expected")
        t = juice_boss.live_ttk(pob, info, boss)
        if not t:
            raise ValueError("PoB gives this loadout no damage")
        life, recovery = t["ttk_exact_s"] * info["base"]["dps"], 1 - boss.get("life_recovery_less_pct", 0) / 100
        m = juice_boss.leeched(m, rows, boss, t["damage_skill"])
    r = simulate(rows, told, m, life=life, seconds=seconds, n=n, seed=seed, recovery=recovery)
    return {"pob_dps": info["base"].get("peak_dps", info["base"]["dps"]), "against": f"{seconds:g} s" if seconds else preset, "boss_life": life, "pob_leaves_out": leaves_out(rows, told), **r}


def quote(pob, info: dict, plan: dict | None = None) -> dict:
    """What has to stand beside PoB's number whenever it is quoted: {"leaves_out": what the build does that isn't in it, "low", "likely", "high": the average
    damage a second with it, played out for the length a search uses}. The three are None when PoB leaves nothing out that we know of."""
    out = {"leaves_out": [], **dict.fromkeys(CASES)}
    if info["base"]["dps"] <= 0:
        return out
    told, rows = facts(pob, info, plan), pob.parts(every=bool((plan or {}).get("counts")))
    out["leaves_out"] = leaves_out(rows, told)
    if out["leaves_out"]:
        told |= {"ramp_share": ramp_share(pob, info["base"]["dps"], told["plan"]), "stages": stages(pob, info["base"], told, rows)}
        told = add_echoes(pob, info, told, rows)
        r = simulate(rows, told, info["base"], seconds=fight_rows.setting("search_length"), n=int(fight_rows.setting("fights_in_check")))
        out |= {c: round(r["cases"][c]["dps"]) for c in CASES}
    return out


def short(x: float) -> str:
    return f"{x / 1e6:,.2f}M" if x >= 1e6 else f"{x / 1e3:,.0f}k" if x >= 1e5 else f"{x:,.0f}"


def beside(q: dict) -> str:
    """`quote` in words, to put behind a number of PoB."""
    if not q["leaves_out"]:
        return "Path of Building's number, and nothing we know of is missing from it"
    between = "" if q["high"] - q["low"] <= MOVES * q["likely"] else f", {short(q['low'])} to {short(q['high'])} by what isn't known"
    return f"Path of Building's number leaves out {'; '.join(q['leaves_out'])}. Played out with them: {short(q['likely'])} on average{between}"


def ramp_share(pob, dps: float, plan: dict) -> float:
    """What PoB's damage is at the start of a build-up, as a share of the whole."""
    if not plan.get("ramp") or dps <= 0:
        return 0.0
    return pob.with_settings({plan["ramp"]: float(plan.get("ramp_from") or 0)})["dps"] / pob.with_settings({plan["ramp"]: float(plan["ramp_to"])})["dps"]


def stages(pob, base: dict, told: dict, rows: list[dict]) -> list[dict]:
    """The rows of fight_stage this loadout has, with "factors": the damage at 0, 1, 2 ... stages against PoB's number as it is set, and how long it lasts."""
    have, out = {r["id"]: r for r in rows if r["picked"]}, []
    for e in fight_rows.stages(set(have)):
        if base["dps"] <= 0 or told["plan"].get("ramp") == e["setting"]:   # the plan says already how it builds up
            continue
        top = max(e["most"], int(float(pob.saved_form()["inputs"].get(e["setting"]) or 0)))
        factors = [pob.with_settings({e["setting"]: n})["dps"] / base["dps"] for n in range(top + 1)]
        if factors[-1] > factors[0] * 1.001:   # the skills that count do gain from it
            out.append({**e, "factors": factors, "lasts": pob_lasts(pob, have[e["pob_id"]])})
    return out


def pob_lasts(pob, row: dict) -> float:
    """Seconds the skill of this row stays, 0 without an end."""
    return next((c["duration"] for c in pob.costs() if c["name"] == row["name"]), 0.0)


# ---------------------------------------------------------------- as the score of a search
class Score:
    """What --average sim works with: judges PoB's numbers by the simulated average. fight_average.py starts it."""
    skills: list[str] = []

    def __init__(self, constants: dict | None = None):
        self.constants, self.known = constants or {}, {}
        self.fighters = self.constants.get("fighters", [])

    @staticmethod
    def work_out(pob, build: Path, loadout: str | None, plan: dict | None = None) -> dict:
        """What is worked out once at the start: which skills play and what of the loadout stays the same. plan: how it is played, else the saved one."""
        info = pob.load(build)
        loadout = loadout or info.get("loadout") or next(iter(pob.loadouts()), None)     # its plan is saved under its name
        info = pob.loadout(loadout) if loadout else info
        told, rows = facts(pob, info, fight_rows.plan_of(build, loadout) if plan is None else plan), pob.parts()
        told |= {"ramp_share": ramp_share(pob, info["base"]["dps"], told["plan"]), "stages": stages(pob, info["base"], told, rows)}
        told = add_echoes(pob, info, told, rows)
        playing, pressed, _ = in_play(rows, told)
        keep = {(r["group"], r["nth"], r["name"]) for r in rows if r["name"] in pressed or r["id"] in fight_rows.triggers() or any(r is p for p in playing)}
        cycle_of(rows, told)   # a cycle that can't be read stops here, before the search
        return {"told": told, "fighters": sorted(keep)}

    def renew(self, pob, build: Path, loadout: str) -> None:
        """Work it out again for a changed build that is open now, played as before: mana from remnants, Energy and what is set off can differ."""
        pob.rule = None   # what is worked out goes by PoB's own numbers
        try:
            self.constants = json.loads(json.dumps(self.work_out(pob, build, loadout, self.constants["told"]["plan"])))
        except ValueError:   # the change took away what the plan presses: put_on() calls that worth nothing
            pass
        finally:
            pob.rule = self
        self.known, self.fighters = {}, self.constants["fighters"]
        pob.watch()

    def put_on(self, m: dict) -> dict:
        rows = [{"ailments": {}, "skill_part": None, **r} for r in m.get("parts") or []]
        if not rows:
            return {**m, "peak_dps": m["dps"]}
        at = json.dumps([rows, m.get("mana"), m["mana_unreserved"], m["mana_regen"], m["mana_leech"], m.get("mana_flask"), m.get("mana_on_hit"), m.get("life_on_hit"), m["life"]], sort_keys=True)
        if at not in self.known:
            try:
                r = simulate(rows, self.constants["told"], m, seconds=fight_rows.setting("search_length"), n=int(fight_rows.setting("fights_in_search")))
                self.known[at] = {f"sim_{c}": x["dps"] for c, x in r["cases"].items()}
            except (ValueError, ZeroDivisionError):   # the cycle was read at the start, so this try took a skill it presses away or left it without a speed: worth nothing
                self.known[at] = dict.fromkeys((f"sim_{c}" for c in CASES), 0.0)
        found = self.known[at]
        return {**m, "peak_dps": m["dps"], "dps": found["sim_likely"], **found}


# ---------------------------------------------------------------- the command
def report(r: dict) -> str:
    cases, likely = r["cases"], r["cases"]["likely"]
    low, high = cases["low"]["dps"], cases["high"]["dps"]
    out = [f"{r['how']}, against {r['against']}" + (f" ({short(r['boss_life'])} life in PoB's numbers)" if r["boss_life"] else "")]
    out.append(f"  {short(likely['dps'])} DPS on average" + (f", {short(low)} to {short(high)} by what isn't known" if high - low > MOVES * likely["dps"] else "")
               + f"; PoB shows {short(r['pob_dps'])}" + (f", which leaves out {'; '.join(r['pob_leaves_out'])}" if r["pob_leaves_out"] else ""))
    out.append(f"  luck: one fight in ten below {short(likely['low_luck'])}, one in ten above {short(likely['high_luck'])}")
    if r["boss_life"]:
        out.append(f"  kill in {likely['time_s']:.1f} s" if likely["killed"] == 1 else f"  killed in {likely['killed']:.0%} of the fights within the time")
    for name, dps in sorted(likely["dps_by"].items(), key=lambda kv: -kv[1]):
        if dps > 0:
            hits, uses = likely["hits_ps"].get(name), likely["uses_ps"].get(name)
            out.append(f"  {short(dps):>9}  {name}" + (f", {hits:.2f} hits a second" if hits else "") + (f", set off {uses:.2f} times a second" if uses else "")
                       + (f", on the boss {likely['up'][name]:.0%} of the time" if name in likely["up"] else ""))
    out += ["Assumed:"] + [f"  - {a}" for a in dict.fromkeys([*r["assumed"], "every use hits" + ("" if any("you dodge once" in a for a in r["assumed"]) else ", and you never stop to dodge")])]
    if r["left_out"]:
        out.append("Not counted, because PoB hasn't picked these parts (count one with plan --counts \"<Skill: Part>\"): " + ", ".join(r["left_out"]))
    out.append(f"{r['fights']} fights, seed {r['seed']}: a model, not a recording")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    p = sub.add_parser("play", help="simulate a loadout")
    q = sub.add_parser("plan", help="save or show how a build is played on a boss")
    sub.add_parser("rows", help="the rows every simulation reads")
    for x in (p, q):
        x.add_argument("build", type=Path)
        x.add_argument("--loadout")
        x.add_argument("--cycle", help='what you press, over and over: "Engage*2, Falling Thunder+234" (mana_fight.py --help explains it)')
        x.add_argument("--extra-mana", type=float, help="mana a second PoB leaves out")
        x.add_argument("--ramp", help="a PoB setting that builds up in the fight, such as multiplierRage")
        x.add_argument("--ramp-from", type=float)
        x.add_argument("--ramp-to", type=float)
        x.add_argument("--ramp-seconds", type=float)
        x.add_argument("--counts", help='parts of skills to count that PoB has not picked, or with @ the hits a second of what PoB has no rate for: "Comet: Fire-Infused; Vivid Stampede@2.5"')
    p.add_argument("--preset", default="giga-juice", help="the boss (juice_boss.py list)")
    p.add_argument("--monster", default="", help="a boss of the game by name instead, without map modifiers")
    p.add_argument("--level", type=int, default=0, help="the level to fight --monster at, else where you first meet it")
    p.add_argument("--seconds", type=float, default=0.0, help="judge this long a fight instead of a boss's life")
    p.add_argument("--fights", type=int)
    p.add_argument("--seed", type=int)
    p.add_argument("--save", action="store_true", help="keep the result in the records database")
    p.add_argument("--json", action="store_true")
    q.add_argument("--why", help="needed to save")
    q.add_argument("--drop", action="store_true", help="take the saved plan back")
    a = ap.parse_args()
    if a.do == "rows":
        for t in ("fight_hit", "fight_trigger", "fight_echo", "fight_stage", "fight_release", "fight_compound", "pack_burst", "pack_skill", "fight_line", "fight_setting"):
            print(f"{t}:")
            for r in fight_rows._table(t):
                print("  " + "; ".join(f"{k} {v}" for k, v in r.items() if v not in (None, "")))
        return 0
    asked = {k: getattr(a, k) for k in fight_rows.PLAN if getattr(a, k) is not None}
    if a.do == "plan":
        if asked or a.drop:
            if not a.why:
                ap.error("say why with --why")
            print("saved:", json.dumps(fight_rows.save_plan(a.build, a.loadout or "*", {} if a.drop else asked, a.why), ensure_ascii=False))
        else:
            print("\n".join(json.dumps({k: v for k, v in r.items() if v is not None and k not in ("build", "at", "line")}, ensure_ascii=False) for r in fight_rows.plans(a.build).values()) or "no plan saved")
        return 0
    from pob_headless import Pob, PobError
    try:
        with Pob() as pob:
            info = pob.load(a.build)
            if a.loadout:
                if a.loadout not in pob.loadouts():
                    ap.error(f"no loadout '{a.loadout}'; it has {', '.join(pob.loadouts()) or 'none'}")
                info = pob.loadout(a.loadout)
            r = against(pob, info, {**fight_rows.plan_of(a.build, a.loadout), **asked}, a.preset, a.seconds, a.fights, a.seed, a.monster, a.level)
    except (PobError, ValueError, KeyError, OSError) as e:
        print(f"could not simulate {a.build.name}: {e}", file=sys.stderr)
        return 1
    print(json.dumps(r, indent=1) if a.json else f"{a.build.name}{', ' + a.loadout if a.loadout else ''}: {report(r)}")
    if a.save:
        c = r["cases"]
        print("saved as", fight_rows.save_run({"build": fight_rows.key(a.build), "loadout": a.loadout, "boss": r["against"], "cycle": r["how"], "pob_dps": round(r["pob_dps"]),
                                               **{k: round(c[k]["dps"]) for k in CASES}, "seconds": round(c["likely"]["time_s"], 1), "fights": r["fights"], "seed": r["seed"]}))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
