#!/usr/bin/env python3
"""Help a reviewer check a library page against its sources and today's game data, and keep what was found.

  python tools/review_page.py show mechanics/bleed            every claim, with what speaks for or against it
  python tools/review_page.py show mechanics/bleed --doubts   only claims with a number or name nothing backs
  python tools/review_page.py record mechanics/bleed --by "Claude (separate session, not the owner)" --claims 41 \\
         [--error "said | is | source | kind"] ...
      marks the page reviewed today, and keeps the count and each error in governance/page-reviews.jsonl. Correct the page first
  python tools/review_page.py errors                          errors per reviewed page

For each claim it looks at the numbers and names in it:
  no source has 40    the number is in none of the notes the page cites, nor in the raw notes those cite
  source              the sentence in the cited notes that comes closest
  game text           what the current data say about each gem, passive, unique and keyword the claim names (1.0 data in this copy)
A claim without a flag isn't proven: read it beside its source. A flag isn't an error: sums and rounded numbers get one too.
Kinds of error: number, rule, name, stale, overclaim (more sure than its source), source (the cited note doesn't say it).
Whoever wrote a page can't review it (governance/review.md).
"""
from __future__ import annotations

import argparse
import datetime as dt
import functools
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import tree_path  # noqa: E402

LEDGER = ROOT / "governance" / "page-reviews.jsonl"
KINDS = ("number", "rule", "name", "stale", "overclaim", "source")
IDS = re.compile(r"\b[SRD]-(?:\d{4}|[a-z][\w-]*)\b")
NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
BIG = 3_000_000   # a raw note larger than this is data, not text to look a number up in


def front(text: str) -> dict[str, str]:
    return dict(re.findall(r"^([a-z_]+):\s*(.*)$", text.split("\n---", 1)[0], re.M))


def claims(text: str) -> list[tuple[int, str, str]]:
    """(line, heading, words) for each bullet, table row and paragraph of a page."""
    out, heading, block, at = [], "", [], 0
    body = text.split("\n---\n", 1)[-1]
    skip = text[: len(text) - len(body)].count("\n")

    def close():
        if block:
            out.append((at, heading, " ".join(x.strip() for x in block)))
            block.clear()
    for n, line in enumerate(body.splitlines(), skip + 1):
        bare = line.strip()
        if bare.startswith("#"):
            close()
            heading = bare.lstrip("# ")
        elif not bare or re.fullmatch(r"\|?[\s:|-]+\|?", bare):
            close()
        elif bare.startswith(("|", "- ", "* ")) or re.match(r"\d+\. ", bare):
            close()
            block, at = [bare], n
        else:
            if not block:
                at = n
            block.append(bare)
    close()
    return out


@functools.lru_cache(maxsize=None)
def notes() -> dict[str, Path]:
    """Every sorted and raw note by its id."""
    out = {}
    for folder in ("sorted", "raw"):
        for p in (ROOT / "research" / folder).glob("*.md"):
            if m := re.search(r"^id:\s*(\S+)", p.read_text(encoding="utf-8", errors="replace")[:400], re.M):
                out[m[1]] = p
    return out


@functools.lru_cache(maxsize=None)
def source(ident: str) -> str:
    """A note's text; for a sorted note also the raw notes it came from."""
    p = notes().get(ident)
    if not p:
        return ""
    text = p.read_text(encoding="utf-8", errors="replace")
    if p.parent.name == "sorted":
        text += "".join(source(i) for i in set(re.findall(r"R-\d{4}", text)))
    else:
        for side in p.parent.glob(p.stem + ".*"):
            if side != p and side.is_file() and side.suffix in (".jsonl", ".txt", ".csv", ".tsv", ".json") and side.stat().st_size < BIG:
                text += side.read_text(encoding="utf-8", errors="replace")
    return text


@functools.lru_cache(maxsize=None)
def game() -> dict[str, list[str]]:
    """Current game text by lower-case name: gems, passives, uniques and glossary words."""
    out: dict[str, list[str]] = {}

    def add(name, kind, lines):
        if name and lines and len(name) > 3:
            out.setdefault(name.lower(), []).append(f"{kind} {name}: " + "; ".join(lines))
    for p in (ROOT / "data" / "skill-gems-1_0" / "gems").glob("*.md"):
        text = p.read_text(encoding="utf-8")
        levels = [part for part in re.split(r"^## ", text, flags=re.M)[1:] if part.startswith("Level")]
        facts = re.findall(r"^- \*\*(?:Cost|Reservation|Spirit|Cooldown|Cast time|Attack speed|Max level)[^*]*\*\*.*$", text, re.M)
        last = [x[2:] for x in levels[-1].splitlines()[1:] if x.startswith("- ")] if levels else []
        title = levels[-1].splitlines()[0] if levels else ""
        add(text.splitlines()[0].lstrip("# ").strip(), "gem", [x.strip("- ") for x in facts] + [x[:180] for x in re.findall(r"^> (.*)$", text, re.M)] + ([f"at {title}: " + "; ".join(last)] if last else []))
    for n in tree_path.load_tree().values():
        if isinstance(n, dict) and not n.get("isAttribute") and tree_path.kind(n) in ("notable", "keystone"):
            add(n.get("name"), tree_path.kind(n) + (f" ({n['ascendancyName']})" if n.get("ascendancyName") else ""), tree_path.stats(n))
    for rel, kind in (("data/uniques/uniques.jsonl", "unique"), ("data/keywords/keywords.jsonl", "keyword")):
        p = ROOT / rel
        for r in map(json.loads, p.read_text(encoding="utf-8").splitlines()) if p.exists() else ():
            add(r.get("name") or r.get("term"), kind, r.get("implicit", []) + r["explicit"] if kind == "unique" else [r.get("text", "")])
            add(r.get("name"), "unique, only from a Vaal Cultivation Orb,", [x for pool in r.get("cultivated_mods", []) for x in pool])
    return out


@functools.lru_cache(maxsize=None)
def names() -> re.Pattern:
    return re.compile(r"(?<![\w'-])(" + "|".join(re.escape(n) for n in sorted(game(), key=len, reverse=True)) + r")(?![\w-])", re.I)


def plain(numbers: str) -> set[str]:
    return {x.replace(",", "").rstrip(".") for x in NUMBER.findall(numbers)}


def weigh(words: str, cited: set[str]) -> dict:
    """What speaks for a claim: the numbers nothing backs, and today's text for the names in it."""
    said = re.sub(r"\[[^\]]*\]|\b[SRDVCT]-\d[\w-]*|\b[01]\.\d(?:\.\d\w?)?\b|\b20\d\d-\d\d-\d\d\b|decision \d{4}", " ", words)
    proper = {m[1].lower() for m in names().finditer(said) if m[1][0].isupper()}
    texts = [t for n in sorted(proper) for t in game()[n]]
    ids = set(IDS.findall(words)) or cited
    near, wide = plain(" ".join(source(i) for i in ids)), None
    lost = []
    for x in sorted(plain(said)):
        if x in near or len(x) == 1 or any(x in plain(t) for t in texts):
            continue
        wide = plain(" ".join(source(i) for i in cited)) if wide is None else wide
        lost.append(x + (" (only in another cited note)" if x in wide else ""))
    return {"missing": lost, "unknown": sorted(i for i in ids if i.startswith(("S-", "R-")) and i not in notes()), "game": texts}


def nearest(words: str, ids: set[str]) -> tuple[str, str] | None:
    """The statement in the cited notes that shares most words with a claim."""
    mine, best = {w for w in re.findall(r"[a-z]{4,}|\d[\d.]*", words.lower())}, (0.0, None)
    for i in sorted(ids):
        p = notes().get(i)
        for _, _, said in claims(p.read_text(encoding="utf-8")) if p and p.parent.name == "sorted" else ():
            theirs = set(re.findall(r"[a-z]{4,}|\d[\d.]*", said.lower()))
            share = len(mine & theirs) / (len(theirs) + 12) ** 0.5
            if share > best[0]:
                best = share, (i, said)
    return best[1] if best[0] >= 0.6 else None


def page(ident: str) -> Path:
    p = ROOT / "research" / "curated" / f"{ident}.md"
    if not p.exists():
        raise SystemExit(f"no library page {ident}")
    return p


def show(ident: str, doubts: bool) -> None:
    text = page(ident).read_text(encoding="utf-8")
    fm = front(text)
    cited = set(IDS.findall(fm.get("sources", "")))
    print(f"{ident}: {fm['title']} ({fm['confidence']}, {fm['game_version']}, reviewed: {fm['reviewed']})\n{fm['summary']}\n")
    rows, told = claims(text), set()
    for line, heading, words in rows:
        got = weigh(words, cited)
        if doubts and not got["missing"] and not got["unknown"]:
            continue
        print(f"[{line}] {heading}: {words}")
        if got["missing"]:
            print("      no source has " + ", ".join(got["missing"]))
        if got["unknown"]:
            print("      no such note: " + ", ".join(got["unknown"]))
        if (best := nearest(words, set(IDS.findall(words)) or cited)):
            print(f"      source {best[0]}: {best[1][:260]}")
        said_by_skill = {t.split(":")[0].split(" ", 1)[1].lower() for t in got["game"] if not t.startswith("keyword")}
        for t in got["game"]:
            if t not in told and not (t.startswith("keyword") and t.split(":")[0].split(" ", 1)[1].lower() in said_by_skill):   # once is enough
                told.add(t)
                print("      game text, " + t[:150 if t.startswith("keyword") else 330].replace("\n", " "))
    print(f"\n{len(rows)} claims. Sources: {', '.join(sorted(cited))}")


def record(ident: str, by: str, count: int, errors: list[str], today: str | None = None) -> dict:
    """Keep a review's result, and mark the page. The errors are what it said before it was corrected."""
    found = []
    for e in errors:
        parts = [x.strip() for x in e.split("|")]
        if len(parts) != 4 or not all(parts) or parts[3] not in KINDS:
            raise SystemExit(f'an error is "said | is | source | kind", kind one of {", ".join(KINDS)}: {e!r}')
        found.append(dict(zip(("said", "is", "source", "kind"), parts)))
    if count < len(found) or count < 1:
        raise SystemExit("--claims is how many claims you checked, errors included")
    p, today = page(ident), today or dt.datetime.now(dt.timezone.utc).date().isoformat()
    text = p.read_text(encoding="utf-8")
    row = {"page": ident, "date": today, "by": by, "game_version": front(text)["game_version"], "claims": count, "errors": found}
    new = re.sub(r"^reviewed:.*$", f"reviewed: {today} by {by}", text, count=1, flags=re.M)
    if found:
        new = re.sub(r"^updated:.*$", f"updated: {today}", new, count=1, flags=re.M)
    p.write_text(new, encoding="utf-8", newline="\n")
    with LEDGER.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def reviews() -> list[dict]:
    return [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()] if LEDGER.exists() else []


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show")
    s.add_argument("page")
    s.add_argument("--doubts", action="store_true")
    r = sub.add_parser("record")
    r.add_argument("page")
    r.add_argument("--by", required=True)
    r.add_argument("--claims", type=int, required=True)
    r.add_argument("--error", action="append", default=[], metavar='"SAID | IS | SOURCE | KIND"')
    sub.add_parser("errors")
    a = p.parse_args()
    if a.cmd == "show":
        show(a.page, a.doubts)
    elif a.cmd == "record":
        row = record(a.page, a.by, a.claims, a.error)
        print(f"{a.page}: {row['claims']} claims checked, {len(row['errors'])} errors kept in governance/page-reviews.jsonl")
    else:
        rows = reviews()
        for x in rows:
            print(f"{x['date']}  {x['page']:<40} {len(x['errors']):>2} errors in {x['claims']:>3} claims  {', '.join(e['kind'] for e in x['errors'])}")
        print(f"{len(rows)} reviews, {sum(len(x['errors']) for x in rows)} errors in {sum(x['claims'] for x in rows)} claims")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
