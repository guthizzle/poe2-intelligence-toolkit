#!/usr/bin/env python3
"""Checks every test file of the test pool app (app/README.md) without Windows.

  python tests/test_pool.py      (prints problems, exit 1 on failure)
"""
import re
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
AREAS = {"life", "mana", "boss", "buffs", "screen"}
HEADER = re.compile(r"^(id|order|title|minutes|build|why|need|do|means):\s*(.+)$")
STEP = [r"do", r"copy \S+ /.+/", r"shot \S+", r"wait [\d.]+", r"rec\+? (?:\*|[\d.]+) \S+ (?P<areas>[a-z,]+)(?:@\d+)?"]


def problems(path: Path, known: set[str]) -> list[str]:
    out, head, prev, open_block, labels = [], {}, "", False, set()
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        h = HEADER.match(line)
        if h:
            if h[1] in head and h[1] not in ("need", "means"):
                out.append(f"line {n}: {h[1]} given twice")
            head.setdefault(h[1], []).append(h[2])
            continue
        if re.fullmatch(r"repeat \d+", line):
            if open_block:
                out.append(f"line {n}: repeat inside repeat")
            open_block = True
            continue
        if line == "end":
            if not open_block:
                out.append(f"line {n}: end without repeat")
            open_block = False
            continue
        cmd, bar, text = (p.strip() for p in line.partition("|"))
        m = next((m for m in (re.fullmatch(p, cmd) for p in STEP) if m), None)
        if not m or not bar or not text:
            out.append(f"line {n}: can't read {line!r}")
            continue
        verb = cmd.split()[0]
        if verb == "rec+" and not prev.startswith("rec"):
            out.append(f"line {n}: rec+ must follow a rec step")
        if "areas" in m.groupdict() and set(m["areas"].split(",")) - AREAS:
            out.append(f"line {n}: unknown screen area")
        if verb == "copy":
            re.compile(re.fullmatch(r"copy \S+ /(.+)/", cmd)[1])
        label = {"copy": 1, "shot": 1, "rec": 2, "rec+": 2}.get(verb)
        if label:
            name = cmd.split()[label]
            if name in labels:
                out.append(f"line {n}: label {name} used twice")
            if open_block and "{n}" not in name:
                out.append(f"line {n}: a label inside repeat needs {{n}}")
            labels.add(name)
        prev = verb
    if open_block:
        out.append("repeat without end")
    missing = {"id", "order", "title", "minutes", "build", "why", "need", "do", "means"} - head.keys()
    if missing:
        out.append("missing " + ", ".join(sorted(missing)))
        return out
    if len(head["means"]) < 2:
        out.append("means: say what each possible result would change, one line each")
    if not head["title"][0].endswith("?"):
        out.append("the title is the question, in plain words")
    if head["id"][0].replace("-", "") != path.stem:
        out.append("the file name must be the id without the dash")
    if head["id"][0] not in known:
        out.append("no protocol has this id")
    return out


def main():
    known = set()
    for p in (LAB / "protocols").glob("T*.md"):
        known |= set(re.findall(r"T-\d{4}", p.read_text(encoding="utf-8")))
    files = sorted((LAB / "app" / "pool").rglob("*.txt"))   # parked ones too
    bad = [f"{f.name}: {x}" for f in files for x in problems(f, known)]
    print("\n".join(bad + [f"{len(files)} test files, {len(bad)} problems"]))
    return 1 if bad or not files else 0


if __name__ == "__main__":
    sys.exit(main())
