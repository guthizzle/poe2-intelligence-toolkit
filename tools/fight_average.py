#!/usr/bin/env python3
"""Judge a build by its average over a fight, not by PoB's number for the moment when everything is up.

  python tools/fight_average.py <build.xml> --loadout "<name>" --average <rule.py>          what the rule makes of this build
  python tools/quick_build.py search <build.xml> -o <new.xml> --average <rule.py>           search by that average
  (the same option: gear_search.py, tree_weights.py optimise, try_out.py)

For damage that builds up or has gaps: areas laid one by one, curses, stages, stacks, a round of several presses. PoB shows the
peak, so a search that ranks by it sells duration, mana and cast speed for damage and the build ends up weaker in the fight.

A rule is a short Python file that says which share of the peak the build does on average:

  NUMBERS = ("mana_unreserved", "mana_regen", "Despair.duration")    # what the share depends on: PoB's numbers for the loadout,
                                                                     # or "<skill>.<number>" with a number of `costs()`:
                                                                     # duration, cooldown, use_time, speed, mana, limit, areas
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

RULE, CONSTANTS = "POE2_AVERAGE", "POE2_AVERAGE_CONSTANTS"   # how a rule reaches the tools that a search starts
STEP = 1.05       # how much more of a number the command tries, to show what the average hangs on


class BadRule(Exception):
    pass


class Rule:
    """A rule file and its constants."""

    def __init__(self, path: Path, constants: dict | None = None):
        spec = importlib.util.spec_from_file_location("fight_average_rule", path)
        if not spec or not Path(path).is_file():
            raise BadRule(f"no rule file {path}")
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
            self.numbers, self.share = tuple(module.NUMBERS), module.share
        except Exception as e:  # whatever somebody's rule does wrong
            raise BadRule(f"{Path(path).name}: {type(e).__name__}: {e}") from None
        self.path, self.work_out, self.constants = Path(path), getattr(module, "constants", None), constants or {}
        self.skills = sorted({n.rpartition(".")[0] for n in self.numbers} - {""})
        self.known: dict[tuple, float] = {}

    def of(self, m: dict) -> float:
        """The share of the peak for these numbers from PoB."""
        n = {}
        for name in self.numbers:
            skill, _, key = name.rpartition(".")
            row = (m.get("skills") or {}).get(skill) if skill else m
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
    return Rule(Path(os.environ[RULE]), json.loads(Path(file).read_text(encoding="utf-8")) if file else None)


@contextlib.contextmanager
def under(rule: str | Path | None, build: Path, loadout: str | None):
    """Work under this rule: every PoB opened inside, also by a tool started from here, gives averages."""
    if not rule:
        yield None
        return
    from pob_headless import Pob  # here because it reads this module

    r, before = Rule(Path(rule).resolve()), {k: os.environ.pop(k, None) for k in (RULE, CONSTANTS)}
    try:
        with tempfile.TemporaryDirectory() as folder:
            if r.work_out:
                with Pob() as pob:
                    pob.load(build)
                    if loadout:
                        pob.loadout(loadout)
                    r.constants = json.loads(json.dumps(r.work_out(pob)))
            file = Path(folder) / "constants.json"
            file.write_text(json.dumps(r.constants), encoding="utf-8")
            os.environ[RULE], os.environ[CONSTANTS] = str(r.path), str(file)
            yield r
    finally:
        for k, v in before.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v


def option(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("--average", type=Path, metavar="RULE.py", help="judge by the average over the fight, for damage that builds up or has gaps (tools/fight_average.py)")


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
        print(e, file=sys.stderr)
        return 1


def play(presses: dict[str, dict], damage, mana: float, gain: float, fill=None, seconds: float = 60, idle: float = 0.25) -> float:
    """The average of `damage` over a round played for `seconds` from the first press.

    presses: what you press, the most urgent first: {"use": seconds it takes, "mana": 0, "lasts": how long it stays, "most": how
    many can be up (1), "cooldown": 0, "delay": seconds until it works (0), "early": renewed this long before it ends (0),
    "overlap": the old one stays until it ends when it is renewed}.
    Each is pressed when fewer than `most` are up, and waits when the mana is short.
    fill(up, spent): what to press when nothing needs renewing, or None to wait; without it you wait.
    damage(up, spent): the share of the peak. up: how many of each are up and working. spent: the mana spent since the oldest
    of each that is still up was pressed. gain: mana a second.
    One way to play is one guess, and a small change can upset its rhythm: let a rule take the best of a few (other `early`,
    `fill` or order), so that more of something good never looks worse."""
    laid: dict[str, list[tuple[float, float, float]]] = {p: [] for p in presses}   # (works from, ends, mana spent before it)
    ready = dict.fromkeys(presses, 0.0)
    now, pool, total, paid = 0.0, mana, 0.0, 0.0

    def seen() -> tuple[dict[str, int], dict[str, float]]:
        up = {p: sum(a <= now < b for a, b, _ in rows) for p, rows in laid.items()}
        return up, {p: max((paid - s for a, b, s in rows if a <= now < b), default=0.0) for p, rows in laid.items()}

    def on(until: float) -> None:
        """Time goes by: the damage changes only where something starts or ends."""
        nonlocal now, pool, total
        for x in sorted({x for rows in laid.values() for r in rows for x in r[:2] if now < x < until} | {until}):
            if now < seconds:
                total += (min(x, seconds) - now) * damage(*seen())
            pool, now = min(mana, pool + gain * (x - now)), x

    while now < seconds:
        pick = next((p for p, x in presses.items() if ready[p] <= now
                     and sum(b - x.get("early", 0) > now + x["use"] for _, b, _ in laid[p]) < x.get("most", 1)), None)
        pick = pick or (fill(*seen()) if fill else None)
        if not pick or ready[pick] > now:
            on(now + idle)
            continue
        x = presses[pick]
        price = x.get("mana", 0)
        if price > mana or price > pool and gain <= 0:
            on(seconds)   # it can never be pressed again
            break
        if price > pool:
            on(now + (price - pool) / gain)
        on(now + x["use"])
        pool, paid = pool - price, paid + price
        ready[pick] = now + x.get("cooldown", 0)
        live, most = sorted((r for r in laid[pick] if r[1] > now), key=lambda r: r[1]), max(1, int(x.get("most", 1)))
        # The only one of its kind goes on working while it is renewed, without a new delay.
        delay = 0 if most == 1 and not x.get("overlap") and live and live[-1][0] <= now else x.get("delay", 0)
        laid[pick] = [*(live if x.get("overlap") else live[max(0, len(live) - most + 1):]), (now + delay, now + x.get("lasts", 0), paid)]
    return total / seconds


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--average", required=True, type=Path, metavar="RULE.py")
    a = ap.parse_args()
    from pob_headless import Pob, PobError
    try:
        with under(a.average, a.build, a.loadout) as rule, Pob() as pob:
            m = pob.load(a.build)["base"]
            if a.loadout:
                m = pob.loadout(a.loadout)["base"]
            share = rule.of(m)
            print(f"{m['dps']:,.0f} DPS on average, {share:.1%} of PoB's {m['peak_dps']:,.0f}, by {a.average.name}")
            print("With 5% more of one number:")
            for name in rule.numbers:
                skill, _, key = name.rpartition(".")
                more = {**m, "skills": {k: dict(v) for k, v in m["skills"].items()}}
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
