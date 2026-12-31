#!/usr/bin/env python3
"""Gaps: where the library lacked data, and where a tool fell short. One list, so the costliest get fixed first.

TOOL GAPS: a tool that couldn't do what the job needed, was wrong, crashed, was too slow, or doesn't exist yet. One line,
in the middle of a job:

  python tools/gaps.py tool tree_weights.py --needed "search the whole tree at once" \\
      --instead "wrote my own search" [--minutes 9]
  python tools/gaps.py list                     every open gap, the most costly tool gaps first
  python tools/gaps.py close T-<id> --fixed "<what does it now>"    or --why "<why it won't be fixed>"

A report about the same tool in much the same words counts as the same gap; --same T-<id> says so yourself. A report after
a gap was closed opens it again. Reports go to the private folder (tools/paths.py), so nobody needs a commit to file one:
name no person in them. `task.py finish` asks for them and `task.py own-method` files one.

WEB LOOKUPS: every time an agent fetches game data from the web (poe2db, poe.ninja, official notes...) it
logs that against a gap:

  python tools/gaps.py log G-<slug> --what "..." --source URL [URL ...] --had missing \\
      [--target "data/..." --summary "..."]     (both for a gap not in the list yet)
  python tools/gaps.py close G-<slug> --fixed "<where it is now>"  or --why "<why it won't be held here>"

The log is private, and logging is all most lookups need. The library takes only data that changes what an agent would build,
craft, price or play: --target private says a gap's data doesn't. Any other gap looked up REPEAT_AT times or more is marked
in the list: fill it, or close it with the reason. A lookup after a gap was closed opens it again.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
import records  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REPEAT_AT = 2
HAD = {"missing", "incomplete", "stale", "not-used", "unknown"}
GAP_ID = re.compile(r"^G-[a-z0-9][a-z0-9_\-]*$")


# --- one file per report, so sessions can't overwrite each other --------------------
def _file(folder: str, row: dict) -> None:
    at = dt.datetime.now(dt.timezone.utc)
    where = paths.private(folder)
    where.mkdir(parents=True, exist_ok=True)
    (where / f"{at:%Y%m%d-%H%M%S-%f}-{os.getpid()}.json").write_text(
        json.dumps({**row, "at": at.isoformat(timespec="microseconds")}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _filed(folder: str) -> list[dict]:
    """Every report in a private folder, the oldest first."""
    return sorted((r for r in records.rows(folder) if "_error" not in r), key=lambda r: r["at"])


def _closed(fixed: str | None, why: str | None) -> str:
    if bool(fixed) == bool(why):
        raise SystemExit("give --fixed <the command or function that does it now>, or --why it won't be fixed")
    return f"fixed: {fixed}" if fixed else f"not fixed: {why}"


# --- data looked up on the web ------------------------------------------------------
def web_gaps() -> dict[str, dict]:
    """id -> the gap with its lookups, where the data belongs, and why it was closed if it was."""
    out: dict[str, dict] = {}
    for r in _filed("web-gaps"):
        g = out.setdefault(r["id"], {"id": r["id"], "target": "", "summary": "", "lookups": [], "closed": None})
        g |= {k: r[k] for k in ("target", "summary") if r.get(k)}
        if "closed" in r:
            g["closed"] = r["closed"]
        else:
            g["lookups"].append(r)
            g["closed"] = None
    return out


def log(gap: str, what: str, source: str, had: str, version: str, by: str | None = None, target: str | None = None,
        summary: str | None = None) -> dict:
    """File one web lookup and return its gap."""
    if not GAP_ID.match(gap):
        raise SystemExit("gap id must look like G-<slug>")
    if gap not in web_gaps() and not (target and summary):
        raise SystemExit(f"{gap} is a new gap: pass --summary, and --target: where the data belongs, or private when no build, craft, price or play depends on it")
    _file("web-gaps", {"id": gap, "what": what, "source": source, "had": had, "version": version, "by": by,
                       **({"target": target} if target else {}), **({"summary": summary} if summary else {})})
    return web_gaps()[gap]


def shown_web(g: dict) -> str:
    n = len(g["lookups"])
    state = f"closed, {g['closed']}" if g["closed"] else "FILL OR CLOSE" if n >= REPEAT_AT and g["target"] != "private" else "open"
    return f"{n:>3}  {g['id']} ({state}) -> {g['target']}: {g['summary']}"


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
    for r in _filed("tool-gaps"):
        g = out.setdefault(r["id"], {"id": r["id"], "tool": r["tool"], "reports": [], "minutes": 0, "closed": None})
        if "closed" in r:
            g |= {"closed": r["closed"], "closed_at": r["at"]}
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
    _file("tool-gaps", {"id": same, "tool": known[same]["tool"] if same in known else tool, "needed": needed, "instead": instead, "minutes": minutes, "job": job})
    return tool_gaps()[same]


def close(gap: str, fixed: str | None, why: str | None) -> None:
    if gap in web_gaps():
        _file("web-gaps", {"id": gap, "closed": _closed(fixed, why)})
    else:
        close_tool(gap, fixed, why)


def close_tool(gap: str, fixed: str | None, why: str | None) -> None:
    g = tool_gaps().get(gap)
    if not g:
        raise SystemExit(f"no gap {gap}: python tools/gaps.py list")
    _file("tool-gaps", {"id": gap, "tool": g["tool"], "closed": _closed(fixed, why)})


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    lg = sub.add_parser("log", help="log one web lookup")
    lg.add_argument("gap")
    lg.add_argument("--what", required=True)
    lg.add_argument("--source", required=True, nargs="+", metavar="URL", help="every page this lookup read, one after the other")
    lg.add_argument("--had", required=True, choices=sorted(HAD), help="what the toolkit had")
    lg.add_argument("--version", default="1.0.0", help="the game version the data is for")
    lg.add_argument("--by", help="the job; the one in progress if left out")
    lg.add_argument("--target", help="for a new gap: where the data belongs, or private when no build, craft, price or play depends on it")
    lg.add_argument("--summary", help="what is missing, for a new gap")
    ls = sub.add_parser("list", help="every open gap")
    ls.add_argument("--closed", action="store_true", help="closed web gaps too: what was built or decided")
    t = sub.add_parser("tool", help="report where a tool fell short")
    t.add_argument("tool", help="the tool, or a name for one that doesn't exist yet")
    t.add_argument("--needed", required=True, help="what the job needed from it")
    t.add_argument("--instead", required=True, help="what you did instead")
    t.add_argument("--minutes", type=float, help="time it cost")
    t.add_argument("--same", metavar="T-ID", help="the gap this belongs to")
    c = sub.add_parser("close", help="close a gap of either kind")
    c.add_argument("gap")
    c.add_argument("--fixed", help="the command or function that does it now")
    c.add_argument("--why")
    a = p.parse_args()
    import runlog

    if a.cmd == "log":
        print("Filed: " + shown_web(log(a.gap, a.what, " ".join(a.source), a.had, a.version, a.by or runlog.job_name(), a.target, a.summary)).strip())
    elif a.cmd == "tool":
        print("Filed: " + shown(report_tool(a.tool, a.needed, a.instead, a.minutes, runlog.job_name(), a.same)))
    elif a.cmd == "close":
        close(a.gap, a.fixed, a.why)
        print(f"Closed {a.gap}.")
    else:
        print("## Tools that fell short, most costly first")
        print("\n".join(shown(g) for g in open_tool_gaps()) or "none reported here")
        print("\n## Data looked up on the web, most often first")
        found = sorted((g for g in web_gaps().values() if a.closed or not g["closed"]), key=lambda g: (-len(g["lookups"]), g["id"]))
        print("\n".join(shown_web(g) for g in found) or "none reported here")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
