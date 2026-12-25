"""What every harness tool shares: the answer format, argument checks, errors, size limit and call log.

A tool is a function that takes checked keyword arguments and returns an Answer, or raises Problem. It never
prints, writes a file or opens the network. `call()` turns either into the one envelope described in
harness/README.md, and adds the version check (tools/toolkit.py), which may fetch main. Nothing here knows about any AI client. Stdlib only.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import json
import os
import re
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:  # the existing tools import each other by bare name
    sys.path.insert(0, str(ROOT / "tools"))

import toolkit  # noqa: E402

VERSION = 1          # raise it, with a decision record, when a key or meaning changes; adding one is not a change
BUDGET = 6000        # characters of JSON an answer may take unless its tool asks for more
HARD_CAP = 20000     # no answer is longer than this
MAX_TEXT = 20000     # characters one text argument may have
MAX_CHOICES = 8

# Strongest first. `trust` reports the weakest source an answer rests on; the order doesn't say PoB beats a library page.
CONFIDENCE = ("measured", "confirmed", "game-data", "observed", "calculated", "likely", "unverified", "unknown")

STATUS_EXIT = {"ok": 0, "not_found": 1, "ambiguous": 1, "invalid": 2, "unavailable": 3, "error": 4}

# code -> the text used when the tool gives none
WARNINGS = {
    "unreviewed": "Rests on a library page nobody has reviewed: say so, with its confidence.",
    "unverified": "UNVERIFIED: nobody has confirmed this. Say so.",
    "version_unknown": "The source doesn't say which game version it describes.",
    "stale": "Not current: this source is marked stale and has not been re-checked for the latest patch.",
    "copy_behind": "This copy of the harness may be out of date.",
    "verify_only": "Raw or sorted research: use it to verify a library page, not as the answer.",
    "price_old": "This price is over 12 hours old.",
    "price_too_old": "This price is over 24 hours old: say when it was taken.",
    "historical": "Prices as they were known at the time asked for, not now.",
    "price_unusual": "The newest price is far from its recent average.",
    "thin_market": "Too little of it is traded or listed for a jump in its price to mean much.",
    "any_roll_price": "Cheapest copy of any roll. Never quote it for a copy with particular rolls.",
    "averages_are_context": "Use the newest price. The average only says whether it is unusual.",
    "no_valuation": "Too few saved listings match for a price from them alone.",
    "not_measured": "Answered from text or data, not tested in game.",
    "partial_data": "Part of this is missing or estimated.",
    "pob_unavailable": "Path of Building is not installed here, so its checks were skipped.",
    "pob_not_game": "Path of Building numbers, not the game.",
    "not_obtainable": "This does not exist in 1.0.",
    "listed_is_not_obtainable": "Being listed for 1.0 does not prove it drops.",
    "numbers_missing": "No saved numbers for this loadout.",
    "pool_not_item": "Shows what the base can roll, not that one item with these mods is legal: tools/affix_check.py checks that.",
    "file_changed_since": "The build file changed after these numbers were computed.",
    "words_not_found": "Most of the question's words appear in no match: these probably don't answer it.",
    "source_unavailable": "One of the places to look could not be read here.",
}


class Problem(Exception):
    """A tool's way to answer with something other than ok."""

    def __init__(self, status: str, message: str, code: str | None = None, choices=(), retry: dict | None = None,
                 warnings: list[dict] | None = None, sources: list[dict] | None = None, all_choices: bool = False):
        super().__init__(message)
        self.status, self.message, self.retry = status, message, retry
        self.code = code or {"not_found": "no_match", "ambiguous": "many_match", "invalid": "bad_argument",
                             "unavailable": "missing_data"}.get(status, "internal")
        choices = list(choices)
        self.choices = choices if all_choices else choices[:MAX_CHOICES]
        self.warnings, self.sources = warnings or [], sources or []


@dataclass
class Answer:
    data: dict
    sources: list[dict] = field(default_factory=list)
    warnings: list[dict] = field(default_factory=list)
    more: dict | None = None
    independent: bool = False         # a list of unrelated hits: no single trust level
    cut: str | None = None            # the key in data whose list may lose items from its end to fit the budget
    paired: bool = False              # sources[i] belongs to data[cut][i], so they are cut together
    page: Callable[[int], dict] | None = None   # items kept -> the `next` call that gets the rest
    budget: int = BUDGET


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    schema: dict
    run: Callable[..., Answer]
    examples: tuple[dict, ...] = ()   # argument sets that answer ok on the repository alone; the contract test runs them


# --- building blocks for components ------------------------------------------
def source(ref: str, kind: str, path: str, game_version: str | None, confidence: str | None, **extra) -> dict:
    """One source entry. Confidence is copied from the source, never raised. extra: reviewed, stale, at."""
    out = {"ref": ref, "kind": kind, "path": path, "game_version": game_version or "unknown",
           "confidence": confidence if confidence in CONFIDENCE else "unknown"}
    out.update({k: v for k, v in extra.items() if v is not None and not (k == "stale" and not v)})
    return out


def warn(code: str, text: str | None = None) -> dict:
    return {"code": code, "text": text or WARNINGS[code]}


def next_call(tool: str, **args) -> dict:
    return {"tool": tool, "args": {k: v for k, v in args.items() if v is not None}}


def words(text: str) -> list[str]:
    """Lower-case words with accents folded and apostrophes dropped, so Morrigan's finds Mórrigan's."""
    import unicodedata
    plain = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", re.sub(r"['’`]", "", plain.lower()))


def utc(when: dt.datetime | float) -> str:
    if isinstance(when, (int, float)):
        when = dt.datetime.fromtimestamp(when, dt.timezone.utc)
    if when.tzinfo is not None:
        when = when.astimezone(dt.timezone.utc)
    return when.strftime("%Y-%m-%dT%H:%MZ")


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.name


def tracked_version() -> str:
    """The game version INDEX.md says the harness tracks."""
    try:
        found = re.search(r"Current game version tracked: \*\*([^*]+)\*\*", (ROOT / "INDEX.md").read_text(encoding="utf-8"))
    except OSError:
        found = None
    return found[1] if found else "unknown"


def local_paths() -> dict[str, str]:
    """This machine's folders (local/README.md), or {}."""
    try:
        got = json.loads((ROOT / "local" / "paths.json").read_text(encoding="utf-8-sig"))
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


# --- arguments ---------------------------------------------------------------
TYPES = {"string": str, "integer": int, "boolean": bool, "array": list}


def check_args(tool: Tool, args: Any) -> dict:
    """The arguments with defaults filled in, or Problem('invalid'). Covers the few schema words tools may use."""
    props = tool.schema["properties"]
    if not isinstance(args, dict):
        raise Problem("invalid", "Arguments must be an object.")
    unknown = [str(k) for k in args if k not in props]
    if unknown:
        raise Problem("invalid", f"{tool.name} has no argument {', '.join(unknown)[:200]}.", choices=props, all_choices=True)
    missing = [k for k in tool.schema.get("required", []) if args.get(k) is None]
    if missing:
        raise Problem("invalid", f"{tool.name} needs {', '.join(missing)}: {props[missing[0]]['description']}")
    out = {}
    for key, spec in props.items():
        value = args.get(key)
        if value is None:
            if "default" in spec:
                out[key] = spec["default"]
            continue
        out[key] = check_value(key, value, spec)
    return out


def check_value(key: str, value: Any, spec: dict) -> Any:
    kind = spec["type"]
    if not isinstance(value, TYPES[kind]) or (kind == "integer" and isinstance(value, bool)):
        raise Problem("invalid", f"{key} must be {'an' if kind[0] in 'aio' else 'a'} {kind}.")
    if kind == "string":
        if "\0" in value or len(value) > MAX_TEXT:
            raise Problem("invalid", f"{key} is not usable text (over {MAX_TEXT} characters, or a NUL character).")
        try:
            value.encode("utf-8")
        except UnicodeEncodeError:
            raise Problem("invalid", f"{key} is not valid text.") from None
        value = value.strip()
        if not value:
            raise Problem("invalid", f"{key} is empty.")
    if "enum" in spec and value not in spec["enum"]:
        raise Problem("invalid", f"{key} can't be {value!r}.", "unknown_value", choices=spec["enum"], all_choices=True)
    if kind == "integer" and not spec.get("minimum", value) <= value <= spec.get("maximum", value):
        raise Problem("invalid", f"{key} must be from {spec.get('minimum', 'any')} to {spec.get('maximum', 'any')}.")
    if kind == "array":
        if len(value) > 50:
            raise Problem("invalid", f"{key} takes at most 50 values.")
        value = [check_value(key, v, spec["items"]) for v in value]
    return value


# --- the envelope ------------------------------------------------------------
def size(obj: Any) -> int:
    return len(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def trust(sources: list[dict]) -> dict | None:
    if not sources:
        return None
    weakest = max(sources, key=lambda s: CONFIDENCE.index(s["confidence"]))
    reviewed = [s["reviewed"] for s in sources if "reviewed" in s]
    return {"confidence": weakest["confidence"], "reviewed": all(reviewed) if reviewed else None,
            "game_version": weakest["game_version"], "stale": any(s.get("stale") for s in sources)}


def source_warnings(sources: list[dict]) -> list[dict]:
    """The warnings a source's own fields call for, so no tool can forget them."""
    out = []
    pending = [s["ref"] for s in sources if s.get("reviewed") is False]
    stale = [s["ref"] for s in sources if s.get("stale")]
    if stale:
        out.append(warn("stale", f"{WARNINGS['stale']} ({', '.join(stale[:MAX_CHOICES])})"))
    if pending:
        out.append(warn("unreviewed", f"{WARNINGS['unreviewed']} ({', '.join(pending[:MAX_CHOICES])})"))
    unsure = [s["ref"] for s in sources if s["confidence"] == "unverified"]
    if unsure:
        out.append(warn("unverified", f"{WARNINGS['unverified']} ({', '.join(unsure[:MAX_CHOICES])})"))
    undated = [s["ref"] for s in sources if s["game_version"] == "unknown"]
    if undated:
        out.append(warn("version_unknown", f"{WARNINGS['version_unknown']} ({', '.join(undated[:MAX_CHOICES])})"))
    if any(s["kind"] in ("raw", "sorted") for s in sources):
        out.append(warn("verify_only"))
    return out


def envelope(tool: str, status: str, **parts) -> dict:
    out = {"v": VERSION, "tool": tool, "status": status, "tracked_version": tracked_version(), "data": None, "trust": None,
           "sources": [], "warnings": [], "more": None, "error": None}
    out.update(parts)
    seen, kept = set(), []
    for w in out["warnings"]:
        if (w["code"], w["text"]) not in seen:
            seen.add((w["code"], w["text"]))
            kept.append(w)
    out["warnings"] = kept
    return out


def longest_text(obj: Any, best=None):
    """(container, key) of the longest string inside obj."""
    items = obj.items() if isinstance(obj, dict) else enumerate(obj) if isinstance(obj, list) else ()
    for k, v in items:
        if isinstance(v, str):
            if best is None or len(v) > len(best[0][best[1]]):
                best = (obj, k)
        else:
            best = longest_text(v, best)
    return best


def answer_envelope(tool: str, a: Answer, extra: list[dict]) -> dict:
    """The ok envelope, cut to its budget. Whole list items go first; text is only cut when nothing else is left."""
    data = json.loads(json.dumps(a.data, ensure_ascii=False))  # a copy, and proof that it is plain JSON
    sources, more = list(a.sources), a.more
    budget = min(a.budget, HARD_CAP)

    def build() -> dict:
        return envelope(tool, "ok", data=data, trust=None if a.independent else trust(sources), sources=sources,
                        warnings=extra + source_warnings(sources) + a.warnings, more=more)

    out = build()
    if a.cut:
        items = data[a.cut]
        before = len(items)
        while size(out) > budget and len(items) > 1:
            items.pop()
            if a.paired:
                del sources[len(items):]
            more = {"reason": f"{before - len(items)} more left out to keep the answer short",
                    "next": a.page(len(items)) if a.page else None}
            out = build()
    while size(out) > HARD_CAP:
        where = longest_text(data)
        if where is None or len(where[0][where[1]]) < 200:
            raise ValueError(f"{tool} returned an answer too large to cut")
        box, key = where
        keep = box[key][:max(100, len(box[key]) - (size(out) - HARD_CAP) - 200)]
        box[key] = (keep.rsplit("\n", 1)[0] if "\n" in keep else keep) + "\n[cut here]"
        more = more or {"reason": "a long text was cut", "next": None}
        out = build()
    return out


def problem_envelope(tool: str, p: Problem, extra: list[dict]) -> dict:
    message = p.message
    if p.status in ("not_found", "unavailable") and tool not in ("get_build", "fetch_data"):  # a file or a fetch isn't theirs to decide
        message = f"{message} {toolkit.DECIDE}"
    return envelope(tool, p.status, sources=p.sources, warnings=extra + p.warnings,
                    error={"code": p.code, "message": message, "choices": p.choices, "retry": p.retry})


def copy_warnings() -> list[dict]:
    """Say when this copy is behind main. Fetches main at most every 10 minutes (tools/toolkit.py)."""
    text = "" if toolkit.switched_off() else toolkit.notice(toolkit.version())
    return [warn("copy_behind", text.removeprefix("WARNING: "))] if text else []


def call(tool: Tool, args: Any, log: bool = True) -> dict:
    """Run one tool. Always returns an envelope and never raises, prints or exits."""
    started, noise = time.monotonic(), io.StringIO()
    extra: list[dict] = []
    try:
        checked = check_args(tool, args)
        extra = list(copy_warnings())
        with contextlib.redirect_stdout(noise):
            out = answer_envelope(tool.name, tool.run(**checked), extra)
    except Problem as p:
        out = problem_envelope(tool.name, p, extra)
    except FileNotFoundError as e:
        name = rel(Path(e.filename)) if e.filename else "a file"
        out = problem_envelope(tool.name, Problem("unavailable", f"{name} is not here, so this could not be looked up. "
                                                                 "That doesn't mean the answer is no."), extra)
        note_trace()
    except (Exception, SystemExit) as e:  # the old tools exit with a message; arguments were already checked
        text = str(e.code) if isinstance(e, SystemExit) else f"{type(e).__name__}: {e}"
        out = problem_envelope(tool.name, Problem("error", text.replace(str(ROOT), ".")[:500]), extra)
        note_trace()
    if log:
        write_log(out, args, time.monotonic() - started)
    return out


# --- the local log -----------------------------------------------------------
def note_trace() -> None:
    if os.environ.get("POE2_TRACE"):
        traceback.print_exc(file=sys.stderr)


def write_log(out: dict, args: Any, seconds: float) -> None:
    """One line per call in local/logs (git-ignored). Arguments only for calls that failed. POE2_LOG=0 turns it off."""
    if os.environ.get("POE2_LOG") == "0":
        return
    now = dt.datetime.now(dt.timezone.utc)
    row = {"at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "tool": out["tool"], "v": VERSION, "status": out["status"],
           "ms": round(seconds * 1000), "refs": [s["ref"] for s in out["sources"]][:10],
           "warnings": sorted({w["code"] for w in out["warnings"]})}
    if out["error"]:
        row["code"] = out["error"]["code"]
        row["args"] = json.dumps(args, ensure_ascii=False, default=str)[:200]
    try:
        folder = ROOT / "local" / "logs"
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / f"tools-{now:%Y-%m}.jsonl", "a", encoding="utf-8", errors="replace") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass  # a full disk or read-only copy must not cost the answer
