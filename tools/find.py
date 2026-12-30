#!/usr/bin/env python3
"""Search the whole harness and read only the section or row that answers the question.

  python tools/find.py "Blink cooldown"              best matches, each with its ref, confidence and version
  python tools/find.py "Blink cooldown" --open 2     print only match 2
  python tools/find.py --open mechanics/bleed#numbers    print one section by its ref
  python tools/find.py --open mechanics/bleed       print the page's summary and its section refs
  python tools/find.py "memory reading" --kind decision,ledger     only some kinds of source
  python tools/find.py --uniques --new --for "chayula poison build"     filter uniques instead of searching text
  python tools/find.py --uniques --mech minion --slot helmet --max-level 60
  python tools/find.py --node "Insightfulness"       one passive's PoB results, summed up from 38,000 rows

The files are the only source of truth. The index is built in memory on every run and never saved, so
it always matches the files in this copy. Like every tool, it warns when the copy is behind main
(tools/toolkit.py).

Order of results: exact gem, unique, base, rune and keyword names first when the question is mostly
that name; then text matches, where library pages, decisions, tests and ledgers beat sorted notes, and
raw captures come last. A label such as [library, likely, unreviewed, 1.0.0] says how far to trust a
match: `unreviewed` pages may be used with their confidence stated (CLAUDE.md), STALE ones
are not current. Tests and PoB-vs-game rows also say how their answer is known (tools/known_by.py): in-game
measurement, PoB result, theoretical or unverified.

Limits (scores: tools/tests/find_benchmark.json):
- It matches words (word endings ignored), not meaning. If nothing fits, try the game's own term.
- It doesn't know the conversation. "this tree" or "that flask" means nothing to it: name the build,
  skill or item in the question.
- The right answer is often shown but not first: of 13 questions it was never tuned on, 12 showed it, 10
  in the top 3 and 5 first. Read all the refs before opening one. A name that is a small part of a long
  question comes last, under the text matches.
- No match is not proof that the harness, or the game, lacks something.

Not searched: item modifiers (tools/mods.py), prices (tools/prices.py), rare listings
(tools/listings.py), project memory and the shared folder. Stdlib only.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sqlite3
import statistics
import sys
from pathlib import Path

import blind
import db
import known_by
import obtainable
import paths
import toolkit

ROOT = Path(__file__).resolve().parent.parent
MAX_OUTPUT = 6000      # characters --open prints unless --all is given
MAX_SNIPPET = 220      # characters of text shown per match
PER_SOURCE = 2         # matches one page may take in a result list

# How much a match counts by where it comes from. Tuned on the tuning set in tools/tests/find_questions.json.
WEIGHT = {"library": 1.6, "decision": 1.3, "test": 1.2, "ledger": 1.2, "keyword": 1.0, "gem": 1.0, "unique": 1.0, "affinity": 1.0,
          "ascendancy": 1.0, "passive": 0.8, "base": 0.8, "rune": 0.8, "project": 0.9, "dataset": 0.8, "rules": 0.8, "sorted": 0.8,
          "ladder": 0.5, "raw": 0.5}
# What every copy has once it is set up. The glossary and your own ledgers can be absent for good (governance/setup.md).
DATA_FILES = ("data/uniques/uniques.jsonl", "data/item-bases/bases.jsonl",
              "data/item-mods/socketables.md", "data/skill-gems-1_0/gems")
UNEVALUATED = "UNEVALUATED: no published stats"
NAMED = ("gem", "unique", "affinity", "keyword", "base", "rune", "passive")
# Player words the game's own text doesn't use.
ALIASES = {"fiery": "ignited"}
STOP = set("""a about all also an and any are as at be by can could did do does find for from get give go have he her his how i
if in is it its just like lol make many me most much my need no not numbers of on or our out so some stats text that the their them then there
theres these they this to up us use want was we well were what whats when where which who why will with would you your""".split())
# Stats that serve a build word without naming it, for --for. Poison comes from physical and chaos hits (mechanics/poison).
RELATED = {"poison": ["chaos", "withered"], "bleed": ["physical"], "ignite": ["fire"]}


# --- reading the files ------------------------------------------------------
def front_matter(text: str) -> tuple[dict[str, str], int]:
    """(keys, offset where the body starts)"""
    if not text.startswith("---\n"):
        return {}, 0
    end = text.find("\n---", 4)
    if end == -1:
        return {}, 0
    keys = dict(re.findall(r"^([A-Za-z_]+):[ \t]*(.*)$", text[4:end], re.M))
    body = text.find("\n", end + 4)
    return {k: v.strip().strip('"') for k, v in keys.items()}, len(text) if body == -1 else body + 1


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"['’`]", "", text.lower())).strip("-")


def kind_of(rel: str) -> str | None:
    """Kind of a markdown file, or None when it is not searched."""
    parts = rel.split("/")
    if parts[-1] == "INDEX.md" or parts[0] in ("vendor", "local"):
        return None
    if parts[0] == "research":
        return {"curated": "library", "sorted": "sorted", "raw": "raw"}.get(parts[1])
    if parts[0] == "data":
        if parts[1] == "skill-gems-1_0":
            return "gem" if parts[2] == "gems" else "dataset" if len(parts) == 3 else None
        if parts[1] in ("uniques", "item-bases", "item-mods", "prices"):  # their rows are read from the data files
            return "dataset" if parts[-1] == "README.md" else None
        return {"ascendancies": "ascendancy", "ladder": "ladder"}.get(parts[1], "dataset")
    if parts[0] == "projects":
        return "test" if "protocols" in parts else "project"
    if parts[0] == "tools":
        return None
    return {"decisions": "decision", "ledgers": "ledger"}.get(parts[0], "rules")


def meta(kind: str, fm: dict[str, str]) -> dict[str, str | None]:
    """What a reader must know before trusting a record, as separate fields. None means the file doesn't say."""
    reviewed = None
    if kind == "library":
        reviewed = "unreviewed" if fm.get("reviewed", "pending") == "pending" else "reviewed"
    elif kind in ("sorted", "raw"):
        reviewed = "not reviewed, verify only"
    return {"kind": kind, "confidence": fm.get("confidence") or None, "reviewed": reviewed, "status": fm.get("status") or None,
            "game_version": fm.get("game_version") or None, "known_by": fm.get("known_by") or None}


def label(m: dict[str, str | None]) -> str:
    """The fields of meta() as the one line shown with a match."""
    kind, stale = m["kind"], m["status"] == "stale"
    if kind == "library":
        bits = [m["confidence"] or "unknown confidence", m["reviewed"]]
    elif kind in ("sorted", "raw"):
        bits = [m["reviewed"]]
    elif kind in ("unique", "affinity", "keyword", "base", "rune", "ascendancy", "passive"):
        bits = [m["status"] or "game data"]
    elif m["known_by"]:  # a test says how far it got in it; "measured" and "unverified" would repeat it
        bits = [m["confidence"] if m["confidence"] in ("confirmed", "likely") else None, m["known_by"]]
    else:
        bits = [m["confidence"] or (None if stale else m["status"])]
    version = "version unknown" if m["game_version"] == "unknown" else m["game_version"]
    return ", ".join(b for b in [kind, *bits, "STALE" if stale else None, version] if b)


def ledger_files(name: str) -> list[Path]:
    """The files with a ledger's rows: the toolkit's own (ROOT is this copy, or a made-up one in a test), then yours."""
    kept = ROOT / "ledgers" / f"{name}.jsonl"
    return [*([kept] if kept.is_file() else []), *paths.parts(paths.private("ledgers", kept.name))]


def jsonl(rel: str, files: list[Path] | None = None):
    n = 0
    # A private ledger is one file per session that added to it, so hundreds: read side by side, since a shared folder answers slowly.
    for text in paths.read_all(paths.parts(ROOT / rel) if files is None else files):
        for n, line in enumerate(io.StringIO(text), n + 1):
            if line.strip():
                yield n, json.loads(line)


def dataset_version(name: str) -> str:
    """The game version a dataset in data/ says it describes."""
    readme = ROOT / "data" / name / "README.md"
    fm = front_matter(readme.read_text(encoding="utf-8"))[0] if readme.exists() else {}
    return fm.get("game_version") or "unknown"


def page_records(path: Path, kind: str, gem_version: str = "unknown"):
    """One record for the page's summary and one per section."""
    rel = path.relative_to(ROOT).as_posix()
    text = path.read_text(encoding="utf-8")
    fm, start = front_matter(text)
    body = text[start:]
    h1 = re.search(r"^# (.+)$", body, re.M)
    title = fm.get("title") or (h1[1] if h1 else rel)
    ref = fm.get("id") or rel.removesuffix(".md")
    if kind == "gem":
        status = re.search(r"\*\*Data status:\*\* (.*)", body)
        fm = {"status": status[1] if status else "", "game_version": gem_version}
        yield (kind, f"gem/{path.stem}", title, "", body.strip(), rel, 1, meta(kind, fm))
        return
    if kind == "raw":  # verification only: findable by what it is about, read in place
        yield (kind, ref, title, "", (fm.get("summary", "") + "\n" + body[:1500]).strip(), rel, 1, meta(kind, fm))
        return
    claims = known_by.parse(fm["known_by"]) if kind == "test" and fm.get("known_by") else None
    tag = meta(kind, fm | {"known_by": known_by.for_test(fm.get("status", ""), claims)} if claims else fm)
    if fm.get("summary"):
        yield (kind, ref, title, "", fm["summary"], rel, 1, tag)
    first = text[:start].count("\n") + 1
    # A # inside a code block is not a heading.
    marks, fenced, pos = [], False, 0
    for line in body.splitlines(keepends=True):
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and re.match(r"#{1,3} \S", line):
            marks.append((pos, line.lstrip("#").strip(), pos + len(line)))
        pos += len(line)
    if not marks and body.strip() and not fm.get("summary"):
        marks = [(0, title, 0)]
    seen: dict[str, int] = {}
    for i, (at, head, content) in enumerate(marks):
        section = body[content:marks[i + 1][0] if i + 1 < len(marks) else len(body)].strip()
        if not section:
            continue
        key = slug(head)
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            key += f"-{seen[key]}"
        test = re.match(r"T-\d{4}", head)
        about = meta(kind, fm | {"known_by": known_by.for_test(fm.get("status", ""), claims, test[0])}) if claims and test else tag
        yield (kind, f"{ref}#{key}", title, head, section, rel, first + body[:at].count("\n"), about)


def unique_text(u: dict) -> str:
    # Lines the game offers as either/or are kept as lists.
    mods = [" / ".join(m) if isinstance(m, list) else m for key in ("implicit", "explicit", "cultivated_mods", "utility_lines", "hidden_lines")
            for m in u.get(key) or []]
    head = [f"{u['base_type']} ({u['item_class']}), {u['requirements']}" if u["base_type"] else "stats not published"]
    if u["grants_skills"]:
        head.append("Grants skill: " + ", ".join(u["grants_skills"]))
    if u.get("second_names"):
        head.append("Also called: " + ", ".join(u["second_names"]))
    if u.get("some_copies"):
        mods.append("Only some copies have: " + "; ".join(u["some_copies"]))
    return "\n".join(head + mods + [f"1.0 change vs 0.5: {u['change_0_5_to_1_0'] or 'unknown'}"])


def passive_text(r: dict) -> str:
    more = [f"Anoint: {', '.join(r['anoint'])}"] if r.get("anoint") else []
    return "\n".join([*r["stats"], *more, *([f"Only once you have: {r['needs']}"] if r.get("needs") else [])])


def data_records():
    fm = {"game_version": dataset_version("uniques")}
    rel = "data/uniques/uniques.jsonl"
    for n, u in jsonl(rel):
        yield ("unique", f"unique/{slug(u['name'])}", u["name"], u["slot"], unique_text(u), rel, n,
               meta("unique", fm | {"status": UNEVALUATED if u["stats"] == "not-published" else ""}))
    rel, fm = "data/affinities/affinities.jsonl", {"game_version": dataset_version("affinities")}
    for n, a in jsonl(rel) if (ROOT / rel).exists() else ():
        need = f"Each equipped item with a modifier tagged {a['tag']} adds the next bonus:"
        yield ("affinity", f"affinity/{a['id']}", a["name"], a["tag"], "\n".join([need, *(f"{i}. {b}" for i, b in enumerate(a["bonuses"], 1))]), rel, n, meta("affinity", fm))
    rel = "data/keywords/keywords.jsonl"
    for n, k in jsonl(rel):  # the source page states no version; some rows are checked against the client's own table
        yield ("keyword", k["id"], k["term"], "", k["text"], rel, n,
               meta("keyword", {"game_version": dataset_version("keywords"), "status": "game data" if k.get("client") else "game data, version likely"}))
    fm = {"game_version": dataset_version("passives-1_0")}
    rel, seen = "data/passives-1_0/passives.jsonl", {}
    for n, r in jsonl(rel) if (ROOT / rel).exists() else ():
        if r["kind"] not in ("keystone", "notable", "jewel socket"):   # hundreds of small ones share a few names: --node has them
            continue
        key = slug(r["name"])
        seen[key] = seen.get(key, 0) + 1
        yield ("passive", f"passive/{key}" + (f"-{seen[key]}" if seen[key] > 1 else ""), r["name"], r["kind"], passive_text(r), rel, n, meta("passive", fm))
    fm = {"game_version": dataset_version("item-bases")}
    rel = "data/item-bases/bases.jsonl"
    for n, b in jsonl(rel):
        if b["release_state"] != "released" and not b.get("made_from") or b["name"].startswith("["):
            continue
        implicits = [i["text"] for i in b.get("implicits") or []]
        never = obtainable.never_rare().get(b["name"])
        text = "\n".join([f"{b['class_name']}, " + (f"no rare can have it: {never}" if never else f"drops from level {b['drop_level']}"), *implicits])
        yield ("base", f"base/{b['id'].rsplit('/', 1)[-1]}", b["name"], b["class_name"], text, rel, n, meta("base", fm))
    fm = {"game_version": dataset_version("item-mods")}
    rel = "data/item-mods/socketables.md"
    path = ROOT / rel
    if path.exists():
        rows: dict[str, list] = {}
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line)[1:-1]]
            if len(cells) == 7 and cells[0] != "Socketable" and not cells[0].startswith("-"):
                rows.setdefault(cells[0], [n, cells[1], []])[2].append(
                    f"{cells[4]}: {cells[5]}" + (f" (bonded: {cells[6]})" if cells[6] else ""))
        for name, (n, sort, lines) in rows.items():
            yield ("rune", f"rune/{slug(name)}", name, sort, "\n".join(lines), rel, n, meta("rune", fm))
    names = {p.name.split(".")[0] for folder in (ROOT / "ledgers", paths.private("ledgers")) for p in folder.glob("*.jsonl")}
    for name in sorted(names - {"pob-deltas"}):  # its 38,000 measurements are for --node
        rel, seen = f"ledgers/{name}.jsonl", set()
        for n, r in jsonl(rel, ledger_files(name)):
            if r["id"] in seen:  # one of your combos that this toolkit now ships
                continue
            seen.add(r["id"])
            title = str(r.get("subject") or r.get("claim") or r.get("change") or r.get("mechanic") or r["id"])
            text = "\n".join(f"{k}: {json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v}"
                             for k, v in r.items() if k not in ("id", "by", "game_version", "confidence", "watch"))
            yield ("ledger", r["id"], title, name, text, rel, n,
                   meta("ledger", r | {"known_by": str(known_by.for_row(name, r) or "")}))


def records():
    folders = ("research", "data", "decisions", "governance", "ledgers", "projects", "gaps")
    paths = [p for f in folders for p in sorted((ROOT / f).rglob("*.md"))] + sorted(ROOT.glob("*.md"))
    gems = dataset_version("skill-gems-1_0")
    for path in paths:
        rel = path.relative_to(ROOT).as_posix()
        kind = None if "/_" in rel or "/templates/" in rel else kind_of(rel)
        if kind:
            yield from page_records(path, kind, gems)
    yield from data_records()


# --- searching --------------------------------------------------------------
class Index:
    COLS = "kind, ref, title, head, body, path, line, label"

    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("create virtual table t using fts5(kind unindexed, ref unindexed, title, head, body, path unindexed, "
                        "line unindexed, label unindexed, meta unindexed, tokenize='porter unicode61 remove_diacritics 2')")
        self.db.executemany("insert into t values (?,?,?,?,?,?,?,?,?)",
                            ((*r[:7], label(r[7]), json.dumps(r[7])) for r in records()))
        self.names: dict[tuple[str, ...], list[int]] = {}
        self.name_words: dict[str, set[int]] = {}
        for rowid, title, kind in self.db.execute(f"select rowid, title, kind from t where kind in ({','.join('?' * len(NAMED))})", NAMED):
            words = tuple(tokens(title))
            self.names.setdefault(words, []).append(rowid)
            for w in words if kind != "passive" else ():   # a thousand passives have everyday words for names
                self.name_words.setdefault(w, set()).add(rowid)

    def row(self, rowid: int) -> tuple:
        return self.db.execute(f"select {self.COLS} from t where rowid = ?", (rowid,)).fetchone()

    def named(self, question: str, kinds=None) -> tuple[list[tuple], list[tuple]]:
        """(rows the question is mostly naming, rows it only mentions)"""
        words = tokens(question)
        content = [w for w in words if w not in STOP and not w.isdigit()]
        found, covered, taken = [], set(), set()
        for size in range(min(6, len(words)), 0, -1):  # longest name first, so Culling Strike II beats Culling Strike
            for i in range(len(words) - size + 1):
                span = set(range(i, i + size))
                ids = self.names.get(tuple(words[i:i + size]))
                if not ids or span & taken or (size == 1 and (words[i] in STOP or len(words[i]) < 4)):
                    continue
                taken |= span
                covered |= {words[j] for j in span if words[j] not in STOP}
                found += ids
        rows = [r for r in map(self.row, found) if not kinds or r[0] in kinds]
        # Half a name that belongs to one thing only, such as "lavianga's".
        partial = [self.row(next(iter(self.name_words[w]))) for w in dict.fromkeys(content)
                   if w not in covered and len(w) >= 6 and len(self.name_words.get(w, ())) == 1]
        partial = [r for r in partial if not kinds or r[0] in kinds]
        if content and len(covered) * 2 >= len(set(content)):
            return rows, partial
        return [], [r for r in rows if r[0] != "passive" or " " in r[2]] + partial

    def text(self, question: str, kinds=None, limit: int = 200) -> list[tuple]:
        words = [w for w in tokens(question, split=True) if w not in STOP and len(w) > 1]
        words += [ALIASES[w] for w in words if w in ALIASES]
        if not words:
            return []
        match = " OR ".join(f'"{w}"' for w in dict.fromkeys(words))
        score = "bm25(t, 0, 0, 4, 2, 1)"
        only = f"and kind in ({','.join('?' * len(kinds))})" if kinds else ""  # before the limit, or common words hide a kind
        rows = self.db.execute(f"select {self.COLS}, {score} from t where t match ? {only} order by {score} limit ?",
                               (match, *(kinds or ()), limit)).fetchall()
        return [r[:8] for r in sorted(rows, key=lambda r: r[8] * WEIGHT.get(r[0], 1.0))]

    def search(self, question: str, n: int = 5, kinds=None) -> list[tuple]:
        """Up to n rows, best first, then up to 3 things the question only mentions by name."""
        first, mentioned = self.named(question, kinds)
        out, count, seen = [], {}, set()
        who, self.kept_back = blind.subject(), 0
        days = re.compile(r"^D-ladder/(\d{4}-\d\d-\d\d)/")
        newest = "" if re.search(r"\d{4}-\d\d-\d\d", question) else max([m[1] for (r,) in self.db.execute("select ref from t where ref like 'D-ladder/2%'") if (m := days.match(r))], default="")
        for r in first[:n] + self.text(question, kinds):
            source = r[1].split("#")[0]
            if newest and (m := days.match(r[1])) and m[1] < newest:
                continue  # an older ladder snapshot: name its date to get it
            if r[1] in seen or count.get(source, 0) >= PER_SOURCE:
                continue
            if blind.hides(r[0], r[1], f"{r[2]} {r[3]} {r[4]}", who):
                self.kept_back += 1
                continue
            seen.add(r[1])
            count[source] = count.get(source, 0) + 1
            out.append(r)
            if len(out) == n:
                break
        return out + [r for r in mentioned if r[1] not in seen and not blind.hides(r[0], r[1], f"{r[2]} {r[3]} {r[4]}", who)][:3]

    def meta(self, row: tuple) -> dict[str, str | None]:
        """kind, confidence, reviewed, status and game_version of a row, as separate fields."""
        return json.loads(self.db.execute("select meta from t where ref = ?", (row[1],)).fetchone()[0])

    def near(self, ref: str) -> list[str]:
        """Refs that look like a mistyped one: the page's own sections, or the same name elsewhere."""
        page, _, _ = ref.partition("#")
        refs = [r for (r,) in self.db.execute("select ref from t")]
        same = [r for r in refs if r.lower().startswith(page.lower() + "#")]
        return same or [r for r in refs if "#" not in r and page.lower().rsplit("/", 1)[-1] in r.lower()]

    def open(self, ref: str) -> list[tuple]:
        """The record with this ref, or a page's summary and sections."""
        want = ref.strip()
        rows = self.db.execute(f"select {self.COLS} from t where ref = ? collate nocase", (want,)).fetchall()
        if "#" not in want:
            rows += self.db.execute(f"select {self.COLS} from t where substr(ref, 1, ?) = ? collate nocase", (len(want) + 1, want + "#")).fetchall()
        return rows


def tokens(text: str, split: bool = False) -> list[str]:
    """Lower-case words. An apostrophe is dropped (Lavianga's -> laviangas), or with split it separates, as the text index does."""
    return re.findall(r"[a-z0-9]+", re.sub(r"['’]", " " if split else "", text.lower()))


def snippet(body: str, question: str) -> str:
    """The lines that hold most of the question's words."""
    words = {w[:5] for w in tokens(question, split=True) if w not in STOP and len(w) > 1}
    lines = [re.sub(r"\s+", " ", line).strip() for line in body.splitlines() if re.search(r"\w", line)]
    if not lines:
        return ""
    best = max(range(len(lines)), key=lambda i: (len({w for w in words if w in lines[i].lower()}), -i))
    text = " / ".join(lines[best:best + 3])
    return text if len(text) <= MAX_SNIPPET else text[:MAX_SNIPPET].rsplit(" ", 1)[0] + " ..."


# --- what this copy lacks ---------------------------------------------------
def missing_data() -> str:
    """Name the data files this copy lacks, so their absence is never read as "not in the game"."""
    gone = [f for f in DATA_FILES if not (ROOT / f).exists()]
    return f"WARNING: not in this copy, so not searched: {', '.join(gone)}" if gone else ""


# --- filters and summaries --------------------------------------------------
def build_mechanics(text: str, known: set[str]) -> list[str]:
    """Mechanic tags of D-uniques that a build description names, with the damage types that feed them."""
    words = set(tokens(text, split=True))
    out = [m for m in sorted(known) if set(m.split("-")) & {w for x in words for w in (x, x.rstrip("s"))}]
    for m in list(out):
        out += [r for r in RELATED.get(m, []) if r in known and r not in out]
    return out


def filter_uniques(mechs=(), new=False, slot=None, max_level=None, text=None, build=None) -> tuple[list[tuple[dict, list[str], bool]], list[str], list[str]]:
    """(unique, lines that match, only as defence) rows, the mechanics used, and new uniques nobody has stats for."""
    rows = [u for _, u in jsonl("data/uniques/uniques.jsonl")]
    if not rows:
        raise SystemExit("data/uniques/uniques.jsonl is missing or empty in this copy, so uniques can't be filtered")
    known = {m for u in rows for m in u["mechanics"]}
    mechs = list(mechs)
    unknown = [m for m in mechs if m not in known]
    if unknown:
        raise SystemExit(f"unknown mechanic {', '.join(unknown)}. Known: {', '.join(sorted(known))}")
    if build:
        mechs += [m for m in build_mechanics(build, known) if m not in mechs]
        if not mechs:
            raise SystemExit(f"no mechanic named in {build!r}. Known: {', '.join(sorted(known))}")
    out, blank = [], []
    for u in rows:
        if new and u["change_0_5_to_1_0"] != "new" or slot and u["slot"] != slot:
            continue
        if u.get("stats") == "not-published":
            blank.append(u["name"])
            continue
        if max_level is not None and (u["level"] or 0) > max_level:
            continue
        lines = unique_text(u).splitlines()[1:-1]
        if text:
            lines = [x for x in lines if text.lower() in x.lower()]
            if not lines:
                continue
        if mechs:
            if not set(mechs) & set(u["mechanics"]):
                continue
            stems = [m.split("-")[0].rstrip("s") for m in mechs]
            lines = [x for x in lines if any(s in x.lower() for s in stems)] or lines
        defence = bool(lines) and all(re.search(r"resistance|taken|on you\b|cannot be", x, re.I) for x in lines)
        out.append((u, lines, defence))
    out.sort(key=lambda r: (r[2], -sum(m in r[0]["mechanics"] for m in mechs), r[0]["name"]))
    return out, mechs, blank


def node_text(name: str) -> str:
    """The words of every main-tree passive with this name."""
    rel = "data/passives-1_0/passives.jsonl"
    rows = [r for _, r in jsonl(rel) if r["name"].lower() == name.lower()] if (ROOT / rel).exists() else []
    out = [f"{r['name']} ({r['kind']}, {len(r['ids'])} on the tree): " + "; ".join(passive_text(r).splitlines()) for r in rows]
    if any(r["kind"] == "jewel socket" for r in rows):   # its line only names the kind of socket: the game's own words say what fits in
        said = " ".join(s for r in rows for s in r["stats"]).lower()
        out += [f"    {k['term']}: " + " ".join(k["text"].split("\n")) for k in db.rows(ROOT / "data/keywords/keywords.jsonl") if k["term"].lower().removesuffix("s") in said and "socket" in k["term"].lower()]
    return "\n".join(out)


def node_summary(name: str) -> str:
    """What the PoB runs in ledgers/pob-deltas.jsonl say about one passive, without printing the rows."""
    import records as saved  # noqa: E402
    summed = ROOT / "data" / "passive-weights" / "weights.jsonl"
    files = ledger_files("pob-deltas") or paths.parts(summed)
    rows = [*saved.rows("pob-deltas", name=name), *(r for _, r in jsonl("data/passive-weights/weights.jsonl") if r["name"].lower() == name.lower())]
    if not rows:
        return f"no PoB runs for a passive called {name!r}" if files else "no PoB runs are saved in this copy"
    import weights_carry  # noqa: E402
    old = [r for r in rows if not weights_carry.weight(r)]
    note = f"\n  OLD: {len(old)} of these rows are from a version where this passive wasn't shown to work the same (tools/weights_carry.py); left out below" if old else ""
    if len(old) == len(rows):
        note = "\n  OLD: all of these are from a version not compared with today's (tools/weights_carry.py), so check in PoB before using them"
    else:
        rows = [r for r in rows if r not in old]
    if any("runs" in r for r in rows):  # a copy that ships averages has no single runs to rank
        out = [f"{rows[0]['name']}: {sum(r.get('runs', 1) for r in rows)} PoB runs in {len({tuple(r['context']) for r in rows})} kinds of build "
               f"(averages in data/passive-weights, plus your own runs; PoB numbers, not the game){note}"]
        for r in sorted(rows, key=lambda r: -r["delta"]["dps_pct"])[:5]:
            out.append(f"    {r['delta']['dps_pct']:+.1f}% DPS, {r['delta']['ehp_pct']:+.1f}% eHP over {r.get('runs', 1)} runs: {', '.join(r['context'])}")
        return "\n".join(out)
    dps, ehp = [[r["delta"].get(k) or 0 for r in rows] for k in ("dps_pct", "ehp_pct")]
    out = [f"{rows[0]['name']}: {len(rows)} PoB runs on {len({r['build'] for r in rows})} builds (ledgers/pob-deltas.jsonl; PoB numbers, not the game){note}",
           f"  DPS change %: median {statistics.median(dps):.1f}, from {min(dps):.1f} to {max(dps):.1f}",
           f"  eHP change %: median {statistics.median(ehp):.1f}, from {min(ehp):.1f} to {max(ehp):.1f}", "  best for DPS:"]
    for r in sorted(rows, key=lambda r: -(r["delta"].get("dps_pct") or 0))[:3]:
        out.append(f"    {r['delta'].get('dps_pct') or 0:+.1f}% {r['build']} ({r['cost'].get('points', '?')} points, {r['id']})")
    return "\n".join(out)


# --- printing ---------------------------------------------------------------
def show(n: int, r: tuple, question: str) -> str:
    kind, ref, title, head, body, path, line, tag = r
    where = f" > {head}" if head else ""
    return f"{n}. {ref}  [{tag}]\n   {title}{where}  ({path}:{line})\n   {snippet(body, question)}"


def print_open(rows: list[tuple], everything: bool) -> None:
    kind, ref, title, head, body, path, line, tag = rows[0]
    print(f"{ref}  [{tag}]\n{title}{f' > {head}' if head else ''}  ({path}:{line})\n")
    if everything:
        body = "\n\n".join((f"## {r[3]}\n" if r[3] else "") + r[4] for r in rows)
    print(body if everything or len(body) <= MAX_OUTPUT else body[:MAX_OUTPUT].rsplit("\n", 1)[0])
    if not everything and len(body) > MAX_OUTPUT:
        print(f"\n... cut at {MAX_OUTPUT} of {len(body)} characters; add --all for the rest")
    if not everything and len(rows) > 1:
        print("\nSections (open one by its ref, or add --all for the whole page):")
        for r in rows[1:]:
            print(f"  {r[1]}  ({len(r[4])} characters)")


def print_uniques(args) -> None:
    rows, mechs, blank = filter_uniques([m for m in (args.mech or "").split(",") if m], args.new, args.slot, args.max_level, args.text, args.build)
    print(f"{len(rows)} uniques" + (", new in 1.0" if args.new else "") + (f", with {' or '.join(mechs)}" if mechs else "")
          + f"  [game data, {dataset_version('uniques')}]. Listed in 1.0 doesn't prove it drops: check tools/obtainable.py and items/unique-sources.")
    shown = rows if args.all else rows[:args.n or 15]
    for u, lines, defence in shown:
        text = " | ".join(lines)
        print(f"- {u['name']} ({u['slot']}, level {u['level']}, {u['change_0_5_to_1_0']})" + ("  defence only" if defence else ""))
        print(f"    {text if len(text) <= 2 * MAX_SNIPPET else text[:2 * MAX_SNIPPET] + ' ...'}")
    if len(shown) < len(rows):
        print(f"... {len(rows) - len(shown)} more; narrow the filter or add --all")
    if blank:
        print(f"UNEVALUATED, no published stats, so they may or may not fit: {', '.join(blank[:12])}" + (f" and {len(blank) - 12} more" if len(blank) > 12 else ""))
    print("Full text: python tools/find.py --open unique/<name-with-dashes>")


def hint(question: str) -> str:
    """The filter to run when the question asks for a list of uniques."""
    if "uniques" not in tokens(question):
        return ""
    known = {m for _, u in jsonl("data/uniques/uniques.jsonl") for m in u["mechanics"]}
    mechs = build_mechanics(question, known)
    if not mechs:
        return ""
    new = "--new " if "new" in tokens(question) else ""
    return f"A list of uniques is a filter, not a text search: python tools/find.py --uniques {new}--mech {','.join(mechs)}"


SOURCES_OF = re.compile(r"\b(?:(?:every|all|any|what|which)?\s*sources? (?:of|for)|(?:what|which \w+|everything|anything) (?:that )?(?:gives?|grants?|causes?|raises?)(?: you)?) (.+)", re.I)


def sources_hint(question: str) -> str:
    """What mechanic.py finds, when the question asks for every source of something: a search shows a few texts, not all of them."""
    asked = SOURCES_OF.search(question)
    if not asked:
        return ""
    import mechanic
    term = asked[1].strip(" ?.\"'")
    try:
        found = list(dict.fromkeys(name for _, name, _ in mechanic.every_source(term)))
    except (OSError, SystemExit):     # no game tables in this copy
        return ""
    if not found:
        return f"Every source of something is a list, not a search: python tools/mechanic.py \"{term}\" (it finds none in these words; use the game's own)"
    return (f"Every source of something is a list, not a search. python tools/mechanic.py \"{term}\" finds {len(found)}: {'; '.join(found[:12])}" + (" ..." if len(found) > 12 else ""))


def main() -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles default to a code page without the game's dashes
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("question", nargs="*", help="what to look for, in words")
    ap.add_argument("--open", metavar="N|REF", help="print one match (its number for this question) or one ref")
    ap.add_argument("--all", action="store_true", help="no output limit; with --open, the whole page")
    ap.add_argument("-n", type=int, help="matches to show (default 5, 15 for --uniques)")
    ap.add_argument("--kind", help=f"only these kinds, comma-separated: {', '.join(WEIGHT)}")
    ap.add_argument("--uniques", action="store_true", help="filter uniques")
    ap.add_argument("--new", action="store_true", help="with --uniques: only those new in 1.0")
    ap.add_argument("--mech", help="with --uniques: mechanics, comma-separated, any of them")
    ap.add_argument("--for", dest="build", help="with --uniques: a build in words; its mechanics are picked out")
    ap.add_argument("--slot", help="with --uniques: amulet, body-armour, boots, weapon ...")
    ap.add_argument("--max-level", type=int, help="with --uniques: highest level requirement")
    ap.add_argument("--text", help="with --uniques: words a modifier must contain")
    ap.add_argument("--node", help="sum up the PoB runs of one passive")
    args = ap.parse_args()
    question = " ".join(args.question)
    kinds = set(args.kind.split(",")) if args.kind else None
    if kinds and kinds - set(WEIGHT):
        ap.error(f"unknown kind {', '.join(sorted(kinds - set(WEIGHT)))}; use {', '.join(WEIGHT)}")
    if not (question or args.open or args.uniques or args.node):
        ap.error("give a question, --open <ref>, --uniques or --node")
    for warning in filter(None, (missing_data(),)):
        print(warning)
    if args.node:
        print("\n".join(filter(None, (node_text(args.node), node_summary(args.node)))))
        return 0
    if args.uniques:
        print_uniques(args)
        return 0
    index = Index()
    if args.open and not args.open.isdigit():
        rows = index.open(args.open)
        if not rows:
            near = index.near(args.open)[:12]
            print(f"nothing has the ref {args.open!r}; " + (f"did you mean {', '.join(near)}?" if near else "search for it in words instead"))
            return 1
        if any(blind.hides(r[0], r[1], f"{r[2]} {r[3]} {r[4]}", blind.subject()) for r in rows):
            print(blind.said(1))
            return 1
        print_open(rows, args.all)
        return 0
    if not question:
        ap.error("--open with a number needs the question it came from")
    rows = index.search(question, args.n or 5, kinds)
    if kept := blind.said(index.kept_back):
        print(kept)
    if not rows:
        if more := sources_hint(question):
            print(more)
        print("no match. Try the game's own term; if the harness really lacks it, that is a gap (gaps/README.md). " + toolkit.DECIDE)
        return 1
    if args.open:
        if not 1 <= int(args.open) <= len(rows):
            print(f"this question has {len(rows)} matches")
            return 1
        print_open(rows[int(args.open) - 1:int(args.open)], args.all)
        return 0
    print("\n".join(show(i, r, question) for i, r in enumerate(rows, 1)))
    for more in filter(None, (hint(question), sources_hint(question))):
        print(more)
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        try:
            sys.exit(main())
        except BrokenPipeError:  # piped into head
            sys.stderr.close()
