#!/usr/bin/env python3
"""How well each of an idea's ten answers works, 0 to 3, with a fixed meaning per number (decision 0084). The weakest answer is what to improve: there is no average, as it would hide that one.

  python tools/idea_score.py check <idea.md>             which answers are missing, unknown, guessed or without a source that exists. Whether the source says so is for a reader
  python tools/idea_score.py meanings                    what 0, 1, 2 and 3 mean for each question
  python tools/idea_score.py save "<the idea's name>" --reader <who didn't have the idea> --scores <file with one line a question>
        a line: <question> | <0-3, or "none" for no interaction> | <measured, game text or estimate> | <why, in plain words, with the source or number>
  python tools/idea_score.py show ["<name>"]             the newest scores, ideas with the best weakest answer first
  python tools/idea_score.py learn                       each question: what its scores were in builds that later passed or failed their review. Which questions tell a good build?

last_read.py asks the concept reader for these lines and saves them by itself. Whoever had the idea doesn't score it. An estimate can't score above 2: what is only thought hasn't shown that it is strong.
"""
from __future__ import annotations

import argparse
import json
import re
import secrets
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402
import records  # noqa: E402

QUESTIONS = {   # the owner's ten, 2 January 2027: what an idea answers while it is thought up
    "what makes it OP": r"what makes it op",    "what skill": r"what skill", "what interaction, if any": r"what interaction(?:,? if any)?", "what resource": r"what resources?", "how it does damage": r"how (?:does it do|it does) damage",
    "how it clears": r"how (?:does it clear|it clears)", "how it moves fast": r"how (?:does it move|it moves) fast", "how it survives": r"how (?:does it survive|it survives)",
    "what you press": r"what (?:do you|you) press", "what it needs": r"what (?:does it need|it needs)"}
PRESS = "what you press"     # proven by its seconds (message_check.played), not by a source
CHOICE = "what skill"        # a choice: it needs an answer, not a source
TOOL = {"what resource": "mana_fight.py or charge_budget.py", "how it does damage": "skill_test.py", "how it clears": "pack_clear.py", "how it moves fast": "map_speed.py"}      # what measures it
GUESS = re.compile(r"\bby hand\b|\bhand (?:estimate|arithmetic)|\bmy (?:own )?(?:estimate|guess|assumption|choice)|\bI (?:assume|expect|guess)|\((?:mine|estimate)\)|\bassumed\b|\bnot run\b", re.I)
ANY = "what interaction, if any"     # the one where "none" is an answer
REF = re.compile(r"(?<![\w/-])(?:[a-z][a-z-]*(?:/[a-z0-9][a-z0-9.'_-]*)+(?:#[a-z0-9-]+)?|(?:R|S|T|PM)-\d{4}|(?:C|PV)-\d{4,}|D-[\w./#-]+)|https?://[^\s)\]>]+")
RUNS = ("in a pack", "on the way", "on a boss")    # an engine worked out for a lone boss left the maps to a skill without it (2 January 2027)
IN_GAME = {"measured", "confirmed", "likely"}


def answers(text: str) -> dict[str, str]:
    """{question: the answer under it}, for the questions a text asks itself at the start of a line."""
    at = sorted((m.start(), m.end(), q) for q, words in QUESTIONS.items() if (m := re.search(rf"^[\W\d_]*{words}\b", text, re.I | re.M)))
    ends = [a for a, _, _ in at[1:]] + [len(text)]
    return {q: re.split(r"(?m)^#", text[b:end].lstrip(" ,?*:."))[0].strip() for (_, b, q), end in zip(at, ends)}


def source_of(ref: str, pages: dict[str, str]) -> str | None:
    """What this source is, None when it is nothing that can carry an answer: unknown here, or a row that only Path of Building or nobody has shown."""
    if ref.startswith("http"):
        return "a web page: land it raw when a build rests on it"
    if re.match(r"(?:C|PV)-", ref):
        row = next((r for name in ("combos", "predictions") for r in ledger.rows(name) if r["id"] == ref), None)
        return str(row.get("claim") or row.get("what") or "")[:90] if row and row.get("confidence") in IN_GAME else None
    return pages.get(ref) or pages.get(ref.split("#")[0]) or pages.get("D-" + ref)


def pages_here() -> dict[str, str]:
    """{ref: title} of everything find.py opens. Asked as a command: find.py imports tools that import this one's users (tools/layers.py)."""
    done = subprocess.run([sys.executable, str(Path(__file__).with_name("find.py")), "--refs"], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(done.stdout.splitlines()[-1])


def unanswered(text: str, pages: dict[str, str] | None = None) -> list[str]:
    """What an idea leaves open of the ten questions: not asked, unknown, or without a source that exists here."""
    said, out = answers(text), []
    pages = pages_here() if pages is None and said else pages or {}
    for q in QUESTIONS:
        a = said.get(q, "")
        refs = REF.findall(a)
        if not a:
            out.append(f"{q}: no answer")
        elif q == PRESS or q == ANY and re.match(r"\W*none\b", a, re.I):
            continue
        elif re.search(r"\bunknown\b|\bunproven\b|\bnot sure\b|\bno source\b", a, re.I):
            out.append(f"{q}: still unknown. Look it up now, or change the idea")
        elif q in TOOL and GUESS.search(a):
            out.append(f"{q}: a guess ({GUESS.search(a)[0]}). Measure it: {TOOL[q]}")
        elif not any(source_of(r, pages) for r in refs) and (refs or q != CHOICE):
            out.append(f"{q}: " + (f"{', '.join(refs)} {'is' if len(refs) == 1 else 'are'} no source for that here (not found, or only calculated)" if refs else "no source named, such as [gem/comet] or [mechanics/leech]"))
        elif gone := [r for r in refs if not source_of(r, pages)]:
            out.append(f"{q}: {', '.join(gone)} can't carry it (not found here, or only calculated)")
    if op := said.get("what makes it OP"):
        out += [x for where in RUNS if (x := stands_still(op, where))]
    if (needs := said.get("what it needs")) and not re.search(r"\d\s*(?:div|mirror)", needs, re.I):
        out.append("what it needs: no price. Draft the gear that reaches travel speed and pays for the attack first, then set_price.py --not-owned, before any damage search")
    return out


def stands_still(op: str, where: str) -> str | None:
    """Why the engine isn't shown to run there: the answer needs "In a pack: <what feeds it, by which skill>" and the same for the way and a boss."""
    at = re.search(rf"\b{where}\W*:\W*(.*)", op, re.I)
    if not at or not at[1].strip():
        return f'what makes it OP: does it run {where}? Write "{where[0].upper()}{where[1:]}: <which skill feeds it there, how fast>"'
    if re.match(r"(?:no|not|never|nothing|only|hardly)\b", at[1], re.I):
        return f"what makes it OP: it doesn't run {where} ({at[1][:60]}). Put it on the skill that clears, or find another engine"
    return None


TOP, MEETS = 3, 2
BASES = ("measured", "game text", "estimate")
MEANS = {       # question: what 0, 1, 2 and 3 mean. 2 is what a build needs (builds.py bar), 3 what makes somebody want it
    "what makes it OP": ("breaks no limit, or the claim is wrong", "softens one limit, nothing else grows with it", "one limit stops applying and the same source scales something else", "as 2, and that source also pays for a third job, such as staying alive"),
    "what skill": ("its own text rules this use out", "works, but another skill does the same better", "its text fits the job", "does the job as no other skill can"),
    "what interaction, if any": ("a link is forbidden by a line of text", "a link that nobody has shown and no text says", "the text of every link says so", "the whole chain was seen in game or measured"),
    "what resource": ("runs dry within ten seconds of a lone boss", "holds only while things die", "income covers the cost at minute two of a lone boss", "at least twice the cost, or the same income also heals"),
    "how it does damage": ("a fight's average under 5M", "5M to 10M", "10M to 20M", "20M or more"),
    "how it clears": ("under 20% of a screen a use", "20% to 40%, or only after a wait", "40% or more, a screen gone in 4 s", "past the screen's edge, while moving"),
    "how it moves fast": ("under 7 m/s", "7 to 10 m/s, or it stops to attack", "10 m/s or more", "13 m/s or more, or it attacks without slowing"),
    "how it survives": ("effective life under 15k", "15k to 20k, or nothing brings it back on a lone boss", "20k or more, and it comes back without a kill or a flask", "40k or more, or each press fills the pool again"),
    "what you press": ("can't be played as written: a piece waits, is replaced or runs out", "a setup, a stance, a long wait, or more than three buttons a round", "one main button, a few now and then, no gap in ten seconds", "one button, held, for packs and bosses"),
    "what it needs": ("a piece can't exist, or this class can't have it", "over half a mirror, or it hangs on a piece almost nobody has", "within half a mirror", "within a quarter of a mirror, and weaker pieces still work")}


def meanings() -> str:
    return "\n".join(f"{q}: " + "; ".join(f"{n} = {m}" for n, m in enumerate(means)) for q, means in MEANS.items())


def read(lines: list[str]) -> list[dict]:
    """The ten scores out of a reader's lines. Stops with what is wrong, so that a half-scored idea is never kept."""
    out, wrong = {}, []
    for line in lines:
        cells = [c.strip(" *-") for c in re.sub(r"^\W*\d*[.)]?\s*(?=[A-Za-z])", "", line).split("|", 3)]
        q = next((q for q, words in QUESTIONS.items() if re.match(words, cells[0], re.I)), None)
        if not q or len(cells) < 2:
            continue
        score, basis, why = (*cells[1:], "", "")[:3]
        if score.lower() == "none" and q == ANY:
            out[q] = {"question": q, "score": None, "basis": None, "why": why or basis or "none: one skill does it"}
            continue
        if not re.fullmatch(f"[0-{TOP}]", score) or basis.lower() not in BASES or len(why.split()) < 3:
            wrong.append(f"{q}: needs 0 to {TOP}, one of {', '.join(BASES)}, and why")
        elif int(score) > MEETS and basis.lower() == "estimate":
            wrong.append(f"{q}: an estimate can't score above {MEETS}")
        else:
            out[q] = {"question": q, "score": int(score), "basis": basis.lower(), "why": why}
    wrong += [f"{q}: no score" for q in MEANS if q not in out and not any(w.startswith(q) for w in wrong)]
    if wrong:
        raise SystemExit("The scores aren't saved:\n  " + "\n  ".join(wrong))
    return [out[q] for q in MEANS]


def save(idea: str, reader: str, scores: list[dict], review: str = "", job: str | None = None) -> str:
    at, number = f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%S.%fZ}", secrets.token_hex(4)
    records.save("idea-scores", *({"id": f"{number}-{list(MEANS).index(s['question']) + 1}", "at": at, "job_id": job, "idea": idea, "reader": reader, "review": review, **s} for s in scores))
    return told(idea, scores)


def told(idea: str, scores: list[dict]) -> str:
    """Weakest first: a 0 ends the idea as it is, a 1 is what to work on."""
    got = sorted((s for s in scores if s["score"] is not None), key=lambda s: s["score"])
    low = got[0]["score"]
    end = ("It doesn't work as it is: change that answer or the idea" if low == 0 else "Improve that before anything else" if low < MEETS else "Every answer holds")
    return "\n".join([f"{idea}: weakest {low} of {TOP}, {', '.join(s['question'] for s in got if s['score'] == low)}. {end}.",
                      *(f"  {s['score']} {s['question']} ({s['basis']}): {s['why']}" for s in got)])


def newest() -> dict[str, list[dict]]:
    """{idea: its ten scores as they were last given}."""
    with records.ONE_AT_A_TIME:
        rows = sorted(records.rows("idea-scores"), key=lambda r: r["at"])
    last = {r["idea"]: r["at"] for r in rows}
    return {i: [r for r in rows if r["idea"] == i and r["at"] == at] for i, at in last.items()}


def outcomes() -> dict[str, str]:
    """{build: pass or fail at its first review as a whole build}."""
    with records.ONE_AT_A_TIME:
        rows = sorted((r for r in records.kept("last-reads") if r["kind"] == "build" and r.get("verdict")), key=lambda r: r["id"])
    out: dict[str, str] = {}
    for r in rows:
        out.setdefault(key(r["subject"]), r["verdict"])
    return out


def key(name: str) -> str:
    return re.sub(r"\W+", " ", re.sub(r"( - dev)?(\.xml)?$", "", name.strip(), flags=re.I)).strip().lower()


def learn() -> str:
    ended, told_ = outcomes(), {q: {"pass": Counter(), "fail": Counter()} for q in MEANS}
    both = [(i, rows, ended[key(i)]) for i, rows in newest().items() if key(i) in ended]
    for _, rows, verdict in both:
        for r in rows:
            if r["score"] is not None:
                told_[r["question"]][verdict][r["score"]] += 1
    if not both:
        return "No scored idea has been reviewed as a whole build yet, so nothing says which questions tell a good one."

    def said(c: Counter) -> str:
        return ", ".join(f"{c[n]} with {n}" for n in range(TOP + 1) if c[n]) or "none"
    few = "" if len(both) >= 10 else " Too few to trust: a question is only changed on ten or more"
    return "\n".join([f"{len(both)} scored ideas were reviewed as builds.{few}", *(f"  {q}: passed {said(v['pass'])}; failed {said(v['fail'])}" for q, v in told_.items())])


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("meanings")
    sub.add_parser("check").add_argument("file", type=Path)
    x = sub.add_parser("save")
    x.add_argument("idea")
    x.add_argument("--reader", required=True)
    x.add_argument("--scores", type=Path, required=True)
    sub.add_parser("show").add_argument("idea", nargs="?")
    sub.add_parser("learn")
    a = p.parse_args()
    if a.cmd == "check":
        text, pages = a.file.read_text(encoding="utf-8"), pages_here()
        open_ = unanswered(text, pages)
        print("\n".join(["NOT THOUGHT THROUGH YET:", *(f"  {x}" for x in open_)]) if open_ else "All ten questions have an answer with a source that exists. Whether each source says that is for you to read:")
        for q, said in answers(text).items():
            for ref in dict.fromkeys(REF.findall(said)):
                print(f"  {q}: {ref} is {source_of(ref, pages) or 'NO SOURCE'}")
        return 1 if open_ else 0
    if a.cmd == "save":
        import jobs
        print(save(a.idea, a.reader, read(a.scores.read_text(encoding="utf-8").splitlines()), job=(jobs.current() or {}).get("id")))
    elif a.cmd == "show":
        have = {i: r for i, r in newest().items() if not a.idea or key(a.idea) in key(i)}
        best = sorted(have, key=lambda i: sorted(s["score"] for s in have[i] if s["score"] is not None), reverse=True)
        print("\n".join(told(i, have[i]) for i in best) or "No idea was scored yet.")
    else:
        print(meanings() if a.cmd == "meanings" else learn())
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
