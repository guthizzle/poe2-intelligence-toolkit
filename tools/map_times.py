#!/usr/bin/env python3
"""Times every map the owner runs, from the log file the game writes: area, level, character, minutes, trips out and deaths.

  python tools/map_times.py read [--log <Client.txt>]   add what the log has that isn't saved yet (tools/browsed.py does it by itself every few minutes)
  python tools/map_times.py show [--days 7] [--character <name>]   the maps, the time each kind of area takes, and deaths

Only a log is read, never the game (decision 0011). Of the log only five kinds of line are looked at: an area was entered, its name, a
character died or levelled up, AFK on or off, and the game or its login screen opened. Chat is skipped unread, and no other player's name is
saved. Saved in maps/<month>.tsv in the private folder (tools/paths.py) and in the table `map_run` of tools/records.py.

One row is one map, from first entering it until it was left for good:
  seconds   inside it and its side areas (abyss, breach boss), loading screens included, time marked AFK left out
  away      in towns and hideouts, or anywhere else, between two visits
  deaths    of the character itself
A map is saved an hour after it was last left, because until then it may be entered again. The log doesn't say whether its boss died,
nor who plays: the character comes from its level-ups and deaths since the login screen, and stays empty where there were none.
Campaign areas aren't saved. The log's place, if it isn't in the usual ones: "client_log" in local/paths.json. Stdlib only.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable, Iterator, NamedTuple

import paths

COLUMNS = ("id", "started", "ended", "area", "code", "kind", "level", "character", "class", "character_level", "seconds", "away", "visits", "deaths",
           "side_areas", "game_version")
USUAL = ("C:/Program Files (x86)/Steam/steamapps/common/Path of Exile 2/logs/Client.txt",
         "C:/Program Files (x86)/Grinding Gear Games/Path of Exile 2/logs/Client.txt")
CLOSED = timedelta(hours=1)   # nobody enters a map again after this long outside
OWN = 5                       # level-ups and deaths before a new name counts as the owner's character

LINE = re.compile(rb"^(\d{4}/\d\d/\d\d \d\d:\d\d:\d\d) \d+ \w+ \[\w+ Client \d+\] (.*)$")
STARTED = b"LOG FILE OPENING"
WANTED = (b"] Generating level ", b"] [SCENE] Set Source [", b"] : ", b".login.pathofexile", b"] [HTTP2] User agent: ", STARTED)
RULES = tuple((kind, re.compile(rule)) for kind, rule in (
    ("enter", r'Generating level (\d+) area "([^"]+)" with seed (\d+)'),
    ("name", r"\[SCENE\] Set Source \[([^\]]+)\]"),
    ("death", r": (\S+) has been slain\."),
    ("level", r": (\S+) \(([^)]+)\) is now level (\d+)"),
    ("other", r": (\S+) has (?:joined|left) the area\."),
    ("afk", r": AFK mode is now (ON|OFF)\b"),
    ("login", r"Connected to \S+\.login\.pathofexile"),
    ("version", r"\[HTTP2\] User agent: PoE \S*?/tags/(\S+)")))
HUB = re.compile(r"Hideout|[Tt]own(?:_|$)|_Hub$|^IncursionHub")
CLAIMABLE = re.compile(r"MapHideout\w*_Claimable")   # a map that holds a hideout to win
CAMPAIGN = re.compile(r"(?:C_)?[GP]\d|Abyss_Intro")
KINDS = (("MapUberBoss_", "boss"), ("Map", "map"), ("ExpeditionLogBook", "logbook"), ("ExpeditionSubArea", "logbook boss"), ("Sanctum", "trial"),
         ("IncursionTemple", "temple"), ("Conquerors", "conquerors"), ("ChayulaLeague", "breach"), ("BreachDomain", "breach"), ("RitualLeagueBoss", "boss"),
         ("Abyss_Pinnacle", "boss"), ("ExpeditionLeagueBoss", "boss"), ("Abyss_", "abyss"))


class Event(NamedTuple):
    at: datetime               # as the log has it: the computer's own clock
    kind: str
    said: tuple
    place: int                 # where its line starts in the file


def events(lines: Iterable[bytes], place: int = 0) -> Iterator[Event]:
    """The few lines that matter. A last line that isn't whole yet is left for the next time."""
    for raw in lines:
        here, place = place, place + len(raw)
        if not raw.endswith(b"\n") or not any(w in raw for w in WANTED):
            continue
        if STARTED in raw[:60]:
            yield Event(datetime.strptime(raw[:19].decode(), "%Y/%m/%d %H:%M:%S"), "opened", (), here)
        elif line := LINE.match(raw.rstrip(b"\r\n")):
            text = line[2].decode("utf-8", "replace")
            for kind, rule in RULES:
                if found := rule.match(text):
                    yield Event(datetime.strptime(line[1].decode(), "%Y/%m/%d %H:%M:%S"), kind, found.groups(), here)
                    break


def place_of(code: str) -> str:
    """hub, campaign, or the kind of endgame area."""
    if HUB.search(code) and not CLAIMABLE.fullmatch(code):
        return "hub"
    return "campaign" if CAMPAIGN.match(code) else next((kind for start, kind in KINDS if code.startswith(start)), "other")


class Run:
    def __init__(self, at: datetime, code: str, level: int, version: str):
        self.code, self.level, self.version, self.name = code, level, version, ""
        self.first = self.last = at
        self.visits, self.seconds, self.sides = 0, 0.0, []
        self.stints: list[int] = []
        self.died: list[tuple[int, str]] = []
        self.keys: set[tuple[str, str]] = set()


class Reading:
    """The log read once, front to back. A stint is the time between two login screens, so one character."""

    def __init__(self, version: str = "") -> None:
        self.runs: list[Run] = []
        self.stints: list[Counter] = [Counter()]
        self.levels: dict[str, list[tuple[datetime, str, int]]] = defaultdict(list)
        self.others: set[str] = set()
        self.now: Run | None = None      # the map the owner is in
        self.came = self.last = None     # when they entered it, and the time of the newest line
        self.afk: datetime | None = None
        self.idle = 0.0
        self.unnamed: tuple[Run, str] | None = None
        self.before = ""                 # the place they were in: its kind
        self.version = version
        self.resume: tuple[int, str, datetime] | None = None   # the newest place in the file from which reading again loses nothing, with the version and time there

    def leave(self, at: datetime) -> None:
        self.unnamed = None
        if not self.now:
            return
        if self.afk:
            self.idle += (at - self.afk).total_seconds()
        self.now.seconds += max(0.0, (at - self.came).total_seconds() - self.idle)
        self.now.last, self.now, self.afk = at, None, None

    def enter(self, at: datetime, level: str, code: str, seed: str) -> None:
        inside, kind, key = self.now, place_of(code), (code, seed)
        self.leave(at)
        if kind not in ("hub", "campaign"):
            run = next((r for r in reversed(self.runs) if key in r.keys and at - r.last <= CLOSED), None)
            if not run and inside and not code.startswith("Map"):   # straight from a map into something in it
                run = inside
                run.sides.append(code)
            elif not run and self.before == "campaign" and kind in ("abyss", "other"):
                kind = "campaign"                                     # a part of a campaign area
            elif not run:
                run = Run(at, code, int(level), self.version)
                self.runs.append(run)
            if run:
                run.keys.add(key)
                run.visits += inside is not run
                self.now, self.came, self.idle, self.afk = run, at, 0.0, None
                if len(self.stints) - 1 not in run.stints:
                    run.stints.append(len(self.stints) - 1)
                self.unnamed = (run, code)
        self.before = kind

    def take(self, e: Event) -> None:
        if e.kind in ("opened", "login"):
            self.leave(self.last or e.at if e.kind == "opened" else e.at)   # the game closed at its last line, not when it was opened again
            self.stints.append(Counter())
            self.before = ""
            if all(e.at - r.last > CLOSED for r in self.runs[-50:]):
                self.resume = e.place, self.version, e.at
        elif e.kind == "enter":
            self.enter(e.at, *e.said)
        elif e.kind == "name" and self.unnamed and e.said[0] not in ("(null)", "(unknown)"):
            run, code = self.unnamed
            if code == run.code:
                run.name = e.said[0]
            else:
                run.sides = [e.said[0] if s == code else s for s in run.sides]
            self.unnamed = None
        elif e.kind == "death":
            self.stints[-1][e.said[0]] += 1
            if self.now:
                self.now.died.append((len(self.stints) - 1, e.said[0]))
        elif e.kind == "level":
            name, cls, level = e.said
            self.stints[-1][name] += 1
            self.levels[name].append((e.at, cls, int(level)))
        elif e.kind == "other":
            self.others.add(e.said[0])
        elif e.kind == "afk" and self.now:
            if e.said[0] == "ON":
                self.afk = self.afk or e.at
            elif self.afk:
                self.idle += (e.at - self.afk).total_seconds()
                self.afk = None
        elif e.kind == "version":
            self.version = e.said[0]
        self.last = max(self.last or e.at, e.at)

    def characters(self, known: Iterable[str]) -> list[str]:
        """Whose stint each was. Other players' level-ups and deaths are in the log too, but they also join and leave the area."""
        total = sum(self.stints, Counter())
        own = set(known) | {n for n, times in total.items() if times >= OWN and n not in self.others}
        return [next((n for n, _ in stint.most_common() if n in own), "") for stint in self.stints]

    def rows(self, now: datetime, known: dict[str, tuple[str, int]]) -> list[dict]:
        """Every map that is over. `known`: the class and level each saved character had last."""
        who, out = self.characters(known), []
        for r in self.runs:
            if r is self.now or now - r.last <= CLOSED:
                continue
            name = next((who[s] for s in r.stints if who[s]), "")
            cls, level = known.get(name, ("", ""))
            for at, *was in self.levels[name] if name else ():
                if at <= r.last:
                    cls, level = was
            started, ended = utc(r.first), utc(r.last)
            out.append({"id": f"{started} {r.code}", "started": started, "ended": ended, "area": r.name or r.code, "code": r.code, "kind": place_of(r.code), "level": r.level,
                        "character": name, "class": cls, "character_level": level, "seconds": round(r.seconds),
                        "away": max(0, round((r.last - r.first).total_seconds() - r.seconds)), "visits": r.visits,
                        "deaths": sum(who[s] == n for s, n in r.died if n), "side_areas": ", ".join(dict.fromkeys(r.sides)), "game_version": r.version})
        return out


def utc(at: datetime) -> str:
    return f"{at.astimezone(timezone.utc):%Y-%m-%dT%H:%M:%SZ}"


# ---------------------------------------------------------------- what is saved
def folder() -> Path:
    return paths.private("maps")


def saved(where: Path | None = None) -> list[dict]:
    out = []
    for path in sorted((where or folder()).glob("20*.tsv")):
        with path.open(encoding="utf-8", newline="") as fh:
            out += csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)
    return out


def game_version() -> str:
    """The game's version, from the newest map."""
    return next((r["game_version"] for r in reversed(saved()) if r.get("game_version")), "")


def whole(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_text(text, encoding="utf-8", newline="")
    part.replace(path)


def log_file(given: str | None = None) -> Path | None:
    local = paths.ROOT / "local" / "paths.json"
    told = given or (json.loads(local.read_text(encoding="utf-8")).get("client_log") if local.exists() else None)
    return next((p for p in map(Path, [told] if told else USUAL) if p.is_file()), None)


def read(log: Path, now: datetime | None = None) -> int:
    """Read what is new in the log and save it. How many maps are new. It starts at the last login screen before which every map was over."""
    state = folder() / "state.json"
    was = json.loads(state.read_text(encoding="utf-8")) if state.exists() else {}
    size = log.stat().st_size
    if was.get("size") == size and not was["open"]:
        return 0
    if was.get("size", 0) > size:   # a new log; the characters are still the owner's
        was["resume"], was["version"] = 0, ""
    start, known = was.get("resume", 0), {n: tuple(v) for n, v in was.get("characters", {}).items()}
    reading = Reading(was.get("version", ""))
    with log.open("rb") as fh:
        fh.seek(start)
        for e in events(fh, start):
            reading.take(e)
    had = {r["id"]: r for r in saved()}
    rows = {r["id"]: {k: str(v) for k, v in r.items()} for r in reading.rows(now or datetime.now(), known)}
    months = {i[:7] for i, r in rows.items() if had.get(i) != r}
    for month in months:
        kept = sorted((r for i, r in {**had, **rows}.items() if i[:7] == month), key=lambda r: r["id"])
        whole(folder() / f"{month}.tsv", "".join("\t".join(re.sub(r"\s", " ", v) for v in row) + "\n" for row in [COLUMNS, *([r[c] for c in COLUMNS] for r in kept)]))
    own = {n: known.get(n, ("", "")) for n in {*known, *reading.characters(known)} - {""}}
    if reading.resume:   # what holds at that place: a later level would be wrong for the maps read again from there
        start, was["version"], at = reading.resume
        for n in own:
            own[n] = next((x[1:] for x in reversed(reading.levels.get(n, [])) if x[0] <= at), own[n])
    whole(state, json.dumps({"size": size, "resume": start, "version": was.get("version", ""), "open": len(rows) < len(reading.runs), "characters": own}, ensure_ascii=False) + "\n")
    return len(rows.keys() - had.keys())


def read_new() -> int:
    """For a program that runs in the background: nothing to do where the game isn't installed."""
    log = log_file()
    return read(log) if log else 0


# ---------------------------------------------------------------- for people
def cmd_read(a) -> None:
    if not (log := log_file(a.log)):
        sys.exit("The game's log wasn't found. Give it with --log, or put its place in local/paths.json as \"client_log\".")
    print(f"{read(log)} new maps, {len(saved())} saved in {folder()}")


def middle(rows: list[dict]) -> str:
    s = statistics.median(int(r["seconds"]) for r in rows)
    return f"{s // 60:.0f}:{s % 60:02.0f}"


def cmd_show(a) -> None:
    since = f"{datetime.now(timezone.utc) - timedelta(days=a.days):%Y-%m-%dT%H:%M:%SZ}"
    rows = [r for r in saved() if r["started"] >= since and (not a.character or r["character"].lower() == a.character.lower())]
    if not rows:
        print("No maps saved in that time.")
        return
    for r in rows[-a.rows:]:
        s = int(r["seconds"])
        print(f"{r['started'][:16].replace('T', ' ')}  {s // 60:3}:{s % 60:02}  level {r['level']}  {r['area']:<28} {r['character'] or 'character unknown':<22} "
              f"{r['visits']} visits, {r['deaths']} deaths{', ' + r['side_areas'] if r['side_areas'] else ''}")
    groups = defaultdict(list)
    for r in rows:
        groups[r["character"] or "character unknown", r["kind"], int(r["level"])].append(r)
    print("\nMiddle time by character, kind and area level:")
    ranked = sorted(groups.items(), key=lambda g: -len(g[1]))
    for (who, kind, level), found in ranked[:a.rows]:
        print(f"  {who:<22} {kind:<12} level {level}: {middle(found)} over {len(found)}, {sum(int(r['deaths']) for r in found)} deaths")
    if len(ranked) > a.rows:
        print(f"  and {len(ranked) - a.rows} smaller groups (--rows for more)")


def main(fresh=lambda: "") -> None:
    """fresh: takes in what the owner's computer shared since, and says what came (browsed.collect, which reads this module)."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("read")
    p.add_argument("--log", help="the game's Client.txt")
    p.set_defaults(run=cmd_read)
    p = sub.add_parser("show")
    p.add_argument("--days", type=float, default=7)
    p.add_argument("--rows", type=int, default=20, help="how many maps and groups to list")
    p.add_argument("--character")
    p.set_defaults(run=cmd_show)
    a = ap.parse_args()
    if a.cmd == "show" and (said := fresh()):
        print(said)
    a.run(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        import browsed
        main(browsed.collect)
