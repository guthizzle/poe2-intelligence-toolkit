#!/usr/bin/env python3
"""The seller's own listings, with made-up items in an empty private folder.

    python tools/tests/test_my_listings.py

Stdlib only, no network. Nothing is written to the real private folder.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import my_listings as ml  # noqa: E402
import prices  # noqa: E402
import records  # noqa: E402


class FakeBook:
    rows = {}

    def rate(self, unit):
        return {"d": 1.0, "c": 0.05}[unit]  # no exalted rate saved

    def price(self, key):
        return 1000.0


def doc(name, state="listed", price=None, **more) -> str:
    amount, _, unit = (price or "").partition(" ")
    data = {"name": name, "base": "Ancestral Tiara", "text": f"Item Class: Helmets\n{name}\n~ 88% more", "state": state, "count": 1,
            "first": "2026-12-20T10:00:00.000Z", "seen": "2026-12-21T10:00:00.000Z", "prices": [{"at": "x", "text": price}] if price else [],
            "price": {"text": price, "amount": float(amount), "unit": unit} if price else None, **more}
    return json.dumps({"notice": "data", "id": "i" + name.replace(" ", ""), "data": data, "version": 1})


class MyListings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for target, name, new in ((ml.paths, "data_dir", lambda: self.dir / "private"), (prices, "PRICES", self.dir / "private" / "prices"), (ml, "Book", FakeBook), (ml.sold_items, "saved", list),
                                  (ml.money_tab, "write", lambda: None), (ml.price_error, "write", lambda: {"overall": {"n": 0}, "top_old": False}),
                                  (ml.price_page, "write", lambda: {"listings": 0})):
            p = mock.patch.object(target, name, new)
            p.start()
            self.addCleanup(p.stop)
        records.forget()
        self.addCleanup(records.forget)

    def test_each_item_and_each_roll_is_a_row(self):
        text = "Item Class: Rings\nRarity: Rare\nDire Loop\nTopaz Ring\n--------\nItem Level: 80\n--------\n+25% to Lightning Resistance (implicit)\n--------\nAdds 5 to 10 Fire Damage to Attacks\n"
        self.save(doc("Dire Loop", "waiting", text=text, craft=True, base="Topaz Ring"), doc("Off Page", "gone"))
        self.save(doc("Dire Loop", "sold", "4 divine", text=text, craft=True, base="Topaz Ring", sale={"text": "4 divine", "amount": 4, "unit": "divine"}))
        con = records.connect("my-items")
        self.assertEqual(con.execute("select name, state, craft, sale_amount, copied_text from my_item order by name").fetchall(), [("Dire Loop", "sold", 1, 4.0, text), ("Off Page", "gone", None, None, "Item Class: Helmets\nOff Page\n~ 88% more")])
        self.assertEqual(con.execute("select stat, value, value_2 from my_item_roll order by n").fetchall(), [("+#% to Lightning Resistance", 25, None), ("Adds # to # Fire Damage to Attacks", 5, 10)])
        self.assertEqual(records.lost(), [])
        self.assertNotIn("Off Page", self.run_it("show", "--state", "all"))

    def run_it(self, *args) -> str:
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["my_listings.py", *args]), contextlib.redirect_stdout(out):
            ml.main()
        return out.getvalue()

    def save(self, *docs) -> str:
        f = self.dir / "dump.txt"
        f.write_text("\n".join(docs) + "\n", encoding="utf-8")
        return self.run_it("save", str(f))

    def test_lists_dearest_first_in_divines(self):
        self.save(doc("Cheap One", price="40 chaos"), doc("Dear One", price="12 divine", count=2), doc("Bare One"), doc("Odd One", price="5 exalted"))
        out = self.run_it("show")
        self.assertLess(out.index("Dear One"), out.index("Cheap One"))
        self.assertIn("2.00 div", out)
        self.assertIn("asks add up to 26.00 div, without 2 that have no price or no saved rate", out)
        self.assertIn("OLD:", out)

    def test_unseen_and_sold_stay_apart(self):
        self.save(doc("Still Up", price="1 divine"), doc("Not There", "unseen", "2 divine", ended="2026-12-22T10:00:00Z"), doc("Went Fast", "sold", "3 divine", ended="2026-12-21T10:00:00Z"))
        self.assertNotIn("Not There", self.run_it("show"))
        sold = self.run_it("show", "--state", "sold")
        self.assertIn("Went Fast", sold)
        self.assertNotIn("Not There", sold)
        self.assertIn("1.0 days", sold)

    def check(self, at: str, live: str, sold: str = "", columns: str = "price (before) ; base ; item level ; stats ; mods") -> str:
        f = self.dir / f"{at}-sales-and-live.md"
        f.write_text(f"# Read\n\n## Sold: time UTC ; item ; price ; mods\n{sold}\n\n## Live, 9: {columns}\n{live}\n\n## Told\n- 5 divine ; Not A Row ; 1 ; ;\n", encoding="utf-8")
        return self.run_it("check", str(f))

    def page(self) -> dict:
        return json.loads(ml.page_file().read_text(encoding="utf-8"))

    def test_a_check_is_kept_when_the_money_tab_fails(self):
        with mock.patch.object(ml.money_tab, "write", mock.Mock(side_effect=KeyError("feed"))), contextlib.redirect_stderr(io.StringIO()) as err:
            self.check("20261230T1000Z", "- 3 chaos ; Oak Staff ; 80 ; ; a")
        self.assertIn("keeps its old numbers", err.getvalue())
        self.assertEqual(len(self.page()["items"]), 1)

    def test_a_check_is_kept_when_the_margins_of_error_fail(self):
        with mock.patch.object(ml.price_error, "write", mock.Mock(side_effect=SystemExit("too few"))), contextlib.redirect_stderr(io.StringIO()) as err:
            self.check("20261230T1000Z", "- 3 chaos ; Oak Staff ; 80 ; ; a")
        self.assertIn("old margins of error", err.getvalue())
        self.assertEqual(len(self.page()["items"]), 1)

    def test_a_check_is_kept_when_the_prices_cant_be_packed(self):
        with mock.patch.object(ml.price_page, "write", mock.Mock(side_effect=OSError("no net"))), contextlib.redirect_stderr(io.StringIO()) as err:
            self.check("20261230T1000Z", "- 3 chaos ; Oak Staff ; 80 ; ; a")
        self.assertIn("keeps its old prices", err.getvalue())
        self.assertEqual(len(self.page()["items"]), 1)

    def test_an_item_keeps_its_id_and_prices_from_check_to_check(self):
        self.check("20261230T1000Z", "- 30 divine ; 12-29T23:00 ; Oak Staff ; 80 ; +4 to Level of all Skills {S2} | R:A rune", columns="price ; listed since ; base ; item level ; mods")
        out = self.check("20261231T1000Z", "- 25 divine (30 divine) ; Oak Staff ; 80 ; pdps=1 ; +4 to Level of all Skills {S1}\n- 25 divine ; Oak Staff ; 80 ; ; +4 to Level of all Skills")
        first, twin = self.page()["items"]
        self.assertEqual([p["text"] for p in first["prices"]], ["30 divine", "25 divine"])
        self.assertEqual((first["first"], first["price"]["amount"], first["stats"]), ("2026-12-29T23:00Z", 25.0, "pdps=1"))
        self.assertNotEqual(first["id"], twin["id"])
        self.assertIn("2 items on sale and 0 sales", out)

    def test_names_are_kept_once_read(self):
        named = "price ; name ; base ; item level ; stats ; mods"
        self.check("20261230T1000Z", "- 3 chaos ; Dire Rod ; Oak Staff ; 80 ; ; a\n- 2 chaos ; ; Ash Staff ; 80 ; ; b\n- 1 chaos ; - ; Elm Staff ; 80 ;  ; c", columns=named)
        self.assertEqual([(i["name"], i["base"], i["mods"]) for i in self.page()["items"]], [("Dire Rod", "Oak Staff", ["a"]), ("", "Ash Staff", ["b"]), ("", "Elm Staff", ["c"])])
        self.check("20261230T1200Z", "- 3 chaos ; Oak Staff ; 80 ; ; a\n- 9 chaos ; Yew Staff ; 80 ; ; d")
        self.assertEqual([i.get("name") for i in self.page()["items"]], ["Dire Rod", None])
        self.assertIn("Dire Rod Oak Staff", self.run_it("now"))

    def test_a_missing_item_is_not_a_sale_and_a_sale_counts_once(self):
        self.check("20261230T1000Z", "- 3 chaos ; Oak Staff ; 80 ; ; a\n- 2 chaos ; Ash Staff ; 80 ; ; b", "- 09:30 ; Dire Song Elm Staff ; 4 divine ; fractured: x / y | explicit: z")
        out = self.check("20261230T1200Z", "- 3 chaos ; Oak Staff ; 80 ; ; a", "- 12-30T09:30 ; Dire Song Elm Staff ; 4 divine ; fractured: x / y | explicit: z")
        self.assertIn("1 from the last check are no longer listed", out)
        self.assertEqual([(s["item"], s["at"], s["mods"]) for s in self.page()["sold"]], [("Dire Song Elm Staff", "2026-12-30T09:30Z", ["F:x", "F:y", "z"])])

    def test_an_older_check_or_one_without_a_list_changes_nothing(self):
        self.check("20261230T1000Z", "- 3 chaos ; Oak Staff ; 80 ; ; a")
        before = self.page()
        with self.assertRaises(SystemExit):
            self.check("20261229T1000Z", "- 9 chaos ; Oak Staff ; 80 ; ; a")
        with self.assertRaises(SystemExit):
            self.check("20261231T1000Z", "- 9 chaos ; Oak Staff", columns="price ; base")
        self.assertEqual(self.page(), before)

    def test_advice_stands_beside_one_item(self):
        self.check("20261230T1000Z", "- 3 chaos ; Oak Staff ; 80 ; ; a\n- 2 chaos ; Oak Bow ; 80 ; ; b")
        self.run_it("advise", "oak bow", "1 chaos", "--why", "slow", "--after", "2026-12-31T00:00Z")
        self.run_it("advise", "iabc123", "4 divine", "--why", "like ones")
        self.assertIn("ADVICE 1 chaos: slow", self.run_it("now"))
        self.assertEqual(self.page()["advice"]["iabc123"]["price"]["amount"], 4.0)
        for wrong in (("oak", "1 chaos"), ("oak bow", "cheap"), ("oak bow", "2.5 divine")):
            with self.assertRaises(SystemExit):
                self.run_it("advise", *wrong, "--why", "x")

    def test_a_price_moves_by_more_than_a_third_only_on_a_fresh_search_with_the_reason(self):
        import listings
        self.check("20261230T1000Z", "- 9 divine ; Oak Staff ; 80 ; ; a")
        self.run_it("advise", "oak", "7 divine", "--why", "slow")
        ago = lambda h: ml.stamp(ml.datetime.now(ml.timezone.utc) - ml.timedelta(hours=h))  # noqa: E731
        seen = lambda visit, base, h: {"source": f"visit-{visit}", "state": "listed", "time": ago(h), "base": base}  # noqa: E731
        rows = [seen("new", "Oak Staff", 1), seen("old", "Oak Staff", 9), seen("hat", "Oak Hat", 1), {**seen("", "Oak Staff", 2), "source": "browsed"}]
        with mock.patch.object(listings, "saved_rows", lambda: rows), mock.patch.object(ml.sold_items, "kind", lambda b: b.split()[-1]):
            for more in ((), ("--search", "new"), ("--changed", "x"), ("--search", "gone", "--changed", "x"), ("--search", "old", "--changed", "x"), ("--search", "hat", "--changed", "x")):
                with self.assertRaises(SystemExit):
                    self.run_it("advise", "oak", "4 divine", "--why", "asks", *more)
            self.assertEqual(next(iter(self.page()["advice"].values()))["price"]["amount"], 7.0)
            self.run_it("advise", "oak", "4 divine", "--why", "asks", "--search", "new", "--changed", "two like it went up at 4")
            self.assertIn("asks. Changed from 7 divine: two like it went up at 4", self.run_it("now"))
            self.run_it("advise", "oak", "9 divine", "--why", "asks", "--search", "browsed", "--changed", "they went")

    def test_a_dear_rune_in_an_item_has_to_be_part_of_its_price(self):
        book = mock.Mock(rows={"runes/aldur's legacy": {"divine": 220.0}, "runes/iron rune": {"divine": 0.01}})
        self.enterContext(mock.patch("exchange_feed.get_exchange_prices", side_effect=SystemExit("no network")))
        wand, real = ["R:+3 to Level of all Curse Skills", "R:Bonded: 35% increased Mana Regeneration Rate", "50% more Spell Damage"], ml.dear_runes
        self.assertEqual([(d["name"], d["div"]) for d in real("Twisted Wand", wand, book)], [("Legacy of Cursecarver", 220.0)])
        self.assertEqual(real("Twisted Wand", ["+3 to Level of all Curse Skills"], book), [], "its own modifier, not a rune")
        self.assertEqual(real("Maji Talisman", ["R:18% increased Physical Damage"], book), [], "cheap")
        ml.keep_page({"read_at": "2026-12-22T10:00Z", "items": [{"id": "live-1", "name": "Coil", "base": "Twisted Wand", "ilvl": 84, "stats": "", "mods": wand, "first": "2026-12-20T10:00Z",
                      "price": {"text": "9 divine", "amount": 9.0, "unit": "divine"}, "prices": [{"at": "2026-12-20T10:00Z", "text": "9 divine"}]}], "advice": {}, "sold": []})
        with mock.patch.object(ml, "dear_runes", lambda base, mods, _: real(base, mods, book)):
            self.assertIn("HOLDS Legacy of Cursecarver, 220 div alone", self.run_it("now"))
            with self.assertRaisesRegex(SystemExit, "holds Legacy of Cursecarver"):
                self.run_it("advise", "coil", "8 divine", "--why", "like ones ask 8")
            self.run_it("advise", "coil", "8 divine", "--why", "one with the Legacy of Cursecarver asks 9")
        self.assertEqual(self.page()["advice"]["live-1"]["price"]["amount"], 8.0)

    def test_no_advice_goes_below_what_the_owner_takes(self):
        self.check("20261230T1000Z", "- 9 divine ; Oak Staff ; 80 ; ; a\n- 2 chaos ; Oak Bow ; 80 ; ; b")
        cost = {"divine": 8.0}
        self.enterContext(mock.patch("exchange_feed.get_exchange_prices", side_effect=lambda items: {"items": {"Big Rune": cost} if "Big Rune" in items else {}}))
        self.run_it("advise", "staff", "7 divine", "--why", "slow")
        with self.assertRaisesRegex(SystemExit, "no price for"):
            self.run_it("floor", "staff", "No Such Rune", "--said", "x")
        self.assertIn("the lower advice it had is gone", self.run_it("floor", "staff", "Big Rune", "--said", "not less than the rune"))
        with self.assertRaisesRegex(SystemExit, "no less than 8.0 div .*not less than the rune"):
            self.run_it("advise", "staff", "7 divine", "--why", "slow")
        self.run_it("advise", "staff", "8 divine", "--why", "the rune's price")
        self.check("20261230T1300Z", "- 9 divine ; Oak Staff ; 80 ; ; a\n- 2 chaos ; Oak Bow ; 80 ; ; b")
        cost["divine"] = 8.5   # the next check still knows it, at the rune's new price
        self.assertIn("FLOOR Big Rune, 8.5 div now", self.run_it("now"))
        self.run_it("floor", "bow", "1 chaos", "--said", "cheap")
        self.run_it("advise", "bow", "1 chaos", "--why", "slow")

    def test_every_item_for_sale_stands_beside_our_estimate_and_the_like_sales(self):
        mods = ["+100 to maximum Life", "+30% to Fire Resistance", "+32% to Cold Resistance"]
        item = lambda i, base, mods: {"id": i, "name": i, "base": base, "stats": "es=300", "mods": mods, "price": {"text": "40 chaos", "amount": 40.0, "unit": "chaos"}, "first": "2026-12-20T10:00Z",   # noqa: E731
                                      "prices": [{"at": "2026-12-20T10:00Z", "text": "1 divine"}, {"at": "2026-12-22T04:00Z", "text": "40 chaos"}]}
        ml.keep_page({"read_at": "2026-12-22T10:00Z", "items": [item("Gem", "Ruby", []), item("Hat", "Ancestral Tiara", mods)], "advice": {}, "sold": []})
        before = ml.page_file().read_text(encoding="utf-8")
        sale = {"id": "", "base": "Ancestral Tiara", "name": "Old Hat", "mods": mods, "stats": {"es": 300.0}, "corrupted": False, "price": "3 divine", "time": "2026-12-21T08:00Z"}
        said = {"price": {"divine": 5.0, "low": 4.0, "high": 6.0, "confidence": "HIGH"}, "sales": {"divine": 2.5}}
        with mock.patch.object(ml.sold_items, "saved", lambda: [sale]), mock.patch("item_value.value", lambda item, features: said):
            rows = {r["name"]: r for r in ml.get_own_listing_values()}
            printed = self.run_it("values", "hat")
        hat = rows["Hat"]
        self.assertEqual((hat["ask"], hat["ask_div"], hat["hours_at_price"], hat["days_up"]), ("40 chaos", 2.0, 6, 2.0))
        self.assertEqual((hat["estimate"], hat["within_a_day"], hat["like_sold"]), (5.0, 2.5, [{"div": 3.0, "at": "2026-12-21T08:00Z", "name": "Old Hat"}]))
        self.assertEqual((rows["Gem"]["estimate"], bool(rows["Gem"]["not_priced"])), (None, True))
        self.assertIn("3.00 on 2026-12-21", printed)
        self.assertNotIn("Gem", printed)
        self.assertEqual(ml.page_file().read_text(encoding="utf-8"), before)   # it changes nothing

    def test_a_number_names_the_same_item_in_item(self):
        self.save(doc("Still Up", price="1 divine"), doc("Not There", "unseen", "2 divine"))
        number = self.run_it("show").split()[0]
        self.assertEqual(self.run_it("item", number), "Item Class: Helmets\nStill Up\n~ 88% more\n")
        self.assertIn("Not There", self.run_it("item", "not th"))
        with self.assertRaisesRegex(SystemExit, "2 items match"):
            self.run_it("item", "tiara")

    def test_shows_earlier_prices(self):
        self.save(doc("Fell Down", price="9 divine", prices=[{"at": "a", "text": "12 divine"}, {"at": "b", "text": "9 divine"}]))
        self.assertIn("asked before: 12 divine", self.run_it("show"))

    def test_crafts_show_cost_sale_and_what_is_not_confirmed(self):
        money = lambda n: {"text": f"{n} divine", "amount": n, "unit": "divine"}  # noqa: E731
        self.save(doc("Bought One", price="7 divine"), doc("Went Fast", "sold", "45 divine", craft=True, sale=money(29), cost=money(3)),
                  doc("Old News", "check", "70 divine", craft=True), doc("Half Done", "making", craft=True, cost=money(1)))
        out = self.run_it("show", "--crafts")
        self.assertNotIn("Bought One", out)
        self.assertIn("sold for 29 divine, cost 3 divine, profit +26.00 div", out)
        self.assertIn("cost unknown", out)
        self.assertIn("3 items; 1 sales add up to 29.00 div", out)  # an unconfirmed ask is in no total
        self.assertNotIn("Old News", self.run_it("show"))

    def test_refuses_what_is_not_the_list(self):
        for bad, said in (("[1]", "isn't a document"), (json.dumps({"id": "c1", "data": {"started": "x"}}), "isn't a listing")):
            with self.assertRaisesRegex(SystemExit, said):
                self.save(bad)
        with self.assertRaisesRegex(SystemExit, "no list saved yet"):
            self.run_it("show")


if __name__ == "__main__":
    unittest.main()
