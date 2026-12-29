#!/usr/bin/env python3
"""Where the time of every tool goes, step by step, what fails, and what a change to a tool did.

  python tools/metrics.py                    the costliest steps of all tools, and what fails, over the last 7 days
  python tools/metrics.py tool <name>        one tool: its runs, each step, its errors, its work and the quality it states
  python tools/metrics.py changes [<tool>]   every step whose code changed: before against after
  python tools/metrics.py job [<job id>]     one job: every command, and the time between them
  --days <n>, --rows <n>                     how far back, and how many lines

Nothing has to be switched on. tools/toolkit.py measures every function of the toolkit while a command runs: calls, seconds,
seconds without what it called, errors. A function that is tiny and runs very often stops being measured by itself, so the cost stays
under about 1% (tests/test_metrics.py checks it). A command that is cut off keeps what it had measured until then.
Calls to websites and other programs are steps too.

For what a function's name can't say, in a tool:

    import metrics
    with metrics.step("score trees"):        a part of a function
    metrics.count(trees=5000)                work done; adds up
    metrics.retry("poe2db did not answer")   tried again
    metrics.quality(dps_gain_pct=12.3)       how good the result is, in the tool's own numbers; the last one counts
    ProcessPoolExecutor(n, initializer=metrics.worker)    measures worker processes too

All of it goes into the job's log (tools/runlog.py, schema/log.sql). Needs Python 3.12 or newer for the functions; on 3.11 only commands
and named steps are measured. POE2_LOG=0 turns everything off. Stdlib only.
"""
from __future__ import annotations

import argparse
import contextlib
import os
import statistics
import sys
import threading
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOT_CALLS, HOT_S = 500, 1e-4    # after so many calls, a function faster than this stops being measured
LEAST = 0.001                   # seconds in all, under which a step isn't worth keeping
FIRST_SAVE, SAVE = 3.0, 20.0    # seconds until a running command first saves what it has, and between later saves
OURS = tuple(str(ROOT / d) + os.sep for d in ("tools", "harness", "projects"))
NOT_OURS = {str(ROOT / "tools" / "metrics.py")}
OUTSIDE = {("urllib/request.py", "OpenerDirector.open"), ("subprocess.py", "run")}   # of Python's own library: what waits for others
WAITING = {"pob_headless.Pob._read"}   # a thread that only waits as long as the command lives
QUIET = (SystemExit, KeyboardInterrupt, StopIteration, GeneratorExit, BrokenPipeError)
TOOL_ID = 2                     # sys.monitoring's number for profilers

now = time.perf_counter


class Step:
    __slots__ = ("name", "by", "code", "calls", "s", "own", "slowest", "failed", "error", "open", "partly")

    def __init__(self, name: str, by: str, code=None):
        self.name, self.by, self.code = name, by, code
        self.calls = self.failed = self.open = 0
        self.s = self.own = self.slowest = 0.0
        self.error, self.partly = "", False


STACKS: list[list] = []       # every thread's


class Mine(threading.local):
    """What each thread is in the middle of: [code, began, step, seconds of the steps inside it]."""

    def __init__(self):
        self.stack: list[list] = []
        STACKS.append(self.stack)
        self.leaving = 0      # the error now passing through, so only the innermost step counts it


class Run:
    """The measurements of this process."""

    def __init__(self, run_id: str, job: str, worker: int = 0):
        self.id, self.job, self.worker = run_id, job, worker
        self.began, self.steps, self.numbers, self.cost = now(), {}, {}, 0.0
        self.next_save = self.began + FIRST_SAVE
        self.known: dict = {}     # code -> Step, or None for code that isn't measured
        self.watching = False

    # --- steps
    def step(self, name: str, by: str, code=None) -> Step:
        return self.steps.get(name) or self.steps.setdefault(name, Step(name, by, code))

    def leave(self, stack: list, at: float, ended: bool = True) -> None:
        _, began, s, inside = stack.pop()
        d = at - began
        s.calls += ended
        s.open -= 1
        s.own += d - inside
        if d > s.slowest:
            s.slowest = d
        if s.open <= 0 or not any(e[2] is s for e in stack):   # a function inside itself counts once
            s.s += d
        if stack:
            stack[-1][3] += d
        if at > self.next_save:
            self.save()

    def save(self, last: bool = False) -> None:
        """Write what is measured so far. Never in the way: a log that can't be written costs a tool nothing."""
        import runlog

        began = now()
        self.next_save = began + 3600   # the writing itself is measured by nobody
        steps = []
        for s in list(self.steps.values()):
            going = [] if last else [(began - e[1], began - e[1] - e[3]) for stack in list(STACKS) for e in list(stack) if e[2] is s]
            if not (going or s.failed or s.calls and s.s >= LEAST):
                continue
            steps.append((s.name, s.by, s.calls, round(s.s + (max(g[0] for g in going) if going else 0), 4), round(s.own + sum(g[1] for g in going), 4),
                          round(s.slowest, 4), s.failed, s.error or None, len(going), int(s.partly), fingerprint(s.code) if s.code else None))
        with contextlib.suppress(Exception):
            runlog.measured(self.id, self.job, self.worker, steps, [(*k, v) for k, v in list(self.numbers.items())], time.time() if not self.worker else None)
        self.cost += now() - began
        self.next_save = now() + SAVE

    # --- every function of the toolkit, through sys.monitoring
    def watch(self) -> None:
        mon = getattr(sys, "monitoring", None)
        if mon is None or mon.get_tool(TOOL_ID):
            return
        E, OFF = mon.events, mon.DISABLE
        known, mine, leave = self.known, MINE, self.leave

        def start(code, _):
            try:
                s = known[code]
            except KeyError:
                s = known[code] = self.wanted(code)
            if s is None:
                return OFF
            stack = mine.stack
            while stack and stack[-1][2].partly:
                leave(stack, now(), False)
            mine.leaving = 0
            if s.__class__ is str:      # waits for a website or a program: named after which
                s = self.step(outside(s, sys._getframe(1)), stack[-1][2].name if stack else "")
            elif s.partly:
                return OFF
            elif not s.calls and stack:
                s.by = s.by or stack[-1][2].name
            s.open += 1
            stack.append([code, now(), s, 0.0])

        def end(code, _, __):
            stack = mine.stack
            while stack and stack[-1][2].partly:   # it stopped being measured while it was inside itself, or in another thread
                leave(stack, now(), False)
            if stack and stack[-1][0] is code:
                s = stack[-1][2]
                leave(stack, now())
                mine.leaving = 0
                if s.calls >= HOT_CALLS and (s.own if s.open else s.s) < s.calls * HOT_S and s.code:
                    s.partly = True
                return None
            s = known.get(code)
            return OFF if s is None or getattr(s, "partly", False) else None

        def error(code, _, e):
            stack = mine.stack
            if stack and stack[-1][0] is code:
                if not isinstance(e, QUIET) and mine.leaving != id(e):
                    s = stack[-1][2]
                    s.failed += 1
                    s.error = short(e)
                    mine.leaving = id(e)
                leave(stack, now())

        mon.use_tool_id(TOOL_ID, "poe2-metrics")
        for event, f in ((E.PY_START, start), (E.PY_RETURN, end), (E.PY_UNWIND, error)):
            mon.register_callback(TOOL_ID, event, f)
        mon.set_events(TOOL_ID, E.PY_START | E.PY_RETURN | E.PY_UNWIND)
        self.watching = True

    def wanted(self, code) -> Step | str | None:
        file, name = code.co_filename, code.co_qualname
        if code.co_flags & 0x2A0:       # a generator runs in pieces between its caller's own work
            return None
        if file.startswith(OURS) and file not in NOT_OURS:
            if code.co_name == "<module>":
                return self.step(f"load {Path(file).stem}", "", code)
            full = f"{Path(file).stem}.{name.replace('<locals>.', '')}"
            return None if code.co_name.startswith("<") or full in WAITING else self.step(full, "", code)
        return name if any(name == n and file.replace("\\", "/").endswith("/" + f) for f, n in OUTSIDE) else None

    def stop(self) -> None:
        if self.watching:
            mon = sys.monitoring
            mon.set_events(TOOL_ID, 0)
            mon.free_tool_id(TOOL_ID)
            self.watching = False


MINE = Mine()
_run: Run | None = None


def outside(kind: str, frame) -> str:
    """'web poe.ninja' or 'program git', from what the call was given."""
    with contextlib.suppress(Exception):
        if kind == "run":
            words = frame.f_locals["popenargs"][0]
            words = [words] if isinstance(words, str) else [str(w) for w in words]
            name = Path(words[0].split()[0]).stem
            if name.startswith("python") and len(words) > 1:
                name = Path(next((w for w in words[1:] if not w.startswith("-")), name)).name
            elif name == "git":
                name += " " + next((w for i, w in enumerate(words[1:], 1) if not w.startswith("-") and words[i - 1] not in ("-C", "-c")), "")
            return f"program {name[:60]}"
        from urllib.parse import urlsplit
        url = frame.f_locals["fullurl"]
        return f"web {urlsplit(url if isinstance(url, str) else url.full_url).hostname}"
    return "program" if kind == "run" else "web"


def short(e: BaseException) -> str:
    try:
        return f"{type(e).__name__}: {e}".splitlines()[0][:200]
    except Exception:
        return type(e).__name__


def fingerprint(code) -> str:
    """The same for the same code, whatever moved around it in the file."""
    def parts(c):
        yield c.co_code
        yield repr((c.co_names, c.co_varnames)).encode()
        for k in c.co_consts:
            if hasattr(k, "co_code"):
                yield from parts(k)
            else:
                yield repr(sorted(map(repr, k)) if isinstance(k, frozenset) else k).encode()
    crc = zlib.crc32(sys.version.split()[0].rsplit(".", 1)[0].encode())   # another Python makes other code of the same text
    for p in parts(code):
        crc = zlib.crc32(p, crc)
    return f"{crc:08x}"


# ---------------------------------------------------------------- for tools
def _here() -> str:
    return MINE.stack[-1][2].name if MINE.stack else ""


@contextlib.contextmanager
def step(name: str):
    """A named part of a function. Costs about 2 microseconds, so not for something done a million times."""
    run = _run
    if run is None:
        yield
        return
    stack, by = MINE.stack, _here()
    base = by.split(" > ")[0]
    s = run.step(f"{base} > {name}" if base else name, by)
    s.open += 1
    entry = [None, now(), s, 0.0]
    stack.append(entry)
    try:
        yield
    except BaseException as e:
        if not isinstance(e, QUIET) and MINE.leaving != id(e):
            s.failed += 1
            s.error = short(e)
            MINE.leaving = id(e)
        raise
    finally:
        if _run is run and stack and stack[-1] is entry:
            run.leave(stack, now())


def _say(kind: str, numbers: dict, add: bool) -> None:
    run = _run
    if run is None:
        return
    at = _here()
    for name, v in numbers.items():
        if isinstance(v, (int, float)):
            key = (at, kind, name)
            run.numbers[key] = run.numbers.get(key, 0) + v if add else v


def count(**numbers) -> None:
    """Work done in this step: count(trees=5000). Adds up."""
    _say("work", numbers, True)


def quality(**numbers) -> None:
    """How good the result is, in the tool's own numbers: quality(dps_gain_pct=12.3). The last one said counts."""
    _say("quality", numbers, False)


def retry(why: str) -> None:
    """Something is tried again."""
    _say("retry", {why[:100]: 1}, True)


def begin(run_id: str, job: str, worker: int = 0) -> Run:
    global _run
    _run = Run(run_id, job, worker)
    _run.watch()
    return _run


def finish() -> Run | None:
    """Stop measuring and save."""
    global _run
    run = _run
    if run:
        run.stop()
        run.save(last=True)
        _run = None
        MINE.stack.clear()
    return run


def worker() -> None:
    """In a worker process of a command: measure it as part of that command. Give it to the pool as its initializer."""
    global _run
    import runlog

    run_id, job = os.environ.get("POE2_RUN"), os.environ.get("POE2_RUN_JOB")
    if not (runlog.on() and run_id and job):
        return
    if _run:                       # a forked worker starts with its parent's measurements
        _run.stop()
        _run = None
    STACKS[:] = [MINE.stack]
    MINE.stack.clear()
    begin(run_id, job, os.getpid())
    from multiprocessing import util
    util.Finalize(None, finish, exitpriority=100)


# ---------------------------------------------------------------- the report
def table(head: list[str], rows: list[tuple]) -> str:
    rows = [[f"{c:,.2f}" if isinstance(c, float) else f"{c:,}" if isinstance(c, int) else str(c if c is not None else "") for c in r] for r in rows]
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(c.replace("|", "/") for c in r) + " |" for r in rows])


def _con():
    """Every job's runs, this copy's own unfinished one included."""
    import sqlite3

    import records
    import runlog

    runlog.copy(runlog.job_name(), force=True)
    runlog.copy_rest(runlog.job_name())
    records.connect("runs")
    con = sqlite3.connect(records._place())   # of its own, because the views below would stand in the way of saving
    # Reports leave out this very command, which hasn't ended yet.
    for name in ("run", "run_step", "run_number"):
        con.execute(f'create temp view "{name}" as select * from main."{name}" where {"id" if name == "run" else "run_id"} is not {me()}')
    return con


def me() -> str:
    return "'" + os.environ.get("POE2_RUN", "").replace("'", "") + "'"



def overview(con, since: float, rows: int) -> str:
    n, hours, cut, crashed = con.execute('select count(*), sum(seconds) / 3600, sum(exit is null), sum(crash is not null) from run where at > ? and parent is null and id is not null', (since,)).fetchone()
    if not n:
        return "No measured runs in that time."
    out = [f"{n:,} commands, {hours:.1f} hours, {crashed} crashed, {cut} cut off or still running."]
    tools = con.execute("""select tool, count(*), sum(seconds), sum(cpu + child_cpu), max(seconds), sum(crash is not null), sum(exit is null) from run
                           where at > ? and id is not null group by tool order by 3 desc limit ?""", (since, rows)).fetchall()
    out.append("\n## Tools\n" + table(["Tool", "Runs", "Seconds", "Processor s", "Slowest run", "Crashed", "Cut off"], tools))
    steps = con.execute("""select r.tool, s.name, count(distinct s.run_id), sum(s.calls), sum(s.own_seconds), max(s.slowest) from run_step s join run r on r.id = s.run_id
                           where r.at > ? group by r.tool, s.name order by 5 desc limit ?""", (since, rows)).fetchall()
    out.append("\n## Slowest steps (seconds in the step itself; side by side in threads they add up)\n" + table(["Tool", "Step", "Runs", "Calls", "Seconds", "Slowest call"], steps))
    bad = con.execute("""select r.tool, s.name, sum(s.failed), sum(s.calls), max(s.error) from run_step s join run r on r.id = s.run_id
                         where r.at > ? and s.failed > 0 group by r.tool, s.name order by 3 desc limit ?""", (since, rows)).fetchall()
    if bad:
        out.append("\n## Errors raised, also those a tool handled itself\n" + table(["Tool", "Step", "Errors", "Calls", "One of them"], bad))
    stood = con.execute("""select r.tool, s.name, count(*), max(s.own_seconds) from run_step s join run r on r.id = s.run_id
                           where r.at > ? and r.exit is null and s.running > 0 and not exists (select 1 from run_step t where t.run_id = s.run_id and t.running > 0 and t.called_by = s.name)
                           group by 1, 2 order by 3 desc limit ?""", (since, rows)).fetchall()
    if stood:
        out.append("\n## Where cut-off runs stood\n" + table(["Tool", "Step", "Runs", "Seconds"], stood))
    tried = con.execute("""select r.tool, n.step, n.name, sum(n.value) from run_number n join run r on r.id = n.run_id where r.at > ? and n.kind = 'retry'
                           group by 1, 2, 3 order by 4 desc limit ?""", (since, rows)).fetchall()
    if tried:
        out.append("\n## Tried again\n" + table(["Tool", "Step", "Why", "Times"], tried))
    return "\n".join(out)


def one_tool(con, tool: str, since: float, rows: int) -> str:
    runs = con.execute("select seconds, exit, crash, args, at from run where tool = ? and at > ? and id is not null order by at desc", (tool, since)).fetchall()
    if not runs:
        have = ", ".join(t for t, in con.execute("select distinct tool from run where id is not null and at > ? order by 1", (since,)))
        return f"No measured run of {tool} in that time. Measured: {have or 'none'}"
    took = sorted(r[0] for r in runs)
    out = [f"{tool}: {len(runs)} runs, {statistics.median(took):.1f} s in the middle, {took[-1]:.1f} s the slowest, "
           f"{sum(r[2] is not None for r in runs)} crashed, {sum(r[1] is None for r in runs)} cut off or still running."]
    steps = con.execute("""select s.name, s.called_by, count(distinct s.run_id), sum(s.calls), sum(s.seconds), sum(s.own_seconds), max(s.slowest), sum(s.failed), max(s.partly)
                           from run_step s join run r on r.id = s.run_id where r.tool = ? and r.at > ? group by s.name order by 6 desc limit ?""", (tool, since, rows)).fetchall()
    out.append("\n" + table(["Step", "Called from", "Runs", "Calls", "Seconds", "Of it itself", "Slowest call", "Errors", "Partly"], [(*r[:8], "yes" if r[8] else "") for r in steps]))
    said = con.execute("""select n.kind, n.step, n.name, count(distinct n.run_id), avg(n.value), min(n.value), max(n.value) from run_number n join run r on r.id = n.run_id
                          where r.tool = ? and r.at > ? group by 1, 2, 3 order by 1, 2 limit ?""", (tool, since, rows)).fetchall()
    if said:
        out.append("\n" + table(["Kind", "Step", "What", "Runs", "Average", "Least", "Most"], said))
    wrong = {r[2] for r in runs if r[2]} | {e for e, in con.execute("select distinct s.error from run_step s join run r on r.id = s.run_id where r.tool = ? and r.at > ? and s.error is not null limit 5", (tool, since))}
    if wrong:
        out.append("\nErrors:\n" + "\n".join(f"- {w}" for w in sorted(wrong)[:rows]))
    return "\n".join(out)


def changes(con, tool: str | None, since: float, rows: int) -> str:
    """Per tool and step whose code changed: the runs with the code before the newest against those with the newest."""
    found = con.execute(f"""select r.tool, s.name, s.code, r.at, s.seconds, s.own_seconds, s.calls, s.failed from run_step s join run r on r.id = s.run_id
                            where s.worker = 0 and s.code is not null and r.exit = 0 and r.at > ? {'and r.tool = ?' if tool else ''} order by r.at""", (since, tool) if tool else (since,)).fetchall()
    by: dict[tuple, dict[str, list]] = {}
    for t, name, code, at, s, own, calls, failed in found:
        by.setdefault((t, name), {}).setdefault(code, []).append((at, s, own, calls, failed))
    out = []
    for (t, name), codes in by.items():
        if len(codes) < 2:
            continue
        old, new = sorted(codes.values(), key=lambda v: v[-1][0])[-2:]
        a, b = (statistics.median(x[1] for x in v) for v in (old, new))
        out.append((abs(b - a), (t, name, time.strftime("%d %b %H:%M", time.gmtime(new[0][0])), len(old), len(new), round(a, 3), round(b, 3),
                                 f"{(b - a) / a:+.0%}" if a > 0.001 else "", sum(x[3] for x in old) / len(old), sum(x[3] for x in new) / len(new),
                                 sum(x[4] for x in old), sum(x[4] for x in new))))
    if not out:
        return "No step with runs both before and after a change to its code in that time."
    out.sort(key=lambda x: -x[0])
    shown = [(*r[:5], f"{r[5]:.3f}", f"{r[6]:.3f}", *r[7:]) for _, r in out[:rows]]
    return ("Seconds per run in the middle, with what the step calls. Few runs, or runs that asked for something else, prove little: compare the same command.\n\n"
            + table(["Tool", "Step", "New since (UTC)", "Runs before", "after", "Seconds before", "after", "Change", "Calls before", "after", "Errors before", "after"], shown))


def one_job(con, job: str, rows: int) -> str:
    runs = con.execute("select at, seconds, tool, args, exit, crash from run where job_id = ? and parent is null order by at", (job,)).fetchall()
    if not runs:
        return f"No saved commands of job {job}."
    end, gaps = runs[0][0], []
    for at, s, tool, *_ in runs:
        if at > end:
            gaps.append((at - end, tool))
        end = max(end, at + (s or 0))
    between, whole = sum(g for g, _ in gaps), end - runs[0][0]
    bands = [("under 1 min", 0, 60), ("1 to 5 min", 60, 300), ("5 to 15 min", 300, 900), ("over 15 min, probably waiting for someone", 900, 9e9)]
    out = [f"{job}: {whole / 60:.0f} min from first to last command, {(whole - between) / 60:.0f} in commands, {between / 60:.0f} between them.", "\nBetween commands (thinking, writing, other programs; the log can't tell them apart):"]
    out += [f"- {n}: {len(g)} times, {sum(g) / 60:.0f} min" for n, a, b in bands if (g := [x for x, _ in gaps if a <= x < b])]
    top = sorted(runs, key=lambda r: -(r[1] or 0))[:rows]
    out.append("\n" + table(["Began (UTC)", "Seconds", "Tool", "Asked", "Exit"], [(time.strftime("%H:%M:%S", time.gmtime(r[0])), float(r[1] or 0), r[2], (r[3] or "")[:80], "cut off" if r[4] is None else r[4]) for r in top]))
    return "\n".join(out)


def main() -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--days", type=float, default=argparse.SUPPRESS, help="how far back (default 7; changes 30)")
    common.add_argument("--rows", type=int, default=argparse.SUPPRESS, help="lines per table (default 15)")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, parents=[common])
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("tool", parents=[common], help="one tool, step by step").add_argument("name")
    sub.add_parser("changes", parents=[common], help="steps whose code changed: before against after").add_argument("name", nargs="?")
    sub.add_parser("job", parents=[common], help="one job, and the time between its commands").add_argument("id", nargs="?")
    a = p.parse_args()
    rows = getattr(a, "rows", 15)
    since = time.time() - getattr(a, "days", 30 if a.cmd == "changes" else 7) * 86400
    name = getattr(a, "name", None)
    name = name and Path(name).stem + ".py"
    con = _con()
    if a.cmd == "tool":
        print(one_tool(con, name, since, rows))
    elif a.cmd == "changes":
        print(changes(con, name, since, rows))
    elif a.cmd == "job":
        import runlog
        print(one_job(con, a.id or runlog.job_name(), rows))
    else:
        print(overview(con, since, rows))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
