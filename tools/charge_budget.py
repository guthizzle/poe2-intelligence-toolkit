#!/usr/bin/env python3
"""Can a build pay for its charges? What gains and spends Power, Frenzy and Endurance Charges and flask charges on a boss, per second.

  python tools/charge_budget.py <build.xml> --loadout "<name>" --cycle "Engage*2, Spiral Volley"
  python tools/charge_budget.py <build.xml> --loadout "<name>" --count "Combat Frenzy"    count a source that waits for a condition
  python tools/charge_budget.py <build.xml> --loadout "<name>" --cycle "Armour Breaker*3, Ancestral Warrior Totem" --with "Armour Breaker=Break Endurance"
                                                                                          a support Path of Building doesn't have, by this toolkit's gem page

PoB gives a skill that spends charges the full number on every use. This plays the cycle out instead, from the lines the build
really has (gems at their level, worn items, allocated passives), says how many charges each use finds, and asks PoB for the
damage at each number. --cycle is written as for mana_fight.py, and read from the saved plan (fights.py plan) when left out.

A gain for Fully Breaking Armour comes once for each break. The boss's Armour then stays broken for 15 s (keyword/armour-break) unless a skill
of the cycle or a standing totem uses it up (Leap Slam); Sundered Armour (Sunder) keeps it broken and renews it.
A line that waits for a Freeze, Shock or other ailment counts as often as the build's hits put it on the juiced boss (tools/ailments.py).
One that waits for something else the cycle doesn't show (a kill) counts as nothing unless --count names it. Every
line about charges that isn't counted is listed, and so is every assumption. A boss gives no flask charges for kills.
Exit code 0 when every spender finds the charges it wants on each use, 1 when some don't, 2 when it can't be worked out.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ailments  # noqa: E402
import build_view  # noqa: E402
import fight_play  # noqa: E402
import fight_rows  # noqa: E402
import mana_fight  # noqa: E402
import mechanic  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

KINDS = ("Frenzy", "Power", "Endurance")
GEMS = Path(__file__).resolve().parent.parent / "data" / "skill-gems-1_0" / "gems"
WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8, "ten": 10}
N = r"(a|an|one|\d+)"
BROKEN_FOR = 15.0     # seconds a monster's Armour stays Fully Broken (keyword/armour-break); Sundered Armour lasts as long and renews it
BOSS_POWER = 20       # Monster Power of every Unique monster (keyword/monster-power)
ON_BREAK = r"([\d.]+)% Surpassing Chance to gain an? {} Charge per Power of enemies Fully Armour Broken"


def number(word: str) -> float:
    return float(WORDS.get(word.lower(), 0) or word)


def lines_of(pob: Pob) -> tuple[list[dict], dict]:
    """Every line of the loadout: {"from", "line", "skill" of its gem group, "support", "set": weapon set it belongs to, 0 for both}."""
    seen, text = pob.view(), pob.gem_text()
    plain = lambda s: re.sub(r"\^x[0-9A-Fa-f]{6}|\^\d|\s*\(Not supported in PoB yet\)", "", s).replace("\n", " ").strip()
    out, types = [], {1: set(), 2: set()}
    for g in text["groups"]:
        actives = [x["name"] for x in g["gems"] if not x["support"]]
        for x in g["gems"]:
            out += [{"from": x["name"], "line": plain(s), "skill": x["name"] if not x["support"] else actives[-1] if actives else "", "inside": actives,
                     "support": x["support"], "gem": True, "set": 0} for s in dict.fromkeys(x["lines"])]
    for i in seen["items"]:
        m = re.fullmatch(r"Weapon \d( Swap)?", i["slot"])
        which = (2 if m[1] else 1) if m else 0
        if m:
            types[which].add(i["type"])
        name = plain(i["lines"][0])
        out += [{"from": name, "line": plain(s), "slot": i["slot"], "base": i["base"], "gem": False, "set": which} for s in i["lines"][1:] if not s.startswith("^xAF6025")]
    for n in seen["nodes"]:
        out += [{"from": n["name"], "line": plain(s), "gem": False, "set": n["weapon_set"] or 0} for s in n["stats"]]
    swaps = {m[2]: m[1] for r in out for m in re.finditer(r"Gain (\w+) Charges instead of (\w+) Charges", r["line"])}
    for r in out:
        # a chance that needs a Frenzy Charge to be gained never comes up when Power Charges are gained in its place
        if swaps and re.search(r"\b(grants?|gain)\b", r["line"], re.I) and not re.search(r"instead of|chance when you gain", r["line"]):
            r["line"] = re.sub(r"\b(Frenzy|Power|Endurance)(?= Charge)", lambda m: swaps.get(m[1], m[1]), r["line"])
    needs = {x["name"]: {m[2]: int(number(m[1]))} for g in text["groups"] for x in g["gems"]
             if not x["support"] and (m := re.match(rf"Consumes? {N} (Frenzy|Power|Endurance) Charges? to ", x.get("description") or "", re.I))}
    return out, {"types": types, "maximum": text["maximum"], "swaps": swaps, "needs": needs}


def added(given: list[str], rows: list[dict]) -> list[dict]:
    """The lines of supports PoB doesn't have, from "<skill>=<support>" and data/skill-gems-1_0/gems."""
    out = []
    for x in given:
        skill, _, name = (p.strip() for p in x.partition("="))
        like = next((r for r in rows if r["gem"] and not r["support"] and r["from"].lower() == skill.lower()), None)
        page = GEMS / (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") + ".md")
        if not like or not name or not page.is_file():
            raise ValueError(f"--with {x!r}: write \"<skill of this loadout>=<support>\"; " + (f"there is no gem page {page.name}" if like else f"this loadout has no skill {skill!r}"))
        lines = page.read_text(encoding="utf-8").partition("\n## Level")[2].partition("\n## ")[0].splitlines()
        out += [{**like, "from": name, "support": True, "line": s[2:]} for s in lines if s.startswith("- ")]
    return out


def armour(rows: list[dict], cycle: list[str], seconds: float) -> dict:
    """What happens to a boss's Fully Broken Armour in this cycle: the skills that use it up or sunder it, also those a totem uses."""
    uses, sunders = set(), set()
    for r in rows:
        if r["gem"] and not re.search(r"Combo|Shards|\bmay\b", r["line"]):
            uses |= {r["skill"]} if re.search(r"Consumes Fully Broken Armour", r["line"], re.I) else set()
            sunders |= {r["skill"]} if re.search(r"Inflicts Sundered Armour", r["line"], re.I) else set()
    totems = {}
    for r in rows:
        if r["gem"] and r["skill"] in cycle and len(r["inside"]) > 1 and (m := re.search(r"Totem duration is ([\d.]+) seconds", r["line"])):
            slams = set(r["inside"]) - {r["skill"]}
            totems[r["skill"]] = {"lasts": float(m[1]), "uses": bool(slams & uses), "sunders": bool(slams & sunders), "slams": sorted(slams & (uses | sunders))}
    return {"uses": sorted(uses & set(cycle)), "sunders": sorted(sunders & set(cycle)), "totems": totems, "lasts": BROKEN_FOR}


def set_of(skill: str, types: dict, gems: dict) -> int:
    """The weapon set a skill is used with: the only one it works with, else the first."""
    wants = {w.strip() for w in gems.get(skill, {}).get("weapons", "").split(",") if w.strip()}
    fits = [s for s in (1, 2) if wants & types[s]]
    return fits[0] if len(fits) == 1 else 1


def reapplied(rows: list[dict], mark: str) -> tuple[str, float] | None:
    """The gem that applies this mark by itself, and every how many seconds."""
    for x in rows:
        if x["gem"] and mark in x["inside"] and (m := re.search(r"Applies a socketed Mark to \d+ Enem\w+ every ([\w.]+) seconds", x["line"])):
            return x["from"], number(m[1])
    return None


def chalice(rows: list[dict], steps: list[dict], cooldowns: dict[str, float]) -> list[dict]:
    """Overflowing Chalice from supports (Uhtred's Rite): {"from", "share" of the time it is up, "why"}."""
    out, seconds = [], sum(s["seconds"] for s in steps)
    for r in rows:
        if r["gem"] and (m := re.search(r"grant Overflowing Chalice for ([\d.]+) seconds? per 1 second of their cooldown", r["line"])):
            again, lasts = reapplied(rows, r["skill"]), float(m[1]) * cooldowns.get(r["skill"], 0)
            uses = 1 / again[1] if again else sum(s["skill"] == r["skill"] for s in steps) / seconds
            out.append({"from": r["from"], "share": min(1.0, uses * lasts), "why": f"each use of {r['skill']} gives {lasts:g} s of Overflowing Chalice"
                        + (f", also when {again[0]} uses it, every {again[1]:g} s" if again else "")})
    return out


def read_charges(rows: list[dict], kind: str, cycle: list[str], count: list[str], traits: dict[str, list[str]]) -> dict:
    """The lines about one kind of charge, sorted: per_use and timed gains, extra chances, spenders, drains, waiting, uncounted."""
    k = rf"(?:{kind} )?Charges?"
    own = mechanic.pattern(f"{kind} Charge")
    out = {"per_use": [], "timed": [], "extra": [], "spend": [], "drain": [], "waiting": [], "uncounted": [], "longer": 0.0, "on_break": [], "needs": {}}
    chosen = {c.lower() for c in count}
    for r in rows:
        s, skill = r["line"], r.get("skill", "")
        if re.search(r"flask|charm|recharge|instead of|Benefits from consuming|causes your next", s, re.I) or r.get("slot", "").startswith("Charm"):
            continue
        if r["gem"] and r["support"]:
            if m := re.search(r"(\d+)% chance to grant an additional (random )?Charge", s):
                out["extra"].append({**r, "chance": float(m[1]) / 100 / (3 if m[2] else 1), "only": skill, "random": bool(m[2])})
                continue
        if m := re.search(ON_BREAK.format(kind), s, re.I):
            gain = {**r, "n": float(m[1]) / 100 * BOSS_POWER, "every": None}
            if skill in cycle:
                out["on_break"].append({**gain, "why": f"one hit of {skill} breaks all of the boss's Armour, and a boss has {BOSS_POWER} Power"})
            else:
                out["waiting"].append({**gain, "why": f"{skill or r['from']} isn't in the cycle"})
            continue
        if not own.search(s) and not re.search(r"one of each Charge|\b(a|an additional) Charge\b", s, re.I):
            continue
        if m := re.search(rf"(\d+)% increased {kind} Charge Duration", s, re.I):
            out["longer"] += float(m[1]) / 100
        elif m := re.fullmatch(rf"(\d+)% chance when you gain a {kind} Charge to gain an additional {kind} Charge", s, re.I):
            out["extra"].append({**r, "chance": float(m[1]) / 100, "only": None, "random": False})
        elif m := re.search(r"Consumes one of each Charge every ([\d.]+) seconds", s):
            out["drain"].append({**r, "every": float(m[1])})
        elif m := re.search(r"no more than once every ([\d.]+) seconds", s):
            gain = {**r, "n": 1.0, "every": float(m[1])}
            out["timed" if r["from"].lower() in chosen else "waiting"].append({**gain, "why": "waits for: " + (re.search(r"when you ([^,]+)", s) or [s, s])[1]})
        elif m := re.search(rf"Unique monsters grant {N} {k}", s, re.I):
            # Eternal Mark: "Marks from Supported Skills are not Consumed the first time they Activate", so each gives its charges twice
            twice = any(x["support"] and x["skill"] == skill and "not Consumed the first time they Activate" in x["line"] for x in rows if x["gem"])
            gain = {**r, "n": number(m[1]) * (1 + twice)}
            again = reapplied(rows, skill)
            if "Mark" not in skill:
                out["waiting"].append({**gain, "every": None, "why": "only for the kill"})
            elif again:
                out["timed"].append({**gain, "every": again[1], "why": f"{again[0]} applies the mark every {again[1]:g} s, and a Critical Hit sets it off at once"})
            elif skill in cycle:
                out["per_use"].append({**gain, "why": "a Critical Hit sets off each mark"})
            else:
                out["waiting"].append({**gain, "every": None, "why": f"{skill} isn't in the cycle"})
        elif re.search(r"(Normal|Rare) (and Magic )?monsters grant", s):
            continue
        elif r["gem"] and (m := re.search(rf"\bgrants? (?:you )?{N} {kind} Charges?", s, re.I)) and not re.search("Cull|kill", s, re.I):
            gain = {**r, "n": number(m[1])}
            waits = re.search(r"\b(Parried|Shock|Dismember\w*|Combo|Freeze|Frozen|Stun\w*)", s)
            why = f"every use meets its condition ({waits[1]})" if waits else "every use gives it"
            if skill in cycle or r["from"].lower() in chosen:
                out["per_use"].append({**gain, "why": why})
            else:
                out["waiting"].append({**gain, "every": None, "why": f"{skill} isn't in the cycle"})
        elif (m := re.fullmatch(rf"Gain {N} {kind} Charges? every ([\d.]+) seconds?(.*)", s, re.I)):
            sure = not m[3] or r["from"].lower() in chosen
            out["timed" if sure else "waiting"].append({**r, "n": number(m[1]), "every": float(m[2]), "why": m[3].strip() or "always"})
        elif mechanic.does(s, f"{kind} Charge") in ("gains", "spends", "other") or not own.search(s):
            out["uncounted"].append(r)
    for skill in dict.fromkeys(cycle):
        if any(re.fullmatch(rf"SkillConsumes{kind}ChargesOnUse", t) for t in traits[skill]):
            out["spend"].append(skill)
    return out


def lasting(found: dict) -> float:
    """How long charges last with what this build adds."""
    return fight_rows.setting("charges_last") * (1 + found["longer"])


def play(found: dict, steps: list[dict], most: int, every_charge: bool) -> dict:
    return fight_play.play_charges(found, steps, most, every_charge, lasting(found), int(fight_rows.setting("charge_rounds")))


def begins(found: dict, steps: list[dict], most: int, fights: int = 200) -> dict[str, float]:
    """{skill that needs charges: share of fights in which it is used within 5 s, starting from no charges}."""
    rounds = int(5 / sum(s["seconds"] for s in steps)) + 1
    played = [fight_play.play_charges(found, steps, most, False, lasting(found), rounds, 0, seed)["first"] for seed in range(fights)]
    return {s: sum(p.get(s, 99) <= 5 for p in played) / fights for s in found["needs"] if s in found["spend"]}


def damage(pob: Pob, kind: str, shares: dict[int, float]) -> tuple[float, dict[int, float]]:
    """PoB's Full DPS while the skill is used nonstop, averaged over how many charges its uses find."""
    at = {n: pob.with_settings({f"use{kind}Charges": True, f"override{kind}Charges": n} if n else {f"use{kind}Charges": False})["dps"] for n in shares}
    return sum(share * at[n] for n, share in shares.items()), at


def flasks(rows: list[dict], steps: list[dict], traits: dict[str, list[str]], chalices: list[dict]) -> list[dict]:
    """Each worn flask: charges held, spent on a use, gained a second with their sources, and what else takes them."""
    seconds, out = sum(s["seconds"] for s in steps), []
    for slot in sorted({r["slot"] for r in rows if r.get("slot", "").startswith("Flask")}):
        own = [r for r in rows if r.get("slot") == slot]
        kind = "Mana" if "Mana" in own[0]["base"] else "Life"
        use = next((m for r in own if (m := re.search(r"Consumes (\d+) of (\d+) Charges on use", r["line"]))), None)
        if not use:
            continue
        others = [r for r in rows if r.get("slot", "")[:5] not in ("Flask", "Charm")]
        text = [r["line"] for r in own]
        more = sum(float(m[1]) for r in own if (m := re.fullmatch(r"(\d+)% increased Charges gained", r["line"])))
        more += sum(float(m[1]) for r in others if (m := re.fullmatch(rf"(\d+)% increased (?:{kind} )?Flask Charges gained", r["line"], re.I)))
        income = [(r["from"], float(m[1])) for r in own + others
                  if (m := re.fullmatch(rf"(?:{kind} Flasks gain|Flasks gain|Gains?|Grants you) ([\d.]+) (?:Flask )?charges per Second", r["line"], re.I))]
        income += [(c["from"], fight_rows.setting("chalice_charges") * c["share"]) for c in chalices]
        takes = []
        for r in others:
            m = re.search(rf"Bow Attacks consume (\d+)% of your maximum {kind} Flask Charges", r["line"], re.I)
            if m:
                uses = sum({"Bow", "Attack"} <= set(traits[s["skill"]]) for s in steps)
                takes.append({"from": r["from"], "each": int(int(use[2]) * int(m[1]) / 100), "a_second": uses / seconds})
        known = "|".join(("increased", "charges per second", "Consumes", "reduced", "% of your maximum"))
        never = any("cannot be Used" in s for s in text)
        out.append({"slot": slot, "name": own[0]["from"], "kind": kind, "holds": int(use[2]), "per_use": int(use[1]), "increased": more, "income": income,
                    "gain": sum(n for _, n in income) * (1 + more / 100), "takes": takes, "never_used": never,
                    "by_hand": not never and not any("Cannot be Used manually" in s for s in text),
                    "uncounted": [r for r in own * (not never) + others if re.search(r"flask|Overflowing Chalice", r["line"], re.I) and re.search(r"charge|Used when|Chalice (?!for)", r["line"], re.I)
                                  and not re.search(known, r["line"], re.I) and not re.search("Mana" if kind == "Life" else "Life", r["line"])]})
    return out


def landed(found: dict, enemy: dict) -> None:
    """Moves lines that wait for a Freeze, Shock or other ailment to the timed ones when the build's hits put it on (ailments.on_enemy)."""
    for x in list(found["waiting"]):
        m = ailments.WAITS.search(x["line"])
        per_s = sum(enemy[k]["per_s"] for k in ailments.kinds_in(m[1])) if m else 0
        if x["every"] and per_s > 0:
            found["waiting"].remove(x)
            found["timed"].append({**x, "every": max(x["every"], 1 / per_s), "why": f"its hits put {m[1].strip()} on the boss every {1 / per_s:.1f} s (tools/ailments.py)"})


def budget(pob: Pob, info: dict, cycle: str, count: list[str], enemy: dict | None = None, more: list[str] = ()) -> dict:
    """Everything the page prints, for the loadout PoB is on. Raises ValueError when the cycle can't be read.
    enemy: how often each ailment lands on the boss (ailments.measure), so lines that wait for one count.
    more: supports PoB doesn't have, as "<skill>=<support>"."""
    main = info["context"]["main_skill"]
    rows, facts = lines_of(pob)
    rows += added(more, rows)
    gems = build_view.gem_catalogue()
    casts = pob.costs()
    steps = fight_play.unrolled(mana_fight.read_cycle(cycle, casts, main, 0.0), fight_rows.setting("longest"))
    cooldowns = {c["name"]: c["cooldown"] for c in casts}
    chalices = chalice(rows, steps, cooldowns)
    for s in steps:
        s["set"] = set_of(s["skill"], facts["types"], gems)
    names = [s["skill"] for s in steps]
    unknown = [c for c in count if c.lower() not in {r["from"].lower() for r in rows}]
    if unknown:
        raise ValueError(f"--count names nothing in this loadout: {', '.join(unknown)}")
    traits = {n: pob.show(n)["context"]["skill_types"] for n in dict.fromkeys(names)}
    pob.show(main)
    seconds = sum(s["seconds"] for s in steps)
    share = sum(s["seconds"] for s in steps if s["skill"] == main) / seconds
    out = {"cycle": cycle, "steps": steps, "seconds": seconds, "main": main, "main_share": share, "charges": {}, "swaps": facts["swaps"], "chalice": chalices,
           "both_hands": [n for n in traits if any(r["gem"] and r["skill"] == n and re.search("both weapons Hit separately", r["line"]) for r in rows)],
           "flasks": flasks(rows, steps, traits, chalices)}
    for kind in KINDS:
        found = read_charges(rows, kind, names, count, traits)
        found["needs"] = {s: n[kind] for s, n in facts["needs"].items() if kind in n}
        if found["on_break"]:
            found["armour"] = armour(rows, names, seconds)
        if enemy:
            landed(found, enemy)
        most = int(facts["maximum"][kind] or 0)
        if not (found["per_use"] or found["on_break"] or found["timed"] or found["spend"] or found["waiting"]):
            continue
        low, high = (play(found, steps, most, each) for each in (False, True))
        e = {"most": most, "found": found, "low": low, "high": high, "dps": None, "begins": begins(found, steps, most)}
        if main in found["spend"]:
            e["full_dps"] = info["base"]["dps"]
            e["dps"], e["at"] = damage(pob, kind, {n: 1 / (most + 1) for n in range(most + 1)})
            e["dps"] = [sum(p * e["at"][n] for n, p in r["at_use"][main].items()) * share for r in (low, high)]
        out["charges"][kind] = e
    return out


def finder(pob: Pob, main: str, kind: str, spender: str) -> tuple[list[str], object]:
    """For fights.py: the skills that would give this kind of charge when pressed, best first, and a function that says for the steps of a cycle how many
    charges `spender` finds: (rolled once a gain, once a charge), each {charges: share of its uses}. Lines that wait for something don't count."""
    rows, facts = lines_of(pob)
    gems, most, known = build_view.gem_catalogue(), int(facts["maximum"][kind] or 0), {}

    def traits(names) -> dict[str, list[str]]:
        if new := [n for n in names if n not in known]:
            known.update((n, pob.show(n)["context"]["skill_types"]) for n in new)
            pob.show(main)
        return known

    def finds(steps: list[dict]) -> tuple[dict[int, float], dict[int, float]]:
        steps = [{**s, "set": set_of(s["skill"], facts["types"], gems)} for s in fight_play.unrolled(steps, fight_rows.setting("longest"))]
        names = [s["skill"] for s in steps]
        found = read_charges(rows, kind, names, [], traits(dict.fromkeys(names)))
        return tuple(play(found, steps, most, each)["at_use"].get(spender, {}) for each in (False, True))
    gives = [x for x in read_charges(rows, kind, [spender], [], traits([spender]))["waiting"] if x["why"].endswith("isn't in the cycle")]
    return list(dict.fromkeys(x["skill"] for x in sorted(gives, key=lambda x: -x["n"]))), finds


def span(a: float, b: float, form: str = "{:.2f}") -> str:
    a, b = form.format(a), form.format(b)
    return a if a == b else f"{a} to {b}"


def report(b: dict) -> tuple[str, bool]:
    """The page, and whether every spender finds what it wants."""
    out, fine, assumed = [], True, []
    each = {s["skill"]: s for s in b["steps"]}
    out.append(f"{b['cycle']}: {b['seconds']:.2f} s a round (" + ", ".join(f"{n} {s['seconds']:.2f} s with weapon set {s['set']}" for n, s in each.items()) + ")")
    if len({s["set"] for s in each.values()}) > 1:
        assumed.append("swapping weapon sets takes no time")
    for lost, got in b["swaps"].items():
        out.append(f"This build gains {got} Charges instead of {lost} Charges")
    for kind, e in b["charges"].items():
        f, low, high = e["found"], e["low"], e["high"]
        out += ["", f"## {kind} Charges, {e['most']} at most, a second"]
        for x in f["per_use"] + f["on_break"] + f["timed"]:
            when = "each use" if x in f["per_use"] else "each time it breaks the boss's Armour" if x in f["on_break"] else f"every {x['every']:g} s"
            out.append(f"  + {span(low['gained'].get(x['from'], 0), high['gained'].get(x['from'], 0))}  {x['from']}: {x['n']:g} {when}, extra charges included")
            assumed.append(f"{x['from']}: {x['why']}")
            if x["from"] in b["both_hands"]:
                assumed.append(f"{x['from']} hits with both weapons, but gives its charges once a use")
        for x in f["extra"]:
            which = f"with weapon set {x['set']}" if x["set"] else f"for {x['only']}" if x["only"] else "always"
            out.append(f"      extra: {x['chance']:.0%} from {x['from']}, {which}" + (" (a third of its random charges)" if x["random"] else ""))
        for skill, r in low["at_use"].items():
            need = f["needs"].get(skill)
            out.append(f"  - {span(low['spent'], high['spent'])}  {skill}, " + (f"{need} a use; with fewer it can't be used" if need else "all it finds"))
            mean = [sum(n * p for n, p in x["at_use"][skill].items()) for x in (low, high)]
            full = [sum(p for n, p in x["at_use"][skill].items() if n >= (need or e["most"])) for x in (low, high)]
            out.append(f"      finds {span(*mean, '{:.1f}')} on average, and all {need or e['most']} on {span(*full, '{:.0%}')} of its uses")
            fine &= full[0] > 0.99
            if need:
                out.append(f"      from no charges it is used within 5 s in {e['begins'][skill]:.0%} of fights" + (": in the others nothing uses up the first broken Armour, so press a skill that does" if f["on_break"] and e["begins"][skill] < 0.95 else ""))
            if not need:
                assumed.append(f"{skill} spends all {kind} Charges on each use")
        if a := f.get("armour"):
            by = a["uses"] + [f"the totems' {' and '.join(t['slams'])}" for t in a["totems"].values() if t["uses"]]
            assumed.append(f"broken Armour is used up by {', '.join(by)}, so it can be broken again" if by else f"nothing here uses up the broken Armour, so it can't be broken again for {a['lasts']:g} s")
            if any(t["uses"] for t in a["totems"].values()):
                assumed.append("a standing totem hits between any two of your uses")
            if renewed := a["sunders"] + [s for t in a["totems"].values() if t["sunders"] for s in t["slams"]]:
                assumed.append(f"{', '.join(dict.fromkeys(renewed))} leaves Sundered Armour, which can't be broken further, and renews it (C-0097)")
        for x in f["drain"]:
            out.append(f"  - {span(low['drained'], high['drained'])}  {x['from']}, one every {x['every']:g} s")
        if max(low["wasted"], high["wasted"]) > 0.005:
            out.append(f"  - {span(low['wasted'], high['wasted'])}  lost, already at the maximum")
        if max(low["ran_out"], high["ran_out"]) > 0.005:
            out.append(f"  - {span(low['ran_out'], high['ran_out'])}  ran out after {lasting(f):g} s")
        if not f["per_use"] and not f["timed"] and not f["on_break"]:
            out.append("  + 0  nothing that this cycle sets off")
        if e["dps"]:
            out.append(f"  PoB with full charges on every use, nonstop: {e['full_dps'] / 1e6:.2f}M. With this cycle: {span(*(d / 1e6 for d in e['dps']))}M")
            out.append("  PoB by charges found: " + ", ".join(f"{n} = {d / 1e6:.2f}M" for n, d in e["at"].items()))
            assumed.append(f"only {b['main']} deals damage, for its share of the round ({b['main_share']:.0%})")
        if f["extra"] and (f["per_use"] or f["timed"] or f["on_break"]):
            assumed.append("chances for an extra charge add up. The lower number rolls them once for each gain, the higher once for each charge: no text says which")
        for x in f["waiting"]:
            out.append(f"  not counted: {x['from']}, {x['n']:g}" + (f" at most every {x['every']:g} s" if x["every"] else "") + f" ({x['why']})")
        for x in f["uncounted"]:
            out.append(f"  not counted: {x['from']}: {x['line']}")
    if b["flasks"]:
        assumed += [c["why"] for c in b["chalice"]]
    for f in b["flasks"]:
        out += ["", f"## {f['name']} ({f['kind']} Flask, {f['holds']} charges), a second"]
        if f["never_used"]:
            out.append("  it can't be used, so its charges only matter to what takes them")
        for name, n in f["income"]:
            out.append(f"  + {n * (1 + f['increased'] / 100):.2f}  {name}: {n:g}" + (f" with {f['increased']:g}% increased charges gained" if f["increased"] else ""))
        if not f["income"]:
            out.append("  + 0  nothing fills it on a boss")
        if f["income"] and f["increased"]:
            assumed.append("increased charges gained also speeds up charges per second, as measured in game [R-0335]. PoB leaves it out")
        need = 0.0
        for t in f["takes"]:
            need += t["each"] * t["a_second"]
            out.append(f"  - {t['each'] * t['a_second']:.2f}  {t['from']}: {t['each']} for each use of a bow attack")
            assumed.append(f"PoB counts what {t['from']} gives on every use, paid for or not")
            assumed.append(f"{t['from']} takes its charges once for each use of the skill, not for each arrow")
        if need:
            short = need - f["gain"]
            fine &= short <= 1e-9
            out.append("  pays for every use" if short <= 1e-9 else f"  full, it lasts {f['holds'] / short:.0f} s; after that {f['gain'] / need:.0%} of the uses are paid for")
        if not f["never_used"]:
            left = f["gain"] - need
            when = "drinking it" if f["by_hand"] else "setting it off"
            out.append(f"  {when} costs {f['per_use']}: " + (f"once every {f['per_use'] / left:.1f} s for as long as the fight lasts" if left > 1e-9 else
                       f"{f['holds'] // f['per_use']} times from full" if not need else "nothing is left for it once the flask is empty"))
            if not f["by_hand"]:
                assumed.append(f"{f['name']} is set off by what it says, never by hand; whether this cycle does that isn't checked")
        for x in f["uncounted"]:
            out.append(f"  not counted: {x['from']}: {x['line']}")
    if not b["charges"] and not b["flasks"]:
        out.append("no charges and no flasks in this loadout")
    out += ["", "Assumed:"] + [f"  - {a}" for a in dict.fromkeys(assumed + ["a boss gives no charges for kills", "every use hits"])]
    out.append("ENOUGH: every use finds what it spends" if fine else "NOT ENOUGH: some uses find less than they want")
    return "\n".join(out), fine


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--cycle", help="what you press, over and over, as for mana_fight.py")
    ap.add_argument("--count", action="append", default=[], metavar="NAME", help="count this source although it waits for a condition")
    ap.add_argument("--with", action="append", default=[], dest="more", metavar='"SKILL=SUPPORT"', help="a support PoB doesn't have, read from the toolkit's gem page")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        with Pob() as pob:
            info = pob.load(a.build)
            if a.loadout:
                if a.loadout not in pob.loadouts():
                    ap.error(f"no loadout '{a.loadout}'; it has {', '.join(pob.loadouts()) or 'none'}")
                info = pob.loadout(a.loadout)
            told = a.cycle or fight_rows.plan_of(a.build, a.loadout).get("cycle")
            b = budget(pob, info, told or info["context"]["main_skill"], a.count, ailments.on_boss(pob, info)["enemy"], a.more)
    except (PobError, ValueError, OSError) as e:
        print(f"could not work out the charges of {a.build.name}: {e}", file=sys.stderr)
        return 2
    text, fine = report(b)
    if a.json:
        print(json.dumps(b, indent=1))
        return 0 if fine else 1
    print(f"{a.build.name}{', ' + a.loadout if a.loadout else ''}")
    if not told:
        print(f"WARNING: no cycle given, so this is {b['main']} used all the time. Give what you press with --cycle")
    print(text)
    return 0 if fine else 1


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
