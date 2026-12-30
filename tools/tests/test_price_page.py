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
