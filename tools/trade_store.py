"""The one ledger of trade site requests, and the only code that decides whether the trade page may be opened.

Everything lives in one SQLite file outside Git. Each decision is a single write transaction (BEGIN IMMEDIATE), so two
sessions can never spend the same request: the second waits, then sees what the first one took. Nothing here sends: a session
opens the site's own trade page, and the browser extension reports each request that page made.

Used by tools/trade_service.py; nothing else should open the file. How it is run: governance/trade-access.md. Stdlib only.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import trade_link
import trade_rows

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = 2  # 2: the site's counts are kept per kind of request
HOUR = 3600
WINDOW = 6 * HOUR
SHARE = 200  # requests in 6 hours for the toolkit, until the owner sets another number with `limit`
PACE = 12  # requests in 5 minutes, until the owner sets another number with `limit --pace`; see `_spacing`
SITE_STOP = 0.6  # wait while the site's own long count, the owner's searches included, is over this share of its limit
MOST_PACE = 36  # the highest pace an owner can set
TOTAL = 360  # requests in 6 hours with the owner's own in this browser, until `limit` says otherwise
VISIT = 600  # seconds a visit to the trade page may take before it counts as lost
PAUSE = 1800  # seconds an allowance the owner trusted with it waits after a visit whose count is missing, then goes on

TABLES = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE allowance (id TEXT PRIMARY KEY, cap INTEGER, locked INTEGER NOT NULL, auto INTEGER NOT NULL, said TEXT NOT NULL, at REAL NOT NULL);
CREATE TABLE job (id TEXT PRIMARY KEY, at REAL NOT NULL, who TEXT NOT NULL, what TEXT NOT NULL,
  allowance TEXT NOT NULL REFERENCES allowance(id), not_before REAL NOT NULL, state TEXT NOT NULL);
CREATE TABLE search (n INTEGER PRIMARY KEY, job TEXT NOT NULL REFERENCES job(id), name TEXT NOT NULL, kind TEXT NOT NULL,
  spec TEXT NOT NULL, state TEXT NOT NULL, reserve INTEGER NOT NULL, tries INTEGER NOT NULL DEFAULT 0, first INTEGER,
  total INTEGER, query_id TEXT, done_at REAL, note TEXT NOT NULL DEFAULT '', reply TEXT);
CREATE TABLE page (n INTEGER PRIMARY KEY, search INTEGER NOT NULL REFERENCES search(n), ids TEXT NOT NULL,
  state TEXT NOT NULL, tries INTEGER NOT NULL DEFAULT 0, listings TEXT);
CREATE TABLE stop (n INTEGER PRIMARY KEY, at REAL NOT NULL, why TEXT NOT NULL, needs TEXT NOT NULL, until REAL,
  cleared REAL, cleared_by TEXT);
""" + (SITE := """CREATE TABLE site (policy TEXT NOT NULL, period INTEGER NOT NULL, used INTEGER NOT NULL, most INTEGER NOT NULL, at REAL NOT NULL,
  PRIMARY KEY (policy, period));
""")
REQUEST = """CREATE TABLE request (n INTEGER PRIMARY KEY, at REAL NOT NULL, source TEXT NOT NULL, kind TEXT NOT NULL, job TEXT REFERENCES job(id),
  search INTEGER REFERENCES search(n), page INTEGER REFERENCES page(n), answered REAL, status INTEGER, outcome TEXT NOT NULL)"""
REQUEST_AT = "CREATE INDEX request_at ON request(at)"


class Refused(Exception):
    """The ledger said no. The text says why, and when it could work."""


def configured() -> Path:
    """The database of this installation: POE2_TRADE_DB, or "trade_db" in local/paths.json. Never guessed."""
    path = os.environ.get("POE2_TRADE_DB")
    local = ROOT / "local" / "paths.json"
    if not path and local.exists():
        path = json.loads(local.read_text(encoding="utf-8")).get("trade_db")
    if not path:
        raise Refused("no trade database is set up here, so no search can be made: python tools/trade_service.py init --db <file>")
    return Path(path)


def clock(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%MZ")


def minute(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def visit_cost(take: int = 0, newest: bool = False) -> int:
    """Requests one visit to the trade page makes: its 4 lists, the search and one for every 10 listings. A link always opens
    cheapest first, so newest first is a second search and reading. The owner's sales (take 0) are one. Measured 2026-12-23."""
    return 5 + take // 10 + (2 if newest else 0)


def judge(status: int, h: dict) -> tuple[str, float | None]:
    """(outcome, seconds the site asks us to wait) of one reply the extension saw. Anything that isn't plainly fine is never called ok."""
    locked = max((x[2] for x in counts(h)), default=0)
    if status == 429 or locked:
        after = h.get("retry-after", "")
        return ("rate limit" if status == 429 else "locked"), max(locked, int(after) if after.isdigit() else 0) or None
    if status in (200, 304):  # 304: the browser already had it
        return "ok", None
    return "server error" if status >= 500 else "bad request" if status in (400, 404) else "refused", None


def counts(headers: dict) -> list[tuple[int, int, int, int, str]]:
    """(used, period, seconds locked, most, rule) for every limit in the headers: "600:21600:3600" with state "599:21600:0"."""
    out = []
    for rule in (headers.get("x-rate-limit-rules") or "ip").lower().split(","):
        most = {}
        for x in (headers.get(f"x-rate-limit-{rule.strip()}") or "").split(","):
            if re.fullmatch(r"\d+:\d+:\d+", x.strip()):
                n, period, _ = map(int, x.split(":"))
                most[period] = n
        for x in (headers.get(f"x-rate-limit-{rule.strip()}-state") or "").split(","):
            if re.fullmatch(r"\d+:\d+:\d+", x.strip()):
                used, period, locked = map(int, x.split(":"))
                out.append((used, period, locked, most.get(period, 0), rule.strip()))
    return out


class Store:
    def __init__(self, path: Path, now=time.time):
        self.path, self.now = Path(path), now

    # --- the file -------------------------------------------------------------------------------------------------

    def create(self) -> None:
        """A new, empty ledger with visits off. Never replaces a file."""
        if self.path.exists():
            raise Refused(f"{self.path} already exists; it is this installation's ledger")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("BEGIN;" + TABLES + f"{REQUEST};{REQUEST_AT};INSERT INTO meta VALUES ('schema', '{SCHEMA}'); COMMIT;")
        db.close()

    @contextmanager
    def _write(self):
        if not self.path.exists():
            raise Refused(f"the trade database {self.path} is missing, so no search can be made. Restore a backup; don't start a new one")
        try:
            db = sqlite3.connect(f"{self.path.resolve().as_uri()}?mode=rw", uri=True, timeout=20, isolation_level=None)
        except sqlite3.Error as e:
            raise Refused(f"the trade database can't be opened: {e}") from e
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("SELECT value FROM meta WHERE key='schema'").fetchone()[0]
            if version == "1":  # these counts are read anew from every reply, so nothing is lost
                db.execute("DROP TABLE site")
                db.execute(SITE)
                db.execute("UPDATE meta SET value=? WHERE key='schema'", (str(SCHEMA),))
            elif version != str(SCHEMA):
                raise Refused("the trade database belongs to another version of the toolkit; update the toolkit")
            if "REFERENCES" not in db.execute("SELECT sql FROM sqlite_master WHERE name='request'").fetchone()[0]:
                self._key_requests(db)
            yield db
            db.execute("COMMIT")
        except sqlite3.Error as e:
            raise Refused(f"the trade database failed: {e}") from e
        finally:
            if db.in_transaction:
                db.execute("ROLLBACK")
            db.close()

    @staticmethod
    def _key_requests(db: sqlite3.Connection) -> None:
        """A ledger from before 2026-12-29 kept a request's job, search and page as plain numbers. Every request stays, as each one counts against the limit; copies with older code read the table as before."""
        db.execute("ALTER TABLE request RENAME TO request_before")
        db.execute("DROP INDEX IF EXISTS request_at")
        db.execute(REQUEST)
        db.execute("""INSERT INTO request SELECT n, at, source, kind, (SELECT id FROM job WHERE id = r.job), (SELECT n FROM search WHERE n = r.search), (SELECT n FROM page WHERE n = r.page),
                      answered, status, outcome FROM request_before r""")
        db.execute("DROP TABLE request_before")
        db.execute(REQUEST_AT)

    def backup(self, folder: Path, keep: int = 14) -> Path:
        """A dated copy, safe while in use; the newest `keep` stay."""
        folder.mkdir(parents=True, exist_ok=True)
        out = folder / f"trade-{datetime.fromtimestamp(self.now(), timezone.utc):%Y%m%d-%H%M%S}.sqlite"
        with self._write():
            pass  # refuses if the ledger is missing or from another version
        src, dst = sqlite3.connect(self.path), sqlite3.connect(out)
        src.backup(dst)
        src.close()
        dst.close()
        for old in sorted(folder.glob("trade-*.sqlite"))[:-keep]:
            old.unlink()
        return out

    def restored(self) -> None:
        """After a backup is put back: what was sent since is unknown, so nothing is sent for a whole window."""
        with self._write() as db:
            self._stop(db, "restored from a backup, so the last 6 hours are unknown", "time", self.now() + WINDOW)

    # --- what the owner decides -----------------------------------------------------------------------------------

    def disable(self) -> None:
        with self._write() as db:
            db.execute("DELETE FROM meta WHERE key='visits_until'")

    def visits(self, said: str, until: float) -> None:
        """Allows visits to the site's own trade page until a moment."""
        with self._write() as db:
            self._need(said, "the owner's words accepting the terms-of-use risk")
            if until <= self.now():
                raise Refused("that end is in the past")
            db.execute("INSERT OR REPLACE INTO meta VALUES ('visits_until', ?), ('visits_said', ?)", (str(until), f"{clock(self.now())}: {said}"))

    def _visits_until(self, db) -> float:
        x = db.execute("SELECT value FROM meta WHERE key='visits_until'").fetchone()
        return float(x[0]) if x and float(x[0]) > self.now() else 0.0

    def limit(self, share: int, total: int, said: str, until: float | None = None, pace: int | None = None) -> None:
        """The owner's own numbers for 6 hours: the toolkit's share, and the total with what they do themselves. `pace` is the most
        requests in 5 minutes; without it the pace in force is kept. With `until` they hold for that long only, over the lasting
        ones. The site's own counts and every stop stay as they are."""
        with self._write() as db:
            self._need(said, "the owner's words")
            if not 0 < share <= total:
                raise Refused("the total can't be under the toolkit's share, and both are more than 0")
            if until is not None and until <= self.now():
                raise Refused("that end is in the past")
            if pace is not None and not 0 < pace <= MOST_PACE:
                raise Refused(f"the pace is 1 to {MOST_PACE} requests in 5 minutes: 60% of the 60 searches the site allows")
            value = json.dumps({"share": share, "total": total, "pace": pace or self._limits(db)[2], "until": until, "said": f"{clock(self.now())}: {said}"})
            db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("limit" if until is None else "limit_for_now", value))

    def _limits(self, db) -> tuple[int, int, int]:
        """(the toolkit's share of 6 hours, the total of 6 hours, the most in 5 minutes) at this moment."""
        for name in ("limit_for_now", "limit"):
            row = db.execute("SELECT value FROM meta WHERE key=?", (name,)).fetchone()
            x = json.loads(row[0]) if row else None
            if x and (x["until"] is None or x["until"] > self.now()):
                return x["share"], x["total"], x.get("pace", PACE)
        return SHARE, TOTAL, PACE

    @staticmethod
    def _spacing(pace: int) -> list[tuple[int, int]]:
        """(seconds, our most requests), before another visit starts."""
        return [(10, 3), (60, max(8, pace * 2 // 5)), (300, pace)]

    def allow(self, name: str, cap: int | None, said: str, locked: bool = False) -> None:
        """A new permission to search. An existing one can't be raised: that would be a new decision by the owner."""
        with self._write() as db:
            self._need(said, "the owner's words")
            if db.execute("SELECT 1 FROM allowance WHERE id=?", (name,)).fetchone():
                raise Refused(f"allowance {name!r} exists, and its size can't be changed")
            db.execute("INSERT INTO allowance VALUES (?,?,?,?,?,?)", (name, cap, int(locked), 0, said, self.now()))

    def lock(self, name: str, locked: bool, said: str) -> None:
        with self._write() as db:
            self._need(said, "the owner's words")
            if not db.execute("UPDATE allowance SET locked=?, said=said||' / '||? WHERE id=?", (int(locked), said, name)).rowcount:
                raise Refused(f"no allowance {name!r}")

    def self_restart(self, name: str, on: bool, said: str) -> None:
        """Lets the visits of one allowance go on by themselves after a missing count. Every other stop still waits."""
        with self._write() as db:
            self._need(said, "the owner's words")
            if not db.execute("UPDATE allowance SET auto=?, said=said||' / '||? WHERE id=?", (int(on), said, name)).rowcount:
                raise Refused(f"no allowance {name!r}")

    def stop(self, why: str, until: float | None = None) -> None:
        with self._write() as db:
            self._stop(db, why, "owner", until)

    def resume(self, said: str) -> int:
        """Clears stops that wait for the owner. Never before a time the site stated."""
        with self._write() as db:
            self._need(said, "the owner's words")
            now, active = self.now(), self._stops(db)
            for s in active:
                if s["until"] and s["until"] > now and s["needs"] != "pause":  # a pause is our own wait, not the site's
                    raise Refused(f"the stop lasts until {clock(s['until'])}: {s['why']}")
            for s in active:
                db.execute("UPDATE stop SET cleared=?, cleared_by=? WHERE n=?", (now, said, s["n"]))
            return len(active)

    @staticmethod
    def _need(text: str, what: str) -> None:
        if not (text or "").strip():
            raise Refused(f"needs {what}")

    # --- counting ------------------------------------------------------------------------------------------------

    def _used(self, db, seconds: float = WINDOW, source: str | None = "toolkit") -> int:
        q, args = "SELECT COUNT(*) FROM request WHERE at > ? AND kind != 'page'", [self.now() - seconds]
        if source:
            q, args = q + " AND source=?", [*args, source]
        return db.execute(q, args).fetchone()[0]

    @staticmethod
    def _reserved(db) -> int:
        return db.execute("SELECT COALESCE(SUM(MAX(reserve,0)),0) FROM search").fetchone()[0]

    def _spent(self, db, allowance: str) -> int:
        """Everything ever sent or still booked under an allowance."""
        sent = db.execute("SELECT COUNT(*) FROM request r JOIN job j ON j.id=r.job WHERE j.allowance=?", (allowance,)).fetchone()[0]
        return sent + db.execute("SELECT COALESCE(SUM(s.reserve),0) FROM search s JOIN job j ON j.id=s.job WHERE j.allowance=?",
                                 (allowance,)).fetchone()[0]

    def _stops(self, db) -> list:
        return db.execute("SELECT * FROM stop WHERE cleared IS NULL AND NOT (needs='time' AND until<=?) ORDER BY n", (self.now(),)).fetchall()

    def _stop(self, db, why: str, needs: str, until: float | None = None) -> None:
        db.execute("INSERT INTO stop (at, why, needs, until) VALUES (?,?,?,?)", (self.now(), why, needs, until))
        if needs != "pause":
            db.execute("DELETE FROM meta WHERE key='visits_until'")  # visits never go on by themselves after any other stop

    def _fits_at(self, db, n: int) -> str:
        """When n more requests would fit, if nothing else is booked."""
        over = self._used(db) + self._reserved(db) + n - self._limits(db)[0]
        rows = db.execute("SELECT at FROM request WHERE source='toolkit' AND at>? ORDER BY at", (self.now() - WINDOW,)).fetchall()
        return f"room at about {clock(rows[over - 1]['at'] + WINDOW)}" if 0 < over <= len(rows) else "too large while others are booked"

    def _room(self, db, who: str, what: str, allowance: str, n: int) -> None:
        """Refuses n more requests unless they are explained, allowed, not stopped and inside every budget."""
        self._need(who, "the name of the thread or run asking")
        self._need(what, "what the searches are for")
        a = db.execute("SELECT * FROM allowance WHERE id=?", (allowance,)).fetchone()
        if not a:
            raise Refused(f"no allowance {allowance!r}: the owner hasn't approved it")
        if a["locked"]:
            raise Refused(f"allowance {allowance!r} is locked until the owner releases it")
        stops = [s for s in self._stops(db) if not (a["auto"] and s["needs"] == "pause" and s["until"] <= self.now())]
        if stops:
            raise Refused("stopped: " + "; ".join(self._say(s) for s in stops))
        if a["cap"] is not None and self._spent(db, allowance) + n > a["cap"]:
            raise Refused(f"{n} requests, but allowance {allowance!r} has {a['cap'] - self._spent(db, allowance)} of {a['cap']} left")
        share = self._limits(db)[0]
        if self._used(db) + self._reserved(db) + n > share:
            raise Refused(f"{n} requests, but {max(0, share - self._used(db) - self._reserved(db))} of {share} are free; {self._fits_at(db, n)}")

    # --- visits to the site's own trade page ----------------------------------------------------------------------

    def visit(self, who: str, what: str, allowance: str, search: dict, league: str, most: int | None = None) -> dict:
        """Books one visit to the trade page, made in the owner's browser by a session. The page sends its own requests, so
        `most` is a ceiling; the browser extension reports each one and they are counted here. One visit at a time.
        search: {"id", "take", "query"} from `listings.py plan`, or {"history": true} for the owner's own sales."""
        with self._write() as db:
            if not self._visits_until(db):
                raise Refused("visits to the trade page are off. The owner turns them on: governance/trade-access.md")
            late = db.execute("SELECT id FROM job WHERE state='visit' AND at<=?", (self.now() - VISIT,)).fetchone()
        if late:
            self.visited(late["id"], None)
            raise Refused(f"visit {late['id']} was never finished and is now closed: see status before booking again")
        with self._write() as db:
            open_ = db.execute("SELECT id FROM job WHERE state='visit'").fetchone()
            if open_:  # asked in the transaction that books, so two sessions can't both find none
                raise Refused(f"visit {open_['id']} is still open")
            spec = self._spec(search, league)
            least = visit_cost(spec.get("take", 0), (spec.get("query", {}).get("sort") or {}).get("indexed") == "desc")
            most = least + 3 if most is None else most
            if not isinstance(most, int) or most < least:
                raise Refused(f"most must be at least {least}")
            self._room(db, who, what, allowance, most)
            wait = self._pace(db)
            if wait:
                raise Refused(f"too soon: wait {wait:.0f} seconds")
            job = uuid.uuid4().hex[:8]
            db.execute("INSERT INTO job VALUES (?,?,?,?,?,0,'visit')", (job, self.now(), who, what, allowance))
            db.execute("INSERT INTO search (job, name, kind, spec, state, reserve, note) VALUES (?,?,?,?,'active',?,'visit')",
                       (job, spec["name"], spec["kind"], json.dumps(spec), most))
            url = (trade_link.SITE + quote(league) + "?q=" + quote(json.dumps(spec["query"], separators=(",", ":"))) if spec["kind"] == "search"
                   else trade_link.SITE.split("/search/")[0] + "/history")
            return {"visit": job, "url": url, "most": most, "take": spec.get("take", 0)}

    def visited(self, visit: str, found: dict | None) -> dict:
        """Ends a visit with what the page showed: {"total", "listings"} or the sales {"result"}; None if it failed.
        Visits stop for good when the count can't be trusted. Only where the page showed its listings, nothing was refused and
        the count is merely missing may an allowance with self_restart pause instead; the visit then counts as all it booked."""
        with self._write() as db:
            s = db.execute("""SELECT s.*, j.at began, a.auto FROM search s JOIN job j ON j.id=s.job JOIN allowance a ON a.id=j.allowance
                              WHERE j.id=? AND j.state='visit'""", (visit,)).fetchone()
            if not s:
                raise Refused(f"no open visit {visit!r}")
            now, most = self.now(), s["reserve"] + db.execute("SELECT COUNT(*) FROM request WHERE job=? AND kind!='page'", (visit,)).fetchone()[0]
            sent = most - s["reserve"]
            long = [x for x in db.execute("SELECT * FROM site WHERE period>=? AND most>0 AND at>=?", (HOUR, s["began"]))]
            shut = db.execute("SELECT 1 FROM request WHERE job=? AND kind='page' AND outcome!='ok'", (visit,)).fetchone()
            unsaid = len({x["policy"] for x in long}) < (2 if (found or {}).get("listings") else 1)
            over = any(x["used"] >= x["most"] * SITE_STOP for x in long)
            why = ("" if shut and not sent else  # the page never opened, so there is nothing to count
                   "a visit to the trade page was never finished" if found is None else
                   "the extension reported no request of a visit, so the count can't be trusted" if not sent else
                   "a visit sent more than was booked for it" if s["reserve"] < 0 else
                   "the site didn't say how much of its long limits is used" if unsaid else
                   "the site's own count is over our share of its limit" if over else "")
            missing = (not sent or unsaid) and s["reserve"] >= 0 and not over and not shut and bool((found or {}).get("listings"))
            if why and missing and s["auto"]:
                db.executemany("INSERT INTO request (at, source, kind, job, search, outcome, answered) VALUES (?,'toolkit','assumed',?,?,'not reported',?)",
                               [(now, visit, s["n"], now)] * s["reserve"])
                sent = most
                self._stop(db, why, "pause", now + PAUSE)
            elif why:
                self._stop(db, why, "owner")
            for ids in [found["listings"][i:i + 10] for i in range(0, len(found["listings"]), 10)] if found and "listings" in found else []:
                base = json.loads(s["spec"])["query"].get("query", {}).get("type")
                kept = [trade_rows.from_page(trade_rows.without_seller(x), base if isinstance(base, str) else "") for x in ids]
                db.execute("INSERT INTO page (search, ids, state, listings) VALUES (?,?,'done',?)", (s["n"], json.dumps([x["id"] for x in kept]), json.dumps(kept)))
            db.execute("UPDATE search SET state=?, reserve=0, total=?, reply=?, done_at=? WHERE n=?",
                       ("failed" if found is None else "done", (found or {}).get("total"), json.dumps(trade_rows.sales(found)) if found and "result" in found else None, now, s["n"]))
            db.execute("UPDATE job SET state='done' WHERE id=?", (visit,))
            return {"visit": visit, "sent": sent, "used": self._used(db), "free": max(0, self._limits(db)[0] - self._used(db) - self._reserved(db)), "stopped": why}

    @staticmethod
    def _spec(s: dict, league: str) -> dict:
        if s.get("history"):
            return {"kind": "history", "name": "history", "league": league}
        take = s.get("take")
        if not isinstance(take, int) or take % 10 or not 10 <= take <= 100:
            raise Refused("take must be 10, 20 ... 100")
        if not re.fullmatch(r"[\w.-]+", s.get("id") or "") or not isinstance(s.get("query"), dict):
            raise Refused("a search needs an id and a query")
        return {"kind": "search", "name": s["id"], "take": take, "query": s["query"], "league": league}

    def _pace(self, db) -> float:
        """Seconds until one more request keeps every limit; 0 if it does now."""
        now, wait, (share, total, pace) = self.now(), 0.0, self._limits(db)
        for seconds, most, source in [*((s, m, "toolkit") for s, m in self._spacing(pace)), (WINDOW, share, "toolkit"), (WINDOW, total, None)]:
            q = "SELECT at FROM request WHERE at>? AND kind!='page'" + (" AND source='toolkit'" if source else "") + " ORDER BY at DESC LIMIT 1 OFFSET ?"
            full = db.execute(q, (now - seconds, most - 1)).fetchone()
            if full:
                wait = max(wait, full["at"] + seconds - now)
        for x in db.execute("SELECT * FROM site"):  # the site's own counts, which include everything on the connection
            long = x["period"] >= HOUR
            if x["most"] and x["used"] >= x["most"] * (SITE_STOP if long else 0.8):
                wait = max(wait, x["at"] + min(x["period"], HOUR) - now)
        return max(wait, 0.0)

    # --- replies ------------------------------------------------------------------------------------------------

    def observe(self, kind: str, status: int, headers: dict, at: float | None = None) -> str:
        """A trade request the extension saw: one of the open visit, the owner's own, or one that went around the ledger.
        Only its time, kind and result are kept, never what was searched."""
        with self._write() as db:
            h = {k.lower(): v for k, v in headers.items()}
            outcome, wait = judge(status, h)
            self._site(db, h, kind)
            now = min(at or self.now(), self.now())
            v = db.execute("""SELECT s.* FROM search s JOIN job j ON j.id=s.job WHERE s.note='visit' AND j.at<=?
                              AND (s.done_at IS NULL OR s.done_at>=?)""", (now, now)).fetchone()
            page = kind == "page"
            db.execute("INSERT INTO request (at, source, kind, job, search, status, outcome, answered) VALUES (?,?,?,?,?,?,?,?)",
                       (now, "toolkit" if v else "outside", "page" if page else "api", v and v["job"], v and v["n"], status, outcome, now))
            if v and not page and v["done_at"] is None:
                db.execute("UPDATE search SET reserve=reserve-1 WHERE n=?", (v["n"],))
            if outcome in ("rate limit", "locked"):
                self._stop(db, f"{outcome}, " + ("on a visit to the trade page" if v else "seen on a request made outside the toolkit"),
                           "time" if wait else "owner", self.now() + wait if wait else None)
            elif v and outcome != "ok" and not page:  # a page that doesn't open is left to the session making the visit
                self._stop(db, f"{outcome} ({status}) on a visit to the trade page", "owner")
            return outcome

    def _site(self, db, h: dict, kind: str) -> None:
        """Keeps the site's own counts. It has separate ones for searching and for reading listings, each named by a policy
        in the reply, and one can be nearly full while the other is empty."""
        for used, period, _, most, rule in counts(h):
            db.execute("INSERT OR REPLACE INTO site VALUES (?,?,?,?,?)", (f"{h.get('x-rate-limit-policy') or kind}/{rule}", period, used, most, self.now()))

    # --- reading ------------------------------------------------------------------------------------------------

    @staticmethod
    def _listings(db, search: int) -> list[dict]:
        return [x for p in db.execute("SELECT listings FROM page WHERE search=? AND state='done' ORDER BY n", (search,)) for x in json.loads(p[0])]

    def _say(self, s) -> str:
        if s["needs"] == "pause":
            return f"{s['why']} (allowances with self-restart go on from {clock(s['until'])}, the others when the owner says so)"
        needs = {"time": f"until {clock(s['until'])}" if s["until"] else "", "owner": "until the owner says to go on"}.get(s["needs"], "until the owner says to go on")
        if s["needs"] != "time" and s["until"] and s["until"] > self.now():
            needs += f", and not before {clock(s['until'])}"
        return f"{s['why']} ({needs})"

    def results(self, job: str) -> dict:
        """The state of every search of a job, and the text to save with `listings.py add`."""
        with self._write() as db:
            j = db.execute("SELECT * FROM job WHERE id=?", (job,)).fetchone()
            if not j:
                raise Refused(f"no job {job!r}")
            out = []
            for s in db.execute("SELECT * FROM search WHERE job=? ORDER BY n", (job,)).fetchall():
                x = {"id": s["name"], "kind": s["kind"], "state": s["state"], "note": s["note"]}
                if s["reply"]:
                    x["reply"] = json.loads(s["reply"])
                if s["kind"] == "search" and (self._listings(db, s["n"]) or s["state"] == "done" and s["total"] == 0):   # none listed is an answer too
                    x["dump"] = trade_rows.dump(s["name"], json.loads(s["spec"])["query"], s["total"], (minute(s["done_at"]), self._listings(db, s["n"])), [])
                out.append(x)
            return {"job": job, "state": j["state"], "stopped": [self._say(s) for s in self._stops(db)], "searches": out}

    def status(self) -> dict:
        """The whole budget, for people and for tools."""
        with self._write() as db:
            now, stops = self.now(), self._stops(db)
            used, reserved, (share, total, pace) = self._used(db), self._reserved(db), self._limits(db)
            locked = [s["until"] for s in stops if s["until"] and s["until"] > now]
            free = 0 if locked else max(0, share - used - reserved)
            rows = lambda q, *a: [dict(x) for x in db.execute(q, a)]
            return {
                "time": clock(now), "visits_until": clock(self._visits_until(db)) if self._visits_until(db) else "",
                "limit": share, "total_limit": total, "pace": pace, "used": used, "booked": reserved, "free": free, "free_from": clock(max(locked)) if locked else "",
                "can_send": not stops, "stops": [{"at": clock(s["at"]), "why": self._say(s)} for s in stops],
                "outside": self._used(db, source="outside"),
                "site": [{"policy": x["policy"], "period": x["period"], "used": x["used"], "most": x["most"], "at": clock(x["at"])} for x in db.execute("SELECT * FROM site ORDER BY policy, period")],
                "allowances": [{**a, "spent": self._spent(db, a["id"])} for a in rows("SELECT id, cap, locked FROM allowance ORDER BY at")],
                "jobs": rows("""SELECT j.id, j.who, j.what, j.state, (SELECT COUNT(*) FROM request r WHERE r.job=j.id) sent,
                                (SELECT SUM(reserve) FROM search s WHERE s.job=j.id) booked FROM job j ORDER BY j.at DESC LIMIT 20"""),
                "requests": [{**x, "at": clock(x["at"])} for x in rows("""SELECT r.at, r.source, r.kind, r.status, r.outcome, j.who FROM request r
                                LEFT JOIN job j ON j.id=r.job WHERE r.at>? ORDER BY r.n DESC LIMIT 300""", now - WINDOW)],
            }

    def carry_over(self, rows: list[tuple[float, int, str]]) -> None:
        """Requests made before this ledger existed: (time, how many, what)."""
        with self._write() as db:
            for at, n, what in rows:
                db.executemany("INSERT INTO request (at, source, kind, outcome, answered) VALUES (?,'toolkit','earlier',?,?)", [(at, what, at)] * n)
