"""Tests the prices exchange_feed.py reads from GGG's hourly feed, on made-up hours, without the network.

  python tools/tests/test_exchange_feed.py
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import exchange_feed as feed
import exchange_store as store

NAMES = {"d": "Divine Orb", "c": "Chaos Orb", "e": "Exalted Orb", "o": "Omen of Testing"}


def market(league="L", **volume) -> dict:
    return {"league": league, "volume_traded": volume}


class Prices(unittest.TestCase):
    def test_every_payment_counts_at_that_hours_rate(self):
        hour = [market(d=10, c=100), market(o=4, d=8), market(o=2, c=60), market("other league", o=1, d=500), market(o=0, e=7)]
        got = feed.sold(store.trades(hour, NAMES, "L"))
        self.assertEqual(got["Omen of Testing"], (8 + 60 * 0.1, 6))
        self.assertEqual(got["Chaos Orb"], (10, 100))
        self.assertNotIn("Divine Orb", got)

    def test_one_absurd_hour_does_not_set_the_price(self):
        hours = iter([(2, 1), (400, 10), (6, 2)])  # divines paid, units

        def get(url):
            paid, units = next(hours)
            return json.dumps({"markets": [market(o=units, d=paid), market(d=1, c=10)]}).encode()

        with self.feed(get):
            _, items = feed.recent(3, "L")
            self.assertEqual(feed.recent(3, "L")[1], items)   # a second time nothing is fetched
        self.assertEqual(items["Omen of Testing"], (3, 13, 3))

    @contextlib.contextmanager
    def feed(self, get):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"POE2_DATA_DIR": tmp}), mock.patch.object(store.time, "sleep"), \
                mock.patch.object(store, "item_names", return_value=NAMES), mock.patch.object(store, "get", get):
            try:
                yield
            finally:
                store.forget()   # Windows can't remove a file that is open

    def test_many_items_at_once_day_by_day_and_against_the_market(self):
        """The omen doubles in the last 24 hours while three others rise a tenth."""
        now = 1_800_000_000 // 3600 * 3600
        names = {**NAMES, "x": "Rune X", "y": "Rune Y", "z": "Rune Z"}

        def get(url):
            late = int(url.rsplit("/", 1)[1]) >= now - 24 * 3600
            return json.dumps({"markets": [market(d=10, c=100), market(o=10, d=40 if late else 20), *(market(**{i: 10}, d=22 if late else 20) for i in "xyz")]}).encode()

        with self.feed(get), mock.patch.object(feed.time, "time", return_value=now + 60), mock.patch.object(feed, "groups", return_value={"omen of testing": "omens"}):
            store.item_names.return_value = names
            got = feed.get_exchange_prices(["omen of testing", "Rune X", "Nothing"], league="L")
            self.assertEqual(({k: v["divine"] for k, v in got["items"].items()}, got["not_traded"]), ({"Omen of Testing": 4, "Rune X": 2.2}, ["Nothing"]))
            m = feed.get_exchange_moves(1, 24, league="L")
            days = feed.get_exchange_history("Omen of Testing", 2, 12, league="L")
            with self.assertRaises(feed.Unknown):
                feed.get_exchange_moves(1, 24, "farms", league="L")
            with mock.patch.object(store, "get", side_effect=AssertionError("fetched")):
                self.assertEqual(feed.get_exchange_prices(["Rune X"], fetch=False, league="L")["hours_read"], 6)
                with mock.patch.object(feed.time, "time", return_value=now + 5 * 3600):   # five hours that nobody read yet
                    self.assertEqual(feed.get_exchange_moves(1, 12, fetch=False, league="L")["until"], feed.stamp(now + 3 * 3600))
                with mock.patch.object(feed.time, "time", return_value=now + 60 * 3600), self.assertRaises(feed.Unknown):
                    feed.get_exchange_moves(1, 12, fetch=False, league="L")
        self.assertAlmostEqual(m["market"], 0.1)
        self.assertEqual((m["items"][0]["item"], m["items"][0]["change"], round(m["items"][0]["against_market"], 3)), ("Omen of Testing", 1, 0.818))
        self.assertEqual(next((g["traded_before"], g["traded"]) for g in m["groups"] if g["group"] == "omens"), (480, 960))
        self.assertEqual((days[0]["divine"], days[-1]["divine"]), (2, 4))

    def test_another_copy_reads_the_saved_hour_and_a_broken_file_is_fetched_again(self):
        with self.feed(lambda url: json.dumps({"markets": [market(o=3, d=7), market(d=1, c=10), market("X", o=9, d=1)]}).encode()):
            first = store.hours([3600], "L")
            self.assertEqual((first[3600][-1], store.have([3600, 7200], "L")), (store.Trade("Omen of Testing", "Divine Orb", 3, 7), {3600}))
            file = next(store.paths.private("raw", "exchange").glob("l-3600.tsv.gz"))
            for broken in (False, True):
                store.forget()
                next(store.paths.private().glob("exchange-*.sqlite")).unlink()
                if broken:
                    file.write_bytes(file.read_bytes()[:30])
                with mock.patch.object(store, "get", wraps=store.get) as asked:
                    self.assertEqual(store.hours([3600], "L"), first)
                self.assertEqual(asked.called, broken)

    def test_an_hour_that_is_not_published_is_asked_for_again(self):
        with self.feed(lambda url: b'{"markets": []}'):
            self.assertEqual((store.hours([3600], "L"), store.have([3600], "L")), ({}, set()))

    def test_one_item_with_the_hours_extremes(self):
        omen = {**market(o=4, d=8), "lowest_ratio": {"o": 1, "d": 1}, "highest_ratio": {"o": 1, "d": 5}}
        got = feed.one_hour(store.trades([market(d=10, c=100), omen], NAMES, "L"), "Omen of Testing")
        self.assertEqual((got["each"], got["units"], got["low"], got["high"], got["rates"]["Chaos Orb"]), (2, 4, 1, 5, 0.1))
        self.assertIsNone(feed.one_hour(store.trades([market(d=10, c=100)], NAMES, "L"), "Omen of Testing"))

    def test_a_recipe_comes_from_its_table_with_the_gold_of_everything_traded(self):
        self.assertEqual(feed.recipes()["Origin Core"], [(1, "Origin Spark"), (1, "Origin Cradle")])
        hours = {h * 3600: {("Simulacrum Splinter", "chaos"): (0.001, 900.0), ("Simulacrum", "divine"): (0.4, 5.0)} for h in range(15)}
        for fee, gold in (({"Simulacrum": 1000, "Simulacrum Splinter": 3}, "| 19,000 |"), ({"Simulacrum": 1000}, "| - |")):   # 300 x 3 + 1,000 for 0.1 divines; a fee nobody read
            with mock.patch.object(feed, "bought", lambda *a: hours), mock.patch.object(feed, "fees", lambda: fee), contextlib.redirect_stdout(io.StringIO()) as out:
                feed.margins(mock.Mock(hours=15, league="L", lag=1))
            self.assertIn("| Simulacrum | chaos | divine | +33.3%", out.getvalue())
            self.assertIn(gold, out.getvalue())

    def test_does_it_trade_at_that_price(self):
        seen = [{"each": x, "low": x - 0.5, "high": x + 0.5} for x in (2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 1.0)]  # newest first
        self.assertEqual(feed.side(seen, 2.0, True), ("yes", 7, 7))
        self.assertEqual(feed.side(seen, 1.2, True)[0], "sometimes")   # only in the oldest hour
        self.assertEqual(feed.side(seen, 0.6, True)[0], "only in lone trades")      # a lone trade at 0.5
        self.assertEqual(feed.side(seen, 0.4, True)[0], "no")
        self.assertEqual(feed.side(seen, 2.0, False)[0], "yes")
        self.assertEqual(feed.side(seen, 2.4, False)[0], "only in lone trades")

    def test_check_reads_the_price_and_refuses_what_never_trades(self):
        def get(url):
            return json.dumps({"markets": [market(o=2, d=4), market(d=1, c=10)]}).encode()

        def run(*words):
            out = io.StringIO()
            with self.feed(get), mock.patch.object(sys, "argv", ["x", "check", *words, "--league", "L", "--hours", "2"]), contextlib.redirect_stdout(out):
                return feed.main(), out.getvalue()
        code, text = run("omen of testing", "20 chaos", "--count", "4")
        self.assertEqual(code, 0)
        self.assertIn("(2 div): +0%", text)
        self.assertIn("Buying at that price: yes", text)
        self.assertIn("2.0 hours", text)
        self.assertEqual(run("Headhunter", "90 div")[0], 2)
        self.assertEqual(run("Omen of Testing", "cheap")[0], 2)


if __name__ == "__main__":
    unittest.main()
