"""Tests for the upgrade ranking in tools/ledger.py: python3 tools/tests/test_ledger_value.py"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ledger  # noqa: E402
import prices  # noqa: E402
import records  # noqa: E402
from own_data import needs  # noqa: E402

HEAD = "page\tname\tbase\tvariant\tcorrupted\tdivine\n"
PRICES = HEAD + "".join("\t".join(r) + "\n" for r in [
    ("unique-armours", "The Vertex", "Runemastered Tribal Mask", "", "", "14.0"),
    ("unique-armours", "The Vertex", "Tribal Mask", "", "", "7.53"),
    ("unique-jewels", "Prism of Belief", "Diamond", "", "1", "0.00336"),
    ("unique-accessories", "Andvarius", "Gold Ring", "", "", "0.1455"),
    ("idols", "Rabbit Idol", "", "", "", "0.763"),
    ("unique-armours", "Unpriced", "Hat", "", "", ""),
])
VERTEX = {"page": "unique-armours", "name": "The Vertex"}


class Value(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(records.forget)  # Windows can't delete an open database
        self.root = Path(tmp.name)
        for day, text in (("2026-12-21", PRICES.replace("7.53", "8.53")), ("2026-12-22T1440", PRICES)):
            (self.root / day).mkdir()
            (self.root / day / "prices.tsv").write_text(text, encoding="utf-8")
        (self.root / "backfill").mkdir()

    def value(self, *changes, **kw):
        rows = [{"id": f"SP-{n:04d}", "date": "2026-12-22", "build": "b", "slot": "s",
                 "delta": {"dps_pct": 10}, **c} for n, c in enumerate(changes, 1)]
        path = self.root / "stat-prices.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        with mock.patch.object(prices, "PRICES", self.root), mock.patch.object(ledger, "DIR", self.root), \
                mock.patch.dict(os.environ, POE2_DATA_DIR=str(self.root / "own")):
            return ledger.value(**kw)

    def one(self, change, key=None, **extra):
        return self.value({"change": change, **({"price_key": key} if key else {}), **extra})[0]

    def test_a_corrected_row_stands_in_for_the_old_one(self):
        """T-ledger-correct-pv-0007-flameblast-stages-are-count."""
        with mock.patch.dict(os.environ, POE2_DATA_DIR=str(self.root / "own")):
            was = ledger.rows("predictions")[0]
            new = ledger.correct(was["id"], {"correction": "The tool counts it now", "by": "test"})
            self.assertEqual((new["corrects"], new["skill"]), (was["id"], was["skill"]))
            now, saved = ({r["id"] for r in ledger.rows("predictions", old=old)} for old in (False, True))
            self.assertEqual((was["id"] in saved - now, new["id"] in now), (True, True))
            self.assertIn("The tool counts it now", str(ledger.corrections(was["mechanic"])))
            for ident, change in ((was["id"], {"unit": "x"}), (new["id"], {"by": "test"}), (new["id"], {"id": "PV-1"}), ("PV-9999", {"unit": "x"})):
                with self.subTest(ident=ident, change=change), self.assertRaises(SystemExit):
                    ledger.correct(ident, change)

    def test_plain_unique_uses_its_cheapest_base_in_the_newest_snapshot(self):
        x = self.one("The Vertex (helmet)", VERTEX)
        self.assertEqual((x["divine"], x["price_source"]), (7.53, "data/prices/2026-12-22T1440 (Tribal Mask)"))
        self.assertEqual(x["dps_pct_per_divine"], 1.33)

    def test_named_base_is_used_and_never_swapped_for_another(self):
        self.assertEqual(self.one("The Vertex", VERTEX | {"base": "Runemastered Tribal Mask"})["divine"], 14.0)
        self.assertIsNone(self.one("The Vertex", VERTEX | {"base": "Iron Hat"})["divine"])

    def test_corruption_is_respected_when_named(self):
        key = {"page": "unique-jewels", "name": "Prism of Belief"}
        self.assertEqual(self.one("Prism of Belief", key | {"corrupted": 1})["divine"], 0.00336)
        self.assertIsNone(self.one("Prism of Belief", key | {"corrupted": ""})["divine"])

    def test_price_given_for_the_roll_wins(self):
        x = self.one("The Vertex +5 instead of a crown (about 100 div for this roll, the owner; +6 120)", VERTEX)
        self.assertEqual(x["divine"], 100)
        self.assertIn("given for this roll", x["price_source"])
        self.assertEqual(self.one("The Vertex +5", VERTEX, price={"divine": 90, "source": "R-1"})["divine"], 90)

    def test_roll_without_a_price_has_no_rank_and_says_why(self):
        for change in ("The Vertex with +5 instead of +3 curse levels", "The Vertex (+5 curse levels)",
                       "Greater Arcana on The Vertex"):
            x = self.one(change, VERTEX)
            self.assertIsNone(x["divine"], change)
            self.assertIsNone(x["dps_pct_per_divine"], change)
            self.assertIn("exact roll", x["price_source"])

    def test_what_it_replaces_is_not_a_version(self):
        self.assertEqual(self.one("The Vertex instead of a +2 rare helmet", VERTEX)["divine"], 7.53)

    def test_items_without_rolls_and_missing_prices(self):
        self.assertEqual(self.one("Rabbit Idol in the body armour", {"page": "idols", "name": "Rabbit Idol"})["divine"], 0.763)
        self.assertIn("not in data/prices", self.one("Unpriced", {"page": "unique-armours", "name": "Unpriced"})["price_source"])

    def test_the_saved_roll_decides_and_is_shown(self):
        x = self.one("The Vertex", VERTEX, roll="+5 to Level of all Curse Skills")
        self.assertIsNone(x["divine"])
        self.assertEqual(x["roll"], "+5 to Level of all Curse Skills")
        self.assertEqual(self.one("The Vertex +5 curse", VERTEX, roll="any")["divine"], 7.53)
        self.assertEqual(self.one("The Vertex", VERTEX, roll="+5", price={"divine": 90, "source": "R-1"})["divine"], 90)

    def test_a_new_row_needs_its_roll_and_an_old_one_does_not(self):
        row = {"id": "SP-0007", "date": "2026-12-23", "game_version": "1.0.0c", "build": "b", "evidence": ["R-0001"], "confidence": "likely",
               "by": "test", "change": "x", "slot": "ring", "delta": {"dps_pct": 1}, "price": {"divine": 1, "source": "test"}}
        self.assertIn("missing 'roll'", " ".join(ledger.row_problems("stat-prices", row)))
        self.assertIn("missing 'roll'", " ".join(ledger.row_problems("stat-prices", {**row, "roll": " "})))
        for good in ({"roll": "any"}, {"roll": "+3"}, {"id": "SP-0006"}):
            self.assertEqual(ledger.row_problems("stat-prices", {**row, **good}), [])

    def test_order_puts_unranked_last(self):
        got = self.value({"change": "The Vertex +5", "price_key": VERTEX},
                         {"change": "dear", "price": {"divine": 50}}, {"change": "cheap", "price": {"divine": 5}})
        self.assertEqual([x["change"] for x in got], ["cheap", "dear", "The Vertex +5"])
        self.assertEqual(self.value({"change": "x", "price": {"divine": 5}}, build="other"), [])

    @needs("records", "prices")
    def test_the_saved_toad_upgrades(self):
        """The two rows that were wrong: 27 div ranked as 0.003, and about 100 div as 14."""
        got = {x["id"]: x["divine"] for x in ledger.value("toad-stormweaver")}
        self.assertEqual((got["SP-0005"], got["SP-0006"]), (27, 100))
        self.assertIsNone(got["SP-0004"])


if __name__ == "__main__":
    unittest.main()
