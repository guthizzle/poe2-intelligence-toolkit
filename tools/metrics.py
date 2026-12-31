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

import contextlib
import os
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


def table(head: list[str], rows: list[tuple]) -> str:
    rows = [[f"{c:,.2f}" if isinstance(c, float) else f"{c:,}" if isinstance(c, int) else str(c if c is not None else "") for c in r] for r in rows]
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(c.replace("|", "/") for c in r) + " |" for r in rows])


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        import metrics_report
        sys.exit(metrics_report.main(__doc__))
