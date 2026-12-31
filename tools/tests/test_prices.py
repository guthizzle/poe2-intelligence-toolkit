"""Prices in a copy that keeps none in Git: empty at first, saved to the private folder, never overwritten. Made-up prices, no network."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import ledger  # noqa: E402
import listings  # noqa: E402
import prices  # noqa: E402
import shopping_list  # noqa: E402
from own_data import needs  # noqa: E402

LEAGUE = "Conquerors of Wraeclast"


class Times(unittest.TestCase):
    def test_a_saved_time_may_have_seconds_and_an_offset(self):
        want = prices.when("2026-12-26T18:25")
        for text in ("2026-12-26T18:25Z", "2026-12-26T18:25:58Z", "2026-12-26T18:25:58+00:00"):
            self.assertEqual(prices.when(text), want)
        with self.assertRaises(SystemExit):
            prices.when("2026-12-26T18:25:58+02:00")


class EmptyCopy(unittest.TestCase):
    """A checkout with the tools and no prices, and its own private folder."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.copy, self.data = self.dir / "copy", self.dir / "private"
        shutil.copytree(ROOT / "tools", self.copy / "tools", ignore=shutil.ignore_patterns("__pycache__", "tests"))
        shutil.copytree(ROOT / "schema", self.copy / "schema")

    def run_tool(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(self.copy / "tools" / args[0]), *args[1:]], capture_output=True, text=True,
                              env={**os.environ, "POE2_DATA_DIR": str(self.data)})

    def capture(self, at: str, divine: float) -> str:
        path = self.dir / f"{at.replace(':', '')}.jsonl"
        rows = [{"kind": "_meta", "league": LEAGUE, "retrieved": at, "rates_per_divine": {"Currency": {"exalted": 100, "chaos": 10}}},
                {"kind": "exchange", "page": "currency", "name": "Made-up Orb", "divine": divine, "volume_divine": 5}]
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        return str(path)

    def test_every_price_tool_says_there_are_none(self):
        for args in (["prices.py", "show", "orb"], ["prices.py", "age"], ["prices.py", "moves"], ["prices.py", "history", "orb"]):
            done = self.run_tool(*args)
            self.assertEqual(done.returncode, 1, args)
            self.assertIn("no prices saved yet", done.stderr, args)
            self.assertNotIn("Traceback", done.stderr, args)

    def test_moves_compares_two_snapshots(self):
        for at, divine in (("2026-01-02T03:04Z", 1.5), ("2026-01-02T09:04Z", 3)):
            path = Path(self.capture(at, divine))
            path.write_text(path.read_text(encoding="utf-8").replace('"volume_divine": 5', '"volume_divine": 500'), encoding="utf-8")
            self.assertEqual(self.run_tool("prices_build.py", str(path)).returncode, 0)
        done = self.run_tool("prices.py", "moves")
        self.assertRegex(done.stdout, r"6  traded 100\+ div +1 +100% +100%", done.stderr)

    def test_snapshots_go_to_the_private_folder_and_stay(self):
        for at, divine in (("2026-01-02T03:04Z", 1.5), ("2026-01-02T09:00Z", 2.5)):
            self.assertEqual(self.run_tool("prices_build.py", self.capture(at, divine)).returncode, 0)
        self.assertEqual(sorted(p.name for p in (self.data / "prices").iterdir()), ["2026-01-02", "2026-01-02T0900"])
        self.assertFalse((self.copy / "data").exists())
        self.assertIn("1.5 div  currency/Made-up Orb", self.run_tool("prices.py", "show", "made-up", "--as-of", "2026-01-02T05:00").stdout)
        self.assertIn("2.5 div  currency/Made-up Orb", self.run_tool("prices.py", "show", "made-up").stdout)

    def test_own_prices_can_be_added_first(self):
        rows = self.dir / "rows.tsv"
        rows.write_text("time\tkey\tstatus\tasks\tlisted\tsample\tleague\tsource\tnote\n"
                        f"2026-01-02T03:04Z\tmade-up bow\tlisted\t3d 4d\t2\t2\t{LEAGUE}\ttest\t\n", encoding="utf-8")
        done = self.run_tool("prices.py", "add", str(rows))
        self.assertIn(str(self.data), done.stdout)
        self.assertIn("4 div  made-up bow", self.run_tool("prices.py", "show", "made-up").stdout)
        self.assertEqual(self.run_tool("prices.py", "add", str(rows)).returncode, 1)  # the same row again

    def test_adding_what_a_price_covers_changes_no_saved_row(self):
        self.run_tool("prices_build.py", self.capture("2026-01-02T03:04Z", 1.5))
        saved = {p: p.read_bytes() for p in self.data.rglob("*") if p.is_file()}
        self.assertIn("[exact, poe.ninja", self.run_tool("prices.py", "show", "made-up").stdout)
        self.assertIn("in divines, exact", self.run_tool("prices.py", "history", "Made-up Orb").stdout)
        self.assertEqual({p: p.read_bytes() for p in self.data.rglob("*") if p.is_file() and p in saved}, saved)


class ThinMarkets(unittest.TestCase):
    """A jump is flagged where trade is active; elsewhere the price says "thin market"."""

    def said(self, **newest) -> tuple[bool, bool, str]:
        book = prices.Book.__new__(prices.Book)
        book.as_of = prices.when("2026-12-22T05:00")
        old, new = ({"key": "k", "time": prices.when(f"2026-12-22T0{h}:00"), "status": "poe.ninja", "asks": [], "listed": "", "divine": d, **newest}
                    for h, d in ((3, 1.0), (4, 2.0)))
        book.rows, book.seen, book.used = {"k": new}, {"k": [old, new]}, {"k": new}
        with mock.patch.object(prices, "backfill", dict):
            u = book.usual("k")
            return u["unusual"], u["thin"], " ".join(book.unusual())

    def test_where_trade_is_active_a_jump_is_flagged(self):
        for row in ({"volume": 100.0}, {"volume": 60.0, "divine": 0.05}, {"listed": "20"}, {"status": "sold", "note": "middle of 6 hourly averages, 1000 sold"}):
            if "divine" in row:  # cheap, but thousands change hands
                with mock.patch.object(prices, "UNUSUAL", 0):
                    self.assertEqual(self.said(**row)[:2], (True, False), row)
                continue
            unusual, thin, line = self.said(**row)
            self.assertEqual((unusual, thin), (True, False), row)
            self.assertIn("unusual: k is +100%", line)

    def test_a_thin_market_says_so_instead(self):
        for row in ({"volume": 99.0}, {"listed": "19"}, {}, {"status": "sold", "note": "middle of 6 hourly averages, 9 sold"}):
            unusual, thin, line = self.said(**row)
            self.assertEqual((unusual, thin), (False, True), row)
            self.assertEqual(line, "thin market, so a jump means little: k +100%")


class OwnListings(unittest.TestCase):
    """Your own asks are kept, and no price or valuation counts them."""

    ID = "0123456789abcdef0123456789"

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        day = self.dir / "2026-12-22"
        day.mkdir()
        (day / "trade.tsv").write_text("\t".join(prices.COLUMNS) + f"\n2026-12-22T04:00Z\tmade-up bow\tlisted\t3d 4d 4d 9d\t20\t4\t{LEAGUE}\tR-1\t\n", encoding="utf-8")
        look = f"2026-12-22T04:00Z\ts\t%s\t3 divine\t\tMade-up Bow\t80\t\t\t{LEAGUE}\tR-1\n"
        (day / "listings.tsv").write_text("\t".join(listings.COLUMNS) + "\n" + "".join("listed\t" + look % i for i in (self.ID, self.ID[::-1])), encoding="utf-8")
        self.enterContext(mock.patch.object(prices, "PRICES", self.dir))

    def mark(self, **kw):
        with contextlib.redirect_stdout(io.StringIO()):
            listings.cmd_own(argparse.Namespace(**{k: kw.get(k) for k in ("key", "time", "ask", "id", "note")}))

    def test_a_marked_ask_is_skipped_once_and_stays_saved(self):
        saved = {p: p.read_bytes() for p in self.dir.rglob("*.tsv")}
        self.assertEqual(prices.Book().price("made-up bow"), 4)
        self.mark(key="Made-up bow", time="2026-12-22T04:00Z", ask="4d")
        row = prices.Book().rows["made-up bow"]
        self.assertEqual((row["asks"], row["own"], row["listed"]), (["3d", "4d", "9d"], ["4d"], "19"))
        self.mark(key="made-up bow", time="2026-12-22T04:00Z", ask="4d")
        self.assertEqual(prices.Book().price("made-up bow"), 9)
        self.assertEqual({p: p.read_bytes() for p in saved}, saved)

    def test_a_marked_listing_is_no_evidence(self):
        self.assertEqual(len(listings.history()), 2)
        self.mark(id=self.ID)
        self.assertEqual([i["id"] for i in listings.history()], [self.ID[::-1]])

    def test_a_mark_that_hits_nothing_is_refused_and_not_saved(self):
        for bad in ({"key": "made-up bow", "time": "2026-12-22T04:00Z", "ask": "5d"}, {"key": "bow", "time": "2026-12-22T04:00Z", "ask": "4d"},
                    {"id": "nobody"}, {}, {"id": self.ID, "key": "made-up bow"}):
            with self.assertRaises(SystemExit):
                self.mark(**bad)
            self.assertFalse(list(self.dir.glob("own*")))


class Covers(unittest.TestCase):
    @needs("client items")
    def test_what_each_kind_of_price_covers(self):
        for key, want in (("currency/Divine Orb", "exact"), ("uncut-gems/Uncut Skill Gem (Level 19)", "exact"),
                          ("unique-armours/The Vertex", "any roll"), ("precursor-tablets/Delirium Tablet", "any roll"),
                          ("The Vertex", "any roll"), ("Legacy of Quill Rain", "any roll"),
                          ("Prism of Belief +3 Comet", "exact"), ("The Vertex 150% evasion", "wide"),
                          ("Dreaming Quarterstaff normal il82", "exact"), ("Breach Tablet normal", "exact"),
                          ("staff normal il80", "wide"),  # any staff, so not one item
                          ("Breach Tablet rare, 10 uses, any mods", "wide"), ("2h mace pdps 700+, +3", "wide"),
                          ("sold: Irradiated Tablet rare, no wanted mod", "wide"), ("something nobody has named", "wide")):
            self.assertEqual(prices.covers(key), want, key)


class Refresh(EmptyCopy):
    """The whole refresh in a private copy, with made-up answers from both sources and no network."""

    def stub(self, name: str, body: str) -> None:
        (self.copy / "tools" / name).write_text(f"import sys\nfrom pathlib import Path\n{body}\n", encoding="utf-8")

    def setUp(self):
        super().setUp()
        self.stub("prices_capture.py", f"print('wrote ' + {self.capture('2026-01-02T03:04Z', 1.5)!r} + ' (1 rows)')")
        self.feed = "\\n".join(["\\t".join(prices.COLUMNS), f"2026-01-02T03:00Z\\tcurrency/Made-up Orb\\tsold\\t1.4d\\t\\t\\t{LEAGUE}\\tfeed\\tx"]) + "\\n"
        self.stub("exchange_feed.py", f"Path(sys.argv[3]).write_text('{self.feed}')")
        self.stub("check.py", "DOMAINS = REQUIRED = ENUMS = {}\nif __name__ == '__main__': sys.exit('a fault in some other file')")

    def test_one_run_saves_builds_and_reads_back_whatever_else_is_wrong_here(self):
        done = self.run_tool("prices_refresh.py")
        self.assertEqual(done.returncode, 0, done.stderr)
        for step in ("1 captured 1 poe.ninja prices at 2026-01-02T03:04Z", "2 built", "3 added 1 official exchange", "4 read back 1 prices"):
            self.assertIn(step, done.stdout)
        self.assertIn("1.5 div  currency/Made-up Orb", self.run_tool("prices.py", "show", "made-up").stdout)

    def test_a_stopped_run_keeps_what_it_saved_and_goes_on(self):
        self.stub("exchange_feed.py", "sys.exit('feed is down')")
        done = self.run_tool("prices_refresh.py")
        self.assertEqual(done.returncode, 1)
        self.assertRegex(done.stderr, r"(?s)STOPPED: tools/exchange_feed.py failed: feed is down.*prices_refresh.py --from (\S+)")
        capture = done.stderr.split("--from ")[1].split()[0]
        self.stub("exchange_feed.py", f"Path(sys.argv[3]).write_text('{self.feed}')")
        for added in (1, 0):  # a second time adds nothing twice
            done = self.run_tool("prices_refresh.py", "--from", capture)
            self.assertIn(f"3 added {added} official", done.stdout, done.stderr)

    def test_a_capture_of_another_league_is_refused(self):
        path = Path(self.capture("2026-01-02T03:04Z", 1.5))
        path.write_text(path.read_text(encoding="utf-8").replace(LEAGUE, "Standard"), encoding="utf-8")
        self.assertIn("is from Standard", self.run_tool("prices_refresh.py").stderr)


class NewLeague(unittest.TestCase):
    """With a pretend new league every old price is refused, and none is changed."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.addCleanup(prices._BACKFILL.clear)
        prices._BACKFILL.clear()
        old = self.dir / "2026-12-22"
        old.mkdir()
        (old / "INDEX.md").write_text(f"# Price snapshot 2026-12-22 ({LEAGUE})\n\nSource: R-1 (poe.ninja economy, {LEAGUE}, captured 2026-12-22T03:00Z).", encoding="utf-8")
        (old / "prices.tsv").write_text("page\tname\tbase\tvariant\tcorrupted\tdivine\tlistings\tvolume_divine\tchange_7d_pct\n"
                                        "currency\tExalted Orb\t\t\t\t0.01\t\t5\t\nrunes\tMade-up Rune\t\t\t\t0.5\t\t5\t\n", encoding="utf-8")
        (old / "trade.tsv").write_text("\t".join(prices.COLUMNS) + f"\n2026-12-22T04:00Z\tmade-up bow\tlisted\t3d 4d\t2\t2\t{LEAGUE}\tR-1\t\n", encoding="utf-8")
        (old / "listings.tsv").write_text("\t".join(listings.COLUMNS) + f"\nlisted\t2026-12-22T04:00Z\ts\tid1\t3d\t\tMade-up Bow\t80\t\t\t{LEAGUE}\tR-1\n", encoding="utf-8")
        (self.dir / "backfill").mkdir()
        (self.dir / "backfill" / "2026-12-22.tsv").write_text(f"time\tkey\tdivine\tvolume_or_listed\tleague\tsource\n2026-12-20T12:00Z\trunes/Made-up Rune\t0.4\t9\t{LEAGUE}\tR-1\n", encoding="utf-8")
        self.enterContext(mock.patch.object(prices, "PRICES", self.dir))

    def upgrade(self, **price):
        return ledger.price_of({"id": "SP-1", "date": "2026-12-22", "change": "x", **price}, *ledger.latest_prices())[0]

    def used(self) -> list[bool]:
        """Whether each reader of saved prices still gives the old league's."""
        return [bool(prices.Book().rows), bool(prices.Book().series("runes/made-up rune")), bool(prices.snapshots()), bool(listings.history()),
                bool(shopping_list.price_table()), self.upgrade(price={"divine": 3}) is not None,
                self.upgrade(price_key={"page": "runes", "name": "Made-up Rune"}) is not None,
                self.upgrade(change="x (27 div for this roll)") is not None]

    def test_every_old_price_is_refused(self):
        self.assertEqual(self.used(), [True] * 8)
        prices._BACKFILL.clear()
        files = {p: p.read_bytes() for p in self.dir.rglob("*.*")}
        starts = {**prices.LEAGUE_STARTS, "Pretend League": "2027-04-01"}
        with mock.patch.object(prices, "LEAGUE", "Pretend League"), mock.patch.object(prices, "LEAGUE_STARTS", starts):
            self.assertEqual(self.used(), [False] * 8)
            with self.assertRaisesRegex(KeyError, f"no prices saved yet for Pretend League; those of {LEAGUE} aren't used"):
                prices.Book().price("made-up bow")
        self.assertEqual({p: p.read_bytes() for p in self.dir.rglob("*.*")}, files)

    def test_a_league_without_a_start_date_takes_no_undated_price(self):
        with mock.patch.object(prices, "LEAGUE", "Pretend League"):
            self.assertIsNone(self.upgrade(price={"divine": 3}))


class Money(unittest.TestCase):
    def test_a_budget_can_be_a_share_of_a_mirror(self):
        """Agents typed half a mirror as a fixed number, which stood 700 divines too low once the mirror rose."""
        book = mock.Mock(price=lambda key: 3534.0)
        with mock.patch.object(prices, "Book", lambda: book):
            self.assertEqual([prices.money(x) for x in ("1443", "half a mirror", "0.5 mirror", "2 mirrors", "a mirror")], [1443, 1767, 1767, 7068, 3534])
        with self.assertRaises(ValueError):
            prices.money("lots")


if __name__ == "__main__":
    unittest.main()
