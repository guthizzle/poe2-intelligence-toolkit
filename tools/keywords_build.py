#!/usr/bin/env python3
"""Build data/keywords/ (the game's own keyword glossary) from poe2db's Keywords page.

  python tools/keywords_build.py capture <keywords.html> --out research/raw/<date>_poe2db-keywords.jsonl
        read a saved copy of https://poe2db.tw/us/Keywords into one JSON row per keyword (land it raw)
  python tools/keywords_build.py build research/raw/<date>_poe2db-keywords.jsonl
        write data/keywords/keywords.jsonl, with an id per keyword and, in `client`, the raw notes that quote the same text
        from the 1.0 client's own table (KeywordPopups): the page itself states no game version
  python tools/get.py keywords
        the same file from the client's own table, in the public client export (from_export below); no page to save

The README in data/keywords/ is written by hand: update its row count, source and date after a build.
Stdlib only.
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "research" / "raw"
OUT = ROOT / "data" / "keywords" / "keywords.jsonl"
ENTRY = re.compile(r'<a href="([^"]*)" class="strong fontinSmallCaps">(.*?)</a><div class="fontinRegular">(.*?)</div>', re.S)


def plain(markup: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", markup)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return "\n".join(re.sub(r"\s+", " ", line).strip() for line in text.split("\n") if line.strip())


def capture(page: str) -> list[dict]:
    rows = [{"page": html.unescape(m[1]), "term": plain(m[2]), "text": plain(m[3])} for m in ENTRY.finditer(page)]
    said = re.search(r"Keywords /(\d+)", page)
    if not rows or said and int(said[1]) != len(rows):
        raise SystemExit(f"read {len(rows)} keywords but the page says {said[1] if said else 'nothing'}: its layout changed")
    return rows


def from_export(csvs: Path) -> list[dict]:
    """The client's own glossary (KeywordPopups in dat-export), as the player sees it: [Target|Shown] links become the shown words."""
    csv.field_size_limit(10**9)
    with (csvs / "KeywordPopups.csv").open(encoding="utf-8", newline="") as fh:
        table = list(csv.DictReader(fh))
    def shown(text: str) -> str:
        text = re.sub(r"\[(?!DNT)(?:[^\]|]*\|)?([^\]]*)\]", r"\1", text).replace("\\r", "").replace("\\n", "\n").replace('\\"', '"')
        text = re.sub(r"<<\w+>>|<[^<>]*>(?=[{<])|[{}]", "", text)  # icons, colours and fonts
        return "\n".join(line for part in text.splitlines() if (line := re.sub(r"\s+", " ", part).strip()))

    return [{"page": r["Id"], "term": shown(r["Term"]), "text": shown(r["Definition"])} for r in table if r["Term"].strip() and r["Id"] != "Test"]


def build(rows: list[dict]) -> list[dict]:
    """The same rows with ids; exact repeats dropped, terms with several texts numbered."""
    out, seen, used = [], set(), {}
    for r in rows:
        if (r["term"], r["text"]) in seen or not r["text"]:
            continue
        seen.add((r["term"], r["text"]))
        slug = re.sub(r"[^a-z0-9]+", "-", re.sub(r"['’]", "", r["term"].lower())).strip("-")
        used[slug] = used.get(slug, 0) + 1
        out.append({"id": f"keyword/{slug}" + (f"-{used[slug]}" if used[slug] > 1 else ""), "term": r["term"], "text": r["text"]})
    return out


def norm(text: str) -> str:
    """Words only, with the client's [Target|Shown] links reduced to what the player sees."""
    text = re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", text).replace("\\r", " ").replace("\\n", " ")
    return re.sub(r"\W+", " ", text).strip().lower()


def client_quotes() -> dict[str, list[list[str]]]:
    """Definitions our raw notes quote from the client's KeywordPopups table: raw id -> quotes, each as its unbroken pieces."""
    out: dict[str, list[list[str]]] = {}
    for path in sorted(RAW.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        rid = re.search(r"^id: (R-\d+)", text, re.M)
        if not rid or "KeywordPopup" not in text or "poe2db" in path.name:
            continue
        body = text[text.index("## Capture"):]
        found = [q for q in re.findall(r'"((?:[^"\\]|\\.)*\[[A-Z][^"]*?)"', body, re.S) if len(q) >= 60]
        found += re.findall(r"KeywordPopups row \d+ Id=.*?\n\s*Definition: (.*?)(?=KeywordPopups row|\n## |\n### |\n\n[A-Z#]|\Z)", body, re.S)
        for quote in found:
            pieces = [norm(p) for p in re.split(r"\.\.\.|…", quote)]
            pieces = [p for p in pieces if len(p) > 12]
            if pieces:
                out.setdefault(rid[1], []).append(pieces)
    return out


def mark_checked(rows: list[dict], quotes: dict[str, list[list[str]]]) -> list[dict]:
    """Name the raw notes whose client text is the row's text."""
    for r in rows:
        have = norm(r["term"] + " " + r["text"])
        r["client"] = [rid for rid, texts in quotes.items() if any(all(p in have for p in pieces) and max(map(len, pieces)) > 12 for pieces in texts)]
    return rows


def write(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    print(f"{len(rows)} keywords -> {path}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("capture")
    c.add_argument("page", type=Path)
    c.add_argument("--out", type=Path, required=True)
    b = sub.add_parser("build")
    b.add_argument("raw", type=Path)
    args = ap.parse_args()
    if args.cmd == "capture":
        if args.out.exists():
            raise SystemExit(f"{args.out} exists; raw captures are never overwritten")
        write(args.out, capture(args.page.read_text(encoding="utf-8")))
    else:
        rows = mark_checked(build([json.loads(line) for line in args.raw.read_text(encoding="utf-8").splitlines()]), client_quotes())
        write(OUT, rows)
        print(f"{sum(bool(r['client']) for r in rows)} of them are word for word in the 1.0 client text our raw notes quote")
        datasets.stamp("keywords", [args.raw])
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
