#!/usr/bin/env python3
"""Which of the owner's game accounts a sale, a listing or a piece of gear belongs to: "main", "crafting-alt" or "unknown".

  python tools/accounts.py                       the Firefox profiles on this computer, the account each one stands for, and what is saved for each account
  python tools/accounts.py use <profile> <main|crafting-alt>        what is saved from that profile from now on belongs to this account
  python tools/accounts.py second [--since <time>]        the owner has a second account from then on (once per private folder)
  python tools/accounts.py say <main|crafting-alt> --from <time> --to <time> --why "..."        whose the sales saved as unknown in between are

The owner uses a Firefox profile of its own for each account. A profile called "crafting-alt" (or anything with "craft" in it) counts by itself; any
other one has to be named once with `use`. Firefox doesn't tell the add-on or this program which profile it runs, so it is read from the lock file that
a running Firefox makes in its profile folder. Where that fails, or what is on the sales page doesn't fit the account, the answer is "unknown", never a guess.
Only these labels are kept: no account name, no character name. With one account everything is main's, also what was saved before a second one.
A build or craft for the alt: `python tools/task.py start ... --account crafting-alt`. Then only its own gear counts as owned. Stdlib only.
"""
from __future__ import annotations

import argparse
import configparser
import contextlib
import json
import os
import sqlite3
import sys
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path

import paths
import prices
import records

MAIN, ALT, UNKNOWN = "main", "crafting-alt", "unknown"
NAMES = {MAIN: "Main", ALT: "Crafting alt"}


def when(text: str) -> datetime:
    """A time as any of the saved files writes it."""
    try:
        at = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        raise SystemExit(f"not a time: {text!r} (like 2026-12-29T14:40Z)") from None
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def of(row: dict) -> str:
    """The account of a saved row. Without a label it is from before there were two."""
    return row.get("account") or MAIN


def second() -> str:
    """When the second account began; empty for an owner who has one account."""
    old = paths.private("accounts.json")   # before settings were rows; a computer's own private folder may still have it
    if not (said := records.setting("second_account_since")) and old.exists():
        with contextlib.suppress(OSError, ValueError):
            records.set_setting("second_account_since", said := json.loads(old.read_text(encoding="utf-8"))["second_since"])
    return said or ""


def new(at: str = "") -> str:
    """The account of something nobody named an account for, first seen at this time (now without one)."""
    since = second()
    return UNKNOWN if since and (not at or when(at) >= when(since)) else MAIN


# ---------------------------------------------------------------- the Firefox profile this program was started from
def homes() -> list[Path]:
    """Where Firefox keeps its list of profiles."""
    if sys.platform == "win32":
        found = [Path(os.environ["APPDATA"]) / "Mozilla/Firefox", *(Path(os.environ["LOCALAPPDATA"]) / "Packages").glob("Mozilla.*/LocalCache/Roaming/Mozilla/Firefox")]
    else:
        found = [Path.home() / ".mozilla/firefox", Path.home() / ".config/mozilla/firefox", Path.home() / "snap/firefox/common/.mozilla/firefox"]
    return [p for p in found if p.is_dir()]


def profiles() -> dict[Path, str]:
    """{folder: name} of every Firefox profile here, the name as the owner sees it."""
    out: dict[Path, str] = {}
    for home in homes():
        out |= {p: p.name.partition(".")[2] or p.name for at in (home / "Profiles", home) if at.is_dir() for p in at.iterdir() if (p / "times.json").exists() or (p / "prefs.js").exists()}
        ini = configparser.ConfigParser(interpolation=None)
        with contextlib.suppress(OSError, configparser.Error, UnicodeDecodeError):
            ini.read(home / "profiles.ini", encoding="utf-8-sig")
        for part in ini.sections():
            if part.startswith("Profile") and ini.has_option(part, "Path"):
                out[home / ini.get(part, "Path") if ini.get(part, "IsRelative", fallback="1") == "1" else Path(ini.get(part, "Path"))] = ini.get(part, "Name", fallback="")
        for db in (home / "Profile Groups").glob("*.sqlite"):     # the profiles made in Firefox's own menu
            with contextlib.suppress(sqlite3.Error, OSError), contextlib.closing(sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True)) as con:
                out |= {home / path: name for path, name in con.execute("select path, name from Profiles")}
    return {p: name for p, name in out.items() if p.is_dir()}


def windows() -> tuple[dict[int, int], dict[int, float]]:
    """({process: the one that started it}, {Firefox process: when it started}) on Windows. Nothing else is asked of any process."""
    import ctypes
    from ctypes import wintypes as w

    class Entry(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD), ("heap", ctypes.c_size_t), ("module", w.DWORD), ("threads", w.DWORD),
                    ("parent", w.DWORD), ("base", w.LONG), ("flags", w.DWORD), ("exe", w.WCHAR * 260)]
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = k.OpenProcess.restype = w.HANDLE
    k.CreateToolhelp32Snapshot.argtypes = [w.DWORD, w.DWORD]
    k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [w.HANDLE, ctypes.POINTER(Entry)]
    k.GetProcessTimes.argtypes = [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4
    k.CloseHandle.argtypes = [w.HANDLE]
    shot, e, parent, started = k.CreateToolhelp32Snapshot(2, 0), Entry(), {}, {}
    e.size = ctypes.sizeof(Entry)
    more = k.Process32FirstW(shot, ctypes.byref(e))
    while more:
        parent[e.pid] = e.parent
        if e.exe.lower() == "firefox.exe" and (h := k.OpenProcess(0x1000, False, e.pid)):   # 0x1000: may only ask for its times and name
            t = [w.FILETIME() for _ in range(4)]
            if k.GetProcessTimes(h, *map(ctypes.byref, t)):
                started[e.pid] = ((t[0].dwHighDateTime << 32) + t[0].dwLowDateTime) / 1e7 - 11644473600
            k.CloseHandle(h)
        more = k.Process32NextW(shot, ctypes.byref(e))
    k.CloseHandle(shot)
    return parent, started


def climb(pid: int, parent: dict[int, int], firefox: dict[int, float]) -> list[int]:
    """Who started a process, nearest first, up to the first Firefox: a Firefox can itself be started from another profile's."""
    out: list[int] = []
    while (pid := parent.get(pid, 0)) and pid not in out and len(out) < 12:
        out.append(pid)
        if pid in firefox:
            break
    return out


def above() -> list[int]:
    """The processes that started this one, nearest first."""
    if sys.platform == "win32":
        return climb(os.getpid(), *windows())
    out, pid = [], os.getppid()
    while pid > 1 and len(out) < 12:
        out.append(pid)
        try:
            pid = int(Path(f"/proc/{pid}/stat").read_text().rpartition(")")[2].split()[1])
        except OSError:
            break
    return out


def owner(locked: float, firefox: dict[int, float]) -> int | None:
    """Which Firefox made a lock file: each makes its own right after it starts, so it is the last one started before, if that was just before."""
    before = {pid: at for pid, at in firefox.items() if at <= locked + 0.05}
    pid = max(before, key=before.__getitem__, default=None)
    return pid if pid is not None and locked - before[pid] <= 10 else None


def holders(places: Iterable[Path]) -> dict[Path, int]:
    """{profile: the Firefox that runs it}. Windows names no holder of Firefox's lock file (seen with Firefox 162), so there it goes by the times."""
    out: dict[Path, int] = {}
    firefox = windows()[1] if sys.platform == "win32" else {}
    for p in places:
        with contextlib.suppress(OSError, ValueError):
            pid = owner((p / "parent.lock").stat().st_mtime, firefox) if sys.platform == "win32" else int(os.readlink(p / "lock").rpartition("+")[2])
            if pid:
                out[p] = pid
    return out


def settings() -> dict:
    file = paths.ROOT / "local" / "paths.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def label(profile: Path, name: str) -> str:
    said = settings().get("accounts", {}).get(profile.name)
    return said if said in NAMES else ALT if "craft" in name.lower() else unsure()


def unsure() -> str:
    """With one account there is no doubt."""
    return UNKNOWN if settings().get("accounts") or second() else MAIN


def here() -> str:
    """The account of the Firefox profile that started this program."""
    with contextlib.suppress(Exception):   # whatever is wrong with Firefox's files, the sales are still saved
        all_, near = profiles(), above()
        by = holders(all_)
        pid = next((x for x in near if x in by.values()), None)
        found = {label(p, all_[p]) for p, x in by.items() if x == pid}
        if len(found) == 1:
            return found.pop()
    return unsure()


# ---------------------------------------------------------------- whose a sale is
def of_page(rows: list[dict], known: dict[tuple[str, str], str], account: str) -> str:
    """The account of one look at a sales page. The page holds the newest 100 sales of whoever is signed in, so what is on it has to fit
    what is known: a sale of another account means that somebody else is signed in, and so does a short page without any known sale."""
    keys = [(r["item_id"], r["time"]) for r in rows]
    met = {known[k] for k in keys if known.get(k, UNKNOWN) != UNKNOWN}
    if account == UNKNOWN:
        return met.pop() if len(met) == 1 else UNKNOWN
    if met - {account} or (not met and account in known.values() and len(rows) < 100):
        return UNKNOWN
    return account


def said() -> list[dict]:
    """What the owner said about who played when: rows of the table account_says."""
    return records.monthly("account-says")   # the program on the computer asks too, and it leaves the database alone


def settled(rows: list[dict]) -> list[dict]:
    """Saved sales, each once, with "account" on every one. One saved as unknown takes the account of a later look, or what `say` made of it."""
    out: dict[tuple[str, str], dict] = {}
    for r in rows:
        key, account = (r["item_id"], r["time"][:16]), of(r)
        if key not in out or out[key]["account"] == UNKNOWN:
            out[key] = {**r, "account": account}
    if words := said() if any(r["account"] == UNKNOWN for r in out.values()) else []:
        for r in out.values():
            if r["account"] == UNKNOWN:
                r["account"] = next((w["account"] for w in reversed(words) if when(w["from"]) <= when(r["time"]) <= when(w["to"])), UNKNOWN)
    return list(out.values())


def sales(visits: bool = False) -> list[dict]:
    """Every sale the owner's browsing saved, as the sales page gives it, oldest first, with its "account". visits: also those that booked visits read."""
    found = {path.name: rows for path, rows in prices.saved("own-sales").items()}
    return sorted(settled([r for n in (("visits",) if visits else ()) + ("browsed",) for r in found.get(f"history.{n}.jsonl", ())]), key=lambda x: x["time"])


# ---------------------------------------------------------------- the job
def job() -> str:
    """The account the open job is for: `task.py start ... --account`, or POE2_ACCOUNT. Main without either."""
    if (said := os.environ.get("POE2_ACCOUNT")) in NAMES:
        return said
    with contextlib.suppress(OSError, ValueError):
        said = json.loads((paths.ROOT / "local" / "job.json").read_text(encoding="utf-8")).get("account")
    return said if said in NAMES else MAIN


def use(profile: str, account: str) -> str:
    hits = [(p, name) for p, name in profiles().items() if profile.lower() in (p.name.lower(), name.lower())]
    if len(hits) != 1:
        raise SystemExit(f"{len(hits)} Firefox profiles are called {profile!r}. Here are: " + ", ".join(f"{name} ({p.name})" for p, name in profiles().items()))
    file, now = paths.ROOT / "local" / "paths.json", settings()
    file.parent.mkdir(exist_ok=True)
    file.write_text(json.dumps({**now, "accounts": {**now.get("accounts", {}), hits[0][0].name: account}}, indent=2) + "\n", encoding="utf-8")
    return f"What Firefox saves from its profile {hits[0][1]} is {NAMES[account]}'s from now on."


def show() -> str:
    out, mine, all_ = [], above(), profiles()
    held = holders(all_)
    for p, name in all_.items():
        by = held.get(p)
        out.append(f"Firefox profile {name} ({p.name}): {label(p, name)}" + (", open now" if by else "") + (", this program was started from it" if by in mine else ""))
    rows = sales(visits=True)
    count = {a: [r for r in rows if r["account"] == a] for a in (*NAMES, UNKNOWN)}
    out += [f"{NAMES.get(a, 'Unknown')}: {len(rs)} sales" + (f", {rs[0]['time'][:16]} to {rs[-1]['time'][:16]} UTC" if rs else "") for a, rs in count.items()]
    if count[UNKNOWN]:
        out.append("Ask whose the unknown ones are, then: python tools/accounts.py say <main|crafting-alt> --from <time> --to <time> --why \"...\"")
    return "\n".join(out)


def say(account: str, start: str, end: str, why: str) -> str:
    first, last = when(start), when(end)
    hit = [r for r in sales(visits=True) if r["account"] == UNKNOWN and first <= when(r["time"]) <= last]
    if not hit:
        return "No sale saved as unknown lies in between, so nothing was noted."
    records.save("account-says", {"account": account, "from": start, "to": end, "why": why, "at": f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%S.%fZ}"})
    return f"{len(hit)} sales are {NAMES[account]}'s now."


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do")
    p = sub.add_parser("use")
    p.add_argument("profile")
    p.add_argument("account", choices=NAMES)
    p = sub.add_parser("second")
    p.add_argument("--since", default=f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}")
    p = sub.add_parser("say")
    p.add_argument("account", choices=NAMES)
    p.add_argument("--from", dest="start", required=True)
    p.add_argument("--to", dest="end", required=True)
    p.add_argument("--why", required=True)
    a = ap.parse_args()
    if a.do == "second":
        when(a.since)
        records.set_setting("second_account_since", a.since)
    print(use(a.profile, a.account) if a.do == "use" else say(a.account, a.start, a.end, a.why) if a.do == "say" else show())


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
