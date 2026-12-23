"""get_verdicts: what the owner said about past builds and pitches, and the combinations already found not to work.

Wraps tools/ledger.py (pitch_check and rows).
"""
from __future__ import annotations

import re

from harness.core import HARD_CAP, Answer, Problem, Tool, next_call, source, warn, words

LEDGER = {"verdict": "verdicts", "combo": "combos"}
CLASH = {"rejected", "broken", "partial"}
LONGEST_ECHO = 2000   # a longer pitch isn't repeated in `next`: it would fill the answer


def superseded(rows: list[dict]) -> dict[str, dict]:
    """Old row id -> the newest row that replaces it, from notes such as "supersedes V-0007" (ledgers/README.md)."""
    direct = {old: r for r in rows for part in re.findall(r"\bsupersedes\b([^.;]*)", str(r.get("notes", "")), re.I)
              for old in re.findall(r"[A-Z]+-\d{4,}", part)}
    out = {}
    for old, new in direct.items():
        seen = {old}
        while new.get("id") in direct and new["id"] not in seen:
            seen.add(new["id"])
            new = direct[new["id"]]
        out[old] = new
    return out


def outcome(row: dict) -> str:
    return row.get("verdict") or row.get("result") or "unknown"


def entry(kind: str, row: dict, newer: dict[str, dict]) -> dict:
    keep = ("subject", "kind", "verdict", "quote", "lesson", "tags") if kind == "verdict" else ("pieces", "result", "claim", "why")
    out = {"type": kind, "id": row.get("id"), "date": row.get("date"), "build": row.get("build"),
           **{k: row.get(k) for k in keep}, "confidence": row.get("confidence")}
    quote = str(row.get("quote") or "")
    if quote.startswith("(") and quote.endswith(")"):  # the recorder's summary, not their words
        out["quote"], out["note"] = None, quote[1:-1]
    if "_matched" in row:
        out["matched"] = row["_matched"]
    if row.get("id") in newer:
        new = newer[row["id"]]
        out["superseded_by"] = {"id": new["id"], "outcome": outcome(new), "text": new.get("lesson") or new.get("claim"),
                                "confidence": new.get("confidence")}
    return out


def stem(word: str) -> str:
    """Stacker, stacking and stacks are one word: the ledgers spell build names in several ways."""
    return re.sub(r"(ing|ers?|s)$", "", word) if len(word) > 4 else word


def in_build(query: str, build: str) -> bool:
    want = {stem(w) for w in words(query)}
    return bool(want) and want <= {stem(w) for w in words(build)}


def listing(ledger_rows: dict[str, list[dict]], verdict, kind, build) -> list[tuple[str, dict]]:
    """Newest first. Combos have no verdict or kind, so they come only with a plain question about a build."""
    hits = [("verdict", r) for r in ledger_rows["verdict"] if verdict in (None, r.get("verdict")) and kind in (None, r.get("kind"))]
    if build:
        if not (verdict or kind):
            hits += [("combo", r) for r in ledger_rows["combo"]]
        hits = [(k, r) for k, r in hits if in_build(build, str(r.get("build", "")))]
        if not hits:
            names = {str(r.get("build")) for rs in ledger_rows.values() for r in rs}
            if not any(in_build(build, n) for n in names):
                want = {stem(w) for w in words(build)}
                near = {n: len(want & {stem(w) for w in words(n)}) for n in names}
                raise Problem("not_found", f"No verdict or combination is recorded for a build called {build[:80]!r}. To check a "
                                           "plan against every past verdict, give it as pitch.",
                              choices=sorted((n for n in near if near[n]), key=lambda n: (-near[n], n)))
    if not hits:
        raise Problem("not_found", "No recorded verdict fits all of those filters.",
                      retry=next_call("get_verdicts", build=build) if build else None)
    hits.sort(key=lambda h: (str(h[1].get("date")), str(h[1].get("id"))), reverse=True)
    return hits


def summary(hits: list[tuple[str, dict]], newer: dict) -> str:
    if not hits:
        return "No clash found, not approval: no past verdict or broken combination matches these words."
    live = [r for _, r in hits if r.get("id") not in newer]
    clashes = sum(outcome(r) in CLASH for r in live)
    return (f"{len(hits)} past verdicts and combinations match by words: {clashes} against (rejected, broken or partial), "
            f"{len(live) - clashes} not against, {len(hits) - len(live)} superseded. Fix or answer each one that is against.")


def get_verdicts(pitch: str | None = None, verdict: str | None = None, kind: str | None = None, build: str | None = None,
                 limit: int | None = None, offset: int = 0) -> Answer:
    import ledger
    if pitch and (verdict or kind or build):
        raise Problem("invalid", "Give pitch alone, or list by verdict, kind and build. Filters would hide clashes.",
                      retry=next_call("get_verdicts", pitch=pitch) if len(pitch) <= LONGEST_ECHO else None)
    if ledger.none_yet("combos"):  # every copy ships these; ledger.rows would call them empty, which reads as "no clash"
        raise Problem("unavailable", "ledgers/combos.jsonl is not here, so past verdicts can't be checked.")
    ledger_rows = {k: ledger.rows(name) for k, name in LEDGER.items()}
    warnings = []
    if ledger.none_yet("verdicts"):
        warnings.append(warn("partial_data", "No verdicts are saved in this copy yet, so past verdicts can't be checked. Only checked combinations were searched."))
    broken = [f"ledgers/{LEDGER[k]}.jsonl:{r['_line']}" for k, rs in ledger_rows.items() for r in rs if "_error" in r]
    if broken:
        warnings.append(warn("partial_data", f"{len(broken)} unreadable ledger row(s) were skipped: {', '.join(broken[:5])}."))
        ledger_rows = {k: [r for r in rs if "_error" not in r] for k, rs in ledger_rows.items()}
    newer = superseded([r for rs in ledger_rows.values() for r in rs])

    if pitch:
        hits = ledger.pitch_check(pitch)
        hits.sort(key=lambda h: outcome(h[1]) not in CLASH)  # what speaks against the pitch comes first
    else:
        hits = listing(ledger_rows, verdict, kind, build)
        limit = limit or 10
    hits.sort(key=lambda h: h[1].get("id") in newer)  # superseded rows last
    if offset and offset >= len(hits):
        raise Problem("invalid", f"offset {offset} is past the end: there are {len(hits)}.")

    def page(kept: int) -> dict | None:
        if pitch and len(pitch) > LONGEST_ECHO:
            return None
        return next_call("get_verdicts", pitch=pitch, verdict=verdict, kind=kind, build=build, limit=limit, offset=offset + kept)

    shown = hits[offset:offset + limit] if limit else hits[offset:]
    left = len(hits) - offset - len(shown)
    data = {"total": len(hits)}
    if pitch:
        data |= {"summary": summary(hits, newer), "ids": [r.get("id") for _, r in hits]}
    data["matches"] = [entry(k, r, newer) for k, r in shown]
    sources = [source(str(r.get("id")), k, f"ledgers/{LEDGER[k]}.jsonl", r.get("game_version"), r.get("confidence")) for k, r in shown]
    if not hits:  # the ledgers themselves are what was read; an empty result has no confidence of its own
        sources = [source(name, "ledger", f"ledgers/{name}.jsonl", None, None) for name in LEDGER.values()]
    return Answer(data, sources, warnings, more={"reason": f"{left} more", "next": page(len(shown))} if left else None,
                  independent=True, cut="matches", paired=bool(hits), page=page, budget=HARD_CAP * 3 // 5 if pitch else 6000)


TOOLS = [Tool(
    "get_verdicts",
    "What the owner has said about past builds, pitches and advice, in their own words, with the lesson. Give pitch before proposing "
    "a build, support set or upgrade: it returns every past verdict, and every combination found broken or partly working, "
    "that shares its words. Or list by verdict, kind or build, newest first; a build alone also gives its checked combinations. "
    "quote is their words, note is a summary; a match with superseded_by was replaced: use the newer one.",
    {"type": "object", "additionalProperties": False, "properties": {
        "pitch": {"type": "string", "description": "the plan in plain words, naming its skills, supports, uniques and steps; use it alone"},
        "verdict": {"type": "string", "description": "only this verdict", "enum": ["picked", "liked", "neutral", "rejected"]},
        "kind": {"type": "string", "description": "only verdicts about this",
                 "enum": ["pitch", "build", "advice", "support", "tree", "item", "process", "taste"]},
        "build": {"type": "string", "description": "words of the build's name, in any order (\"mana stacking lich\")"},
        "limit": {"type": "integer", "description": "most matches to return; 10 for a list, all for a pitch when left out",
                  "minimum": 1, "maximum": 60},
        "offset": {"type": "integer", "description": "matches to skip, for the next page", "default": 0, "minimum": 0}}},
    get_verdicts,
    ({"pitch": "Eviscerate Assassin with a stance swap and Withering Presence"}, {"verdict": "rejected", "kind": "build"},
     {"build": "mana stacking lich"}))]
