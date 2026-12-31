"""How a claim is known: in-game measurement, PoB result, theoretical or unverified. Imported, not run.

A test protocol says it in its header (`known_by:`), for the whole file or per part:

  known_by: theoretical
  known_by: theoretical; T-0004: unverified (player reports)
  known_by: A: unverified (seen by eye); B: in-game measurement [R-0335]

Ledger rows keep their own fields; for_row() works the label out from them. Only a saved in-game capture
makes a measurement: a raw entry with source_type in-game whose source_url names the test's result folder.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

RAW = Path(__file__).resolve().parent.parent / "research" / "raw"
MEASURED, POB, THEORETICAL, UNVERIFIED = "in-game measurement", "PoB result", "theoretical", "unverified"
PROVEN, UNPROVEN = "proven", "unproven"
LABELS = {
    MEASURED: "a tool read it from a recording, screenshot, log or copied item text",
    POB: "Path of Building calculated it",
    THEORETICAL: "worked out from game text or data",
    UNVERIFIED: "assumed, a player's word, or nobody has checked",
}
PART = re.compile(rf"(?:(?P<part>[^:;]+):\s*)?(?P<label>{'|'.join(LABELS)})(?:\s*\((?P<why>[^)]*)\))?(?:\s*\[(?P<raw>[^\]]*)\])?")
FOLDER = re.compile(r"\bT(\d{4})[\w-]*_\d{8}(?:-\d{6})?\b")  # a result folder of projects/test-lab, such as T0036_20261222
# Rows written before 2026-12-23 that say `measured` for a number PoB worked out. They are shown as PoB results, not rewritten.
OLD_ROWS = {"PV-0015", "PV-0016", "C-0017"}  # and every PD- row
OLD_UNTIL = "2026-12-22"


class Claim(NamedTuple):
    label: str
    why: str = ""
    raw: tuple[str, ...] = ()

    def __str__(self) -> str:
        return self.label + (f" ({self.why})" if self.why else "") + (f" [{', '.join(self.raw)}]" if self.raw else "")


@lru_cache(maxsize=1)
def captures() -> dict[str, str]:
    """{raw id: test id} of every saved in-game capture."""
    out = {}
    for path in RAW.glob("*.md"):
        head = path.read_text(encoding="utf-8").split("\n---", 1)[0]
        rid, folder = re.search(r"^id: (R-\d{4})", head, re.M), FOLDER.search((re.search(r"^source_url: .*", head, re.M) or [""])[0])
        if rid and folder and re.search(r"^source_type: in-game\s*$", head, re.M):
            out[rid[1]] = f"T-{folder[1]}"
    return out


def parse(text: str) -> dict[str, Claim]:
    """{part: claim} of a `known_by` value; the part is "" for the claim that covers the whole file."""
    out = {}
    for piece in text.split(";"):
        m = PART.fullmatch(piece.strip())
        if not m:
            raise ValueError(f"can't read {piece.strip()!r}; use one of: {', '.join(LABELS)}")
        part = (m["part"] or "").strip()
        if part in out:
            raise ValueError(f"names {part or 'the whole file'} twice")
        out[part] = Claim(m["label"], m["why"] or "", tuple(re.findall(r"R-\d{4}", m["raw"] or "")))
    return out


def problems(text: str, tests: str) -> list[str]:
    """What is wrong with the `known_by` of a protocol whose id is `tests` (T-0036 or T-0002..T-0008)."""
    if not text:
        return [f"front matter missing 'known_by' ({' | '.join(LABELS)})"]
    try:
        claims = parse(text)
    except ValueError as e:
        return [f"known_by {e}"]
    ids = re.findall(r"T-\d{4}", tests)
    out = []
    for part, claim in claims.items():
        if claim.label != MEASURED:
            continue
        if not any(ids and ids[0] <= captures().get(r, "") <= ids[-1] for r in claim.raw):
            out.append(f"known_by says {MEASURED}{f' for {part}' if part else ''} but names no saved capture of this test; "
                       "add the raw entry of its result folder, such as [R-0386], or use another label")
    return out


def for_row(ledger: str, row: dict) -> Claim | None:
    """The label of a ledger row, or None where its own `confidence` already says it all."""
    if ledger == "pob-deltas":
        return Claim(POB)
    in_game = row.get("basis") == "in-game-test" if ledger == "predictions" else says_measured(row)
    saved = tuple(e for e in row.get("evidence") or [] if isinstance(e, str) and e in captures()) if in_game else ()
    if saved:
        return Claim(MEASURED, raw=saved)
    if row.get("confidence") in ("measured", "pob-result"):
        return Claim(POB)
    if ledger != "predictions":
        return None
    if row.get("basis") == "player-report":
        return Claim(UNVERIFIED, "a player's word")
    if row.get("confidence") == "unverified" or row.get("basis") == "in-game-test":
        return Claim(UNVERIFIED)
    return Claim({"game-text": THEORETICAL, "pob-source": POB}.get(row.get("basis"), UNVERIFIED))


def says_measured(row: dict) -> bool:
    return "measured" in (row.get("confidence"), row.get("status")) or row.get("basis") == "in-game-test"


def leans_on(findings: list[dict]) -> list[dict]:
    """What a finished build stands on without proof: typed lines, settings and stand-ins that make it look better."""
    return [f for f in findings if f.get("known") == UNPROVEN and (f["id"].startswith("not-in-game") or any(v < 0 for v in (f.get("rests") or {}).values()))]


def row_problem(row: dict) -> str | None:
    """A row may only call itself measured in game when it names the saved capture."""
    old = (row.get("id") in OLD_ROWS or str(row.get("id")).startswith("PD-")) and str(row.get("date")) <= OLD_UNTIL
    if says_measured(row) and not old and not any(isinstance(e, str) and e in captures() for e in row.get("evidence") or []):
        return ("says measured but its evidence names no saved in-game capture (a raw entry with source_type in-game and the result "
                "folder in source_url); for a number PoB worked out use confidence 'pob-result'")
    return None


def for_test(status: str, claims: dict[str, Claim], test: str = "") -> str:
    """What to print for a test: how far it got and how its answer is known. `test` picks one of a file's tests."""
    if test:
        claims = {"": claims[test if test in claims else ""]} if test in claims or "" in claims else claims
    known = "; ".join(f"{part}: {c}" if part else str(c) for part, c in claims.items())
    if status == "run" or any(c.label == MEASURED for c in claims.values()):
        return f"{status}, {known}"
    how = "never run in game"
    if status == "answered":
        reasoned = "" in claims and claims[""].label == THEORETICAL
        return (f"answered by reasoning, {how}, " if reasoned else f"{how}, ") + known
    return f"{status}, {how}, {known}"
