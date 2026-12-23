"""What in-game tests showed, and where Path of Building was wrong (get_test_results).

A protocol marked "answered" was usually settled from text and never run. Its `known_by` line says how the answer is
known; tools/known_by.py reads it, for search and check.py too. Reads projects/test-lab/protocols, the in-game captures
in research/raw and ledgers/predictions.jsonl.
"""
from __future__ import annotations

import re

from harness.core import ROOT, Answer, Problem, Tool, next_call, rel, source, warn, words

PROTOCOLS = ROOT / "projects" / "test-lab" / "protocols"
BASIS = ["measured", "player-word", "reasoned", "none"]  # strongest first; the order of a list without a query
TEST_ID = re.compile(r"T-\d{4}")


# --- reading the files ----------------------------------------------------------
def sections(body: str) -> list[tuple[str, str, int]]:
    """(heading, text, line within body) of every ## section."""
    marks = list(re.finditer(r"^## (.+)$", body, re.M))
    return [(m[1].strip(), body[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(body)].strip(), body[:m.start()].count("\n"))
            for i, m in enumerate(marks)]


def quotes(text: str) -> list[str]:
    """The > notes in a text, except those that only point at the next one."""
    notes = [re.sub(r"\n>[ \t]?", "\n", m[1]).strip() for m in re.finditer(r"^> ((?:.+)(?:\n>.*)*)", text, re.M)]
    return [n for n in notes if not re.search(r"Settled by the sweep note below\.$", n)]


def read_protocol(path) -> list[dict]:
    """One entry per test; a file may hold a range such as T-0002..T-0008 with one section each."""
    import find
    import known_by
    text = path.read_text(encoding="utf-8")
    fm, start = find.front_matter(text)
    claims = known_by.parse(fm["known_by"])
    parts = sections(text[start:])
    first = text[:start].count("\n") + 1
    result, result_line = next(((t, n) for h, t, n in parts if h == "Result"), ("", 0))
    if re.match(r"Not run( yet)?\.", result):
        result = ""
    ids = TEST_ID.findall(fm.get("id", ""))
    status = {"done": "answered"}.get(fm.get("status"), fm.get("status") or "unknown")
    if len(ids) == 1:
        about = next((t for h, t, _ in parts if h.startswith("Question")), "")
        each = [(ids[0], fm["title"], quotes(text[start:]), fm.get("best_answer", ""), result, about,
                 f"{fm['id']}#result" if result else fm["id"], first + result_line if result else 1)]
    else:
        each = []
        for head, body, line in parts:
            tid = TEST_ID.match(head)
            if tid:
                best = re.search(r"\*\*Best answer now\.\*\*\s*(.+?)(?:\n\n|\Z)", body, re.S)
                each.append((tid[0], head[len(tid[0]):].strip(), quotes(body), best[1] if best else "",
                             result if tid[0] in result else "", body[:600], f"{fm['id']}#{find.slug(head)}", first + line))
        lost = set(range(int(ids[0][2:]), int(ids[-1][2:]) + 1)) - {int(e[0][2:]) for e in each} if ids else {0}
        if lost:
            raise ValueError("a test in its id has no section of its own")
    out = []
    for e in each:
        own = claims if len(ids) == 1 else {"": claims.get(e[0]) or claims[""]}
        out.append(judge(*e, status, own, fm.get("game_version"), rel(path)))
    return out


def basis_of(claim) -> str:
    """The label's place in BASIS. A player's word is one kind of `unverified`."""
    import known_by
    if claim.label == known_by.MEASURED:
        return "measured"
    if claim.label == known_by.UNVERIFIED:
        return "player-word" if "player" in claim.why else "none"
    return "reasoned"


def judge(tid, question, notes, best, result, about, ref, line, status, claims, version, path) -> dict:
    """The test with its basis: how the answer is known. `claims` holds one claim for the whole test ("") or one per part."""
    import known_by
    parked = [n for n in notes if n.startswith("Parked")]
    notes = sorted((n for n in notes if n not in parked), key=lambda n: "Answered by" not in n)
    kinds = {part: basis_of(c) for part, c in claims.items()}
    basis = kinds.get("") or min(kinds.values(), key=BASIS.index)
    answer = result if basis == "measured" else "\n\n".join(notes) or best
    cited = re.findall(r"\b(?:R|S|PV)-\d{4}\b", answer)
    if basis == "measured":
        confidence = "measured"
    elif basis != "reasoned" or status != "answered":
        confidence = "unverified"
    else:  # test files have no confidence field, and a word in the answer ("more likely") is not one
        confidence = "unknown"
    out = {"id": tid, "question": question, "status": status, "basis": basis, "known_by": known_by.for_test(status, claims), "answer": answer}
    if basis == "measured" and "" not in kinds:
        out["measured_part"] = ", ".join(sorted(p for p, k in kinds.items() if k == "measured"))
    if best and best != answer:
        out["expected_before_test" if basis == "measured" else "earlier_best_answer"] = best
    if basis != "measured" and (parked or result):
        out["why_not_run"] = parked[0] if parked else result
    out |= {"pob_vs_game": [], "evidence": list(dict.fromkeys([r for c in claims.values() for r in c.raw] + cited)), "ref": ref}
    said = re.findall(r"\bR-\d{4}\b", notes[0]) if basis == "player-word" and notes else []
    return {"out": out, "about": about, "raw_ids": {r for r, t in known_by.captures().items() if t == tid} | set(said),
            "source": source(ref, "test", f"{path}:{line}", version, confidence)}


def correction(row: dict) -> dict:
    return {k: row.get(k) for k in ("id", "mechanic", "skill", "pob", "game", "unit", "basis", "status", "confidence", "correction")}


# --- matching -------------------------------------------------------------------
def score(want: list[str], main: str, rest: str) -> tuple[int, int]:
    """(query words found, of those in the main text). Words match by their first five letters, as in find.py."""
    head, tail = words(main), words(rest)
    in_head = {w for w in want if any(h.startswith(w) for h in head)}
    return len(in_head | {w for w in want if any(t.startswith(w) for t in tail)}), len(in_head)


def get_test_results(limit: int, offset: int, query: str | None = None, basis: str | None = None) -> Answer:
    import find
    import ledger
    warnings = []
    paths = sorted(PROTOCOLS.glob("T*.md"))
    if not paths:
        raise Problem("unavailable", "projects/test-lab/protocols is not here, so tests can't be looked up.")
    tests = []
    for path in paths:
        try:
            tests += read_protocol(path)
        except (KeyError, ValueError) as e:
            warnings.append(warn("partial_data", f"{rel(path)} could not be read and was skipped: {e}"))
    if ledger.none_yet("predictions"):
        warnings.append(warn("source_unavailable", "ledgers/predictions.jsonl is not here, so PoB corrections are missing."))
    rows = ledger.rows("predictions")
    bad = [str(r["_line"]) for r in rows if "_error" in r]
    if bad:
        warnings.append(warn("partial_data", f"ledgers/predictions.jsonl: line {', '.join(bad)} could not be read and was skipped."))
    rows = [r for r in rows if "_error" not in r]
    linked: dict[str, list[dict]] = {}
    for t in tests:
        tid = t["out"]["id"]
        linked[tid] = [r for r in rows if tid in f"{r['evidence']} {r['correction']} {r.get('test')}" or r["id"] in t["out"]["evidence"]
                       or t["raw_ids"] & set(r["evidence"])]
        t["out"]["pob_vs_game"] = [correction(r) for r in linked[tid]]

    # "t36" alone is a test; inside a sentence only the full id is, since T1 and T15 are mod and map tiers.
    short = re.fullmatch(r"T-?(\d{1,4})", query or "", re.I)
    wanted = [f"T-{int(n):04d}" for n in ([short[1]] if short else re.findall(r"\bT-?(\d{4})\b", query or "", re.I))]
    order = {b: i for i, b in enumerate(BASIS)}
    if wanted:
        found, others = [t for t in tests if t["out"]["id"] in wanted], []
        if not found:
            ids = sorted(t["out"]["id"] for t in tests)
            raise Problem("not_found", f"There is no test {', '.join(wanted[:5])}; they run from {ids[0]} to {ids[-1]}.", warnings=warnings)
    elif query:
        want = list(dict.fromkeys(w[:5] for w in words(query) if w not in find.STOP))
        ranked = []
        for t in tests:
            o = t["out"]
            pv = " ".join(f"{r['mechanic']} {r['skill']} {r['correction']}" for r in linked[o["id"]])
            hits, main = score(want, o["question"], f"{o['answer']} {o.get('earlier_best_answer', '')} {t['about']} {pv}")
            if hits * 2 > len(want):
                ranked.append((-hits, -main, order[o["basis"]], o["id"], t))
        found = [r[-1] for r in sorted(ranked, key=lambda r: r[:4])]
        shown = {r["id"] for t in found for r in linked[t["out"]["id"]]}
        ranked = [(-hits, -main, r["id"], r) for r in rows if r["id"] not in shown
                  for hits, main in [score(want, f"{r['mechanic']} {r['skill']}", f"{r['unit']} {r['correction']}")] if hits * 2 > len(want)]
        others = [r[-1] for r in sorted(ranked, key=lambda r: r[:3])]
    else:
        found = sorted(tests, key=lambda t: (order[t["out"]["basis"]], t["out"]["id"]))
        shown = {r["id"] for rs in linked.values() for r in rs}
        others = [r for r in rows if r["id"] not in shown]
    if basis:
        found = [t for t in found if t["out"]["basis"] == basis]
        kinds = {"measured": ("in-game-test",), "reasoned": ("game-text", "pob-source"), "player-word": ("player-report",)}.get(basis, ())
        others = [r for r in others if r.get("basis") in kinds]
    if not found and not others:
        raise Problem("not_found", "No in-game test or PoB correction matches" + (f", with basis {basis}" if basis else "") + ".",
                      retry=next_call("search_knowledge", query=query[:200]) if query else None, warnings=warnings)

    # One page of tests, then of corrections, so nothing is shown twice and `offset` counts both.
    both = [("test", t) for t in found] + [("correction", r) for r in others]
    page = both[offset:offset + limit]
    items = [x["out"] if kind == "test" else correction(x) for kind, x in page]
    while len(page) > 1 and len(str(items[:len(page)])) > 4500:  # leaves room for the sources in the 6,000 characters
        page.pop()
    some = [t for kind, t in page if kind == "test"]
    loose = [r for kind, r in page if kind == "correction"]
    used = list({r["id"]: r for r in [r for t in some for r in linked[t["out"]["id"]]] + loose}.values())
    sources = [t["source"] for t in some] + [source(r["id"], "ledger", f"ledgers/predictions.jsonl:{r['_line']}", r.get("game_version"),
                                                    r.get("confidence")) for r in used]
    untested = [t["out"]["id"] for t in some if t["out"]["basis"] != "measured"] + [r["id"] for r in used if r.get("basis") != "in-game-test"]
    if untested:
        warnings.append(warn("not_measured", f"Not tested in game, only reasoned, reported or guessed: {', '.join(untested)}."))
    for t in some:
        if "measured_part" in t["out"]:
            warnings.append(warn("not_measured", f"Only part {t['out']['measured_part']} of {t['out']['id']} was measured."))
    left = len(both) - offset - len(page)
    more = {"reason": f"{left} more tests or corrections", "next": next_call("get_test_results", query=query, basis=basis, limit=limit,
                                                                            offset=offset + len(page))} if left > 0 else None
    return Answer({"tests": [t["out"] for t in some], "pob_corrections": [correction(r) for r in loose], "total": len(found),
                   "total_corrections": len(others)}, sources, warnings, more)


TOOLS = [
    Tool("get_test_results",
         "What in-game tests have shown, and where Path of Building's number was wrong. Each answer says whether it was really measured "
         "in game or only reasoned from text. Use it before trusting a PoB number, before asking the owner to test something, or when the owner asks "
         "what a test found.",
         {"type": "object", "additionalProperties": False, "required": [], "properties": {
             "query": {"type": "string", "description": "A test id such as \"T-0036\", or words such as \"blink\" or \"flask charges\". "
                                                        "Leave out to list all, measured first."},
             "basis": {"type": "string", "enum": BASIS,
                       "description": "Only answers of this kind: measured in game, a player's word, reasoned from text or data, or none "
                                      "(a guess nobody has checked)."},
             "limit": {"type": "integer", "default": 5, "minimum": 1, "maximum": 42, "description": "Tests and corrections to return."},
             "offset": {"type": "integer", "default": 0, "minimum": 0, "maximum": 1000,
                        "description": "Skip this many; use the value given in more.next."}}},
         get_test_results, ({"query": "T-0036"}, {"query": "spark hits per cast"}, {"basis": "measured"})),
]
