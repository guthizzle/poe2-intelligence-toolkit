"""What the fight simulations read and save (storage). The rules of a fight are rows of the game database (schema/fights.sql), how a build is
played and the fights somebody saved are rows of the records database (fight_plan, fight_run in schema/records.sql). No command of its own:
tools/fights.py is the one to run."""
from __future__ import annotations

import contextlib
import functools
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import conditions
import db
import paths
import records

PLAN = ("cycle", "extra_mana", "ramp", "ramp_from", "ramp_to", "ramp_seconds", "counts")   # what a plan can say


@functools.cache
def _table(name: str) -> tuple[dict, ...]:
    con = db.game()
    cursor = con.execute(f'select * from "{name}"')
    names = [d[0] for d in cursor.description]
    return tuple(dict(zip(names, r)) for r in cursor)


@functools.cache
def settings() -> dict[str, float]:
    """Every setting. POE2_ASSUME="scraps_found=0.5,seed=2" puts other values in their place, for one command and the processes it starts."""
    own = {r["name"]: r["value"] for r in _table("fight_setting")}
    assumed = {k.strip(): float(v) for k, _, v in (x.partition("=") for x in os.environ.get("POE2_ASSUME", "").split(",") if x.strip())}
    if unknown := set(assumed) - set(own):
        raise SystemExit(f"POE2_ASSUME names no such setting: {', '.join(sorted(unknown))}. fights.py rows lists them")
    return {**own, **assumed}


def setting(name: str) -> float:
    return settings()[name]


def close(tags: set[str]) -> tuple[float, str]:
    """(how much of a fight a player of a skill with these tags stands within a few metres of the enemy, why), from the table "close_play"."""
    r = max((r for r in _table("close_play") if r["label"] is None or r["label"] in tags), key=lambda r: r["share"])
    return r["share"], r["why"]


def lands(row: dict) -> float:
    """When in its use this skill of Pob.parts or Pob.costs takes effect, as a share of the use: from then its cooldown runs."""
    return setting(f"lands_{row.get('lands') or 'middle'}")


def said(name: str) -> dict:
    """A setting with its unit and reason."""
    return next(r for r in _table("fight_setting") if r["name"] == name)


def hits_on(pob_id: str, part: str, supports: list[str], kinds: set[str]) -> list[dict]:
    """The rows that say how often this skill hits one target: its own (the part's before the skill's), or else its type's, and its supports'."""
    rows = _table("fight_hit")
    own = [r for r in rows if r["covers"] == "skill" and r["name"] == pob_id and r["part"] in ("", part)]
    own = sorted(own, key=lambda r: not r["part"])[:1] or [r for r in rows if r["covers"] == "type" and r["name"] in kinds][:1]
    return own + [r for r in rows if r["covers"] == "support" and r["name"] in supports]


def unproven_hits(said: dict[str, float]) -> list[str]:
    """said: PoB skill id -> how many hits of one use reach one enemy. Each of more than one without a measured or game text row of fight_hit that allows it."""
    sure = {r["name"]: r for r in _table("fight_hit") if r["covers"] in ("skill", "support") and not r["part"] and r["basis"] in ("measured", "game text")}
    out = []
    for skill, n in said.items():
        row = sure.get(skill)
        if n > 1 and not (row and (row["high"] is None or n <= row["high"])):
            out.append(f"{skill} counts {n:g} hits of one use on one enemy, and " + (f"its row of fight_hit allows {row['high']:g} [{row['source']}]" if row else
                       "no measured or game text row of fight_hit says that they can. Look it up (game text, library, patch notes, forum, footage), land the answer as a row in schema/fights.sql with its source, or count 1"))
    return out


def triggers() -> dict[str, dict]:
    """PoB skill id -> its row of fight_trigger."""
    return {r["pob_id"]: r for r in _table("fight_trigger")}


def echoes(skills: set[str], lines: list[str]) -> list[dict]:
    """The rows of fight_echo this build has: what repeats its Strikes."""
    have = {t.strip().lower() for t in lines}
    return [r for r in _table("fight_echo") if r["pob_id"] in skills or (r["line"] or "\n").lower() in have]


def stages(skills: set[str]) -> list[dict]:
    """The rows of fight_stage this build has: buffs that gain their strength through the fight."""
    return [r for r in _table("fight_stage") if r["pob_id"] in skills]


def release(pob_id: str) -> dict:
    """How long a held skill takes to let go, {} where nobody said and PoB's time from use to use is all there is."""
    return next((r for r in _table("fight_release") if r["pob_id"] == pob_id), {})


def compounds(pob_id: str) -> dict:
    """How a held skill whose Ignites from one use Compound is used, {} for every other skill."""
    return next((r for r in _table("fight_compound") if r["pob_id"] == pob_id), {})


def pays_once() -> str:
    """"<PoB id>=<seconds>" for each skill that pays its cost at the start of a use and then goes on hitting without paying, comma between: how long a use lasts before it costs Rage."""
    return ",".join(f"{r['pob_id']}={r['free_s']:g}" for r in _table("fight_compound"))


def compound_goal(skill: str) -> str:
    """The damage of such a skill as a formula over PoB's numbers (tools/formula.py), "" for every other skill. Judged by PoB's DPS alone, what makes its burn bigger
    looks worth a tenth of what it is: the burn is most of its damage, and PoB counts one Ignite of a hundred."""
    use = next((r for r in _table("fight_compound") if r["name"] == skill), None)
    return use and f"({use['holds_s']:g} - {use['wind_up']:g}/speed) * (hit_dps/max({use['holds_s'] + use['rests_s']:g}, [{skill}].cooldown) + speed*hit/100*dot_dps)" or ""


def bursts() -> list[dict]:
    """Every known spread or explosion of a dying enemy."""
    return _table("pack_burst")


def pack_skill(pob_id: str) -> dict:
    """What PoB doesn't say of how this skill clears, {} for most."""
    return next((r for r in _table("pack_skill") if r["pob_id"] == pob_id), {})


def changes(lines: list[str]) -> list[dict]:
    """The lines of a build that change its Bleeding or Poison: the rows of fight_line with their numbers and `text`. Each line counts once however often it is there."""
    out = []
    for row in _table("fight_line"):
        want = re.compile(re.sub(r"\\\{(\w+)\\\}", r"(?P<\1>[\\d.]+)", re.escape(row["line"])), re.I)
        out += [{**row, "text": t, **{k: float(v) for k, v in m.groupdict().items()}} for t in dict.fromkeys(lines) if (m := want.fullmatch(t.strip()))]
    return out


# ---------------------------------------------------------------- how a build is played
def key(build: str | Path) -> str:
    """How a build file is named in the rows: from the private folder on. One that lies elsewhere goes by its path and its class: another
    agent's /tmp/a.xml is another build."""
    path = Path(build).resolve()
    with contextlib.suppress(ValueError, SystemExit):
        return path.relative_to(paths.data_dir().resolve()).as_posix()
    who = re.search(rb'<Build [^>]*ascendClassName="([^"]+)"', path.read_bytes()) if path.is_file() else None
    return path.as_posix() + (f" ({who[1].decode()})" if who else "")


def looks(build: str | Path) -> list[dict] | None:
    """The looks at this build's enablers in this version of the game (packages.py saves them); None when this copy has no table of states to look with.
    A copy of the file under the same name counts as the build."""
    if conditions.missing():
        return None
    return [r for r in records.rows("package-looks") if (r["build"] == key(build) or Path(r["build"].split(" (")[0]).name == Path(build).name) and r["game_version"] == db.version("uniques")]


def plans(build: str | Path) -> dict[str, dict]:
    """loadout ('*': every one) -> the plan that counts now."""
    me = key(build)
    now: dict[str, dict] = {}
    for r in sorted(records.rows("fight-plans", build=me), key=lambda r: r["at"]):
        now[r["loadout"]] = r
    old = Path(f"{build}.fight.json")   # how plans were kept before they were rows: a file nobody took in yet still counts, and is taken in
    if old.exists() and not now:
        with contextlib.suppress(OSError, ValueError, AttributeError):
            now = {name: {"at": _now(), "build": me, "loadout": name, **{k: p[k] for k in (*PLAN, "why") if p.get(k) not in (None, "")}} for name, p in json.loads(old.read_text(encoding="utf-8")).items()}
            with contextlib.suppress(OSError):
                records.save("fight-plans", *now.values())
    return {k: r for k, r in now.items() if not r.get("dropped")}


def plan_of(build: str | Path, loadout: str | None) -> dict:
    """How this loadout is played on a boss, {} when nobody said."""
    found = plans(build)
    r = found.get(loadout or "", found.get("*", {}))
    return {k: r[k] for k in (*PLAN, "why") if r.get(k) not in (None, "")}


def wanted(counts: str | None) -> dict[str, float | None]:
    """A plan's "counts" by name in small letters: the hits a second it says ("Vivid Stampede@2.5"), or None where PoB's own rate holds."""
    return {part.lower(): hits for part, hits in records.counts_of(counts)}


def save_plan(build: str | Path, loadout: str, plan: dict, why: str) -> dict:
    """Saves how a loadout ('*': every one) is played. An empty plan takes the saved one back."""
    if unknown := set(plan) - set(PLAN):
        raise ValueError(f"a plan has no {', '.join(sorted(unknown))}; it has {', '.join(PLAN)}")
    row = {"at": _now(), "build": key(build), "loadout": loadout or "*", **{k: v for k, v in plan.items() if v not in (None, "")}, "why": why, **({} if plan else {"dropped": _now()})}
    records.save("fight-plans", row)
    return row


def copy_plans(build: str | Path, copy: str | Path) -> None:
    """The copy of a build is played as the build is."""
    if rows := [{**{k: v for k, v in r.items() if k not in ("line", "_line")}, "at": _now(), "build": key(copy)} for r in plans(build).values()]:
        records.save("fight-plans", *rows)


def save_run(row: dict) -> str:
    """Saves the outcome of a simulated fight."""
    ident = f"FR-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"
    records.save("fight-runs", {"id": ident, "at": _now(), **row})
    return ident


_last = datetime.min.replace(tzinfo=timezone.utc)


def _now() -> str:
    """Later each time it is asked, also where the clock of the computer stands still between two calls: the newest plan counts."""
    global _last
    _last = max(datetime.now(timezone.utc), _last + timedelta(microseconds=1))
    return _last.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
