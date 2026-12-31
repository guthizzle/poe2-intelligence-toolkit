#!/usr/bin/env python3
"""What we told the owner beside what really happened: boss fights, sales, crafts and in-game tests, and what nobody has tested yet.

  python tools/outcomes.py                              how far off we were, by kind and stage
  python tools/outcomes.py builds|prices|crafts|rules   one part, each case with its id
  python tools/outcomes.py plays <character> <build id> --why "..."    which build a character plays, where the class alone doesn't say it; `none`: one we made no plan for
  python tools/outcomes.py misses                       files a tool gap for every part that keeps missing (`my_listings.py check` runs it)

Nothing is typed in: fights come from boss_kills.py, prices of a sale's own day from price_error.py, said and sold craft prices from the crafts, tests from
owner_tests.py. Damage: what our last final check from before the fight promised at that level, against the game's number while hitting. That holds the whole plan
against the game, gear the owner didn't have included; whether PoB's sum itself is right is `boss_kills.py gap`. Agents: `get_outcomes`. Stdlib only.
"""
from __future__ import annotations

import argparse
import math
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import monsters  # noqa: E402
import records  # noqa: E402

STEP = 20                           # levels in one stage of a build
NEAR = 8                            # how many levels a promise may lie from the fight when no two of them lie around it
FIGHTS, HITS, SALES, CRAFTS = 5, (0.75, 1.33), 8, 5    # fights before a stage counts as missing, and between which shares it doesn't; sales and crafts likewise
MISS = 2                            # the usual factor a price may be off (the owner, 2026-12-25: about twice off isn't good enough)
FOLLOWED = 365                      # days back that whole crafts are looked at
PLAYED = ("playing", "picked")
NONE = "none"                       # what `plays` takes for a character on a build of the owner's own, which we promised nothing for


def asked(query: str, args: tuple = ()) -> list[dict]:
    with records.ONE_AT_A_TIME:
        cur = records.connect("boss-fights", "maps", "builds", "build-receipts", "build-status", "build-game", "build-players", "craft-said", "own-sales", "owner-tests").execute(query, args)
        names = [c[0] for c in cur.description]
        return [dict(zip(names, r)) for r in cur]


def off(shares: list[float]) -> float:
    """The factor a guess is usually off by, whichever way."""
    return math.exp(statistics.median(abs(math.log(s)) for s in shares))


# ---------------------------------------------------------------- which build a character plays
def folder(path: str) -> str:
    return path.rpartition("/")[0]


def players() -> tuple[dict[str, str], list[dict]]:
    """({character: the build named by hand, None for one of the owner's own}, every status a build with a file ever had, oldest first, with its class and folder)."""
    named = {r["character"]: r["build"] for r in asked("select character, build from build_player order by at")}
    where = {r["id"]: folder(r["path"]) for r in asked("select b.id, f.path from build b join build_file f on f.save = b.save and f.line = b.line order by b.at")}
    return named, [{**r, "folder": where[r["build"]], "class": where[r["build"]].split("/")[1]} for r in asked("select build, status, at from build_status order by at") if r["build"] in where]


def plays(fight: dict, named: dict, states: list[dict], classes: dict[str, set[str]]) -> tuple[str | None, bool]:
    """(the folder of the build this fight was fought with, whether that is sure). Named by hand; else the build of that class that was being played then. One only picked is a guess."""
    if build := named.get(fight["character"]):
        return next((s["folder"] for s in states if s["build"] == build), None), True
    then: dict[str, dict] = {}
    for s in states:
        if s["at"] <= fight["at"] and s["class"] in classes.get(fight["character"], ()):
            then[s["build"]] = s
    for status in PLAYED:
        if on := [s for s in then.values() if s["status"] == status]:
            return on[-1]["folder"] if status == PLAYED[0] else max(on, key=lambda s: s["at"])["folder"], status == PLAYED[0]
    return None, False


# ---------------------------------------------------------------- boss fights
def promised(checks: list[dict], at: str, level: int) -> dict | None:
    """What we said the build does at this level, by the last final check from before the moment that says anything near it. Between two loadouts it grows evenly in per cent."""
    before: dict[str, dict[int, dict]] = {}
    for c in checks:
        if c["made_at"] < at and c["level"] and c["dps"]:
            here = before.setdefault(c["id"], {})
            if c["dps"] > here.get(int(c["level"]), {"dps": 0})["dps"]:
                here[int(c["level"])] = c
    for of in reversed(before.values()):
        low, high = max((v for v in of if v <= level), default=None), min((v for v in of if v >= level), default=None)
        if low is not None and high is not None:
            part = (level - low) / (high - low) if high > low else 0
            return {"dps": of[low]["dps"] ** (1 - part) * of[high]["dps"] ** part, "receipt": of[low]["id"]}
        only = low if low is not None else high
        if only is not None and abs(only - level) <= NEAR:
            return {"dps": of[only]["dps"], "receipt": of[only]["id"]}
    return None


def fights() -> tuple[list[dict], Counter]:
    """(every boss fight that can be held against a promise, why the others can't). real and said: damage a second; share: real of said."""
    named, states = players()
    classes: dict[str, set[str]] = defaultdict(set)   # the log says Warrior until it ascends, then Titan
    for r in asked("select distinct character, ascendancy from map_run where ascendancy is not null"):
        classes[r["character"]].add(r["ascendancy"])
    checks: dict[str, list[dict]] = defaultdict(list)
    for r in asked("select r.path, r.id, r.made_at, m.level, m.dps, m.loadout from build_receipt r join build_measure m on m.save = r.save and m.line = r.line order by r.made_at"):
        checks[folder(r["path"])].append({**r, "made_at": r["made_at"].replace(" UTC", "").replace(" ", "T")})
    out, why = [], Counter()
    for f in asked("""select b.*, m.character as mapper, m.character_level from boss_fight b left join map_run m on b.at between m.started_at and m.ended_at
                      group by b.id order by b.at"""):
        f["character"] = f["character"] or f["mapper"]
        level = f["character_level"] or f["area_level"]
        if not f["area_level"] or not monsters.trusted(f):
            why["the boss's life didn't fit the game's tables, so part of the damage may be unread"] += 1
        elif (f["hitting"] or 0) < monsters.SECONDS:
            why[f"hitting for under {monsters.SECONDS} seconds"] += 1
        elif not f["character"]:
            why["character unknown"] += 1
        else:
            build, sure = plays(f, named, states, classes)
            if f["character"] in named and not named[f["character"]]:
                why["a build of the owner's own, which we promised nothing for"] += 1
            elif not build:
                why[f"no build known for {f['character']}: outcomes.py plays"] += 1
            elif not (said := promised(checks[build], f["at"], level)):
                why[f"no final check of {build.rpartition('/')[2]} from before the fight covers its level"] += 1
            else:
                out.append({"id": f["id"], "at": f["at"], "boss": f["boss"], "character": f["character"], "level": level, "build": build.rpartition("/")[2], "folder": build, "sure": sure,
                            "seconds": f["seconds"], "real": f["dps_hitting"], "said": said["dps"], "receipt": said["receipt"], "share": f["dps_hitting"] / said["dps"]})
    return out, why


def stage(level: int) -> str:
    low = (level - 1) // STEP * STEP
    return f"levels {low + 1}-{low + STEP}"


def by_stage(rows: list[dict]) -> list[dict]:
    """The middle share of each stage, whichever build it was. A fight whose build is only a guess doesn't count."""
    out: dict[str, list[dict]] = {}
    for r in sorted((r for r in rows if r["sure"]), key=lambda r: r["level"]):
        out.setdefault(stage(r["level"]), []).append(r)
    return [{"stage": k, "n": len(v), "builds": sorted({r["build"] for r in v}), "share": (mid := statistics.median(r["share"] for r in v)), "low": min(r["share"] for r in v),
             "high": max(r["share"] for r in v), "off": len(v) >= FIGHTS and not HITS[0] <= mid <= HITS[1]} for k, v in out.items()]


# ---------------------------------------------------------------- sales, crafts, tests
def sales() -> list[dict]:
    """Every sale for which we had said, or would have said that day, what the item sells for within a day. "least": gone within two hours, so perhaps too cheap."""
    import price_error
    import price_told
    import prices
    rows = price_error.told(price_error.cases(prices.Book(), lines=False)[0], price_told.rows(), Counter())
    return [{"id": r["id"], "at": f"{r['at']:%Y-%m-%dT%H:%MZ}", "kind": r["kind"], "base": r["item"].get("base", ""), "said": r["sells"], "sold": r["sold"], "least": r["how"] == "least", "share": r["sold"] / r["sells"]}
            for r in rows if r["sold"] and r["sells"] and not r["past"]]


def by_kind(rows: list[dict]) -> list[dict]:
    kinds: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        kinds[r["kind"]].append(r)
    return [{"kind": k, "n": len(v), "share": statistics.median(r["share"] for r in v), "miss": off([r["share"] for r in v]), "least": sum(r["least"] for r in v),
             "off": len(v) >= SALES and off([r["share"] for r in v]) > MISS} for k, v in sorted(kinds.items(), key=lambda x: -len(x[1]))]


def crafts() -> list[dict]:
    """Each craft: what we said its results sell for against the sale, and whole crafts: those the screen reader followed to the sale (crafts.py), and those saved with craft.py tried."""
    import craft
    import crafts as real
    import money
    import prices
    sold = {x["id"]: x for x in money.sales(prices.Book())}
    out: dict[str, list[dict]] = defaultdict(list)
    for r in {r["id"]: r for r in asked("select id, craft, at, list_div from craft_said order by at")}.values():
        if r["id"] in sold and (r["list_div"] or 0) >= 1:
            out[r["craft"]].append({"id": r["id"], "at": f"{sold[r['id']]['at']:%Y-%m-%dT%H:%MZ}", "said": r["list_div"], "got": sold[r["id"]]["div"], "what": "an end's price"})
    tries = {t["id"]: t for t in craft.tries()} | {c["craft"]: {"id": c["craft"], "craft": c["plan"]["craft"], "at": f"{real.when(c['sold']['at']):%Y-%m-%dT%H:%MZ}", "brought": c["sold"]["div"], "said_brings": c["plan"]["brings"],
                                                              "spent": c["cost"], "said_spent": c["plan"]["spent"]} for c in real.crafts(FOLLOWED) if c["plan"] and not c["lacks"]}
    for t in tries.values():
        if t["brought"] and t["said_brings"]:
            out[t["craft"]].append({"id": t["id"], "at": t["at"], "said": t["said_brings"], "got": t["brought"], "what": "a whole craft", "said_spent": t["said_spent"], "spent": t["spent"]})
    return by_craft(out)


def by_craft(cases: dict[str, list[dict]]) -> list[dict]:
    return [{"craft": k, "n": len(v), "share": statistics.median(x["got"] / x["said"] for x in v), "miss": (miss := off([x["got"] / x["said"] for x in v])),
             "off": len(v) >= CRAFTS and miss > MISS, "cases": v} for k, v in sorted(cases.items(), key=lambda x: -len(x[1])) if v]


def untested() -> list[dict]:
    """What the builds still in the running rest on that no game text and no test shows, with the damage it is worth."""
    return asked("""select b.id as build, s.status, l.about, l.without_dps, b.boss_dps from build b join build_lean l on l.save = b.save and l.line = b.line
                    join (select build, status, max(at) from build_status group by build) s on s.build = b.id
                    where l.kind = 'open' and b.at = (select max(at) from build where id = b.id) and s.status in ('playing', 'picked', 'waiting')
                    order by case s.status when 'playing' then 0 when 'picked' then 1 else 2 end, b.id""")


def tested() -> list[dict]:
    return asked("select build, at, what, result, value, source from build_game order by at")


# ---------------------------------------------------------------- serving
def share(x: float) -> str:
    return f"{x:.0%} of" if x < 2 else f"{x:.1f} times"


def damage_lines(rows: list[dict]) -> list[str]:
    return [f"{s['stage']}: the game gave {share(s['share'])} the damage we promised ({s['n']} boss fights, {s['low']:.0%} to {s['high']:.0%}; {', '.join(s['builds'])})"
            + ("" if s["n"] >= FIGHTS else ", too few to go by") for s in by_stage(rows)]


def price_lines(rows: list[dict]) -> list[str]:
    return [f"{k['kind']}: sold for {share(k['share'])} what we said that day in the middle, usually {k['miss']:.2f} times off ({k['n']} sales, {k['least']} of them gone within two hours)"
            + ("" if k["n"] >= SALES else ", too few to go by") for k in by_kind(rows)]


def costs(case: dict) -> str:
    return f"; cost {case['spent']:.1f}, said {case['said_spent']:.1f}" if case.get("spent") and case.get("said_spent") else ""


def craft_lines(rows: list[dict]) -> list[str]:
    return [f"{c['craft']}: brought {share(c['share'])} what we said in the middle, usually {c['miss']:.2f} times off ({c['n']} sold)" + ("" if c["n"] >= CRAFTS else ", too few to go by") for c in rows]


def at_start(kind: str) -> list[str]:
    """For task.py start: how far off such answers were for the owner."""
    try:
        return damage_lines(fights()[0]) if kind == "build" else price_lines(sales())[:4] if kind == "price" else craft_lines(crafts())[:4] if kind == "craft" else []
    except (Exception, SystemExit) as e:  # noqa: BLE001  a job never waits for this
        return [f"couldn't be read ({type(e).__name__}: {e}): python tools/outcomes.py"]


@lru_cache(1)
def _real() -> list[dict]:
    return fights()[0]


def at_level(level: int) -> str:
    """For build_check.py: how the real fights at this stage went against what we promised, whichever build it was. "" when too few say it, or they can't be read."""
    try:
        return next((damage_lines([r for r in _real() if stage(r["level"]) == s["stage"]])[0] for s in by_stage(_real()) if s["stage"] == stage(level) and s["n"] >= FIGHTS), "")
    except (Exception, SystemExit):  # noqa: BLE001  a check never fails for this
        return ""


def of_build(paths_: list[str]) -> list[str]:
    """For builds.py show: the real fights of the build these files belong to."""
    return damage_lines([r for r in fights()[0] if r["folder"] in {folder(p) for p in paths_}])


def get_outcomes(part: str = "") -> dict:
    """What we told the owner beside what happened, from their own fights, sales, crafts and tests: {"builds": by stage, "prices": by kind, "crafts": by craft, "tested", "untested"}.
    share: real part of what we said. part: only one of builds, prices, crafts, rules."""
    want = lambda p: part in ("", p)  # noqa: E731
    out: dict = {}
    if want("builds"):
        rows, why = fights()
        out |= {"builds": by_stage(rows), "fights": rows, "fights_left_out": dict(why)}
    if want("prices"):
        out["prices"] = by_kind(sales())
    if want("crafts"):
        out["crafts"] = crafts()
    if want("rules"):
        out |= {"tested": tested(), "untested": untested()}
    return out


def misses(found: dict, since: str = "") -> list[tuple[str, str, str]]:
    """(tool, what it should give, what to do meanwhile) of every part that keeps missing in what happened after `since`. found: "fights", "sales" and "crafts".
    What it should give stays the same words from run to run, so that a gap is filed once."""
    late = lambda rows: [r for r in rows if r["at"] > since]  # noqa: E731
    stages = [s for s in by_stage(late(found["fights"])) if s["off"]]
    out = [("build_check.py", "damage that the owner reaches in the game at every stage of a build",
            "take less: " + ", ".join(f"{s['share']:.2f} times the promised damage at {s['stage']} ({s['n']} boss fights)" for s in stages) + ". python tools/outcomes.py builds")] if stages else []
    out += [("item_value.py", f"prices of {k['kind'].lower()} that are at most {MISS} times off from what the owner's sell for", f"give the range: {k['n']} sales, usually {k['miss']:.2f} times off, python tools/outcomes.py prices")
            for k in by_kind(late(found["sales"])) if k["off"]]
    return out + [("craft.py", f"what {c['craft']} brings, at most {MISS} times off", f"go by the sales: {c['n']}, usually {c['miss']:.2f} times off, python tools/outcomes.py crafts")
                  for c in by_craft({c["craft"]: late(c["cases"]) for c in found["crafts"]}) if c["off"]]


def file_misses() -> list[str]:
    """Files what isn't filed yet. A gap that was closed opens again only when that part misses in what came after."""
    import gaps
    found = {"fights": fights()[0], "sales": sales(), "crafts": crafts()}
    known = {r["needed"]: g for g in gaps.tool_gaps().values() for r in g["reports"]}

    def new(needed: str) -> bool:
        g = known.get(needed)
        return not g or bool(g["closed"]) and any(needed == m[1] for m in misses(found, g["closed_at"][:19] + "Z"))
    return [gaps.report_tool(tool, needed, instead)["id"] for tool, needed, instead in misses(found) if new(needed)]


def cmd_show(a) -> int:
    part = a.part
    if part in ("", "builds"):
        rows, why = fights()
        print("DAMAGE, promised against the boss fights of the owner")
        for r in rows if part else []:
            print(f"  {r['id']}  level {r['level']}, {r['boss']}: {r['real']:,} of {r['said']:,.0f} a second, {r['share']:.0%} ({r['build']}{'' if r['sure'] else ', a guess by class, so not counted: outcomes.py plays'}, check {r['receipt']})")
        print("\n".join(f"  {ln}" for ln in damage_lines(rows)) or "  no fight can be held against a promise yet")
        for text, n in why.most_common():
            print(f"  left out, {n}: {text}")
    if part in ("", "prices"):
        rows = sales()
        print("PRICES, ours of the day it sold against the sale")
        for r in rows if part else []:
            print(f"  {r['at']}  {r['kind']}: said {r['said']:.1f}, sold {r['sold']:.1f} div, {r['share']:.0%}{', gone within two hours' if r['least'] else ''}")
        print("\n".join(f"  {ln}" for ln in price_lines(rows)) or "  no sale has a price of its own day yet: python tools/price_error.py --rebuild")
    if part in ("", "crafts"):
        rows = crafts()
        print("CRAFTS, what we said the result sells for against the sale")
        print("\n".join(f"  {ln}" for ln in craft_lines(rows)) or "  none sold yet")
        for c in rows if part else []:
            print("\n".join(f"    {c['craft']}, {x['what']}: said {x['said']:.1f}, got {x['got']:.1f} div{costs(x)}" for x in c["cases"]))
    if part in ("", "rules"):
        done, open_ = tested(), untested()
        print(f"IN-GAME TESTS: {len(done)} results saved; {len(open_)} things the builds still in the running rest on are untested")
        for r in done if part else []:
            print(f"  {r['at'][:10]} {r['build']}: {r['what']}: {r['result']}{' = ' + r['value'] if r['value'] else ''} ({r['source'] or 'source not saved'})")
        for r in open_ if part else []:
            print(f"  UNTESTED, {r['build']} ({r['status']}): {r['about']}")
        if not part:
            print("  each one: python tools/outcomes.py rules")
    return 0


def cmd_plays(a) -> int:
    now, known = datetime.now(timezone.utc), [{"name": "a build we made no plan for"}] if a.build == NONE else asked("select b.name from build b join build_file f on f.save = b.save and f.line = b.line where b.id = ? order by b.at desc", (a.build,))
    if not known:
        raise SystemExit(f"no build with a file has the id {a.build!r}: python tools/builds.py list --status all")
    records.add("build-players", {"id": f"PL-{now:%Y%m%dT%H%M%S}", "at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "character": a.character, "build": "" if a.build == NONE else a.build, "why": a.why})
    print(f"{a.character} plays {known[0]['name']}: " + ("its boss fights are left out" if a.build == NONE else "all its boss fights count for that build"))
    return 0


def cmd_misses(_) -> int:
    new = file_misses()
    print(f"{len(new)} new tool gaps filed" + (": " + ", ".join(new) if new else ": nothing misses that wasn't filed before"))
    return 0


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] in ("builds", "prices", "crafts", "rules"):
        return cmd_show(argparse.Namespace(part=sys.argv[1] if len(sys.argv) > 1 else ""))
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("plays")
    s.add_argument("character")
    s.add_argument("build")
    s.add_argument("--why", required=True, help="where that is known from")
    s.set_defaults(run=cmd_plays)
    sub.add_parser("misses").set_defaults(run=cmd_misses)
    a = p.parse_args()
    return a.run(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
