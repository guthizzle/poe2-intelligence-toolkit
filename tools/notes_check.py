"""Do agents' memory notes keep to governance/notes.md? Flags long, old, dated and result-holding notes, and holes in the index.

  python tools/notes_check.py <listing.txt> [--texts <folder>] [--index MEMORY.md] [--allow <note> ...]

<listing.txt> is what the memory tool's list command printed ("-" reads it from stdin): one "<path>.md  (<n> bytes, updated <time>)" a note.
--texts is a folder with copies of the notes; without it only names, sizes and ages are checked. --allow leaves out one note's name and
age, such as a build being played now. Exit code 1 when something is flagged. It can't reach the notes itself and changes nothing.
Stdlib only.
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

MOST = 32            # notes in all, the index too
LONGEST = 4000       # bytes a note or the index may have
DESCRIPTION = 80     # characters
OLD = 14             # days without a change
LISTED = re.compile(r"(\S+\.md)\s+\((\d+) bytes, updated ([^)]+)\)")
DATED = re.compile(r"\d{4}-\d{2}|(?<!-\d)-\d{1,2}$")   # not a game version such as -1-0
RESULTS = [
    (re.compile(r"\breceipt [0-9a-f]{10}\b"), "a receipt"),
    (re.compile(r"\b\d+(?:\.\d+)?M (?:PoB|DPS|Full DPS|average|on|at|half)\b"), "a damage number"),
    (re.compile(r"\bARCHIVED\b"), "a note marked archived"),
]


def listed(text: str) -> dict[str, tuple[int, datetime]]:
    """Note name to its size and last change, from the memory tool's listing."""
    found = {}
    for path, size, at in LISTED.findall(text):
        when = datetime.fromisoformat(at.strip().replace("Z", "+00:00"))
        found[path.rsplit("/", 1)[-1]] = (int(size), when if when.tzinfo else when.replace(tzinfo=timezone.utc))
    return found


def faults(notes: dict[str, tuple[int, datetime]], texts: dict[str, str], index: str = "MEMORY.md", allow: tuple = (),
           builds: tuple = (), now: datetime | None = None) -> list[str]:
    """What breaks the standard, one line each. `builds` are ids of saved builds, which no note may be named after."""
    now = now or datetime.now(timezone.utc)
    out = []
    if len(notes) > MOST:
        out.append(f"{len(notes)} notes, more than {MOST}: merge or remove some")
    for name, (size, at) in sorted(notes.items()):
        stem = name.removesuffix(".md")
        if size > LONGEST:
            out.append(f"{name}: {size:,} bytes, more than {LONGEST:,}")
        if stem in allow or name == index:
            continue
        if DATED.search(stem):
            out.append(f"{name}: a date or part number in its name")
        if stem in builds:
            out.append(f"{name}: named after a saved build; its place is builds.py")
        if now - at > timedelta(days=OLD):
            out.append(f"{name}: unchanged for {(now - at).days} days; does it still hold?")
    for name, text in sorted(texts.items()):
        if name == index:
            links = set(re.findall(r"\]\(([^)#]+\.md)\)", text))
            out += [f"{index}: links to {n}, which is gone" for n in sorted(links - set(notes))]
            out += [f"{index}: doesn't name {n}" for n in sorted(set(notes) - links - {index})]
            continue
        head = re.match(r"---\n(.*?)\n---", text, re.S)
        said = re.search(r"^description:\s*(.+)$", head[1], re.M) if head else None
        if not said or not re.search(r"^name:\s*\S", head[1], re.M):
            out.append(f"{name}: no name and description at the top")
        elif len(said[1]) > DESCRIPTION:
            out.append(f"{name}: its description has {len(said[1])} characters, more than {DESCRIPTION}")
        out += [f"{name}: holds {what}" for rule, what in RESULTS if rule.search(text)]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("listing")
    ap.add_argument("--texts", type=Path)
    ap.add_argument("--index", default="MEMORY.md")
    ap.add_argument("--allow", action="append", default=[], metavar="NOTE")
    a = ap.parse_args()
    notes = listed(sys.stdin.read() if a.listing == "-" else Path(a.listing).read_text(encoding="utf-8"))
    if not notes:
        print("No note found in that listing. Give what the memory tool's list command printed.", file=sys.stderr)
        return 2
    if a.texts and not a.texts.is_dir():
        print(f"No such folder: {a.texts}", file=sys.stderr)
        return 2
    texts = {f.name: f.read_text(encoding="utf-8") for f in a.texts.glob("*.md") if f.name in notes} if a.texts else {}
    import builds
    found = faults(notes, texts, a.index, tuple(n.removesuffix(".md") for n in a.allow), tuple(e["id"] for e in builds.entries()))
    print("\n".join(found) if found else "Nothing to flag.")
    print(f"{len(notes)} notes, {sum(size for size, _ in notes.values()):,} bytes"
          + ("" if texts else "; their texts weren't checked (--texts)"))
    return 1 if found else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
