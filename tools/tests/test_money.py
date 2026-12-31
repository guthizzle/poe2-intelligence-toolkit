"""Tests tools/money.py on made-up sales and listings, without the network.

  python tools/tests/test_money.py
"""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import money
import records

NOW = datetime(2026, 5, 20, 12, tzinfo=timezone.utc)
KINDS = {"Oak Staff": "Caster staves", "Gold Amulet": "Amulets"}


def at(hours: float) -> datetime:
    return NOW - timedelta(hours=hours)


def item(first: float, end: float, sold: bool, kind: str = "Amulets") -> dict:
    return {"kind": kind, "first": at(first), "end": at(end), "sold": sold}


class Money(unittest.TestCase):
    def test_a_kind_counts_what_sold_within_a_day_and_leaves_out_what_is_too_new(self):
        items = [item(50, 40, True), item(50, 45, True), item(90, 50, True), item(60, 5, False), item(70, 1, False), item(5, 0, False)]
        self.assertEqual(money.fast(items), [{"name": "Amulets", "sold": 2, "of": 5}])
        self.assertEqual(money.fast(items[:4]), [])

    def test_hours_until_half_have_sold_count_those_still_up(self):
        """Sold after 2, 4 and 10 hours; one seen up for 3 hours leaves the count then, one stays up for 90."""
        items = [item(50, 48, True), item(50, 46, True), item(50, 40, True), item(50, 47, False), item(95, 5, False), item(9, 1, True, "Staves")]
        [got] = money.get_time_to_sell("amulets", items)
        self.assertEqual((got["sold"], got["of"], got["watched"]), (3, 5, 90))
        self.assertEqual(got["hours"], {0.25: 4, 0.5: 10, 0.75: None})   # 0.8 left after 2 h, 0.53 after 4, 0.27 after 10
        self.assertEqual([x["name"] for x in money.get_time_to_sell("", items)], ["Amulets"])

    def test_no_time_on_sale_counts_after_the_last_known_sale(self):
        listed = {"a": {"base": "Gold Amulet", "first": money.stamp(at(30)), "seen": money.stamp(at(1))},
                  "b": {"base": "Rapid Gold Amulet of Haste", "first": money.stamp(at(30)), "seen": money.stamp(at(20))},
                  "new": {"base": "Oak Staff", "first": money.stamp(at(2)), "seen": money.stamp(at(1))},
                  "old": {"base": "Oak Staff", "first": money.stamp(at(24 * 30)), "seen": money.stamp(at(1))}}
        with mock.patch.object(money.sold_items, "classes", lambda: KINDS):
            got = money.spans(listed, [{"id": "b", "at": at(10), "div": 1}], NOW)
        self.assertEqual([(x["kind"], x["end"], x["sold"]) for x in got], [("Amulets", at(10), False), ("Amulets", at(10), True)])

    def test_only_a_clear_difference_names_a_time(self):
        even = [item(24 * d + 0.5 + h, 24 * d + h, True) for d in range(1, 6) for h in range(24)]
        self.assertFalse(money.by_hour(even)["differ"])
        # Everything is up all day and sells from 20 to 24.
        late = [item(24 * d + 24, 24 * d + 12 - k % 4, True) for d in range(1, 8) for k in range(8)]
        got = money.by_hour([{**x, "end": x["end"].replace(hour=20 + i % 4)} for i, x in enumerate(late)])
        self.assertTrue(got["differ"])
        self.assertEqual(max(got["rows"], key=lambda r: r["chance"])["from"], 20)
        self.assertEqual(money.by_hour([])["rows"], [])

    def test_a_sale_read_twice_is_one_sale_and_one_of_another_league_none(self):
        page = {"item_id": "x", "time": "2026-05-19T10:00:30+00:00", "price": {"amount": 3, "currency": "divine"}, "item": {}}
        with tempfile.TemporaryDirectory() as folder:
            for name, found in (("visits", [page]), ("browsed", [{**page, "account": "main"}, {**page, "item_id": "z", "league": "Elsewhere"}, {**page, "item_id": "a", "time": "2026-05-19T11:00:00+00:00", "account": "crafting-alt"}])):
                Path(folder, "sales").mkdir(exist_ok=True)
                Path(folder, "sales", f"history.{name}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in found), encoding="utf-8")
            Path(folder, "sales", "sold.jsonl").write_text(json.dumps({"id": "x", "time": "2026-05-19T10:00Z", "price": "3 divine"}) + "\n"
                                                  + json.dumps({"id": "y", "time": "2026-05-19T09:00Z", "price": "2 divine"}) + "\n", encoding="utf-8")
            with mock.patch.object(money.prices, "PRICES", Path(folder, "prices")):
                self.assertEqual([(s["id"], s["div"], s["account"]) for s in money.sales(mock.Mock())], [("y", 2.0, "main"), ("x", 3.0, "main"), ("a", 3.0, "crafting-alt")])

    def test_the_mirror_line_keeps_one_price_in_six_hours_and_the_newest(self):
        hour, price = 1_800_000_000 // 21600 * 21600, {0: 100, 6: 106, 8: 108}
        began = datetime.fromtimestamp(hour, timezone.utc).strftime("%Y-%m-%dT%H:%M")
        read = lambda starts, league, fetch, item: {h: {item: (2.0 * price[(h - hour) // 3600], 2)} for h in starts}   # noqa: E731
        with mock.patch.object(money.time, "time", lambda: hour + 9 * 3600 + 5), mock.patch.dict(money.prices.LEAGUE_STARTS, {money.prices.LEAGUE: began}), \
                mock.patch.object(money.feed, "sold_in", read):
            self.assertEqual([p for _, p in money.mirror(False)], [100, 106, 108])

    def test_it_writes_a_file_with_nothing_saved_and_the_feed_away(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(os.environ, {"POE2_DATA_DIR": folder}), \
                mock.patch.object(money.prices, "PRICES", Path(folder, "prices")), \
                mock.patch.object(money.browsed, "clones_near", list), mock.patch.object(money.prices, "Book", mock.Mock), \
                mock.patch.object(money.feed.exchange_store, "item_names", mock.Mock(side_effect=OSError("away"))):
            Path(folder, "sales").mkdir()
            out = money.write()
            saved = json.loads(Path(folder, "sales", "money.json").read_text(encoding="utf-8"))
            money.feed.exchange_store.forget()   # Windows can't remove a file that is open
            records.forget()
        self.assertIn("not refreshed", out["trouble"])
        self.assertEqual((saved["sales"], saved["mirror"], saved["on_sale"]["count"]), ([], [], 0))


if __name__ == "__main__":
    unittest.main()
