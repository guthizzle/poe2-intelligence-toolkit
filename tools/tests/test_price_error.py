"""Tests tools/price_error.py on made-up listings and sales, without the network.

  python tools/tests/test_price_error.py
"""
import json
import math
import sys
import unittest
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import price_error as pe
import quick_sale

NOW = datetime(2026, 5, 20, 12, tzinfo=timezone.utc)
LEVELS = "# to level of all melee skills"
WORTH = mock.Mock(pays=lambda pool, line: line == LEVELS)


def at(hours: float) -> str:
    return (NOW - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%MZ")


def step(div: float, hours: float, sold: bool = False) -> dict:
    return {"div": div, "hours": hours, "sold": sold}


def case(said: float, sold=None, under=None, how="about", kind="Amulets", mods=()) -> dict:
    return {"said": said, "sold": sold, "under": under, "how": how if sold else None, "kind": kind, "mods": list(mods), "item": {"words": {}}}


class Book:
    def __init__(self, **rates):
        self.rates = rates

    def price(self, key):
        return self.rates[key.split("/")[1].split()[0].lower()]


class History(unittest.TestCase):
    def test_each_price_lasts_until_the_next_was_set_and_the_last_until_the_sale(self):
        looks = {at(30): ["5 divine", at(31)], at(20): ["5 divine", at(31)], at(10): ["3 divine", at(14)]}
        got = pe.steps(looks, {"at": NOW - timedelta(hours=2)})
        self.assertEqual([(s["price"], s["hours"], s["sold"]) for s in got], [("5 divine", 17, False), ("3 divine", 12, True)])
        self.assertEqual(pe.steps(looks, None)[-1]["hours"], 4)

    def test_only_looks_where_the_price_changes_are_kept(self):
        looks = {at(h): [p, at(50)] for h, p in ((40, "5 divine"), (30, "5 divine"), (20, "5 divine"), (10, "3 divine"), (5, "3 divine"), (1, "3 divine"))}
        self.assertEqual(sorted(pe.browsed.shortened(looks)), sorted(map(at, (40, 20, 10, 1))))
        self.assertEqual(pe.browsed.shortened(pe.browsed.shortened(looks)), pe.browsed.shortened(looks))

    def test_unsold_for_a_day_at_a_price_or_below_is_a_limit(self):
        self.assertEqual(pe.limit([(10, 20), (6, 5), (4, 3)]), 10)
        self.assertEqual(pe.limit([(10, 20), (6, 25)]), 6)
        self.assertIsNone(pe.limit([(10, 20)]))
        self.assertIsNone(pe.limit([(150, 48)]))
        self.assertEqual(pe.limit([(150, 80)]), 150)

    def test_what_a_history_says(self):
        sale = {"div": 4.0}
        self.assertEqual(pe.verdict([step(9, 30), step(4, 5, True)], sale, None), {"sold": 4.0, "how": "about", "under": 9})
        self.assertEqual(pe.verdict([step(4, 1, True)], sale, None), {"sold": 4.0, "how": "least", "under": None})
        self.assertEqual(pe.verdict([step(4, 40, True)], sale, None), {"sold": 4.0, "how": "about", "under": 4.0})
        self.assertEqual(pe.verdict([], sale, 3), {"sold": 4.0, "how": "about", "under": None})
        self.assertIn("how long", pe.verdict([], sale, 30)["why"])
        self.assertIn("not up for a day", pe.verdict([step(9, 5)], None, None)["why"])
        self.assertIn("few can buy", pe.verdict([step(200, 30)], None, None)["why"])


class Fit(unittest.TestCase):
    def test_a_modifier_we_overprice_is_found_and_the_others_are_not_blamed(self):
        rows = [case(10 + n % 5, sold=(10 + n % 5) * (0.3 if n % 2 else 1.0), mods=[LEVELS] if n % 2 else ["life"]) for n in range(40)]
        draws = pe.fit(rows, 900, 300)
        got = {m["name"]: m for m in pe.by_kind(draws, [c | {"item": {"words": {LEVELS: "+3 to Level of all Melee Skills"}}} for c in rows])[0]["mods"]}
        self.assertEqual(set(got), {"+# to Level of all Melee Skills", "+# to maximum Life"})
        self.assertLess(got["+# to Level of all Melee Skills"]["high"], 0.6)
        self.assertEqual(got["+# to Level of all Melee Skills"]["way"], "high")
        self.assertGreater(got["+# to maximum Life"]["high"], 0.8)

    def test_unsold_items_alone_pull_the_worth_below_what_they_asked(self):
        draws = pe.fit([case(20, under=8) for _ in range(20)], 900, 300)
        self.assertLess(pe.said(pe.average(draws, [case(20, under=8)]))["high"], 0.5)

    def test_too_few_cases_get_no_number(self):
        rows = [case(10, sold=5, kind="Rings", mods=["life"]) for _ in range(3)] + [case(10, sold=5) for _ in range(6)]
        rings = next(k for k in pe.by_kind(pe.fit(rows, 300, 100), rows) if k["name"] == "Rings")
        self.assertEqual((rings["n"], rings["mods"], rings["thin"], "low" in rings), (3, [], 1, False))

    def test_the_kept_middle_gives_the_same_answer_as_the_draws(self):
        rows = [case(10 + n, sold=(10 + n) / (4, 2, 2, 1)[n % 4], mods=[LEVELS]) for n in range(12)]
        draws = pe.fit(rows, 300, 100)
        item = {"base": "x", "features": {LEVELS: 3}}
        with mock.patch.object(quick_sale, "saved", lambda: json.loads(json.dumps(pe.kept_fit(draws, rows)))), mock.patch.object(pe.sales, "kind", lambda _: "Amulets"):
            got = quick_sale.sells(item, 15, WORTH)
            self.assertAlmostEqual(math.log(got["middle_share"]), sum(pe.factor(d, case(15, mods=[LEVELS])) for d in draws) / len(draws), 2)
            self.assertLess(got["low_share"], got["middle_share"])
            self.assertIsNone(quick_sale.sells(item, 0.5, WORTH))
            self.assertIsNone(quick_sale.sells(item, 900, WORTH))
        with mock.patch.object(quick_sale, "saved", dict):
            self.assertIsNone(quick_sale.sells(item, 15, WORTH))

    def test_a_quick_price_stays_within_what_sales_went_at_and_under_the_estimate(self):
        kept = {"most": 900, "start": 0.0, "slope": 0.4, "half": 0.5, "n": 182, "seen": [-1.5, 0.6], "mods": {}, "kinds": {"Gloves": 1.0, "Staves": -4.0}}
        for kind, share in (("Gloves", 1.0), ("Staves", math.exp(-1.5))):
            with mock.patch.object(quick_sale, "saved", lambda: kept), mock.patch.object(pe.sales, "kind", lambda _: kind):  # noqa: B023
                self.assertAlmostEqual(quick_sale.sells({"base": "x", "features": {}}, 150, WORTH)["middle_share"], share)


class OwnDay(unittest.TestCase):
    def test_a_sale_is_held_against_our_price_of_its_own_day_or_not_at_all(self):
        def said(item, hours, div, behind=9000):
            return {"item": item, "moment": NOW - timedelta(hours=hours), "estimate": div, "sells": None, "how": "itself", "behind": behind, "rough": False}
        rows = [case(0, sold=2) | {"id": i, "at": NOW} for i in ("now", "old", "early")]
        why = Counter()
        got = pe.told(rows, [said("now", 3, 4.0), said("now", 90, 40.0), said("old", 90, 40.0), said("early", 3, 4.0, 900)], why)
        self.assertEqual([(c["id"], c["said"]) for c in got], [("now", 4.0)])
        self.assertEqual(sum(why.values()), 2)

    def test_an_earlier_day_is_corrected_only_with_what_was_known_before_it(self):
        rows = [case(0, sold=5) | {"id": str(n), "at": NOW - timedelta(days=2 if n < pe.LEARNED else 0)} for n in range(pe.LEARNED + 1)]
        for c in rows:
            c["item"] = {"base": "x", "features": {}}
        new = [{"item": c["id"], "time": f"{c['at']:%Y-%m-%dT%H:%MZ}", "moment": c["at"], "estimate": 10.0, "sells": None, "how": "later", "behind": 9000, "rough": False} for c in rows]
        with mock.patch.object(pe.sales, "kind", lambda _: "Amulets"):
            got = {r["item"]: r["sells"] for r in pe.corrected(new, [], rows)}
        self.assertIsNone(got["0"])
        self.assertAlmostEqual(got[str(pe.LEARNED)], 5, delta=1)


class Page(unittest.TestCase):
    def test_a_price_is_a_whole_number_under_the_ask(self):
        book = Book(chaos=0.01, exalted=0.001)
        self.assertEqual(pe.whole(17.6, book, 25), "18 divine")
        self.assertEqual(pe.whole(17.6, book, 18), "17 divine")
        self.assertEqual(pe.whole(1.5, book, 25), "150 chaos")
        self.assertEqual(pe.whole(0.004, book, 25), "4 exalted")

    def test_only_what_stood_a_day_at_its_present_price_is_listed(self):
        def listed(i, ask, first, since):
            return {"id": i, "name": i, "base": "Gold Amulet", "price": {"amount": ask, "unit": "divine"}, "first": at(first), "prices": [{"at": at(first)}, {"at": at(since)}], "mods": [], "stats": ""}
        page = {"read_at": at(0), "items": [listed("old", 9, 60, 30), listed("dearer", 20, 60, 30), listed("cut", 9, 60, 3), listed("new", 9, 3, 3), listed("dear", 150, 40, 40)]}
        with mock.patch.object(pe.sales, "for_sale", lambda: [{**i, "read_at": page["read_at"]} for i in page["items"]]), mock.patch.object(pe.sales, "kind", lambda _: "Amulets"), mock.patch.object(pe.sales, "in_divines", lambda p, *_: float(p.split()[0])):
            got, why = pe.unsold([], [], None, None)
        self.assertEqual([(x["id"], x["hours"], x["likely"]) for x in got], [("dearer", 30, None), ("old", 30, None)])
        self.assertEqual(sum(why.values()), 3)


if __name__ == "__main__":
    unittest.main()
