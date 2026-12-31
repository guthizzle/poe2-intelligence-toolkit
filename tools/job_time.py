"""Where the time of a job, or of every job of one build, went: by the kind of work, never counted twice (`task.py times --split`, tools/effort_review.py).

Every moment belongs to one part. Commands that run side by side share it. While none runs it is a reader's, if one is out (last_read.py pack to save, or
`task.py reviewing` to `task.py reviewed`), else the agent's own work, and from WAITING on it is waiting. Read from the command log (tools/runlog.py).
"""
from __future__ import annotations

import datetime as dt
import re
from collections import Counter, defaultdict
from pathlib import Path

import records
import runlog

WAITING = 600   # seconds without a command from which nobody was working
PARTS = {
    "gear search": "gear_search gear_tune gear_tries top_gear upgrades",
    "tree search": "tree_search tree_weights tree_sets tree_path tree_text",
    "skills and variants": "try_out skill_test quick_build harness_try skill_brief",
    "making the files": "make_build ingame_build gear_apply build_view build_data build_stages",
    "checks": "build_check map_speed pack_clear fights mana_fight mana_fix fight_average ailments charge_budget juice_boss affix_check obtainable check uptimes build_order_check boss_kills whats_left",
    "pricing": "set_price item_value shopping_list trade_link asking_prices listings exchange_feed exchange_query trade_service market_report price_error line_worth",
    "review": "last_read message_check"}
PART = {f"{tool}.py": part for part, tools in PARTS.items() for tool in tools.split()}
OWN, AGENT, REVIEW, WAIT, REST = "own scripts", "the agent's own work", "review", "waiting", "look-ups and the rest"
MARK = re.compile(r"^(reviewing|reviewed)\s+(.*)", re.S)


def seconds(stamp: str) -> float:
    return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()


def part_of(tool: str) -> str:
    return PART.get(tool) or (REST if (Path(__file__).parent / tool).exists() else OWN)


def reviews(jobs: set[str], runs: list[dict]) -> list[tuple[float, float, str]]:
    """(from, to, who read) of every review these jobs had. One that never came back has no length."""
    out, open_ = [], {}
    for r in sorted(runs, key=lambda r: r["at"]):
        if r["tool"] == "task.py" and (m := MARK.match(r.get("args") or "")):
            who = m[2].split(" --")[0].strip(" '\"").lower()
            if m[1] == "reviewing":
                open_[who] = r["at"]
            elif who in open_:
                out.append((open_.pop(who), r["at"], who))
    ours = {w for r in runs if r["tool"] == "last_read.py" for w in re.findall(r"\bLR-\d+", r.get("args") or "")}
    sent: dict[str, float] = {}
    for r in sorted(records.rows("last-reads"), key=lambda r: r["at"]):
        if r.get("job_id") in jobs or r["id"] in ours:
            sent.setdefault(r["id"], seconds(r["at"]))
            if r.get("read_at"):
                out.append((sent[r["id"]], seconds(r["read_at"]), r["reader"]))
    return sorted({(a, b, who) for a, b, who in out if b > a})


def split(jobs: list[dict]) -> dict:
    """jobs: their saved rows. Seconds by part; how often each tool ran, how long and how often with the very same words; the reviews; and what each check of the build measured, in order."""
    logs = {j["id"]: runlog.latest(runlog.rows(j["id"])) for j in jobs}
    runs = [r for rows in logs.values() for r in rows if r.get("kind") == "run" and r.get("at") and r.get("tool") and not runlog.again(r, rows)]
    own = [r for rows in logs.values() for r in rows if r.get("kind") == "pob" and not r.get("toolkit") and r.get("at") and r.get("s")]
    read = reviews(set(logs), runs)
    events = [(r["at"], 1, part_of(r["tool"])) for r in runs] + [(r["at"] + (r.get("s") or 0), -1, part_of(r["tool"])) for r in runs]
    events += [(r["at"], 1, OWN) for r in own] + [(r["at"] + r["s"], -1, OWN) for r in own]
    events += [(a, 1, None) for a, _, _ in read] + [(b, -1, None) for _, b, _ in read]
    events += [(seconds(j["started"]), 0, None) for j in jobs] + [(seconds(j["ended"]), 0, None) for j in jobs if j.get("ended")]
    parts, running, out, last = defaultdict(float), Counter(), 0, None
    for at, change, part in sorted(events, key=lambda e: e[0]):
        gap = at - last if last is not None else 0
        if busy := sum(running.values()):
            for k, n in running.items():
                parts[k] += gap * n / busy
        elif gap:
            parts[REVIEW if out else WAIT if gap >= WAITING else AGENT] += gap
        if part:
            running[part] += change
        else:
            out += change
        last = at
    tools: dict[str, dict] = {}
    for r in runs:
        t = tools.setdefault(r["tool"], {"runs": 0, "seconds": 0, "again": 0, "failed": 0, "part": part_of(r["tool"])})
        t["runs"] += 1
        t["seconds"] += r.get("s") or 0
        t["failed"] += bool(r.get("exit"))
    for (tool, _), n in Counter((r["tool"], r.get("args")) for r in runs).items():
        tools[tool]["again"] += n - 1
    back = min((b for _, b, _ in read), default=None)
    after = defaultdict(float)
    for r in runs if back else ():
        if r["at"] >= back:
            after[part_of(r["tool"])] += r.get("s") or 0
    return {"parts": dict(sorted(((k, v) for k, v in parts.items() if v > 0), key=lambda x: -x[1])), "tools": tools, "reviews": read, "after_review": dict(after),
            "checked": checked(logs), "processor": sum((r.get("cpu") or 0) + (r.get("child_cpu") or 0) for r in runs)}


def checked(logs: dict[str, list[dict]]) -> list[dict]:
    """The numbers of the build each time build_check.py or a finish measured it, without the times nothing had changed."""
    out = []
    for r in sorted((r for rows in logs.values() for r in rows if r.get("kind") == "pob" and r.get("script") in ("build_check.py", "task.py") and (r.get("base") or {}).get("dps")), key=lambda r: r["at"]):
        now = {"at": r["at"], "file": r["file"], "loadout": r.get("loadout") or "", "dps": r["base"]["dps"], "life": r["base"].get("ehp") or 0}
        if not any(all(now[k] == x[k] for k in ("file", "loadout", "dps", "life")) for x in out):
            out.append(now)
    named = {(x["file"], x["dps"], x["life"]) for x in out if x["loadout"]}   # each loadout is measured once under its name and once as the open one
    return [x for x in out if x["loadout"] or (x["file"], x["dps"], x["life"]) not in named]


def of(said: list[str], days: float = 7, kind: str = "build") -> tuple[list[dict], list[dict]]:
    """(the jobs these ids or words name, other jobs that share half of their words), oldest first."""
    since = f"{dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days):%Y%m%d-%H%M%S}"
    rows = [r for r in records.rows("jobs") if r["id"] in said or r["id"] >= since and r.get("kind") == kind]
    ids = {r["id"] for r in rows} & set(said)
    want = [set(re.findall(r"[a-z0-9]{3,}", w.lower())) for w in said if w not in ids]
    words = lambda r: set(re.findall(r"[a-z0-9]{3,}", f"{r['job']} {r.get('subject') or ''}".lower()))  # noqa: E731
    found = [r for r in rows if r["id"] in ids or any(w and w <= words(r) for w in want)]
    near = [r for r in rows if r not in found and any(2 * len(words(r) & words(f)) >= min(len(words(r)), len(words(f))) for f in found)]
    return sorted(found, key=lambda r: r["id"]), sorted(near, key=lambda r: r["id"])


def commands(jobs: list[dict]) -> list[str]:
    """Every command in order. The same words again are marked."""
    out, seen = [], set()
    for r in sorted((r for j in jobs for r in runlog.latest(runlog.rows(j["id"])) if r.get("kind") == "run" and r.get("at")), key=lambda r: r["at"]):
        me, words = (r["tool"], r.get("args")), re.sub(r"\s+", " ", r.get("args") or "")[:150]
        out.append(f"{clock(r['at'])} {r.get('s') or 0:6.0f} s {r['tool']} {words}{' [again]' if me in seen else ''}{' [error]' if r.get('exit') else ''}")
        seen.add(me)
    return out


def clock(at: float) -> str:
    return f"{dt.datetime.fromtimestamp(at, dt.timezone.utc):%d %b %H:%M}"


def told(s: dict, top: int = 10) -> str:
    whole = sum(s["parts"].values()) or 1
    out = [f"{whole / 60:,.0f} minutes from start to end, each counted once ({s['processor'] / 60:,.0f} minutes of processor time):"]
    for part, sec in s["parts"].items():
        runs = sum(t["runs"] for t in s["tools"].values() if t["part"] == part)
        out.append(f"  {part}: {sec / 60:,.0f} min ({sec / whole:.0%})" + (f", {runs} commands" if runs else "")
                   + (f"; after the first review came back {s['after_review'][part] / 60:,.0f} min of commands" if s["after_review"].get(part, 0) >= 60 else ""))
    out.append("Longest tools (each in full, also side by side):")
    for name, t in sorted(s["tools"].items(), key=lambda x: -x[1]["seconds"])[:top]:
        out.append(f"  {name} ({t['part']}): {t['runs']} runs, {t['seconds'] / 60:,.1f} min" + (f", {t['again']} with the very same words as before" if t["again"] else "") + (f", {t['failed']} ended with an error" if t["failed"] else ""))
    out.append("Reviews: " + ("; ".join(f"{who}, {clock(a)} to {clock(b)} UTC ({(b - a) / 60:.0f} min)" for a, b, who in s["reviews"])
                              or "none in the log. One that wasn't marked (task.py reviewing) counts as the agent's own work or waiting"))
    if s["checked"]:
        rows = s["checked"] if len(s["checked"]) <= 16 else [*s["checked"][:4], *s["checked"][-12:]]
        out.append("What the build measured at each check (Full DPS, effective life):")
        out += [f"  {clock(x['at'])} {x['file']}{' [' + x['loadout'] + ']' if x['loadout'] else ''}: {x['dps']:,.0f}, {x['life']:,.0f}" for x in rows]
    return "\n".join(out)
