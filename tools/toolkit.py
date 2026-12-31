"""What every command in tools/ shares: it checks whether this copy is behind main and says so (decision 0025).

A script's last lines are

    if __name__ == "__main__":
        import toolkit
        with toolkit.command():
            sys.exit(main())

so nobody has to remember the check. It fetches main when the last fetch is over 10 minutes old, changes no file of yours
and never merges. The notice goes to stderr, so a command's own output stays as it was.
It also adds the run, with what each of its steps took, to the job's private log (tools/runlog.py, tools/metrics.py).
A command that isn't in tools/ or answers a program can use `toolkit.logged()`: the same without the version check.
Offline it says the version was not checked. POE2_VERSION_CHECK=0 turns it off (GitHub's runs and the tests do that).
Stdlib only.
"""
from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    import fcntl
except ImportError:   # Windows: long searches there don't wait for each other
    fcntl = None

ROOT = Path(__file__).resolve().parent.parent
MAIN = "origin/main"
FETCH_AFTER = 600     # seconds a fetch counts as fresh
FETCH_TIMEOUT = 5     # seconds a command may wait for one
FORCED_TIMEOUT = 30   # the same where the answer rests on it: task.py start and finish
SHOWN = 6             # names listed before "and N more"
# A change to these can make an answer or a finished result wrong; library pages and data are only counted.
TOOLS = ("tools/", "harness/", "vendor/")
RULES = ("CLAUDE.md", "governance/", ".claude/")
QUIET = ("tools/tests/", "harness/tests/")
# Printed after a line that says what is missing (owner, 2026-12-25), so that a gap in the data isn't taken for the answer.
DECIDE = "If nothing else here answers it, make your own decision and say that it is yours."


turns: list = []        # the open lock file, once this process has its turn


def turn(what: str) -> float:
    """Wait until no other long search runs on this machine; hold the turn until this process ends. Seconds waited.

    A long search uses every core, so two at once each find half as much. What a search starts itself doesn't wait."""
    if fcntl is None or turns or os.environ.get("POE2_TURN"):
        return 0.0
    began = time.time()
    try:
        lock = open(Path(tempfile.gettempdir()) / "poe2-search.lock", "a+", encoding="utf-8")
    except OSError:   # another user's file: better to search at once than not at all
        return 0.0
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.seek(0)
        print(f"Waiting for another search on this machine, which uses every core: {lock.read().strip() or 'unknown'}. This one starts by itself after it.", file=sys.stderr, flush=True)
        fcntl.flock(lock, fcntl.LOCK_EX)
    lock.seek(0)
    lock.truncate()
    lock.write(f"{what} (since {time.strftime('%H:%M:%S')})")
    lock.flush()
    turns.append(lock)
    os.environ["POE2_TURN"] = "held"
    return time.time() - began


def git(*args: str, root: Path | None = None, timeout: float = 10, why: list[str] | None = None) -> str | None:
    """Git's answer, or None when it fails, hangs or isn't there; `why` then gets the reason. Never asks for a password."""
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    try:
        r = subprocess.run(["git", *args], cwd=root or ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           stdin=subprocess.DEVNULL, timeout=timeout, env=env)
    except (OSError, subprocess.TimeoutExpired) as e:
        if why is not None:
            why.append(f"no answer in {timeout:g} seconds" if isinstance(e, subprocess.TimeoutExpired) else str(e))
        return None
    if r.returncode and why is not None:
        why.append((r.stderr.strip().splitlines() or [f"git ended with code {r.returncode}"])[-1])
    return r.stdout.strip() if r.returncode == 0 else None


def switched_off() -> bool:
    return os.environ.get("POE2_VERSION_CHECK") == "0" or bool(os.environ.get("CI"))


def fetch(root: Path, force: bool, now: float, why: list[str] | None = None) -> float | None:
    """Fetch main when due. Returns when main was last fetched successfully, or None if never by this check. `why` gets git's reason when it fails."""
    stamp = root / "local" / "version-check.json"
    try:
        seen = json.loads(stamp.read_text(encoding="utf-8"))
        tried, good = float(seen["tried"]), seen["good"] and float(seen["good"])
    except (OSError, ValueError, KeyError, TypeError):
        tried, good = 0.0, None
    if not force and 0 <= now - tried < FETCH_AFTER:
        return good

    def save(good: float | None) -> None:
        with contextlib.suppress(OSError):  # a read-only copy must not cost the answer
            stamp.parent.mkdir(exist_ok=True)
            stamp.write_text(json.dumps({"tried": now, "good": good}), encoding="utf-8")

    save(good)  # first, so commands started together don't all fetch
    # Leaves FETCH_HEAD alone: someone may be about to merge from it.
    done = git("fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "origin", "+refs/heads/main:refs/remotes/origin/main",
               root=root, timeout=FORCED_TIMEOUT if force else FETCH_TIMEOUT, why=why)
    if done is not None:
        good = now
        save(good)
    return good


def version(root: Path | None = None, force: bool = False, now: float | None = None) -> dict:
    """How this copy compares with main.

    commit: this copy's commit. behind: commits on main it lacks, None if unknown. tools, rules: files among those that
    can change a result. other: how many more files changed. checked: main was fetched within the last 10 minutes. why: what git said when it wasn't.
    """
    root, now = root or ROOT, now or time.time()
    out = {"commit": git("rev-parse", "--short", "HEAD", root=root), "behind": None, "tools": [], "rules": [], "other": 0, "checked": False, "why": ""}
    if out["commit"] is None or git("rev-parse", "--show-prefix", root=root):  # not a clone, or a folder inside another one
        out["commit"] = None
        return out
    why: list[str] = []
    good = fetch(root, force, now, why)
    out["why"] = " ".join(why)
    out["checked"] = good is not None and 0 <= now - good < FETCH_AFTER
    behind = git("rev-list", "--count", f"HEAD..{MAIN}", root=root)
    if behind is None:
        return out
    out["behind"] = int(behind)
    if out["behind"]:
        names = git("diff", "--name-only", f"HEAD...{MAIN}", root=root)
        if names is None:  # a shallow clone may lack the common commit
            names = git("diff", "--name-only", "HEAD", MAIN, root=root) or ""
        for name in names.splitlines():
            if name.startswith(QUIET):
                out["other"] += 1
            elif name.startswith(TOOLS):
                out["tools"].append(name)
            elif name.startswith(RULES):
                out["rules"].append(name)
            else:
                out["other"] += 1
    return out


def notice(v: dict) -> str:
    """The version as one warning for an agent, or '' when this copy is current."""
    def some(names: list[str]) -> str:
        return ", ".join(names[:SHOWN]) + (f" and {len(names) - SHOWN} more" if len(names) > SHOWN else "")

    if v["commit"] is None:
        return "WARNING: version not checked: this copy isn't a git clone, so download the toolkit again to update it."
    if v["behind"]:
        parts = [f"{what} changed: {some(v[key])}" for key, what in (("rules", "rules"), ("tools", "tools")) if v[key]]
        parts += [f"{v['other']} other files changed"] if v["other"] else []
        read = " Read the changed rules again after updating." if v["rules"] else ""
        return (f"WARNING: this copy is {v['behind']} commit(s) behind main ({'; '.join(parts)}). "
                f"Update before relying on it: git merge {MAIN}.{read}")
    if not v["checked"]:
        return "WARNING: version not checked: main could not be fetched" + (f" ({v['why']})" if v.get("why") else "") + ", so this copy may be behind."
    return ""


def outdated(v: dict) -> list[str]:
    """The changed tools and rules that make a finished result unsafe."""
    return v["rules"] + v["tools"]


@contextlib.contextmanager
def command():
    """Wrap a script's main(). Says when this copy is behind (first if this very script changed, else after its output) and logs the run."""
    for stream in (sys.stdout, sys.stderr):  # Windows gives a pipe its own code page, and whoever reads it here expects UTF-8
        if hasattr(stream, "reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    with logged(), missing_file():
        import job_watch

        if job_watch.archived([a for a in sys.argv[1:] if " " not in a]):   # a path, not words about one; also where no hook runs
            raise SystemExit(job_watch.WHY)
        if switched_off():
            yield
        else:
            with checked():
                yield


@contextlib.contextmanager
def missing_file():
    """A file named in the command that isn't there is said in words, not as a crash."""
    try:
        yield
    except FileNotFoundError as e:
        if not e.filename or Path(e.filename) not in {Path(a) for a in sys.argv[1:]}:
            raise
        raise SystemExit(f"there is no {e.filename}" + ("" if Path(e.filename).parent.is_dir() else ": its folder isn't there either")) from None


@contextlib.contextmanager
def logged():
    """Add this run to the private log, with what each of its steps took (tools/metrics.py), whatever way it ends."""
    import metrics
    import runlog

    if not runlog.on():
        yield
        return
    began = time.perf_counter()
    run, job, code, crash, said = runlog.began(), runlog.job_name(), 1, "", ""
    outer = {k: os.environ.get(k) for k in ("POE2_RUN", "POE2_RUN_JOB")}
    os.environ.update(POE2_RUN=run["id"], POE2_RUN_JOB=job)
    measuring = metrics.begin(run["id"], job)
    measuring.cost = time.perf_counter() - began
    try:
        yield
        code = 0
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 1 if e.code else 0
        said = e.code if isinstance(e.code, str) else runlog.refused
        raise
    except Exception as e:
        if not isinstance(e, BrokenPipeError):  # the reader stopped early, as `| head` does
            crash = f"{type(e).__name__}: {e}"
        raise
    finally:
        metrics.finish()
        for k, v in outer.items():
            os.environ.pop(k, None) if v is None else os.environ.update({k: v})
        runlog.ran(run, code, git("rev-parse", "--short", "HEAD"), crash, said, job, measuring.cost * 1000)


@contextlib.contextmanager
def checked():
    """Say when this copy is behind main."""
    v = version()
    text = notice(v)
    script = Path(sys.argv[0]).name
    early = f"tools/{script}" in v["tools"]
    if early:
        print(text, file=sys.stderr, flush=True)
    try:
        yield
    finally:
        if text and not early:
            with contextlib.suppress(OSError, ValueError):
                sys.stdout.flush()
            with contextlib.suppress(OSError, ValueError):  # stderr may be closed after a broken pipe
                print(text, file=sys.stderr, flush=True)
