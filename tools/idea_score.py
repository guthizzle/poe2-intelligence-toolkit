#!/usr/bin/env python3
"""How well each of an idea's ten answers works, 0 to 3, with a fixed meaning per number (decision 0083). The weakest answer is what to improve: there is no average, as it would hide that one.

  python tools/idea_score.py meanings                    what 0, 1, 2 and 3 mean for each question
  python tools/idea_score.py save "<the idea's name>" --reader <who didn't have the idea> --scores <file with one line a question>
        a line: <question> | <0-3, or "none" for no interaction> | <measured, game text or estimate> | <why, in plain words, with the source or number>
  python tools/idea_score.py show ["<name>"]             the newest scores, ideas with the best weakest answer first
  python tools/idea_score.py learn                       each question: what its scores were in builds that later passed or failed their review. Which questions tell a good build?

last_read.py asks the concept reader for these lines and saves them by itself. Whoever had the idea doesn't score it. An estimate can't score above 2: what is only thought hasn't shown that it is strong.
"""
from __future__ import annotations

import argparse
import re
import secrets
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402
import records  # noqa: E402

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
        q = next((q for q, words in ledger.QUESTIONS.items() if re.match(words, cells[0], re.I)), None)
        if not q or len(cells) < 2:
            continue
        score, basis, why = (*cells[1:], "", "")[:3]
        if score.lower() == "none" and q == ledger.ANY:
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
    x = sub.add_parser("save")
    x.add_argument("idea")
    x.add_argument("--reader", required=True)
    x.add_argument("--scores", type=Path, required=True)
    sub.add_parser("show").add_argument("idea", nargs="?")
    sub.add_parser("learn")
    a = p.parse_args()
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
