#!/usr/bin/env python3
"""Asking prices and market reports from the linked tables (tools/asking_prices.py, tools/market_report.py), on a made-up game and market.
Run: python tools/tests/test_asking_prices.py"""
from __future__ import annotations

import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import small_game  # noqa: E402
from small_game import listing  # noqa: E402
from test_records import Folder  # noqa: E402

import asking_prices as asking  # noqa: E402
import market_report  # noqa: E402
import records  # noqa: E402

ago = lambda days: (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%MZ")   # noqa: E731
LIFE, SPEED = "+15 to maximum Life {P2}", "15% increased Attack Speed {S1}"
OLD, NEW = ago(2), ago(1)


class Market(Folder):
    def setUp(self) -> None:
        super().setUp()
        small_game.play(self)
        asking._rates.cache_clear()

    def prices(self, *args, **more) -> list[float]:
        return [r["div"] for r in asking.asking_prices(*args, **more)["asks"]]


class Asks(Market):
    def test_base_and_modifiers_narrow_it_down(self):
        small_game.listings(self.folder, listing(NEW, "a", "4 divine", "Oak Stick", f"{LIFE} | {SPEED}"), listing(NEW, "b", "2 divine", "Oak Stick", LIFE), listing(NEW, "c", "1 divine", "Tin Ring", LIFE))
        self.assertEqual(self.prices("Oak Stick"), [2, 4])
        self.assertEqual(self.prices("B/stick", ["increased Attack Speed:15"]), [4])
        self.assertEqual(self.prices("Oak Stick", ["increased Attack Speed:16"]), [])
        self.assertEqual(self.prices("Oak Stick", ["#% increased Attack Speed:15"]), [4], "a # stands for any number")
        self.assertEqual(self.prices("Oak Stick", ["+15 to maximum Life"]), [2, 4])
        self.assertEqual(self.prices("Oak Stick", ["Life2", "Speed1"]), [4])

    def test_a_listing_counts_once_as_last_seen_and_a_gone_one_is_no_sale(self):
        small_game.listings(self.folder, listing(OLD, "a", "9 divine", "Oak Stick", LIFE), listing(NEW, "a", "4 divine", "Oak Stick", LIFE), listing(OLD, "b", "2 divine", "Oak Stick", LIFE),
                            listing(NEW, "b", "", "Oak Stick", LIFE, state="gone"), listing(NEW, "c", "7 pearls", "Oak Stick", LIFE), listing(ago(30), "d", "1 divine", "Oak Stick", LIFE))
        found = asking.asking_prices("Oak Stick")
        self.assertEqual(([r["div"] for r in found["asks"]], found["gone"], found["unpriced"], found["oldest"], found["newest"], found["cheapest_only"]), ([4], 1, 1, NEW, NEW, 1))
        self.assertEqual(self.prices("Oak Stick", days=60), [1, 4])

    def test_every_base_of_a_kind_of_item_together(self):
        small_game.listings(self.folder, listing(NEW, "a", "4 divine", "Oak Stick", LIFE), listing(NEW, "b", "2 divine", "Tin Ring", LIFE), listing(NEW, "c", "3 divine", "Twin Belt", LIFE))
        self.assertEqual([(r["div"], r["base"]) for r in asking.asking_prices(slot="rings")["asks"]], [(2, "Tin Ring")])
        self.assertEqual(self.prices(slot="Belt"), [3], "a name two bases share is still that kind of item")
        with self.assertRaisesRegex(asking.Unknown, "Bow, Ring"):
            asking.asking_prices(slot="Hat")

    def test_an_item_put_up_again_counts_once_as_last_seen(self):
        three = f"{LIFE} | {SPEED} | 5% increased Physical Damage"
        small_game.listings(self.folder, listing(OLD, "a", "9 divine", "Oak Stick", three), listing(NEW, "again", "4 divine", "Oak Stick", three), listing(NEW, "other", "5 divine", "Oak Stick", LIFE), listing(NEW, "alike", "6 divine", "Oak Stick", LIFE))
        found = asking.asking_prices("Oak Stick")
        self.assertEqual(([r["div"] for r in found["asks"]], found["listed_again"]), ([4, 5, 6], 1), "one line alike says nothing")

    def test_own_sales_with_the_same_lines_stand_beside_the_asks(self):
        small_game.sale(self.folder, "x", NEW, 20, "Oak Stick", ["+15 to maximum Life"])
        small_game.sale(self.folder, "y", NEW, 1, "Oak Stick", ["15% increased Attack Speed"])
        self.assertEqual([r["div"] for r in asking.asking_prices("Oak Stick", ["maximum Life:15"])["own_sales"]], [20])

    def test_own_listings_and_uniques_stay_out(self):
        small_game.listings(self.folder, *(listing(NEW, i, "4 divine", base, LIFE) for i, base in (("mine", "Oak Stick"), ("unique", "Old Faithful, Oak Stick"), ("other", "Oak Stick"))))
        (self.folder / "sales").mkdir()
        (self.folder / "sales/own-looks.json").write_text(json.dumps({"mine": {"base": "Oak Stick", "first": NEW, "seen": NEW}}), encoding="utf-8")
        self.assertEqual(asking.asking_prices("Oak Stick")["listings"], 1)

    def test_a_name_two_bases_share_is_answered_and_said(self):
        small_game.listings(self.folder, listing(NEW, "a", "4 divine", "Twin Belt", ""))
        found = asking.asking_prices("Twin Belt")
        self.assertEqual((found["listings"], found["same_name"]), (1, 1))

    def test_an_unknown_base_or_craft_is_said(self):
        with self.assertRaisesRegex(asking.Unknown, "Close: Oak Stick"):
            asking.asking_prices("Oak Stic")
        with self.assertRaises(asking.Unknown):
            asking.craft_asking_prices("nothing")

    def test_a_craft_looks_up_what_it_sells(self):
        import craft
        small_game.listings(self.folder, listing(NEW, "a", "4 divine", "Oak Stick", f"{LIFE} | {SPEED}"), listing(NEW, "b", "2 divine", "Oak Stick", LIFE))
        craft.save([small_game.craft_run("stick--magic", NEW, [("+15 to maximum Life", ""), (SPEED[:-5], "#% increased attack speed, 12 or more")])])
        self.assertEqual(records.connect("craft-runs").execute("select base_id from craft_run").fetchall(), [("B/stick",)])
        found, = asking.craft_asking_prices("stick--magic")
        self.assertEqual(([r["div"] for r in found["asks"]], found["counted"]), ([4], 7))

    def test_the_lookup_reads_through_the_indexes(self):
        small_game.listings(self.folder, listing(NEW, "a", "4 divine", "Oak Stick", LIFE))
        where, args = asking.at_base("Oak Stick", ["B/stick"])
        plan = [r[3] for r in records.connect("listings").execute(f"explain query plan select 1 from listing_seen s where {where}", args)]
        self.assertFalse([p for p in plan if p.startswith("SCAN s")], plan)


class Reports(Market):
    def setUp(self) -> None:
        super().setUp()
        small_game.listings(self.folder, *(listing(NEW, f"with{n}", f"{x} divine", "Oak Stick", f"{LIFE} | {SPEED}") for n, x in enumerate((8, 10, 12))),
                            *(listing(NEW, f"without{n}", f"{x} divine", "Oak Stick", LIFE) for n, x in enumerate((1, 2, 4))))
        small_game.sale(self.folder, "s1", "2026-12-20T10:00:00+00:00", 6, "Oak Stick", ["+15 to maximum Life", "15% increased Attack Speed"])

    def test_a_modifier_against_listings_without_it_in_the_same_search(self):
        speed, life = market_report.modifier_values("Oak Stick")
        self.assertEqual((speed["ids"], speed["listings"], speed["second"], speed["middle"], speed["compared_in"], speed["cheapest_only"], speed["newest"]), (["Speed"], 3, 10, 10, 1, 3, NEW))
        self.assertAlmostEqual(speed["times"], 5)                      # 10 in the middle against 2
        self.assertEqual((life["listings"], life["times"]), (6, None))    # everything has it: nothing to compare with
        self.assertEqual((speed["sold"], speed["sold_middle"]), (1, 6))      # sales stand apart

    def test_combinations_and_bases(self):
        both, = market_report.combination_values("Oak Stick", 2, tiers=True)
        self.assertEqual((both["ids"], both["listings"]), (["Life2", "Speed1"], 3))
        stick, = market_report.base_values(["increased Attack Speed:15"])
        self.assertEqual((stick["base"], stick["listings"], stick["sold"]), ("Oak Stick", 3, 1))
        self.assertAlmostEqual(stick["times"], 5)
        self.assertEqual(market_report.base_values(["increased Attack Speed:99"]), [])

    def test_every_tier_is_shown_also_one_without_a_listing(self):
        with mock.patch.object(market_report, "_good", lambda pool, text: "Attack Speed" in text):
            best, low = market_report.tier_values("Oak Stick", "maximum life")
            speed, = market_report.tier_values("sticks", "Attack Speed")
        self.assertEqual((best["id"], best["tier"], best["listings"], best["alone"]["second"], best["newest"]), ("Life1", 1, 0, None, None))
        self.assertEqual((low["id"], low["tier"], low["listings"], low["newest"]), ("Life2", 2, 6, NEW))
        self.assertEqual((low["alone"], low["beside"]), ({"listings": 3, "second": 2}, {"listings": 3, "second": 10}))   # beside a good attack speed it asks more
        self.assertEqual((speed["alone"]["listings"], speed["beside"]["listings"], speed["sold"], speed["sold_middle"]), (3, 0, 1, 6))

    def test_every_modifier_of_a_source_has_its_affix_name_and_asks(self):
        small_game.db.game().execute("update modifier set affix = 'of Haste' where id = 'Taint1'")
        small_game.listings(self.folder, *(listing(NEW, f"taint{n}", f"{x} divine", "Oak Stick", f"{LIFE} | E:+1 to Level of all Sticks") for n, x in enumerate((20, 30, 40))),
                            *(listing(NEW, f"clean{n}", f"{x} divine", "Oak Stick", LIFE) for n, x in enumerate((5, 6, 7))), name="prices/2026-12-21/listings.tsv")
        row, = market_report.source_values("corrupted")
        self.assertEqual((row["id"], row["affix"], row["listings"], row["second"], row["sold"]), ("Taint1", "of Haste", 3, 30, 0))
        self.assertAlmostEqual(row["times"], 30 / 6)     # 30 in the middle against 6
        bone, = market_report.source_values("desecrated")
        self.assertEqual((bone["id"], bone["listings"], bone["on"]), ("Bone1", 0, None), "one nobody lists is still named")
        with self.assertRaises(asking.Unknown):
            market_report.source_values("luck")


class Turnover(Market):
    def looks(self, at: str, asks: dict[str, str], stats: str = "cheapest=1") -> list[str]:
        return [listing(at, i, ask, "Oak Stick", LIFE, stats=stats) for i, ask in asks.items()]

    def test_only_what_the_later_run_would_have_shown_can_be_gone(self):
        import listings
        early, late = ago(2), ago(1)
        small_game.listings(self.folder, *self.looks(early, {"a": "1 divine", "b": "2 divine", "c": "3 divine", "d": "9 divine", "e": "1 divine"}), *self.looks(late, {"a": "1 divine", "c": "4 divine", "f": "5 divine"}),
                            listing(late, "e", "8 divine", "Oak Stick", LIFE, search="another"))
        found, = listings.get_listing_turnover("s1")
        # b is gone; d asks more than the later run read, so nobody knows; e was seen elsewhere at another price
        self.assertEqual((found["watched"], found["still_up"], found["gone"], found["gone_asks"], found["repriced"], found["new"], found["hours"]), (4, 3, 1, [2], 1, 1, 24))

    def test_runs_with_other_price_limits_are_no_two_looks(self):
        import listings
        small_game.listings(self.folder, *self.looks(OLD, {"a": "1 divine"}), *self.looks(NEW, {"b": "5 divine"}, "cheapest=1 floor=3"))
        self.assertEqual(listings.get_listing_turnover(), [])


if __name__ == "__main__":
    unittest.main()
