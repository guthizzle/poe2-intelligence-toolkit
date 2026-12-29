#!/usr/bin/env python3
"""Tests for the trade service: budget, stops, recovery and ways around it. A pretend clock and made-up replies, no network.

  python tools/tests/test_trade.py
"""
from __future__ import annotations

import http.client
import json
import multiprocessing
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import trade_paths  # noqa: E402
import trade_rows  # noqa: E402
import trade_service  # noqa: E402
from trade_store import SHARE, WINDOW, Refused, Store  # noqa: E402

START = 1_800_000_000.0
LEAGUE = "Test League"


def lid(n) -> str:
    return f"{n:0>64}"


def listing(n, price=5, **item) -> dict:
    return {"id": lid(n), "listing": {"indexed": "2026-12-22T10:00:00Z", "account": {"name": "SELLER"}, "whisper": "@SELLER hi",
            "price": {"amount": price, "currency": "divine"}}, "item": {"baseType": "Ancestral Tiara", "ilvl": 80, **item}}


FINE = {"x-rate-limit-rules": "Ip", "x-rate-limit-ip": "30:300:1800,600:21600:3600", "x-rate-limit-ip-state": "1:300:0,9:21600:0"}
FOUND = {"total": 1, "listings": [listing(1)]}


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.time = START
        self.store = Store(self.dir / "trade.sqlite", lambda: self.time)
        self.store.create()
        self.store.visits("yes, I accept the risk", self.time + 10 * 86400)
        self.store.allow("checks", None, "go ahead")
        self.store.allow("batch", 60, "sixty, once")

    def visit(self, most=None, allowance="checks", **search):
        return self.store.visit("thread", "prices", allowance, search or {"id": "a", "take": 10, "query": {"query": {"type": "Ancestral Tiara"}}}, LEAGUE, most)

    def seen(self, *policies, status=200, **more):
        """Requests of the page, as the extension reports them."""
        for policy in policies:
            self.time += 0.2
            self.store.observe("api", status, {**FINE, "x-rate-limit-policy": policy, **{k.replace("_", "-"): v for k, v in more.items()}}, self.time)

    def whole(self, **more) -> dict:
        """A visit from start to end."""
        v = self.visit(**more)
        self.seen("data", "data", "data", "data", "search", "fetch")
        return self.store.visited(v["visit"], FOUND)

    def used(self):
        return self.store.status()["used"]

    def set_used(self, n, ago=60.0):
        self.store.carry_over([(self.time - ago, n, "earlier")])


class NothingListed(Case):
    def finish(self, found):
        v = self.visit()
        self.seen("data", "data", "data", "data", "search", "fetch")
        self.store.visited(v["visit"], found)
        return self.store.results(v["visit"])["searches"][0]

    def test_a_search_that_finds_nothing_has_a_file_that_says_0(self):
        self.assertRegex(self.finish({"total": 0, "listings": []})["dump"], r"^# a: 0 listed, 0 read at \S+Z")

    def test_a_visit_that_failed_has_none(self):
        self.assertNotIn("dump", self.finish(None))


class Older(Case):
    def test_a_ledger_without_keys_gets_them_and_keeps_every_request(self):
        with closing(sqlite3.connect(self.store.path)) as con:
            con.executescript("""DROP TABLE request; CREATE TABLE request (n INTEGER PRIMARY KEY, at REAL NOT NULL, source TEXT NOT NULL, kind TEXT NOT NULL, job TEXT,
                search INTEGER, page INTEGER, answered REAL, status INTEGER, outcome TEXT NOT NULL); CREATE INDEX request_at ON request(at);
                INSERT INTO job VALUES ('j', 1, 'w', 'x', 'checks', 0, 'done');
                INSERT INTO request VALUES (4, 1, 'toolkit', 'page', 'j', NULL, NULL, 2, 200, 'ok'), (5, 2, 'toolkit', 'page', 'nobody', 99, NULL, 3, 200, 'ok');""")
        self.store.allow("more", None, "go ahead")
        with closing(sqlite3.connect(self.store.path)) as con:
            self.assertEqual(con.execute("SELECT n, at, job, search, status, outcome FROM request").fetchall(), [(4, 1, "j", None, 200, "ok"), (5, 2, None, None, 200, "ok")])
            self.assertEqual((con.execute("PRAGMA foreign_key_check").fetchall(), len(con.execute("PRAGMA foreign_key_list(request)").fetchall())), ([], 3))


class Visits(Case):
    """Searches made on the site's own trade page: the page sends its own requests and the extension only reports them."""

    def test_every_request_of_the_page_counts_against_the_booking(self):
        v = self.visit(10)
        self.assertTrue(v["url"].startswith("https://www.pathofexile.com/trade2/search/poe2/Test%20League?q=%7B"))
        self.assertEqual(self.store.status()["booked"], 10)
        self.store.observe("page", 200, {}, self.time)
        self.seen("data", "data", "search", "fetch")
        self.assertEqual((self.used(), self.store.status()["booked"]), (4, 6))
        done = self.store.visited(v["visit"], {"total": 70, "listings": [listing(i) for i in range(10)]})
        self.assertEqual((done["sent"], done["used"], done["free"], done["stopped"]), (4, 4, SHARE - 4, ""))
        self.assertEqual(self.store.status()["allowances"][0]["spent"], 5)  # the page itself too
        kept = json.dumps(self.store.results(v["visit"]))
        self.assertIn("Ancestral Tiara", kept)
        self.assertNotIn("SELLER", kept)

    def test_a_late_report_still_counts_for_the_visit(self):
        v = self.visit()
        self.seen("search", "fetch")
        at = self.time
        self.time += 5
        self.store.visited(v["visit"], {"total": 1, "listings": [listing(1)]})
        self.store.observe("api", 200, {}, at)
        self.assertEqual((self.used(), self.store.status()["outside"], self.store.status()["booked"]), (3, 0, 0))

    def test_a_visit_books_what_the_page_will_ask(self):
        """4 lists, a search and a request for every 10 listings; sorting by newest searches again (measured 2026-12-23)."""
        for take, sort, most in ((10, {"price": "asc"}, 6), (20, {"indexed": "desc"}, 9)):
            search = {"id": "a", "take": take, "query": {"query": {}, "sort": sort}}
            with self.assertRaisesRegex(Refused, f"at least {most}"):
                self.visit(most - 1, **search)
            v = self.visit(**search)
            self.assertEqual((v["most"], v["take"]), (most + 3, take))
            self.seen("search", "fetch")
            self.store.visited(v["visit"], FOUND)

    def test_visits_are_off_until_the_owner_turns_them_on(self):
        other = Store(self.dir / "new" / "trade.sqlite", lambda: self.time)
        other.create()
        other.allow("checks", None, "ok")
        self.assertEqual(other.status()["used"], 0)
        with self.assertRaisesRegex(Refused, "off"):
            other.visit("t", "w", "checks", {"history": True}, LEAGUE)
        with self.assertRaisesRegex(Refused, "past"):
            other.visits("tonight", self.time - 1)
        self.store.disable()
        with self.assertRaisesRegex(Refused, "off"):
            self.visit()

    def test_visits_end_at_the_time_given(self):
        self.time += 10 * 86400
        with self.assertRaisesRegex(Refused, "off"):
            self.visit()

    def test_one_visit_at_a_time_at_our_pace_inside_the_budget(self):
        v = self.visit(10)
        with self.assertRaisesRegex(Refused, "still open"):
            self.visit()
        self.seen("search", *["fetch"] * 9)
        self.store.visited(v["visit"], {"total": 1, "listings": [listing(1)]})
        with self.assertRaisesRegex(Refused, "too soon"):
            self.visit()
        self.time += 301
        self.set_used(SHARE - 18)
        with self.assertRaisesRegex(Refused, "are free"):
            self.visit()

    def test_visits_stop_for_good_when_the_count_cannot_be_trusted(self):
        full = {"x_rate_limit_ip_state": "1:300:0,360:21600:0"}
        found = FOUND
        cases = {"reported no request": ([], {}, found), "more than was booked": (["search"] + ["fetch"] * 10, {}, found),
                 "didn't say": (["search"], {}, found), "over our share": (["search", "fetch"], full, found), "never finished": (["search", "fetch"], {}, None)}
        for why, (policies, more, result) in cases.items():
            with self.subTest(why):
                self.setUp()
                v = self.visit(10)
                self.seen(*policies, **more)
                self.assertIn(why, self.store.visited(v["visit"], result)["stopped"])
                self.time += 7 * 3600
                with self.assertRaisesRegex(Refused, "off"):
                    self.visit()

    def test_a_refusal_or_limit_during_a_visit_stops_everything(self):
        for status, more in ((403, {}), (429, {"retry_after": "60"}), (500, {})):
            with self.subTest(status=status, more=more):
                self.setUp()
                self.visit()
                self.seen("search", status=status, **more)
                self.seen("search")  # the page goes on by itself; that never clears a stop
                self.assertTrue(self.store.status()["stops"])
                self.time += 3600
                with self.assertRaisesRegex(Refused, "off"):
                    self.visit()

    def test_a_page_that_does_not_open_never_stops_visits(self):
        for seen, found in ((("search", "fetch"), {"total": 1, "listings": [listing(1)]}), ((), None)):
            with self.subTest(seen=seen):
                self.setUp()
                v = self.visit()
                self.store.observe("page", 403, {}, self.time)
                self.seen(*seen)
                self.assertEqual(self.store.visited(v["visit"], found)["stopped"], "")
                self.store.observe("page", 403, {}, self.time)
                self.time += 60
                self.visit()

    def test_a_visit_left_open_stops_visits(self):
        self.visit()
        self.time += 601
        with self.assertRaisesRegex(Refused, "never finished"):
            self.visit()
        self.assertEqual(self.store.status()["booked"], 0)

    def test_the_owners_sales_from_the_page(self):
        v = self.visit(history=True)
        self.assertTrue(v["url"].endswith("pathofexile.com/trade2/history"))
        self.seen("history")
        done = self.store.visited(v["visit"], {"result": [{"item_id": "i", "time": "t", "item": {}, "price": {"amount": 1, "currency": "divine"}, "buyer": "BUYER"}]})
        self.assertEqual(done["stopped"], "")
        self.assertNotIn("BUYER", json.dumps(self.store.results(v["visit"])))


class SelfRestart(Case):
    """After a missing count one trusted allowance waits half an hour; everything else still waits for the owner."""

    def setUp(self):
        super().setUp()
        self.store.allow("own", None, "go ahead")
        self.store.self_restart("own", True, "restart after false alarms")

    def alarm(self, *policies, allowance="own", found=FOUND, **more):
        v = self.visit(allowance=allowance)
        self.seen(*policies, **more)
        return v, self.store.visited(v["visit"], found)

    def test_a_missing_count_pauses_counts_the_most_and_goes_on(self):
        for policies in (("data", "search"), ()):  # one long limit missing, then no report at all
            with self.subTest(policies=policies):
                before = self.used()
                v, r = self.alarm(*policies, x_rate_limit_ip="30:300:1800", x_rate_limit_ip_state="1:300:0")
                self.assertTrue(r["stopped"])
                self.assertEqual((r["sent"], self.used() - before), (v["most"], v["most"]))
                self.time += 1790
                with self.assertRaisesRegex(Refused, "stopped"):
                    self.visit(allowance="own")
                self.time += 20
                with self.assertRaisesRegex(Refused, "stopped"):  # a craft search still waits for the owner
                    self.visit(allowance="checks")
                self.assertEqual(self.whole(allowance="own")["stopped"], "")
                self.time += 600
        self.assertEqual(self.store.resume("go on"), 2)
        self.visit(allowance="checks")

    def test_without_the_owners_word_it_waits(self):
        self.alarm(allowance="checks")
        self.time += 7 * 3600
        with self.assertRaisesRegex(Refused, "visits to the trade page are off"):
            self.visit(allowance="own")
        with self.assertRaises(Refused):
            self.store.self_restart("own", True, " ")

    def test_every_other_stop_still_waits(self):
        near = {"x_rate_limit_ip_state": "1:300:0,400:21600:0"}
        cases = {"refused": lambda: self.alarm("search", status=403), "signed out": lambda: self.alarm("search", status=401),
                 "limit": lambda: self.alarm("search", status=429), "never finished": lambda: self.alarm("data", found=None),
                 "no listings shown": lambda: self.alarm("data", found={"total": 0, "listings": []}, x_rate_limit_ip="", x_rate_limit_ip_state=""),
                 "over our share, other count missing": lambda: self.alarm("search", **near),
                 "more than booked": lambda: self.alarm(*["data"] * 12)}
        for name, act in cases.items():
            with self.subTest(name):
                act()
                self.time += 7 * 3600
                with self.assertRaisesRegex(Refused, "visits to the trade page are off"):
                    self.visit(allowance="own")
                self.store.resume("go on")
                self.store.visits("yes", self.time + 86400)

    def test_a_refusal_during_the_pause_ends_it(self):
        self.alarm("data", "search")
        self.seen("search", status=429)
        self.time += 7 * 3600
        with self.assertRaisesRegex(Refused, "visits to the trade page are off"):
            self.visit(allowance="own")


class Budget(Case):
    def test_the_window_rolls(self):
        self.set_used(SHARE)
        with self.assertRaisesRegex(Refused, "room at about"):
            self.visit()
        self.time += WINDOW
        self.assertEqual(self.store.status()["free"], SHARE)
        self.visit()

    def test_the_owner_sets_the_limit_for_good_or_for_a_while(self):
        for wrong in ((0, 10, "x"), (600, 500, "x"), (600, 900, " "), (600, 900, "x", self.time - 1)):
            with self.assertRaises(Refused):
                self.store.limit(*wrong)
        self.set_used(SHARE)
        self.store.limit(600, 900, "raise it")
        self.store.limit(1000, 1200, "for one run", self.time + 3600)
        self.assertEqual([self.store.status()[k] for k in ("limit", "total_limit", "free")], [1000, 1200, 1000 - SHARE])
        self.time += 3600
        self.assertEqual([self.store.status()[k] for k in ("limit", "total_limit")], [600, 900])
        self.set_used(600)
        with self.assertRaisesRegex(Refused, "of 600 are free"):
            self.visit()

    def test_a_raised_limit_keeps_the_pace_and_the_total(self):
        self.store.limit(600, 700, "raise it")
        for _ in range(700):
            self.store.observe("api", 200, {})
        with self.assertRaisesRegex(Refused, "too soon"):
            self.visit()

    def test_the_owner_sets_the_pace(self):
        self.store.limit(600, 900, "raise it")
        self.assertEqual(self.store.status()["pace"], 12)
        with self.assertRaisesRegex(Refused, "60% of"):
            self.store.limit(600, 900, "faster", pace=60)
        self.store.limit(600, 900, "faster", pace=30)
        self.store.limit(1000, 1200, "for one run", self.time + 3600)
        self.assertEqual(self.store.status()["pace"], 30)
        for most in (29, 30):
            self.time += 1000
            self.store.carry_over([(self.time - 299 + n * 7, 1, "earlier") for n in range(most)])
            with self.store._write() as db:
                self.assertEqual(self.store._pace(db) > 0, most == 30)

    def test_no_moment_ever_passes_the_limit(self):
        """Visits as often as it can for two days and checks every window of what was sent."""
        until, waits = self.time + 2 * 86400, 0
        while self.time < until:
            try:
                self.whole()
            except Refused as e:
                self.assertRegex(str(e), "too soon|are free")
                self.time += 60
                waits += 1
        self.assertGreater(waits, 100)
        with closing(sqlite3.connect(self.dir / "trade.sqlite")) as db:
            sent = [x[0] for x in db.execute("SELECT at FROM request ORDER BY at")]
        self.assertGreater(len(sent), 1000)
        for seconds, most in [(300, 12 + 5), (WINDOW, SHARE)]:  # a visit may start with 11 in the last 5 minutes and send 6
            for i in range(len(sent) - most):
                self.assertGreaterEqual(sent[i + most] - sent[i], seconds)

    def test_an_allowance_is_spent_once_and_cannot_grow(self):
        self.visit(60, allowance="batch")
        self.time += 601
        with self.assertRaisesRegex(Refused, "never finished"):
            self.visit()
        self.store.resume("go on")
        self.store.visits("go on", self.time + 86400)
        v = self.visit(60, allowance="batch")  # nothing was sent, so nothing was spent
        for _ in range(10):
            self.seen("data", "data", "data", "data", "search", "fetch")
        self.store.visited(v["visit"], FOUND)
        self.time += 3 * WINDOW
        with self.assertRaisesRegex(Refused, "0 of 60 left"):
            self.visit(allowance="batch")
        with self.assertRaisesRegex(Refused, "can't be changed"):
            self.store.allow("batch", 100, "more")

    def test_no_allowance_or_a_locked_one_books_nothing(self):
        self.store.allow("later", 50, "not yet", locked=True)
        for name in ("later", "made up"):
            with self.assertRaises(Refused):
                self.visit(allowance=name)
        self.store.lock("later", False, "now")
        self.visit(allowance="later")

    def test_the_owners_searches_count_against_the_connection(self):
        for _ in range(360):
            self.store.observe("api", 200, {})
        with self.assertRaisesRegex(Refused, "too soon"):
            self.visit()
        self.assertEqual((self.used(), self.store.status()["outside"]), (0, 360))

    def test_the_sites_own_counts_hold_it_back(self):
        """As the site answered on 2026-12-23: a nearly empty count for reading must not hide a full one for searching."""
        self.store.observe("api", 200, {"x-rate-limit-policy": "search", "x-rate-limit-ip": "30:300:1800,600:21600:3600", "x-rate-limit-ip-state": "1:300:0,361:21600:0"})
        self.store.observe("api", 200, {"x-rate-limit-policy": "fetch", "x-rate-limit-ip": "100:300:60,1000:10800:3600", "x-rate-limit-ip-state": "1:300:0,1:10800:0"})
        kept = {(x["policy"], x["period"]): x["used"] for x in self.store.status()["site"]}
        self.assertEqual(kept, {("search/ip", 300): 1, ("search/ip", 21600): 361, ("fetch/ip", 300): 1, ("fetch/ip", 10800): 1})
        with self.assertRaisesRegex(Refused, "too soon"):
            self.visit()
        self.time += 3601
        self.visit()

    def test_a_ledger_from_before_moves_up_and_keeps_its_requests(self):
        self.whole()
        used = self.used()
        with closing(sqlite3.connect(self.dir / "trade.sqlite")) as db:
            db.executescript("""DROP TABLE site; CREATE TABLE site (period INTEGER PRIMARY KEY, used INTEGER, most INTEGER, at REAL);
                                INSERT INTO site VALUES (300, 1, 30, 1); UPDATE meta SET value='1' WHERE key='schema';""")
        self.assertEqual((self.used(), self.store.status()["site"]), (used, []))
        self.time += 301
        self.whole()

    def test_a_stop_of_a_kind_no_longer_used_waits_for_the_owner(self):
        with closing(sqlite3.connect(self.dir / "trade.sqlite")) as db:
            db.execute("INSERT INTO stop (at, why, needs) VALUES (1, 'old', 'something else')")
            db.commit()
        self.assertIn("until the owner says", self.store.status()["stops"][0]["why"])
        with self.assertRaisesRegex(Refused, "stopped"):
            self.visit()
        self.store.resume("go on")
        self.visit()


def rush(path, gate, out):
    """One of many sessions booking at the same moment."""
    store = Store(path, lambda: START)
    gate.wait()  # until every session is up, so that they really collide
    for _ in range(6):
        try:
            store.visit("t", "w", "checks", {"history": True}, LEAGUE)
            out.put("booked")
        except Refused as e:
            out.put("open" if "still open" in str(e) else str(e))
    out.put("end")


class Concurrency(Case):
    def test_sessions_at_once_never_open_two_visits(self):
        ctx = multiprocessing.get_context("spawn")
        gate, out = ctx.Barrier(8), ctx.Queue()
        procs = [ctx.Process(target=rush, args=(self.dir / "trade.sqlite", gate, out), daemon=True) for _ in range(8)]
        for p in procs:
            p.start()
        got = []
        while got.count("end") < len(procs):
            got.append(out.get(timeout=25))
        for p in procs:
            p.join()
            self.assertEqual(p.exitcode, 0)
        self.assertEqual((got.count("booked"), got.count("open")), (1, 47))
        self.assertEqual(self.store.status()["booked"], 8)


class Stops(Case):
    def refuses_everything(self):
        with self.assertRaisesRegex(Refused, "stopped"):
            self.visit()

    def test_a_limit_seen_on_the_owners_search_stops_it_too(self):
        for headers in ({"retry-after": "600"}, {"x-rate-limit-ip": "600:21600:3600", "x-rate-limit-ip-state": "600:21600:600"}):
            with self.subTest(headers):
                self.setUp()
                self.store.observe("api", 429 if "retry-after" in headers else 200, headers)
                s = self.store.status()
                self.assertEqual((s["free"], s["can_send"], s["visits_until"]), (0, False, ""))
                self.store.visits("on", self.time + 86400)
                self.time += 599
                self.refuses_everything()

    def test_a_page_refused_to_the_owner_stops_nothing(self):
        self.store.observe("page", 403, {})
        self.visit()

    def test_a_refusal_waits_for_the_owner(self):
        self.visit()
        self.seen("search", status=403)
        self.store.visits("on", self.time + 10 * 86400)
        self.time += 10 * WINDOW
        with self.assertRaises(Refused):
            self.visit()  # closes the visit left open
        self.store.visits("on", self.time + 86400)
        self.refuses_everything()
        with self.assertRaises(Refused):
            self.store.resume(" ")
        self.store.resume("carry on")
        self.store.visits("on", self.time + 86400)
        self.visit()

    def test_nobody_can_resume_before_the_sites_time(self):
        self.store.observe("api", 429, {"retry-after": "3600"})
        with self.assertRaisesRegex(Refused, "lasts until"):
            self.store.resume("carry on")

    def test_the_lock_of_22_december(self):
        """The ledger as it should have looked: 24 requests at 21:52, then a lock at 22:06 for 12,778 seconds."""
        import prices
        at = lambda t: prices.when(f"2026-12-{t}").timestamp()
        self.time = at("22T22:06")
        self.store.carry_over([(at("22T21:52"), 24, "search pages")])
        self.store.observe("api", 429, {"retry-after": "12778"})
        for t, free in (("22T22:07", 0), ("23T01:33", 0), ("23T01:40", SHARE - 24)):
            self.time = at(t)
            self.assertEqual(self.store.status()["free"], free, t)


class Recovery(Case):
    def test_a_missing_or_broken_ledger_refuses(self):
        backup = self.store.backup(self.dir / "backups")
        (self.dir / "trade.sqlite").unlink()
        for act in (self.visit, self.store.status):
            with self.assertRaisesRegex(Refused, "missing"):
                act()
        self.assertFalse((self.dir / "trade.sqlite").exists())
        (self.dir / "trade.sqlite").write_bytes(b"not a database" * 500)
        with self.assertRaises(Refused):
            self.visit()
        shutil.copy(backup, self.dir / "trade.sqlite")
        self.store.restored()
        self.store.visits("on", self.time + 86400)
        with self.assertRaisesRegex(Refused, "restored"):
            self.visit()

    def test_backups_are_trimmed(self):
        for _ in range(4):
            self.time += 1
            self.store.backup(self.dir / "b", keep=2)
        self.assertEqual(len(list((self.dir / "b").iterdir())), 2)


class Rows(Case):
    """What a search saves is what the old browser script saved, so `listings.py add` and the saved history keep working."""

    def test_what_a_visit_saves(self):
        mod = lambda text, tier: {"description": text, "tier": tier}
        item = {"corrupted": False, "properties": [{"name": "Quality", "values": [["20%"]]}], "shown": {"aps": "Attacks per Second: 1.5", "pdamage": "Physical Damage: 1,00-300",
                "edamage": "Elemental Damage: 10-20, 1-9"}, "explicitMods": [mod("+100 to maximum Life", "P1"), mod("18% increased Rarity\nof Items found", "")],
                "runeMods": [mod("+10% to Fire Resistance", "")], "fracturedMods": [mod("+90 to maximum Energy Shield", "S2+S3")], "extended": {"es": 300.4}}
        query = {"query": {"type": "Ancestral Tiara", "filters": {"trade_filters": {"filters": {"price": {"min": 3}}}}}, "sort": {"indexed": "desc"}}
        v = self.visit(id="tiara", take=10, query=query)
        self.seen("search", "fetch")
        self.store.visited(v["visit"], {"total": 3, "listings": [{**listing(1, **item), "item": {**item, "ilvl": 80, "baseType": "Pope's Ancestral Tiara of Ruin", "name": "Doom Veil"}}]})
        text = self.store.results(v["visit"])["searches"][0]["dump"]
        self.assertRegex(text, r"\n# name\t\S+\tDoom Veil$")
        self.assertIn("tiara: 3 listed, 1 read", text)
        self.assertIn("tiers on 2 of 4 mods", text)
        self.assertNotIn("SELLER", (self.dir / "trade.sqlite").read_bytes().decode("latin-1") + text)
        cells = text.splitlines()[1].split("\t")
        self.assertEqual(cells[4:], ["5 divine", "2026-12-22T10:00Z", "Ancestral Tiara", "80", "es=300 pdps=300 edps=30 quality=20 corrupted=0 floor=3",
                         "F:+90 to maximum Energy Shield {S2+S3} | +100 to maximum Life {P1} | 18% increased Rarity / of Items found | R:+10% to Fire Resistance"])

    def test_a_sanctified_item_is_marked(self):
        kept = trade_rows.without_seller(listing(1, sanctified=True))
        self.assertIn("sanctified=1", trade_rows.row(kept)["stats"].split())
        self.assertNotIn("sanctified", trade_rows.row(trade_rows.without_seller(listing(1, sanctified=False)))["stats"])

    def test_a_link_can_ask_for_one_kind_of_a_modifier(self):
        import trade_link
        stats = [{"stat": "stat_1", "text": "#% increased maximum Energy Shield", "kinds": "explicit,fractured,desecrated,crafted"}, {"stat": "stat_2", "text": "+# to Spirit", "kinds": "explicit"}]
        for kind in ("desecrated", "crafted", "fractured"):
            self.assertEqual(trade_link.find_stat(f"{kind}: 40% increased maximum Energy Shield", stats, ""), ([f"{kind}.stat_1"], {"min": 40}, "#% increased maximum Energy Shield"))
        with self.assertRaises(trade_link.NotFound):
            trade_link.find_stat("desecrated: +30 to Spirit", stats, "")

    def test_a_later_look(self):
        """Saved files with a second look keep their form: listings.py reads both."""
        rows = [trade_rows.without_seller(listing(n)) for n in (1, 2, 3)]
        again = [("2026-12-22T13:00Z", [lid(n) for n in (1, 2, 3)], [trade_rows.without_seller(listing(1, 4)), rows[1]])]
        lines = trade_rows.dump("a", {}, 3, ("2026-12-22T12:00Z", rows), again).splitlines()[4:]
        self.assertEqual([x.split("\t")[0] for x in lines], ["still", "still", "gone"])
        self.assertEqual(lines[0].split("\t")[4], "4 divine")

    def test_plain(self):
        self.assertEqual(trade_rows.plain("a [b|c]\n [d] e"), "a c / d e")


class Service(Case):
    def setUp(self):
        super().setUp()
        (self.dir / "trade-key.txt").write_text("secret")
        self.web = trade_service.server(self.dir / "trade.sqlite", 0, lambda: self.time)
        self.port = self.web.RequestHandlerClass.port = self.web.server_address[1]
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.addCleanup(self.web.server_close)
        self.addCleanup(self.web.shutdown)

    def ask(self, path, body=None, key="secret", host=None, method="POST"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request(method, path, json.dumps(body or {}), {"X-Key": key, "Host": host or f"127.0.0.1:{self.port}"})
        r = c.getresponse()
        text = r.read().decode()
        return r.status, text, r.headers

    def test_a_whole_visit_over_http(self):
        code, text, _ = self.ask("/api/visit", {"by": "t", "what": "w", "allowance": "checks", "search": {"id": "a", "take": 10, "query": {}}})
        self.assertEqual(code, 200, text)
        visit = json.loads(text)["visit"]
        for policy in ("search", "fetch"):
            self.ask("/api/observe", {"kind": "api", "status": 200, "headers": {**FINE, "x-rate-limit-policy": policy}, "at": self.time})
        self.assertEqual(json.loads(self.ask("/api/visited", {"visit": visit, "found": FOUND})[1])["stopped"], "")
        self.assertEqual(json.loads(self.ask("/api/results", {"visit": visit})[1])["state"], "done")

    def test_only_this_computer_with_the_key(self):
        self.assertEqual(self.web.server_address[0], "127.0.0.1")
        for case in ({"key": "wrong"}, {"key": ""}, {"host": "evil.example"}):
            self.assertEqual(self.ask("/api/status", **case)[0], 403)
        self.assertEqual(self.ask("/", host="evil.example", method="GET")[0], 404)
        code, page, headers = self.ask("/", method="GET")
        self.assertEqual((code, "Access-Control-Allow-Origin" in headers), (200, False))
        self.assertIn('"secret"', page)

    def test_refusals_and_nonsense(self):
        self.store.stop("testing")
        self.assertEqual(self.ask("/api/visit", {"by": "t", "what": "w", "allowance": "checks", "search": {"history": True}})[0], 409)
        self.assertEqual(self.ask("/api/resume", {"said": ""})[0], 409)
        self.assertEqual(self.ask("/api/visits", {"said": "x"})[0], 400)  # a page can't turn visits on or raise an allowance
        self.assertEqual(self.ask("/api/results", {})[0], 400)

    def test_it_will_not_start_without_a_ledger(self):
        with self.assertRaises(Refused):
            trade_service.server(self.dir / "none.sqlite")


class WaysAround(unittest.TestCase):
    def test_the_toolkit_has_no_other_path(self):
        self.assertEqual(trade_paths.scan(), [])

    def test_a_new_path_is_found(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root)
        bad = {"a.js": "fetch('/api/trade2/search/x')", "b.py": "import urllib.request\nU='https://www.pathofexile.com/api/trade2/data/stats'",
               "c.sh": "curl https://www.pathofexile.com/trade2/search/poe2", "d.py": "import requests\nrequests.get('https://www.pathofexile.com/api/trade2/x')"}
        fine = {"e.py": "SITE = 'https://www.pathofexile.com/trade2/search/poe2/'\nprint(SITE)", "f.js": "fetch('https://poe.ninja/x')"}
        for name, text in {**bad, **fine}.items():
            (root / name).write_text(text)
        self.assertEqual({p.name for p, _ in trade_paths.scan(root)}, set(bad))

    def hook(self, tool, given) -> int:
        return subprocess.run([sys.executable, str(TOOLS / "trade_paths.py"), "hook"], input=json.dumps({"tool_name": tool, "tool_input": given}),
                              capture_output=True, text=True).returncode

    def test_the_hook(self):
        site = "https://www.pathofexile.com"
        chrome = "mcp__claude-in-chrome__"
        for tool, given in [(chrome + "navigate", {"url": site + "/trade2/search/poe2/X"}), (chrome + "navigate", {"url": "pathofexile.com/trade"}),
                            (chrome + "javascript_tool", {"text": "await fetch('/api/trade2/search/poe2/X')"}),
                            (chrome + "browser_batch", {"actions": [{"name": "navigate", "input": {"url": site + "/trade2"}}]}),
                            ("mcp__remote-devices__Claude_Browser__navigate", {"url": site + "/trade2"}),
                            ("WebFetch", {"url": site + "/trade2/search"}), ("Bash", {"command": f"curl -s {site}/api/trade2/data/stats"})]:
            self.assertEqual(self.hook(tool, given), 2, (tool, given))
        for tool, given in [(chrome + "navigate", {"url": "http://127.0.0.1:8377/"}), (chrome + "javascript_tool", {"text": "await trade.status()"}),
                            (chrome + "navigate", {"url": site + "/forum"}), ("Bash", {"command": "grep -rn 'pathofexile.com/trade2' tools"}),
                            ("mcp__hearthbot__post_message", {"text": f"[link]({site}/trade2/search/poe2/X)"})]:
            self.assertEqual(self.hook(tool, given), 0, (tool, given))

    def test_the_extension_only_counts(self):
        folder = TOOLS / "trade_extension"
        m = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(m["host_permissions"], ["https://www.pathofexile.com/*", f"http://127.0.0.1:{trade_service.PORT}/*"])
        self.assertEqual((set(m["permissions"]), m.get("content_scripts")), ({"storage", "webRequest"}, None))
        code = (folder / "background.js").read_text(encoding="utf-8")
        self.assertEqual((code.count("fetch("), code.count("fetch(SERVICE")), (1, 1))


if __name__ == "__main__":
    unittest.main()
