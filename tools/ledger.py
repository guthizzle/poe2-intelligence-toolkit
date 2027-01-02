#!/usr/bin/env python3
"""Build-experience ledgers: what earlier build work taught, in rows agents query.

`add` always saves to the private data folder (tools/paths.py), one JSON object per line in one file
per process, with long ids that can't clash: a row never needs a commit. The combos and PoB corrections this
toolkit ships are read from ledgers/ as well, and `share` copies one of yours there. Every row has
the common header (id, date, game_version, build, evidence, confidence, by)
plus the fields of its ledger. Post-mortems and archetype templates are prose
and live in ledgers/postmortems/ and ledgers/archetypes/ (checked by
tools/check.py like any indexed folder). Rules: ledgers/README.md.

Usage (from anywhere):
  python tools/ledger.py fields <ledger>                 what a row needs
  python tools/ledger.py add <ledger> --json '{...}'     validate, give id/date, append
  python tools/ledger.py show <ledger> [--where k=v] [--grep text]
  python tools/ledger.py pitch-check "<pitch or plan text>"      or --file <idea.md>: its ten answers, and whether each has a source that exists
        past verdicts and broken combos that match the text (run before pitching)
  python tools/ledger.py tricks "<skill, items, ascendancy>" [--most n]    checked combinations with these, the best evidence first
  python tools/ledger.py corrections [--mechanic m]      PoB vs game, per mechanic; in-game measurements first
  python tools/ledger.py value [--build b] [--by dps|ehp|rarity] upgrades ranked by % gain per divine
  python tools/ledger.py correct PV-<id> --json '{...}'   a saved row is wrong or out of date: saves a copy with these fields changed that
        points at the old one, in the private folder. Every query then shows the new row only; the old one stays saved
  python tools/ledger.py share C-<id>|PV-<id> ... [--json '{...}']   put combos or PoB corrections of yours in Git, for everyone,
        without the build's name; --json rewords fields of one row, such as a DPS number or remark that is about your build
  python tools/ledger.py index                           rewrite ledgers/INDEX.md counts

Stdlib only. tools/check.py imports problems() from here.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path

import known_by
import paths
import records
from prices import LEAGUE, snapshots, this_league

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "ledgers"
INDEX = DIR / "INDEX.md"

COMMON = ["id", "date", "game_version", "build", "evidence", "confidence", "by"]
OPTIONAL_COMMON = ["build_sha1", "pob_commit", "notes", "corrects"]
SURE = ("measured", "confirmed", "pob-result", "likely", "unverified")   # the best evidence first
CONFIDENCE = set(SURE)
EVIDENCE = re.compile(r"^(R-\d{4}|S-\d{4}|T-\d{4}|PM-\d{4}|(V|PV|C|SP)-(\d{4}|\d{18})|PD-(\d{6}|\d{24})|"
                      r"\d{4}|[a-z\-]+/[a-z0-9.\-]+|.+\.(md|xml|jsonl|tsv|csv|png|py))$")

# Reason tags for verdicts. Add a tag here (with its meaning) before using it.
TAGS = {
    # why the owner rejected something
    "clunky-setup": "needs a stance, setup step or ritual before it does its thing",
    "weak-damage": "damage too low for 1.0 endgame",
    "meta-boring": "safe ladder meta, nothing new",
    "rehash": "a combo bolted onto an existing ladder build",
    "item-gimmick": "the build is one item's trick, not an engine",
    "not-a-build": "a scaling or charge trick without main skill, loop and defence",
    "pieces-dont-interact": "the parts don't actually work together in 1.0 text",
    "already-explored": "the owner has tried it already",
    "wrong-support-job": "support picked by PoB DPS or name, not the skill's job",
    "gap-not-filled": "drops a gem or skill without saying what now does its job",
    "vague-tree": "tree change without node stats, what it replaces and points",
    "uncapped-res": "fire, cold or lightning resistance below 75%",
    "low-rarity": "under 100% increased item rarity",
    "roll-priced": "budget leans on an item whose needed roll costs far more than its cheapest copy",
    "weak-twink": "campaign stage not a full twink run: open support sockets, low support tiers or no bought uniques",
    "file-spam": "new PoB file per idea instead of loadouts in one dev file",
    "contacts-players": "needs whispering or trading with players directly",
    "weak-bossing": "can't kill the full-juice map boss easily",
    "slow-mapping": "mapping speed too low",
    "levelling-refunds": "levelling stages take passives and refund them later (gold), beyond one full respec",
    "support-for-sustain": "spends a main-skill support slot on Efficiency/Mana Leech instead of solving mana with items",
    "planner-out-of-points": "in-game planner lists more passives than the level gives",
    "many-buttons": "too many buttons to press while mapping for the investment (build feel)",
    # what the owner likes
    "trigger-engine": "skills fired by triggers (CoC, Cast on Ailment, Spellslinger...)",
    "resource-loop": "remnant, infusion or charge loops that feed damage or sustain",
    "extreme-stat": "one stat pushed to an extreme (mana, poison speed, exposure)",
    "off-class": "a skill played on a class that normally doesn't",
    "cross-system": "an interaction across systems nobody runs",
    "max-power": "the strongest option this league, damage first",
    "simple-mapping": "few buttons while mapping, ideally one (build feel)",
}
VERDICTS = {"picked", "liked", "neutral", "rejected"}
VERDICT_KINDS = {"pitch", "build", "advice", "support", "tree", "item", "process", "taste"}
PV_BASIS = {"in-game-test", "game-text", "player-report", "pob-source"}
PV_STATUS = {"measured", "known-miss", "config-trap"}
COMBO_RESULT = {"works", "broken", "partial"}
PD_KIND = {"passive-cluster", "support", "gear-mod"}

LEDGERS = {
    "verdicts": {
        "prefix": "V-", "digits": 4,
        "summary": "The owner's verdicts on pitches, builds and advice, with reason tags; checked before every pitch.",
        "fields": {"subject": str, "kind": str, "verdict": str, "tags": list, "quote": str,
                   "lesson": str, "watch": list},
        "enums": {"kind": VERDICT_KINDS, "verdict": VERDICTS},
    },
    "predictions": {
        "prefix": "PV-", "digits": 4,
        "summary": "PoB's number vs the game's, per mechanic: measured tests and known PoB misses, with corrections.",
        "fields": {"mechanic": str, "skill": str, "pob": (int, float, type(None)), "game": (int, float, type(None)),
                   "unit": str, "basis": str, "status": str, "correction": str},
        "optional": {"test": str},
        "enums": {"basis": PV_BASIS, "status": PV_STATUS},
    },
    "combos": {
        "prefix": "C-", "digits": 4,
        "summary": "Skill, support, unique and tree interactions checked to work, half-work or be broken in 1.0.",
        "fields": {"pieces": list, "claim": str, "result": str, "why": str},
        "enums": {"result": COMBO_RESULT},
    },
    "pob-deltas": {
        "prefix": "PD-", "digits": 6,
        "summary": "PoB's DPS/eHP change from one passive cluster, support or gear mod, with its context and cost.",
        "fields": {"change_kind": str, "key": str, "name": str, "method": str, "context": (list, dict),
                   "cost": dict, "baseline": dict, "delta": dict},
        "enums": {"change_kind": PD_KIND},
    },
    "stat-prices": {
        "prefix": "SP-", "digits": 4,
        "summary": "One upgrade's gain (PoB DPS/eHP %) and its price in divines, so cheap gains come first.",
        "fields": {"change": str, "slot": str, "delta": dict},
        "optional": {"price_key": dict, "price": dict, "pd": str, "roll": str},
    },
}
OWN_DIGITS = {n: 24 if n == "pob-deltas" else 18 for n in LEDGERS}  # ids of rows in the private folder (paths.new_number)


SHARED = ("combos", "predictions")  # the ledgers this toolkit ships rows of; the rest are personal
WITHOUT_ROLL = {f"SP-000{n}" for n in range(1, 7)}  # written before `roll` existed; their `change` is read instead


# ---------------------------------------------------------------- reading

def path(name: str) -> Path:
    """Where new rows go: always the private folder (it may not exist yet). What the toolkit ships in Git is only read."""
    return paths.private("ledgers", f"{name}.jsonl")


def files(name: str) -> list[Path]:
    """The toolkit's own rows, then yours."""
    shipped = DIR / f"{name}.jsonl"
    return [*([shipped] if shipped.is_file() else []), *paths.parts(path(name))]


def shown(name: str, own: bool = True) -> str:
    """A ledger's place in words that give away no private path."""
    return f"your private ledgers/{name}.jsonl" if own else f"ledgers/{name}.jsonl"


def none_yet(name: str) -> str:
    """What to say when a ledger doesn't exist, so that an empty answer is never read as "nothing against it"."""
    return "" if files(name) else f"No {name} saved yet ({shown(name)}); add one with: python tools/ledger.py add {name}."


def rows(name: str, own: bool | None = None, old: bool = False) -> list[dict]:
    """Every row that counts; with own, only yours (True) or only the toolkit's (False). Yours come from the database (tools/records.py).
    A row that a later one corrects is left out, unless `old` or `own` asks for the rows as they are saved."""
    shipped = _lines([DIR / f"{name}.jsonl"])
    if own is False:
        return shipped
    mine = records.rows(name, own=True) if path(name) == paths.private("ledgers", f"{name}.jsonl") else _lines(paths.parts(path(name)))
    if own:
        return mine
    yours = {r.get("id") for r in mine} - {None}   # a row you shared counts once: yours still names its build
    found = [r for r in shipped if r.get("id") not in yours] + mine
    corrected = set() if old else {r["corrects"] for r in found if r.get("corrects")}
    return [r for r in found if r.get("id") not in corrected]


def _lines(files: list[Path]) -> list[dict]:
    out = []
    for n, line in enumerate((x for p in files if p.is_file() for x in p.read_text(encoding="utf-8").splitlines()), 1):
        if line.strip():
            try:
                out.append(json.loads(line) | {"_line": n})
            except ValueError as e:
                out.append({"_line": n, "_error": str(e)})
    return out


def row_problems(name: str, r: dict) -> list[str]:
    spec = LEDGERS[name]
    out = []
    if "_error" in r:
        return [f"not valid JSON ({r['_error']})"]
    for k in COMMON:
        if k not in r or r[k] in ("", None):
            out.append(f"missing '{k}'")
    if r.get("id") and not re.fullmatch(re.escape(spec["prefix"]) + r"(\d{%d}|\d{%d})" % (spec["digits"], OWN_DIGITS[name]), str(r["id"])):
        out.append(f"id must look like {spec['prefix']}{'0' * (spec['digits'] - 1)}1")
    if r.get("date") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(r["date"])):
        out.append("date must be YYYY-MM-DD")
    if r.get("confidence") and r["confidence"] not in CONFIDENCE:
        out.append(f"confidence must be one of {sorted(CONFIDENCE)}")
    ev = r.get("evidence")
    if ev is not None and (not isinstance(ev, list) or not ev):
        out.append("evidence must be a non-empty list")
    elif isinstance(ev, list):
        for e in ev:
            if not isinstance(e, str) or not EVIDENCE.match(e):
                out.append(f"evidence item {e!r} is not an id or file path")
    for k, typ in spec["fields"].items():
        if k not in r:
            out.append(f"missing '{k}'")
        elif not isinstance(r[k], typ):
            out.append(f"'{k}' has the wrong type")
    for k, allowed in spec.get("enums", {}).items():
        if k in r and r[k] not in allowed:
            out.append(f"'{k}' must be one of {sorted(allowed)}")
    if name == "verdicts":
        for t in r.get("tags", []):
            if t not in TAGS:
                out.append(f"unknown tag {t!r} (add it to TAGS in tools/ledger.py first)")
    if name == "predictions" and r.get("status") == "measured":
        if not r.get("test") or r.get("basis") != "in-game-test":
            out.append("a measured row needs basis in-game-test and a test id")
        if not isinstance(r.get("pob"), (int, float)) or not isinstance(r.get("game"), (int, float)):
            out.append("a measured row needs numeric pob and game")
    problem = known_by.row_problem(r)
    if problem:
        out.append(problem)
    if name == "stat-prices" and not (r.get("price_key") or r.get("price")):
        out.append("needs price_key (data/prices lookup) or price {divine, source}")
    if name == "stat-prices" and not str(r.get("roll") or "").strip() and r.get("id") not in WITHOUT_ROLL:
        out.append("missing 'roll': the roll or version the gain needs, such as '+5 to Level of all Curse Skills', or 'any' when every copy gives it")
    return out


def problems(own: bool = False) -> list[str]:
    """What is wrong with the ledgers in Git, or with your own ones in the private folder."""
    out = []
    if not DIR.exists():
        return ["ledgers/: missing"]
    known = set(LEDGERS)
    for f in sorted(DIR.glob("*.jsonl")):
        if f.stem not in known:
            out.append(f"ledgers/{f.name}: unknown ledger (add it to LEDGERS in tools/ledger.py)")
    for name in LEDGERS:
        seen: set[str] = set()
        for r in rows(name, own):
            where = f"{shown(name, own)}:{r['_line']}"
            for p in row_problems(name, r):
                out.append(f"{where}: {p}")
            rid = r.get("id")
            if rid in seen:
                out.append(f"{where}: duplicate id {rid}")
            seen.add(rid)
    if own:
        return out
    want = render_counts()
    text = INDEX.read_text(encoding="utf-8") if INDEX.exists() else ""
    if want not in text:
        out.append("ledgers/INDEX.md: ledger counts out of date; run python tools/ledger.py index")
    return out


# ---------------------------------------------------------------- writing

def next_id(name: str) -> str:
    return f"{LEDGERS[name]['prefix']}{paths.new_number(OWN_DIGITS[name])}"


def add(name: str, row: dict) -> dict:
    row = dict(row)
    row.setdefault("id", next_id(name))
    row.setdefault("date", dt.date.today().isoformat())
    bad = row_problems(name, row)
    if any(r.get("id") == row["id"] for r in rows(name, old=True)):
        bad.append(f"id {row['id']} already used")
    if bad:
        raise SystemExit(f"{name}: row rejected:\n  " + "\n  ".join(bad))
    ordered = {k: row[k] for k in COMMON if k in row} | {k: v for k, v in row.items() if k not in COMMON}
    path(name).parent.mkdir(parents=True, exist_ok=True)
    with paths.adding(path(name)).open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(ordered, ensure_ascii=False) + "\n")
    return ordered


def correct(ident: str, changed: dict) -> dict:
    """Save a corrected copy of a row beside it, pointing at the old one. The old row stays as it is."""
    name = next((n for n, spec in LEDGERS.items() if ident.startswith(spec["prefix"])), None)
    everything = {r.get("id"): r for r in rows(name, old=True)} if name else {}
    if ident not in everything:
        raise SystemExit(f"no saved row has the id {ident!r}")
    if newer := next((r["id"] for r in everything.values() if r.get("corrects") == ident), None):
        raise SystemExit(f"{ident} is corrected already, by {newer}: correct that one")
    was = {k: v for k, v in everything[ident].items() if not k.startswith("_")}
    if fixed := {"id", "corrects"} & set(changed):
        raise SystemExit(f"{', '.join(sorted(fixed))} can't be given: the command sets it")
    if not {k for k, v in changed.items() if was.get(k) != v}:
        raise SystemExit("nothing in --json differs from the saved row")
    return add(name, {k: v for k, v in was.items() if k not in ("id", "date")} | changed | {"corrects": ident})


def share(ids: list[str], reworded: dict | None = None) -> list[dict]:
    """Copy combos or PoB corrections of yours into Git, for everyone: the same id, without the build they came from."""
    if reworded and len(ids) != 1:
        raise SystemExit("--json rewords one row: name one id")
    out, bad = {name: [] for name in SHARED}, []
    for name in SHARED:
        shipped = {r.get("id") for r in rows(name, own=False)}
        mine = {r["id"]: r for r in rows(name, own=True) if "_error" not in r and r["id"] not in shipped}
        for i in dict.fromkeys(i for i in ids if i in mine):
            row = {k: v for k, v in mine[i].items() if not k.startswith("_")} | (reworded or {}) | {"id": i, "build": "any", "by": "library"}
            out[name].append(row)
            bad += [f"{i}: {p}" for p in row_problems(name, row)]
    found = {r["id"] for rs in out.values() for r in rs}
    missing = [i for i in ids if i not in found]
    if missing:
        raise SystemExit(f"not a combo or PoB correction of yours that is still to share: {', '.join(missing)}")
    if bad:
        raise SystemExit("row rejected:\n  " + "\n  ".join(bad))
    for name, rs in out.items():
        if rs:
            with (DIR / f"{name}.jsonl").open("a", encoding="utf-8", newline="\n") as fh:
                fh.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rs))
    out = [r for rs in out.values() for r in rs]
    write_index()
    return out


def render_counts() -> str:
    lines = ["| Ledger | File | Rows | Last row | Summary |", "|---|---|---|---|---|"]
    for name, spec in LEDGERS.items():
        if not (DIR / f"{name}.jsonl").exists():  # rows of your own never change a file in Git
            lines.append(f"| {name} | {name}.jsonl in your private data folder | - | - | {spec['summary']} |")
            continue
        rs = [r for r in rows(name, own=False) if "_error" not in r]
        last = max((r.get("date", "") for r in rs), default="-")
        link = f"[{name}.jsonl]({name}.jsonl), and yours in your private data folder"
        lines.append(f"| {name} | {link} | {len(rs)} | {last or '-'} | {spec['summary']} |")
    return "\n".join(lines)


def write_index() -> None:
    text = INDEX.read_text(encoding="utf-8")
    start = text.index("<!-- counts:start -->") + len("<!-- counts:start -->")
    end = text.index("<!-- counts:end -->")
    INDEX.write_text(text[:start] + "\n" + render_counts() + "\n" + text[end:], encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- queries

def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9']+", text.lower()) if len(w) > 2}


def pitch_check(text: str) -> list[tuple[str, dict]]:
    low = text.lower()
    words = _words(text)
    hits = []
    for r in rows("verdicts"):
        watch = [w.lower() for w in r.get("watch", [])]
        matched = [w for w in watch if (w in low if " " in w or "-" in w else w in words)]
        if matched:
            hits.append(("verdict", r | {"_matched": matched}))
    for r in rows("combos"):
        if r.get("result") == "works":
            continue
        pieces = [p.lower() for p in r.get("pieces", [])]
        matched = [p for p in pieces if p in low]
        if len(matched) >= min(2, len(pieces)):
            hits.append(("combo", r | {"_matched": matched}))
    return hits


QUESTIONS = {   # the owner's ten, 2 January 2027: what an idea answers while it is thought up
    "what makes it OP": r"what makes it op",    "what skill": r"what skill", "what interaction, if any": r"what interaction(?:,? if any)?", "what resource": r"what resources?", "how it does damage": r"how (?:does it do|it does) damage",
    "how it clears": r"how (?:does it clear|it clears)", "how it moves fast": r"how (?:does it move|it moves) fast", "how it survives": r"how (?:does it survive|it survives)",
    "what you press": r"what (?:do you|you) press", "what it needs": r"what (?:does it need|it needs)"}
PRESS = "what you press"     # proven by its seconds (message_check.played), not by a source
CHOICE = "what skill"        # a choice: it needs an answer, not a source
ANY = "what interaction, if any"     # the one where "none" is an answer
REF = re.compile(r"(?<![\w/-])(?:[a-z][a-z-]*(?:/[a-z0-9][a-z0-9.'_-]*)+(?:#[a-z0-9-]+)?|(?:R|S|T|PM)-\d{4}|(?:C|PV)-\d{4,}|D-[\w./#-]+)|https?://[^\s)\]>]+")
IN_GAME = {"measured", "confirmed", "likely"}


def answers(text: str) -> dict[str, str]:
    """{question: the answer under it}, for the questions a text asks itself at the start of a line."""
    at = sorted((m.start(), m.end(), q) for q, words in QUESTIONS.items() if (m := re.search(rf"^[\W\d_]*{words}\b", text, re.I | re.M)))
    ends = [a for a, _, _ in at[1:]] + [len(text)]
    return {q: re.split(r"(?m)^#", text[b:end].lstrip(" ,?*:."))[0].strip() for (_, b, q), end in zip(at, ends)}


def source_of(ref: str, pages: dict[str, str]) -> str | None:
    """What this source is, None when it is nothing that can carry an answer: unknown here, or a row that only Path of Building or nobody has shown."""
    if ref.startswith("http"):
        return "a web page: land it raw when a build rests on it"
    if re.match(r"(?:C|PV)-", ref):
        row = next((r for name in ("combos", "predictions") for r in rows(name) if r["id"] == ref), None)
        return str(row.get("claim") or row.get("what") or "")[:90] if row and row.get("confidence") in IN_GAME else None
    return pages.get(ref) or pages.get(ref.split("#")[0])


def pages_here() -> dict[str, str]:
    import find
    return {r[1]: r[2] for r in find.records()}


def unanswered(text: str, pages: dict[str, str] | None = None) -> list[str]:
    """What an idea leaves open of the ten questions: not asked, unknown, or without a source that exists here."""
    said, out = answers(text), []
    pages = pages_here() if pages is None and said else pages or {}
    for q in QUESTIONS:
        a = said.get(q, "")
        refs = REF.findall(a)
        if not a:
            out.append(f"{q}: no answer")
        elif q == PRESS or q == ANY and re.match(r"\W*none\b", a, re.I):
            continue
        elif re.search(r"\bunknown\b|\bunproven\b|\bnot sure\b|\bno source\b", a, re.I):
            out.append(f"{q}: still unknown. Look it up now, or change the idea")
        elif not any(source_of(r, pages) for r in refs) and (refs or q != CHOICE):
            out.append(f"{q}: " + (f"{', '.join(refs)} {'is' if len(refs) == 1 else 'are'} no source for that here (not found, or only calculated)" if refs else "no source named, such as [gem/comet] or [mechanics/leech]"))
        elif gone := [r for r in refs if not source_of(r, pages)]:
            out.append(f"{q}: {', '.join(gone)} can't carry it (not found here, or only calculated)")
    return out


PARTS = {"where its damage comes from": r"\bdamage\b|\bdps\b|\bhits?\b|\bignites?\b|\bbleed", "the loop: what starts it again": r"\bloop|again|refill|refuel|gives? back|pays?\b|charges?\b|recover|trigger|remnant",
         "what resource it spends": r"\bmana\b|\blife\b|energy|charges?\b|\brage\b|ward|\bcosts?\b|spirit|ordnance|combo|no cost", "how it clears": r"\bclear|\bpacks?\b|\bscreen|explo|chain|spread",
         "how it moves fast": r"\bmov(?:e|es|ing|ement)\b|\bspeed|\btravel|\bblink|\bdash|m/s", "what keeps you alive": r"\bdefen[cs]e|effective life|\balive\b|life bar|mind over matter|evasion|armour|energy shield|\bblock"}


def not_a_build_yet(text: str) -> list[str]:
    """The parts of a build that a pitch doesn't name. A piece that breaks a limit, without a skill that kills with it, is no build."""
    import db
    import gem_page
    skill = gem_page.skills_in(text) or any(re.search(rf"\b{re.escape(n)}\b", text) for n, in db.game().execute("select name from gem where kind = 'active'"))
    return ([] if skill else ["its main skill"]) + [what for what, words in PARTS.items() if not re.search(words, text, re.I)]


def named_in(text: str) -> tuple[set[str], str]:
    """The active skills, unique items and support gems a text names, and its ascendancy ("" when it names none)."""
    import db
    import gem_page
    g, low = db.game(), f" {text.lower()} "
    said = lambda name: re.search(rf"(?<![\w']){re.escape(name.lower())}(?![\w'])", low)  # noqa: E731
    things = {n for n, in g.execute("select name from unique_item union select name from gem where kind <> 'active'") if said(n)}
    return {*gem_page.skills_in(text), *things}, next((n for n, in g.execute("select name from ascendancy order by length(name) desc") if said(n)), "")


def tricks(names: set[str], ascendancy: str = "", most: int = 6, leave_out: str = "") -> list[str]:
    """Checked combinations with one of these skills or items, or a notable of the ascendancy: what works and partly works first, the best evidence on top,
    then what was found broken, a third of the places. A combination that a later row corrects isn't among them. The last line says how many more there are."""
    import db
    low = {n.lower() for n in names}
    own = {n.lower() for n, in db.game().execute("select name from passive where ascendancy = ? and kind <> 'small'", (ascendancy,))} if ascendancy else set()
    every, found = rows("combos"), []
    corrected = {i for r in every for i in re.findall(r"(?i)\bcorrects (?:the [\w.]+ in )?(C-\d+)", f"{r['claim']} {r.get('why') or ''}")}
    for r in every:
        pieces = [p.lower() for p in r.get("pieces") or []]
        hits = 2 * sum(p in low for p in pieces) + sum(p in own for p in pieces)
        if hits and r["id"] not in corrected and r["id"] not in leave_out:
            found.append((SURE.index(r["confidence"]), ("works", "partial", "broken").index(r["result"]), -hits, r))
    found.sort(key=lambda x: x[:3])
    use, not_ = [x for x in found if x[1] < 2], [x for x in found if x[1] == 2]
    shown = use[:max(most - most // 3, most - len(not_))]
    shown += not_[:most - len(shown)]
    out = [f"{r['id']} {r['result'].upper()}, {'proven in game' if r['confidence'] in ('measured', 'confirmed') else 'in PoB only' if r['confidence'] == 'pob-result' else 'UNPROVEN, ' + r['confidence']}: "
           f"{r['claim'].rstrip('.')}. {r.get('why') or ''}" for *_, r in shown]
    if len(found) > most:
        out.append(f"{len(found) - most} more: python tools/ledger.py tricks \"{', '.join(sorted(names) + [ascendancy] * bool(ascendancy))}\" --most {len(found)}")
    return out


def corrections(mechanic: str | None = None) -> list[dict]:
    """PoB's gaps by mechanic. Each in-game measurement stands alone as one test: they are never averaged."""
    groups: dict[str, list[dict]] = {}
    for r in rows("predictions"):
        if mechanic and r.get("mechanic") != mechanic:
            continue
        groups.setdefault(r.get("mechanic", "?"), []).append(r)
    out = []
    for m, rs in sorted(groups.items()):
        tests = [{"id": r["id"], "test": known_by.captures()[claim.raw[0]], "tests": 1, "capture": claim.raw[0], "pob": r["pob"],
                  "game": r["game"], "unit": r["unit"], "game_over_pob": round(r["game"] / r["pob"], 3) if r.get("pob") else None}
                 for r in rs for claim in [known_by.for_row("predictions", r)] if claim.label == known_by.MEASURED]
        out.append({"mechanic": m, "rows": len(rs), "in_game_measurements": tests,
                    "known_by": {r["id"]: str(known_by.for_row("predictions", r)) for r in rs},
                    "corrections": sorted({r["correction"] for r in rs})})
    out.sort(key=lambda g: not g["in_game_measurements"])
    return out


# "27 div for this roll" in a row's `change`: a price the owner gave for the exact version it describes.
ROLL_PRICE = re.compile(r"(\d+(?:\.\d+)?) div for this roll", re.I)


def latest_prices() -> tuple[str, list[dict]]:
    """(name of this league's newest poe.ninja snapshot, its priced rows)."""
    snaps = snapshots()
    if not snaps:
        return "", []
    out = []
    with (snaps[-1] / "prices.tsv").open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            try:
                out.append(r | {"divine": float(r.get("divine") or "")})
            except ValueError:
                continue
    return snaps[-1].name, out


def names_a_version(change: str, item: str) -> bool:
    """True if `change` asks for more than any copy of the item: a roll, a level, one of several mods.

    What it replaces ("instead of ...") and a remark in brackets without a number don't count.
    """
    text = re.sub(r"\([^()\d]*\)", " ", change)
    text = re.split(r"\binstead of\b", text, flags=re.I)[0]
    return re.sub(re.escape(item), " ", text, flags=re.I).strip(" .,;:") != ""


def price_of(r: dict, snapshot: str, prices: list[dict]) -> tuple[float | None, str]:
    """(divines, where from) for one stat-prices row; None and the reason if its price isn't known."""
    given = r.get("price") or {}
    said = ROLL_PRICE.search(r["change"])
    typed = isinstance(given.get("divine"), (int, float))
    if (typed or said) and not this_league(r["date"]):
        return None, f"its price is from {r['date']}, before {LEAGUE}"
    if typed:
        return given["divine"], given.get("source") or f"given in {r['id']}"
    if said:
        return float(said[1]), f"given for this roll in {r['id']}, {r['date']}"
    k = r.get("price_key") or {}
    page, name = k.get("page", ""), k.get("name", "")
    # poe.ninja lists a unique at its cheapest copy, whatever it rolled.
    roll = r.get("roll")
    if page.startswith("unique-") and (roll.strip().lower() != "any" if roll else names_a_version(r["change"], name)):
        return None, "no price for this exact roll or version (poe.ninja only has the cheapest copy of any roll)"
    hits = [p for p in prices if p["page"] == page and p["name"] == name
            and all(str(k[f]) == (p.get(f) or "") for f in ("base", "corrupted") if f in k)]
    if not hits:
        return None, f"not in data/prices/{snapshot}" if snapshot else "no saved prices"
    best = min(hits, key=lambda p: p["divine"])
    return best["divine"], f"data/prices/{snapshot}" + (f" ({best['base']})" if best.get("base") else "")


def value(build: str | None = None, by: str = "dps") -> list[dict]:
    snapshot, prices = latest_prices()
    k = f"{by}_pct_per_divine"
    out = []
    for r in rows("stat-prices"):
        if build and r.get("build") != build:
            continue
        div, src = price_of(r, snapshot, prices)
        gain = r["delta"].get(f"{by}_pct")
        out.append({"id": r["id"], "build": r["build"], "change": r["change"], "slot": r["slot"], **({"roll": r["roll"]} if r.get("roll") else {}),
                    "delta": r["delta"], "divine": div,
                    k: round(gain / div, 2) if div and isinstance(gain, (int, float)) else None,
                    "price_source": src})
    out.sort(key=lambda x: (x[k] is None, -(x[k] or 0)))
    return out


# ---------------------------------------------------------------- CLI

def _show(r: dict) -> str:
    return json.dumps({k: v for k, v in r.items() if not k.startswith("_")}, ensure_ascii=False)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fields"); f.add_argument("ledger", choices=LEDGERS)
    a = sub.add_parser("add"); a.add_argument("ledger", choices=LEDGERS); a.add_argument("--json", required=True)
    s = sub.add_parser("show"); s.add_argument("ledger", choices=LEDGERS)
    s.add_argument("--where", action="append", default=[]); s.add_argument("--grep")
    p = sub.add_parser("pitch-check"); p.add_argument("text", nargs="?", default=""); p.add_argument("--file", help="a whole idea: its ten answers, each with its source")
    tr = sub.add_parser("tricks"); tr.add_argument("text", help="skills, items, supports and an ascendancy"); tr.add_argument("--most", type=int, default=20)
    c = sub.add_parser("corrections"); c.add_argument("--mechanic")
    v = sub.add_parser("value"); v.add_argument("--build"); v.add_argument("--by", default="dps", help="delta key without _pct: dps, ehp, rarity, res...")
    sh = sub.add_parser("share"); sh.add_argument("ids", nargs="+"); sh.add_argument("--json", default="{}")
    co = sub.add_parser("correct"); co.add_argument("id"); co.add_argument("--json", required=True)
    sub.add_parser("index")
    sub.add_parser("tags")
    args = ap.parse_args(argv)

    if args.cmd == "fields":
        spec = LEDGERS[args.ledger]
        print("common:", ", ".join(COMMON), "| optional:", ", ".join(OPTIONAL_COMMON))
        print("fields:", ", ".join(spec["fields"]), "| optional:", ", ".join(spec.get("optional", {})) or "-")
        for k, allowed in spec.get("enums", {}).items():
            print(f"{k}: {' | '.join(sorted(allowed))}")
        print("confidence:", " | ".join(sorted(CONFIDENCE)))
    elif args.cmd == "tags":
        for t, d in TAGS.items():
            print(f"{t}: {d}")
    elif args.cmd == "add":
        print(_show(add(args.ledger, json.loads(args.json))))
        print(f"Saved in {shown(args.ledger)}. Nothing to commit.")
    elif args.cmd == "correct":
        print(_show(correct(args.id, json.loads(args.json))))
        print(f"Saved beside {args.id}, which no query shows any more. Nothing to commit.")
    elif args.cmd == "share":
        for r in share(args.ids, json.loads(args.json)):
            print(_show(r))
        print("Copied to ledgers/. Read each row for anything that names a person or their build, then commit it.")
    elif args.cmd == "show":
        for r in rows(args.ledger):
            if all(str(r.get(k)) == val or (isinstance(r.get(k), list) and val in r[k])
                   for k, val in (w.split("=", 1) for w in args.where)):
                if not args.grep or args.grep.lower() in _show(r).lower():
                    claim = known_by.for_row(args.ledger, r)
                    print(_show(r | {"known_by": str(claim)} if claim else r))
    elif args.cmd == "tricks":
        print("\n".join(f"- {x}" for x in tricks(*named_in(args.text), args.most)) or "No checked combination has one of these. That says nothing about them.")
    elif args.cmd == "pitch-check":
        args.text = Path(args.file).read_text(encoding="utf-8") if args.file else args.text
        hits = pitch_check(args.text)
        if args.file or len(answers(args.text)) > 2:
            pages = pages_here()
            open_ = unanswered(args.text, pages)
            print("\n".join(["NOT THOUGHT THROUGH YET:", *(f"  {x}" for x in open_)]) if open_ else "All ten questions have an answer with a source that exists. Whether each source says that is for you to read:")
            for q, said in answers(args.text).items():
                for ref in dict.fromkeys(REF.findall(said)):
                    print(f"  {q}: {ref} is {source_of(ref, pages) or 'NO SOURCE'}")
        elif lacks := not_a_build_yet(args.text):
            print(f"NOT A BUILD YET, so no pitch: it doesn't name {'; '.join(lacks)}. A line that breaks a limit is a piece of a build. Find the skill that kills with it, or keep it as a piece.")
        if none_yet("verdicts"):
            print(none_yet("verdicts") + " Only broken combos were checked.")
        elif not hits:
            print("No past verdict or broken combo matches. Still read ledgers/README.md 'Before you pitch'.")
        for kind, r in hits:
            if kind == "verdict":
                print(f"{r['id']} {r['verdict'].upper()} {r['subject']} [{', '.join(r['tags'])}] "
                      f"matched {r['_matched']}: {r['lesson']}")
            else:
                print(f"{r['id']} COMBO {r['result'].upper()} {' + '.join(r['pieces'])}: {r['claim']}")
    elif args.cmd == "corrections":
        if none_yet("predictions"):
            print(none_yet("predictions"))
        for g in corrections(args.mechanic):
            print(json.dumps(g, ensure_ascii=False))
    elif args.cmd == "value":
        if none_yet("stat-prices"):
            print(none_yet("stat-prices"))
        for x in value(args.build, args.by):
            print(json.dumps(x, ensure_ascii=False))
    elif args.cmd == "index":
        write_index()
        print(render_counts())
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main(sys.argv[1:]))
