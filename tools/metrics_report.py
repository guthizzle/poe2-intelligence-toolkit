"""The report of tools/metrics.py, which is the command: the costliest steps, one tool, one job, and what a change to a tool did. Reads every job's log. Stdlib only."""
from __future__ import annotations

import argparse
import os
import statistics
import time
from pathlib import Path

import metrics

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
    out.append("\n## Tools\n" + metrics.table(["Tool", "Runs", "Seconds", "Processor s", "Slowest run", "Crashed", "Cut off"], tools))
    steps = con.execute("""select r.tool, s.name, count(distinct s.run_id), sum(s.calls), sum(s.own_seconds), max(s.slowest) from run_step s join run r on r.id = s.run_id
                           where r.at > ? group by r.tool, s.name order by 5 desc limit ?""", (since, rows)).fetchall()
    out.append("\n## Slowest steps (seconds in the step itself; side by side in threads they add up)\n" + metrics.table(["Tool", "Step", "Runs", "Calls", "Seconds", "Slowest call"], steps))
    bad = con.execute("""select r.tool, s.name, sum(s.failed), sum(s.calls), max(s.error) from run_step s join run r on r.id = s.run_id
                         where r.at > ? and s.failed > 0 group by r.tool, s.name order by 3 desc limit ?""", (since, rows)).fetchall()
    if bad:
        out.append("\n## Errors raised, also those a tool handled itself\n" + metrics.table(["Tool", "Step", "Errors", "Calls", "One of them"], bad))
    stood = con.execute("""select r.tool, s.name, count(*), max(s.own_seconds) from run_step s join run r on r.id = s.run_id
                           where r.at > ? and r.exit is null and s.running > 0 and not exists (select 1 from run_step t where t.run_id = s.run_id and t.running > 0 and t.called_by = s.name)
                           group by 1, 2 order by 3 desc limit ?""", (since, rows)).fetchall()
    if stood:
        out.append("\n## Where cut-off runs stood\n" + metrics.table(["Tool", "Step", "Runs", "Seconds"], stood))
    tried = con.execute("""select r.tool, n.step, n.name, sum(n.value) from run_number n join run r on r.id = n.run_id where r.at > ? and n.kind = 'retry'
                           group by 1, 2, 3 order by 4 desc limit ?""", (since, rows)).fetchall()
    if tried:
        out.append("\n## Tried again\n" + metrics.table(["Tool", "Step", "Why", "Times"], tried))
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
    out.append("\n" + metrics.table(["Step", "Called from", "Runs", "Calls", "Seconds", "Of it itself", "Slowest call", "Errors", "Partly"], [(*r[:8], "yes" if r[8] else "") for r in steps]))
    said = con.execute("""select n.kind, n.step, n.name, count(distinct n.run_id), avg(n.value), min(n.value), max(n.value) from run_number n join run r on r.id = n.run_id
                          where r.tool = ? and r.at > ? group by 1, 2, 3 order by 1, 2 limit ?""", (tool, since, rows)).fetchall()
    if said:
        out.append("\n" + metrics.table(["Kind", "Step", "What", "Runs", "Average", "Least", "Most"], said))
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
            + metrics.table(["Tool", "Step", "New since (UTC)", "Runs before", "after", "Seconds before", "after", "Change", "Calls before", "after", "Errors before", "after"], shown))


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
    out.append("\n" + metrics.table(["Began (UTC)", "Seconds", "Tool", "Asked", "Exit"], [(time.strftime("%H:%M:%S", time.gmtime(r[0])), float(r[1] or 0), r[2], (r[3] or "")[:80], "cut off" if r[4] is None else r[4]) for r in top]))
    return "\n".join(out)


def main(about: str = __doc__) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--days", type=float, default=argparse.SUPPRESS, help="how far back (default 7; changes 30)")
    common.add_argument("--rows", type=int, default=argparse.SUPPRESS, help="lines per table (default 15)")
    p = argparse.ArgumentParser(description=about, formatter_class=argparse.RawDescriptionHelpFormatter, parents=[common])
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
