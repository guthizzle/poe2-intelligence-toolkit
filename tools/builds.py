#!/usr/bin/env python3
"""Every build made here: where it stands, its numbers and what they were measured under, whether it was played, and the words its page shows.

  python tools/builds.py list [--status picked,playing] [--text cyclone]    one line per build; without --status those still open (not rejected or withdrawn)
  python tools/builds.py show <build>                    one build: status, the numbers that hold now, what they rest on, what happened in game
  python tools/builds.py history <build>                 every status and every number it ever had, withdrawn ones marked
  python tools/builds.py bar                             the least the owner wants from a build
Saving, each a new row, so nothing is lost:
  python tools/builds.py status <build> <playing|picked|waiting|paused|rejected|withdrawn> --why "..." [--said "<the owner's words>"]
  python tools/builds.py withdraw <build> --why "..." [--loadout "<name>"] [--number "20M on a boss"]    these numbers no longer hold
  python tools/builds.py tested <build> "<what>" <works|fails|measured> [--value "12M"] --source "<recording, log or message>"
  python tools/builds.py entry <build> > e.json, then: python tools/builds.py save e.json     the words of its page (format below)
  python tools/builds.py bar "<what>" <least> [--goal <more>] --unit "..." [--gear "..."] [--build <build>, only for it] --said "..."

`task.py finish build` saves every final check's numbers by itself, and a new build as "waiting". A number counts only while its file is unchanged, its Path of
Building version is the pinned one and nobody withdrew it; `show` says so when not. Rows are in db/records.sqlite (the build_ tables). Stdlib only.
"""
from __future__ import annotations

import argparse
import functools
import json
import os
import re
import secrets
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blind  # noqa: E402
import outcomes  # noqa: E402
import paths  # noqa: E402
import receipt  # noqa: E402
import records  # noqa: E402

STATES = ("playing", "picked", "waiting", "paused", "rejected", "withdrawn")
OVER = ("rejected", "withdrawn")
RESULTS = ("works", "fails", "measured")
FORMAT = """{"id": "storm-bell",              used in links: letters, digits, hyphens
  "name": "Storm Bell", "cls": "Monk, Invoker", "sub": "one line",
  "art": "bell", "c": "#4a3f9f", "d": "#322a75", "ac": "#b9c8ff",
  "loop": ["step", "step"], "buttons": "One attack, plus Blink", "catch": "...",
  "files": [{"path": "builds/Monk/Storm Bell Invoker/Storm Bell Invoker - dev.xml",   in the private folder
             "label": "",                    put before the loadout name
             "loadouts": ["..."],            optional: only these, in this order
             "names": {"loadout": "shorter name"},
             "facts": {"loadout": {"Blink every": "0.73 s"}},   what PoB doesn't give; "*" means every loadout in the file
             "own": {"loadout": {"loop": [], "buttons": "", "catch": ""}}}],   where one loadout plays differently
  "main": "loadout or label"       the version shown first and on the chart
  "boss": 57200000                 when a real fight averages less than PoB's Full DPS; or words ("being rechecked") when no number can be trusted yet
  "low": [6900000, "only one bolt hits"]   the first version's damage when what nobody has tested is false, and what that is
  "leans": {"custom-modifier:140-more-damage": {"kind": "open", "about": "What has to be true.", "without": 6900000}}
                                   a line of the final check in a player's words, by its id up to the @ (tools/build_data.py LEANS)
  "making": "Tiers 11-15 are next"      still being made, and how far it is
  "unchecked": "why"               only for a build shown without a receipt; the page says so
  "fault": "why"                   a fault found after the receipt passed; shown on every version until you save an entry without it
  "left_out": "why"}               not on the page at all
Everything but id, name and files is optional. The owner's picks and rejections aren't words of a page: `status` saves them."""
COLUMNS = {"cls": "class", "sub": "summary", "art": "picture", "c": "colour", "d": "dark_colour", "ac": "accent", "main": "main_version", "making": "making", "unchecked": "unchecked",
           "fault": "fault", "left_out": "left_out"}


# ---------------------------------------------------------------- reading
LIVE = " - Live.xml"      # how the player names the import of a build they play


def asked(query: str, args: tuple = (), kinds: tuple = ("builds", "build-receipts", "build-status", "build-withdrawn", "build-game", "owner-bars", "verdicts")) -> list[dict]:
    with records.ONE_AT_A_TIME:
        cur = records.connect(*kinds).execute(query, args)
        names = [c[0] for c in cur.description]
        return [dict(zip(names, r)) for r in cur]


def newest(table: str, by: str = "build") -> dict[str, dict]:
    """The row that counts of each build: the one saved last."""
    return {r[by]: r for r in asked(f'select * from "{table}" order by at, save, line')}


def entries() -> list[dict]:
    """Every build's words as its page wants them (FORMAT), oldest build first, put together from the tables."""
    rows, first = newest("build", "id"), {r["id"]: r["at"] for r in asked("select id, min(at) at from build group by id")}
    beside = {}
    for table in records.BUILD_PARTS:
        for r in asked(f'select * from "{table}" order by save, line, rowid'):
            beside.setdefault((r["save"], r["line"]), {}).setdefault(table, []).append(r)
    return [_entry(rows[i], beside.get((rows[i]["save"], rows[i]["line"]), {})) for i in sorted(rows, key=lambda i: (first[i], rows[i]["line"], i))]


def _entry(b: dict, beside: dict[str, list[dict]]) -> dict:
    out = {"id": b["id"], "name": b["name"], **{k: b[c] for k, c in COLUMNS.items() if b[c]}}
    text = beside.get("build_text", [])

    def said(path: str | None, loadout: str | None) -> dict:
        mine = [t for t in text if (t["path"], t["loadout"]) == (path, loadout)]
        loop = [t["text"] for t in mine if t["kind"] == "loop"]
        return ({"loop": loop} if loop else {}) | {t["kind"]: t["text"] for t in mine if t["kind"] != "loop"}
    out |= said(None, None)
    if (boss := b["boss_dps"] if b["boss_dps"] is not None else b["boss_words"]) is not None:
        out["boss"] = boss
    if b["low_dps"] is not None:
        out["low"] = [b["low_dps"], b["low_when"]]
    if leans := {x["finding"]: {k: v for k, v in (("kind", x["kind"]), ("about", x["about"]), ("without", x["without_dps"])) if v is not None} for x in beside.get("build_lean", [])}:
        out["leans"] = leans
    out["files"] = []
    for f in beside.get("build_file", []):
        mine = lambda t: [r for r in beside.get(t, []) if r["path"] == f["path"]]  # noqa: E731, B023
        one = {"path": f["path"]} | ({"label": f["label"]} if f["label"] else {})
        shown = mine("build_version")
        if order := [v["loadout"] for v in sorted(shown, key=lambda v: v["place"] or 0) if v["place"]]:
            one["loadouts"] = order
        if names := {v["loadout"]: v["name"] for v in shown if v["name"]}:
            one["names"] = names
        facts: dict[str, dict] = {}
        for r in mine("build_fact"):
            facts.setdefault(r["loadout"], {})[r["name"]] = r["text"]
        own = {x: said(f["path"], x) for x in dict.fromkeys(t["loadout"] for t in mine("build_text"))}
        out["files"].append(one | ({"facts": facts} if facts else {}) | ({"own": own} if own else {}))
    return out


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", re.sub("['’]", "", name.lower())).strip("-")


def of_file(path: str) -> str | None:
    """The id of the build a PoB file belongs to, by its path in the private folder."""
    found = asked("select b.id from build b join build_file f on f.save = b.save and f.line = b.line where f.path = ? order by b.at desc limit 1", (path,))
    return found[0]["id"] if found else None


def of(file: Path) -> str | None:
    """The same for a file anywhere on this computer. One outside the private folder belongs to no build."""
    try:
        return of_file(file.resolve().relative_to(paths.data_dir().resolve()).as_posix())
    except ValueError:
        return None


def standing() -> dict[str, dict]:
    """PoB file, by its path in the private folder -> {"id", "status", "why"} of its build."""
    states = newest("build_status")
    return {f["path"]: {"id": e["id"], **{k: (states.get(e["id"]) or {"status": "waiting", "why": None})[k] for k in ("status", "why")}} for e in entries() for f in e["files"]}


def playing(ids: set[str] | None = None) -> list[dict]:
    """The builds the owner plays now, of these."""
    states = newest("build_status")
    return [e for e in entries() if (ids is None or e["id"] in ids) and states.get(e["id"], {}).get("status") == "playing"]


def live_of(folder: str | Path) -> Path | None:
    """The player's own import of a build, as last copied into its folder (build_place.py live): what they really wear and have allocated."""
    return next(iter(sorted(paths.private(*Path(folder).parts).glob(f"*{LIVE}"))), None)


def find(name: str) -> dict:
    """The build with this id, or the only one whose name, class or files hold these words."""
    known, words = {e["id"]: e for e in entries()}, set(slug(name).split("-"))
    if name in known or slug(name) in known:
        return known.get(name) or known[slug(name)]
    text = {i: set(slug(" ".join([i, e["name"], e.get("cls", ""), *(f["path"] for f in e["files"])])).split("-")) for i, e in known.items()}
    hits = [i for i in known if words <= text[i]]
    if len(hits) == 1:
        return known[hits[0]]
    raise SystemExit(f"{len(hits)} builds fit {name!r}: {', '.join(hits)}" if hits else f"no build is called {name!r}. `list --status all` lists them")


@functools.cache
def _file_now(path: str) -> str | None:
    file = paths.private(*path.split("/"))
    return receipt.fingerprint(file) if file.exists() else None


def numbers(build: dict, all_: bool = False) -> list[dict]:
    """The numbers of every loadout of a build, each with `holds`: empty while it may be quoted as current, else why not. The last final check of each file only,
    unless all_."""
    out, void = [], asked("select * from build_withdrawn where build = ? and number is null", (build["id"],))
    for f in build["files"]:
        checks = asked("select * from build_receipt where path = ? order by made_at desc", (f["path"],))
        for n, r in enumerate(checks if all_ else checks[:1]):
            for m in asked("select * from build_measure where save = ? order by rowid", (r["save"],)):
                gone = next((w for w in void if w["loadout"] in (None, m["loadout"]) and w["at"][:16] > r["made_at"][:16].replace(" ", "T")), None)   # a check of the same minute is the newer one
                holds = (f"WITHDRAWN: {gone['why']}" if gone else "an older check" if n else "its file is gone" if not (now := _file_now(f["path"]))
                         else "the file changed since" if now != r["fingerprint"] else f"measured with another Path of Building ({r['game_version']})" if r["pob_commit"] != receipt.pob_pin() else "")
                missing = [x["what"] for x in asked("select what from build_left_out where save = ? and loadout = ? order by rowid", (m["save"], m["loadout"]))]
                out.append({**m, "left_out": missing, "path": f["path"], "made_at": r["made_at"], "game_version": r["game_version"], "ok": r["ok"], "holds": holds})
    return out


def state(build_id: str) -> dict:
    return newest("build_status").get(build_id) or {"status": "waiting", "why": None, "at": None, "verdict_id": None}


# ---------------------------------------------------------------- saving
def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _save(kind: str, *rows: dict) -> None:
    place = records.KINDS[kind].files[0].rsplit("/", 1)[0].split("/")
    at = time.time_ns()  # to the nanosecond: of two saves in one second the later one counts
    path = paths.private(*place, f"{time.strftime('%Y%m%d-%H%M%S', time.gmtime(at // 10**9))}-{at % 10**9:09d}{secrets.token_hex(3)}.jsonl")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")


def row(prefix: str, **fields) -> dict:
    return {"id": f"{prefix}-{paths.new_number(18)}", "at": fields.pop("at", None) or _now(), **{k: v for k, v in fields.items() if v is not None}}


def problems(e: dict) -> list[str]:
    known = {"id", "name", "files", "loop", "buttons", "catch", "boss", "low", "leans", *COLUMNS}
    out = [f"unknown field {k}" for k in e if k not in known]
    out += [f"{k} is missing" for k in ("id", "name") if not e.get(k)]
    if e.get("id") and slug(e["id"]) != e["id"]:
        out.append("id: letters, digits and hyphens only")
    for f in e.get("files", []):
        if not f.get("path", "").startswith("builds/") or not paths.private(*f["path"].split("/")).exists():
            out.append(f"no such file in the private folder: {f.get('path')}")
        out += [f"unknown field {k} of a file" for k in f if k not in ("path", "label", "loadouts", "names", "facts", "own")]
    return out


def save_entry(e: dict, at: str | None = None) -> None:
    if bad := problems(e):
        raise SystemExit("not saved:\n  " + "\n  ".join(bad))
    _save("builds", {"at": at or _now(), **e, "files": e.get("files", [])})


def keep(file: Path, body: dict) -> str | None:
    """Save a final check: its numbers and what they rest on. A file no build names yet becomes a build that waits for the owner's word. None outside builds/."""
    try:
        path = file.resolve().relative_to(paths.data_dir().resolve()).as_posix()
    except ValueError:
        return None
    if not path.startswith("builds/"):
        return None
    lock = json.loads((receipt.ROOT / "vendor" / "pob-poe2.lock").read_text(encoding="utf-8"))
    to = paths.private("build-records", "receipts", f"{body['made'][:10]}-{body['id']}.json")
    to.parent.mkdir(parents=True, exist_ok=True)
    said = {**body, "path": path, "game_version": lock["game_version"] if lock["commit"][:12] == body["pob"] else "before " + lock["game_version"]}
    to.write_text(json.dumps(said, ensure_ascii=False) + "\n", encoding="utf-8")
    if known := of_file(path):
        return known
    name = re.sub(r"\s*-\s*dev$", "", file.stem)
    taken = {e["id"] for e in entries()}
    new = next(i for i in (slug(name), slug(f"{name} {file.parent.name}"), f"{slug(name)}-{body['id']}") if i not in taken)
    save_entry({"id": new, "name": name, "files": [{"path": path}]})
    _save("build-status", row("BS", build=new, status="waiting", why="Went through its final check, not judged yet."))
    return new


# ---------------------------------------------------------------- the command
def short(x: float | None) -> str:
    return "?" if x is None else f"{x / 1e6:.1f}M" if x >= 1e6 else f"{x / 1e3:.0f}k" if x >= 1e4 else f"{x:,.0f}"


def counts(m: dict) -> str:
    """What stands behind PoB's damage whenever it is quoted: what isn't in it, and the average with it."""
    if not m["looked"]:
        return " (whether it leaves something out wasn't checked: fights.py play)"
    if not m["left_out"]:
        return ""
    between = "" if m["sim_high"] - m["sim_low"] < 0.02 * m["sim_likely"] else f", {short(m['sim_low'])} to {short(m['sim_high'])}"
    return f" (leaves out {'; '.join(m['left_out'])}. With them {short(m['sim_likely'])} on average{between})"


def _line(m: dict) -> str:
    res = "/".join("?" if m[k] is None else f"{m[k]:.0f}" for k in ("fire", "cold", "lightning", "chaos"))
    return (f"{m['loadout']}: {short(m['dps'])} PoB damage{counts(m)}, {short(m['effective_life'])} effective life, {'' if m['speed'] is None else f'''{m['speed']:.3g} m/s, '''}rarity {short(m['rarity'])}%, "
            f"resistances {res}, juiced boss {'not worked out' if m['boss_seconds'] is None else f'''{m['boss_seconds']:.3g} s'''}")


def _written(e: dict, m: dict, fact: str) -> str | None:
    """What the build's page says about one loadout that PoB doesn't give."""
    facts = next((f.get("facts", {}) for f in e["files"] if f["path"] == m["path"]), {})
    return facts.get(m["loadout"], {}).get(fact) or facts.get("*", {}).get(fact)


def cmd_list(a) -> int:
    states, played = newest("build_status"), {r["build"] for r in asked("select build from build_game")}
    want = STATES if a.status == "all" else tuple(a.status.split(",")) if a.status else tuple(s for s in STATES if s not in OVER)
    if unknown := set(want) - set(STATES):
        raise SystemExit(f"no status {', '.join(unknown)}; they are {', '.join(STATES)}")
    shown, kept, who = 0, 0, blind.subject()
    for e in sorted(entries(), key=lambda e: STATES.index(states.get(e["id"], {}).get("status", "waiting"))):
        s = states.get(e["id"], {"status": "waiting"})
        if s["status"] not in want or a.text and not set(slug(a.text).split("-")) <= set(slug(" ".join([e["id"], e["name"], e.get("cls", ""), e.get("sub", ""), *(f["path"] for f in e["files"])])).split("-")):
            continue
        if blind.about(" ".join([e["id"].replace("-", " "), e["name"], e.get("skill") or ""]), who):
            kept += 1
            continue
        got = [] if s["status"] in OVER else [m for m in numbers(e) if not m["holds"].startswith("WITHDRAWN")]
        m = max(got, key=lambda m: (not m["holds"], m["dps"] or 0), default=None)
        number = "no number to quote"
        if m:
            real = _written(e, m, "Average on a boss")
            number = (f"{short(m['dps'])} PoB{counts(m)}{f', boss average {real}' if real else ''}, {short(m['effective_life'])} life"
                      + (f" (NOT CURRENT: {m['holds']})" if m["holds"] else f", patch {m['game_version']}"))
        print(f"{s['status']:<9} {e['id']}: {e['name']}. {number}; {'has in-game results' if e['id'] in played else 'not tested in game'}")
        shown += 1
    if kept:
        print(blind.said(kept))
    print(f"{shown} builds. PoB is the best loadout of the last final check; `show <build>` says what it rests on.")
    return 0


def cmd_show(a) -> int:
    e = find(a.build)
    if blind.about(" ".join([e["id"].replace("-", " "), e["name"], e.get("skill") or ""]), blind.subject()):
        raise SystemExit(blind.said(1))
    s, quote = state(e["id"]), None
    if s["verdict_id"]:
        quote = next(iter(asked("select quote from verdict where id = ?", (s["verdict_id"],))), {}).get("quote")
    print(f"{e['name']} ({e['id']}){', ' + e['cls'] if e.get('cls') else ''}: {s['status'].upper()}{' since ' + s['at'][:10] if s['at'] else ''}. {s['why'] or ''}".rstrip())
    if quote:
        print(f"The owner: \"{quote}\" ({s['verdict_id']})")
    for label, text in (("Buttons", e.get("buttons")), ("Catch", e.get("catch")), ("FAULT", e.get("fault"))):
        if text:
            print(f"{label}: {text}")
    got = numbers(e)
    print("Numbers (Path of Building, not the game):" if got else "No final check is saved, so it has no numbers to quote.")
    for m in got:
        print(f"  {'NOT CURRENT, ' + m['holds'] + ': ' if m['holds'] and not m['holds'].startswith('WITHDRAWN') else ''}"
              + (f"{m['loadout']}: {m['holds']}" if m["holds"].startswith("WITHDRAWN") else _line(m)))
    for r in {(m["receipt_id"], m["made_at"], m["game_version"], m["ok"]) for m in got}:
        print(f"  Check {r[0]}, {r[1]}, patch {r[2]}{'' if r[3] else ', FAILED checks'}")
        rests = asked("select * from build_finding where receipt_id = ? and (unproven or level = 'fail' and reason is null) order by unproven, dps_without", (r[0],))
        for f in rests[:a.most]:
            where = f" [{f['loadout']}]" if f["loadout"] else ""
            print(f"    CONDITIONAL{where}: {f['what']}" if f["unproven"] else f"    FAILED{where}: {f['what']}")
        if len(rests) > a.most:
            print(f"    and {len(rests) - a.most} more (--most {len(rests)})")
    for f in e["files"]:
        for loadout, facts in f.get("facts", {}).items():
            print(f"  Written down for {'every loadout' if loadout == '*' else loadout}: " + ", ".join(f"{k} {v}" for k, v in facts.items()))
    for w in asked("select number, why, at from build_withdrawn where build = ? and number is not null order by at", (e["id"],)):
        print(f"  WITHDRAWN, never quote: {w['number']}. {w['why']}")
    game = asked("select * from build_game where build = ? order by at", (e["id"],))
    real = outcomes.of_build([f["path"] for f in e["files"]]) if e["files"] else []
    print("In game:" if game or real else "Not tested in game.")
    for g in game:
        print(f"  {g['at'][:10]} {g['result']}: {g['what']}{' = ' + g['value'] if g['value'] else ''} ({g['source'] or 'source not saved'})")
    for r in real:
        print(f"  The owner's boss fights, {r}")
    print("Files: " + ", ".join(f["path"] for f in e["files"]) if e["files"] else "No file: an idea only.")
    for folder in sorted({f["path"].rpartition("/")[0] for f in e["files"]}):
        if live := live_of(folder):
            print(f"THEIR LIVE CHARACTER in this build, hold yours against it before you change or price anything: {live} (a newer one on their computer? build_place.py live)")
        if (notes := paths.private(*folder.split("/"), "working-notes.md")).exists():
            print(f"Working notes, older than the numbers above: {notes}")
    return 0


def cmd_history(a) -> int:
    e = find(a.build)
    for s in asked("select at, status, why from build_status where build = ? order by at", (e["id"],)):
        print(f"{s['at'][:16]} {s['status']}: {s['why'] or ''}")
    for m in numbers(e, all_=True):
        print(f"{m['made_at'][:16]} {_line(m)} [{m['holds'] or 'current'}; check {m['receipt_id']}, patch {m['game_version']}]")
    for w in asked("select * from build_withdrawn where build = ? order by at", (e["id"],)):
        print(f"{w['at'][:16]} withdrawn {w['number'] or w['loadout'] or 'everything measured before'}: {w['why']}")
    return 0


def cmd_status(a) -> int:
    e, verdict = find(a.build), None
    if a.said:
        import ledger
        kind = {"playing": "picked", "picked": "picked", "rejected": "rejected"}.get(a.status, "neutral")
        verdict = ledger.add("verdicts", {"build": e["id"], "subject": e["name"], "kind": "build", "verdict": kind, "tags": [], "quote": a.said, "lesson": a.why, "watch": [],
                                          "evidence": [e["files"][0]["path"] if e["files"] else f"builds/{e['id']}"], "confidence": "confirmed", "game_version": _game(), "by": "claude"})["id"]
    _save("build-status", row("BS", build=e["id"], status=a.status, why=a.why, verdict_id=verdict, source=a.source))
    print(f"{e['id']} is {a.status}" + (f", verdict {verdict}" if verdict else ""))
    return 0


def _game() -> str:
    return json.loads((receipt.ROOT / "vendor" / "pob-poe2.lock").read_text(encoding="utf-8"))["game_version"]


def cmd_withdraw(a) -> int:
    e = find(a.build)
    _save("build-withdrawn", row("BW", build=e["id"], loadout=a.loadout, number=a.number, why=a.why, source=a.source))
    print(f"{e['id']}: {a.number or a.loadout or 'every number measured until now'} is withdrawn")
    return 0


def tested(build_id: str, what: str, result: str, value: str | None, source: str) -> None:
    """Saves what a build did in the game, for `show` and tools/outcomes.py."""
    _save("build-game", row("BG", build=build_id, what=what, result=result, value=value, source=source))


def cmd_tested(a) -> int:
    e = find(a.build)
    tested(e["id"], a.what, a.result, a.value, a.source)
    print(f"{e['id']}: saved what happened in game")
    return 0


def cmd_entry(a) -> int:
    print(json.dumps(find(a.build), ensure_ascii=False, indent=1))
    return 0


def cmd_save(a) -> int:
    e = json.loads(sys.stdin.read() if a.file == "-" else Path(a.file).read_text(encoding="utf-8"))
    save_entry(e)
    import subprocess
    page = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "build_data.py")], stdout=subprocess.PIPE, text=True, encoding="utf-8")   # a command of its own: it needs this file
    print(f"{e['id']} saved. On the builds page: {page.stdout.strip() or 'not written, see above'}")
    return 0


def _newest_bar(what: str, gear: str, build: str | None) -> dict:
    """What they asked of this very build comes before what they ask of all, and never counts for another."""
    rows = asked("select * from owner_bar where what = ? and ifnull(gear, '') = ? and (build is null or build = ?) order by build is not null, at, save, line", (what, gear, build), ("builds", "owner-bars"))
    return rows[-1] if rows else {}


def least(what: str, gear: str = "", build: str | None = None) -> float | None:
    """The owner's newest minimum for this, None when they gave none."""
    return _newest_bar(what, gear, build).get("least")


def goal(what: str, gear: str = "", build: str | None = None) -> float | None:
    """What the owner would like above the minimum, None when they named only a minimum."""
    return _newest_bar(what, gear, build).get("goal")


def bars() -> dict[tuple, dict]:
    """(what, on which gear, only for which build) -> the newest minimum."""
    return {(r["what"], r["gear"], r["build"]): r for r in asked("select * from owner_bar order by at, save, line")}


def cmd_bar(a) -> int:
    if a.what:
        if a.least is None or not a.said:
            raise SystemExit("a new minimum needs a number and --said, the owner's words")
        if a.goal is not None and a.goal <= a.least:
            raise SystemExit("--goal is what they would like above the minimum, so it has to be higher")
        _save("owner-bars", row("OB", what=a.what, gear=a.gear, least=a.least, goal=a.goal, unit=a.unit, said=a.said, build=a.build and find(a.build)["id"]))
    now = bars()
    for (what, gear, build), r in now.items():
        print(f"{what}{' on ' + gear if gear else ''}{', only ' + build if build else ''}: at least {short(r['least'])} {r['unit'] or ''}{', goal ' + short(r['goal']) if r['goal'] else ''} ({r['at'][:10]}: \"{r['said']}\")")
    if not now:
        print("No minimums are saved.")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, epilog="An entry:\n" + FORMAT, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    x = sub.add_parser("list")
    x.add_argument("--status", help="comma list, or all")
    x.add_argument("--text", help="words of its name, class or file")
    for name in ("show", "history", "entry"):
        x = sub.add_parser(name)
        x.add_argument("build")
        if name == "show":
            x.add_argument("--most", type=int, default=12, help="lines shown of what a check rests on")
    x = sub.add_parser("status")
    x.add_argument("build")
    x.add_argument("status", choices=STATES)
    x.add_argument("--why", required=True)
    x.add_argument("--said")
    x.add_argument("--source")
    x = sub.add_parser("withdraw")
    x.add_argument("build")
    x.add_argument("--why", required=True)
    x.add_argument("--loadout")
    x.add_argument("--number")
    x.add_argument("--source")
    x = sub.add_parser("tested")
    x.add_argument("build")
    x.add_argument("what")
    x.add_argument("result", choices=RESULTS)
    x.add_argument("--value")
    x.add_argument("--source", required=True)
    x = sub.add_parser("save")
    x.add_argument("file")
    x = sub.add_parser("bar")
    x.add_argument("what", nargs="?")
    x.add_argument("least", nargs="?", type=float)
    x.add_argument("--goal", type=float, help="what they would like, above the minimum")
    x.add_argument("--unit")
    x.add_argument("--gear")
    x.add_argument("--build", help="only for this build")
    x.add_argument("--said")
    a = p.parse_args()
    return {"list": cmd_list, "show": cmd_show, "history": cmd_history, "status": cmd_status, "withdraw": cmd_withdraw, "tested": cmd_tested, "entry": cmd_entry, "save": cmd_save, "bar": cmd_bar}[a.cmd](a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
