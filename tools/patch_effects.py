#!/usr/bin/env python3
"""What a patch touches: for each line of its notes, the library pages, builds, tests and kept results that name the same thing.

  python tools/patch_effects.py research/raw/2026-12-21_official-1.0.0c-notes.txt
  python tools/patch_effects.py <notes.txt> --builds "<folder>"     your builds are there (default: builds/ in your private folder; none: only examples)
  python tools/patch_effects.py <notes.txt> --unmatched             also print the lines that name nothing it knows
  python tools/patch_effects.py <notes.txt> --json

It finds gems, skills from items, uniques, passives, atlas passives, bases, runes and glossary words by name, and modifiers by their words:
the notes describe those without a name. A build counts when a gem, an item, an allocated passive or an item's modifier line is in it.
Sharing a name is a reason to look, not proof of an effect, and a page that depends on a change without naming it isn't found. So read
the unmatched lines too. It says when this copy lacks a table it needs, and which command fetches it. Notes come in by hand (governance/new-patch.md, step 1); this never goes online. Nothing is changed.
"""
from __future__ import annotations

import argparse
import functools
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_xml  # noqa: E402
import db  # noqa: E402
import get  # noqa: E402
import mechanic  # noqa: E402
import paths  # noqa: E402
import tree_path  # noqa: E402

ROOT = paths.ROOT
COMMON = 8          # an everyday word on more library pages than this ("Critical Hit", "Ring") says nothing about one page
SMALL = set("a an and are as at be been by for from had has have if in instead into is it its now of on or per previously that the their this to was were when which while will with you your".split())
LOOKS = re.compile(r"purely (a )?descriptive|just a display|\bvisual(ly)?\b|game performance|\bcrash|did not describe|was missing a description|now display|description\b.*\bonly", re.I)
ORDER = ("gem", "item skill", "unique", "passive", "atlas passive", "base", "rune", "modifier", "glossary")


def changes(text: str) -> list[dict]:
    """Each bullet of the notes with its heading and line number."""
    out, heading = [], ""
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("#"):
            heading = line.lstrip("# ").strip()
        elif m := re.match(r"\s*[-*•]\s+(.*\S)", line):
            out.append({"line": n, "under": heading, "text": m[1]})
    return out


def rows(path: Path) -> list[dict]:
    """A table's rows; none when this copy doesn't have it."""
    return db.rows(path) if path.exists() else []


NEEDS = {"items": "item-mods/socketables.md", "uniques": "uniques/uniques.jsonl", "gems": "skill-gems-1_0/gems", "atlas": "atlas-passives-1_0/nodes.md", "keywords": "keywords/keywords.jsonl"}


def missing() -> list[str]:
    """The kinds of game data (tools/get.py) that this copy lacks, so what they name can't be found."""
    return [kind for kind, file in NEEDS.items() if not (ROOT / "data" / file).exists()]


@functools.lru_cache(maxsize=None)
def tree() -> dict:
    """The passive tree; empty when the PoB engine's files aren't set up."""
    return {i: n for i, n in tree_path.load_tree().items() if isinstance(n, dict)} if tree_path.TREE.exists() else {}


@functools.lru_cache(maxsize=None)
def pages() -> dict[str, str]:
    """The library's pages but the patch pages, which name everything a patch did."""
    folder = ROOT / "research" / "curated"
    return {p.relative_to(folder).with_suffix("").as_posix(): p.read_text(encoding="utf-8") for p in sorted(folder.rglob("*.md"))
            if p.name not in ("INDEX.md", "README.md") and p.parent.name != "patches"}


def spelled(name: str, plural: bool | None = None) -> str:
    """The name as a pattern: whole words, straight or curly apostrophe. A plural counts for longer names ("Explosive Shots"), not for "Barrages"."""
    many = r"(?:s|es)?" if (" " in name if plural is None else plural) else ""
    return r"(?<![\w-])" + re.escape(name).replace("'", "['’]") + many + r"(?![\w-]|['’]\w{2,})"


def spread(name: str) -> int:
    """How many library pages use the word, one or several."""
    word = re.compile(spelled(re.sub(r"s$", "", name), plural=True))
    return sum(bool(word.search(t)) for t in pages().values())


@functools.lru_cache(maxsize=None)
def known() -> dict[str, set[str]]:
    """Name -> what kinds of thing have it."""
    out: dict[str, set[str]] = defaultdict(set)
    for p in (ROOT / "data" / "skill-gems-1_0" / "gems").glob("*.md"):
        out[p.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()].add("gem")
    for u in rows(ROOT / "data" / "uniques" / "uniques.jsonl"):
        out[u["name"]].add("unique")
        for s in u.get("grants_skills", []):
            out[re.sub(r"^Level \S+ ", "", s)].add("item skill")
    for n in tree().values():
        if n.get("name") and tree_path.kind(n) in ("notable", "keystone"):
            out[n["name"]].add("passive")
    atlas = ROOT / "data" / "atlas-passives-1_0" / "nodes.md"
    for line in atlas.read_text(encoding="utf-8").splitlines() if atlas.exists() else ():
        if (cells := [c.strip() for c in line.strip("| ").split("|")]) and len(cells) == 5 and cells[1] not in ("Name", "---"):
            out[cells[1].split(":")[0]].add("atlas passive")
    for b in rows(ROOT / "data" / "item-bases" / "bases.jsonl"):
        out[b["name"]].add("base")
    for r in rows(ROOT / "data" / "item-mods" / "socketables.md"):
        out[r["Socketable"]].add("rune")
    words = {r["term"] for r in rows(ROOT / "data" / "keywords" / "keywords.jsonl")}
    for w in words - set(out):
        if len(w) > 4 and 1 <= spread(w) <= COMMON:
            out[w].add("glossary")
    plain = {n for n, k in out.items() if " " not in n and not k & {"gem", "item skill", "unique", "glossary"} and spread(n) > COMMON}
    return {n: k for n, k in out.items() if len(n) > 3 and n not in plain}


@functools.lru_cache(maxsize=None)
def finder() -> re.Pattern:
    return re.compile("|".join(spelled(n) for n in sorted(known(), key=len, reverse=True)))


def named(text: str) -> dict[str, set[str]]:
    """The things a line names. "Volcano" at its start could be an ordinary word, so there it needs a second word or a gem's name."""
    out = {}
    for m in finder().finditer(text):
        name = next((n for n in (m[0], re.sub(r"s$", "", m[0]), re.sub(r"es$", "", m[0])) if n.replace("’", "'") in known()), None)
        if name:
            name = name.replace("’", "'")
            if m.start() or " " in name or known()[name] & {"gem", "unique"}:
                out[name] = known()[name]
    return out


def stems(text: str) -> set[str]:
    """Content words cut to a common form: Leeched and Leech, Blows and Blow."""
    return {re.sub(r"(ed|es|s|ing)$", "", w) for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in SMALL}


@functools.lru_cache(maxsize=None)
def modifiers() -> list[tuple[str, str, set[str]]]:
    return [(name, text, w) for name, text in mechanic.lines()["modifiers"] if len(w := stems(text)) >= 4]


def described(text: str) -> list[tuple[str, str]]:
    """Modifiers all of whose words are in a line about a modifier; of nested ones only the fullest."""
    if not re.search(r"\bmodifiers?\b|\bsuffix|\bprefix|\benchant", text, re.I) or re.search(r"\b(Map|Monster) Modifier", text):
        return []
    have = stems(text)
    hits = [(name, t, w) for name, t, w in modifiers() if w <= have]
    return [(name, t) for name, t, w in hits if not any(w < other for _, _, other in hits)]


class Build:
    """What a saved build holds: gem names, item text, passive names."""

    def __init__(self, path: Path):
        root = build_xml.parse(path).getroot()
        self.gems = {g.get("nameSpec", "") for g in root.iter("Gem")}
        self.items = [re.sub(r"\{[^}]*\}", "", "\n".join(filter(None, i.itertext()))) for i in root.iter("Item")]
        ids = {int(x) for s in root.iter("Spec") for x in (s.get("nodes") or "").split(",") if x.strip().isdigit()}
        self.passives = {tree()[i]["name"] for i in ids if i in tree() and tree()[i].get("name")}

    def has(self, name: str, kinds: set[str]) -> str | None:
        if kinds & {"gem", "item skill"} and name in self.gems:
            return "skill"
        if kinds & {"passive"} and name in self.passives:
            return "passive"
        if kinds & {"unique", "base", "rune", "item skill", "passive"} and any(re.search(rf"^\s*(Rune: |.*Skill: |Allocates )?.*{spelled(name)}", i, re.M) for i in self.items):
            return "item"
        return None

    def rolls(self, text: str) -> bool:
        line = re.sub(r"\\?\(?[\d.]+(?:\\?-[\d.]+)?\\?\)?", r"\\(?[\\d.]+(?:-[\\d.]+)?\\)?", re.escape(text))
        return any(re.search(line, i, re.I) for i in self.items)


def builds(folder: Path | None) -> dict[str, Build]:
    out = {}
    for title, root in (("examples", ROOT / "examples"), ("yours", folder)):
        for p in sorted(root.rglob("*.xml")) if root and root.is_dir() else ():
            if "archive" not in {x.lower() for x in p.relative_to(root).parts}:
                try:
                    out[f"{title}: {p.relative_to(root).as_posix()}"] = Build(p)
                except Exception as e:   # one broken file must not hide what the others hold
                    print(f"could not read {p}: {e}", file=sys.stderr)
    return out


def kept() -> dict[str, str]:
    """Test protocols and the ledgers of verdicts, combinations and predictions, by id."""
    out = {f"test {m[0]}": p.read_text(encoding="utf-8") for p in sorted((ROOT / "projects" / "test-lab" / "protocols").glob("T*.md")) if (m := re.match(r"T\d+", p.name))}
    for name in ("verdicts", "combos", "predictions"):
        for p in paths.ledger(name):
            out |= {r["id"]: json.dumps(r, ensure_ascii=False) for r in rows(p)}
    return out


def affected(text: str, saved: dict[str, Build], results: dict[str, str] | None = None) -> list[dict]:
    """Each change with what it names and where that turns up."""
    out, results = [], kept() if results is None else results
    for c in changes(text):
        things = named(c["text"])
        mods = described(c["text"])
        c["names"] = {n: sorted(k, key=ORDER.index) for n, k in things.items()}
        c["modifiers"] = [{"where": w, "text": t} for w, t in mods]
        c["looks_only"] = bool(LOOKS.search(c["text"]))
        pats = {n: re.compile(spelled(n)) for n in things}
        c["pages"] = {p: hit for p, t in pages().items() if (hit := [n for n, x in pats.items() if x.search(t)])}
        for _, mod in mods:
            line = re.sub(r"[\d.()-]+", "#", mod)
            for p, t in pages().items():
                if line in re.sub(r"[\d.()-]+", "#", t):
                    c["pages"].setdefault(p, []).append(mod)
        c["builds"] = {b: hit for b, x in saved.items() if (hit := [f"{n} ({how})" for n, k in things.items() if (how := x.has(n, k))] + [m for _, m in mods if x.rolls(m)])}
        c["kept"] = {i: hit for i, t in results.items() if (hit := [n for n, x in pats.items() if things[n] != {"glossary"} and x.search(t)])}
        out.append(c)
    return out


def listing(title: str, found: list[dict], key: str, most: int = 6, keep=lambda place: True) -> None:
    where = defaultdict(list)
    for c in found:
        for place, names in c[key].items():
            if keep(place):
                where[place] += [f"{n} (line {c['line']})" for n in names]
    print(f"\n{title}: {len(where) or 'none'}")
    for place, names in sorted(where.items(), key=lambda x: (-len(x[1]), x[0])):
        names = list(dict.fromkeys(names))
        print(f"  {place}: {', '.join(names[:most])}" + (f" and {len(names) - most} more" if len(names) > most else ""))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("notes", type=Path)
    p.add_argument("--builds", metavar="FOLDER")
    p.add_argument("--unmatched", action="store_true")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if not a.notes.is_file():
        p.error(f"there is no file {a.notes}")
    if a.builds and a.builds != "none" and not Path(a.builds).is_dir():
        p.error(f"there is no folder {a.builds}")
    saved = builds(None if a.builds == "none" else Path(a.builds) if a.builds else paths.private("builds"))
    found = affected(a.notes.read_text(encoding="utf-8"), saved)
    if not found:
        p.error("no list lines in that file: it reads lines that start with - or *")
    lacks = missing()
    if a.json:
        if lacks:
            print(f"NOT COMPLETE: python tools/get.py {' '.join(lacks)}", file=sys.stderr)
        print(json.dumps(found, ensure_ascii=False, indent=1))
        return 0
    if lacks:
        print(f"NOT COMPLETE: this copy has no {', '.join(get.KINDS[k].about for k in lacks)}, so a change to one is not found. Fetch them: python tools/get.py {' '.join(lacks)}")
    if not tree():
        print("WARNING: passives are left out: run python tools/pob_headless.py setup first.")
    real = [c for c in found if (c["names"] or c["modifiers"]) and not c["looks_only"]]
    other = [c for c in found if not (c["names"] or c["modifiers"])]
    print(f"{len(found)} changes: {len(real)} name something in the library's data, {sum(c['looks_only'] for c in found)} only change how something looks or reads, "
          f"{sum(not c['looks_only'] for c in other)} name nothing it knows. {len(saved)} builds read.")
    for c in real:
        print(f"\nline {c['line']}: {c['text'][:220]}{'...' if len(c['text']) > 220 else ''}")
        if c["names"]:
            print("  names: " + ", ".join(f"{n} ({'/'.join(k)})" for n, k in c["names"].items()))
        for m in c["modifiers"]:
            print(f"  modifier: {m['text']} [{m['where']}]")
        for label, key in (("pages", "pages"), ("builds", "builds"), ("kept", "kept")):
            if c[key]:
                places = list(c[key])
                print(f"  {label}: {', '.join(places[:8])}" + (f" and {len(places) - 8} more" if len(places) > 8 else ""))
    listing("LIBRARY PAGES to re-check, most named first", real, "pages", keep=lambda p: not p.startswith("meta/"))
    listing("LADDER PAGES that name one (what was played on a date: only their explanations can be wrong now)", real, "pages", 3, keep=lambda p: p.startswith("meta/"))
    listing("BUILDS that hold a changed thing", real, "builds")
    listing("TESTS AND KEPT RESULTS that name one", real, "kept")
    if a.unmatched:
        print("\nLINES THAT NAME NOTHING IT KNOWS:")
        for c in other:
            if not c["looks_only"]:
                print(f"  line {c['line']}: {c['text']}")
    print("\nA shared name is a reason to look, not proof." + ("" if a.unmatched else " Read the other lines too: --unmatched prints them."))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
