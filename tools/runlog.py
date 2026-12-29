"""The private log of a job: every toolkit command and every Path of Building measurement, also the ones that led nowhere.

tools/toolkit.py and `Pob` in tools/pob_headless.py write it by themselves, so nothing has to be remembered, and a script of
your own that uses `Pob` is logged too. `task.py finish` reads the job's time from it; `task.py start` shows what an earlier
job already measured.

Rows go to local/logs/<job>.jsonl. A copy goes to the private folder (tools/paths.py) at most once a minute and when a job
finishes, because appending from several processes to a shared network folder can lose rows. Never in Git, never sent
anywhere. POE2_LOG=0 turns it off. Stdlib only.

A running Pob process writes its row again as it goes, with the same id and higher totals. Only the last row of an id counts, so
read the log with latest(rows(job)), which drops the others. Adding up the raw file counts work twice.
"""
from __future__ import annotations

import atexit
import contextlib
import datetime as dt
import json
import os
import shutil
import socket
import sys
import time
import zlib
from pathlib import Path

import paths

ROOT = Path(__file__).resolve().parent.parent
LOCAL = ROOT / "local" / "logs"
CURRENT = ROOT / "local" / "job.json"  # the job this copy is on (tools/task.py)
COPY_AFTER = 60     # seconds between copies to the private folder
FLUSH_AFTER = 10    # seconds a Pob process holds its measurements, so a killed script loses little
FIRST, BEST = 40, 10  # changes kept per Pob process: the first ones tried, and the best by DPS
SEARCH = 500        # evaluations from which an own script counts as a search of its own
NUMBERS = ("dps", "ehp", "chaos_res", "rarity")


def on() -> bool:
    return os.environ.get("POE2_LOG") != "0"


def job_name() -> str:
    """The open job's id, else a name for this copy and day, so work without a started job is still found."""
    with contextlib.suppress(OSError, ValueError, KeyError):
        return json.loads(CURRENT.read_text(encoding="utf-8"))["id"]
    here = zlib.crc32(f"{socket.gethostname()}{ROOT}".encode()) & 0xFFFF
    return f"{dt.date.today():%Y%m%d}-no-job-{here:04x}"


def write(row: dict, job: str | None = None) -> None:
    """Add one row. Never raises for a full disk or a read-only copy: the answer matters more than the log."""
    if not on():
        return
    job = job or job_name()
    with contextlib.suppress(OSError):
        LOCAL.mkdir(parents=True, exist_ok=True)
        with open(LOCAL / f"{job}.jsonl", "a", encoding="utf-8", errors="replace") as f:
            f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
        copy(job)


def copy(job: str, force: bool = False) -> None:
    """Bring the private folder's copy of a job's log up to date."""
    there, here = paths.private("logs", f"{job}.jsonl"), LOCAL / f"{job}.jsonl"
    with contextlib.suppress(OSError):
        if not here.exists() or not force and there.exists() and time.time() - there.stat().st_mtime < COPY_AFTER:
            return
        there.parent.mkdir(parents=True, exist_ok=True)
        part = there.with_name(f"{there.name}.{os.getpid()}.part")
        shutil.copyfile(here, part)
        os.replace(part, there)


def rows(job: str) -> list[dict]:
    for path in (LOCAL / f"{job}.jsonl", paths.private("logs", f"{job}.jsonl")):
        with contextlib.suppress(OSError):
            return parse(path.read_text(encoding="utf-8"))
    return []


def parse(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        with contextlib.suppress(ValueError):  # a line cut off by a killed process
            out.append(json.loads(line))
    return out


def script() -> tuple[str, bool]:
    """(the running script's name, whether it belongs to the toolkit)."""
    given = sys.argv[0] if sys.argv else ""
    path = Path(given).resolve() if given not in ("", "-", "-c") else None
    if path and any(path.is_relative_to(ROOT / d) for d in ("tools", "harness")):
        return path.name, True
    return (path.name if path else "typed in the shell"), False


def ran(started: float, code: int, version: str | None, crash: str = "", said: str = "") -> None:
    """One toolkit command that ended. crash: the error, when it ended in one it didn't handle. said: why it refused, when it did."""
    write({"kind": "run", "at": round(started, 1), "s": round(time.time() - started, 1), "tool": script()[0],
           "args": " ".join(sys.argv[1:])[:200], "exit": code, "v": version, **({"crash": crash[:200]} if crash else {}), **({"said": said[:300]} if said else {})})


class Measured:
    """What one Pob process measured. A row is written per loaded file, and again with the new totals while it goes on."""

    def __init__(self) -> None:
        self.job = job_name() if on() else ""
        self.id = f"{os.getpid()}-{time.time_ns() % 10**9}"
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
    runs, pob = [r for r in found if r["kind"] == "run"], [r for r in found if r["kind"] == "pob"]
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


def measured_before(want: set[str], words, most: int = 5, files: int = 80) -> list[str]:
    """Skills named in a new job that earlier jobs measured, with how hard each was tried."""
    folder = paths.private("logs")  # this copy's own rows are newer than the copy there
    found: dict[tuple, dict] = {}
    newest = sorted({p.name: p for d in (folder, LOCAL) for p in d.glob("*.jsonl")}.values(), key=lambda p: p.name, reverse=True)[:files]
    for path, text in paths.texts(newest).items():
        # only the lines that name a word of the job: the logs are too long to read whole
        for r in latest(parse("\n".join(x for x in text.splitlines() if any(w in x.lower() for w in want)))):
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
