"""The private log of a job: every toolkit command and every Path of Building measurement, also the ones that led nowhere.

tools/toolkit.py and `Pob` in tools/pob_headless.py write it by themselves, so nothing has to be remembered, and a script of
your own that uses `Pob` is logged too. `task.py finish` reads the job's time from it; `task.py start` shows what an earlier
job already measured.

Rows go to a small database per job, local/logs/<job>.sqlite (schema/log.sql). A copy goes to the private folder (tools/paths.py) at most
every 20 seconds and when a job finishes, because several processes writing to one database in a shared network folder can break it. Never in
Git, never sent anywhere. POE2_LOG=0 turns it off. Stdlib only.

A run also holds what each of its steps took (tools/metrics.py). A running Pob process saves its row again as it goes, over the last one.
Jobs before 29 December 2026 are in <job>.jsonl files, where every such save is a row of its own: read them with latest(rows(job)), which
keeps only the last.
"""
from __future__ import annotations

import atexit
import contextlib
import datetime as dt
import itertools
import json
import os
import re
import socket
import sqlite3
import sys
import time
import zlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import paths

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / "local" / "logs"
SCHEMA = ROOT / "schema" / "log.sql"
SEEN = 'create table if not exists "seen" ("what" text not null, "name" text not null, "at" real not null, primary key ("what", "name"))'   # as in the schema
CURRENT = Path(os.environ.get("POE2_JOB_FILE") or ROOT / "local" / "job.json")  # the job this copy is on (tools/task.py); the tests name an empty place
LONGER = 1.25       # a search given this many times the minutes of one without a gain may find more
COPY_AFTER = 20     # seconds between copies to the private folder
FLUSH_AFTER = 10    # seconds a Pob process holds its measurements, so a killed script loses little
FIRST, BEST = 40, 10  # changes kept per Pob process: the first ones tried, and the best by DPS
SEARCH = 500        # evaluations from which an own script counts as a search of its own
NUMBERS = ("dps", "ehp", "chaos_res", "rarity")


refused = ""   # why this command said no, set by one that ends with a number instead of a sentence; the log keeps it
_nth = itertools.count()


def new_id() -> str:
    """Counted too: Windows' clock stands still for up to 16 ms, and a second row with an id would replace the first."""
    return f"{os.getpid()}-{time.time_ns()}-{next(_nth)}"


def on() -> bool:
    return os.environ.get("POE2_LOG") != "0"


def job_name() -> str:
    """The open job's id, else a name for this copy and day, so work without a started job is still found."""
    with contextlib.suppress(OSError, ValueError, KeyError):
        return json.loads(CURRENT.read_text(encoding="utf-8"))["id"]
    here = zlib.crc32(f"{socket.gethostname()}{ROOT}".encode()) & 0xFFFF
    return f"{dt.date.today():%Y%m%d}-no-job-{here:04x}"


@contextlib.contextmanager
def opened(job: str):
    """The job's log, open for one change. Raises sqlite3.Error or OSError when it can't be written."""
    path = LOCAL / f"{job}.sqlite"
    new = not path.exists()
    if new:
        LOCAL.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=5, isolation_level=None)
    try:
        con.execute("pragma synchronous = off")
        con.execute("pragma journal_mode = memory")   # no file beside it to make and delete for every command
        con.execute("begin immediate")
        if new and not con.execute("select 1 from sqlite_master").fetchone():
            for one in SCHEMA.read_text(encoding="utf-8").split(";\n"):
                con.execute(one)
        yield con
        con.execute("commit")
    finally:
        con.close()


RUN = ("id", "at", "s", "tool", "args", "exit", "v", "crash", "said", "parent", "cpu", "child_cpu", "loading", "metrics_ms")
STEP = ("name", "called_by", "calls", "s", "own_s", "slowest_s", "failed", "error", "running", "partly", "code")
NUMBER = ("step", "kind", "name", "value")


def _put(con: sqlite3.Connection, table: str, columns: tuple, rows_: list[tuple]) -> None:
    con.executemany(f'insert or replace into "{table}" ({", ".join(columns)}) values ({", ".join("?" * len(columns))})', rows_)


def write(row: dict, job: str | None = None, share: bool = True) -> None:
    """Save one row, over an older one with its id. Never raises for a full disk or a read-only copy: the answer matters more than the log."""
    if not on():
        return
    job = job or job_name()
    row = {**row, "id": row.get("id") or new_id()}
    with contextlib.suppress(OSError, sqlite3.Error):
        with opened(job) as con:
            if row["kind"] == "run":
                _put(con, "run", RUN, [tuple(row.get(c) for c in RUN)])
            else:
                most = max([row["base"].get("dps", 0), *(t.get("dps", 0) for t in [*row["first"], *row["best"]])])
                names = ("id", "at", "s", "script", "toolkit", "file", "loadout", "skill", "ascendancy", "evals")
                body = zlib.compress(json.dumps(row, ensure_ascii=False, default=str).encode("utf-8", "replace"), 6)
                _put(con, "pob", (*names, "dps", "body"), [(*(row.get(n) for n in names), most, body)])
        if share:
            copy(job)
            copy_rest(job)


def measured(run: str, job: str, worker: int, steps: list[tuple], numbers: list[tuple], at: float | None = None) -> None:
    """What a run's steps took until now, over what was saved before. at: also how long the run took until then."""
    with opened(job) as con:
        _put(con, "step", ("run", "worker", *STEP), [(run, worker, *s) for s in steps])
        _put(con, "number", ("run", "worker", *NUMBER), [(run, worker, *n) for n in numbers])
        if at:
            con.execute("update run set s = round(? - at, 2) where id = ?", (at, run))


def saw(what: str, name: str) -> None:
    """The watcher (tools/job_watch.py) saw this in the open job. Never raises: the job matters more than the log."""
    with contextlib.suppress(OSError, sqlite3.Error):
        with opened(job_name()) as con:
            con.execute(SEEN)   # a log begun before the watcher lacks the table
            con.execute('insert or ignore into "seen" values (?, ?, ?)', (what, name, round(time.time(), 2)))


def seen(job: str) -> dict[str, list[str]]:
    """{web, archive or watching: names, in the order they were first seen}. Empty when nothing watched the job."""
    out: dict[str, list[str]] = {}
    path = LOCAL / f"{job}.sqlite"
    if path.exists():
        with contextlib.suppress(sqlite3.Error), contextlib.closing(sqlite3.connect(path, timeout=5)) as con:
            for what, name in con.execute('select what, name from "seen" order by at'):
                out.setdefault(what, []).append(name)
    return out


def no_gain(key: str, limits: list[str], minutes: float, said: str) -> None:
    """A search ended with nothing better. key: all it depended on; limits: what it was told to hold, keep or leave, which can only make a search find less."""
    if on():
        saw("no gain", json.dumps([key, sorted(limits), minutes, round(time.time()), said]))


def fruitless(key: str, limits: list[str], minutes: float) -> str:
    """What to say in place of a search that this job already made without a gain, with as much time and no more limits. "" when it may find something."""
    for row in reversed(seen(job_name()).get("no gain", []) if on() else []):
        was, held, took, at, said = json.loads(row)
        if was == key and not Counter(held) - Counter(limits) and minutes <= took * LONGER:
            return (f"NOT SEARCHED AGAIN, 0 trees measured: this search ended {max(1, round((time.time() - at) / 60))} min ago without a gain ({said}), and nothing it depends on has changed. "
                    "Change the gear, a gem, the points or the goal, give it more --minutes, or go on with another part of the build. --again runs it all the same.")
    return ""


def copy(job: str, force: bool = False) -> None:
    """Bring the private folder's copy of a job's log up to date."""
    here, done = LOCAL / f"{job}.sqlite", LOCAL / f"{job}.copied"   # says where to and, by its time, when; asking the shared folder costs more
    there = paths.private("logs", here.name)
    with contextlib.suppress(OSError, sqlite3.Error):
        if not here.exists() or not force and done.exists() and time.time() - done.stat().st_mtime < COPY_AFTER and done.read_text(encoding="utf-8") == str(there):
            return
        done.write_text(str(there), encoding="utf-8")
        with contextlib.closing(sqlite3.connect(here, timeout=5)) as con:
            whole = con.serialize()
        there.parent.mkdir(parents=True, exist_ok=True)
        part = there.with_name(f"{there.name}.{os.getpid()}.part")
        part.write_bytes(whole)
        os.replace(part, there)


def copy_rest(job: str) -> None:
    """Bring over what earlier jobs of this copy logged after their last copy: the command that starts a job is the last one of the job before."""
    for done in LOCAL.glob("*.copied"):
        with contextlib.suppress(OSError):
            here = done.with_suffix(".sqlite")
            if done.stem != job and here.stat().st_mtime > done.stat().st_mtime and done.read_text(encoding="utf-8") == str(paths.private("logs", here.name)):
                copy(done.stem, force=True)


def unpacked(data: bytes, want: str = "", args: tuple = ()) -> list[dict]:
    """The rows of a log, in the order things began. want: a condition on the columns of its Pob rows; then only those."""
    out = []
    with contextlib.closing(sqlite3.connect(":memory:")) as con:
        con.deserialize(data)
        con.row_factory = sqlite3.Row
        if not want:
            steps: dict[str, dict[str, list]] = {}
            for table, key in (("step", "steps"), ("number", "numbers")):
                for r in con.execute(f'select * from "{table}" order by rowid'):
                    r = dict(r)
                    steps.setdefault(r.pop("run"), {"steps": [], "numbers": []})[key].append(r)
            for r in con.execute("select * from run"):
                out.append({"kind": "run", **{k: r[k] for k in r.keys() if r[k] is not None or k == "exit"}, **steps.get(r["id"], {})})
        for body, in con.execute(f"select body from pob {'where ' + want if want else ''}", args).fetchall():
            out.append(json.loads(zlib.decompress(body)))
    return sorted(out, key=lambda r: r["at"])


def rows(job: str) -> list[dict]:
    """Everything a job logged. A job that was open when the logs became databases has both kinds of file."""
    out = []
    for name, read in ((f"{job}.jsonl", lambda p: parse(p.read_text(encoding="utf-8"))), (f"{job}.sqlite", lambda p: unpacked(_bytes(p)))):
        for path in (LOCAL / name, paths.private("logs", name)):
            with contextlib.suppress(OSError, sqlite3.Error):
                out += read(path)
                break
    return out


def _bytes(path: Path) -> bytes:
    if path.parent != LOCAL:
        return path.read_bytes()
    with contextlib.closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", timeout=5, uri=True)) as con:   # another command may be writing
        return con.serialize()


def parse(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        with contextlib.suppress(ValueError):  # a line cut off by a killed process
            out.append(json.loads(line))
    return out


def script() -> tuple[str, bool]:
    """(the running script's name, whether it belongs to the toolkit).

    A test run counts as the toolkit's, also one that puts a tool's name in sys.argv, and so does what a command started."""
    given = sys.argv[0] if sys.argv else ""
    path = Path(given).resolve() if given not in ("", "-", "-c") else None
    main = main_file()
    ours = any(p and any(p.is_relative_to(ROOT / d) for d in ("tools", "harness")) for p in (path, main))
    tested = bool(main) and (main.name == "pytest" or main.name == "__main__.py" and main.parent.name in ("unittest", "pytest"))
    called = path is not None and path != main and not path.exists() and given == path.name and (ROOT / "tools" / given).is_file()   # its main(), called with its name
    return path.name if path else "typed in the shell", ours or tested or called or bool(os.environ.get("POE2_RUN"))


def main_file() -> Path | None:
    """The file Python was started with, whatever sys.argv says now."""
    file = getattr(sys.modules.get("__main__"), "__file__", None)
    return Path(file).resolve() if file else None


def began() -> dict:
    """A toolkit command that starts. Its row is there from now on, so one that is cut off is seen too."""
    row = {"kind": "run", "id": new_id(), "at": round(time.time(), 2), "s": 0.0, "tool": script()[0], "args": " ".join(sys.argv[1:])[:200], "exit": None,
           "parent": os.environ.get("POE2_RUN"), "loading": round(time.process_time(), 2)}
    write(row, share=False)   # the copy would only say that it isn't over
    return row


def ran(row: dict, code: int, version: str | None, crash: str = "", said: str = "", job: str | None = None, metrics_ms: float = 0) -> None:
    """The same command when it ended. crash: the error, when it ended in one it didn't handle. said: why it refused, when it did."""
    t = os.times()
    write({**row, "s": round(time.time() - row["at"], 2), "exit": code, "v": version, "crash": crash[:200] or None, "said": said[:300] or None,
           "cpu": round(t.user + t.system, 2), "child_cpu": round(t.children_user + t.children_system, 2), "metrics_ms": round(metrics_ms, 1)}, job)


class Measured:
    """What one Pob process measured. A row is written per loaded file, and again with the new totals while it goes on."""

    def __init__(self) -> None:
        self.job = job_name() if on() else ""
        self.id = new_id()
        self.n = 0
        self.row: dict | None = None
        self.flushed = time.time()
        self.wait = 1.0
        atexit.register(self.close)  # a script may end without closing its Pob

    def loaded(self, path, info: dict) -> None:
        """A file was loaded, or switched to another loadout."""
        self.flush()
        name, ours = script()
        context = info.get("context") or {}
        self.n += 1
        self.row = {"kind": "pob", "id": f"{self.id}-{self.n}", "at": round(time.time(), 1), "s": 0.0, "script": name, "toolkit": ours,
                    "file": Path(str(path)).name, "loadout": info.get("name") or "", "skill": context.get("main_skill"),
                    "ascendancy": context.get("ascendancy") or context.get("class"), "base": self.short(info.get("base") or {}),
                    "evals": 0, "first": [], "best": []}

    @staticmethod
    def short(m: dict) -> dict:
        return {k: round(m[k], 1) for k in NUMBERS if isinstance(m.get(k), (int, float))}

    def asked(self, seconds: float, change: dict | None = None, m: dict | None = None) -> None:
        """One answer from PoB: how long it took and, for a tried change, what it gave."""
        r = self.row
        if r is None:
            return
        r["s"] += seconds
        if m is not None:
            r["evals"] += 1
            tried = {**self.short(m), "change": change}
            if len(r["first"]) < FIRST:
                r["first"].append(tried)
            elif len(r["best"]) < BEST or tried.get("dps", 0) > r["best"][-1].get("dps", 0):
                r["best"] = sorted([*r["best"], tried], key=lambda x: -x.get("dps", 0))[:BEST]
        if time.time() - self.flushed > min(self.wait, FLUSH_AFTER):  # soon at first: a script cut short leaves its rows too
            self.wait *= 2
            self.flush()

    def flush(self) -> None:
        self.flushed = time.time()
        if self.row:
            write({**self.row, "s": round(self.row["s"], 2)}, self.job)

    def close(self) -> None:
        atexit.unregister(self.close)
        self.flush()
        if self.row and on():
            copy(self.job, force=True)


def latest(found: list[dict]) -> list[dict]:
    """The rows with each Pob measurement's last totals only."""
    last = {r["id"]: i for i, r in enumerate(found) if r.get("kind") == "pob"}
    return [r for i, r in enumerate(found) if r.get("kind") != "pob" or last[r["id"]] == i]


def summary(job: str, started: float, ended: float) -> dict:
    """Where a job's time went. Commands that ran side by side count once in "commands", but each in full in "tools"."""
    found = [r for r in latest(rows(job)) if r.get("at", 0) >= started - 1]
    runs, pob = [r for r in found if r["kind"] == "run" and not again(r, found)], [r for r in found if r["kind"] == "pob"]
    own = [r for r in pob if not r["toolkit"]]
    busy, end = 0.0, 0.0
    for a, b in sorted((r["at"], r["at"] + r["s"]) for r in [*runs, *own]):
        busy += max(0.0, b - max(a, end))
        end = max(end, b)
    tools: dict[str, float] = {}
    for r in runs:
        tools[r["tool"]] = tools.get(r["tool"], 0) + r["s"]
    return {"minutes": round((ended - started) / 60, 1), "commands": round(busy / 60, 1), "runs": len(runs),
            "failed": sum(1 for r in runs if r["exit"]), "tools": {k: round(v) for k, v in sorted(tools.items(), key=lambda x: -x[1])[:6]},
            "pob_evals": sum(r["evals"] for r in pob), "own_evals": sum(r["evals"] for r in own),
            "own_scripts": sorted({r["script"] for r in own}), "own_minutes": round(sum(r["s"] for r in own) / 60, 1)}


def last(job: str) -> float | None:
    """When the job's last command or measurement ended, or None without a log."""
    return max((r["at"] + r.get("s", 0) for r in rows(job) if r.get("at")), default=None)


def again(run: dict, found: list[dict]) -> bool:
    """Whether a command only ran itself anew, as task.py does after an update: its time is in the first one."""
    return bool(run.get("parent")) and any(r.get("id") == run["parent"] and r.get("tool") == run["tool"] for r in found)


NEEDS_A_RECEIPT = {"shopping_list.py", "build_view.py"}   # they run after finish, so not having run yet says nothing


def fell_short(job: str) -> dict[str, str]:
    """tool -> why the log suggests it didn't do its job here: it crashed, or was looked at and then never used."""
    out: dict[str, str] = {}
    runs = [r for r in rows(job) if r.get("kind") == "run"]
    used = {r["tool"] for r in runs if not asked_help(r)}
    for r in runs:
        if r.get("crash"):
            out[r["tool"]] = f"it crashed ({r['crash']})"
        elif asked_help(r) and r["tool"] not in used:
            if r["tool"] not in NEEDS_A_RECEIPT:
                out.setdefault(r["tool"], "its help was opened, but it was never run")
    return out


def asked_help(run: dict) -> bool:
    return bool({"-h", "--help"} & set(run["args"].split()))


def told(s: dict) -> str:
    """A summary in a line."""
    parts = [f"{s['minutes']:g} min, of which {s['commands']:g} min in {s['runs']} toolkit commands and PoB scripts"]
    if s["tools"]:
        parts.append("longest: " + ", ".join(f"{k} {v} s" for k, v in list(s["tools"].items())[:3]))
    parts.append(f"{s['pob_evals']:,} PoB evaluations" + (f", {s['own_evals']:,} from own scripts" if s["own_evals"] else ""))
    return "; ".join(parts) + ". The rest is reading, thinking, writing and other commands."


SEARCHES = {"gear_search.py": "gear", "gear_tune.py": "gear", "tree_weights.py": "tree", "tree_sets.py": "tree", "tree_search.py": "tree", "quick_build.py": "gear and tree"}


WROTE = re.compile(r"(?:^| )(?:--write|--out|-o)[ =](.+?\.xml)\b")


def searched_for(runs: list[tuple[str, str]], file: str) -> set[str]:
    """What one job's searches did for a file: those run on it or into it, and before that on whatever it was made from. runs: (tool, its words), oldest first."""
    outs = [m[1] if (m := WROTE.search(args)) else "" for _, args in runs]
    wanted, kinds = {o for o in outs if re.split(r"[/\\]", o)[-1] == file}, set()
    for (tool, args), out in zip(reversed(runs), reversed(outs)):
        if out in wanted or file in args:
            wanted |= {o for o in outs if o and o != out and o in args}
            if tool != "quick_build.py" or args.startswith("search"):
                kinds.add(SEARCHES[tool])
    return kinds


def looked(skill: str, ascendancy: str, file: str, files: int = 150) -> tuple[int, list[str]]:
    """How hard anybody looked, by the newest logs: (changes measured for this skill on this ascendancy or class, what was searched in or into a file of this name and those it was made from in the same job)."""
    newest = sorted({p.name: p for d in (paths.private("logs"), LOCAL) for p in d.glob("*.sqlite")}.values(), key=lambda p: p.name, reverse=True)[:files]

    def of(path: Path) -> tuple[int, set[str]]:
        with contextlib.suppress(OSError, sqlite3.Error, ValueError):
            data = _bytes(path)
            evals = sum(r["evals"] for r in latest(unpacked(data, "skill = ?", (skill,))) if r.get("ascendancy") == ascendancy)
            with contextlib.closing(sqlite3.connect(":memory:")) as con:
                con.deserialize(data)
                ran = con.execute(f"select tool, args from run where exit = 0 and tool in ({', '.join('?' * len(SEARCHES))}) order by at", tuple(SEARCHES)).fetchall()
            return evals, searched_for(ran, file)
        return 0, set()

    with ThreadPoolExecutor(16) as pool:
        found = list(pool.map(of, newest))
    kinds = set().union(*(k for _, k in found))
    return sum(n for n, _ in found), sorted(kinds) if "gear and tree" not in kinds else ["gear", "tree"]


def measured_before(want: set[str], words, most: int = 5, files: int = 80) -> list[str]:
    """Skills named in a new job that earlier jobs measured, with how hard each was tried."""
    folder = paths.private("logs")  # this copy's own rows are newer than the copy there
    found: dict[tuple, dict] = {}
    newest = sorted({p.name: p for d in (folder, LOCAL) for kind in ("*.jsonl", "*.sqlite") for p in d.glob(kind)}.values(), key=lambda p: p.name, reverse=True)[:files]
    spoken = [w for w in want if w]

    def those(path: Path) -> list[dict]:
        with contextlib.suppress(OSError, sqlite3.Error, ValueError):
            if path.suffix == ".sqlite":
                return unpacked(_bytes(path), " or ".join(["skill like ?"] * len(spoken)) or "0", tuple(f"%{w}%" for w in spoken))
            # only the lines that name a word of the job: the older logs are too long to read whole
            return latest(parse("\n".join(x for x in path.read_text(encoding="utf-8").splitlines() if any(w in x.lower() for w in want))))
        return []

    with ThreadPoolExecutor(16) as pool:   # a shared folder answers slowly, but many at once
        each = list(zip(newest, pool.map(those, newest)))
    for path, got in each:
        for r in got:
            skill = str(r.get("skill") or "")
            if r.get("kind") != "pob" or not words(skill) or not words(skill) - {"load"} <= want:
                continue
            x = found.setdefault((path.stem, skill, r.get("ascendancy")), {"evals": 0, "dps": 0, "files": set()})
            x["evals"] += r["evals"]
            x["files"].add(r["file"])
            x["dps"] = max(x["dps"], r["base"].get("dps", 0), *(t.get("dps", 0) for t in [*r["first"], *r["best"]]))
    return [f"{skill} on {asc}, {job[:4]}-{job[4:6]}-{job[6:8]}: best {x['dps']:,.0f} DPS from {x['evals'] or 'no'} tried changes"
            + (". Not optimised, so this says nothing about how good it can be" if x["evals"] < SEARCH else "")
            + f" (log {job}, files {', '.join(sorted(x['files'])[:3])})"
            for (job, skill, asc), x in list(found.items())[:most]]
