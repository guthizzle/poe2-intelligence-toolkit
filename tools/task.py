#!/usr/bin/env python3
"""Start a job with what is already known, and finish it so that anyone can check the result (decision 0025).

  python tools/task.py start <build|craft|price|research|tool> "<the job, naming the build, skill or item>"
      updates this copy when that is safe, then prints past verdicts, library matches, earlier results, and the tools and
      rules for this kind of job (governance/jobs/). Run it for every new job, also in a thread that did others before.
  python tools/task.py own-method "<tool you looked at>" --limit "<what it can't do here>" [--mine <result> --tool <its result>]
      records why you used something else. It never stops the work. Compare both on the same starting point where you can.
  python tools/task.py finish build "<file.xml>" --saved V-0041,PM-0003
      measures every loadout with PoB, runs the build checks and writes <file.xml>.receipt.json
      also says where the job's time went (tools/runlog.py)
        the same for an in-game file: finish build "<file.build>" checks its ids, items and passive order, and that its PoB file has a receipt
  python tools/task.py finish craft "<result in a line>" --run "craft.py show <id>" --saved ...
  python tools/task.py finish price "<result in a line>" --run "prices.py show <item>" --saved ...
  python tools/task.py finish research "<result in a line>" --run "<command>"   or, when it earned a library page: <library page> [more pages] --saved ...
  python tools/task.py finish tool "<what changed>" --run 'tests/run.py --suite "<suite>"' --saved ...        a change to the toolkit or a page
      for these the proof is toolkit commands whose output can be compared later
  python tools/task.py stop "<why there is nothing to finish>"
      ends a job that made nothing to check, such as an idea that was dropped or handed to another job. Its time still counts.
      a build job adds --told nothing, or --told "<what the owner heard>" --best <file>: that file is then checked
  python tools/task.py times [--kind build] [--days 7]
      where the time of all jobs went, also of those nobody finished: their time runs to the last thing in their log
  python tools/task.py verify <build file | receipt>
      runs a receipt again and prints every difference

--saved names what the job added for later work: ledger rows, library pages, raw entries or decisions. A step that didn't
apply is skipped with its reason, which the receipt shows: --skip saved="no new finding: price check only".
Every finish says where the toolkit fell short. File each gap when you meet it: python tools/gaps.py tool <tool> --needed ...
--instead ... (own-method files one for you). If there was none: --gaps none. Where the log shows a tool that crashed, or
that you looked at and never ran, it needs a gap or a reason: --no-gap <tool>="<why it's not the tool's fault>".
A price job that names no price (a link, a list, listings as they were read) says so: --no-price. A job started as build ends as research when
its proof is build_numbers.py compare: judging someone else's build. Each file it names needs a fresh reader first (last_read.py pack interim).
An answer the owner acts on before the build is finished (a class, a respec, a purchase, a loadout to level with) has a finish of its own, and the job stays open:
  python tools/task.py finish build "<a.xml>" ["<b.xml>" ...] --interim "<what they would do>"
When your own scripts tried many changes in PoB, record why with own-method first.
A craft's odds and profits must be in the output of craft.py (find, best, show, next, batch) or money_route.py show. Where they aren't, the receipt says NUMBERS
UNCHECKED: say so beside the result.
A script written during the job is said too: it became a tool, is filed as a gap, or was for one use: --script <name>="once: <why>".
Web visits for game data are logged first: python tools/gaps.py log. Where nothing watched the job's calls (tools/job_watch.py), say --web none if there
were none. An address that was no visit, or not for game data: --no-visit <host>="<why>".
A build or craft is read last by a fresh agent who sees what the owner would see: python tools/last_read.py. Its receipt names that read.
A failed check that is acceptable needs a reason too: --accept <finding id>="<why>".
Finishing stops while this copy is behind main in a tool or a rule. The last line printed is the receipt line: put it
beside the result. A result without one must be called unchecked.
Exit codes: 0 done, 1 a check failed (the receipt says so), 2 something is missing first.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent)]
import accounts  # noqa: E402
import blind  # noqa: E402
import build_place  # noqa: E402
import job_guide  # noqa: E402
import job_time  # noqa: E402
import builds  # noqa: E402
import characters  # noqa: E402
import datasets  # noqa: E402
import effort_review  # noqa: E402
import gaps  # noqa: E402
import job_watch  # noqa: E402
import last_read  # noqa: E402
import ledger  # noqa: E402
import outcomes  # noqa: E402
import owner_rules  # noqa: E402
import paths  # noqa: E402
import private_check  # noqa: E402
import receipt  # noqa: E402
import result_check  # noqa: E402
import runlog  # noqa: E402
import shared_records  # noqa: E402
import sources  # noqa: E402
import toolkit  # noqa: E402
from jobs import current, job_file, save_job  # noqa: E402,F401

ROOT = Path(__file__).resolve().parent.parent
# kind -> the read-only toolkit commands that prove a result of that kind (script: allowed first words, () for any).
# A new capability is a new row, or a new script in one.
PROOF: dict[str, dict[str, tuple[str, ...]]] = {
    "build": {},          # measured from the build file instead
    "craft": {"craft.py": ("find", "best", "show", "next", "batch"), "craft_rules.py": (), "mods.py": (), "money_route.py": ("show",)},
    "price": {"prices.py": ("show", "history", "diff", "age", "moves"), "listings.py": ("find", "value", "trends"), "sold.py": ("show",), "item_value.py": (),
              "exchange_feed.py": ("now",), "flips.py": (), "ask.py": ("get_market_history", "get_item_value"), "my_listings.py": ("show", "now", "item"),
              "trade_link.py": (), "trade_service.py": ("result",), "set_price.py": ()},
    "research": {"find.py": (), "check.py": (), "ask.py": (), "mechanic.py": (), "hideout.py": ("check", "show", "layouts"), "skill_test.py": (),
                 "blind_pick.py": ("show", "score"), "build_numbers.py": ("why", "slots", "compare", "table"), "top_gear.py": ("items", "lines", "rank"), "wearers.py": (),
                 "loot_filter.py": ("check", "show", "values", "diff"), "campaign_kit.py": ("show",)},
    "tool": {"tests/run.py": (), "check.py": (), "ask.py": (), "blind_pick.py": ("show", "score")},
}
FINISH = {"build": "\"<file.xml>\"", "craft": "\"<result in a line>\" --run \"<command>\"", "price": "\"<result in a line>\" --run \"<command>\"",
          "research": "\"<result in a line>\" --run \"<command>\"", "tool": "\"<what changed>\" --run 'tests/run.py --suite \"<suite>\"'"}
WRITES = ("--out", "-o", "--keep")      # options with which a command that otherwise reads writes a file
TOOK = re.compile(r"\b\d+(?:\.\d+)? s\b")   # how long a test run took differs every time
OWN = ("build", "craft")                 # kinds whose result is held against what the owner wants
CHOOSES = {"fair_compare.py"}            # their answer is one the owner acts on: which class, which build
DESIGNS = CHOOSES | {"quick_build.py", "tree_weights.py", "gear_search.py", "upgrades.py"}   # and outside a build job these are advice on one
WASTED = {"idle-passive", "poor-branch"}   # build_check.py's faults of a tree that make a class or a build look worse than it is
STEPS = {"started": "start the job, to see what is already known: python tools/task.py start {kind} \"<the job>\"",
         "saved": "say what would change a later build, craft, price or play: --saved <ids>, or --skip saved=\"<why nothing>\"",
         "method": "say what the shared search couldn't do, because your own scripts tried {evals:,} changes in PoB: "
                   "python tools/task.py own-method \"<tool>\" --limit \"<why>\"",
         "gaps": "say where the toolkit fell short: python tools/gaps.py tool <tool> --needed \"...\" --instead \"...\" --minutes <lost>, "
                 "or --gaps none if it never did",
         "last-read": "have it read as the owner would see it ({read}): python tools/last_read.py pack {kind} ... It isn't for the owner? --skip last-read=\"<why>\"",
         "place": "put the file where it is looked for: {place}. Where: python tools/build_place.py where \"<file>\". A trial build? --skip place=\"<why>\"",
         "interim": "this job chose between builds, or advises on one, and nobody else has looked at the trees behind it ({interim}): python tools/last_read.py pack interim \"<what they would do>\" "
                    "--show <file.xml> ... The owner heard nothing of it and won't? --skip interim=\"<why>\""}
LEFT = 6 * 3600       # seconds without a command after which a job nobody ended counts as left
RUN_SECONDS = 600
KEPT = 4000           # characters of a command's output kept in a receipt
MATCHES = 5           # matches start prints per list


class Missing(Exception):
    """Something the job needs before it can finish."""


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def pairs(texts: list[str], what: str) -> dict[str, str]:
    out = {}
    for text in texts:
        key, _, why = text.partition("=")
        if not key.strip() or not why.strip():
            raise Missing(f'{what} needs a reason: {what} {key or "<name>"}="<why>"')
        out[key.strip()] = why.strip()
    return out


def version() -> dict:
    """This copy's version, or Missing while it is behind main in something that can change the result."""
    v = toolkit.version(force=True)
    old = toolkit.outdated(v)
    if old:
        raise Missing(f"Not finished: main has newer {', '.join(old[:6])}. Run git merge {toolkit.MAIN}, then finish again, "
                      "so that the result comes from the current tools.")
    own = set((toolkit.git("diff", "--name-only", f"{toolkit.MAIN}...HEAD", "--", "tools", "harness") or "").splitlines())
    own |= {row[3:] for row in (toolkit.git("status", "--porcelain", "--", "tools", "harness") or "").splitlines()}
    return {"commit": v["commit"], "behind": v["behind"], "checked": v["checked"],
            "own_changes": sorted(x for x in own if not x.startswith(toolkit.QUIET))}


def known_ids(text: str) -> list[str]:
    """The ids given to --saved, each of which must exist here."""

    ids = [x for x in re.split(r"[\s,]+", text) if x]
    rows = {str(r.get("id")) for name in ledger.LEDGERS for r in ledger.rows(name, old=True)}
    from check import front_matter

    marks = {(front_matter(f) or {}).get("id") for d in ("research/raw", "research/sorted", "ledgers/postmortems", "ledgers/archetypes", "decisions", "projects/test-lab/protocols")
             for f in (ROOT / d).glob("*.md")}
    unknown = [x for x in ids if x not in rows and x not in marks and not (ROOT / "research" / "curated" / f"{x}.md").exists()]
    if unknown:
        raise Missing(f"--saved names what isn't in this copy: {', '.join(unknown)}. It takes ids of ledger rows, library pages, raw entries and decisions. A craft, a build or a price is saved by its own tool, "
                      "so it doesn't go here: when that is all there was, --skip saved=\"<its id> is saved with its own tool\"")
    return ids


# --- the job's own record ------------------------------------------------------
def ended(job: dict, outcome: str, end: float | None = None, why: str = "") -> dict:
    """The job with how it ended and where its time went. Without an end, that is the last thing in its log."""
    began = dt.datetime.fromisoformat(job["started"]).timestamp()
    end = max(began, end or runlog.last(job["id"]) or began)
    return {**job, "ended": dt.datetime.fromtimestamp(end, dt.timezone.utc).isoformat(timespec="seconds"), "outcome": outcome,
            "time": runlog.summary(job["id"], began, end), **({"why": why} if why else {})}


# --- start --------------------------------------------------------------------
def update() -> str:
    """Bring this copy up to main when it has no commits of its own. Git refuses if main changed a file edited here, so no edit is
    lost. Says what it did."""
    v = toolkit.version(force=True)
    if not v["behind"]:
        return toolkit.notice(v) or f"This copy is current ({v['commit']})."
    if toolkit.git("merge", "--ff-only", "--quiet", toolkit.MAIN) is not None:
        rules = " Its rules changed too: read CLAUDE.md again." if "CLAUDE.md" in v["rules"] else ""
        return f"Updated this copy: {v['behind']} commit(s) from main.{rules}"
    return toolkit.notice(v)


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower().replace("'", "")) if len(w) > 2}


def started_from(kind: str, job: str, blinded: bool) -> list[str]:
    """For a build or craft about a build the owner plays: the character, and how fresh what we know of it is."""
    if blinded or kind not in ("build", "craft"):
        return []
    return [f"{e['name']}: {characters.starting_point(e.get('cls', ''))[0]}" for e in builds.playing() if owner_rules.about(e["id"], job)]


def past_verdicts(job: str) -> list[str]:
    """What was said about this before: clashes with the job's words, then the verdicts on a build it names."""
    from harness import registry

    names = {str(r.get("build")) for name in ("verdicts", "combos") for r in ledger.rows(name)}
    about = {frozenset(words(n)): n for n in sorted(names) if words(n) and words(n) <= words(job)}
    out, seen = [], set()
    for ask in [{"pitch": job}, *({"build": n} for n in about.values())]:
        got = registry.run("get_verdicts", {**ask, "limit": MATCHES}, log=False)
        if got["status"] == "unavailable":
            return [got["error"]["message"]]
        out += [w["text"] for w in got.get("warnings", ()) if w["code"] == "partial_data" and w["text"] not in out]
        for m in (got["data"] or {}).get("matches", []):
            if m["id"] not in seen:
                seen.add(m["id"])
                about = m.get("subject") or m.get("claim") or ", ".join(m.get("pieces") or [])
                out.append(f"{m['id']} {m.get('verdict') or m.get('result') or ''}: {about.rstrip('.')}. {m.get('lesson') or m.get('why') or m.get('note') or ''}")
        if got.get("more"):
            out.append(f"more: python tools/ask.py get_verdicts --{next(iter(ask))} \"{next(iter(ask.values()))}\"")
    return out


def library(job: str) -> list[str]:
    import find

    return [f"{ref} [{tag}] {title}{f' > {head}' if head else ''}" for _, ref, title, head, _, _, _, tag in find.Index().search(job, MATCHES)]


def earlier(job: str) -> list[str]:
    """Receipts and jobs that share words with this one, newest first."""
    out: dict[str, None] = {}
    for one in _earlier(job):
        out[one] = None
        if len(out) == MATCHES:   # the rest needn't be read: there are thousands of files, in a slow shared folder
            break
    return list(out)


def _earlier(job: str) -> Iterator[str]:
    from harness.components import builds

    want = words(job)
    for text in in_batches(sorted(paths.private("jobs").glob("*.json"), reverse=True)):
        with contextlib.suppress(ValueError, KeyError):
            old = json.loads(text)
            if len(want & words(old["job"])) > 1:
                yield f"{old['started'][:10]} {old['job']}: " + (old.get("receipt") or (f"stopped, {old['why']}" if old.get("why") else "not finished"))
    for files in (lambda: sorted(paths.private("receipts").glob("*.json"), reverse=True),
                  lambda: [receipt.beside(f.path) for f in builds.all_files(builds.places()[0])]):   # only listed when it comes to that
        for text in in_batches(files()):
            with contextlib.suppress(ValueError, KeyError):
                body = receipt.parse(text)
                if len(want & words(body["subject"])) > 1:
                    yield receipt.line(body)


def in_batches(files: list[Path], size: int = 64) -> Iterator[str]:
    for i in range(0, len(files), size):
        yield from paths.texts(files[i:i + size]).values()


def known_gaps(kind: str) -> list[str]:
    """The costliest open gaps of the tools this kind of job uses."""
    page = (job_guide.JOBS / f"{kind}.md").read_text(encoding="utf-8")
    return [gaps.shown(g) for g in gaps.open_tool_gaps() if g["tool"].removesuffix(".py") in page][:MATCHES]


def keep_in(folder: str) -> None:
    """Remember where this copy keeps its private data, unless the environment already says."""
    path = Path(folder).expanduser()
    if not path.is_dir() or not path.is_absolute():
        raise Missing(f"--data must be a full path to a folder that exists, not {folder}")
    setting = ROOT / "local" / "paths.json"
    told = json.loads(setting.read_text(encoding="utf-8")) if setting.exists() else {}
    if told.get("data_dir") != str(path):
        setting.parent.mkdir(exist_ok=True)
        setting.write_text(json.dumps({**told, "data_dir": str(path)}, indent=2) + "\n", encoding="utf-8")


def fresh_prices(oldest: float = 12) -> str:
    """Reads the public price pages again when the mirror's saved price is this many hours old: every price in mirrors, and so the top items, hangs on it."""
    import prices
    row = prices.Book().rows.get("currency/mirror of kalandra")
    hours = row and (dt.datetime.now(dt.timezone.utc) - row["time"]).total_seconds() / 3600
    if hours is None or hours < oldest:   # none saved at all: a fresh copy, which reads prices when it is set up
        return ""
    try:
        done = subprocess.run([sys.executable, str(ROOT / "tools" / "prices_refresh.py")], capture_output=True, text=True, timeout=150).returncode == 0
    except subprocess.TimeoutExpired:
        done = False
    return (f"Read the currency and material prices again: they were {hours:.0f} hours old." if done else
            f"WARNING: the currency and material prices are {hours:.0f} hours old and could not be read again. Run python tools/prices_refresh.py before giving a price.")


def start(a) -> int:
    job = " ".join(a.job)
    if a.data:
        keep_in(a.data)
    private_check.switch_on()
    if not os.environ.get("POE2_UPDATED"):
        print(update(), flush=True)  # then run the updated tools, not the ones already loaded here
        return subprocess.run([sys.executable, __file__, "start", a.kind, job, "--account", a.account, *["--blind"] * a.blind], env={**os.environ, "POE2_UPDATED": "1"}).returncode
    import setup_toolkit
    if none := setup_toolkit.ensure_tables():
        raise Missing(f"Not started. {none}, then start again.")
    if old := datasets.old_tables():
        print(f"WARNING: main moved on, but this copy's game tables are from before: {', '.join(old)}. Run now: {datasets.renew()}")
    pob = prepare_pob() if a.kind == "build" else None
    if a.kind in ("price", "craft"):
        import browsed
        if said := browsed.collect():
            print(said)
        if said := fresh_prices():
            print(said)
    if said := shared_records.at_start():
        print(said)
    unended = current()
    if unended:
        print(f"note: the job \"{unended['job']}\" was never finished; this one takes its place. A job with nothing to finish ends with "
              "python tools/task.py stop \"<why>\" (a build job adds --told).")
        if not unended.get("outcome"):
            save_job(ended(unended, "replaced"))
    print("\n" + job_guide.toolkit_prompt(a.kind))
    began = dt.datetime.now(dt.timezone.utc)
    row = {"id": f"{began:%Y%m%d-%H%M%S}-{os.getpid() % 10000:04d}", "kind": a.kind, "job": job, "started": began.isoformat(timespec="seconds"),
           "commit": toolkit.git("rev-parse", "--short", "HEAD"), "account": a.account, "own_methods": [], "finished": None, "receipt": None,
           "told": ["idea"]}
    if a.blind and not (who := blind.names(job)):
        raise Missing("Not started. A blind job names the skill it is about, as the game spells it.")
    if a.blind:
        row["blind"] = who
        blind.NOW = tuple(who)
        save_job(row)                  # so that what is read from here on is kept back too
        runlog.CURRENT.parent.mkdir(exist_ok=True)
        runlog.CURRENT.write_text(json.dumps({"id": row["id"], "account": a.account, "kind": a.kind}), encoding="utf-8")
    beside = ThreadPoolExecutor(3)   # these mostly wait for the shared folder, so they wait together
    done, found, before = beside.submit(earlier, job), beside.submit(library, job), beside.submit(runlog.measured_before, words(job), words)
    verdicts, gaps_known = past_verdicts(job), known_gaps(a.kind)   # both read the records database: one after the other
    tricks = ledger.tricks(*ledger.named_in(job), leave_out=" ".join(verdicts)) if a.kind == "build" and not a.blind else []
    done = done.result()   # before this job is saved, or it finds itself
    if a.blind:
        done, verdicts = [], []
        print(f"\nBLIND JOB about {', '.join(row['blind'])}: what players and earlier jobs did with it is kept back, here and in the tools (tools/blind.py). "
              "Don't open the ladder, guides or old reports of it by hand; if you do see any, say so with the result.")
    save_job(row)
    runlog.CURRENT.parent.mkdir(exist_ok=True)
    runlog.CURRENT.write_text(json.dumps({"id": row["id"], "account": a.account, "kind": a.kind}), encoding="utf-8")
    for title, rows, none in (
            ("Past verdicts and checked combinations", verdicts, "none share its words. That is not approval."),
            ("Saved tricks and pairings with its skills, items or ascendancy (try them, trust none that isn't proven)", tricks, ""),
            ("Library (open one: python tools/find.py --open <ref>)", found.result(), "nothing fits. Try the game's own terms first."),
            ("Earlier results", done, "none saved here."),
            ("What we said beside what really happened (each case: python tools/outcomes.py)", [] if a.blind else outcomes.at_start(a.kind), ""),
            ("Measured in earlier jobs (a number, not a verdict)", [] if a.blind else before.result(), ""),
            ("What the owner wants of a finished build, at least (build_check.py holds it against each)", owner_rules.wanted(job) if a.kind == "build" else [], ""),
            ("What the owner has said about such work (their words: python tools/owner_rules.py list --said)", owner_rules.at_start(a.kind, job), ""),
            ("The character who plays it: start from its level, tree and gear, and replace only what is worth its price", started_from(a.kind, job, a.blind), ""),
            ("Known tool gaps (report one again if it costs you time too)", gaps_known, "")):
        if rows or none:
            print(f"\n## {title}\n" + ("\n".join(f"- {shorten(r)}" for r in rows) or none))
    if a.kind == "build":
        import engine
        import gem_page
        import skill_brief
        import tree_path

        for name in gem_page.skills_in(job)[:2]:
            print("\n" + skill_brief.brief(name))
            if tree_path.here():
                print("\n".join(["\n## The engine of " + name + f" (every piece with its text: python tools/engine.py \"{name}\")", *engine.made(name), *engine.table(name)]))
    print("\n" + job_guide.job_prompt(a.kind))
    if pob:
        said = pob.communicate()[0].strip()
        print("\nPath of Building is set up here: no need to run setup." if pob.returncode == 0 else
              f"\nPath of Building could not be set up ({said[-200:]}): python tools/pob_headless.py setup")
    if paths.data_dir() == ROOT / "workspace":
        print("\nnote: this job's log, gaps and result stay in this copy's workspace/ folder, and are gone when the copy is. To keep them "
              "for later jobs, start with --data <a folder that lasts> once (governance/setup.md).")
    if a.account == accounts.MAIN and accounts.second():
        print("\nThe owner has two accounts. This job counts main's gear as owned; one for the other starts with --account crafting-alt (tools/accounts.py).")
    if a.account != accounts.MAIN:
        print(f"\nThis job is for the owner's {a.account}: only that account's own gear counts as owned (tools/accounts.py).")
    if a.kind in OWN and (said := shared_records.warning()):
        print("\n" + said)
    print(f"\nStarted job {row['id']}.\nAs you work, file each tool that is wrong, slow, missing or crashes, when it happens: "
          "python tools/gaps.py tool <tool> --needed \"...\" --instead \"...\" --minutes <lost>\n"
          f"Before you give the result: python tools/task.py finish {a.kind} {FINISH[a.kind]} --saved <ids, or --skip saved=\"<why nothing>\">"
          " [--gaps none, only if no tool fell short] [--web none, only if no web page or search was visited; else gaps.py log first]")
    return 0


def prompt(a) -> int:
    """The prompts of a job without starting one: for an agent who does a part of it, or whose memory was shortened."""
    print(job_guide.toolkit_prompt(a.kind) + "\n\n" + job_guide.job_prompt(a.kind))
    if a.kind in job_guide.PAGES and (job := current()) and job["kind"] == a.kind:
        for step in job.get("told", [])[1:]:
            print("\n" + job_guide.part(a.kind, step))
    return 0


def prepare_pob() -> subprocess.Popen | None:
    """Set PoB up beside the rest of the start, in a copy that doesn't have it: every build job needs it."""
    import pob_headless

    if os.environ.get("POE2_POB_SETUP") == "0" or pob_headless.LUAJIT.exists() and pob_headless.POB.exists():
        return None
    return subprocess.Popen([sys.executable, str(ROOT / "tools/pob_headless.py"), "setup"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", env={**os.environ, "POE2_VERSION_CHECK": "0"})


def shorten(text: str, most: int = 260) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= most else text[:most].rsplit(" ", 1)[0] + " ..."


def own_method(a) -> int:
    job = current()
    if not job:
        raise Missing("no job is open here: python tools/task.py start <kind> \"<the job>\"")
    if bool(a.mine) != bool(a.tool):
        raise Missing("give both results, --mine and --tool, or neither")
    job["own_methods"].append({"tool": a.looked_at, "limit": a.limit, "mine": a.mine, "theirs": a.tool, "at": now()})
    save_job(job)
    gap = gaps.report_tool(a.looked_at, a.limit, "own method" + (f": {a.mine}, against the tool's {a.tool}" if a.mine else ""), a.minutes, job["id"])
    print(f"Recorded, and filed as tool gap {gap['id']}. It goes on the receipt, and later jobs of this kind will see the limit."
          + ("" if a.mine else " If you can, compare both on the same starting point: --mine, --tool."))
    return 0


# --- proof ------------------------------------------------------------------
def is_build(text: str) -> bool:
    """Whether this names a build file that exists. A result in a line is too long for a file name, which some systems call an error."""
    try:
        return text.lower().endswith((".xml", ".build")) and Path(text).expanduser().is_file()
    except OSError:
        return False


def planner_source(file: Path) -> list[dict]:
    """What is wrong with the PoB file an in-game file was made from: its numbers are only on that one's receipt."""
    import ingame_build

    name = ingame_build.base_name(file).lower()
    beside = [f for f in sorted(file.parent.glob("*.xml")) if ingame_build.base_name(f).lower() == name]
    found = {"id": "pob-file", "loadout": "", "level": "fail", "evidence": "the files beside it"}
    if not beside:
        return [{**found, "level": "warn", "what": f"no PoB file of {name} beside it, so its damage and defences are unchecked"}]
    bad = [f"{f.name}: {why}" for f in beside if (why := receipt.problem(f))]
    return [] if len(bad) < len(beside) else [{**found, "what": f"no PoB file beside it has a valid receipt ({'; '.join(bad)})"}]


def check_build(file: Path) -> dict:
    """{"loadouts": [...], "findings": [...]} for a build: its numbers and what is wrong with it."""
    if file.suffix.lower() == ".build":
        import build_check
        got, why = build_check.check(file), receipt.reasons(file)
        return {**got, "findings": got["findings"] + [{**f, "reason": why.get(f["id"], "")} for f in planner_source(file)]}
    try:
        import build_check
    except ImportError:
        return basic_check(file)
    return build_check.check(file, reuse=True)     # only loadouts that changed since their last check are measured again


def basic_check(file: Path) -> dict:
    """Until tools/build_check.py is here: the three older checkers, and PoB's numbers for every loadout."""
    import affix_check
    import obtainable
    import support_check
    from pob_headless import Pob

    findings = []

    def found(name: str, level: str, loadouts, what: str) -> None:
        subject = re.sub(r"[^a-z0-9]+", "-", what.lower()).strip("-")[:60]  # the same on every run, so a reason keeps fitting
        findings.append({"id": f"{name}-{subject}", "loadout": ", ".join(sorted(loadouts)),
                         "level": "fail" if level == "FAIL" else "warn", "what": what, "evidence": f"tools/{name}.py"})

    for (level, kind, thing, why), where in sorted(obtainable.check_file(file).items()):
        found("obtainable", level, where, f"{kind} {thing}: {why}")
    for (level, thing, why), where in sorted(affix_check.check_xml(file).items()):
        found("affix_check", level, where, f"{thing}: {why}")
    for f in support_check.check(file, *support_check.load(support_check.DEFAULT_SRC)):
        found("support_check", "FAIL", [f["loadout"]], f"{f['support']} on {f['skill']} does nothing ({', '.join(f['blocked'])})")
    loadouts = []
    with Pob() as pob:
        first = pob.load(file)
        for name in pob.loadouts() or [""]:
            got = pob.loadout(name) if name else first
            loadouts.append({"loadout": name or "the only one", "level": got["context"]["level"],
                             **{k: round(v, 2) for k, v in got["base"].items() if isinstance(v, (int, float))}})
    findings.append({"id": "not-run", "loadout": "", "level": "info", "evidence": "tools/build_check.py is not here",
                     "what": "mana over a fight, boss time and chaos survival were not checked"})
    return {"loadouts": loadouts, "findings": findings}


def run_again(kind: str, command: str) -> dict:
    """Run one allowed toolkit command. It may only read."""
    words = shlex.split(command)
    while words and words[0] in ("python", "python3"):
        words = words[1:]
    script = "" if not words else "tests/run.py" if Path(words[0]).as_posix().removeprefix("tools/") == "tests/run.py" else Path(words[0]).name
    allowed = PROOF[kind]
    if script not in allowed or allowed[script] and words[1:2] and words[1] not in allowed[script] or allowed.get(script) and not words[1:]:
        shown = "; ".join(f"{s} {'|'.join(v)}".strip() for s, v in allowed.items())
        raise Missing(f"--run {command!r} can't prove a {kind} result. These can: {shown}")
    if writes := [w for w in words[1:] if w.split("=")[0] in WRITES]:
        raise Missing(f"--run {command!r} would write a file ({writes[0]}). Leave that out: a proof only reads")
    done = subprocess.run([sys.executable, str(ROOT / "tools" / script), *words[1:]], cwd=ROOT, stdin=subprocess.DEVNULL, env={**os.environ, "POE2_PROOF": "1"},
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=RUN_SECONDS)
    out = done.stdout.strip()
    return {"command": shlex.join([script, *words[1:]]), "exit": done.returncode, "whole": out,
            "output": out if len(out) <= KEPT else out[:KEPT // 2] + "\n[cut here]\n" + out[-KEPT // 2:]}


def web_visits(job: dict | None, none: bool, excused: dict[str, str]) -> tuple[dict | None, str]:
    """(what the receipt says about the job's web visits, what is missing before it can finish)."""
    if not job:
        return None, ""
    seen = runlog.seen(job["id"])
    logs = [r for g in gaps.web_gaps().values() for r in g["lookups"] if r.get("by") == job["id"]]
    kept = {"watched": "watching" in seen, "seen": job_watch.lookups(seen.get("web", [])), "logged": sorted({r["id"] for r in logs}), "excused": excused,
            "archive": len(seen.get("archive", []))}
    how = "python tools/gaps.py log G-<slug> --what \"...\" --source <address> --had <missing|incomplete|stale|not-used>"
    left = [n for n in job_watch.unlogged(seen.get("web", []), [f"{r['source']} {r['what']}" for r in logs]) if n not in excused]
    if left:
        return kept, f"log the web visits to {', '.join(left)}: {how}. No visit, or not for game data? --no-visit <name>=\"<why>\""
    if not kept["watched"] and not logs and not none:
        return kept, f"nothing watched this job's calls, so log its web visits (browser and searches too): {how}. If there were none: --web none"
    return kept, ""


FATE = {"tool": "it is a tool of the toolkit now", "gap": "filed as a gap: what the toolkit lacked", "once": "for this one use", "other": "somebody else's, found in a folder this job shares"}
SKIPPED = {"node_modules", "site-packages", "__pycache__", ".git", "vendor"}


def own_scripts(job: dict, spent: dict, file: Path | None = None) -> list[str]:
    """Scripts written during this job: those that ran PoB, and new ones in the temporary folder, in this copy and beside the build. The private folder is
    shared with other jobs, so one there is only seen when it ran PoB or stands beside the build."""
    since, found = dt.datetime.fromisoformat(job["started"]).timestamp(), {Path(s).name for s in spent["own_scripts"]}
    for row in (toolkit.git("status", "--porcelain", "-uall") or "").splitlines():
        if row.startswith("??") and row.endswith(".py") and not row[3:].startswith("tools/"):
            found.add(Path(row[3:]).name)
    places = [] if toolkit.switched_off() else [Path(tempfile.gettempdir())]
    for place in [*places, *([file.parent] if file else [])]:
        for at, folders, names in os.walk(place):
            deep = len(Path(at).relative_to(place).parts)
            folders[:] = [] if deep > 4 else [f for f in folders if f not in SKIPPED and not (Path(at) / f / ".git").exists()]
            for n in names:
                with contextlib.suppress(OSError):
                    if n.endswith((".py", ".js", ".mjs", ".lua")) and (Path(at) / n).stat().st_mtime >= since:
                        found.add(n)
    return sorted(found - {"-", "-c", ""})


def fates(texts: list[str]) -> dict[str, str]:
    """--script <name>=<tool|gap|once>: <what>, checked."""
    out = pairs(texts, "--script")
    if bad := [n for n, w in out.items() if w.partition(":")[0].strip() not in FATE or not w.partition(":")[2].strip()]:
        raise Missing(f"--script {bad[0]}=\"tool: <which>\", \"gap: <its id>\", \"once: <why no later job needs it>\" or \"other: <whose>\"")
    return out


# --- commands ----------------------------------------------------------------
def builds_in(commands: list[str]) -> list[Path]:
    """The build files these commands name, also as <file>::<loadout>."""
    words = [w.partition("::")[0] for c in commands for w in shlex.split(c)]
    return list(dict.fromkeys(Path(w).expanduser() for w in words if w.lower().endswith(".xml") and is_build(w)))


def unlooked(a, job: dict | None) -> str:
    """Why an answer about builds still needs a fresh reader who sees their trees: empty when it doesn't. A class was once recommended on a tree copied from the other class, and only the owner saw it."""
    if a.kind == "tool":
        return ""
    files = builds_in(a.run) if any(re.search(r"build_numbers\.py compare|fair_compare\.py", c) for c in a.run) else []
    if files:
        return "; ".join(last_read.interim(files)[1])
    ran = {r.get("tool") for r in runlog.rows(job["id"]) if r.get("kind") == "run" and not r.get("exit")} if job else set()
    if not (used := ran & (CHOOSES if a.kind == "build" else DESIGNS)) or last_read.passed_in(job["id"]):
        return ""
    return f"it ran {', '.join(sorted(used))}"


def interim(a) -> int:
    """An answer the owner acts on before the build is finished: a passed read of every file it rests on, and nothing in them that no character could have."""
    import fair_compare
    if a.kind != "build":
        raise Missing("--interim is for build: task.py finish build <file.xml> [<file.xml> ...] --interim \"<what they would do>\"")
    if gone := [f for f in a.subject if not is_build(f)]:
        raise Missing(f"no build file: {', '.join(gone)}. Give each .xml it rests on in quotes")
    files = [Path(f).expanduser() for f in a.subject]
    reads, unread = last_read.interim(files)
    if unread:
        raise Missing("Before the owner hears it: a fresh agent looks at every tree and at the reply. " + "; ".join(unread)
                      + "\n  python tools/last_read.py pack interim \"" + a.interim + "\" " + " ".join(f"--show \"{f}\"" for f in files) + " --asked \"<their words>\" --message <the reply>")
    accepted, found, loadouts, open_ = pairs(a.accept, "--accept"), [], [], 0
    for f in files:
        got = check_build(f)
        loadouts += [{**x, "loadout": f"{f.stem}: {x['loadout']}"} for x in got["loadouts"]]
        for x in got["findings"]:
            if x["level"] == "fail" and not x.get("reason"):
                if x["id"].split("@")[0].split(":")[0] in fair_compare.VOID | WASTED:
                    found.append({**x, "loadout": f"{f.stem}: {x['loadout']}", "reason": accepted.get(x["id"], "")})
                else:
                    open_ += 1
    job = current()
    body = {"format": receipt.FORMAT, "id": "", "kind": "interim", "subject": a.interim, "made": now(), "toolkit": version(), "pob": receipt.pob_pin(), "loadouts": loadouts, "findings": found,
            "runs": [], "saved": [], "skipped": {}, "gaps": [], "no_gap": {}, "scripts": {}, "web": None, "files": [{"name": paths.shown(f), "then": receipt.fingerprint(f)} for f in files],
            "read": {"id": ", ".join(r["id"] for r in reads), "reader": ", ".join(r["reader"] for r in reads), "kept": [k for r in reads for k in r["kept"]]}, "unfinished": open_,
            "job": {k: job[k] for k in ("id", "job", "started")} if job else None}
    body["ok"] = not receipt.open_failures(body)
    path = paths.private("receipts", f"{dt.date.today()}-{receipt.seal(body)}.json")
    receipt.save(path, body)
    report(body)
    print(f"Saved: {paths.shown(path)}\n{receipt.line(body)}\nThe job stays open: finish the build, or stop it.")
    return 0 if body["ok"] else 1


def finish(a, argv: list[str]) -> int:
    if not os.environ.get("POE2_UPDATED") and toolkit.outdated(toolkit.version(force=True)):
        print(update(), flush=True)  # main moves many times a day; when nothing here can be lost, don't make the agent merge
        return subprocess.run([sys.executable, __file__, *argv], env={**os.environ, "POE2_UPDATED": "1"}).returncode
    if a.interim:
        return interim(a)
    skipped = pairs(a.skip, "--skip")
    unknown = set(skipped) - set(STEPS)
    if unknown:
        raise Missing(f"no step is called {', '.join(sorted(unknown))}; the steps are {', '.join(STEPS)}")
    # Everything that is wrong is said at once: each round of finishing costs a minute.
    wrong, saved, text = [], [], " ".join(a.subject)
    pages = [p.removesuffix(".md").removeprefix("research/curated/") for p in a.subject]
    if a.kind == "research" and a.run and any(" " in p for p in pages):
        pages = []   # a result in a line, like a craft's: its commands show it
    for ids in (a.saved, ",".join(pages) if a.kind == "research" and pages else None):
        try:
            known = known_ids(ids) if ids else []
            saved = saved or (known if ids == a.saved else [])
        except Missing as e:
            wrong.append(str(e) if ids == a.saved else f"no library page is called {ids!r}. For a result without a page: finish research \"<result in a line>\" --run \"<command that shows it>\"")
    if a.kind == "build" and not is_build(text):
        wrong.append(f"{shorten(text, 100)} is not a PoB build file (.xml) or an in-game file (.build)")
    if a.kind not in ("build", "research") and not a.run:
        wrong.append(f"a {a.kind} result needs the command that shows it: --run \"<command>\"")
    if a.kind == "tool" and a.run and not any("tests/run.py" in r for r in a.run):
        wrong.append("a tool result needs the tests of what changed: --run 'tests/run.py --suite \"<suite>\"' (names: tests/run.py --list)")
    if a.no_price and a.kind != "price":
        wrong.append("--no-price is for price jobs")
    subject = Path(" ".join(a.subject)).name if a.kind == "build" else " ".join(a.subject)
    job = current(subject)
    judged = a.kind == "research" and any("build_numbers.py compare" in r for r in a.run)
    if job and job["kind"] != a.kind and not (judged and job["kind"] == "build"):
        job = None
    spent = runlog.summary(job["id"], dt.datetime.fromisoformat(job["started"]).timestamp(), time.time()) if job else None
    evals = spent["own_evals"] if spent else 0
    done = {"saved": bool(a.saved), "started": bool(job), "method": evals < runlog.SEARCH or bool(job["own_methods"])}
    filed = [g for g in gaps.tool_gaps().values() if any(r["job"] == job["id"] for r in g["reports"])] if job else []
    fine = pairs(a.no_gap, "--no-gap")
    done["gaps"] = bool(filed) or a.gaps == "none"
    read, unread = None, ""
    if a.kind in last_read.KINDS and "last-read" not in skipped and not wrong:
        read, unread = last_read.standing(a.kind, Path(text).expanduser() if a.kind == "build" else None, job and job["id"])
    done["last-read"] = not unread
    unseen = unlooked(a, job) if "interim" not in skipped and not wrong else ""
    done["interim"] = not unseen
    lost = build_place.wrong(Path(text).expanduser()) if a.kind == "build" and not wrong and "place" not in skipped else ""
    done["place"] = not lost
    missing = wrong + [STEPS[s].format(place=lost, kind=a.kind, evals=evals, read=unread, interim=unseen) for s in STEPS if s not in skipped and not done[s]]
    covered = {g["tool"] for g in filed} | {gaps.tool_name(t) for t in fine}
    missing += [f"{tool}: {why}. File a gap for it (python tools/gaps.py tool {tool} ...), or --no-gap {tool}=\"<why it was fine>\""
                for tool, why in (runlog.fell_short(job["id"]) if job and "gaps" not in skipped else {}).items() if tool not in covered]
    scripts = fates(a.script)
    if job and "*" not in scripts and (loose := [s for s in own_scripts(job, spent, Path(text).expanduser() if a.kind == "build" and is_build(text) else None) if s not in scripts]):
        missing.append(f"say what became of {len(loose)} script{'s' * (len(loose) > 1)} written during this job ({', '.join(loose[:8])}{' ...' if len(loose) > 8 else ''}). Would a later job need one? Then build it into the "
                       "tool it belongs to, or file the gap. --script <name>=\"tool: <which>\", \"gap: <its id>\", \"once: <why>\" or, when you didn't write it, \"other: <whose>\"; * is all of them")
    web, unlogged = web_visits(job, a.web == "none", pairs(a.no_visit, "--no-visit"))
    missing += [unlogged] if unlogged else []
    if missing:
        raise Missing("Before finishing:\n  " + "\n  ".join(missing))
    body = {"format": receipt.FORMAT, "id": "", "kind": a.kind, "subject": "", "made": now(), "toolkit": version(),
            "pob": receipt.pob_pin(), "loadouts": [], "findings": [], "runs": [], "saved": saved, "skipped": skipped, "ok": False,
            "unheld": shared_records.missing() if a.kind in OWN else [], "gaps": [g["id"] for g in filed], "no_gap": fine, "scripts": scripts, "web": web, "read": read,
            "job": {k: job[k] for k in ("id", "job", "started", "own_methods")} | {"deep_dives": job.get("deep_dives", []), "time": spent} if job else None}
    if a.kind == "build":
        file = Path(" ".join(a.subject)).expanduser()
        accepted = pairs(a.accept, "--accept")
        if accepted:
            merged = {**receipt.reasons(file), **accepted}
            receipt.reasons_file(file).write_text(json.dumps(merged, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        got, why = check_build(file), receipt.reasons(file)
        stale = set(why) - sources.explain(got["findings"], why)
        if stale:
            print(f"note: reasons no finding needs any more: {', '.join(sorted(stale))}", file=sys.stderr)
        body |= {"subject": file.name, "fingerprint": receipt.fingerprint(file), "loadouts": got["loadouts"], "findings": got["findings"]}
        path = receipt.beside(file)
    else:
        runs = list(a.run)
        if a.kind == "research":
            runs = ["check.py", *(f"find.py --open {p}" for p in pages), *runs]
        if a.kind == "tool":
            runs = ["check.py", *(r for r in runs if Path(r.split()[-1]).name != "check.py")]
        body |= {"subject": " ".join(a.subject), "runs": [run_again(a.kind, r) for r in runs]}
        if a.kind == "craft":
            body["unproven"] = result_check.unproven(body["subject"], body["runs"], job["own_methods"] if job else [])
        if a.kind == "price" and (why := result_check.unpriced(body["subject"], body["runs"], a.no_price)):
            raise Missing(f"Before finishing:\n  {why}")
        if a.no_price:
            body["no_price"] = True
        body["findings"] = [{"id": f"run-{i}", "loadout": "", "level": "fail", "what": f"{r['command']} ended with {r['exit']}",
                             "evidence": r["output"][-300:]} for i, r in enumerate(body["runs"], 1) if r["exit"]]
        body["findings"] += result_check.findings(a.kind, body["subject"], body["runs"], pairs(a.accept, "--accept"), a.no_price, body.get("unproven", ""))
        for r in body["runs"]:
            del r["whole"]
        path = None
    body["ok"] = not receipt.open_failures(body)
    if path is None:
        path = paths.private("receipts", f"{dt.date.today()}-{receipt.seal(body)}.json")
    receipt.save(path, body)
    if a.kind == "build" and body["ok"]:
        import shopping_list
        if lists := shopping_list.now_checked(path.parent):
            print(f"{', '.join(lists)}: no longer says that the build hasn't been checked")
    if job:
        save_job({**job, "subject": subject, "finished": body["made"] if body["ok"] else None, "receipt": receipt.line(body),
                  "ended": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "outcome": "finished" if body["ok"] else "check failed", "time": spent})
        runlog.copy(job["id"], force=True)
    report(body)
    if spent:
        print(f"Time: {runlog.told(spent)}")
    print(f"Saved: {paths.shown(path)}")
    if lean := sources.leans_on(body["findings"]):
        print("CONDITIONAL. Say so beside the result. Without proof it rests on:")
        for f in lean:
            print(f"  {f['id'].split('@')[0]}{' [' + f['loadout'] + ']' if f['loadout'] else ''}: without it {sources.amount(f.get('rests'))}")
    if a.kind == "build" and file.suffix.lower() == ".xml":
        show_build(file, body)
        with contextlib.suppress(Exception, SystemExit):
            print(f"Copies for the owner's computer go here and nowhere else:\n{build_place.where(str(file))}")
    if a.kind != "build" and (bad := receipt.open_failures(body)):
        print(f"Mend it and finish again. Is one no fault here, as for a practice craft or a sum of your own? --accept {bad[0]}=\"<why>\": the receipt keeps it.")
    if body.get("unproven"):
        print(f"NUMBERS UNCHECKED: {body['unproven']}. Say so beside the result. To check them, name craft.py's own run of this craft: --run \"craft.py show <id>\".")
    print(receipt.line(body))
    if a.kind == "build" and job and (said := effort_review.asks(job["id"])):
        print(said)
    return 0 if body["ok"] else 1


TOLD = ("a build job says what the owner already heard from it: --told nothing, or --told \"<what they were told>\" --best <the build file it rests on>, "
        "which is then checked")
NO_BUILD = ("what the owner was told rests on no build file, so nothing can check it, and advice on gear, gems or levels is a build too. Either make it one "
            "and finish that (task.py finish build <file>), or name the file it rests on with --best. Neither: tell the owner it is withdrawn, then --told nothing")


def stop(a) -> int:
    job = current()
    if not job:
        raise Missing("no job is open here")
    if a.best and not is_build(a.best):
        raise Missing(f"no build file is at {a.best}")
    told, fails = " ".join(a.why), []
    if job["kind"] == "build":   # a stop is a verdict, and some that nobody else read were wrong
        if not (a.best and a.read_by) and (words := job_guide.tell("build", "stop")):
            raise Missing(f"Not stopped yet. Read this once, then run it again, with --best <file> and --read-by <who> where you have them:\n\n{words}")
        heard = (a.told or "").strip()
        if not heard or heard.lower() != "nothing" and not a.best:
            raise Missing(NO_BUILD if heard else TOLD)
        told += f" The owner was told: {heard.rstrip('.')}. Best version tried: {a.best or 'none named'}. Read by: {a.read_by or 'nobody else'}."
        if heard.lower() != "nothing":
            file = Path(a.best).expanduser()
            if unread := last_read.interim([file])[1]:
                raise Missing(f"what the owner was told needs a fresh reader who looks at its tree first ({'; '.join(unread)}): python tools/last_read.py pack interim \"{heard}\" --show \"{file}\" ... "
                              "Or tell the owner that it is withdrawn, then --told nothing")
            why = receipt.reasons(file)
            fails = [f for f in check_build(file)["findings"] if f["level"] == "fail" and not (f.get("reason") or why.get(f["id"]))]
            told += f" Its checks: {len(fails)} failed{': ' + ', '.join(sorted({f['id'].split('@')[0] for f in fails})) if fails else ''}."
    job = ended(job, "stopped", time.time(), told)
    save_job(job)
    runlog.copy(job["id"], force=True)
    print(f"Stopped job {job['id']}. Time: {runlog.told(job['time'])}\nIt has no receipt: what came of it is unchecked.")
    if fails:
        print(f"{len(fails)} checks failed on what the owner was told about. Tell them so, or take it back:")
        for f in fails[:12]:
            print(f"  {f['id'].split('@')[0]}{' [' + f['loadout'] + ']' if f.get('loadout') else ''}: {shorten(f['what'], 160)}")
    if job["kind"] == "build" and not (a.best and a.read_by):
        print("On the record: " + " and ".join([*["no best version was named (--best <file>)"] * (not a.best), *["nobody else read this stop (--read-by <who>)"] * (not a.read_by)]) + ".")
    return 0


def timed(job: dict) -> dict | None:
    """A saved job with its time, worked out from its log and kept when nobody ended it; None while it may still be going on."""
    if job.get("time"):
        return job
    end = None
    if job.get("finished"):
        end = dt.datetime.strptime(job["finished"], "%Y-%m-%d %H:%M UTC").replace(tzinfo=dt.timezone.utc).timestamp() + 59
    elif time.time() - (runlog.last(job["id"]) or dt.datetime.fromisoformat(job["started"]).timestamp()) < LEFT:
        return None
    job = ended(job, "finished" if end else "check failed" if job.get("receipt") else "left", end)
    save_job(job)
    return job


def reviewing(a) -> int:
    """Marks the start or end of somebody's review in the log, which is all it does: without it the time counts as the agent's own (tools/job_time.py)."""
    if not current():
        raise Missing("no job is open here")
    print(f"{a.who}: {'out' if a.cmd == 'reviewing' else 'back'}." + (" When they answer: python tools/task.py reviewed \"" + a.who + "\"" if a.cmd == "reviewing" else ""))
    return 0


def split_times(a) -> int:
    jobs, near = job_time.of(a.split, a.days, a.kind or "build")
    if not jobs:
        raise Missing(f"no {a.kind or 'build'} job of the last {a.days:g} days has these words or ids")
    print("\n".join(f"{j['id']} ({j.get('outcome') or 'still open'}): {shorten(j['job'], 140)}" for j in jobs))
    print("\n".join(["", *job_time.commands(jobs)]) if a.commands else "\n" + job_time.told(job_time.split(jobs), a.top))
    if near:
        print("Not counted, though they share many words: " + "; ".join(f"{j['id']} {shorten(j['job'], 60)}" for j in near[:5]))
    return 0


def times(a) -> int:
    if a.split:
        return split_times(a)
    since = f"{dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=a.days):%Y%m%d-%H%M%S}"
    import records
    saved = [j for j in records.rows("jobs", **({"kind": a.kind} if a.kind else {})) if j["id"] >= since]
    with ThreadPoolExecutor(8) as pool:   # one that nobody ended gets its time from its log
        jobs = list(pool.map(timed, saved))
    done = [j for j in jobs if j]
    if not done:
        print(f"No {a.kind + ' ' if a.kind else ''}job ended in the last {a.days:g} days.")
        return 0
    hours = lambda rows, key="minutes": sum(j["time"].get(key) or 0 for j in rows) / 60
    print(f"{len(done)} {a.kind + ' ' if a.kind else ''}jobs in {a.days:g} days, {hours(done):.1f} h from start to end, {hours(done, 'commands'):.1f} h of it in commands"
          + (f". {len(jobs) - len(done)} may still be going on and are left out." if len(done) < len(jobs) else "."))
    for how in ("finished", "check failed", "stopped", "replaced", "left"):
        if rows := [j for j in done if j["outcome"] == how]:
            print(f"  {how}: {len(rows)}, {hours(rows):.1f} h, {hours(rows, 'commands'):.1f} h in commands")
    tools: dict[str, float] = {"own PoB scripts": 60 * sum(j["time"].get("own_minutes") or 0 for j in done)}
    for j in done:
        for name, seconds in j["time"]["tools"].items():
            tools[name] = tools.get(name, 0) + seconds
    print("Most time in (each counted in full, also side by side):")
    for name, seconds in sorted(tools.items(), key=lambda x: -x[1])[:a.top]:
        if seconds >= 60:
            print(f"  {name}: {seconds / 60:,.0f} min")
    print("Longest jobs:")
    for j in sorted(done, key=lambda j: -j["time"]["minutes"])[:a.top]:
        print(f"  {j['time']['minutes']:,.0f} min ({j['time']['commands']:,.0f} in commands), {j['outcome']}: {shorten(j['job'], 100)}")
    return 0


def show_build(file: Path, body: dict) -> None:
    """Saves the check's numbers and writes the owner's builds page. The check is done by now, so nothing here may fail it."""
    try:
        import builds
        if kept := builds.keep(file, body):
            print(f"Numbers saved on the build {kept}: python tools/builds.py show {kept}")
        import build_data
        if done := build_data.refresh(file):
            print(f"On the builds page: {', '.join(done)}")
    except (Exception, SystemExit) as e:  # noqa: BLE001
        print(f"note: the numbers or the builds page may still be the old ones ({type(e).__name__}: {e}). Run: python tools/build_data.py", file=sys.stderr)


def report(body: dict) -> None:
    for x in body["loadouts"]:
        numbers = [f"{k.replace('_', ' ')} {v:,.0f}" for k in ("dps", "ehp", "chaos_res") if isinstance(v := x.get(k), (int, float))]
        print(f"{x['loadout']}: {', '.join(numbers)}")
    for f in body["findings"]:
        mark = "accepted" if f.get("reason") else f["level"].upper()
        print(f"  {mark} {f['id']}{' [' + f['loadout'] + ']' if f['loadout'] else ''}: {f['what']}" + (f" (reason: {f['reason']})" if f.get("reason") else ""))


def verify(a) -> int:
    given = Path(a.file).expanduser()
    path = given if given.name.endswith(".json") else receipt.beside(given)
    if not path.is_file():
        raise Missing(f"no receipt at {path}")
    try:
        body = receipt.read(path)
    except ValueError as e:
        raise Missing(f"{path.name} can't be used: {e}") from None
    bad = []
    if body["kind"] == "build":
        file = path.with_name(path.name.removesuffix(".receipt.json"))
        if why := receipt.problem(file):
            bad.append(why)
        got, was = check_build(file), {x["loadout"]: x for x in body["loadouts"]}   # a receipt from before played_out was measured isn't wrong for it
        bad += receipt.differences(was, {x["loadout"]: {k: v for k, v in x.items() if k != "played_out" or k in was.get(x["loadout"], x)} for x in got["loadouts"]})
        fails = lambda rows: {(f["loadout"], f["what"]) for f in rows if f["level"] == "fail"}  # noqa: E731
        bad += [f"new failure: {what} [{where}]" for where, what in sorted(fails(got["findings"]) - fails(body["findings"]))]
        bad += [f"no longer fails: {what} [{where}]" for where, what in sorted(fails(body["findings"]) - fails(got["findings"]))]
    elif body["kind"] == "interim":
        for x in body["files"]:
            f = ROOT / x["name"]
            bad += [] if f.is_file() and receipt.fingerprint(f) == x["then"] else [f"{f.name} is gone or has changed since it was read"]
    else:
        for r in body["runs"]:
            again = run_again(body["kind"], r["command"])
            was, is_now = (TOOK.sub("", x["output"]) for x in (r, again))
            if (again["exit"], is_now) != (r["exit"], was):
                before, after = was.splitlines(), is_now.splitlines()
                moved = [f"    was: {x}" for x in before if x not in after][:3] + [f"    now: {x}" for x in after if x not in before][:3]
                bad.append("\n".join([f"{r['command']} answers differently now (newer prices or data can do that):", *moved]))
    print(receipt.line(body))
    print("\n".join(["DIFFERENT:", *(f"  {b}" for b in bad)]) if bad else "SAME: run again, every number and check matches.")
    return 1 if bad else 0


def show_in_app() -> None:
    """The Database section of the owner's app follows what jobs saved. It runs on by itself, so that nobody waits for it."""
    if (paths.data_dir() / "app" / "menu.json").exists():
        with contextlib.suppress(OSError):
            subprocess.Popen([sys.executable, str(ROOT / "tools" / "database_page.py"), "--stale", "60"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start", help="see what is known, and the tools and rules for the job")
    s.add_argument("kind", choices=PROOF)
    s.add_argument("job", nargs="+", help="the job in a line, naming the build, skill or item")
    s.add_argument("--blind", action="store_true", help="keep back what players and earlier jobs did with the skill the job names")
    s.add_argument("--account", choices=accounts.NAMES, default=accounts.MAIN, help="whose gear counts as owned")
    s.add_argument("--data", metavar="FOLDER", help="where private data is kept (log, gaps, results); this copy remembers it")
    s.set_defaults(do=start)
    w = sub.add_parser("prompt", help="only the toolkit's prompt and the job's: for a part of a job somebody else started, or after your memory was shortened")
    w.add_argument("kind", choices=PROOF)
    w.set_defaults(do=prompt)
    o = sub.add_parser("own-method", help="record why a standard tool didn't fit")
    o.add_argument("looked_at", metavar="tool")
    o.add_argument("--limit", required=True, help="what it can't do for this job")
    o.add_argument("--mine", help="your method's result")
    o.add_argument("--tool", help="the standard tool's result from the same starting point")
    o.add_argument("--minutes", type=float, help="time it cost")
    o.set_defaults(do=own_method)
    f = sub.add_parser("finish", help="check a result and write its receipt")
    f.add_argument("kind", choices=PROOF)
    f.add_argument("subject", nargs="+", help="the build file, the library pages, or the result in a line")
    f.add_argument("--run", action="append", default=[], metavar="COMMAND", help="a toolkit command that shows the result")
    f.add_argument("--interim", metavar="WHAT", help="build: not finished yet, but the owner would act on this now (a class, a respec, a purchase, levels). Wants a fresh reader who saw each tree")
    f.add_argument("--saved", help="ids of what the job added")
    f.add_argument("--skip", action="append", default=[], metavar="STEP=WHY")
    f.add_argument("--accept", action="append", default=[], metavar="FINDING=WHY", help="why this failed check is no fault here; kept on the receipt")
    f.add_argument("--gaps", choices=["none"], help="no tool fell short in this job")
    f.add_argument("--no-gap", action="append", default=[], metavar="TOOL=WHY", help="why a tool the log points at was fine")
    f.add_argument("--script", action="append", default=[], metavar="NAME=FATE", help="what became of a script written in this job: tool: <which>, gap: <id>, once: <why> or other: <whose>; the name * is all of them")
    f.add_argument("--web", choices=["none"], help="this job visited no web page or search for game data")
    f.add_argument("--no-visit", action="append", default=[], metavar="HOST=WHY", help="an address the watcher noted that was no lookup of game data")
    f.add_argument("--no-price", action="store_true", help="price: the result is a link, a list or listings, and names no price")
    f.set_defaults(do=lambda a: finish(a, argv))
    q = sub.add_parser("stop", help="end a job that made nothing to check")
    q.add_argument("why", nargs="+")
    q.add_argument("--best", metavar="FILE", help="build: the best version tried")
    q.add_argument("--told", metavar="WHAT", help="build: what the owner already heard from this job, or nothing. Anything told is checked on --best")
    q.add_argument("--read-by", metavar="WHO", help="build: who else read why it stops")
    q.set_defaults(do=stop)
    t = sub.add_parser("times", help="where the time of all jobs went")
    t.add_argument("--kind", choices=PROOF)
    t.add_argument("--days", type=float, default=7)
    t.add_argument("--top", type=int, default=8, help="rows in each list")
    t.add_argument("--split", nargs="+", metavar="ID|WORDS", help="the jobs of one build, by id or by words of the build: where every minute went, by the kind of work, and what each check measured")
    t.add_argument("--commands", action="store_true", help="with --split: every command in order")
    t.set_defaults(do=times)
    for name, what in (("reviewing", "a reviewer has started: say who, so that their time isn't counted as yours"), ("reviewed", "that reviewer has answered")):
        m = sub.add_parser(name, help=what)
        m.add_argument("who")
        m.set_defaults(do=reviewing)
    v = sub.add_parser("verify", help="run a receipt again")
    v.add_argument("file")
    v.set_defaults(do=verify)
    a = ap.parse_args(argv)
    try:
        return a.do(a)
    except Missing as e:
        print(e, file=sys.stderr)
        runlog.refused = str(e)
        return 2


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        code = main(sys.argv[1:])
        if not code and sys.argv[1] == "finish":
            show_in_app()
        sys.exit(code)
