#!/usr/bin/env python3
"""Gaps: where the library lacked data, and where a tool fell short. One list, so the costliest get fixed first.

TOOL GAPS: a tool that couldn't do what the job needed, was wrong, crashed, was too slow, or doesn't exist yet. One line,
in the middle of a job:

  python tools/gaps.py tool tree_weights.py --needed "search the whole tree at once" \\
      --instead "wrote my own search" [--minutes 9]
  python tools/gaps.py list                     every open gap, the most costly tool gaps first
  python tools/gaps.py close T-<id> --pr 210    or --why "<why it won't be fixed>"

A report about the same tool in much the same words counts as the same gap; --same T-<id> says so yourself. A report after
a gap was closed opens it again. Reports go to the private folder (tools/paths.py), so nobody needs a commit to file one:
name no person in them. `task.py finish` asks for them and `task.py own-method` files one.

WEB LOOKUPS: every time an agent has to fetch data from the web (poe2db, poe.ninja,
official notes...) that the harness should hold locally, it logs one row in
gaps/lookups.md against a gap in the register (gaps/INDEX.md). `tally`
recounts the register and puts every open gap looked up REPEAT_AT times or
more into status.md, so repeated web trips become work items.

  python tools/gaps.py log G-<slug> --what "..." --source URL --had missing \
      --by "thread or task" [--version 1.0.0] [--date YYYY-MM-DD] \
      [--target "data/..."] [--summary "..."]      (target+summary for a new gap)
  python tools/gaps.py tally        recount, sync status.md, print repeats

Stdlib only. tools/check.py imports problems() from here.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REGISTER = ROOT / "gaps" / "INDEX.md"
LOG = ROOT / "gaps" / "lookups.md"
STATUS_MD = ROOT / "status.md"

REPEAT_AT = 2
HAD = {"missing", "incomplete", "stale", "not-used", "unknown"}
GAP_STATUS = {"open", "planned", "filled", "wontfix"}
GAP_ID = re.compile(r"^G-[a-z0-9][a-z0-9_\-]*$")
REG_HEAD = "| Gap | Target | Lookups | Last seen | Status | Summary |"
LOG_HEAD = "| Date | Gap | Game version | Harness had | What was looked up | Source | By |"
STATUS_TAG = "web-gap"


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _table(path: Path, head: str) -> tuple[list[str], int, int]:
    """Return (lines, first_row_index, end_index) of the table under head."""
    lines = path.read_text(encoding="utf-8").splitlines()
    try:
        start = lines.index(head) + 2  # skip header and separator
    except ValueError:
        raise SystemExit(f"{path.relative_to(ROOT)}: table header not found: {head}")
    end = start
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    return lines, start, end


def read_register() -> list[dict[str, str]]:
    lines, s, e = _table(REGISTER, REG_HEAD)
    keys = ["gap", "target", "lookups", "last_seen", "status", "summary"]
    return [dict(zip(keys, _cells(l))) | {"_line": str(i + 1)} for i, l in enumerate(lines[s:e], s)]


def read_log() -> list[dict[str, str]]:
    lines, s, e = _table(LOG, LOG_HEAD)
    keys = ["date", "gap", "version", "had", "what", "source", "by"]
    return [dict(zip(keys, _cells(l))) | {"_line": str(i + 1)} for i, l in enumerate(lines[s:e], s)]


def counts(log: list[dict[str, str]]) -> dict[str, tuple[int, str]]:
    out: dict[str, tuple[int, str]] = {}
    for r in log:
        n, last = out.get(r["gap"], (0, ""))
        out[r["gap"]] = (n + 1, max(last, r["date"]))
    return out


def status_lines() -> dict[str, str]:
    """Gap id -> the status.md line that tracks it."""
    out = {}
    for line in STATUS_MD.read_text(encoding="utf-8").splitlines():
        m = re.search(rf"\[{STATUS_TAG}\]\s*(G-[a-z0-9_\-]+)", line)
        if m:
            out[m.group(1)] = line
    return out


def problems() -> list[str]:
    """Consistency problems, for tools/check.py."""
    out: list[str] = []
    reg, log = read_register(), read_log()
    ids = {}
    for r in reg:
        where = f"gaps/INDEX.md:{r['_line']}"
        if not GAP_ID.match(r["gap"]):
            out.append(f"{where}: gap id must look like G-<slug>")
        if r["gap"] in ids:
            out.append(f"{where}: duplicate gap {r['gap']}")
        ids[r["gap"]] = r
        if r["status"] not in GAP_STATUS:
            out.append(f"{where}: status must be one of {sorted(GAP_STATUS)}")
        if len(r.get("summary", "")) > 120:
            out.append(f"{where}: summary longer than 120 characters")
    for r in log:
        where = f"gaps/lookups.md:{r['_line']}"
        if r["gap"] not in ids:
            out.append(f"{where}: unknown gap {r['gap']} (add it to gaps/INDEX.md)")
        if r["had"] not in HAD:
            out.append(f"{where}: 'Harness had' must be one of {sorted(HAD)}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["date"]):
            out.append(f"{where}: date must be YYYY-MM-DD")
        if not r["version"]:
            out.append(f"{where}: game version missing")
    tally = counts(log)
    tracked = status_lines()
    for gid, r in ids.items():
        n, last = tally.get(gid, (0, ""))
        if r["lookups"] != str(n) or r["last_seen"] != (last or "-"):
            out.append(f"gaps/INDEX.md: {gid} counts are out of date (run python tools/gaps.py tally)")
        if r["status"] in ("open", "planned") and n >= REPEAT_AT and gid not in tracked:
            out.append(f"status.md: repeated gap {gid} ({n} lookups) not listed (run python tools/gaps.py tally)")
    return out


def tally() -> list[tuple[str, int, str]]:
    reg, log = read_register(), read_log()
    tally_ = counts(log)
    lines, s, e = _table(REGISTER, REG_HEAD)
    rows = []
    for r in reg:
        n, last = tally_.get(r["gap"], (0, ""))
        r["lookups"], r["last_seen"] = str(n), last or "-"
        rows.append(r)
    rows.sort(key=lambda r: r["gap"])
    lines[s:e] = [
        f"| {r['gap']} | {r['target']} | {r['lookups']} | {r['last_seen']} | {r['status']} | {r['summary']} |"
        for r in rows
    ]
    REGISTER.write_text("\n".join(lines) + "\n", encoding="utf-8")

    repeats = [(r["gap"], int(r["lookups"]), r["target"]) for r in rows
               if r["status"] in ("open", "planned") and int(r["lookups"]) >= REPEAT_AT]
    _sync_status(repeats, {r["gap"] for r in rows if r["status"] in ("filled", "wontfix")})
    return sorted(repeats, key=lambda t: -t[1])


def _sync_status(repeats: list[tuple[str, int, str]], closed: set[str]) -> None:
    lines = STATUS_MD.read_text(encoding="utf-8").splitlines()
    tracked = status_lines()
    today = dt.date.today().isoformat()
    keep = []
    for line in lines:
        m = re.search(rf"\[{STATUS_TAG}\]\s*(G-[a-z0-9_\-]+)", line)
        if m and m.group(1) in closed:
            continue  # gap closed: drop its status line
        if m:
            for gid, n, target in repeats:
                if gid == m.group(1):
                    line = re.sub(r"looked up on the web \d+ times", f"looked up on the web {n} times", line)
        keep.append(line)
    # append new repeat lines at the end of the status table
    last_row = max(i for i, l in enumerate(keep) if l.startswith("|"))
    new = [
        f"| {today} | [{STATUS_TAG}] {gid} looked up on the web {n} times: add it locally ({target}). See gaps/INDEX.md. | Any session |"
        for gid, n, target in repeats if gid not in tracked
    ]
    keep[last_row + 1:last_row + 1] = new
    STATUS_MD.write_text("\n".join(keep) + "\n", encoding="utf-8")


def _clean(v: str) -> str:
    return v.replace("|", "/").replace("\n", " ").strip()


def log(a: argparse.Namespace) -> None:
    if not GAP_ID.match(a.gap):
        raise SystemExit("gap id must look like G-<slug>")
    if a.had not in HAD:
        raise SystemExit(f"--had must be one of {sorted(HAD)}")
    reg = {r["gap"] for r in read_register()}
    if a.gap not in reg:
        if not (a.target and a.summary):
            raise SystemExit(f"{a.gap} is a new gap: pass --target and --summary (under 120 chars)")
        lines, s, e = _table(REGISTER, REG_HEAD)
        lines.insert(e, f"| {a.gap} | {_clean(a.target)} | 0 | - | open | {_clean(a.summary)} |")
        REGISTER.write_text("\n".join(lines) + "\n", encoding="utf-8")
    lines, s, e = _table(LOG, LOG_HEAD)
    row = (f"| {a.date} | {a.gap} | {_clean(a.version)} | {a.had} | {_clean(a.what)} | "
           f"{_clean(a.source)} | {_clean(a.by)} |")
    lines.insert(e, row)
    LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for gid, n, target in tally():
        if gid == a.gap:
            print(f"{gid} has now been looked up {n} times; it is listed in status.md.")
            return
    print(f"Logged {a.gap}.")


# --- tool gaps -------------------------------------------------------------------
SAME = 0.6  # share of the shorter wording's words that makes two reports about one tool the same gap
FILLER = set("the and for with that this from its not can could does did has have was one own tool needed instead".split())


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2} - FILLER


def tool_name(name: str) -> str:
    """tree_weights.py, however it was typed: with a path, without .py, or a name for a tool that doesn't exist yet."""
    name = re.sub(r"^(python\d?\s+)?(\S*/)?", "", name.strip()).split(" ")[0] if "/" in name or ".py" in name else name.strip()
    return f"{name}.py" if (ROOT / "tools" / f"{name}.py").exists() else name


def tool_gaps() -> dict[str, dict]:
    """id -> the gap with its reports, count, minutes lost and state. One file per report, so sessions can't overwrite each other."""
    out: dict[str, dict] = {}
    found = []
    for text in paths.texts(paths.private("tool-gaps").glob("*.json")).values():
        with contextlib.suppress(ValueError):
            found.append(json.loads(text))
    for r in sorted(found, key=lambda r: r["at"]):
        g = out.setdefault(r["id"], {"id": r["id"], "tool": r["tool"], "reports": [], "minutes": 0, "closed": None})
        if "closed" in r:
            g["closed"] = r["closed"]
        else:
            g["reports"].append(r)
            g["minutes"] += r["minutes"] or 0
            g["closed"] = None
    return {k: g for k, g in out.items() if g["reports"]}


def open_tool_gaps(tools: set[str] | None = None) -> list[dict]:
    """Open gaps, the most costly first; only about these tools if given."""
    rows = [g for g in tool_gaps().values() if not g["closed"] and (tools is None or g["tool"] in tools)]
    return sorted(rows, key=lambda g: (-g["minutes"], -len(g["reports"]), g["id"]))


def shown(g: dict) -> str:
    last = g["reports"][-1]
    cost = f"{g['minutes']:g} min lost, " if g["minutes"] else ""
    return f"{g['id']} ({cost}{len(g['reports'])} report{'s' if len(g['reports']) > 1 else ''}) {g['tool']}: {last['needed']}. Instead: {last['instead']}"


def _file(row: dict) -> None:
    at = dt.datetime.now(dt.timezone.utc)
    folder = paths.private("tool-gaps")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{at:%Y%m%d-%H%M%S-%f}-{os.getpid()}.json").write_text(
        json.dumps({**row, "at": at.isoformat(timespec="microseconds")}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def report_tool(tool: str, needed: str, instead: str, minutes: float | None = None, job: str | None = None, same: str | None = None) -> dict:
    """File one report and return its gap, joined with earlier reports of the same thing."""
    tool, known = tool_name(tool), tool_gaps()
    if same and same not in known:
        raise SystemExit(f"no tool gap {same}: python tools/gaps.py list")
    want = _words(needed)
    if not same:
        for g in known.values():
            if g["tool"] == tool and any(len(want & had) >= SAME * max(1, min(len(want), len(had))) for had in (_words(r["needed"]) for r in g["reports"])):
                same = g["id"]
                break
    if not same:
        slug = re.sub(r"[^a-z0-9]+", "-", f"{tool.removesuffix('.py')} {needed}".lower()).strip("-")[:50].rstrip("-")
        same, n = f"T-{slug}", 2
        while same in known:
            same, n = f"T-{slug}-{n}", n + 1
    _file({"id": same, "tool": known[same]["tool"] if same in known else tool, "needed": needed, "instead": instead, "minutes": minutes, "job": job})
    return tool_gaps()[same]


def close_tool(gap: str, pr: str | None, why: str | None) -> None:
    g = tool_gaps().get(gap)
    if not g:
        raise SystemExit(f"no tool gap {gap}: python tools/gaps.py list")
    if bool(pr) == bool(why):
        raise SystemExit("give --pr <the pull request that fixed it>, or --why it won't be fixed")
    _file({"id": gap, "tool": g["tool"], "closed": f"fixed in PR {pr}" if pr else f"not fixed: {why}"})


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    lg = sub.add_parser("log", help="log one web lookup")
    lg.add_argument("gap")
    lg.add_argument("--what", required=True)
    lg.add_argument("--source", required=True)
    lg.add_argument("--had", required=True)
    lg.add_argument("--by", required=True)
    lg.add_argument("--version", default="1.0.0")
    lg.add_argument("--date", default=dt.date.today().isoformat())
    lg.add_argument("--target")
    lg.add_argument("--summary")
    sub.add_parser("tally", help="recount and sync status.md")
    sub.add_parser("list", help="print the register")
    t = sub.add_parser("tool", help="report where a tool fell short")
    t.add_argument("tool", help="the tool, or a name for one that doesn't exist yet")
    t.add_argument("--needed", required=True, help="what the job needed from it")
    t.add_argument("--instead", required=True, help="what you did instead")
    t.add_argument("--minutes", type=float, help="time it cost")
    t.add_argument("--same", metavar="T-ID", help="the gap this belongs to")
    c = sub.add_parser("close", help="close a tool gap")
    c.add_argument("gap")
    c.add_argument("--pr")
    c.add_argument("--why")
    a = p.parse_args()
    if a.cmd == "log":
        log(a)
    elif a.cmd == "tool":
        import runlog

        print("Filed: " + shown(report_tool(a.tool, a.needed, a.instead, a.minutes, runlog.job_name(), a.same)))
    elif a.cmd == "close":
        close_tool(a.gap, a.pr, a.why)
        print(f"Closed {a.gap}.")
    elif a.cmd == "tally":
        for gid, n, target in tally():
            print(f"{n:>3}  {gid}  -> {target}")
    else:
        print("## Tools that fell short, most costly first")
        print("\n".join(shown(g) for g in open_tool_gaps()) or "none reported here")
        print("\n## Data looked up on the web, by lookups")
        for r in sorted(read_register(), key=lambda r: -int(r["lookups"] or 0)):
            print(f"{r['lookups']:>3}  {r['status']:<8} {r['gap']}  -> {r['target']}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
