#!/usr/bin/env python3
"""Ailments, both ways: whether a build really puts them on a boss, how strongly and how often, what waits for them, and what each does to the character.

  python tools/ailments.py <build.xml> [--loadout "<name>"] [--boss giga-juice] [--json]

First half: each skill counted in Full DPS on a plain and on the juiced boss (tools/juice_boss.py; its level, resistances and raised
ailment threshold included): the chance of one hit, the magnitude, the share of the fight it is up, and Freezes with the
threshold that rises after each. Then what those events feed: Energy of Cast on Elemental Ailment and the other meta gems, and every
line that waits for a Freeze, Shock or Ignite. Second half: what a hit that takes half the life and Energy Shield leaves behind, and
what the build has against it: immunity, avoidance, a shorter duration, a high threshold, a charm, recovery.

build_check.py runs this for every loadout. PoB has these numbers for an enemy without raised thresholds and counts a ticked
"enemy is Shocked" all the time; the rest is worked out here [mechanics/shock-and-chill, buildup-and-stun, ignite, bleed, poison].
Assumed: every skill in Full DPS is used all the time at its counted rate, hits come evenly spaced, and each Freeze raises the next one's threshold by 500%
for 14 s (client constants, stacking as PoB does it, not measured). Skills of minions and of totems aren't counted.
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
import juice_boss  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

SHOCK, CHILL_LEAST = 20, 30                 # % more damage taken; chills under this are ignored [mechanics/shock-and-chill]
FROZEN_S, HARDER, HARDER_S = 4, 5.0, 14     # a boss's Freeze, and what each one adds to the threshold for how long [R-0241]
ELECTROCUTED_S = 5
HELD_S = {"pin": 3, "heavy stun": 2}       # [mechanics/buildup-and-stun]; each one makes the next as much harder as a Freeze does (assumed: the text says "harder")
MAP_BOSS_POISE = 6 * 3.13                   # how much harder a map boss is to freeze than a normal monster of its level (PoB)
PACK_LEAST = 2                              # % of the bar one hit must fill on a normal monster for a Freeze to count as possible there at all
NO_BOSS_S = 20                              # length of a fight nobody worked out, as in the campaign
HALF = 0.5                                  # the hit the second half looks at: it takes this share of life and Energy Shield
KINDS = ("shock", "chill", "freeze", "electrocute", "ignite", "bleed", "poison")
SAID = {"shock": "Shock", "chill": "Chill", "freeze": "Freeze", "electrocute": "Electrocute", "ignite": "Ignite", "bleed": "Bleeding", "poison": "Poison",
        "corrupted blood": "Corrupted Blood"}
WORD = {"shock": r"shock(?!wave)\w*", "chill": r"chill\w*", "freeze": r"fr(?:eez|oz)\w*", "electrocute": r"electrocut\w*", "ignite": r"ignit\w*", "bleed": r"bleed\w*",
        "poison": r"poison\w*", "corrupted blood": r"corrupted blood"}
# A PoB setting that says the enemy has an ailment, or had one lately.
SETTING = re.compile(r"^(?:condition|multiplier)(?:Enemy)?(?:On)?(Shock|Chill|Fr(?:ee|o)z|Electrocut|Ignit|Burning|Bleed|Poison)\w*|^(Shock|Chill)Stacks$")
NOT_SELF = re.compile(r"Enemy|Stacks$|Applied")
# Lines that put an ailment on enemies without a hit's own damage doing it.
GIVES = r"(?:chance to {w}|always {w}|{w} (?:nearby |all )?(?:enem|target)|(?:inflict|appl|caus|creat|leav|trail|spread|contribut)\w*\b[^.\n]*{w}|{w} ground|{w} as though)"
NOT_GIVEN = re.compile(r"\b(?:on you|you are|yourself|immun\w*|avoid|cannot|can't|against|consum\w*|magnitude|duration|threshold)\b", re.I)
WAITS = re.compile(r"\bwhen you ((?:(?:Freeze|Shock|Ignite|Chill|Electrocute|Poison|Pin|inflict Bleeding|cause Bleeding)(?:, | or | and |,? )?)+)", re.I)
EATS = re.compile(r"\bconsum\w+ (?:an? |all |the )?((?:(?:Freeze|Shock|Ignite|Chill|Poison|Bleeding|Electrocution)(?:, | or | and |,? )?)+)", re.I)
AILMENT_METAS = {"Cast on Elemental Ailment", "Elemental Invocation"}
CHARMS = {"Thawing Charm": "freeze", "Staunching Charm": "bleed", "Antidote Charm": "poison", "Dousing Charm": "ignite", "Grounding Charm": "shock", "Silver Charm": "chill"}


def kinds_in(text: str) -> list[str]:
    return [k for k in KINDS if re.search(rf"\b{WORD[k]}", text, re.I)]


def setting_kind(var: str) -> str | None:
    """Which ailment a PoB setting claims for the enemy; None for any other setting, one about yourself included."""
    m = SETTING.search(var)
    if not m or not NOT_SELF.search(var) or re.search("Ground|Killed", var):
        return None
    return "ignite" if m[1] == "Burning" else kinds_in(m[1] or m[2])[0]


# --- on the enemy ---------------------------------------------------------------------------------------------------------------

def share_up(hits_ps: float, chance: float, lasts: float, fight: float) -> float:
    """The share of a fight an ailment is up: even hits from the first moment, each putting it on with this chance (0 to 1) for lasts seconds."""
    if min(hits_ps, chance, lasts, fight) <= 0:
        return 0.0
    reach, hits = max(1.0, lasts * hits_ps), fight * hits_ps        # how many of the last hits still count, and how many the fight has
    cover = min(1.0, lasts * hits_ps)                               # slower hits than it lasts leave a gap
    miss = max(0.0, 1 - chance)     # a chance added up from several skills can round to just over 1
    before = min(reach, hits)
    rising = before - (miss * (1 - miss ** before) / (1 - miss) if miss else 0.0)
    return min(1.0, cover * (rising + max(0.0, hits - reach) * (1 - miss ** reach)) / hits)


def freezes(buildup_ps: float, hits_ps: float, lasts: float, fight: float) -> dict:
    """Plays the bar out: how many Freezes a fight sees, when the first comes, and the share of the fight frozen."""
    if buildup_ps <= 0 or hits_ps <= 0:
        return {"count": 0, "first_s": None, "share": 0.0}
    hits_ps = min(hits_ps, 50.0)            # more hits than that change nothing but the time this takes
    each, step = buildup_ps / hits_ps, 1 / hits_ps
    t, bar, frozen, ends, first, count = 0.0, 0.0, 0.0, [], None, 0
    while t < fight:
        ends = [e for e in ends if e > t]
        bar += each / (1 + HARDER * len(ends))
        if bar >= 100 - 1e-9:
            first, count, bar = t if first is None else first, count + 1, 0.0
            frozen += min(lasts, fight - t)
            ends.append(t + HARDER_S)
            t += max(lasts, step)
        else:
            t += step
    return {"count": count, "first_s": first, "share": min(1.0, frozen / fight)}


def chill_of(s: dict) -> tuple[float, float]:
    """Chance and magnitude (%) of the Chill of one hit, the weaker ones the game ignores left out."""
    plain, crit = (min(s["chill_max"], 100 * d / s["threshold"] * s["chill_mult"]) if s["threshold"] else 0.0 for d in (s["cold"], s["cold_crit"]))
    if plain >= CHILL_LEAST:
        return 100.0, plain
    return (s["crit"], crit) if crit >= CHILL_LEAST else (0.0, 0.0)


def times(skills: list[dict], counted: list[tuple[str, float]]) -> None:
    """Gives each skill "count": how often Full DPS counts it, 0 for one it leaves out. A name that is there twice goes in order."""
    left: dict[str, list[float]] = {}
    for name, n in counted:
        left.setdefault(name, []).append(n)
    for s in skills:
        mine = left.get(s["name"]) or []
        s["count"] = mine.pop(0) if len(mine) > 1 else mine[0] if mine else 0


def on_enemy(skills: list[dict], fight: float) -> dict[str, dict]:
    """Per ailment: per_s (how often it is put on), share of the fight it is up, magnitude, first_s, count, by (the skills that do it)."""
    used = [s for s in skills if s["count"]]
    for s in used:
        s["chill"], s["chill_pct"] = chill_of(s)
    out = {}
    for kind in ("shock", "chill", "ignite", "bleed", "poison"):
        does = [(s["rate"] * s["count"] * s[kind] / 100, s) for s in used if s[kind] > 0 and s["hits"]]
        per_s = sum(r for r, _ in does)
        top = max(does, key=lambda x: x[0], default=(0, None))[1]
        lasts, hits_ps = top[f"{kind}_s"] if top else 0, sum(s["rate"] * s["count"] for _, s in does)
        out[kind] = {"per_s": per_s, "share": share_up(hits_ps, per_s / hits_ps if hits_ps else 0, lasts, fight), "lasts_s": lasts, "count": per_s * fight, "first_s": max(0.0, 1 / per_s - 1 / hits_ps) if per_s else None,
                     "chance": top[kind] if top else 0.0, "by": [s["name"] for _, s in sorted(does, key=lambda x: -x[0])]}
    strong = lambda key, k, best: max((s[key] * k for s in used if s[best] > 0), default=0.0)
    out["shock"]["magnitude"] = strong("shock_mult", SHOCK, "shock")
    out["chill"]["magnitude"] = strong("chill_pct", 1, "chill")
    for kind in ("ignite", "bleed", "poison"):
        out[kind]["dps"] = strong(f"{kind}_dps", 1, kind)
    for kind, base in (("freeze", FROZEN_S), ("electrocute", ELECTROCUTED_S)):
        does = [s for s in used if s[kind] > 0 and s["hits"]]
        lasts = base * max((s["freeze_mult"] for s in does), default=1) if kind == "freeze" else base
        a_second = sum(s["rate"] * s["count"] * s[kind] for s in does)
        r = freezes(a_second, sum(s["rate"] * s["count"] for s in does), lasts, fight)
        out[kind] = {**r, "per_s": r["count"] / fight, "lasts_s": lasts, "buildup_ps": a_second, "chance": max((s[kind] for s in does), default=0.0), "by": [s["name"] for s in does]}
    return out


def held(skills: list[dict], fight: float) -> dict[str, dict]:
    """The same for Pin and Heavy Stun: they fill a bar as a Freeze does, and hold the enemy for a few seconds."""
    out = {}
    for kind, lasts in HELD_S.items():
        key = kind.replace(" ", "_")
        does = [s for s in skills if s["count"] and s.get(key, 0) > 0 and s["hits"]]
        a_second = sum(s["rate"] * s["count"] * s[key] for s in does)
        r = freezes(a_second, sum(s["rate"] * s["count"] for s in does), lasts, fight)
        out[kind] = {**r, "buildup_ps": a_second, "by": [s["name"] for s in does]}
    return out


def settings_of(boss: dict) -> dict:
    """The boss as PoB settings: its level, and the resistances it gets."""
    res = {f"enemy{e.capitalize()}Resist": min(v["cap"], v["added"]) for e, v in boss["res_by_element"].items()}
    return {"enemyIsBoss": "Boss", "enemyLevel": boss["monster_level"], **res}


def gives(rows: list[dict], kind: str, idle=()) -> str | None:
    """A gem, item or passive whose text puts this ailment on enemies, whatever the hits do. idle: skills nobody uses, such as the weapon's plain attack.

    A line that waits for the same ailment first ("on Shocking enemies") gives none, and a charm only where the build puts on you what sets it off."""
    w = WORD[kind]
    want, first = re.compile(GIVES.format(w=w), re.I), re.compile(rf"\b(?:on|when you|if you|if you've|if you have) (?:recently )?{w}", re.I)
    return next((r["from"] for r in rows if r["from"] not in idle and want.search(r["line"]) and not NOT_GIVEN.search(r["line"]) and not first.search(r["line"])
                 and (not r.get("slot", "").startswith("Charm") or puts_on_you(rows, CHARMS.get(r["base"], "")))), None)


def puts_on_you(rows: list[dict], kind: str) -> bool:
    """Whether a line of the build puts this ailment on the character itself."""
    want = re.compile(rf"{(w := WORD.get(kind, '$^'))} (?:you\b(?! (?:inflict|have|cause|apply))|yourself)|\b(?:you are|you become) (?:always )?{w}|{w}[^.\n]* on (?:you|yourself)\b", re.I)
    return any(want.search(r["line"]) and not re.search(r"immun|cannot|can't|avoid|reduced|less|while|when|if ", r["line"], re.I) for r in rows if not r.get("slot", "").startswith("Charm"))


def feeds(rows: list[dict], enemy: dict[str, dict]) -> list[dict]:
    """Every line that waits for an ailment you put on or take off: {"from", "line", "kinds", "count" in the fight, "first_s", "pack"}."""
    out, seen = [], set()
    for r in rows:
        m = WAITS.search(r["line"]) or EATS.search(r["line"])
        if not m or (r["from"], r["line"]) in seen or r["from"] in AILMENT_METAS:
            continue
        seen.add((r["from"], r["line"]))
        kinds = kinds_in(m[1])
        does = [enemy[k] for k in kinds]
        if does:
            out.append({"from": r["from"], "line": r["line"], "gem": r.get("gem", False), "kinds": kinds, "count": sum(d["count"] for d in does),
                        "first_s": min((d["first_s"] for d in does if d["first_s"] is not None), default=None),
                        "ever": any(d["per_s"] > 0 or d["chance"] * (MAP_BOSS_POISE if "buildup_ps" in d else 1) >= PACK_LEAST for d in does)})
    return out


def triggers(groups: list[dict], skills: list[dict], saved: dict[str, float]) -> list[dict]:
    """Every spell a meta gem triggers from Energy: a second on this boss, and as saved in the file. "off": nothing sets the gem off."""
    metas = {}
    for i, g in enumerate(groups, 1):
        for x in g["gems"] if g["enabled"] else ():
            if x["name"] in AILMENT_METAS:
                metas[i] = x["name"]
    out = []
    for s in skills:
        meta = metas.get(s["group"])
        if s["energy_max"] or (meta and s["name"] != meta):
            by_energy = s["trigger"] or meta
            out.append({"skill": s["name"], "by": by_energy, "per_s": s["triggers_ps"] if s["trigger"] else 0.0, "saved_ps": saved.get(s["name"], 0.0), "energy_ps": s["energy_ps"],
                        "energy": s["energy_max"], "off": not s["trigger"]})
    return out


# --- on you ---------------------------------------------------------------------------------------------------------------------

def answers(rows: list[dict], kind: str) -> tuple[list[str], list[str]]:
    """What the build's own lines say against an ailment on yourself, with the condition they come with, and the charms that go off for it."""
    w = WORD[kind]
    want = re.compile(rf"(?:immun\w*(?: to)?[^.\n]*{w}|you cannot be [^.\n]*{w}|^cannot be [^.\n]*{w}|{w} cannot be inflicted on you|avoid[^.\n]*{w}|reduced (?:effect of |magnitude of )?{w}[^.\n]*on you)", re.I)
    lines, charms = [], []
    for r in rows:
        if r.get("slot", "").startswith("Charm"):
            if CHARMS.get(r["base"]) == kind:
                charms.append(r["base"] if r["base"] in r["from"] else f"{r['from']} ({r['base']})")
        elif want.search(r["line"]) and not re.search(r"\b(?:minion|enem|allies|companion|monster)", r["line"], re.I):
            lines.append(f"{r['from']}: {r['line']}")
    return list(dict.fromkeys(lines)), list(dict.fromkeys(charms))


def on_you(you: dict, base: dict, rows: list[dict], boss: dict | None = None) -> dict[str, dict]:
    """Per ailment {"safe": True, None (partly) or False, "does": what a hit that takes half the pool leaves, "has": the answers}.

    A charm answers only partly: it runs a few seconds and then needs its charges back, though PoB counts a ticked one as always on.
    Damage a second is held against what life regeneration and leech give back. boss: adds its plain hit, and lowers maximum resistances as its map does."""
    life, pool, limit = max(you["life"], 1), max(you["life"] + you["es"], 1), max(you["threshold"], 1)
    hit, back = HALF * pool, max(0.0, base["life_regen"] + base["life_leech"])
    lower = boss["player_max_res"] if boss else 0
    has = {k: answers(rows, k) for k in ("freeze", "bleed", "corrupted blood", "ignite", "poison", "shock", "chill")}
    avoids = {k: 0 if charms and not any(re.search("immun|cannot|avoid", x, re.I) for x in lines) else you["avoid"].get(k, 0) for k, (lines, charms) in has.items()}
    lasts = lambda k, s: s * you["lasts"][k] / 100
    effect = lambda k: you["effect"][k] / 100

    def burn(kind: str, dtype: str, element: str, share: float, seconds: float, pays: float, said: str, twice: float = 1) -> tuple[float, str, str]:
        """Damage over time after a hit of that type, a share of the hit before resistances and armour: the part of life it takes, in brief, and in full."""
        res = base.get(element + "_res", 0)
        dot = you["dot"][element] * ((100 - res - lower) / (100 - res) if lower and res < 100 else 1)
        per = share * effect(kind) * dot * twice
        time = lasts(kind, seconds)

        def end(size: float) -> tuple[float, str]:
            a_second = size * per
            part = max(0.0, a_second - back) * time / pays
            return part, f"{a_second:,.0f} a second, " + (f"which kills from full in {pays / (a_second - back):.1f} s" if part >= 1 else f"{part:.0%} of {'life' if pays == life else 'life and Energy Shield'} in {time:.0f} s")
        part, words = end(HALF * you["max_hit"][dtype])
        plain = f"; from the boss's plain hit {end(boss['juiced_hit_reference'])[1]}" if boss else ""
        brief = f"half your biggest {dtype} hit leaves {words}"
        return part, brief, f"half the biggest {dtype} hit you survive {said} {words}{plain} (regeneration and leech taken off)"

    frozen, freeze_at = lasts("freeze", 2), limit / 2      # FreezeDamageScalePlayer 2: a hit of half the threshold fills the bar
    chill = min(50, 100 * hit / limit) * effect("chill") * you["slow"]
    shock, shocked = min(100, 25 * hit / limit) * (1 - avoids["shock"] / 100), SHOCK * effect("shock")
    fire, fire_brief, fire_said = burn("ignite", "fire", "fire", 0.2, 5, pool, "burns for")
    bleed, bleed_brief, bleed_said = burn("bleed", "physical", "physical", 0.3, 5, life, "bleeds, while you move, for", 2)
    venom, venom_brief, venom_said = burn("poison", "physical", "chaos", 0.2, 4, life, "poisons for")
    of_all, halved = "life and Energy Shield" if you["es"] else "life", life / 2 / pool
    out = {
        "freeze": {"safe": freeze_at >= 0.6 * pool or frozen <= 0.5, "brief": f"{freeze_at:,.0f} cold damage after resistances ({freeze_at / pool:.0%} of {of_all}) stops you for {frozen:.1f} s", "does": f"one cold hit of {freeze_at:,.0f} after resistances ({freeze_at / pool:.0%} of {of_all}), or smaller ones that add up to it, stops you for {frozen:.1f} s"},
        "bleed": {"safe": bleed <= 0.3, "brief": bleed_brief, "does": bleed_said + ("; it goes past Energy Shield" if you["es"] else "")},
        "corrupted blood": {"safe": halved <= 0.2, "brief": f"up to {halved:.0%} less to live on", "does": f"life lost to damage counts double until half your life has gone that way: at worst {halved:.0%} less to live on"},
        "ignite": {"safe": fire <= 0.3, "brief": fire_brief, "does": fire_said},
        "poison": {"safe": venom <= 0.3, "brief": venom_brief, "does": venom_said + "; it goes past Energy Shield" * bool(you["es"])},
        "shock": {"safe": shock < 10 or shocked <= 8, "brief": f"{shocked:.0f}% more damage taken for {lasts('shock', 4):.1f} s", "does": f"a lightning hit for half of {of_all} shocks {shock:.0f}% of the time: {shocked:.0f}% more damage taken for {lasts('shock', 4):.1f} s"},
        "chill": {"safe": chill <= 15 or lasts("chill", 2) <= 0.5, "brief": f"{chill:.0f}% slower for {lasts('chill', 2):.1f} s", "does": f"a cold hit for half of {of_all} slows you by {chill:.0f}% for {lasts('chill', 2):.1f} s"},
    }
    for kind, e in out.items():
        lines, charms = has[kind]
        e["has"] = lines + charms
        if you["corrupted_blood_immune"] if kind == "corrupted blood" else avoids[kind] >= 100:
            e.update(safe=True, does="can't be put on you")
        elif not e["safe"] and (e["has"] or kind != "corrupted blood" and (avoids[kind] >= 40 or you["lasts"][kind] <= 60)):
            e["safe"] = None
    return out


# --- a loadout ------------------------------------------------------------------------------------------------------------------

def skills_worth_asking(groups: list[dict], casts: list[dict], counted: list[tuple[str, float]]) -> tuple[list[str], set[str]]:
    """The skills that can put an ailment on, or that one can trigger: those in Full DPS, triggered ones and those with supports.
    And the ones nobody uses, such as a weapon's plain Mace Strike."""
    groups = [[x for x in g["gems"]] for g in groups if g["enabled"]]
    used = {x["name"] for g in groups if any(y.get("support") or y["name"] in AILMENT_METAS for y in g) for x in g if not x.get("support")} | {n for n, _ in counted}
    ours = {c["name"] for c in casts if c["triggered"] or c["name"] in used and any(c["damage"].values())}
    return sorted(ours), {c["name"] for c in casts if any(c["damage"].values())} - ours


def measure(pob: Pob, info: dict, boss: dict | None, fight: float | None, casts: list[dict] | None = None, plain: bool = True) -> dict:
    """Everything the page prints, for the loadout PoB is on. boss None: the enemy the file itself has (campaign).
    "plain": the same on an unjuiced map boss, left out with plain=False."""
    import charge_budget    # it asks this module how often an ailment lands
    casts = casts if casts is not None else pob.costs()
    counted = [(s["name"], s["count"]) for s in pob.view()["sources"] if not s.get("source")]
    rows = charge_budget.lines_of(pob)[0]
    main = info["context"]["main_skill"]
    groups = pob.describe()["groups"]
    names, idle = skills_worth_asking(groups, casts, counted)
    if not {n for n, _ in counted} & set(names):
        counted.append((main, 1))
    seconds = fight or NO_BOSS_S

    def on(b: dict | None) -> tuple[list[dict], dict, dict]:
        r = pob.ailments(names, settings_of(b) if b else None, b["ailment_threshold_mult"] if b else 1.0)
        times(r["skills"], counted)
        return r["skills"], on_enemy(r["skills"], seconds), r["you"]

    skills, enemy, you = on(boss)
    for kind, e in enemy.items():
        e["text"] = gives(rows, kind, idle)
    saved: dict[str, float] = {}
    for c in casts:
        saved[c["name"]] = max(saved.get(c["name"], 0), c["speed"])
    return {"held": held(skills, seconds), "fight_s": seconds, "boss": boss and boss.get("preset"), "threshold": boss["ailment_threshold_mult"] if boss else 1.0, "skills": skills, "enemy": enemy,
            "plain": on(juice_boss.build_boss(juice_boss.PRESETS["no-juice"], "expected"))[1] if boss and plain else None,
            "feeds": feeds(rows, enemy), "triggers": triggers(groups, skills, saved), "you": on_you(you, info["base"], rows, boss), "threshold_you": you["threshold"]}


def on_boss(pob: Pob, info: dict, preset: str = "", plain: bool = False) -> dict:
    """measure() against the boss of its stage (tools/build_stages.py) or this one, its fight as long as it takes this build. In the campaign against the file's own enemy."""
    boss, t = build_stages.boss(info.get("loadout") or "", info["context"]["level"], preset), None
    if boss:
        t = juice_boss.live_ttk(pob, info, boss)
    return measure(pob, info, boss, t and t["ttk_exact_s"], plain=plain)


def said(kind: str, e: dict) -> str:
    """One ailment on the enemy in words."""
    if not e["by"]:
        return "never from a hit" + (f"; {e['text']} says it does, how often isn't worked out" if e.get("text") else "")
    if kind in ("freeze", "electrocute"):
        if not e["count"]:
            return f"never in this fight: {e['buildup_ps']:.1f}% of the bar a second"
        return f"{e['count']}x, first after {e['first_s']:.1f} s, up {e['share']:.0%} of the fight"
    size = f", {e['magnitude']:.0f}% strong" if e.get("magnitude") else f", {e['dps']:,.0f} a second" if e.get("dps") else ""
    rare = f"{e['per_s']:.2f} a second" if e["per_s"] < 10 else f"{e['per_s']:.0f} a second"
    chance = f"{e['chance']:.0f}" if e["chance"] >= 1 else f"{e['chance']:.1g}"
    return f"{chance}% a hit, {rare}{size}, up {e['share']:.0%} of the fight ({', '.join(dict.fromkeys(e['by'][:2]))})"


def report(r: dict) -> str:
    out = [f"## On the boss ({r['boss'] or 'the enemy in the file'}, ailment threshold x{r['threshold']:g}, a fight of {r['fight_s']:.0f} s)"]
    for kind in KINDS:
        e, p = r["enemy"][kind], (r["plain"] or {}).get(kind)
        if e["by"] or e.get("text"):
            out.append(f"  {SAID[kind]:12} {said(kind, e)}" + (f". Plain boss: up {p['share']:.0%}" if p and e["by"] else ""))
    if not any(e["by"] or e.get("text") for e in r["enemy"].values()):
        out.append("  no ailments")
    out += ["", "## What they feed"]
    out += [f"  {t['skill']} ({t['by']}): " + ("nothing sets it off" if t["off"] else f"{t['per_s']:.2f} a second, {t['energy_ps']:.0f} Energy a second for {t['energy']:.0f}; {t['saved_ps']:.2f} on the file's own enemy") for t in r["triggers"]]
    out += [f"  {f['from']}: {f['count']:.1f}x in the fight" + (f", first after {f['first_s']:.1f} s" if f["first_s"] is not None else "") + f" ({f['line']})" for f in r["feeds"]]
    if not r["triggers"] and not r["feeds"]:
        out.append("  nothing waits for them")
    out += ["", f"## On you (ailment threshold {r['threshold_you']:,.0f})"]
    for kind, e in r["you"].items():
        out.append(f"  {'fine  ' if e['safe'] else 'partly' if e['safe'] is None else 'OPEN  '} {SAID[kind]:16} {e['does']}" + (f". Has: {'; '.join(e['has'][:3])}" if e["has"] else ""))
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--boss", default="", choices=list(juice_boss.PRESETS))
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        with Pob() as pob:
            info = pob.load(a.build)
            if a.loadout:
                info = pob.loadout(a.loadout)
            r = on_boss(pob, info, a.boss, plain=True)
    except (PobError, OSError) as e:
        print(f"could not work out the ailments of {a.build.name}: {e}", file=sys.stderr)
        return 2
    print(json.dumps(r, indent=1) if a.json else f"{a.build.name}{', ' + a.loadout if a.loadout else ''}\n{report(r)}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
