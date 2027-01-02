#!/usr/bin/env python3
"""What failed reviews found, sorted and held against all earlier ones of that kind, so that a cause is fixed once and not its examples one by one.

  python tools/review_causes.py list [build|craft|craft-page|craft-use|page|recorder|library] [--all]      the causes that hold up a review now; --all: every one ever named, with its reviews
  python tools/review_causes.py failed <kind> "<what was reviewed>" --review <round or file> --found "<bug|source> | <same: id, or new: id> | <the cause>" ...
      for a review that no other tool saves (the recorder's rounds, a page, a library page). last_read.py save and craft.py review do this by themselves
  python tools/review_causes.py ready <kind> ["<what is to be reviewed>"]      whether the next review may start. Exit code 1 when a cause holds it up
  python tools/review_causes.py mend <id> [--kind <kind>] --what "<what was changed at the source>" --proof "<tool and words, {} where the failed one goes>" --gone|--caught "<words>" [--without "<review>=<why>"]
  python tools/review_causes.py mend <id> --what "..." --reader <fresh agent> --saw "<review>=<what they saw there now>" ...

An answer on the way, corrected, may always go to a fresh reader; a cause named in the answers to two requests stops a new third one until it is mended.
An answer on the way (something to add, choose, buy) and a draft's idea are kinds of their own beside the build: a fail on one never holds up the others, whose checks it says nothing about. A cause keeps one name in
all three, and a mend counts only for the kinds it was shown on: a check that runs on builds alone has mended no answer.

Two sorts. A `bug` has no deeper cause and takes a couple of lines: fix it with its test, and it holds up nothing. `source` is how the thing is made: a rule, a plan, a design, a missing check. It is fixed
where it comes from, and holds up the next review of that work until `mend` shows it. A bug that a later review names again counts as `source`. Whatever came back holds up EVERY review of its kind, as
the next one would only name it again.
mend runs the proof on every earlier failure, not only the newest one: --gone "<words>": made anew, none of them prints these words; --caught "<words>|<or these>": a check prints them for each, so that no reader is needed for it
again, and last_read.py has to run that check for that kind of work. {} is the failed build as its reader had it, the craft's name, whose newest run is taken, or the round's name; {reply} the reply's text, {asked} what was asked, {read} its LR number, as in "last_read.py again {read}". No command can see it? Then a fresh agent looks at each of them as they are now.
The reader names the cause, not the maker: they get the known ones after their verdict. Rows of the table review_cause, in the private folder. Stdlib only.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import secrets
import shlex
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
import records  # noqa: E402

KINDS = ("build", "answer", "concept", "craft", "craft-page", "craft-use", "page", "recorder", "library")
OF = {"answer": "build", "concept": "build"}         # they share their causes' names with builds, for a reader to recognise, but not what holds them up: each goes through other checks
READ_AS = {"interim": "answer", "concept": "concept"}    # a last read's kind, by the kind of work its causes belong to
SHARED = ("craft-page", "craft-use", "recorder")     # one thing serves every review of these, so a cause at the source is in the next one too, whatever it is about
SORTS = ("bug", "source")
NAME = re.compile(r"[a-z][a-z0-9-]{3,39}$")
TOOLS = Path(__file__).resolve().parent
USE = {     # what the one reader does who only uses a craft's page, as its own part (the owner asked for it, 2027-01-01): a page whose every step is right can still be no use
    "choose": "With the money you have: which craft, and why? From the list alone: what does it usually make, how often does it lose, how long is it? Could you choose wrongly because a figure is only on the next page?",
    "buy": "One listing in front of you: is it good enough, and what is the most to pay, without sums and before saying you bought it? Then the materials for one and for five: is the amount right, and can you tick off what you have?",
    "switch": "Do each step from start to sale, going to the game and back. Count presses, key presses and trips. Back on the page, do you see where you were? After a result: does it say what you got and whether that is good, before what is next?",
    "reveal": "Make up three offered lines of different kinds. How many sums and lookups until the answer is certain?",
    "several": "Make five together: different lines, pasted in any order. Does each item hold its own lines and its own cost afterwards, and can you tell them apart in every list?",
    "mistake": "Paste another item, a wrong copy, the same item twice; press the wrong thing; do another step than told. Is it noticed, said, and undone to exactly where you were?",
    "tomorrow": "Come back on the other device, with the page closed in between: where were you, what is still to buy, what is next?",
    "sell": "List it, don't sell it, lower it, sell it. Does the page know that it is on sale, since when, and when to lower it?"}
USE_HOW = """You only USE the page: whether the craft and its prices are right is for others. Play it, don't read its code or its reasons. Take the real page with its real data, at the widths the owner's own browsers have
(the app's store: status/speed-now and speed-now-phone, field `wide`) and between them: no name or figure may be squeezed or cut off. Meet every kind of ending once: great, usual, worthless, sell now, stop, not in the plan.
Do each of these from start to end, and answer "works", "works with effort" or "fails", and what you counted:"""
USE_FAILS = "These fail the page whatever else is good: an item that ends up with another's lines, a result that is never shown, a step that can't be undone to where it was, a list squeezed at a width the owner uses."
FORM = "<bug or source> | <same: id, or new: id of two to four words>"


class Cause(NamedTuple):
    id: str
    kind: str
    said: str                # the cause, as it was first named
    seen: list[dict]         # every time a review named it, oldest first
    since: list[dict]        # those after the last mend
    mended: dict | None

    @property
    def back(self) -> bool:
        """Whether a second review named it: another version or another thing, not a second reader of the same one."""
        return bool(self.since) and len({r["review"] for r in self.seen}) > 1

    @property
    def open(self) -> bool:
        return self.back or any(r["sort"] == "source" for r in self.since)


def version_of(review: str, *tools: str) -> str:
    """The name of a review of something a tool draws anew: mended in the tool, the same saved row is another version. What comes after ~ is the tools' state."""
    text = b"".join(f.read_bytes() for name in tools for f in sorted(TOOLS.glob(name)))
    return f"{review}~{hashlib.sha256(text).hexdigest()[:6]}"


def thing(review: str) -> str:
    return review.partition("~")[0]


def now() -> str:
    return f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%S.%fZ}"


def rows_of(kind: str | None) -> list[dict]:
    """What was named in this kind of work, and the mends shown on it. None: in every kind."""
    with records.ONE_AT_A_TIME:
        rows = sorted(records.rows("review-causes"), key=lambda r: r["at"])
        reads = {r["id"]: READ_AS.get(r["kind"], "build") for r in records.kept("last-reads")} if any(r["kind"] in OF or r["kind"] == "build" for r in rows) else {}
    mine = [(r, reads.get(r.get("review") or "", r["kind"]) if r["kind"] == "build" else r["kind"]) for r in rows]
    if kind is None:
        return rows
    here = {(r["cause"], thing(r["review"])) for r, k in mine if k == kind and r["event"] != "mended"}
    return [r for r, k in mine if (k == kind if r["event"] != "mended" else r["kind"] == kind and kind not in {"build", *OF}
                                   or OF.get(r["kind"], r["kind"]) == OF.get(kind, kind) and any(c == r["cause"] and seen in (r.get("proof") or "") for c, seen in here))]


def causes(kind: str | None = None) -> dict[str, Cause]:
    rows = rows_of(kind)
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r["cause"], []).append(r)
    out = {}
    for name, mine in by.items():
        kept = {r["review"] for r in mine if r["event"] == "kept"} if len({r["review"] for r in mine if r["event"] == "seen"}) == 1 else set()    # left as it is with a reason the owner reads: once, not when it came back
        seen, mends = [r for r in mine if r["event"] == "seen" and r["review"] not in kept], [r for r in mine if r["event"] == "mended"]
        out[name] = Cause(name, kind or mine[0]["kind"], mine[0]["said"], seen, [r for r in seen if not mends or r["at"] > mends[-1]["at"]], mends[-1] if mends else None)
    return out


def known_text(kind: str) -> str:
    """What a reader gets after the verdict, to say which of their causes was named before."""
    rows = [f"- {c.id}: {c.said}" for c in causes().values() if OF.get(c.kind, c.kind) == OF.get(kind, kind)]
    return "\n".join(["# Causes that earlier reviews named", "They are no hint: what you don't see here yourself is not a finding. Say for each of your own causes which one it is, or give a new one a name.", "", *(rows or ["None yet."])]) + "\n"


def used(answers: list[str], verdict: str) -> str:
    """The answers to USE in one line, or what is missing: each needs how it went and what was counted, and one that fails is no pass."""
    said = {k.strip().lower(): v.strip() for k, _, v in (x.partition("=") for x in answers)}
    if bad := [k for k in USE if not re.match(r"(works with effort|works|fails)\b\W*(\w+\W+){3}", said.get(k, ""), re.I)]:
        raise SystemExit("Their reader answers each: --use \"<word>=<works, works with effort or fails>, <what was counted>\" for\n" + "\n".join(f"  {k}: {USE[k]}" for k in bad))
    if verdict == "pass" and (no := [k for k in USE if said[k].lower().startswith("fails")]):
        raise SystemExit(f"a page that can't be used for {', '.join(no)} is no pass: name the cause")
    return "USED " + "; ".join(f"{k}: {said[k]}" for k in USE)


def sorted_found(kind: str, text: str) -> tuple[str, str, str]:
    """(sort, cause id, what was said) of a line that holds `bug|source` and, last, `same: id` or `new: id`. Says what is missing."""
    parts = [x.strip() for x in text.split("|")]
    sort = next((x.lower() for x in parts if x.lower() in SORTS), None)
    how, _, name = next((x for x in reversed(parts) if re.match(r"(same|new):", x, re.I)), "").partition(":")
    how, name = how.lower(), name.strip().lower()
    if not sort or not how:
        raise SystemExit(f"each cause ends with | {FORM}: {text!r}. Ask the reader who found it; what is known: python tools/review_causes.py list {kind} --all")
    known = causes()
    alike = [c.id for c in known.values() if OF.get(c.kind, c.kind) == OF.get(kind, kind)]
    if how == "same" and name not in alike:
        raise SystemExit(f"no cause of a {kind} is called {name!r}: {', '.join(alike) or 'none yet, so it is new: <id>'}")
    if how == "new" and (name in known or not NAME.match(name)):
        raise SystemExit(f"{name!r} is known already: say same: {name}" if name in known else f"{name!r} isn't an id: two to four words in small letters with - between them")
    said = " | ".join(x for x in parts if x.lower() != sort and not re.match(r"(same|new):", x, re.I))
    if not said:
        raise SystemExit(f"say the cause too: {text!r}")
    return sort, name, said


def saw(kind: str, subject: str, review: str, found: list[tuple[str, str, str]], reader: str = "", job: str | None = None) -> str:
    """Saves what one failed review named. Returns what to do about it."""
    for sort, name, said in found:
        records.save("review-causes", {"id": secrets.token_hex(5), "at": now(), "job_id": job, "kind": kind, "cause": name, "event": "seen", "sort": sort, "said": said, "subject": subject, "review": review, "reader": reader})
    have, all_ = causes(kind), causes()
    mine = [have[n] for n in dict.fromkeys(n for _, n, _ in found)]
    out = [f"CAME BACK, {c.id}: also in {', '.join(dict.fromkeys(r['review'] for r in c.seen if r['review'] != review))}" + (f". Mended on {c.mended['at'][:10]}, and it didn't hold: {c.mended['said']}" if c.mended else "")
           + (f". No {kind} is reviewed until it is mended at its source" if kind not in OF else ". Mend it where such things are made" + " (the owner of the tools does: gaps.py tool last_read.py); this answer, corrected, may go to a fresh reader now" * (kind == "answer")) for c in mine if c.back]
    out += [f"AT THE SOURCE, {c.id}: fix what made it, not this example. " + ("This answer, corrected, may go to a fresh reader now" if kind == "answer" else "This work is reviewed again when review_causes.py mend shows it") for c in mine if c.open and not c.back]
    out += [f"MENDED ELSEWHERE ONLY, {c.id}: {all_[c.id].mended['said']}. That was never shown on a kind {c.kind}: make the same check run here" for c in mine if c.open and not c.mended and all_[c.id].mended]
    out += [f"a bug, {c.id}: fix it with its test" for c in mine if not c.open]
    return "\n".join(out)


def keep(cause: str, review: str, why: str) -> None:
    records.save("review-causes", {"id": secrets.token_hex(5), "at": now(), "job_id": job_id(), "kind": causes()[cause].kind, "cause": cause, "event": "kept", "said": why, "review": review})


def request_of(asked: str) -> str:
    """A request as the key of its answers: the same words begin every corrected one, whatever it is called and whichever job it is packed in."""
    return re.sub(r"\W+", " ", asked.lower()).strip()[:40]


def keeps_coming(c: Cause, asked: str) -> bool:
    """Whether a cause was named in the answers to two different requests since its last mend, and this is another one again."""
    told = {r["id"]: request_of(r.get("asked") or "") for r in records.kept("last-reads")}
    there = {told.get(r["review"]) or r["review"] for r in c.since}
    return len(there) > 1 and request_of(asked) not in there


def holds_up(kind: str, subject: str = "", job: str | None = None, own: bool = False, asked: str = "") -> list[Cause]:
    """An answer on the way is short and waited for: corrected, it may always go to a fresh reader, who is as strict as the last. Its causes stay open until they are mended, and one that comes back in the answers to
    other requests as well stops the next new one."""
    if kind == "answer":
        return [c for c in causes(kind).values() if c.open and keeps_coming(c, asked)]
    return [c for c in causes(kind).values() if c.back and not own or c.open and (kind in SHARED or any(subject and r["subject"] == subject or job and r.get("job_id") == job for r in c.since))]


def gate(kind: str, subject: str = "", job: str | None = None, own: bool = False, asked: str = "") -> str:
    """Why the next review can't start, or nothing. own: only what was found in this very work."""
    held = holds_up(kind, subject, job, own, asked)
    if not held:
        return ""
    return ("Not yet: a reader would only name these again. Fix each where it comes from, for everything that is made the same way, and show it on the earlier failures: python tools/review_causes.py mend <id> ...\n"
            + "\n".join(told(c) for c in held))


def told(c: Cause) -> str:
    # a build goes by its review alone: who makes one of the same skill blind may not be pointed to it
    where = list(dict.fromkeys(r["review"] if c.kind == "build" else f"{r['subject']} ({r['review'].rpartition('@')[2]})" for r in c.seen))
    state = "CAME BACK" if c.back else "at the source" if c.open else "a bug" if c.since else "mended"
    return f"  {c.id} [{state}, {len(where)} review{'s' * (len(where) != 1)}]: {c.said}\n      in " + "; ".join(where[-4:]) + (f"; {len(where) - 4} more" if len(where) > 4 else "") \
        + (f"\n      mended {c.mended['at'][:10]}: {c.mended['said']}" if c.mended else "")


def idea(name: str, job_id: str | None = None) -> str:
    """Why this build's idea may not be made into stages yet, or nothing. Its newest concept read counts, by this job or the build's name; a build that passed whole needs none."""
    def plain(text: str) -> str:
        return re.sub(r"\W+", " ", text.removesuffix(".xml").removesuffix(" - dev").lower()).strip()
    mine = [r for r in sorted(records.kept("last-reads"), key=lambda r: r["id"]) if plain(r["subject"]) == plain(name) or job_id and r.get("job_id") == job_id]
    if any(r["kind"] == "build" and r.get("verdict") == "pass" for r in mine):
        return ""
    found = [r for r in mine if r["kind"] == "concept"]
    if not found:
        return "nobody but its maker has judged the idea"
    kept = {x["then"] for x in found[-1].get("answered") or []}
    if not found[-1].get("verdict"):
        return f"{found[-1]['id']} is still being read"
    left = [o["name"] for n, o in enumerate(found[-1].get("objections") or [], 1) if str(n) not in kept]
    return f"its reader objects ({found[-1]['id']}): {'; '.join(left)}" if left else ""


# --- the proof ------------------------------------------------------------------------
def handle(review: str, folder: Path) -> tuple[str, str, str]:
    """(what stands for {}, the files for {reply} and {asked}) of an earlier failure."""
    read = next((r for r in records.kept("last-reads") if r["id"] == review), None)
    if not read:
        return review.partition("~")[0].partition("@")[0], "", ""      # a craft goes by its name, which shows its newest run
    had = sorted(paths.private("last-reads", review).glob("*.xml"))
    reply, asked = folder / f"{review}.md", folder / f"{review}.asked.md"
    reply.write_text(read.get("message") or "", encoding="utf-8")
    asked.write_text(read.get("asked") or "", encoding="utf-8")
    return str(had[0]) if had else review, str(reply), str(asked)


def run_on(proof: str, review: str, folder: Path) -> str:
    """What the proof prints for one earlier failure. A command that broke proves nothing."""
    at, reply, asked = handle(review, folder)
    words = [w.replace("{read}", review).replace("{reply}", reply).replace("{asked}", asked).replace("{}", at) for w in shlex.split(proof)]
    if words and words[0].startswith("python"):
        words = words[1:]
    tool = words and next((p for p in (TOOLS / Path(words[0]).name, Path(words[0])) if p.is_file()), None)
    if not tool:
        raise SystemExit(f"--proof starts with a tool of tools/ or a script: {proof!r}")
    done = subprocess.run([sys.executable, str(tool), *words[1:]], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=1200)
    text = done.stdout + done.stderr
    if "Traceback (most recent call last)" in text or done.returncode not in (0, 1) or not text.strip():
        raise SystemExit(f"the proof didn't run on {review} (exit {done.returncode}): {text.strip()[-400:] or 'it printed nothing'}")
    return text


def proved(c: Cause, a) -> str:
    """How it was shown on every earlier failure, or stops with the one where it wasn't."""
    without = dict(x.partition("=")[::2] for x in a.without)
    if bad := [k for k, v in without.items() if len(v.split()) < 3]:
        raise SystemExit(f"--without {bad[0]}=\"<why it can't be looked at any more>\"")
    todo = [r for r in dict.fromkeys(thing(r["review"]) for r in c.seen) if r not in without]
    if not todo:
        raise SystemExit("nothing is left to show it on")
    if a.reader:
        said = {k.strip(): v.strip() for k, _, v in (x.partition("=") for x in a.saw)}
        if left := [r for r in todo if len(said.get(r, "").split()) < 4]:
            raise SystemExit(f"{a.reader} has to look at every earlier failure as it is made now: --saw \"<review>=<what they saw>\" for {', '.join(left)}")
        if a.reader in {r.get("reader") for r in c.seen}:
            raise SystemExit(f"{a.reader} named it. Somebody who hasn't seen it has to look")
        return f"{a.reader} looked at {len(todo)}: " + "; ".join(f"{r}: {said[r]}" for r in todo)
    words = a.gone or a.caught
    if not (a.proof and words) or a.gone and a.caught:
        raise SystemExit("show it: --proof \"<tool> {}\" with --gone or --caught \"<words it prints>\", or --reader and --saw")
    if "{" not in a.proof:
        raise SystemExit("--proof needs {} or {reply}, where each earlier failure goes")
    if a.gone and not all(any(w in f.read_text(encoding="utf-8") for f in TOOLS.glob("*.py")) for w in a.gone.split("|")):
        raise SystemExit(f"no tool can print {a.gone!r}, so its absence shows nothing. Name words a check prints when it finds the fault")
    with tempfile.TemporaryDirectory() as d:     # one after the other: a check of a build starts several copies of PoB by itself
        ran: dict[str, str] = {}   # ten reviews of one craft are one run, as a craft goes by its name
        texts = {}
        for r in todo:
            key = a.proof.replace("{}", handle(r, Path(d))[0]) + (r if "{reply}" in a.proof or "{asked}" in a.proof else "")
            if key not in ran:
                ran[key] = run_on(a.proof, r, Path(d))
            texts[r] = ran[key]
    if wrong := [r for r, t in texts.items() if any(w in t for w in words.split("|")) == bool(a.gone)]:
        raise SystemExit(f"Not mended. {'It is still there' if a.gone else 'The check misses it'} in {', '.join(wrong)}")
    caught = lambda how, r, d: any(w in run_on(how, r, Path(d)) for w in words.split("|"))  # noqa: E731
    if a.caught and "last_read.py again" not in a.proof:     # a check that no gate runs for that kind of work catches nothing there: two causes came back that way on 2027-01-01
        with tempfile.TemporaryDirectory() as d:
            if loose := [r for r in todo if r.startswith("LR-") and not (caught(f"last_read.py again {r} --words", r, d) or caught(f"last_read.py again {r}", r, d))]:   # its words take a second, its file minutes
                raise SystemExit(f"Not mended. The check finds it, but nobody runs it before such a thing goes to a reader: last_read.py again {loose[0]} doesn't say so. Put the check in last_read.py (in_words, in_file) for that kind: {', '.join(loose)}")
    return f"{a.proof} {'no longer prints' if a.gone else 'prints'} \"{words}\" for {', '.join(todo)}" + "".join(f"; not looked at: {k} ({v})" for k, v in without.items())


# --- commands ------------------------------------------------------------------------
def cmd_mend(a) -> int:
    c = causes(a.kind).get(a.id)
    if not c:
        raise SystemExit(f"no cause is called {a.id!r}: python tools/review_causes.py list --all")
    if len(a.what.split()) < 6:
        raise SystemExit("--what: say in a sentence what was changed where it comes from")
    how = proved(c, a)
    records.save("review-causes", {"id": secrets.token_hex(5), "at": now(), "job_id": job_id(), "kind": OF.get(c.kind, c.kind), "cause": c.id, "event": "mended", "said": a.what, "proof": how, "reader": a.reader})
    print(f"{c.id} is mended: {how}")
    return 0


def job_id() -> str | None:
    import jobs
    return (jobs.current() or {}).get("id")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    x = sub.add_parser("list")
    x.add_argument("kind", nargs="?", choices=KINDS)
    x.add_argument("--all", action="store_true")
    x = sub.add_parser("failed")
    x.add_argument("kind", choices=KINDS)
    x.add_argument("subject")
    x.add_argument("--review", required=True)
    x.add_argument("--found", action="append", required=True)
    x.add_argument("--reader", default="")
    x = sub.add_parser("ready")
    x.add_argument("kind", choices=KINDS)
    x.add_argument("subject", nargs="?", default="")
    x = sub.add_parser("mend")
    x.add_argument("id")
    x.add_argument("--kind", choices=KINDS, help="only the failures of this kind of work; the others stay as they are")
    x.add_argument("--what", required=True)
    x.add_argument("--proof", default="")
    x.add_argument("--gone", default="")
    x.add_argument("--caught", default="")
    x.add_argument("--without", action="append", default=[])
    x.add_argument("--reader", default="")
    x.add_argument("--saw", action="append", default=[])
    a = p.parse_args()
    if a.cmd == "mend":
        return cmd_mend(a)
    if a.cmd == "failed":
        print(saw(a.kind, a.subject, a.review, [sorted_found(a.kind, x) for x in a.found], a.reader, job_id()))
        return 0
    if a.cmd == "ready":
        why = gate(a.kind, a.subject, job_id())
        print(why or "Nothing holds it up.")
        return bool(why)
    rows = [c for k in ([a.kind] if a.kind else KINDS) for c in causes(k).values() if c.seen and (a.all or c.open)]
    print("\n".join(f"{c.kind}:{told(c)[1:]}" for c in rows) or ("Nothing was named yet." if a.all else "No cause holds up a review."))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
