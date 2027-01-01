#!/usr/bin/env python3
"""Tests for tools/listings.py on made-up listings. No network, and nothing real is touched.

  python tools/tests/test_listings.py
"""
from __future__ import annotations

import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import listing_value  # noqa: E402
import listings  # noqa: E402
import prices  # noqa: E402
import trade_rows  # noqa: E402

NOW = prices.when("2026-12-22T20:00")
LIFE, ES, RARITY = "+100 to maximum Life", "+90 to maximum Energy Shield", "18% increased Rarity of Items found"
MODS = f"{LIFE} | {ES} | {RARITY}"


def lid(n) -> str:
    return f"{n:0>64}"


def row(n, time="2026-12-22T18:00Z", price="5 divine", state="listed", base="Ancestral Tiara", mods=MODS, search="tiara",
        stats="es=300 corrupted=0", listed="2026-12-22T10:00Z"):
    if state != "listed" and mods == MODS:
        base = mods = stats = ""
    return "\t".join([state, time, search, lid(n), "" if state == "gone" else price, "" if state == "gone" else listed,
                      base, "80" if base else "", stats, mods])


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.addCleanup(setattr, prices, "PRICES", prices.PRICES)
        self.addCleanup(setattr, listings, "now", listings.now)
        self.addCleanup(prices._BACKFILL.clear)
        prices._BACKFILL.clear()
        prices.PRICES = self.dir / "prices"
        listings.now = lambda: NOW
        # Chaos went from 0.10 to 0.05 divines between the two snapshots.
        for day, at, chaos in (("2026-12-21", "2026-12-21T12:00Z", 0.10), ("2026-12-22", "2026-12-22T12:00Z", 0.05)):
            folder = prices.PRICES / day
            folder.mkdir(parents=True)
            (folder / "INDEX.md").write_text(f"captured {at}")
            head = "page name base variant corrupted divine listings volume_divine change_7d_pct".split()
            (folder / "prices.tsv").write_text("\t".join(head) + "\n" + "".join(
                f"currency\t{name}\t\t\t\t{v}\t\t1000\t\n" for name, v in (("Chaos Orb", chaos), ("Exalted Orb", 0.004), ("Mirror of Kalandra", 1000))))

    def run_tool(self, *args) -> str:
        out, old = io.StringIO(), sys.argv
        sys.argv = ["listings.py", *map(str, args)]
        try:
            with contextlib.redirect_stdout(out):
                listings.main([listing_value.commands])
        finally:
            sys.argv = old
        return out.getvalue()

    def add(self, *rows) -> str:
        dump = self.dir / "dump.tsv"
        dump.write_text("# a comment\n" + "\n".join(rows) + "\n", encoding="utf-8")
        return self.run_tool("add", dump, "--source", "R-0001")

    def files(self) -> dict[str, str]:
        return {p.parent.name: p.read_text(encoding="utf-8") for p in prices.PRICES.glob("*/listings.tsv")}


class Finding(Case):
    def test_a_saved_rare_becomes_an_item_with_its_locked_lines_marked(self):
        self.add(row(7, stats="es=300 sockets=2 quality=10 corrupted=0", mods="F:+80 to maximum Life {P2} | 90% increased Energy Shield {P3} | D:+30% to Fire Resistance / +5 to Spirit | C:+20 to Intelligence | I:+1% to Cold Resistance | R:+20 to maximum Mana"))
        self.assertEqual(listings.as_typed(lid(7)).split("\n"), [
            "Rarity: RARE", "Listed 00000000", "Ancestral Tiara", "Item Level: 80", "Quality: 10", "Sockets: S S", "Rune: None", "Rune: None", "Implicits: 1", "+1% to Cold Resistance",
            "{fractured}+80 to maximum Life", "90% increased Energy Shield", "{desecrated}+30% to Fire Resistance", "{desecrated}+5 to Spirit", "{crafted}+20 to Intelligence"])
        self.add(row(8))
        for wrong in ("0000", "9", ""):   # two begin with it, none does, no id
            with self.assertRaises(LookupError):
                listings.as_typed(wrong)

    def test_a_magic_item_counts_as_one_of_its_base(self):
        with mock.patch.object(listings, "bases", lambda: {"Heavy Belt": "belts", "Belt": "belts"}):
            listings.plain_base.cache_clear()
            self.assertEqual([listings.plain_base(n) for n in ("Robust Heavy Belt of the Bear", "Heavy Belt", "Headhunter, Heavy Belt", "Pope's Hat")], ["Heavy Belt", "Heavy Belt", "Headhunter, Heavy Belt", "Pope's Hat"])
        listings.plain_base.cache_clear()

    def test_damage_counts_at_20_quality_and_sanctified_items_can_be_left_out(self):
        self.add(row(1, base="Greatsword", stats="pdps=340 edps=20 quality=0 corrupted=0"), row(2, base="Greatsword", stats="pdps=390 quality=20 corrupted=0 sanctified=1"),
                 row(3, base="Greatsword", stats="pdps=300 quality=0 corrupted=0"))
        found = self.run_tool("find", "greatsword", "--stat", "pdps:380")
        self.assertIn("2 listings", found)
        self.assertIn("pdps=408 edps=20 corrupted=0 dps=428", found)
        self.assertIn("1 listings", self.run_tool("find", "greatsword", "--stat", "pdps:380", "--sanctified", "no"))
        self.assertIn("pdps=390", self.run_tool("find", "greatsword", "--sanctified", "yes"))


class InTheBook(unittest.TestCase):
    def test_a_unique_nobody_saved_still_has_its_price(self):
        when = prices.datetime(2027, 1, 1, tzinfo=prices.timezone.utc)
        row = {"key": "unique-jewels/Megalomaniac", "time": when, "status": "poe.ninja", "listed": "28473"}
        book = mock.Mock(rows={"unique-jewels/megalomaniac": row, "currency/megalomaniac orb": row}, price=lambda k: 0.5596)
        with mock.patch.object(prices, "Book", return_value=book):
            self.assertEqual(listings.in_the_book("Megalomaniac"), ["The price book has Megalomaniac: 0.56 div, the cheapest copy at any roll, 28,473 for sale (poe.ninja, 2027-01-01)"])
            self.assertEqual(listings.in_the_book("Zorg"), [])


class Saving(Case):
    def test_everything_about_a_listing_is_kept(self):
        self.add(row(1, mods="F:+100 to maximum Life {P1} | R:+10% to Fire Resistance"))
        [r] = listings.saved_rows()
        self.assertEqual((r["id"], r["price"], r["league"], r["time"], r["listed"], r["source"]),
                         (lid(1), "5 divine", prices.LEAGUE, "2026-12-22T18:00Z", "2026-12-22T10:00Z", "R-0001"))
        self.assertEqual(r["mods"], "F:+100 to maximum Life {P1} | R:+10% to Fire Resistance")

    def test_the_first_save_creates_the_private_folder(self):
        with mock.patch.object(prices, "PRICES", self.dir / "own" / "prices"):
            self.assertIn("1 rows added", self.add(row(1)))
            self.assertEqual(len(listings.saved_rows()), 1)

    def test_adding_the_same_dump_again_changes_nothing(self):
        self.add(row(1), row(2))
        before = self.files()
        self.assertIn("2 rows were already saved", self.add(row(1), row(2)))
        self.assertEqual(self.files(), before)

    def test_one_listing_in_two_searches_at_one_minute_is_one_row(self):
        self.add(row(1), row(1, search="helmets", stats="es=300 corrupted=0 floor=3"))
        self.assertEqual(len(listings.saved_rows()), 1)

    def test_a_contradiction_stops_the_whole_file(self):
        self.add(row(1))
        before = self.files()
        for other in (row(1, price="6 divine"), row(1, state="gone"), row(1, mods=LIFE)):
            with self.assertRaises(SystemExit):
                self.add(row(2), other)
        self.assertEqual(self.files(), before)

    def test_bad_rows_are_refused(self):
        for bad in (row(1, price="five divine"), row(1, time="today"), row(1).replace(lid(1), "abcdef123456")):
            with self.assertRaises(SystemExit):
                self.add(bad)
        self.assertEqual(self.files(), {})

    def test_a_new_price_is_a_new_row_and_the_old_one_stays(self):
        self.add(row(1, time="2026-12-21T18:00Z"))
        old = self.files()["2026-12-21"]
        self.add(row(1, state="still", price="4 divine"))
        self.assertEqual(self.files()["2026-12-21"], old)
        [i] = listings.history()
        self.assertEqual([o["price"] for o in i["looks"]], ["5 divine", "4 divine"])
        self.assertEqual(listings.saved(None)[0]["div"], 4)

    def test_order_of_adding_does_not_matter(self):
        self.add(row(1, state="gone", time="2026-12-22T19:00Z"))
        self.add(row(1))
        self.assertIsNotNone(listings.saved(None)[0]["gone"])

    def test_a_listing_that_comes_back_is_not_gone(self):
        self.add(row(1), row(1, state="gone", time="2026-12-22T18:30Z"), row(1, state="still", time="2026-12-22T19:00Z"))
        self.assertIsNone(listings.saved(None)[0]["gone"])

    def test_other_leagues_are_left_out(self):
        self.add(row(1))
        path = prices.PRICES / "2026-12-22" / "listings.tsv"
        path.write_text(path.read_text().replace(prices.LEAGUE, "Standard"))
        self.assertEqual(listings.history(), [])

    def test_old_four_column_rechecks_still_load(self):
        self.add(row(1), "\t".join(["still", "2026-12-22T19:00Z", "tiara", lid(1)]))
        self.assertEqual(listings.saved(None)[0]["div"], None)
        self.assertEqual(listings.history()[0]["looks"][0]["div"], 5)


class Identity(Case):
    """Only the listing id makes two looks one listing. Similar or identical items stay separate listings."""

    def test_identical_items_up_together_are_two_listings(self):
        self.add(row(1, price="4 divine"), row(2, price="20 divine"))
        self.assertEqual(len(listings.history()), 2)
        out = self.run_tool("value", "Ancestral Tiara", "--mod", LIFE)
        self.assertIn("2 listings, asks 4.00 to 20.00", out)
        self.assertIn("0 changes on 0 listings", self.run_tool("trends"))

    def test_a_possible_relist_counts_once_but_keeps_both_histories(self):
        self.add(row(1), row(1, state="gone", time="2026-12-22T18:30Z"), row(2, price="4 divine", time="2026-12-22T19:00Z"))
        self.assertEqual(len(listings.history()), 2)
        out = self.run_tool("value", "Ancestral Tiara", "--mod", LIFE)
        self.assertIn("1 listings, asks 4.00 to 4.00", out)
        self.assertIn("may be the same item relisted", out)
        trends = self.run_tool("trends")
        self.assertIn("perhaps relisted", trends)
        self.assertIn("0 changes on 0 listings", trends)

    def test_an_item_changed_under_its_id_is_not_a_price_change(self):
        self.add(row(1), row(1, state="still", time="2026-12-22T19:00Z", price="50 divine", base="Ancestral Tiara", mods=MODS + " | +3 to Level of all Minion Skills"))
        out = self.run_tool("trends")
        self.assertIn("0 changes on 0 listings", out)
        self.assertIn("1 listings had the item itself changed", out)


class Matching(Case):
    target = {"base": "Ancestral Tiara", "mods": MODS.split(" | "), "corrupted": False}

    def kind(self, partial=False, must=(), **changes) -> str:
        cells = dict(zip(listings.COLUMNS, row(1, **changes).split("\t")))
        return listing_value.compare(self.target, cells, partial, list(must))[0]

    def test_strong_needs_the_same_mods_and_close_rolls(self):
        self.assertEqual(self.kind(), "strong")
        self.assertEqual(self.kind(mods=MODS.replace("+100", "+91")), "strong")
        self.assertEqual(self.kind(mods=MODS.replace("+100", "+80")), "approximate")
        self.assertEqual(self.kind(mods=MODS.replace("+100", "+20")), "approximate")

    def test_anything_else_on_the_item_makes_it_approximate(self):
        self.assertEqual(self.kind(mods=MODS + " | +3 to Level of all Minion Skills"), "approximate")
        self.assertEqual(self.kind(base="Sorcerous Tiara"), "approximate")
        self.assertEqual(self.kind(stats="corrupted=1"), "approximate")
        self.assertEqual(self.kind(mods="F:" + MODS), "approximate")

    def test_unlike_items_do_not_match(self):
        self.assertEqual(self.kind(mods=LIFE), "")
        self.assertEqual(self.kind(mods="+30% to Fire Resistance | +30% to Cold Resistance"), "")

    def test_must_is_never_bent(self):
        self.assertEqual(self.kind(mods=MODS.replace("+100", "+80"), must=["maximum Life"]), "")

    def test_runes_enchants_and_implicits_are_not_the_items_own_mods(self):
        self.assertEqual(self.kind(mods=MODS + " | R:+20 to maximum Life | I:+5% to Fire Resistance"), "strong")

    def test_rolls(self):
        self.assertEqual(listings.rolls(["Adds 10 to 20 Fire Damage"]), {"adds # to # fire damage": [15]})
        self.assertEqual(listings.rolls(["C:+10 to maximum Life {S1}", "+20 to maximum Life"]), {"# to maximum life": [30]})
        self.assertEqual(len(listings.rolls(["+10 to maximum Life / +5 to maximum Mana"])), 2)
        self.assertEqual(listing_value.closeness([4], [5]), 0.5)  # +4 and +5 levels are never the same roll
        self.assertEqual(listing_value.closeness([-10], [10]), 0)


class Valuing(Case):
    ITEM = f"""Item Class: Helmets
Rarity: Rare
Doom Crown
Ancestral Tiara
--------
Energy Shield: 300 (augmented)
--------
Item Level: 80
--------
+10% to Fire Resistance (rune)
--------
{{ Prefix Modifier "Virile" (Tier: 1) }}
+100(90-109) to maximum Life
{ES}
{RARITY}
"""

    def value(self, *more, item=None):
        path = self.dir / "item.txt"
        path.write_text(item or self.ITEM, encoding="utf-8")
        return self.run_tool("value", "--item", path, *more)

    def test_ten_close_asks_give_high_confidence(self):
        self.add(*(row(n, price=f"{p} divine") for n, p in enumerate([4, 4, 5, 5, 5, 5, 5, 6, 6, 6])))
        out = self.value()
        self.assertIn("10 listings, asks 4.00 to 6.00 div, median ask 5.00 div", out)
        self.assertIn("MEDIAN ASK 5.00 div, confidence HIGH", out)

    def test_fewer_matches_lower_it(self):
        self.add(*(row(n) for n in range(5)))
        self.assertIn("confidence MEDIUM", self.value())

    def test_three_is_low_and_two_is_no_valuation(self):
        self.add(row(1), row(2))
        self.assertIn("NO VALUATION", self.value())
        self.assertNotIn("MEDIAN ASK", self.value())
        self.add(row(3))
        self.assertIn("confidence LOW", self.value())

    def test_approximate_matches_make_a_low_estimate_at_most(self):
        self.add(*(row(n, base="Sorcerous Tiara") for n in range(40)))
        out = self.value()
        self.assertIn("40 listings", out)
        self.assertNotIn("MEDIAN ASK", out)
        self.assertIn("ESTIMATE 5.00 div, confidence LOW", out)

    def test_wide_old_or_cut_off_asks_are_low(self):
        self.add(*(row(n, price=f"{p} divine") for n, p in enumerate([1, 1, 1, 2, 4, 6, 8, 10, 20, 20])))
        self.assertIn("confidence LOW", self.value())

    def test_old(self):
        self.add(*(row(n, time="2026-12-20T18:00Z") for n in range(12)))
        self.assertIn("over 24 hours old", self.value())
        self.assertIn("confidence LOW", self.value())
        self.assertIn("NO VALUATION", self.value("--max-age", 12))

    def test_price_limits_of_the_search(self):
        self.add(*(row(n, stats="corrupted=0 floor=4") for n in range(12)))
        self.assertIn("lowest price close to these asks", self.value())
        self.assertIn("confidence LOW", self.value())

    def test_a_far_price_limit_is_harmless(self):
        self.add(*(row(n, stats="corrupted=0 floor=1") for n in range(12)))
        self.assertIn("confidence HIGH", self.value())

    def test_a_cut_off_search_prices_only_the_weakest(self):
        self.add(*(row(n, stats="corrupted=0 cheapest=1 slice=1487") for n in range(12)))
        self.assertIn("CHEAPEST SLICE ONLY: a search here found 1487", self.value())
        self.assertIn("confidence LOW", self.value())

    def test_browsed_listings_show_where_their_search_was_cut(self):
        def look(*prices):
            return [{"state": "listed", "source": "browsed", "price": f"{p} divine", "stats": "corrupted=0"} for p in prices]
        def marks(rows):
            return [r["stats"].replace("corrupted=0", "").strip() for r in listings.mark_cut(rows)]
        self.assertEqual(marks(look(*[200] * 15)), ["floor=200"] * 15)
        self.assertEqual(marks(look(*[200] * 14)), [""] * 14)
        self.assertEqual(marks(look(*range(1, 51))), ["slice=50"] * 50)
        self.assertEqual(marks(look(*range(1, 50))), [""] * 49)  # under a page: the search showed all it found
        self.assertEqual(marks(look(*range(1, 51), 3, 4)), ["slice=50"] * 50 + [""] * 2)
        other = [{**r, "source": "visit-1"} for r in look(*[200] * 15)]
        self.assertEqual(marks(other), [""] * 15)

    def test_a_visit_that_read_less_than_it_found_says_so(self):
        kept = {"id": lid(1), "listing": {"indexed": "2026-12-22T10:00:00Z", "price": {"amount": 5, "currency": "divine"}},
                "item": {"baseType": "Ancestral Tiara", "ilvl": 80, "explicitMods": [LIFE]}}
        first = ("2026-12-22T17:00Z", [kept])
        cut = trade_rows.dump("tiara", {"sort": {"price": "asc"}}, 30, first, [])
        self.assertIn("slice=30", cut)
        self.assertIn("CHEAPEST SLICE ONLY", cut)
        for query, total in (({"sort": {"price": "asc"}}, 1), ({"sort": {"indexed": "desc"}}, 30)):
            self.assertNotIn("slice", trade_rows.dump("tiara", query, total, first, []).lower())

    def test_named_mods_only_is_medium_at_most(self):
        self.add(*(row(n) for n in range(12)))
        self.assertIn("confidence MEDIUM", self.run_tool("value", "Ancestral Tiara", "--mod", LIFE))

    def test_a_price_that_cannot_be_converted_is_counted_not_hidden(self):
        self.add(row(1), row(2, price="3 annul"), row(3, price=""))
        self.assertIn("2 alike had no price", self.value())

    def test_an_unknown_mod_must_match_too_and_is_reported(self):
        self.add(*(row(n) for n in range(12)))
        out = self.value(item=self.ITEM + "+7 to Imaginary Things\n")
        self.assertIn("not in the trade site's list: +7 to Imaginary Things", out)
        self.assertIn("NO VALUATION", out)

    def test_copied_text_without_mods_is_left_out(self):
        self.assertIn("left out, as it doesn't read like a mod: Some words", self.value(item=self.ITEM + "--------\nSome words\n"))

    def test_copied_item(self):
        item, _ = listings.read_item(self.ITEM + "--------\nCorrupted\n")
        self.assertEqual(item, {"base": "Ancestral Tiara", "corrupted": True, "sanctified": False,
                                "mods": ["R:+10% to Fire Resistance", LIFE, ES, RARITY]})
        plain, _ = listings.read_item(self.ITEM.replace(ES, ES + " (fractured)"))
        self.assertIn("F:" + ES, plain["mods"])

    def test_old_asks_use_the_rate_of_their_time(self):
        self.add(row(1, time="2026-12-21T12:00Z", price="100 chaos"), row(2, price="100 chaos"))
        self.assertEqual(sorted(i["div"] for i in listings.saved(None)), [5, 10])


class Nearest(Case):
    STAFF = """Item Class: Quarterstaves
Rarity: Rare
Doom Pole
Dreaming Quarterstaff
--------
Quality: +20% (augmented)
Physical Damage: 400-600 (augmented)
Fire Damage: 50-150 (fire)
Attacks per Second: 1.50 (augmented)
--------
Item Level: 81
--------
{ Prefix Modifier "Cruel" (Tier: 3) }
150(135-154)% increased Physical Damage
{ Prefix Modifier "Cremating" (Tier: 2) }
Adds 50 to 150 Fire Damage
{ Suffix Modifier "of Battle" (Tier: 2) }
+4 to Level of all Melee Skills
{ Crafted Suffix Modifier "of Infamy" (Tier: 2) }
25(23-25)% increased Attack Speed
"""

    def staff(self, n, price, level="+4 to Level of all Melee Skills", pdps=750, quality=20):
        return row(n, base="Dreaming Quarterstaff", price=f"{price} divine", stats=f"pdps={pdps} edps=150 quality={quality} corrupted=0",
                   mods=f"{n + 100}% increased Physical Damage | Adds 40 to 160 Fire Damage | {level} | C:25% increased Attack Speed")

    def value(self, *more):
        path = self.dir / "item.txt"
        path.write_text(self.STAFF, encoding="utf-8")
        return self.run_tool("value", "--item", path, *more)

    def test_a_missing_key_line_is_no_valuation_and_names_the_search(self):
        self.add(*(self.staff(n, 30, "+3 to Level of all Attack Skills") for n in range(20)))
        out = self.value("--spec", self.dir / "spec.json")
        self.assertIn("NO SAVED LISTING HAS: # to level of all melee skills", out)
        self.assertIn("NO VALUATION", out)
        self.assertNotIn("ESTIMATE", out)
        [spec] = listings.json.loads((self.dir / "spec.json").read_text(encoding="utf-8"))
        self.assertEqual(spec["mods"], ["+4 to Level of all Melee Skills :: 4:"])
        self.assertEqual(spec["filters"], ["dps=720:"])
        self.assertTrue(listings.query(spec))

    def test_a_search_finds_what_is_priced_in_any_currency(self):
        price = lambda each: listings.query({"id": "x", "category": "belt", "mods": [], "min_div": 3, "max_div": 60}) ["query"]["filters"]["trade_filters"]["filters"]["price"] if not setattr(Book, "each", each) else None  # noqa: E731
        Book = type("Book", (), {"price": lambda self, key: self.each})
        with mock.patch.object(listings.prices, "Book", Book):
            self.assertEqual(price(0.003), {"min": 1000, "max": 20000}, "no currency named: the site counts every price in exalted")
            self.assertEqual(price(None), {"option": "divine", "min": 3, "max": 60})

    def test_true_matches_price_it_whatever_the_others_ask(self):
        self.add(*(self.staff(n, 30, "+3 to Level of all Attack Skills") for n in range(20)), *(self.staff(n, 200) for n in range(20, 24)))
        out = self.value()
        self.assertIn("this item: 900 DPS", out)
        self.assertIn("ESTIMATE 200.00 div, confidence LOW", out)

    def test_another_level_is_not_a_match_but_two_better_items_cap_the_price(self):
        self.add(*(self.staff(n, 200) for n in range(3)), self.staff(9, 120, "+5 to Level of all Melee Skills"))
        self.assertIn("cheapest that is at least as good: 120.00 div", self.value())
        self.assertIn("ESTIMATE 200.00 div", self.value())  # one bargain isn't the market
        self.add(self.staff(8, 130, "+5 to Level of all Melee Skills"))
        self.assertIn("ESTIMATE 130.00 div", self.value())

    def test_damage_is_compared_at_full_quality(self):
        self.add(*(self.staff(n, 200, pdps=625, quality=0) for n in range(3)))
        self.assertIn("  900 DPS  Dreaming", self.value())

    def test_backtest(self):
        self.add(*(self.staff(n, 100 + n) for n in range(6)))
        self.assertIn("6 priced, off by 1.0", self.run_tool("backtest"))


class Trends(Case):
    def test_repriced(self):
        self.add(row(1), row(2), row(1, state="still", time="2026-12-22T19:00Z", price="4 divine"), row(2, state="still", time="2026-12-22T19:00Z"))
        out = self.run_tool("trends")
        self.assertIn("5 divine to 4 divine (-20%)", out)
        self.assertIn("1 changes on 1 listings: 0 up, 1 down", out)

    def test_a_currency_move_is_not_a_price_change(self):
        self.add(row(1, time="2026-12-21T12:00Z", price="100 chaos"), row(1, state="still", price="100 chaos"))
        self.assertIn("0 changes on 0 listings", self.run_tool("trends"))

    def test_gone_is_never_called_sold(self):
        self.add(*(row(n) for n in range(3)), row(1, state="gone", time="2026-12-22T19:00Z"))
        trends, find = self.run_tool("trends"), self.run_tool("find", "tiara")
        self.assertIn("last asked 5 divine, left between 22 Dec 18:00 and 22 Dec 19:00", trends)
        self.assertIn("1 of 1 listings looked at again", trends)
        self.assertIn("unknown", trends)
        self.assertIn("sold or not is unknown", find)

    def runs(self, new, n=12, stats="corrupted=0"):
        self.add(*(row(i, price=f"{10 + i % 3} divine", time="2026-12-21T18:00Z") for i in range(n)))
        self.add(*(row(100 + i, price=f"{new + i % 3} divine", stats=stats) for i in range(n)))
        return self.run_tool("trends")

    def test_market_movement_is_an_estimate_beside_no_observed_change(self):
        out = self.runs(20)
        self.assertIn("ESTIMATED MARKET MOVEMENT", out)
        self.assertIn("+91% (median ask 11.00 to 21.00 div, 12 and 12 listings)", out)
        self.assertIn("0 changes on 0 listings", out)

    def test_no_estimate_from_few_listings_or_other_limits(self):
        self.assertIn("no estimate, 5 and 5 listings", self.runs(20, n=5))

    def test_other_limits(self):
        self.assertIn("different price limits", self.runs(20, stats="corrupted=0 floor=15"))

    def test_small_moves_are_noise(self):
        self.assertIn("no clear movement", self.runs(10))


class Imported(Case):
    """What the trade service saves goes through `add` unchanged."""

    def test_sample_recheck_and_add(self):
        def kept(n, price, **item):
            return {"id": lid(n), "listing": {"indexed": "2026-12-22T10:00:00Z", "price": {"amount": price, "currency": "divine"}},
                    "item": {"baseType": "Ancestral Tiara", "ilvl": 80, "corrupted": n == 2, "explicitMods": [LIFE, ES],
                             "fracturedMods": [{"description": "18% increased Rarity\nof Items found", "tier": "S2"}], **item}}
        query = {"query": {"filters": {"trade_filters": {"filters": {"price": {"min": 3}}}}}}
        first = ("2026-12-22T17:00Z", [kept(n, 5) for n in (1, 2, 3)])
        again = [("2026-12-22T18:00Z", [lid(1), lid(2), lid(3)], [kept(1, 4), kept(2, 5)])]
        dump = self.dir / "a.tsv"
        for looks in ([], again):
            dump.write_text(trade_rows.dump("tiara", query, 3, first, looks), encoding="utf-8")
            said = self.run_tool("add", dump, "--source", "R-0001")
        self.assertIn("3 rows were already saved", said)
        one, two, three = listings.history()
        self.assertEqual(one["mods"], f"F:18% increased Rarity / of Items found {{S2}} | {LIFE} | {ES}")
        self.assertEqual(one["stats"], "corrupted=0 floor=3")
        self.assertEqual([o["price"] for o in one["looks"]], ["5 divine", "4 divine"])
        self.assertEqual(listings.stats_of(two)["corrupted"], 1)
        marks = lambda mods: listings.corruption_seen({"mods": mods, "stats": "es=5 corrupted=0 floor=3"})["stats"]  # noqa: E731
        self.assertEqual(marks(f"{LIFE} | E:27% increased Mana Regeneration Rate"), "es=5 corrupted=1 floor=3")
        self.assertEqual(marks(f"{LIFE} | E:Allocates Honed Blade"), "es=5 corrupted=0 floor=3")
        self.assertEqual([o["state"] for o in three["looks"]], ["listed", "gone"])



ITEM = """Item Class: Helmets
Rarity: Rare
Made Up
Ancestral Tiara
--------
Quality: +20% (augmented)
Energy Shield: 300 (augmented)
--------
Item Level: 81
--------
+100 to maximum Life
18% increased Rarity of Items found
--------
Corrupted
"""


class ReadByAPerson(Case):
    def test_a_copied_item_is_saved_with_its_modifiers_and_says_who_read_it(self):
        file = self.dir / "item.txt"
        file.write_text(ITEM, encoding="utf-8")
        with mock.patch("prices.own_ids", return_value=set()):
            for _ in range(2):   # read twice in the same minute, it is saved once
                self.assertIn("read by a person", self.run_tool("seen", file, "14 divine"))
            found, = listings.saved(None)
        self.assertEqual((found["base"], found["ilvl"], found["div"], found["mods"]), ("Ancestral Tiara", "81", 14.0, f"{LIFE} | {RARITY}"))
        self.assertEqual(listings.stats_of(found), {"quality": 20, "es": 300, "corrupted": 1})
        self.assertEqual({r["source"] for r in listings.saved_rows()}, {"read by a person"})

    def test_without_a_price_nothing_is_saved(self):
        with self.assertRaisesRegex(ValueError, "isn't|is not|no price"):
            listings.add_seen_listing(ITEM, "about 14")
        self.assertEqual(listings.saved_rows(), [])


if __name__ == "__main__":
    unittest.main()
