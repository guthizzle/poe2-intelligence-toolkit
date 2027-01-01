#!/usr/bin/env python3
"""What a build's damage counts on all the time, how long each of it is really up in a boss fight, and the damage with that counted.

  python tools/uptimes.py <build.xml> [--loadout "<name>"]

PoB counts a ticked condition, a stack, a charge and a buff of your own as there on every hit. Each row is one of them: how much of the damage goes
without it, the share of the fight it is up, and where that share comes from:
  worked out   ailments, Freeze, Electrocute, Pin and Heavy Stun on the juiced boss (tools/ailments.py), charges of the saved cycle (tools/charge_budget.py),
               Rage while it fills, buffs, curses and marks you cast (duration against cooldown, and the time the cast takes)
  game text    a buff with a rest of its own (Archon: 10 s, then 20 s without)
  given        by whoever made the build: "uptime:<setting>": "40%: why" in the build's reasons file
  UNKNOWN      nothing says. The table then has two totals: with it always there, and never.
The totals take each row as independent of the others: PoB's damage times (1 - what is lost x the time it is away), row by row. That is close for a few
rows that multiply, and no simulation: tools/fights.py plays a fight out. build_check.py prints the same as "uptime".
In code: table(pob, info, ailing, ...) with the loadout open. The build is left as it was.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ailments  # noqa: E402
import db  # noqa: E402
import fight_rows  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

LEAST = 0.02          # less of the damage than this isn't worth a row
SKIP = re.compile(r"^(enemy(?!Multiplier)|misc_|skill_number|resistancePenalty|Disable|ignore|presetBoss|repeatMode|resourceGain|customMods|summon|boss|multiplierChannelling$|\w*Stage)", re.I)
YOURS = {"conditionMoving", "conditionStationary", "conditionEnemyIsolated", "multiplierNearbyEnemies", "multiplierNearbyRareOrUniqueEnemies", "conditionHitRecently", "conditionAttackedRecently",
         "conditionCastSpellRecently", "conditionUsedSkillRecently", "conditionEnemyRareOrUnique"}     # true as long as you fight that way
HELD = {"conditionEnemyPinned": ("pin",), "conditionEnemyHeavyStunned": ("heavy stun",), "conditionEnemyImmobilised": ("freeze", "electrocute", "pin", "heavy stun"),
        "conditionEnemyFrozen": ("freeze",), "conditionEnemyElectrocuted": ("electrocute",)}
PHASE = {"conditionEnemyFullLife": (0.0, "only its first hit finds it so"), "conditionEnemyLowLife": (0.35, "the last 35% of its life")}
CHARGES = re.compile(r"^use(\w+?)Charges$")
GIVEN = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*%\s*[:,.]?\s*(.*)$", re.S)
RECENTLY = 4          # seconds
SURGE = 8             # seconds Arcane Surge lasts by default [keyword/arcane-surge]
FULL_BY_DEFAULT = {"purpleFlameStacks", "touchedDebuffsCount"}      # stacks PoB takes as full when the build says nothing
LASTING = {"Persistent", "Aura", "Herald", "Meta", "Banner", "Minion", "Totem"}


def given(reasons: dict[str, str]) -> dict[str, tuple[float, str]]:
    """{setting or skill: (share, why)} from a build's reasons."""
    out = {}
    for key, text in reasons.items():
        if key.startswith("uptime:") and (m := GIVEN.match(text)):
            out[key[7:].lower()] = min(1.0, float(m[1]) / 100), m[2].strip() or "given with the build"
    return out


def text_of(label: str) -> str:
    """How long the game's glossary says a thing lasts, when it knows a word of this setting's name."""
    words = re.sub(r"\^x[0-9A-Fa-f]{6}|\^\d", "", label).replace("Critically Weak", "Critical Weakness")
    for term, text in db.game().execute("select term, text from keyword where length(term) > 4"):
        if re.search(rf"\b{re.escape(term)}\b", words, re.I) and (m := re.search(r"[^.\n]*\b(?:lasts?|duration of)\b[^.\n]*\d[^.\n]*|Lose all [^.\n]*", text)):
            return m[0].strip()
    return ""


def cast_share(c: dict) -> tuple[float, float]:
    """(share of the time a skill you cast is up, share of your time its casts take)."""
    use = c.get("cast") or c["use_time"] or 0      # PoB gives a skill that waits for its cooldown the cooldown as its use_time
    every = max(c["duration"], c["cooldown"] or 0, use)
    return (min(1.0, c["duration"] / every), min(1.0, use / every)) if every > 0 else (0.0, 0.0)


def by_itself(pob: Pob) -> list[dict]:
    """Settings of a thing that comes and goes which PoB counts in full without being told, such as 10 Purple Flames: its settings() lists only what differs."""
    return [{**s, "value": s["default"]} for s in pob.settings(True) if s["value"] in (None, s["default"]) and s["default"] not in ("nil", "false", "0")
            and s["var"] in FULL_BY_DEFAULT]


def plain(x: str) -> str:
    return re.sub(r"\W+", " ", re.sub(r"\{[^}]*\}", "", x)).strip().lower()


def without(raw: str, lines: list[str]) -> str:
    """The unique's text without these lines: Path of Building ticks some states by itself for whoever wears the item, and a fight has moments without."""
    want = {plain(x) for x in lines}
    return "\n".join(x for x in raw.split("\n") if plain(x) not in want)


def settled(pob: Pob, tags=lambda s: set()) -> dict[str, dict]:
    """{setting in small letters: {"var", "name", "share" of a boss fight, "why", "item": where the unique that does it is worn, "lines": what does it}} of each state that a unique,
    passive or gem of this build brings about, from the table "condition_uptime"."""
    view, build = pob.view(), pob.describe()
    worn = {re.sub(r"\^x?\w{6}|\^\d", "", i["lines"][0]).strip().lower(): i["slot"] for i in view["items"] if i["lines"]}
    groups = [g for g in build["groups"] if g["enabled"] and g["gems"]]
    has = {*worn, *(str(n["id"]) for n in view["nodes"]), *(g["name"].lower() for group in groups for g in group["gems"] if g["enabled"])}
    main = next((tags(g["gems"][0]["name"]) for g in groups if g.get("main")), None)
    near = fight_rows.close(main)[0] if main else 1.0
    rows = db.game().execute("""select c.setting, c.name, coalesce(q.name, cast(e.node as text), g.name), u.share, u.near, u.why, e.line from condition_uptime u join condition c on c.id = u.condition_id
        join condition_enabler e on e.id = u.enabler_id left join unique_item q on q.id = e.unique_id left join gem g on g.id = e.gem_id
        where u.scene = 'boss' and c.setting is not null order by u.share""")
    out: dict[str, dict] = {}
    for var, name, thing, share, close, why, line in rows:
        if thing and thing.lower() in has:
            slot = worn.get(thing.lower())
            out[var.lower()] = {"var": var, "name": name, "share": share * (near if close else 1), "item": slot, "lines": [line] if slot else [],
                                "why": f"{thing}: {why}" + (f". Counted at {near:.0%} of that, the share of a fight the main skill is played that close" if close and near < 1 else "")}
    return out


def lost_without(pob: Pob, state: dict, base: dict) -> float:
    """How much of the damage goes when the state ends. A tick and the unique that Path of Building reads can both hold it up, so both go for a moment."""
    raw = pob.describe()["items"][state["item"]]
    try:
        pob.apply(items=[{"slot": state["item"], "raw": without(raw, state["lines"])}])
        return 1 - pob.with_settings(defaults=[state["var"]])["dps"] / base["dps"]
    finally:
        pob.apply(items=[{"slot": state["item"], "raw": raw}])


def surge(pob: Pob, base: dict) -> dict | None:
    """The row of Arcane Surge when only a chance on a critical hit gives it: PoB counts it all the time once "Crit Recently" is ticked."""
    import charge_budget
    gives = [x["line"] for x in charge_budget.lines_of(pob)[0] if re.search(r"gain Arcane Surge", x["line"], re.I)]
    on_crit = [float(m[1]) for x in gives if (m := re.search(r"(\d+)% chance to gain Arcane Surge when you deal a Critical Hit", x, re.I))]
    if not on_crit or len(on_crit) < len(gives) or not base.get("speed"):
        return None
    lost = 1 - pob.with_settings({"customMods": "100% reduced effect of Arcane Surge on you"})["dps"] / base["dps"]
    if lost <= LEAST:
        return None
    share = 1 - (1 - min(1.0, base["crit"] / 100) * min(1.0, sum(on_crit) / 100)) ** (base["speed"] * SURGE)
    return {"what": "Arcane Surge", "var": "arcaneSurge", "lost": lost, "share": share, "why": f"worked out: {sum(on_crit):g}% of critical hits give it, for {SURGE} s, at one hit a use", "time": 0.0}


def share_of(var: str, label: str, value, ailing: dict, charges: dict[str, float], told: dict, known: dict | None = None) -> tuple[float | None, str]:
    """(share of the fight, where it comes from); None when nothing says."""
    if var.lower() in told:
        return told[var.lower()][0], f"given: {told[var.lower()][1]}"
    if known and var.lower() in known:
        return known[var.lower()]["share"], known[var.lower()]["why"]
    if var in PHASE:
        return PHASE[var]
    if kinds := HELD.get(var):
        rows = [e for k in kinds if (e := {**ailing["enemy"], **ailing.get("held", {})}.get(k)) and e["by"]]
        return min(1.0, sum(e["share"] for e in rows)), f"worked out: {'; '.join(ailments.said('freeze', e) for e in rows)}" if rows else "nothing the build does for damage builds it up"
    if (kind := ailments.setting_kind(var)) and (e := ailing["enemy"].get(kind)) and e["by"]:
        return e["share"], f"worked out: {ailments.said(kind, e)}"
    if (m := CHARGES.match(var)) and m[1] in charges:
        return charges[m[1]], "worked out: what the saved cycle finds of them on average"
    if "archon" in f"{var} {label}".lower():
        return 1 / 3, "game text: 10 s, then 20 s without"
    return None, "UNKNOWN" + (f"; the game's text: {text}" if (text := text_of(label)) else "")


def table(pob: Pob, info: dict, ailing: dict, charges: dict[str, float] | None = None, rage: float | None = None, reasons: dict[str, str] | None = None, tags=lambda s: set()) -> dict:
    """{"rows": [{"what", "var", "lost" (share of the damage that goes without it), "share", "why"}], "dps", "likely", "least"}.
    charges: {kind: mean share found}. rage: what the climb costs of the damage. tags: a skill's tags."""
    base, told, rows = info["base"], given(reasons or {}), []
    if base["dps"] <= 0:
        return {"rows": [], "dps": 0.0, "likely": 0.0, "least": 0.0}
    seen: dict[str, int] = {}
    full, known = by_itself(pob), settled(pob, tags)
    for s in [*pob.settings(), *full]:
        var = s["var"]
        if SKIP.match(var) or var in YOURS or s["value"] in (None, False, 0, "0", "false"):
            continue
        lost = 1 - (pob.with_settings({var: 0}) if var in FULL_BY_DEFAULT else pob.with_settings(defaults=[var]))["dps"] / base["dps"]
        if lost <= LEAST:
            continue
        label = re.sub(r"\^x[0-9A-Fa-f]{6}|\^\d", "", s["label"]).rstrip(":? ")
        if var in ("conditionCritRecently", "conditionCritInPast8Sec") and var.lower() not in told and base.get("speed"):
            share, why = 1 - (1 - min(1.0, base["crit"] / 100)) ** (base["speed"] * RECENTLY), "worked out: the chance of a crit within 4 s"
        elif var == "multiplierRage" and rage is not None and var.lower() not in told:
            share, why = max(0.0, 1 - rage / lost), "worked out: the time it takes to fill"
        else:
            share, why = share_of(var, label, s["value"], ailing, charges or {}, told, known)
        row = {"what": label + (f" = {s['value']}" if not isinstance(s["value"], bool) else ""), "var": var, "lost": lost, "share": share, "why": why, "time": 0.0}
        kind = ailments.setting_kind(var) or var          # "Shocked" and "Effect of Shock" are one thing: the bigger counts
        if kind in seen:
            rows[seen[kind]] = max(rows[seen[kind]], row, key=lambda r: r["lost"])
        else:
            seen[kind] = len(rows)
            rows.append(row)
    for s in known.values():
        if s["item"] and s["share"] < 1 and s["var"] not in {r["var"] for r in rows} and (lost := lost_without(pob, s, base)) > LEAST:
            share, why = told[s["var"].lower()] if s["var"].lower() in told else (s["share"], s["why"])
            rows.append({"what": s["name"], "var": s["var"], "lost": lost, "share": share, "why": why, "time": 0.0})
    if "arcanesurge" not in told and (row := surge(pob, base)):
        rows.append(row)
    costs = {c["name"]: c for c in pob.costs()}
    for g in pob.describe()["groups"]:
        skills = [(n, x["name"]) for n, x in enumerate(g["gems"], 1) if x["enabled"] and not x["support"]]
        if not g["enabled"] or g.get("full_dps") or g.get("main") or not skills:
            continue
        for n, skill in skills:
            c = costs.get(skill)
            if not c or LASTING & tags(skill):
                continue
            try:
                lost = 1 - pob.swap(gems=[{"group": g["index"], "index": n, "remove": True}])["dps"] / base["dps"]
            except ValueError:   # the saved way to play it presses this skill, so an average over the fight can't be played without it
                continue
            if lost <= LEAST:
                continue
            share, why, time = None, "UNKNOWN", 0.0
            if skill.lower() in told:
                share, why = told[skill.lower()][0], f"given: {told[skill.lower()][1]}"
            elif n != skills[0][0]:
                why = f"UNKNOWN; {skills[0][1]} casts it" + (f" and it lasts {c['duration']:.1f} s" if c["duration"] else "")
            elif c["duration"] and not c["triggered"]:
                share, time = cast_share(c)
                why = f"worked out: lasts {c['duration']:.1f} s" + (f", cooldown {c['cooldown']:.1f} s" if c["cooldown"] else "") + f"; casting it takes {time:.0%} of your time"
            rows.append({"what": skill, "var": skill, "lost": lost, "share": share, "why": why, "time": time})
    likely = least = base["dps"]
    for r in rows:
        likely *= (1 - r["lost"] * (1 - (1.0 if r["share"] is None else r["share"]))) * (1 - r["time"])
        least *= (1 - r["lost"] * (1 - (r["share"] or 0.0))) * (1 - r["time"])
    return {"rows": sorted(rows, key=lambda r: -r["lost"]), "dps": base["dps"], "likely": likely, "least": least}


def lines(t: dict) -> list[str]:
    return [f"{r['what']}: {r['lost']:.0%} of the damage, up {'?' if r['share'] is None else format(r['share'], '.0%')} of the fight ({r['why']})" for r in t["rows"]]


def total(t: dict) -> str:
    return f"{t['likely'] / 1e6:.2f}M of PoB's {t['dps'] / 1e6:.2f}M with those shares counted" + (
        f", if what is UNKNOWN is always there; {t['least'] / 1e6:.2f}M if it never is" if any(r["share"] is None for r in t["rows"]) else "")


def finding(name: str, t: dict, warn_at: float, out) -> None:
    """For build_check.py: one row with the whole table."""
    if not t["rows"]:
        return
    out.add("uptime", "warn" if t["least"] < (1 - warn_at) * t["dps"] else "info", name, f"what the damage counts all the time: {total(t)}. " + ". ".join(lines(t))
            + ('. Give an unknown share, with its reason, as "uptime:<setting>": "40%: why" in the reasons file (settings: '
               + ", ".join(r["var"] for r in t["rows"] if r["share"] is None) + ")" if any(r["share"] is None for r in t["rows"]) else ""), "PoB result and tools/uptimes.py")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    a = ap.parse_args()
    import build_check   # it holds the checks that work out charges and Rage, and imports this
    try:
        with Pob() as pob:
            info = pob.load(a.build)
            names = pob.loadouts()
            if a.loadout or names:
                info = pob.loadout(a.loadout or names[0])
            t = build_check.uptimes_of(pob, info, a.build, a.loadout or (names or [""])[0])
    except (PobError, OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    print("\n".join(lines(t)) or "Nothing the damage counts on comes and goes.")
    print(total(t))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
