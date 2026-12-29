#!/usr/bin/env python3
"""Play a boss fight out hit by hit, for what PoB can't count: triggers, explosions, bleeds, poisons, Haemocrystals, several hits on one target.

  python tools/fights.py play <build.xml> --loadout "<name>"                      average damage against giga-juice, the hardest boss
  python tools/fights.py play <build.xml> --loadout "<name>" --seconds 30         ... over 30 s, whatever the boss's life
  python tools/fights.py play <build.xml> --loadout "<name>" --cycle "Perforate, Cyclone@4"      what you press, over and over
  python tools/fights.py plan <build.xml> --loadout "<name>" --cycle "Engage*2, Spiral Volley" --why "..."    save how it is played, for every tool
  python tools/fights.py plan <build.xml>                                         show what is saved
  python tools/fights.py rows                                                     the hit rates, triggers, lines and assumptions it uses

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
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fight_rows  # noqa: E402
from fight_play import Ailment, Blow, Change, Pool, Trigger, fights, press_times  # noqa: E402

CASES = ("low", "likely", "high")
MOVES = 0.02     # a range smaller than this share isn't worth three numbers


# ---------------------------------------------------------------- from PoB and the rows to a fight
def facts(pob, info: dict, plan: dict | None = None) -> dict:
    """What a fight needs of the loadout PoB is on beside its skills' numbers: plan, main skill, the lines that change ailments, trigger chances, pools."""
    import charge_budget
    import mana_fight
    plan, base = plan or {}, info["base"]
    lines, items = list(dict.fromkeys(r["line"] for r in charge_budget.lines_of(pob)[0])), pob.describe()["items"] or {}
    said = fight_rows.changes(lines)
    alone = mana_fight.runs_itself(items, "\n".join(items.values()), any(n["name"] == "Mind Over Matter" for n in pob.view()["nodes"]))
    chances = {}
    for ident, row in fight_rows.triggers().items():
        if row["chance"] is None:
            found = [m for t in lines if (m := re.search(rf"([\d.]+)% chance to Trigger {re.escape(row['name'])}(?: per (\d+) (Strength|Dexterity|Intelligence))?", t, re.I))]
            chances[ident] = sum(float(m[1]) * (int(base[m[3][:3].lower()] // int(m[2])) if m[2] else 1) for m in found)
    return {"main": info["context"]["main_skill"], "plan": plan, "chances": chances, "runs_itself": alone["mana"],
            "changes": [{k: r[k] for k in ("does", "event", "chance", "age", "seconds", "text", "keeps_low", "keeps_likely", "keeps_high") if k in r} for r in said]}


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
    pressed = [s for s in skills if cycle and re.search(rf"(?:^|,)\s*{re.escape(s)}\s*(?:[*@=+,]|$)", cycle)] or [told["main"]]
    wanted = {w.strip().lower() for w in re.split(r"[;\n]", told["plan"].get("counts") or "") if w.strip()}
    named = {(r["name"], r["part"]) for r in fight_rows._table("fight_hit") if r["part"]}
    any_counted = any(r.get("counted") for r in rows)
    out, seen, left = [], set(), []
    for r in sorted(rows, key=lambda r: (not r["picked"], not r.get("counted"), not r.get("main"))):
        hurts, me = r["plain"] > 0 or r["dot_dps"] > 0 or r["ailments"], (r["id"], r["part"], r["skill_part"])
        asked = f"{r['name']}: {r['part']}".lower() in wanted or r["name"].lower() in wanted
        use = (r.get("counted") or r.get("main") and not any_counted or asked or r["id"] in triggers or cycle and r["name"] in pressed) if r["picked"] else (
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
    pressed, names = told["pressed"], labels(rows)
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
    for r, name in zip(rows, names):
        times, delay, again = 1.0, 0.0, 0.0
        for h in fight_rows.hits_on(r["id"], r["part"], r["supports"], {k for k in ("crossbow", "shotgun") if r[k] and r["projectiles"] > 1}):
            shots = max(1.0, r["projectiles"])
            n = {k: h[k] if h[k] is not None else max(1.0, shots * fight_rows.setting("shotgun_share")) if k == "likely" and h["basis"] == "estimate" else shots for k in CASES}
            times, delay, again = times * n[case], delay + h["delay_s"], max(again, h["again_s"])
            span = f"{n['low']:g} to {n['high']:g}, likely {n['likely']:g}" if n["low"] != n["high"] else f"{n['likely']:g}"
            said.append(f"{name}: {span} hits on the boss for each one PoB counts ({h['basis']}): {h['why']} [{h['source']}]")
        count = r.get("count") or 1
        blow = Blow(name, None, r["plain"], r["crit_hit"], r["crit"] / 100, r["lo"], r["hi"], times, delay, again, steady=r["dot_dps"] * count)
        for kind, a in r["ailments"].items():
            k = half if kind == "bleed" else 1.0
            blow.ailments[kind] = Ailment(a["plain"] * k, a["crit"] * k, a["on_hit"] / 100, a["on_crit"] / 100, a["seconds"], a["most"])
        rule = rules.get(r["id"])
        chance = None if not rule else rule["chance"] if rule["chance"] is not None else told["chances"].get(r["id"]) or None
        if rule and rule["event"] == "time":
            blow.rate = r["mult"] * count / rule["cooldown_s"]
            said.append(f"{name}: goes off by itself every {rule['cooldown_s']:g} s ({rule['basis']}): {rule['why']} [{rule['source']}]")
        elif rule and chance and not rule["bleed_share"]:
            wait = max(r["cooldown"] or rule["cooldown_s"], fight_rows.setting("shortest_cooldown"))
            triggers.append(Trigger(name, rule["event"], frozenset(), min(1.0, chance / 100), wait, max(r["stored"], rule["stored"]), rule["delay_s"], len(blows), r["mult"] * count))
            said.append(f"{name}: goes off on {_event(rule)} ({min(100, chance):g}%), every {wait:.2g} s with {max(r['stored'], rule['stored'])} stored ({rule['basis']}): {rule['why']} [{rule['source']}]")
        elif rule and rule["bleed_share"]:
            pass   # its balls deal a share of the bleed, below
        elif r["name"] in pressed and not r["minion"] and not r["triggered"]:
            blow.skill = r["name"]
            if r["limit"] > 0 and r["detonation"] > 0:
                blow.each, blow.most, blow.delay = r["mult"] * count, int(r["limit"]), delay + r["detonation"]
                said.append(f"{name}: hits {r['detonation']:.2g} s after the use, with {r['limit']:g} waiting at most")
            else:
                blow.each, blow.speed = one_use(r)
                blow.each *= count
                if r["detonation"] > 0 and r["id"] not in waits:
                    blow.delay += r["detonation"]
                    said.append(f"{name}: hits {r['detonation']:.2g} s after the use")
        else:
            blow.rate = r["hits_ps"] * count
            if blow.rate:
                said.append(f"{name}: isn't pressed in this cycle, so it hits {blow.rate:.2f} times a second as PoB says")
        blows.append(blow)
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
        if not t.by:
            t.by = frozenset(n for n in names if n != t.name)
    if any(b.steady for b in blows):
        said.append("damage over time from the ground or the skill itself counts all the time, as in PoB")
    return blows, triggers, changes, said


def _event(rule: dict) -> str:
    who = "the linked skill" if rule["by"] == "linked" else "other skills"
    return {"use": f"each use of {who}", "hit": f"hits of {who}", "crit": f"critical hits of {who}", "poison": f"poisons of {who}", "ignite": f"ignites of {who}",
            "hit bleeding": f"hits of {who} while it bleeds"}[rule["event"]]


def one_use(r: dict) -> tuple[float, float]:
    """(hits of one use, uses a second) as PoB counts them. A skill held until it lets go once (Snipe) takes longer than PoB's speed says; one that
    can't hit a target as often as it is used leaves some uses without a hit."""
    if not r["speed"] or r["held"] and r["hits_ps"] < r["speed"] * r["mult"]:
        return r["mult"], r["hits_ps"] / r["mult"] if r["mult"] else 0.0
    return r["hits_ps"] / r["speed"], r["speed"]


def cycle_of(rows: list[dict], told: dict) -> list[dict]:
    """The steps of the plan's cycle, or the main skill over and over, with each one's cost."""
    import mana_fight
    casts = [{**r, "prices": [{"resource": "Life", "cost": r["life"]}] if r["life"] else []} for r in rows if r["picked"]]
    if text := told["plan"].get("cycle"):
        return mana_fight.read_cycle(text, casts, told["main"], 0.0)
    r = max((r for r in casts if r["name"] == told["main"]), key=lambda r: (bool(r.get("main")), r["speed"]), default=None)
    if not r or not one_use(r)[1]:
        return []
    each = r["cast"] if r["cooldown"] and r["cast"] else 1 / one_use(r)[1]
    return [{"skill": r["name"], "seconds": each, "cooldown": r["cooldown"], "stored": max(1, int(r["stored"])), "cost": r["mana"] or r["mana_ps"] * each, "life": r["life"] or r["life_ps"] * each, "gain": 0.0, "leech": 0.0, "deals": True}]


def simulate(rows: list[dict], told: dict, m: dict, *, life: float = 0.0, seconds: float = 0.0, n: int | None = None, seed: int | None = None, cases=CASES, recovery: float = 1.0) -> dict:
    """The fight for these rows of Pob.parts. m: PoB's numbers for the build (its pools). life: the boss's, in PoB's numbers. recovery: what the map leaves of
    life recovery. Pure: no PoB, so a search can ask it at every try."""
    playing, pressed, left = in_play(rows, told)
    told = {**told, "pressed": pressed, "poison_rate": m.get("poison_rate")}
    n, seed = n or int(fight_rows.setting("fights")), seed if seed is not None else int(fight_rows.setting("seed"))
    longest, plan = seconds or fight_rows.setting("longest"), told["plan"]
    steps, said, pool, blood = cycle_of(rows, told), [], None, None
    if steps:
        if any(s["cost"] for s in steps):
            pool = Pool(m["mana_unreserved"], m["mana_regen"] + m["mana_leech"] + (float(plan["extra_mana"]) if plan.get("extra_mana") else told["runs_itself"]), longest=longest)
        if any(s["life"] for s in steps):
            blood = Pool(m["life"], (m["life_regen"] + m["life_leech"]) * recovery, longest=longest)
        presses = press_times(steps, longest, pool, blood)
        how = plan.get("cycle") or f"{told['main']} all the time"
        for p, word in ((pool, "mana"), (blood, "life")):
            if p and p.waited > 0.5:
                said.append(f"waits {p.waited:.1f} of {longest:g} s for {word}, with no flask pressed")
    else:
        presses, how = [], "nothing to press: everything runs by itself"
    ramp = None
    if plan.get("ramp_seconds") and told.get("ramp_share"):
        ramp = (told["ramp_share"], float(plan["ramp_seconds"]))
        said.append(f"starts at {ramp[0]:.0%} of the damage and reaches all of it after {ramp[1]:g} s ({plan.get('ramp')})")
    out, assumed = {}, []
    for case in cases:
        blows, triggers, changes, assumed = compose(playing, told, case, rows)
        key = repr((blows, triggers))
        same = next((c for c in out if out[c]["key"] == key), None)
        out[case] = out[same] if same else {**fights(blows, triggers, presses, changes, n=n, seed=seed, life=life, seconds=longest, ramp=ramp, double=fight_rows.setting("aggravated") if any(
            c.event != "bleed" and c.does == "aggravate" for c in changes) and not any(c.event == "bleed" for c in changes) else 1.0), "key": key}
    for r in out.values():
        r.pop("key", None)
    return {"how": how, "cases": out, "assumed": [*said, *assumed], "left_out": left, "fights": n, "seed": seed}


def against(pob, info: dict, plan: dict | None = None, preset: str = "giga-juice", seconds: float = 0.0, n: int | None = None, seed: int | None = None) -> dict:
    """Simulate the loadout PoB is on, against a boss preset of juice_boss.py or for so many seconds. What agents get."""
    import juice_boss
    told, rows = facts(pob, info, plan), pob.parts(every=True)
    told["ramp_share"] = ramp_share(pob, info["base"]["dps"], told["plan"])
    life, recovery = 0.0, 1.0
    if not seconds:
        boss = juice_boss.build_boss(juice_boss.PRESETS[preset], "expected")
        t = juice_boss.live_ttk(pob, info, boss)
        if not t:
            raise ValueError("PoB gives this loadout no damage")
        life, recovery = t["ttk_exact_s"] * info["base"]["dps"], 1 - boss.get("life_recovery_less_pct", 0) / 100
    r = simulate(rows, told, info["base"], life=life, seconds=seconds, n=n, seed=seed, recovery=recovery)
    return {"pob_dps": info["base"].get("peak_dps", info["base"]["dps"]), "against": f"{seconds:g} s" if seconds else preset, "boss_life": life, **r}


def ramp_share(pob, dps: float, plan: dict) -> float:
    """What PoB's damage is at the start of a build-up, as a share of the whole."""
    if not plan.get("ramp") or dps <= 0:
        return 0.0
    return pob.with_settings({plan["ramp"]: float(plan.get("ramp_from") or 0)})["dps"] / pob.with_settings({plan["ramp"]: float(plan["ramp_to"])})["dps"]


# ---------------------------------------------------------------- as the score of a search
class Score:
    """What --average sim works with: judges PoB's numbers by the simulated average. fight_average.py starts it."""
    skills: list[str] = []

    def __init__(self, constants: dict | None = None):
        self.constants, self.known = constants or {}, {}
        self.fighters = self.constants.get("fighters", [])

    @staticmethod
    def work_out(pob, build: Path, loadout: str | None) -> dict:
        """What is worked out once at the start: which skills play and what of the loadout stays the same."""
        info = pob.load(build)
        info = pob.loadout(loadout) if loadout else info
        told, rows = facts(pob, info, fight_rows.plan_of(build, loadout)), pob.parts()
        told["ramp_share"] = ramp_share(pob, info["base"]["dps"], told["plan"])
        playing, pressed, _ = in_play(rows, told)
        keep = {(r["group"], r["nth"]) for r in rows if r["name"] in pressed or r["id"] in fight_rows.triggers() or any(r is p for p in playing)}
        return {"told": told, "fighters": sorted(keep)}

    def put_on(self, m: dict) -> dict:
        rows = [{"ailments": {}, "skill_part": None, **r} for r in m.get("parts") or []]
        if not rows:
            return {**m, "peak_dps": m["dps"]}
        at = json.dumps([rows, m["mana_unreserved"], m["mana_regen"], m["mana_leech"], m["life"]], sort_keys=True)
        if at not in self.known:
            r = simulate(rows, self.constants["told"], m, seconds=fight_rows.setting("search_length"), n=int(fight_rows.setting("fights_in_search")))
            self.known[at] = {f"sim_{c}": x["dps"] for c, x in r["cases"].items()}
        found = self.known[at]
        return {**m, "peak_dps": m["dps"], "dps": found["sim_likely"], **found}


# ---------------------------------------------------------------- the command
def report(r: dict) -> str:
    cases, likely = r["cases"], r["cases"]["likely"]
    big = lambda x: f"{x / 1e6:,.2f}M"  # noqa: E731
    low, high = cases["low"]["dps"], cases["high"]["dps"]
    out = [f"{r['how']}, against {r['against']}" + (f" ({big(r['boss_life'])} life in PoB's numbers)" if r["boss_life"] else "")]
    out.append(f"  {big(likely['dps'])} DPS on average" + (f", {big(low)} to {big(high)} by what isn't known" if high - low > MOVES * likely["dps"] else "")
               + f"; PoB shows {big(r['pob_dps'])}")
    out.append(f"  luck: one fight in ten below {big(likely['low_luck'])}, one in ten above {big(likely['high_luck'])}")
    if r["boss_life"]:
        out.append(f"  kill in {likely['time_s']:.1f} s" if likely["killed"] == 1 else f"  killed in {likely['killed']:.0%} of the fights within the time")
    for name, dps in sorted(likely["dps_by"].items(), key=lambda kv: -kv[1]):
        if dps > 0:
            hits, uses = likely["hits_ps"].get(name), likely["uses_ps"].get(name)
            out.append(f"  {big(dps):>9}  {name}" + (f", {hits:.2f} hits a second" if hits else "") + (f", set off {uses:.2f} times a second" if uses else "")
                       + (f", on the boss {likely['up'][name]:.0%} of the time" if name in likely["up"] else ""))
    out += ["Assumed:"] + [f"  - {a}" for a in dict.fromkeys([*r["assumed"], "every use hits, and you never stop to dodge"])]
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
        x.add_argument("--counts", help='parts of skills to count that PoB has not picked: "Comet: Fire-Infused; Snap"')
    p.add_argument("--preset", default="giga-juice", help="the boss (juice_boss.py list)")
    p.add_argument("--seconds", type=float, default=0.0, help="judge this long a fight instead of a boss's life")
    p.add_argument("--fights", type=int)
    p.add_argument("--seed", type=int)
    p.add_argument("--save", action="store_true", help="keep the result in the records database")
    p.add_argument("--json", action="store_true")
    q.add_argument("--why", help="needed to save")
    q.add_argument("--drop", action="store_true", help="take the saved plan back")
    a = ap.parse_args()
    if a.do == "rows":
        for t in ("fight_hit", "fight_trigger", "fight_line", "fight_setting"):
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
            r = against(pob, info, {**fight_rows.plan_of(a.build, a.loadout), **asked}, a.preset, a.seconds, a.fights, a.seed)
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
