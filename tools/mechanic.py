#!/usr/bin/env python3
"""Everything in 1.0 that affects one mechanic, by what it does to it: raises its maximum, gains it, spends it, scales with it.

  python tools/mechanic.py "Frenzy Charge"
  python tools/mechanic.py "Frenzy Charge" --does maximum gains     only those parts
  python tools/mechanic.py "Tailwind" --from passives uniques       only these sources
  python tools/mechanic.py "reserve enemies' life"                  not the game's own wording: every line with all these words, in any order and form

It reads the game text of every skill and support gem, unique, passive (small ones and ascendancies too), rollable modifier, base
item and rune in this repository's 1.0 data. The parts are sorted by the words of each line, so read the line. Text is no proof of how two
things work together, and what works without naming the mechanic isn't found. A few seconds, no PoB engine. Stdlib only.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import removed  # noqa: E402
import skill_brief  # noqa: E402
import tree_path  # noqa: E402
import toolkit  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
SOURCES = ("skills", "supports", "uniques", "passives", "modifiers", "bases", "runes")
DOES = ("maximum", "spends", "scales with it", "duration", "gains", "other")
SPEND = r"(consum\w*|spend\w*|spent|expend\w*|los(e|es|ing)|remov\w*)"
GAINS = re.compile(r"\bgain|generat|grant|inflict|appl(y|ies)|\bcreat|\bhave (a|an|\d+)\b|\bbuild", re.I)


def pattern(term: str) -> re.Pattern:
    """The term as the game writes it, also shared out: "Power, Frenzy or Endurance Charges"."""
    whole = skill_brief.pattern(term).pattern
    first, _, last = term.rpartition(" ")
    shared = rf"|\b{re.escape(first)}(,| and| or)[^.\n]{{0,40}}{skill_brief.pattern(last).pattern}" if first else ""
    return re.compile(whole + shared, re.I)


def does(line: str, term: str) -> str:
    it = pattern(term).pattern
    if re.search(rf"\bmax(imum)?\b( number of)? ({it})|\bmaximum\b[^.]{{0,30}}({it})", line, re.I):
        return "maximum"
    if re.search(rf"\b(per|for each|for every)\b( \w+){{0,2}} ({it})|\b(if|when|whenever|while|have|has)\b[^.]{{0,30}}(consumed|consume|consuming|spent|spend)\b[^.]{{0,20}}({it})"
                 rf"|\bif [^.]{{0,12}}({it}) (was|is) consumed|\bwhile you have [^.]{{0,12}}({it})", line, re.I):
        return "scales with it"
    if re.search(rf"\b{SPEND}\b(?![^.]*\b(grant|gain)[^.]*({it}))[^.]{{0,60}}({it})|({it})(?! per)[^.]{{0,12}}\b(consumed|spent|removed)\b", line, re.I):
        return "spends"
    if re.search(rf"({it})[^.]{{0,15}} duration|duration[^.]{{0,20}}({it})", line, re.I):
        return "duration"
    return "gains" if GAINS.search(line) else "other"


def lines() -> dict[str, list[tuple[str, str]]]:
    """Source -> (name, one line of its text)."""
    out: dict[str, list[tuple[str, str]]] = {s: [] for s in SOURCES}
    known = skill_brief.everything()
    for kind in ("skills", "supports", "uniques"):
        out[kind] = [(name, re.sub(r"^[-*>\s]+|`", "", line)) for name, text in known[kind] for line in re.split(r"\n| / |; ", text)]
    small = defaultdict(int)
    for n in tree_path.load_tree().values() if tree_path.here() else ():
        if isinstance(n, dict) and n.get("name"):
            where = f", {n['ascendancyName']}" if n.get("ascendancyName") else ""
            for line in tree_path.stats(n):
                small[f"{n['name']} ({tree_path.kind(n)}{where})", line] += 1
    out["passives"] = [(name + (f" x{n}" if n > 1 else ""), line) for (name, line), n in small.items()]
    best: dict[tuple, dict] = {}
    for m in db.rows(DATA / "item-mods" / "mods.jsonl"):
        key = m["domain"], m["generation_type"], m["family"], re.sub(r"[\d.()+-]+", "#", m["text"])
        if m["pools"] and (key not in best or m["ilvl"] > best[key]["ilvl"]):
            best[key] = m
    for (domain, side, *_), m in best.items():
        pools = m["pools"]
        side = "corruption upgrade" if side == "unique" else side
        where = ", ".join(pools[:4]) + (f" and {len(pools) - 4} more" if len(pools) > 4 else "")
        out["modifiers"].append((f"{'' if domain == 'item' else domain + ' '}{side}, item level {m['ilvl']}, on {where}", m["text"].replace("\n", " / ")))
    for b in db.rows(DATA / "item-bases" / "bases.jsonl"):
        if b["release_state"] == "released" and not removed.removed_base(b["name"]):
            out["bases"] += [(b["name"], text if isinstance(text, str) else text.get("text", "")) for text in b["implicits"]]
    for row in db.rows(DATA / "item-mods" / "socketables.md"):
        if removed.removed_base(row["Socketable"]):
            continue
        slot = re.sub(r"\[[^]|]*[|]([^]]*)\]", r"\1", row["Target"].replace("\\", ""))
        for text in (row["Grants"], f"Bonded: {row['Bonded']}" if row["Bonded"] else ""):
            out["runes"].append((f"{row['Socketable']} in {slot}", text))
    return out


def affecting(term: str, sources=SOURCES) -> dict[str, dict[str, list[tuple[str, str]]]]:
    """What it does -> source -> (name, line)."""
    p, out = pattern(term), {d: defaultdict(list) for d in DOES}
    for source, rows in lines().items():
        if source in sources:
            for name, line in dict.fromkeys(rows):
                if p.search(line):
                    out[does(line, term)][source].append((name, line.strip()))
    return out


def any_kind(term: str, sources=SOURCES) -> list[tuple[str, str]]:
    """Lines about charges of no named kind, which may include the one asked for."""
    if not re.search(r"\bcharges?$", term, re.I):
        return []
    kinds = re.compile(r"(random|any|all|each|another|other|different|every)( type of| kind of)? charges?\b(?! (gained|used))", re.I)
    return [(name, line.strip()) for source, rows in lines().items() if source in sources for name, line in dict.fromkeys(rows)
            if kinds.search(line) and not pattern(term).search(line) and not re.search("flask|charm", line, re.I)]


SMALL = {"a", "an", "the", "of", "on", "in", "to", "for", "from", "by", "with", "and", "or", "your", "you", "my", "that", "what", "which", "is", "are", "any", "every", "all", "source",
         "sources", "gives", "give", "does"}


SAME = {"enem": "enem|target|monster|foe", "target": "enem|target", "foe": "enem|target", "monster": "enem|target|monster"}     # words the game uses for one thing


def stems(term: str) -> list[str]:
    """What is left of each word whatever its form: reserve, reserved and reservation are "reserv"."""
    words = [w.removesuffix("'s") for w in re.findall(r"[a-z][a-z']+", term.lower().replace("s' ", "s "))]
    return [re.sub(r"(ations?|ings?|ies|ied|ions?|es|ed|e|y|s)$", "", w) if len(w) > 4 else w.removesuffix("s") if len(w) > 3 else w for w in words if w not in SMALL]


def loosely(term: str, sources=SOURCES) -> list[tuple[str, str, str]]:
    """(source, name, line) of every line that has all the words of the term, in any order and form, but not the term itself."""
    want, exact = [re.compile(rf"\b(?:{SAME.get(w) or re.escape(w)})", re.I) for w in stems(term)], pattern(term)
    if len(want) < 2:
        return []
    return [(source, name, line.strip()) for source, rows in lines().items() if source in sources for name, line in dict.fromkeys(rows)
            if all(w.search(line) for w in want) and not exact.search(line)]


def every_source(term: str) -> list[tuple[str, str, str]]:
    """(source, name, line) of all that names this mechanic, in the game's wording or only in all its words. For find.py."""
    named = [(source, name, line) for by in affecting(term).values() for source, rows in by.items() for name, line in rows]
    return named + loosely(term)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("term")
    ap.add_argument("--does", nargs="+", choices=[d.split()[0] for d in DOES])
    ap.add_argument("--from", dest="sources", nargs="+", choices=SOURCES, default=SOURCES)
    a = ap.parse_args()
    found = affecting(a.term, a.sources)
    meaning = next((text for t, text in skill_brief.terms().items() if t.lower().rstrip("s") == a.term.lower().rstrip("s")), None)
    if meaning:
        print(f"{a.term}: {meaning.splitlines()[0]}")
    total = 0
    for what, by in found.items():
        if a.does and what.split()[0] not in a.does:
            continue
        n = sum(map(len, by.values()))
        total += n
        if not n:
            continue
        print(f"\n## {what} ({n})")
        for source, rows in by.items():
            print(f"{source}:")
            for name, line in rows:
                print(f"  {name}: {line}")
    generic = any_kind(a.term, a.sources) if not a.does else []
    if generic:
        print(f"\n## charges of no named kind, which may include it ({len(generic)})")
        for name, line in generic:
            print(f"  {name}: {line}")
    loose = loosely(a.term, a.sources) if not a.does else []
    if loose:
        print(f"\n## all of these words, in another order or form ({len(loose)})")
        for source, name, line in loose:
            print(f"  {name} ({source}): {line}")
    if not total and not generic and not loose:
        print(f"nothing in the 1.0 text names {a.term!r}. Try the game's own word (python tools/find.py \"{a.term}\"). {toolkit.DECIDE}")
        return 1
    if not tree_path.here():
        print("NOT COMPLETE: this copy has no passive tree yet (python tools/setup_toolkit.py)")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
