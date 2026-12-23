"""Tests the prices exchange_feed.py reads from GGG's hourly feed, on made-up hours, without the network.

  python tools/tests/test_exchange_feed.py
"""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import exchange_feed as feed

NAMES = {"d": "Divine Orb", "c": "Chaos Orb", "e": "Exalted Orb", "o": "Omen of Testing"}


def market(league="L", **volume) -> dict:
    return {"league": league, "volume_traded": volume}


class Prices(unittest.TestCase):
    def test_every_payment_counts_at_that_hours_rate(self):
        hour = [market(d=10, c=100), market(o=4, d=8), market(o=2, c=60), market("other league", o=1, d=500), market(o=0, e=7)]
        got = feed.sold(hour, NAMES, "L")
        self.assertEqual(got["Omen of Testing"], (8 + 60 * 0.1, 6))
        self.assertEqual(got["Chaos Orb"], (10, 100))
        self.assertNotIn("Divine Orb", got)

    def test_one_absurd_hour_does_not_set_the_price(self):
        hours = iter([(2, 1), (400, 10), (6, 2)])  # divines paid, units

        def get(url):
            paid, units = next(hours)
            return json.dumps({"markets": [market(o=units, d=paid), market(d=1, c=10)]}).encode()

        with mock.patch.object(feed, "base_items", return_value={k: {"name": v} for k, v in NAMES.items()}), \
                mock.patch.object(feed, "get", get), mock.patch.object(feed.time, "sleep"):
            _, items = feed.recent(3, "L")
        self.assertEqual(items["Omen of Testing"], (3, 13, 3))

    def test_one_item_with_the_hours_extremes(self):
        omen = {**market(o=4, d=8), "lowest_ratio": {"o": 1, "d": 1}, "highest_ratio": {"o": 1, "d": 5}}
        got = feed.one_hour([market(d=10, c=100), omen], NAMES, "L", "Omen of Testing")
        self.assertEqual((got["each"], got["units"], got["low"], got["high"], got["rates"]["chaos"]), (2, 4, 1, 5, 0.1))
        self.assertIsNone(feed.one_hour([market(d=10, c=100)], NAMES, "L", "Omen of Testing"))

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
            with mock.patch.object(feed, "base_items", return_value={k: {"name": v} for k, v in NAMES.items()}), mock.patch.object(feed, "get", get), \
                    mock.patch.object(feed.time, "sleep"), mock.patch.object(sys, "argv", ["x", "check", *words, "--league", "L", "--hours", "2"]), contextlib.redirect_stdout(out):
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
