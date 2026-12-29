"""What a reason for a line typed into PoB rests on: the ids it names, and how sure the weakest of them is. Imported, not run.

PoB takes any line somebody types, so such a line needs a source the reader can open: an id of the library (R-0090, S-0237,
crafting/corruption, gem/sunder, keyword/broken-armour), of a ledger (C-0096, PV-0011), of a test (T-0038) or a file in data/.
The weakest source decides: official notes, client files, PoB's own data, captures from the game and `confirmed` rows are proven.
Community text, `likely` pages and open tests aren't, and neither is a reason that calls itself a guess. A build that leans on
one of those is finished as "conditional". Stdlib only.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import known_by
import ledger

ROOT = Path(__file__).resolve().parent.parent
PROVEN, UNPROVEN = "proven", "unproven"
FIRST_HAND = {"official", "client-files", "pob-data", "in-game"}
SURE = {"confirmed", "measured", "pob-result"}
ID = re.compile(r"\b(?:R|S|C|PV|PD|T)-\d{4,}\b|\bdata/[\w./-]*\w|\bbase/\w+|\b[a-z][a-z0-9-]+/[a-z0-9][a-z0-9-]*(?![\w./-]*\.\w)")
DOUBT = re.compile(r"\b(not (?:yet )?(?:tested|proven|checked|measured)|untested|unproven|unverified|guess\w*|assum\w+|my estimate|I estimate\w*)\b", re.I)
# Checks whose findings are something typed or picked in PoB that the build's own gear and passives don't show.
TYPED = ("custom-modifier", "condition", "not-in-game", "hit-rate", "cost", "mark-crit")


def _head(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8").split("\n---", 1)[0]
    return {k: v.strip().strip('"') for k, v in re.findall(r"^([a-z_]+): *(.*)$", text, re.M)}


@lru_cache(None)
def _pages() -> dict[str, dict[str, str]]:
    return {h["id"]: h for d in ("research/raw", "research/sorted", "projects/test-lab/protocols") for p in (ROOT / d).glob("*.md") if (h := _head(p)).get("id")}


@lru_cache(None)
def _rows() -> dict[str, tuple[str, dict]]:
    return {str(r["id"]): (name, r) for name in ledger.LEDGERS for r in ledger.rows(name, old=True) if r.get("id")}


def standing(ref: str) -> str | None:
    """PROVEN or UNPROVEN for an id, None when there is no such thing in this copy."""
    if ref.startswith("data/"):
        return PROVEN if (ROOT / ref).exists() else None
    if ref.startswith("gem/"):
        return PROVEN if (ROOT / "data/skill-gems-1_0/gems" / f"{ref[4:]}.md").exists() else None
    if ref.split("/")[0] in ("keyword", "unique", "passive", "base", "rune"):  # game text
        return PROVEN if ref in _game_text() else None
    if ref in _rows():
        name, row = _rows()[ref]
        claim = known_by.for_row(name, row)
        return PROVEN if row.get("confidence") in SURE and not (claim and claim.label == known_by.UNVERIFIED) else UNPROVEN
    if "/" in ref:
        page = ROOT / "research" / "curated" / f"{ref}.md"
        if not page.exists():
            return None
        head = _head(page)
        return PROVEN if head.get("confidence") == "confirmed" and head.get("status", "current") == "current" else UNPROVEN
    head = _pages().get(ref)
    if head is None:
        return None
    if ref.startswith("R-"):
        return PROVEN if head.get("source_type") in FIRST_HAND else UNPROVEN
    if ref.startswith("S-"):
        return PROVEN if any(standing(r) == PROVEN for r in re.findall(r"R-\d{4}", head.get("from", ""))) else UNPROVEN
    return PROVEN if known_by.MEASURED in head.get("known_by", "") and known_by.UNVERIFIED not in head.get("known_by", "") else UNPROVEN


@lru_cache(None)
def _game_text() -> set[str]:
    import find
    return {r[1] for r in find.data_records() if r[0] != "ledger"}


def judge(reason: str) -> tuple[list[str], str | None]:
    """(the sources it names, PROVEN or UNPROVEN). None when it names nothing that exists."""
    found = [(ref, s) for ref in dict.fromkeys(ID.findall(reason)) if (s := standing(ref))]
    if not found:
        return [], None
    weak = DOUBT.search(reason) or any(s == UNPROVEN for _, s in found)
    return [ref for ref, _ in found], UNPROVEN if weak else PROVEN


def explain(findings: list[dict], why: dict[str, str]) -> set[str]:
    """Give each finding its written reason, weigh them, and say which reasons were used. One without "@loadout" covers every loadout."""
    used = set()
    for f in findings:
        for key in (f["id"], f["id"].partition("@")[0]):
            if key in why:
                f["reason"] = why[key]
                used.add(key)
                break
    weigh(findings)
    return used


# What no reason makes up for: what isn't there, and what this class, level or tree can't wear, use or take.
FINAL = ("not-in-build", "reward-twice", "class", "level", "attribute", "hands", "locked", "disconnected")


def weigh(findings: list[dict]) -> None:
    """After the reasons are filled in: a typed line whose reason names no source goes back to failing, and each finding a build
    leans on says how well that is known (`known`)."""
    for f in findings:
        if f["id"].split("@")[0].split(":")[0] in FINAL and f["level"] == "fail":
            f["reason"] = None
            continue
        if not (f["id"].split(":")[0] in TYPED or f["id"].startswith("assumption:count-")) or not f.get("reason") and f["level"] != "warn":
            continue
        refs, known = judge(f.get("reason") or "")
        if f["level"] == "fail" and not refs and not corrects_down(f):
            f["what"] += f". Its reason names no source, so it can't be checked: \"{f['reason']}\". Add the id of a library page, a ledger row, a test or a file in data/"
            f["reason"] = None
            continue
        f["known"] = UNPROVEN if f["id"].startswith("not-in-game") else known or UNPROVEN


@lru_cache(None)
def _things() -> re.Pattern:
    """Names of what a build can wear, socket or allocate: uniques, affinities, runes, gems, and passives of two words or more."""
    import find
    import obtainable
    rows = list(find.data_records())
    names = {r[2] for r in rows if r[0] in ("unique", "rune") or r[0] == "passive" and " " in r[2]}
    words = {r[2] for r in rows if r[0] == "keyword"}   # "Shock" is a gem's name too
    names |= {g["name"] for g in obtainable.gem_index().values() if g.get("name")}
    for f in ("data/uniques/uniques.jsonl", "data/item-mods/mods.jsonl"):
        if (ROOT / f).exists():
            names |= set(re.findall(r"Grants ([A-Z][\w' ]+?) Affinity", (ROOT / f).read_text(encoding="utf-8")))
    return re.compile(r"(?<![\w'])(" + "|".join(re.escape(n) for n in sorted(names - words, key=len, reverse=True)) + r")(?![\w])")


def not_had(reason: str, have: str) -> str:
    """Why this reason can't stand for the loadout, or ''. have: the text of all it wears, sockets, allocates and casts.

    A line typed for an item the loadout doesn't wear adds damage nobody has, however good its source is."""
    named = dict.fromkeys(_things().findall(reason)) | dict.fromkeys(_named_ids(reason))
    low = have.lower()
    absent = [n for n in named if n.lower() not in low]
    if absent:
        return f"its reason names {', '.join(absent)}, which this loadout doesn't have"
    spoken = [*have.splitlines(), *(p for p in re.findall(r"[A-Z][\w']+(?: [A-Z][\w']+)+", reason) if p in have)]   # a skill that a worn gem's text names
    if not named and not any(len(n) > 3 and n in reason for n in spoken):
        return "its reason names no item, gem or passive of this loadout that gives it"
    return ""


def _named_ids(reason: str) -> list[str]:
    """The names behind the item, gem and passive ids a reason gives."""
    import find
    ids = {i for i in ID.findall(reason) if i.split("/")[0] in ("unique", "rune", "passive", "base", "gem")}
    names = [r[2] for r in find.data_records() if r[1] in ids] if ids else []
    for i in (i for i in ids if i.startswith("gem/")):
        page = ROOT / "data/skill-gems-1_0/gems" / f"{i[4:]}.md"
        names += [page.read_text(encoding="utf-8").splitlines()[0].removeprefix("# ").strip()] if page.exists() else []
    return names


def corrects_down(f: dict) -> bool:
    """A typed line that only makes the build look worse, such as "5% less Damage" for time lost: its reason is enough."""
    values = list((f.get("rests") or {}).values())
    return bool(values) and all(v >= 0 for v in values)


def leans_on(findings: list[dict]) -> list[dict]:
    """What a finished build stands on without proof: typed lines, settings and stand-ins that make it look better."""
    return [f for f in findings if f.get("known") == UNPROVEN and (f["id"].startswith("not-in-game") or any(v < 0 for v in (f.get("rests") or {}).values()))]


def amount(rests: dict | None) -> str:
    """What the build loses without it, in words."""
    names = {"dps": "DPS", "ehp": "effective life", "mana": "mana a second"}
    return ", ".join(f"{names[k]} {v:+.0%}" if k != "mana" else f"{names[k]} {v:+,.0f}" for k, v in (rests or {}).items() if v) or "no number PoB shows"
