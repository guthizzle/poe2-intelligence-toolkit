#!/usr/bin/env python3
"""Tests for tools/price_page.py on made-up listings: what the page says about an item, and that a pack says the same as the tool. Run: python tools/tests/test_price_page.py"""
from __future__ import annotations

import gzip
import io
import json
import os
import subprocess
import sys
import tarfile
import unittest
from pathlib import Path
from unittest import mock

import test_item_value
import test_listings

sys.path[:0] = [str(test_listings.TOOLS), str(Path(test_listings.TOOLS).parent)]
import item_value  # noqa: E402
import price_page  # noqa: E402

STAFF, MELEE = test_item_value.STAFF, test_item_value.MELEE
ODD = STAFF + "12% increased Nonsense found\n"
RATES = {"chaos": 0.05, "exalted": 0.004}


class Page(test_item_value.Value):
    """Only the made-up market of that class; its own tests run there."""

    def test_prices_are_whole_numbers_of_one_currency(self):
        self.assertEqual([price_page.asked(d, RATES) for d in (36.08, 2.5, 0.07, 0.02, 0.0001)], [
            {"amount": 36, "unit": "divine"}, {"amount": 50, "unit": "chaos"}, {"amount": 1, "unit": "chaos"}, {"amount": 5, "unit": "exalted"}, {"amount": 1, "unit": "exalted"}])
        self.assertEqual(price_page.asked(1.9, RATES, {"amount": 4, "unit": "divine"}), {"amount": 2, "unit": "divine"})
        self.assertEqual(price_page.asked(0.1, RATES, {"amount": 4, "unit": "divine"}), {"amount": 2, "unit": "chaos"})

    def test_what_is_no_rare_gear_says_so_instead_of_a_price(self):
        self.market()
        for text, says in (("hello", "isn’t an item"), (STAFF.replace("Rarity: Rare", "Rarity: Magic"), "Only rare gear"), ("Rarity: RARE\nX\nDreaming Quarterstaff\nLevelReq: 60\nImplicits: 0\n", "Path of Building"),
                           ("Item Class: Belts\nRarity: Unique\nNo Such Belt\nPlate Belt\n", "no saved price")):
            a = price_page.answer(text)
            self.assertIn(says, a["why"])
            self.assertFalse(a.get("price"))
        self.assertEqual(price_page.answer("Item Class: Stackable Currency\nRarity: Currency\nMirror of Kalandra\n")["single"]["price"], {"amount": 1000, "unit": "divine"})

    def test_the_price_is_the_tools_and_an_unknown_line_is_named(self):
        self.market()
        a, told = price_page.answer(ODD), self.answer()
        self.assertEqual(price_page.answer(STAFF)["price"]["at"][0], told["price"]["divine"])
        self.assertEqual([r["text"] for r in a["lines"] if r.get("unknown")], ["12% increased Nonsense found"])
        self.assertGreater(next(r for r in a["lines"] if r["text"] == MELEE)["times"], 1.5)
        self.assertEqual(next(r for r in a["lines"] if "Fire Damage" in r["text"])["in"], "the damage")
        self.assertIn("No saved listing of this kind has +4 to Level of all Melee Skills", a["doubts"][0])

    def test_the_link_asks_for_the_lines_that_carry_the_price(self):
        item = {"base": "Secured Wraps"}
        line = lambda text, times, **more: {"text": text, "kind": "", "times": times, **more}  # noqa: E731
        lines = [line("Adds 24 to 35 Cold damage to Attacks", 2.4), line("Adds 9 to 15 Physical Damage to Attacks", 0.95), line("Adds 22 to 34 Fire damage to Attacks", 1.23),
                 line("+24% to Cold Resistance", 1.2), line("+2 to Level of all Projectile Skills", 1.0), line("35 energy shield at 20% quality", 1.0, whole=True)]
        with mock.patch.object(price_page.listings, "bases", lambda: {"Secured Wraps": "gloves-dex-int"}):
            spec = price_page.comparable(item, {"es": 35}, lines)
            self.assertEqual((spec["item"], spec["category"], spec["filters"]), ("", "Gloves", []))   # any gloves, and no defence that adds nothing
            self.assertEqual(spec["mods"], ["+2 to Level of all Projectile Skills :: 2:", "Adds 24 to 35 Cold damage to Attacks :: 23.6:"])
            self.assertEqual(spec["group"], "1 of Adds 22 to 34 Fire damage to Attacks :: 22.4: | +24% to Cold Resistance :: 19.2:")
            self.assertIn("%22count%22", price_page.link(spec))
            self.assertEqual(price_page.comparable(item, {"es": 35}, lines[:1] + [line("35 energy shield at 20% quality", 1.3, whole=True)])["filters"], ["es=28:"])
            self.assertIsNone(price_page.comparable(item, {}, lines[1:2]))   # nothing raises the price: answer() takes the wider search

    def test_a_quick_price_is_lower_than_the_price_or_not_said(self):
        self.market()
        real = item_value.value
        for share, shown in ((1.3, False), (0.5, True), (0.04, False)):
            def value(*a, **k):
                v = real(*a, **k)
                return v | {"sales": {"divine": v["price"]["divine"] * share, "sales": 9}}
            with mock.patch.object(price_page.item_value, "value", value):
                a = price_page.answer(STAFF)
            self.assertEqual(bool(a["price"]["quick"]), shown, share)
            self.assertEqual(any("don’t list it for less" in d for d in a["doubts"]), share > 1)

    def test_a_locked_line_is_said_once(self):
        a = {"base": "Secured Wraps", "mods": ["F:+24% to Cold Resistance"], "corrupted": False}
        v = {"lines": [{"line": "Fractured #% to cold resistance", "times": 1.5}], "missing": []}
        with mock.patch.object(price_page.item_value, "line_worth", lambda: mock.Mock(of=lambda *x: True)):
            self.assertEqual([(r["text"], r["times"]) for r in price_page.rows(a, {}, v)], [("+24% to Cold Resistance", 1.5)])

    def test_a_pack_on_its_own_says_what_the_tool_says(self):
        self.market()
        kit, engine = self.dir / "kit-of-the-page", self.dir / "engine"
        engine.mkdir()
        (engine / price_page.LIBRARY).write_bytes(b"python")
        with mock.patch.dict(os.environ, {"POE2_DATA_DIR": str(self.dir)}), mock.patch.object(price_page, "engine", lambda: engine):
            self.addCleanup(item_value.records.forget)
            self.addCleanup(item_value._learned.clear)
            index, right = price_page.write(), price_page.answer(ODD)
            self.assertEqual(price_page.write(), index)   # nothing new, nothing written
            packed = {n: gzip.decompress((price_page.folder() / n).read_bytes()) for n in ("pack.tar.gz", "near-quarterstaves.gz")}
        self.assertEqual({b[:16].decode() for b in packed.values()}, {index["id"]})
        with tarfile.open(fileobj=io.BytesIO(packed["pack.tar.gz"][16:])) as t:
            t.extractall(kit, filter="data")
        (kit / "pack/near-quarterstaves").write_bytes(packed["near-quarterstaves.gz"][16:])
        code = "import sys; from pathlib import Path; sys.path.insert(0, 'kit/tools'); import price_page as p, listings; from datetime import datetime; listings.now = lambda: datetime.fromisoformat(sys.argv[2]); p.opened(Path('pack')); print(p.slot_of(sys.argv[1]), p.said(sys.argv[1]))"
        done = subprocess.run([sys.executable, "-c", code, ODD, test_listings.NOW.isoformat()], cwd=kit, env={**os.environ, "POE2_DATA_DIR": str(kit / "data"), "PYTHONIOENCODING": "utf-8"}, capture_output=True, encoding="utf-8", check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        slot, _, said = done.stdout.partition(" ")
        got = json.loads(said)
        self.assertEqual(slot, "quarterstaves")
        for one, other in zip(got["price"].pop("at"), right["price"].pop("at")):
            self.assertAlmostEqual(one, other, places=4)
        for one, other in zip(got["lines"], right["lines"]):
            self.assertAlmostEqual(one.pop("times", 1), other.pop("times", 1), places=4)
        self.assertEqual(got, right)


for name in [n for n in dir(test_item_value.Value) if n.startswith("test_")]:
    setattr(Page, name, None)

if __name__ == "__main__":
    unittest.main()
