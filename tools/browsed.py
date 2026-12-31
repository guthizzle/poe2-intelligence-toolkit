#!/usr/bin/env python3
"""Saves the trade listings and own sales the owner looks at in Firefox, each once, for tools/listings.py and tools/sold.py.

  python tools/browsed.py setup [--share <address of a private Git repository>]
        once per computer: lets the Firefox add-on (tools/listing_addon) start this program, and packs the add-on for installing
        --share also pushes the listings there every few minutes, so that other machines can `collect` them
  python tools/browsed.py show
        how many listings and sales were saved, by day, and when the last one was
  python tools/browsed.py collect
        copies what another computer shared into this copy's private folder. `task.py start price` and `craft` do it by themselves
  python tools/browsed.py at-sign-in on|off|show
        Windows: lets the reading of the screen and the sharing below run from sign-in (off by default). Nothing else reads the screen
  python tools/browsed.py host, background
        what Firefox and Windows run; not for people

One listing is one listing: seen again with the same price and item it adds nothing, except one "still there" a day. A new price or a
changed item is a new row under the same id, so the price history stays. While Firefox is open, or from sign-in, this program also times the owner's maps
from the game's log (tools/map_times.py); from sign-in only, it records bone reveals (tools/reveals.py), crafting rolls (tools/rolls.py) and boss fights (tools/boss_kills.py) off the screen, and shares
them all the same way. A sale is the same sale when item and time match.
Which of the owner's accounts sold it comes from the Firefox profile (tools/accounts.py). Two profiles may be open at once. Seller names never get here. How it works, and how to
install the add-on: governance/trade-access.md. Stdlib only.
"""
from __future__ import annotations

import argparse
import contextlib
import gzip
import json
import os
import re
import struct
import subprocess
import sys
import threading
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import accounts
import boss_reader
import listings
import map_times
import paths
import prices
import reveals
import roll_reader
import screen_reader
import toolkit
import trade_rows

NAME = "poe2_toolkit_listings"
ADDON = Path(__file__).resolve().parent / "listing_addon"
MANIFEST = json.loads((ADDON / "manifest.json").read_text(encoding="utf-8"))
ADDON_ID = MANIFEST["browser_specific_settings"]["gecko"]["id"]
FILE = "listings.browsed.tsv"     # one a day, beside the days' other listings
SALES = "history.browsed.jsonl"    # every sale of the owner's own, one file, in sales/ beside the prices
SHARED = "trade/browsed"          # where they lie in the shared repository
MAPS = "maps"                     # the owner's timed maps (tools/map_times.py), one file a month, in the private folder and under SHARED
MONTHLY = (MAPS, "reveals", "reveal-picks", "rolls", "roll-mods", "roll-omens", "boss-fights")   # and what is read off the screen, kept the same way
SOURCE = "browsed"
REMEMBER = 14                     # days a listing is known again; after that it is written in full once more
STILL = timedelta(hours=24)
PUSH_EVERY = 300                  # seconds
ITEM = ("base", "ilvl", "stats", "mods")
FLAGGED = ("fractured", "desecrated", "crafted")
RARITIES = {0: "normal", 1: "magic", 2: "rare", 3: "unique"}  # the site's frameType
DEFENCES = {"Energy Shield": "es", "Evasion Rating": "ev", "Armour": "ar"}


def clock(t: datetime) -> str:
    return f"{t:%Y-%m-%dT%H:%MZ}"


# ---------------------------------------------------------------- one listing
def shown(item: dict) -> dict[str, float]:
    """Defences and damage per second as the item shows them. The site's own "extended" numbers are for 20% quality, and the saved
    listings aren't (governance/jobs/price.md)."""
    values = {trade_rows.plain(p.get("name") or ""): [str(v[0]) for v in p.get("values") or []] for p in item.get("properties") or []}
    first = lambda name: float(re.sub(r"[^\d.]", "", (values.get(name) or ["0"])[0]) or 0)
    hit = lambda *names: sum((int(a) + int(b)) / 2 for n in names for v in values.get(n) or [] for a, b in re.findall(r"(\d+)-(\d+)", v.replace(",", "")))
    out = {short: first(name) for name, short in DEFENCES.items()}
    speed = first("Attacks per Second")
    return out | {"pdps": speed * hit("Physical Damage"),
                  "edps": speed * hit("Elemental Damage", "Fire Damage", "Cold Damage", "Lightning Damage")}


def by_kind(item: dict) -> dict[str, list[dict]]:
    """The site lists fractured, desecrated and crafted modifiers among the explicit ones and flags them (its item reference, read
    2026-12-27). Saved listings keep each kind apart."""
    out: dict[str, list] = {f"{kind}Mods": list(item.get(f"{kind}Mods") or []) for kind in ("explicit", *FLAGGED)}
    out["explicitMods"] = []
    for i, mod in enumerate(item.get("explicitMods") or []):
        flags = (mod.get("flags") or {}) if isinstance(mod, dict) else {}
        kind = next((k for k in FLAGGED if flags.get(k)), "explicit")
        text = mod if isinstance(mod, str) else mod.get("description") or ""
        out[f"{kind}Mods"].append({"description": text, "tier": trade_rows.tier(item, "explicit", i, mod).strip(" {}")})
    return out


def totals(item: dict) -> list[str]:
    """What a waystone adds up to (rarity, pack size, drop chance), as "itemrarity=45"."""
    if not str(item.get("baseType")).startswith("Waystone"):
        return []
    found = ((re.sub(r"[^a-z]", "", trade_rows.plain(p.get("name") or "").lower()), re.search(r"\d+(\.\d+)?", str((p.get("values") or [[""]])[0][0])))
             for p in item.get("properties") or [])
    return [f"{name}={n[0]}" for name, n in found if name and n and name != "quality"]


def row(seen: dict) -> dict:
    """One listing from the add-on as a row of listings.tsv. Raises when it isn't understood."""
    item = dict(seen["item"])
    rarity = str(item.get("rarity") or "").lower()
    item["extended"] = {k: v for k, v in (item.get("extended") or {}).items() if k in ("mods", "hashes")} | shown(item)
    extra = totals(item) + [f"{word}=1" for word, true in (("mirrored", item.get("duplicated")),
                                                             ("unidentified", item.get("identified") is False)) if true]
    item |= by_kind(item)
    base = item.get("baseType") or item.get("typeLine") or ""
    if rarity == "unique" and item.get("name"):
        base = f"{item['name']}, {base}"  # so a unique never counts as a rare of its base
    elif rarity == "magic":
        base = item.get("typeLine") or base  # with the names of its modifiers, as the trade page shows it
    item["baseType"], item["ilvl"] = trade_rows.plain(base), item.get("ilvl") or 0
    out = trade_rows.row({"id": seen["id"], "item": item, "listing": {"indexed": seen["indexed"], "price": seen.get("price")}})
    out["stats"] = " ".join([out["stats"], *extra])
    at = datetime.fromtimestamp(seen["at"] / 1000, timezone.utc)
    out |= {"state": "listed", "time": clock(at), "search": SOURCE, "league": item.get("league") or "unknown", "source": SOURCE}
    if bad := listings.problems(out):
        raise ValueError("; ".join(bad))
    return {k: str(out[k]) for k in listings.COLUMNS}


def sale(seen: dict) -> dict:
    """One sale from the owner's sales page, in the form of a visit's file (trade_rows.sales) with item level, tiers and stats beside it."""
    x, item = seen["sale"], dict(seen["sale"]["item"])
    at = datetime.fromisoformat(x["time"]).astimezone(timezone.utc)
    if not re.fullmatch(r"\d+(\.\d+)? [a-z][a-z-]*", f"{x['price']['amount']:g} {x['price']['currency']}"):
        raise ValueError(f"price {x['price']}")
    r = row({"id": x["item_id"], "at": at.timestamp() * 1000, "indexed": x["time"], "price": x["price"], "item": item})
    names = {mark: f"{kind}Mods" for kind, mark in trade_rows.MOD_KINDS}
    mods: dict[str, list[str]] = {}
    for mod in filter(None, r["mods"].split(" | ")):
        mark = mod[:2] if mod[:2] in names else ""
        mods.setdefault(names[mark], []).append(mod[len(mark):])
    rarity = str(item.get("rarity") or RARITIES.get(item.get("frameType"), "")).lower()
    return {"time": f"{at:%Y-%m-%dT%H:%M:%S}+00:00", "item_id": x["item_id"], "league": item.get("league") or x["league"], "price": x["price"], "item": {
        "name": item.get("name") or "", "baseType": trade_rows.plain(item.get("baseType") or item.get("typeLine") or ""), "rarity": rarity,
        "ilvl": item.get("ilvl") or 0, "corrupted": bool(item.get("corrupted")), "stats": r["stats"], **mods}}


class Sales:
    """The owner's sales saved from their sales page. The file is the only truth."""

    def __init__(self, folder: Path | None = None):
        self.path = (folder or paths.prices()).parent / "sales" / SALES
        self.known = self._known()

    def _known(self) -> dict[tuple[str, str], str]:
        self.size = self.path.stat().st_size if self.path.exists() else 0
        out: dict[tuple[str, str], str] = {}
        for x in self.rows():
            if out.get(key := (x["item_id"], x["time"]), accounts.UNKNOWN) == accounts.UNKNOWN:
                out[key] = accounts.of(x)
        return out

    def rows(self) -> list[dict]:
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()] if self.path.exists() else []

    def add(self, looks: list[dict], account: str = accounts.UNKNOWN) -> dict:
        """account: whose Firefox profile this is. A sale saved as unknown is written once more when a later look can tell."""
        if (self.path.stat().st_size if self.path.exists() else 0) != self.size:   # the other profile saved some
            self.known = self._known()
        read, new, unreadable = [], [], 0
        for seen in looks:
            try:
                r = sale(seen)
            except (KeyError, TypeError, ValueError, AttributeError, IndexError) as e:
                unreadable += 1
                print(f"sale not understood: {type(e).__name__}: {e}", file=sys.stderr)
                continue
            read.append(r)
        for league in dict.fromkeys(r["league"] for r in read):   # a page shows one league
            page = [r for r in read if r["league"] == league]
            whose = accounts.of_page(page, self.known, account)
            for r in page:
                key = r["item_id"], r["time"]
                if key not in self.known or self.known[key] == accounts.UNKNOWN != whose:
                    self.known[key] = whose
                    new.append({**r, "account": whose})
        if new:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8", newline="") as fh:
                fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(new, key=lambda r: r["time"]))
            self.size = self.path.stat().st_size
        return {"sales": len(new), "unreadable": unreadable}


class Saved:
    """The listings already saved from browsing. The day files are the only truth; this remembers the last look at each listing."""

    def __init__(self, folder: Path | None = None, now=lambda: datetime.now(timezone.utc)):
        self.folder, self.now, self.last = folder or paths.prices(), now, {}
        self.wrote = self._size()
        self.whole = self.folder.parent / "browsed" / "whole"  # never shared: only for filling in what a row turns out to lack
        for path in sorted(self.folder.glob(f"20*/{FILE}")):
            if path.parent.name >= f"{now() - timedelta(days=REMEMBER):%Y-%m-%d}":
                for r in listings.rows_of(path, listings.COLUMNS):
                    self._note(r)

    def _size(self) -> int:
        return sum(p.stat().st_size for p in self.folder.glob(f"20*/{FILE}"))

    def _note(self, r: dict) -> None:
        old = self.last.get(r["id"])
        self.last[r["id"]] = {**r, **({k: old[k] for k in ITEM} if old and not r["base"] else {})}

    def new(self, r: dict, gone: bool) -> dict | None:
        """The row to write for this look, or None when it says nothing new."""
        old = self.last.get(r["id"])
        if not old:
            return None if gone else r
        if r["time"] <= old["time"]:
            return None  # the same minute, or an older look that waited in the browser
        blank = dict.fromkeys(ITEM, "")
        if gone:
            return None if old["state"] == "gone" else {**r, **blank, "state": "gone", "price": "", "listed": ""}
        if any(r[k] != old[k] for k in ITEM):
            return {**r, "state": "still"}
        waited = prices.when(r["time"]) - prices.when(old["time"])
        if r["price"] != old["price"] or old["state"] == "gone" or waited >= STILL:
            return {**r, **blank, "state": "still"}
        return None

    def add(self, looks: list[dict]) -> dict:
        """Writes what is new, and says what became of every look."""
        if self._size() != self.wrote:   # the other profile saved some
            self.__init__(self.folder, self.now)
        days: dict[str, list[dict]] = {}
        whole: dict[str, list[str]] = {}
        unreadable = 0
        for seen in sorted(looks, key=lambda x: x.get("at") or 0):
            try:
                r = self.new(row(seen), bool(seen.get("gone")))
            except (KeyError, TypeError, ValueError, AttributeError, IndexError) as e:
                unreadable += 1
                print(f"not understood: {type(e).__name__}: {e}", file=sys.stderr)
                continue
            if r:
                self._note(r)
                days.setdefault(r["time"][:10], []).append(r)
                whole.setdefault(r["time"][:10], []).append(json.dumps(seen, ensure_ascii=False, separators=(",", ":")) + "\n")
        for day, lines in whole.items():
            self.whole.mkdir(parents=True, exist_ok=True)
            with gzip.open(self.whole / f"{day}.jsonl.gz", "at", encoding="utf-8", newline="") as fh:
                fh.writelines(lines)
        for day, rows in days.items():
            (self.folder / day).mkdir(parents=True, exist_ok=True)
            listings.append(self.folder / day / FILE, listings.COLUMNS, rows)
        self.wrote = self._size()
        saved = sum(map(len, days.values()))
        return {"saved": saved, "unreadable": unreadable, "seen": len(looks) - saved - unreadable}


# ---------------------------------------------------------------- sharing between computers
def settings() -> dict:
    local = paths.ROOT / "local" / "paths.json"
    return json.loads(local.read_text(encoding="utf-8")) if local.exists() else {}


def grown(new: bytes, path: Path) -> bool:
    """Writes `new` over a file that only ever grows, if it is the longer one. Two sessions doing so at once leave the same file."""
    old = path.read_bytes() if path.exists() else b""
    if len(new) <= len(old) or not new.startswith(old):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"part-{os.getpid()}")
    part.write_bytes(new)
    part.replace(path)
    return True


def share(clone: Path, folder: Path | None = None) -> str:
    """Commits and pushes the day files. "" when done or nothing is new, else what failed; the next call tries again."""
    said = [""]

    def git(*args: str) -> str | None:
        r = None
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
            r = subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=clone, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               stdin=subprocess.DEVNULL, timeout=120, env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"})
        said[0] = " ".join(r.stderr.split())[-300:] if r else "no answer"
        return r.stdout if r and r.returncode == 0 else None

    if git("fetch", "-q", "origin", "main") is None:
        return f"the shared repository can't be reached: {said[0]}"
    if git("reset", "-q", "--hard", "FETCH_HEAD") is None:  # setup made this clone for sharing only
        return f"{clone} can't be brought up to date: {said[0]}"
    here = folder or paths.prices()
    files = {path: clone / SHARED / path.parent.name / FILE for path in sorted(here.glob(f"20*/{FILE}"))}
    if (sales := here.parent / "sales" / SALES).exists():
        files[sales] = clone / SHARED / SALES
    for path, there in files.items():
        if not grown(path.read_bytes(), there) and there.read_bytes() != path.read_bytes():
            return f"{there} holds other rows than {path}"
    for kind in MONTHLY:
        for path in sorted((here.parent / kind).glob("20*.tsv")):   # these are written again as maps end, and only this computer does so
            (clone / SHARED / kind).mkdir(parents=True, exist_ok=True)
            (clone / SHARED / kind / path.name).write_bytes(path.read_bytes())
    git("add", "-A", SHARED)
    if git("diff", "--cached", "--quiet") is not None:
        return ""
    if git("-c", "user.name=harness maintainer", "-c", "user.email=maintainer@example.invalid", "commit", "-q", "-m", "Add listings seen while browsing") is None:
        return f"the listings could not be committed: {said[0]}"
    return "" if git("push", "-q", "origin", "HEAD:main") is not None else f"the push was refused: {said[0]}"


def clones_near(beside: Path | None = None) -> list[Path]:
    """Clones of the shared repository beside this checkout, or one folder further up (a checkout may sit in its owner's folder)."""
    return sorted({p.parent.parent for near in ([beside] if beside else paths.ROOT.parents[:2]) for p in near.glob("*/trade/searches")})


def shortened(looks: dict[str, list[str]]) -> dict[str, list[str]]:
    """Only the first and the last look at each price."""
    times = sorted(looks)
    keep = [t for n, t in enumerate(times) if n in (0, len(times) - 1) or looks[t][0] != looks[times[n - 1]][0] or looks[t][0] != looks[times[n + 1]][0]]
    return {t: looks[t] for t in keep}


def collect_own() -> None:
    """Takes the owner's own listings out of the searches for them in a clone beside this checkout: when each went up and was last seen (own-looks.json), and with its
    lines every price it had (own-prices.json), so that no change of price is lost. {} is what a file holds before its first item."""
    seen, asked = (paths.private("sales") / name for name in ("own-looks.json", "own-prices.json"))
    old = {file: file.read_text(encoding="utf-8") if file.exists() else "{}" for file in (seen, asked)}
    items, prices_ = json.loads(old[seen]), json.loads(old[asked])
    for clone in clones_near():
        for f in sorted((clone / "trade" / "searches").glob("*own-listings*.tsv")):
            for ln in f.read_text(encoding="utf-8").splitlines():
                c = ln.split("\t")
                if c[0] != "listed" or len(c) < 7:
                    continue
                was = items.setdefault(c[3], {"base": c[6], "first": c[5], "seen": c[1]})
                was["first"], was["seen"] = min(was["first"], c[5]), max(was["seen"], c[1])
                if len(c) > 9:
                    was = prices_.setdefault(c[3], {"looks": {}})
                    was |= {"base": c[6], "stats": c[8], "mods": c[9]}
                    was["looks"][c[1]] = [c[4], c[5]]
    for x in prices_.values():
        x["looks"] = shortened(x["looks"])
    for file, found in ((seen, items), (asked, prices_)):
        new = json.dumps(found, ensure_ascii=False, indent=0, sort_keys=True) + "\n"
        if found and new != old[file]:
            file.write_text(new, encoding="utf-8", newline="\n")


def collect(folder: Path | None = None, beside: Path | None = None) -> str:
    """Copies shared listings from a clone near this checkout into the private folder. Reads the clone's newest main, changes nothing in it."""
    clones = clones_near(beside)
    new = 0
    for clone in clones:
        git = lambda *a: toolkit.git(*a, root=clone, timeout=60)  # noqa: B023
        if git("fetch", "-q", "origin", "main") is None:
            return f"listings seen while browsing: {clone.name} can't be reached, so newer ones may be missing"
        for name in (git("ls-tree", "-r", "--name-only", "FETCH_HEAD", SHARED) or "").splitlines():
            text, here = git("show", f"FETCH_HEAD:{name}"), folder or paths.prices()
            to = here / Path(name).parent.name / FILE if name.endswith(FILE) else here.parent / "sales" / SALES if name.endswith(SALES) else None
            if to and text:
                new += grown((text + "\n").encode(), to)
            if text and Path(name).parent.name in MONTHLY:
                to = here.parent / Path(name).parent.name / Path(name).name
                if not to.exists() or to.read_text(encoding="utf-8") != text + "\n":
                    map_times.whole(to, text + "\n")
                    new += 1
    return f"listings, sales, maps, bone reveals, crafting rolls and boss fights from the owner's computer: {new} files are new or longer" if new else ""


# ---------------------------------------------------------------- what Firefox runs
def read(stream) -> dict | None:
    size = stream.read(4)
    return json.loads(stream.read(struct.unpack("@I", size)[0])) if len(size) == 4 else None


def write(stream, message: dict) -> None:
    data = json.dumps(message).encode()
    stream.write(struct.pack("@I", len(data)) + data)
    stream.flush()


@contextlib.contextmanager
def alone():
    """One at a time: each open Firefox profile runs this program, and all of them write to the same files."""
    file = paths.private("browsed", "one-at-a-time.lock")
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("a+b") as fh:
        if sys.platform == "win32":
            import msvcrt
            fh.seek(0)
            while True:   # gives up by itself after ten seconds, but the other one may be pushing
                with contextlib.suppress(OSError):
                    msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
                    break
            try:
                yield
            finally:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fh, fcntl.LOCK_EX)
            yield


def state() -> list[tuple]:
    """Tells whether any file to share changed since the last look."""
    here = paths.prices()
    files = [*here.glob(f"20*/{FILE}"), here.parent / "sales" / SALES, *(p for kind in MONTHLY for p in (here.parent / kind).glob("20*.tsv"))]
    return sorted((str(p), (s := p.stat()).st_size, s.st_mtime_ns) for p in files if p.exists())


def sharing(clone: Path | None, stop: threading.Event) -> None:
    shared = None
    while True:
        try:
            with alone():
                map_times.read_new()
        except Exception as e:  # noqa: BLE001  the listings go on, whatever the game's log holds
            print(f"{clock(datetime.now(timezone.utc))} maps not read: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
        try:
            with alone():
                why = share(clone) if clone and (now := state()) != shared else ""
            shared = now if clone and not why else None
        except Exception as e:  # noqa: BLE001  tried again next time
            why = f"{type(e).__name__}: {e}"
        if why:
            print(f"{clock(datetime.now(timezone.utc))} not shared yet: {why}", file=sys.stderr, flush=True)
        if stop.wait(PUSH_EVERY):
            return


def log_file():
    log = paths.private("logs", "browsed.log")
    log.parent.mkdir(parents=True, exist_ok=True)
    if log.exists() and log.stat().st_size > 1_000_000:
        log.replace(log.with_suffix(".old.log"))
    return log.open("a", encoding="utf-8", buffering=1)


def start_reading(stop: threading.Event) -> threading.Thread:
    """Reads the screen while the game is played (tools/screen_reader.py), in a thread of its own."""
    readers = [reveals.Watcher(), roll_reader.Watcher(), boss_reader.Watcher()]
    t = threading.Thread(target=screen_reader.keep_watching, daemon=True,
                         args=(readers, stop, lambda why: print(f"{clock(datetime.now(timezone.utc))} {why}", file=sys.stderr, flush=True)))
    t.start()
    return t


RUN_KEY, RUN_NAME = r"Software\Microsoft\Windows\CurrentVersion\Run", "PoE2 toolkit screen reader"


def tools_now() -> dict[str, int]:
    """When each file of this toolkit that this program loaded was changed."""
    files = {m.__file__ for m in list(sys.modules.values()) if getattr(m, "__file__", None)}
    return {f: Path(f).stat().st_mtime_ns for f in files if Path(f).parent == Path(__file__).resolve().parent and Path(f).is_file()}


def stop_when_changed(stop: threading.Event) -> None:
    """An update of this copy changed a tool: stop, so that the program can start again with it. Waits a minute without further changes, as an update takes a moment."""
    first = before = tools_now()
    while not stop.wait(60):
        now = tools_now()
        if now.keys() >= first.keys() and any(now[f] != at for f, at in first.items()) and all(now[f] == before.get(f, now[f]) for f in now):
            stop.set()
        before = now


def cmd_background(a) -> None:
    """Without --here: starts itself again without a window, so that neither it nor git or the text reader ever shows one over the game."""
    if not a.here:
        python = Path(sys.executable).with_name("python.exe") if sys.platform == "win32" else sys.executable
        subprocess.Popen([str(python), str(Path(__file__).resolve()), "background", "--here"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), env={**os.environ, "POE2_VERSION_CHECK": "0"})
        return
    with screen_reader.only_one("background") as mine:
        if mine:
            sys.stderr = sys.stdout = log_file()
            clone, stop = settings().get("listings_share"), threading.Event()
            reading = start_reading(stop)
            threading.Thread(target=stop_when_changed, args=(stop,), daemon=True).start()
            sharing(Path(clone) if clone else None, stop)
            reading.join(60)
    if mine:
        cmd_background(argparse.Namespace(here=False))         # with the changed tools


def cmd_at_sign_in(a) -> None:
    if sys.platform != "win32":
        sys.exit("only Windows can do this")
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as key:
        if a.how == "on":
            windowless = Path(sys.executable).with_name("pythonw.exe")
            winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ, f'"{windowless}" "{Path(__file__).resolve()}" background')
        with contextlib.suppress(FileNotFoundError):
            if a.how == "off":
                winreg.DeleteValue(key, RUN_NAME)
            print(f"starts at sign-in: {winreg.QueryValueEx(key, RUN_NAME)[0]}")
            return
    print("doesn't start at sign-in")


def cmd_host(a) -> None:
    sys.stderr = log_file()
    out, saved, sales = sys.stdout.buffer, None, None
    sys.stdout = sys.stderr  # Firefox reads the real one
    clone = settings().get("listings_share")
    threading.Thread(target=sharing, args=(Path(clone) if clone else None, threading.Event()), daemon=True).start()
    while (message := read(sys.stdin.buffer)) is not None:
        try:
            with alone():
                saved, sales = saved or Saved(), sales or Sales()
                mine = [x for x in message["listings"] if "sale" in x]
                sold = sales.add(mine, accounts.here() if mine else accounts.UNKNOWN)
                said = saved.add([x for x in message["listings"] if "sale" not in x])
            write(out, said | {"sales": sold["sales"], "unreadable": said["unreadable"] + sold["unreadable"], "done": [x["key"] for x in message["listings"]]})
        except (OSError, SystemExit) as e:
            saved = sales = None  # read again from the files next time
            print(f"not saved: {e}", file=sys.stderr)
            write(out, {"error": str(e)})
            time.sleep(1)


def cmd_setup(a) -> None:
    home = paths.private("browsed")
    home.mkdir(parents=True, exist_ok=True)
    windows = sys.platform == "win32"
    start = home / ("host.bat" if windows else "host.sh")
    program = Path(__file__).resolve()
    # No version check: its notice would land in the middle of what Firefox reads
    start.write_text(f'@set POE2_VERSION_CHECK=0\r\n@"{sys.executable}" "{program}" host\r\n' if windows else
                     f'#!/bin/sh\nPOE2_VERSION_CHECK=0 exec "{sys.executable}" "{program}" host\n', encoding="utf-8", newline="")
    start.chmod(0o755)
    about = json.dumps({"name": NAME, "description": "Saves trade listings for the PoE2 toolkit", "path": str(start), "type": "stdio",
                        "allowed_extensions": [ADDON_ID]}, indent=1)
    if windows:
        import winreg
        manifest = home / f"{NAME}.json"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Mozilla\NativeMessagingHosts\{NAME}") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(manifest))
    else:
        manifest = Path.home() / ".mozilla" / "native-messaging-hosts" / f"{NAME}.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(about, encoding="utf-8")
    if a.share:
        clone = home / "shared"
        if not clone.exists():  # of its own, with only the shared listings in it, so it never meets work in another clone
            ok = toolkit.git("clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", "--branch", "main", a.share, str(clone), timeout=300)
            if ok is None or toolkit.git("sparse-checkout", "set", SHARED, root=clone, timeout=120) is None:
                sys.exit(f"{a.share} could not be cloned to {clone}")
        local = paths.ROOT / "local" / "paths.json"
        local.write_text(json.dumps({**settings(), "listings_share": clone.as_posix()}, indent=2) + "\n", encoding="utf-8")
    packed = home / f"listing-saver-{MANIFEST['version']}.zip"  # Firefox keeps the file of a temporary add-on open, so never write over one
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(ADDON.iterdir()):
            z.write(path, path.name)
    print(f"Firefox can start this program now.\nadd-on, ready for Mozilla to sign: {packed}\nnext steps: governance/trade-access.md")


def cmd_show(a) -> None:
    total, last = 0, ""
    for path in sorted(paths.prices().glob(f"20*/{FILE}")):
        rows = listings.rows_of(path, listings.COLUMNS)
        new = sum(r["state"] == "listed" for r in rows)
        total, last = total + new, max(last, *(r["time"] for r in rows))
        print(f"{path.parent.name}: {new} new listings, {len(rows) - new} later looks")
    print(f"{total} listings, the last look at {last}" if total else "nothing saved from browsing yet")
    if sales := Sales().rows():
        print(f"{len(sales)} of your own sales, {min(x['time'] for x in sales)[:16]} to {max(x['time'] for x in sales)[:16]} UTC")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("setup")
    p.add_argument("--share", help="its address, as for git clone")
    p.set_defaults(run=cmd_setup)
    sub.add_parser("show").set_defaults(run=cmd_show)
    sub.add_parser("collect").set_defaults(run=lambda a: print(collect() or ("nothing new" if clones_near() else "no clone of the shared repository near this checkout, so nothing could be collected")))
    sub.add_parser("host").set_defaults(run=cmd_host)
    p = sub.add_parser("background")
    p.add_argument("--here", action="store_true")
    p.set_defaults(run=cmd_background)
    p = sub.add_parser("at-sign-in")
    p.add_argument("how", choices=("on", "off", "show"))
    p.set_defaults(run=cmd_at_sign_in)
    # Firefox adds the manifest's path and the add-on's id
    a, _ = ap.parse_known_args()
    a.run(a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
