#!/usr/bin/env python3
"""Judge a build by its average over a fight, not by PoB's number for the moment when everything is up.

  python tools/fight_average.py <build.xml> --loadout "<name>" --average <rule.py>          what the rule makes of this build
  python tools/quick_build.py search <build.xml> -o <new.xml> --average <rule.py>           search by that average
  (the same option: gear_search.py, tree_weights.py optimise, try_out.py)

For damage that builds up or has gaps: areas laid one by one, curses, stages, stacks, a round of several presses. PoB shows the
peak, so a search that ranks by it sells duration, mana and cast speed for damage and the build ends up weaker in the fight.

`--average sim` is what a build job uses by itself, `--average peak` switches it off: it plays hits, bleeds, poisons, triggers and delays out from PoB and the database, with nothing to write (tools/fights.py).
A rule is for what it can't play. It is a short Python file that says which share of the peak the build does on average:

  NUMBERS = ("mana_unreserved", "mana_regen", "Despair.duration")    # what the share depends on: PoB's numbers for the loadout,
                                                                     # or "<skill>.<number>" with a number of `costs()`:
                                                                     # duration, cooldown, use_time, speed, mana, limit, areas
  HITS_ONE_ENEMY = {}                   # how many hits of ONE use the rule lets reach ONE enemy, where that is more than one:
                                        # {"SparkPlayer": 2}, by PoB's skill id. {} says none does. Projectiles of one use, overlapping
                                        # areas and repeated pulses all count. Refused without a row of fight_hit that proves it
  def constants(pob): return {...}      # optional: worked out once at the start, such as the damage at each number of stages
  def share(n, k): return 0.8           # n: those numbers by name; k: the constants. 1 is PoB's number all the time

`play` below plays a round press by press and is fast enough to be asked at every try. tools/tests/sigil_rule.py is a whole
rule: Sigil of Power stages, six curse areas and four curses. Answers are remembered, so a share is worked out only when one
of its NUMBERS changes. While a rule is on, every tool's DPS is the average, and `peak_dps` keeps PoB's number.
A rule is a model somebody wrote: say so beside the number, and check it against a recording when it matters.
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

import fight_rows
from fight_play import play_round as play  # noqa: F401 (the name rule files know)

RULE, CONSTANTS = "POE2_AVERAGE", "POE2_AVERAGE_CONSTANTS"   # how a rule reaches the tools that a search starts
SIMULATED = "sim"   # --average sim: the simulation of tools/fights.py instead of a rule file
STEP = 1.05       # how much more of a number the command tries, to show what the average hangs on


class BadRule(Exception):
    pass


class Rule:
    """A rule file and its constants."""
    fighters: list = []   # only the simulation needs skills taken apart (fights.Score)

    def __init__(self, path: Path, constants: dict | None = None):
        spec = importlib.util.spec_from_file_location("fight_average_rule", path)
        if not spec or not Path(path).is_file():
            raise BadRule(f"no rule file {path}")
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
            self.numbers, self.share = tuple(module.NUMBERS), module.share
            hits = getattr(module, "HITS_ONE_ENEMY", None)
            unproven = [] if hits is None else fight_rows.unproven_hits(hits)
        except Exception as e:  # whatever somebody's rule does wrong
            raise BadRule(f"{Path(path).name}: {type(e).__name__}: {e}") from None
        if hits is None:
            raise BadRule(f"{Path(path).name} doesn't say whether several hits of one use reach one enemy: add HITS_ONE_ENEMY = {{}} when none do, or name each skill")
        if unproven:
            raise BadRule(f"{Path(path).name}: " + "; ".join(unproven))
        self.path, self.work_out, self.constants = Path(path), getattr(module, "constants", None), constants or {}
        self.skills = sorted({n.rpartition(".")[0] for n in self.numbers} - {""})
        self.known: dict[tuple, float] = {}

    def of(self, m: dict) -> float:
        """The share of the peak for these numbers from PoB."""
        n = {}
        for name in self.numbers:
            skill, _, key = name.rpartition(".")
            row = (m.get("skills") or {}).get(skill) if skill else m
            if (row is None or key not in row) and self.known:
                return 0.0     # the build has it, but this try lost the skill: worth nothing
            if row is None or key not in row:
                raise BadRule(f"{self.path.name} asks for {name}, which this build doesn't have")
            n[name] = float(f"{row[key]:.4g}")
        at = tuple(n.values())
        if at not in self.known:
            try:
                self.known[at] = float(self.share(n, self.constants))
            except Exception as e:
                if not self.known:
                    raise BadRule(f"{self.path.name}: {type(e).__name__}: {e}") from None
                self.known[at] = 0.0   # it works for this build, but not for a try such as one with no mana left: worth nothing
        return self.known[at]

    def put_on(self, m: dict) -> dict:
        """PoB's numbers with the average as their DPS."""
        return {**m, "peak_dps": m["dps"], "dps": m["dps"] * self.of(m)}


def current() -> Rule | None:
    """The rule this process works under."""
    if not os.environ.get(RULE):
        return None
    file = os.environ.get(CONSTANTS)
    known = json.loads(Path(file).read_text(encoding="utf-8")) if file else None
    if os.environ[RULE] == SIMULATED:
        from fights import Score  # here because it reads this module's users
        return Score(known)
    return Rule(Path(os.environ[RULE]), known)


@contextlib.contextmanager
def under(rule: str | Path | None, build: Path, loadout: str | None):
    """Work under this rule: every PoB opened inside, also by a tool started from here, gives averages."""
    if not rule:
        yield None
        return
    from pob_headless import Pob  # here because it reads this module

    simulated = str(rule) == SIMULATED
    if simulated:
        from fights import Score as made
    r, before = made() if simulated else Rule(Path(rule).resolve()), {k: os.environ.pop(k, None) for k in (RULE, CONSTANTS)}
    try:
        with tempfile.TemporaryDirectory() as folder:
            if simulated:
                with Pob() as pob:
                    r = made(json.loads(json.dumps(made.work_out(pob, build, loadout))))
            elif r.work_out:
                with Pob() as pob:
                    pob.load(build)
                    if loadout:
                        pob.loadout(loadout)
                    r.constants = json.loads(json.dumps(r.work_out(pob)))
            file = Path(folder) / "constants.json"
            file.write_text(json.dumps(r.constants), encoding="utf-8")
            os.environ[RULE], os.environ[CONSTANTS] = SIMULATED if simulated else str(r.path), str(file)
            yield r
    finally:
        for k, v in before.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def usual() -> Path | None:
    """What a search is judged by when nobody says: the played-out fight while a build job is open, so that the first draft is already ranked by it. PoB's peak found
    builds that were good at the wrong thing (12 of 12 practice builds failed their first review)."""
    import jobs

    return Path(SIMULATED) if not os.environ.get(RULE) and (jobs.current() or {}).get("kind") == "build" else None


def option(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("--average", type=lambda w: None if w == "peak" else Path(w), default=usual(), metavar="sim|RULE.py|peak", help="in a build job sim is the default; peak is PoB's own number. Judge by the average over the fight, for damage that builds up or has gaps: sim plays it out (tools/fights.py), a rule file is your own (tools/fight_average.py)")


def again(main, a: argparse.Namespace) -> int:
    """A tool's own command once more, under the rule it was given."""
    words, rest = sys.argv[1:], []
    while words:
        w = words.pop(0)
        if w == "--average":
            words.pop(0)
        elif not w.startswith("--average="):
            rest.append(w)
    try:
        with under(a.average, a.build, getattr(a, "loadout", None)):
            sys.argv[1:] = rest
            print(f"DPS below is the average over the fight by {a.average.name}, not PoB's peak.")
            return main()
    except BadRule as e:
        print(f"{e}\nA rule file of your own plays what sim can't (tools/fight_average.py); --average peak is PoB's best case and no number to choose by", file=sys.stderr)
        return 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--average", required=True, type=Path, metavar="sim|RULE.py")
    a = ap.parse_args()
    from pob_headless import Pob, PobError
    try:
        with under(a.average, a.build, a.loadout) as rule, Pob() as pob:
            m = pob.load(a.build)["base"]
            if a.loadout:
                m = pob.loadout(a.loadout)["base"]
            if str(a.average) == SIMULATED:
                print(f"{m['dps']:,.0f} DPS on average by simulation, {m['sim_low']:,.0f} to {m['sim_high']:,.0f}, PoB shows {m['peak_dps']:,.0f}. python tools/fights.py play says what it rests on")
                return 0
            share = rule.of(m)
            print(f"{m['dps']:,.0f} DPS on average, {share:.1%} of PoB's {m['peak_dps']:,.0f}, by {a.average.name}")
            print("With 5% more of one number:")
            for name in rule.numbers:
                skill, _, key = name.rpartition(".")
                more = {**m, "skills": {k: dict(v) for k, v in (m.get("skills") or {}).items()}}
                row = more["skills"][skill] if skill else more
                row[key] *= STEP
                print(f"- {name} {row[key] / STEP:,.4g}: average {rule.of(more) / share - 1:+.1%}")
    except (BadRule, PobError, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
