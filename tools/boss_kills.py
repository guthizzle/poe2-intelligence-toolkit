#!/usr/bin/env python3
"""The owner's real damage on bosses, read off the screen while they play, beside what Path of Building says.

  python tools/boss_kills.py show [--days 30]         the fights: boss, seconds, damage a second while hitting and over the whole fight
  python tools/boss_kills.py compare <fight> <build.xml> [--loadout "<name>"] [--skill "<main skill>"] [--as-played]
                                                      PoB's damage on that boss. Only with --as-played, when the file is the character as it
                                                      was then, does it count for `gap`: a planned stage has other gear
  python tools/boss_kills.py copy <character>         every trusted fight within two hours of when the character's saved copy was read, against PoB for that copy:
                                                      `characters.py save` runs it
  python tools/boss_kills.py gap [--skill "<skill>"]  how far the game is from PoB by skill and patch, and whether enough fights agree to use it

The game prints the damage dealt so far above a boss's life bar. tools/boss_reader.py reads that number and the bar four times a second in a fight
(Windows, by itself) and saves one row a fight, no pictures. Only the picture on the screen is looked at, never the
game's memory (decision 0011). Energy shield isn't in the game's number, so time with it up isn't counted. What map modifiers did to resistances isn't on the
bar: `compare` says so. What a planned build promised, beside
these fights: tools/outcomes.py. Tables boss_fight and boss_prediction. Stdlib only.
"""
from __future__ import annotations

import argparse
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import records
from monsters import FITS, SECONDS, known, trusted, whole

ENOUGH, SPREAD = 5, 0.25              # fights before a gap is used, and how far the middle half may lie from the middle
CLOSE = timedelta(hours=2)            # how far from a fight the copy of a character may be read to count as what it was then
MOST = 6                              # fights a new copy is held against: the last ones


# ---------------------------------------------------------------- beside Path of Building
def predicted(build: Path, loadout: str | None, skill: str | None, boss: dict, level: int) -> tuple[float, str]:
    """PoB's damage on that boss, and the skill it is for: Full DPS where the build marks it, or the skill named."""
    from pob_headless import Pob
    with Pob() as pob:
        info = pob.load(build)
        if loadout:
            if loadout not in pob.loadouts():
                sys.exit(f"{build.name} has no loadout '{loadout}'; it has {', '.join(pob.loadouts()) or 'none'}")
            info = pob.loadout(loadout)
        if skill:
            pob.show(skill)
        inputs = {"enemyLevel": level, **{f"enemy{e.capitalize()}Resist": v for e, v in boss["resist"].items()}}
        return pob.with_settings(inputs)["dps"], skill or info["context"]["main_skill"]


def gaps(rows: list[dict], skill: str = "") -> list[dict]:
    """The game's damage as a share of PoB's, by skill and patch. `use` is the factor for a prediction, None until enough fights agree."""
    newest = {(r["fight"], r["skill"]): r for r in rows}          # compared again: the last one counts
    out: dict[tuple, list[float]] = {}
    for r in newest.values():
        if skill.lower() in r["skill"].lower() and float(r["pob_dps"]) > 0:
            out.setdefault((r["skill"], r["game_version"]), []).append(float(r["real_dps"]) / float(r["pob_dps"]))
    found = []
    for (name, version), shares in sorted(out.items()):
        mid = statistics.median(shares)
        low, _, high = statistics.quantiles(shares, n=4, method="inclusive") if len(shares) > 1 else (mid, mid, mid)
        agree = len(shares) >= ENOUGH and high - mid <= SPREAD * mid and mid - low <= SPREAD * mid
        found.append({"skill": name, "game_version": version, "fights": len(shares), "share": mid, "low": min(shares), "high": max(shares), "use": mid if agree else None})
    return found


def compared(fight: dict, build: Path, loadout: str, skill: str, dps: float) -> None:
    now = datetime.now(timezone.utc)
    records.add("boss-predictions", {"id": f"BP-{now:%Y%m%dT%H%M%S%f}", "at": f"{now:%Y-%m-%dT%H:%M:%SZ}", "fight": fight["id"], "build": build.stem, "loadout": loadout, "skill": skill,
                                     "real_dps": fight["dps_hitting"], "pob_dps": round(dps), "game_version": fight["game_version"]})


def as_played(name: str, build: Path, read_at: datetime) -> list[str]:
    """Holds every trusted fight of a character within CLOSE of the moment its copy was read against PoB's damage for that copy, and says what came out."""
    done = {r["fight"] for r in records.monthly("boss-predictions")}
    due = [f for f in records.monthly("boss-fights") if f["character"].lower() == name.lower() and f["id"] not in done and int(f["hitting"] or 0) >= SECONDS
           and abs(datetime.fromisoformat(f["at"]) - read_at) <= CLOSE and trusted(f)]
    out = []
    for f in due[-MOST:]:
        dps, skill = predicted(build, None, None, known(f["boss"], int(f["area_level"]), float(f["boss_life"])), int(f["area_level"]))
        if dps > 0:
            compared(f, build, "", skill, dps)
            out.append(f"{f['boss']}: {int(f['dps_hitting']):,} a second in the game, {dps:,.0f} in PoB with {skill}: {int(f['dps_hitting']) / dps:.0%}")
    return out


# ---------------------------------------------------------------- commands
def cmd_show(a) -> None:
    since = f"{datetime.now(timezone.utc) - timedelta(days=a.days):%Y-%m-%dT%H:%M:%SZ}"
    rows = [r for r in records.monthly("boss-fights") if r["at"] >= since]
    print(f"{len(rows)} boss fights read off the screen in {a.days} days.")
    for r in rows[-a.last:]:
        print(f"{r['id']}  {r['boss'] or 'name not read'}, {r['area'] or 'area unknown'} level {r['area_level'] or '?'}, {r['character'] or 'character unknown'}: "
              f"{int(r['dps_hitting']):,} a second while hitting ({r['hitting']} s), {int(r['dps']):,} over {int(r['seconds']) - int(r['shielded'])} s, best 5 s {int(r['dps_best']):,}"
              + (f"; boss life about {int(r['boss_life']):,}" if r["boss_life"] else "")
              + (f"; {float(r['life_left']):.0%} of it left at the last look" if float(r["life_left"]) > 0.02 else "")
              + ("; UNSURE: under 3 s" if int(r["seconds"]) < 3 else ""))


def cmd_compare(a) -> int:
    fight = next((r for r in records.monthly("boss-fights") if r["id"] == a.fight), None)
    if not fight:
        sys.exit(f"No fight {a.fight}: see python tools/boss_kills.py show")
    if not fight["area_level"]:
        sys.exit("The log didn't give this fight's area level, so PoB can't be set to its boss.")
    level, real = int(fight["area_level"]), int(fight["dps_hitting"])
    boss = known(fight["boss"], level, float(fight["boss_life"] or 0))
    if not boss:
        sys.exit(f"No monster is called anything like {fight['boss']!r}, so its resistances aren't known.")
    dps, skill = predicted(a.build, a.loadout, a.skill, boss, level)
    if dps <= 0:
        sys.exit("PoB gives this loadout no damage: name the skill with --skill.")
    if a.as_played and whole(boss):
        compared(fight, a.build, a.loadout or "", skill, dps)
    print(f"{boss['name']} at level {level}, resistances {'/'.join(str(v) for v in boss['resist'].values())} (fire/cold/lightning/chaos).")
    if boss["times"]:
        print(f"Its measured life is {boss['times']:.2f} times the {boss['life']:,} of the game's tables"
              + ("." if boss["times"] <= 1 + FITS else ": a Powerful boss or modifiers for more life."))
    if not whole(boss):
        print("UNSURE: that life fits neither once nor twice the tables', so part of the damage may have gone unread. Not counted.")
    elif not a.as_played:
        print("Not counted for `gap`: a planned stage unless you say --as-played.")
    print(f"{skill}: {real:,} a second in the game while hitting, {dps:,.0f} in PoB: {real / dps:.0%}.")
    print("Not known: what the map's modifiers did to its resistances, and whether the build file is the character as it was then.")
    return 0


def cmd_copy(a) -> None:
    import characters
    for said in as_played(a.character, characters.saved(a.character), characters.when(characters.note(a.character)["updated"])):
        print(f"beside the boss fights around then: {said}")


def cmd_gap(a) -> None:
    found = gaps(records.monthly("boss-predictions"), a.skill)
    if not found:
        print("No fight has been compared with PoB yet" + (f" for {a.skill}." if a.skill else "."))
    for g in found:
        print(f"{g['skill']} [{g['game_version']}]: the game gives {g['share']:.0%} of PoB's damage, {g['fights']} fights, {g['low']:.0%} to {g['high']:.0%}. "
              + (f"Multiply PoB's number by {g['use']:.2f}." if g["use"] else f"Don't correct with it yet: needs {ENOUGH} fights that agree within {SPREAD:.0%}."))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show")
    s.add_argument("--days", type=int, default=30)
    s.add_argument("--last", type=int, default=20)
    s.set_defaults(run=cmd_show)
    c = sub.add_parser("compare")
    c.add_argument("fight")
    c.add_argument("build", type=Path)
    c.add_argument("--loadout")
    c.add_argument("--skill")
    c.add_argument("--as-played", action="store_true", help="the build file is the character as it was in this fight")
    c.set_defaults(run=cmd_compare)
    k = sub.add_parser("copy")
    k.add_argument("character")
    k.set_defaults(run=cmd_copy)
    g = sub.add_parser("gap")
    g.add_argument("--skill", default="")
    g.set_defaults(run=cmd_gap)
    a = p.parse_args()
    return a.run(a) or 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
