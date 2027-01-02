#!/usr/bin/env python3
"""How fast a build clears a screen of packs, and what a spread or explosion adds to it.

  python tools/pack_clear.py <build.xml> [--loadout "<name>"] [--skill "Viper's Bite"]
  python tools/pack_clear.py <build.xml> --with "Bursting Plague" --with "Herald of Plague"     as if the build had these too
  python tools/pack_clear.py <build.xml> --with "Splash Damage" --without "Bursting Plague"
  python tools/pack_clear.py bursts                                                             the spreads and explosions it knows

You walk from pack to pack at the build's speed and use one skill. Its hits, crits, area and poison are PoB's, against a normal monster instead of a
boss and without the debuffs typed into the settings. Poison goes on killing after you leave; Necrotic Poison is never spread.
"busy" is until nothing on the screen needs another use, "dead" until the last one dies. The packs, their monsters and the screen are the same for every
build and mostly our own estimates (rows pack_* in schema/fights.sql): trust the comparison more than the seconds.
Plague Bearer is counted when the build has it: let go as soon as it is full and somebody stands in its reach.
A skill that uses up charges takes the rest of its saved cycle along with each use (changing weapons takes no time [R-0714]); grenades explode when their fuse is out.
Not in it: other skills beside the one, freezing, mana, monsters that move or resist, curses put on by hand, and ailments other than poison.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_stages  # noqa: E402
import db  # noqa: E402
import fight_rows  # noqa: E402
from pack_play import Burst, Skill, Store, clears  # noqa: E402

SERPENT = re.compile(r"([\d.]+)% chance to create an additional serpent to attack a different target at least ([\d.]+) metres")
STORES = re.compile(r"Stores ([\d.]+)% of damage per second of Poisons, up to ([\d,]+)")
SHARDS = "ShatteringPalmExplosionPlayer"
FISSURES = re.compile(r"creates? (an|\d+) additional fissures?\b", re.I)
MORE_FISSURES = re.compile(r"([\d.]+)% (?:surpassing )?chance to create an additional fissure", re.I)
BURNS = re.compile(r"Ignites as though dealing \+?([\d.]+)% of\s+Overkill damage")
WILDFIRE = re.compile(r"Ignites inflicted by Supported Skills Spread to other\s+enemies that stay within ([\d.]+) metres")
CHAINED = re.compile(r"deal (\d+)% less (?:Hit )?damage after Chaining", re.I)
PIERCED = re.compile(r"deal (\d+)% less Damage (?:if they've Pierced|for each Enemy they Pierce)", re.I)
WAITS = re.compile(r"Explodes after enemy is dealt damage equal to \d+% of its Ailment Threshold")
STORE = "PlagueBearerNovaPlayer"
DEBUFFS = re.compile(r"^(conditionEnemy|multiplier.*(Enemy|Wither)|.*OnEnemy)", re.I)


def field_of(level: int, area: int = 0) -> dict:
    """The screen every build is judged on, for a character of this level, or in an area of the level given."""
    s = fight_rows.setting
    area = area or min(level, int(s("pack_level")))
    life = db.game().execute("select life from monster_base where level = ?", (area,)).fetchone()[0]
    return {"area_level": area, "life": life * (s("pack_life_more") if area >= 65 else 1), "packs": int(s("pack_packs")), "size": int(s("pack_size")), "spread": s("pack_spread"), "magic": s("pack_magic"),
            "magic_life": s("pack_magic_life"), "wide": s("screen_wide"), "high": s("screen_high")}


def bursts_of(lines: list[str], more=(), less=()) -> list[dict]:
    """The rows of pack_burst whose words stand on something the build has, with those named in `more` and without those in `less`."""
    rows, text = fight_rows.bursts(), "\n".join(lines)
    known = {r["name"].lower(): r for r in rows}
    if unknown := [n for n in (*more, *less) if n.lower() not in known]:
        raise ValueError(f"no spread or explosion called {', '.join(unknown)}; there is {', '.join(r['name'] for r in rows)}")
    has = lambda r: re.search(re.escape(r["line"]).replace(r"\#", r"[\d.]+").replace("#", r"[\d.]+").replace(r"\ ", r"\s+"), text, re.I)  # noqa: E731
    out = [r for r in rows if has(r) or r["name"].lower() in {n.lower() for n in more}]
    return [dict(r) for r in out if r["name"].lower() not in {n.lower() for n in less}]


def sized(pob, b: dict, said: list[dict], name: str, k: float) -> list[dict]:
    """This spread or explosion with Path of Building's own damage for it, which grows with the build's; once for each skill whose ignites set it off."""
    which = b["pob_id"] or ("EnemyExplode" if b["does"] == "explode" else "")
    parts = [r for r in pob.parts(every=True) if r["id"] == which and r["plain"] > 0 and (b["pob_id"] or "Ignoring Chance" in (r.get("part") or ""))]
    r = max(parts, key=lambda r: r["plain"], default=None)
    if r:
        if wide := next((x for c in pob.costs() if c["name"] == r["name"] and (x := c["detail"].get("radius"))), 0.0):
            b |= {"radius_m": wide, "radius_basis": "client"}
        if b["does"] == "blast":
            b |= {"flat": r["plain"] * k, "flat_crit": r["crit_hit"] * k, "crit": r["crit"] / 100}
        elif r.get("foe_life"):
            b["life_share"] = r["plain"] * k / r["foe_life"]
    elif b["does"] == "blast":
        raise ValueError(f"Path of Building shows no damage for {b['name']} here: put it in with try_out.py first")
    if b["needs"] != "ignite":
        return [b]
    mine = [x for x in said if x.get("from") == b["name"] or b["line"].split("#")[0] in x["line"]]
    chance = next((float(m[1]) / 100 for x in mine if (m := re.search(r"have (\d+)% chance", x["line"]))), b["chance"])
    by = list(dict.fromkeys(n for x in mine for n in (x.get("inside") or ()))) or [name]
    return [{**b, "chance": chance, "lit": "hit" if n == name else n} for n in by]


def store_of(pob, k: float) -> Store | None:
    """Plague Bearer as this build has it, against an enemy that takes k times what PoB shows."""
    import charge_budget
    r = next((r for r in pob.parts(every=True) if r["id"] == STORE and r["picked"]), None)
    line = next((m for x in charge_budget.lines_of(pob)[0] if r and x.get("skill") == r["name"] and (m := STORES.search(x["line"]))), None)
    if not line:
        return None
    most, poison = float(line[2].replace(",", "")), r["ailments"].get("poison") or {}
    radius = next((c["detail"].get("radius", 0.0) for c in pob.costs() if c["name"] == r["name"] and c["detail"].get("radius")), 0.0)
    return Store(r["name"], float(line[1]) / 100, most, min(most, r["plain"] * k), radius, r["cast"] or 1.0, poison.get("plain", 0.0) * k, poison.get("seconds", 0.0))


def fissures(lines: list[str]) -> float:
    """How many fissures one use makes, 2.3 for two and a 30% chance of a third. What a jewel gives to passives near it isn't counted."""
    mine = [x for x in lines if "in radius" not in x.lower()]
    sure = sum(1 if m[1].lower() == "an" else int(m[1]) for x in mine if "chance" not in x.lower() for m in FISSURES.finditer(x))
    return 1 + sure + sum(float(m[1]) for x in mine for m in MORE_FISSURES.finditer(x)) / 100


def shape(s: Skill, row: dict, weapon: float) -> None:
    """Gives the skill the shape its row of pack_skill tells, with the area this build has. weapon: how far the weapon reaches, metres."""
    if row.get("shape") == "line":
        k = s.radius / row["base_m"] if s.radius else 1.0
        s.line, s.half, s.splash, s.radius = row["length_m"] * k, row["half_m"] * k, (row["beside_m"] or 0) * k, 0.0
        s.fan = row.get("fan_deg") or 0.0
    elif row.get("shape") == "circle":
        s.radius = row["half_m"] * (s.radius / row["base_m"] if s.radius else 1.0)
    elif row.get("shape") == "around":
        s.walking, s.radius = True, s.radius or weapon


def ring(s: Skill, row: dict, parts: list[dict], more: float) -> None:
    """A blast that throws small ones around itself, each with the damage PoB gives that part. parts: every stat set of the skill, as its groups show them.
    more: as in store_of()."""
    big, small = (next(x for x in parts if x["set"] == n) for n in (1, 2))
    shown = min((x for x in parts if x["picked"]), key=lambda x: x["group"], default=big)["set"]     # whose radius PoB gave
    k = s.radius / row["base_m" if shown == 1 else "beside_m"] if s.radius else 1.0
    s.hit, s.crit_hit, s.fuse = big["plain"] * more, big["crit_hit"] * more, big["detonation"]
    s.radius, s.ring_radius, s.ring, s.ring_near, s.ring_far = row["base_m"] * k, row["beside_m"] * k, int(small["projectiles"]), row["half_m"], row["length_m"]
    s.ring_share, s.ring_fuse = small["plain"] / big["plain"], small["detonation"]


def needed_first(pob, info: dict, name: str, types: list[str]) -> tuple[float, float, str]:
    """(seconds, how near you stand, what is said about it) of the presses each use of this skill needs before it: the rest of its saved cycle where it uses up charges."""
    import mana_fight
    cycle = fight_rows.plan_of(pob.file, info.get("loadout")).get("cycle") if pob.file else None
    if "RequiresCharges" not in types:
        return 0.0, 0.0, f"the rest of the saved cycle ({cycle}) isn't pressed on packs" if cycle and "," in cycle else ""
    if not cycle or name not in cycle:
        return 0.0, 0.0, f"{name} uses up charges, and no saved plan says what builds them: that time isn't in it, so this is too fast. Save it with fights.py plan --cycle"
    costs = pob.costs()
    steps = [s for s in mana_fight.read_cycle(cycle, costs, name, 0.0) if not s.get("keep")]
    others = [s for s in steps if s["skill"] != name]
    near = min((c["detail"].get("range") or 0.0 for c in costs if c["name"] in {s["skill"] for s in others} and c["detail"].get("range")), default=0.0) or fight_rows.setting("strike_reach")
    seconds = sum(s["seconds"] for s in others) / max(1, sum(s["skill"] == name for s in steps))
    return seconds, near, f"{seconds:.2f} s before each use for the rest of the saved cycle ({cycle})"


def on_one(s: Skill, field: dict) -> dict:
    """Uses it takes to kill a single monster by average hits alone, without its poison or anything around it."""
    use = max(1.0, s.jumps) * s.thrown * s.hits * (s.hit * (1 - s.crit) + s.crit_hit * s.crit)
    uses = lambda life: math.ceil(life / use - 1e-9) if use else None  # noqa: E731
    return {"normal": uses(field["life"]), "magic": uses(field["life"] * field["magic_life"])}


def freeze_bar(pob, name: str, level: int) -> float:
    """How much of a normal monster's Freeze bar one hit fills, in percent."""
    return max((r["freeze"] for r in pob.ailments([name], {"enemyIsBoss": "None", "enemyLevel": level})["skills"]), default=0.0)


def carried(pob, main: str) -> str:
    """What the main skill sets off each time it is used, when that hits harder than the skill itself, such as Thunderstep's slam on a leap."""
    rows, sets_off = pob.parts(), fight_rows.triggers()
    size = lambda r: r["plain"] * (r["hits_ps"] / r["speed"] if r["speed"] else r["mult"])  # noqa: E731
    own = max((size(r) for r in rows if r["name"] == main), default=0.0)
    found = [r for r in rows if (t := sets_off.get(r["id"])) and t["event"] == "use" and t["by"] == "other" and r["speed"] and size(r) > own]
    return max(found, key=size)["name"] if found else ""


def measure(pob, info: dict, skill: str = "", more=(), less=(), n: int | None = None, area: int = 0) -> dict:
    """The clear of the loadout PoB is on, with one skill (else the main skill). area: the area's level; left out, that of its stage's maps."""
    import charge_budget
    name = skill or carried(pob, info["context"]["main_skill"]) or info["context"]["main_skill"]
    rows = [r for r in pob.parts([name] if skill else ()) if r["name"] == name and (r["plain"] > 0 or r["ailments"])]
    if not rows:
        raise ValueError(f"PoB has no damage for a skill called {name} in this loadout")
    r = max(rows, key=lambda r: (r["picked"], bool(r.get("counted")), r["hits_ps"]))
    said = [x for x in charge_budget.lines_of(pob)[0]]
    mine = "\n".join(x["line"] for x in said if x.get("skill") == name)
    if m := WAITS.search(mine):
        raise ValueError(f"{name} deals nothing until other damage sets it off ({m[0].lower()}), so it can't clear alone: ask for the skill that does")
    lines = [x["line"] for x in said if not x["gem"] or not x.get("support") or name in (x.get("inside") or ()) or x.get("skill") == name]
    known, level = fight_rows.pack_skill(r["id"]), info["context"]["level"]
    if known.get("terrain_part") and r.get("part") == known["terrain_part"]:
        raise ValueError(f"PoB is on {name}'s {r['part']}, which goes off only on terrain [{known['source']}]: it clears nothing in the open. Give the skill \"stat_set\": 1 in the plan and measure that")
    boss = None if area else build_stages.boss(info.get("loadout") or "", level)
    field = field_of(level, area or (min(int(boss["monster_level"]), int(fight_rows.setting("pack_level"))) if boss else 0))
    types = pob.show(name)["context"]
    pob.watch([name])
    radius = ((pob.eval().get("skills") or {}).get(name) or {}).get("radius") or 0.0
    debuffs = [k for k in pob.saved_form()["inputs"] if DEBUFFS.search(k)]
    shown = pob.with_settings()["dps"]
    fresh = pob.with_settings({"enemyIsBoss": "None", "enemyLevel": field["area_level"]}, defaults=debuffs)["dps"]
    bar = freeze_bar(pob, name, field["area_level"])
    pob.show(info["context"]["main_skill"])
    k = fresh / shown if shown else 1.0
    poison = r["ailments"].get("poison") or {}
    each = r["hits_ps"] / r["speed"] if r["speed"] else r["mult"]
    extra = SERPENT.search(mine)
    melee = "Melee" in types["skill_types"]
    s = Skill(seconds=max(r["cast"] or 0, 1 / r["speed"] if r["speed"] else 0) or 1.0, hit=r["plain"] * k, crit_hit=r["crit_hit"] * k, crit=r["crit"] / 100, hits=each, radius=radius, targets=max(1, int(r["projectiles"] or 1)),
              reach=known.get("reach_m") or fight_rows.setting("strike_reach" if melee else "far_reach"), lo=r["lo"], hi=r["hi"], poison=poison.get("plain", 0) * k, poison_crit=poison.get("crit", 0) * k,
              poison_chance=poison.get("on_hit", 0) / 100, poison_crit_chance=poison.get("on_crit", 0) / 100, poison_s=poison.get("seconds", 0), poison_most=int(poison.get("most") or 0),
              necrotic="Poison inflicted is Necrotic" in mine, first=known.get("first") or 0, extra=float(extra[1]) / 100 if extra else 0.0, extra_gap=float(extra[2]) if extra else 2.0,
              grows=known.get("grows") or 0.0, grows_most=known.get("grows_most") or 0.0,
              fuse=(r.get("detonation") or 0.0) if {"Grenade", "Hazard"} & set(types["skill_types"]) else 0.0)
    if "Projectile" in types["skill_types"] and not radius:
        kept = lambda rx: 1 - float(m[1]) / 100 if (m := rx.search("\n".join(lines))) else 1.0  # noqa: E731
        s.chains, s.chain_reach, s.chain_share = r.get("chains") or 0.0, fight_rows.setting("chain_reach"), kept(CHAINED)
        s.pierces, s.pierce_share = r.get("pierces") or 0.0, kept(PIERCED)
    strikes, waited = r.get("strikes") or 1, ""
    if known.get("shape") == "jumps":
        s.jumps, s.per_kill, s.per_magic, s.climbs = strikes, known["per_kill"], known["per_magic"], known["climbs"]
        s.radius = s.radius or known["reach_m"]
    elif strikes > 1:                       # PoB's speed is that of one strike, and a use is all of them
        s.seconds, s.hits = strikes / r["speed"], s.hits * strikes
    if s.fuse:
        s.thrown, s.hits = each, 1.0
    if known.get("shape") == "ring":
        ring(s, known, [x for x in pob.parts([name], every=True) if x["name"] == name], k)
    if known.get("shape") == "shards":
        blast = max((x for x in pob.parts() if x["id"] == SHARDS), key=lambda x: x["plain"], default=None)
        if not blast:
            raise ValueError(f"PoB shows no Explosion beside {name}, so its shards can't be counted")
        wide = s.radius / known["base_m"] if s.radius else 1.0
        s.coat, s.shard_radius, s.shard_hit, s.shard_crit_hit, s.radius, s.splash = known["base_m"] * wide, known["beside_m"] * wide, blast["plain"] * k, blast["crit_hit"] * k, 0.0, 0.0
    s.before, s.before_reach, waited = needed_first(pob, info, name, types["skill_types"])
    store = store_of(pob, k)
    if store and store.name.lower() in {n.lower() for n in less}:
        store = None
    named = lambda names: [n for n in names if n.lower() != "plague bearer"]  # noqa: E731
    if not store and len(named(more)) < len(more):
        raise ValueError("Plague Bearer is counted only when the build has it: its store depends on the gem's level. Put it in with try_out.py or in a copy")
    found = bursts_of(lines, named(more), named(less))
    beside = {b["name"] for b in found}         # a support in a Herald that is counted works there, such as Fiery Death on what Herald of Ash lights
    found += [b for b in bursts_of([x["line"] for x in said if beside & {x.get("skill"), *(x.get("inside") or ())}], less=named(less)) if b["name"] not in beside]
    for b in found:
        if b["does"] == "burn":
            own = [x["line"] for x in said if x.get("skill") == b["name"] or b["name"] in (x.get("inside") or ())]
            b["life_share"] = max((float(m[1]) / 100 for x in own if (m := BURNS.search(x))), default=b["life_share"])
            b["wild"] = next((float(m[1]) for x in own if (m := WILDFIRE.search(x))), 0.0)
        if m := re.search(rf"{re.escape(b['line'])}\s*(\d+) enemies within ([\d.]+) metres", "\n".join(lines)):
            b["most"], b["radius_m"] = int(m[1]), float(m[2])    # at the gem's own level
    if sum(b["does"] == "explode" and not b["pob_id"] for b in found) > 1:     # PoB shows the damage of one of them
        found = [x for b in found for x in (sized(pob, b, said, name, k) if b["pob_id"] else [b])]
    else:
        found = [x for b in found for x in sized(pob, b, said, name, k)]
    lights = r["ailments"].get("ignite")
    if lights:
        s.ignite, s.ignite_crit, s.ignite_chance, s.ignite_s = lights["plain"] * k, lights["crit"] * k, (lights.get("on_hit") or 0) / 100, lights["seconds"]
        s.ignite_wild = next((float(m[1]) for x in said if x.get("skill") == name and (m := WILDFIRE.search(x["line"]))), 0.0)
    splash = next((b for b in found if b["does"] == "splash" and r["strike"]), None)
    found = [b for b in found if b["does"] != "splash" or b is splash]
    s.splash = splash["radius_m"] if splash else 0.0
    if known.get("shape") in ("line", "around", "circle"):
        shape(s, known, max((c["detail"].get("range") or 0.0 for c in pob.costs() if c["name"] == name), default=0.0) or fight_rows.setting("strike_reach"))
    if s.fan:
        s.lines = fissures(lines)
    bursts = [Burst(b["name"], b["does"], b["chance"], b["radius_m"], b["life_share"] or 0.0, b["most"] or 0, b["needs"] or "", b["area_more"] or 0.0, b.get("wild", 0.0),
                    b.get("lit", ""), b.get("flat", 0.0), b.get("flat_crit", 0.0), b.get("crit", 0.0)) for b in found if b is not splash]
    speed = 3.7 * info["base"]["move"]
    play = lambda: clears(s, bursts, n=n or int(fight_rows.setting("pack_screens")), seed=int(fight_rows.setting("seed")), speed=speed, store=store, **{a: b for a, b in field.items() if a != "area_level"})  # noqa: E731
    slow = s.seconds
    if r.get("burst"):                      # a limit on what lies there at once slows only those uses that come after it is reached
        s.seconds = r["burst"]
    got = play()
    if r.get("burst") and got["uses"] > r["burst_uses"]:
        s.seconds = slow
        got = play()
    assumed = [f"{b['name']}: {b['why']} [{b['source']}]" + ("; its radius is our estimate" if b["radius_basis"] == "estimate" else "") for b in found]
    if store:
        assumed.append(f"{store.name}: PoB's store of {store.most:,.0f}, filled by {store.share:.0%} of the poison damage a second, what is left goes on to the next screen, let go once full over {store.radius:g} m around you [skills/plague-bearer]")
    if known:
        assumed.append(f"{name}: {known['why']} [{known['source']}]")
    if not radius and not splash and not known.get("shape"):
        assumed.append(f"PoB gives {name} no area, so one use hits {s.targets} at most, one for each projectile")
        if s.chains or s.pierces:
            assumed.append(f"each goes on through {s.pierces:g} behind it and jumps {s.chains:g} times to one within {s.chain_reach:g} m (our estimate); forks aren't in it")
    if waited:
        assumed.append(waited)
    if s.fuse:
        assumed.append(f"it explodes {s.fuse:g} s after the throw" + (f", its small ones {s.ring_fuse:g} s after that" if s.ring else "") + ", and you go on to other packs meanwhile")
    others = [a for a in r["ailments"] if a not in ("poison", "ignite")]
    if others:
        assumed.append(f"{', '.join(others)} isn't in it, so this is too slow if that does the killing")
    return {**{x: field[x] for x in ("packs", "size", "wide", "high")}, "skill": name, "area_level": field["area_level"], "life": round(field["life"]), "against_normal": k, "radius_m": s.radius, "line_m": s.line, "lines": s.lines, "beside_m": s.splash, "walking": s.walking, "reach_m": s.reach, "necrotic": s.necrotic, "walks": speed, "packs": field["packs"], "size": field["size"], "use_s": s.before + s.seconds * max(1.0, got["strikes"]), "coat_m": s.coat, "shard_m": s.shard_radius, "ring": s.ring, "ring_m": s.ring_radius, "ring_far": s.ring_far, "strikes": got["strikes"], **got, "uses_to_kill_one": on_one(s, field), "hits_to_freeze_a_normal_one": math.ceil(100 / bar - 1e-9) if bar > 0 else None,
            "bursts": list(dict.fromkeys(b["name"] for b in found)) + ([store.name] if store else []), "assumed": assumed}


def covers(r: dict) -> str:
    beside = f", and {r['beside_m']:.1f} m around each it hits" if r["beside_m"] else ""
    if r["strikes"]:
        return f"{r['strikes']:.0f} strikes on one enemy after another within {r['radius_m']:g} m"
    if r["coat_m"]:
        return f"{r['coat_m']:.1f} m around the target with shards that blow up over {r['shard_m']:.1f} m at the next damage, from {r['reach_m']:g} m away"
    if r["ring"]:
        return f"{r['radius_m']:.1f} m around the target and {r['ring']} blasts of {r['ring_m']:.1f} m up to {r['ring_far']:g} m from it, from {r['reach_m']:g} m away"
    if r["walking"]:
        return f"{r['radius_m']:.1f} m around you while you walk{beside}"
    if not (r["line_m"] or r["radius_m"] or r["beside_m"]):
        return f"only what it hits, from {r['reach_m']:g} m away"
    return ((f"{r['lines']:g} lines of {r['line_m']:.1f} m" if r["lines"] > 1 else f"a line of {r['line_m']:.1f} m") if r["line_m"] else f"{r['radius_m']:g} m around the target") + f"{beside}, from {r['reach_m']:g} m away"


def report(r: dict) -> str:
    out = [f"{r['skill']} on a screen of packs, area level {r['area_level']}, {r['life']:,} life for a normal monster:",
           f"  {r['packs_ps']:.2f} packs a second: busy {r['busy']:.1f} s with {r['uses']:.0f} uses, all dead after {r['seconds']:.1f} s (give or take {r['give_or_take']:.1f})" + (f", {r['let_go']:.1f} of the uses let go of Plague Bearer" if r["let_go"] else "") + (f", {r['left']:.1f} still alive" if r["left"] else ""),
           f"  {r['first']:.0%} of the screen is dead or dying after the first real hit, {(r['packs'] * r['size'] - r['left']) / max(r['uses'], 1):.1f} monsters die for each use; one use covers " + covers(r),
           "  one monster by hits alone: " + ", ".join(f"{k} {n} use{'s' * (n != 1)}" for k, n in r["uses_to_kill_one"].items() if n)
           + (f"; a normal one is Frozen after {r['hits_to_freeze_a_normal_one']} hit{'s' * (r['hits_to_freeze_a_normal_one'] != 1)}" if r["hits_to_freeze_a_normal_one"] else "")
           + ". Rare monsters: no table gives their life",
           "  killed by: " + ", ".join(f"{k} {v:.0%}" for k, v in r["by"].items()) + (" (its poison is Necrotic and never spreads)" if r["necrotic"] else ""),
           f"  spreads and explosions counted: {', '.join(r['bursts']) or 'none'}", "Assumed:"]
    out += [f"  - {t}" for t in r["assumed"]]
    out.append(f"  - PoB's damage times {r['against_normal']:.2f}, for a normal monster without the debuffs typed into the settings")
    out.append(f"The screen ({r['packs']} packs of {r['size']} on {r['wide']:g} by {r['high']:g} m) is our estimate and the same for every build: compare builds with it, don't quote the seconds as measured")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", help="a PoB file, or bursts")
    ap.add_argument("--loadout")
    ap.add_argument("--skill", default="")
    ap.add_argument("--with", dest="more", action="append", default=[], metavar="NAME", help="count this spread or explosion too")
    ap.add_argument("--without", dest="less", action="append", default=[], metavar="NAME")
    ap.add_argument("--area", type=int, default=0, metavar="LEVEL", help="the area's level, 65 to 69 for map tiers 1 to 5 (default: the maps of the loadout's stage)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.build == "bursts":
        for b in fight_rows.bursts():
            print(f"{b['name']}: {b['does']}, {b['chance']:.0%}, {b['radius_m']:g} m ({b['radius_basis']})" + (f", needs {b['needs']}" if b["needs"] else "") + f". {b['why']} [{b['source']}]")
        return 0
    from pob_headless import Pob, PobError
    try:
        with Pob() as pob:
            info = pob.load(Path(a.build))
            info = pob.loadout(a.loadout) if a.loadout else info
            r = measure(pob, info, a.skill, a.more, a.less, area=a.area)
    except (PobError, OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else report(r))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
