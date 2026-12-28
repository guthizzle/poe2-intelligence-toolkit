#!/usr/bin/env python3
"""Tests top_gear.py on made-up captures: line shares and changes, creators' items, the ranking. Run: python tools/tests/test_top_gear.py"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import top_gear  # noqa: E402

LIFE, FIRE = "# to maximum [Life|Life]", "#% to [Fire] Resistance"
BOW = {"inv": "Weapon", "r": "Rare", "b": "Runeforged Warmonger Bow", "t": "Runeforged Warmonger Bow", "il": 82, "so": 2, "ru": ["Greater Iron Rune"],
       "p": [["[Quality]", "+20%"], ["[Physical] Damage", "100-200"], ["Fire Damage", "10-30"], ["Attacks per Second", "1.50"]],
       "fr": ["Adds 39 to 66 [Physical|Physical] Damage"], "ex": ["+4 to Level of all [Projectile] Skills"], "de": [], "cr": []}


def worn(total: int, life: int) -> dict:
    return {"kind": "worn", "item": "Ring", "base": "", "level": 95, "total": total, "lines": [[LIFE, life], [FIRE, 10]], "bases": [["Gold Ring", total]]}


class TopGear(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.addCleanup(self.box.cleanup)
        patch = mock.patch.dict(os.environ, {"POE2_DATA_DIR": self.box.name})
        patch.start()
        self.addCleanup(patch.stop)
        self.root = Path(self.box.name)

    def save(self, day: str, *rows: dict) -> None:
        folder = self.root / "meta/top-gear" / day
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "a.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

    def run_it(self, *args: str) -> str:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(sys, "argv", ["top_gear.py", *args]):
            top_gear.main()
        return out.getvalue()

    def test_lines_show_the_share_and_what_moved(self):
        self.save("2026-01-01", worn(100, 40))
        self.save("2026-01-02", worn(200, 100))
        out = self.run_it("lines", "ring")
        self.assertRegex(out, r"50%\s+100\s+# to maximum Life\s+\+10 points")
        self.assertRegex(out, r"5%\s+10\s+#% to Fire Resistance\s+-5 points")

    def test_a_creators_item_as_the_pricing_tools_read_it(self):
        item, features = top_gear.as_item(BOW)
        self.assertEqual(item["base"], "Warmonger Bow")
        self.assertEqual(item["mods"], ["F:Adds 39 to 66 Physical Damage", "+4 to Level of all Projectile Skills"])
        self.assertAlmostEqual(features["dps"], (150 + 20) * 1.5)

    def test_items_leaves_out_uniques(self):
        self.save("2026-01-01", {"kind": "character", "creator": "Somebody", "name": "x", "cls": "Deadeye", "level": 97, "skill": "Snipe",
                                 "items": [BOW, {**BOW, "r": "Unique", "t": "Famous Bow"}, {k: v for k, v in BOW.items() if k != "r"}]})
        out = self.run_it("items", "some")
        self.assertEqual(out.count("Warmonger Bow"), 1)
        self.assertNotIn("Famous", out)

    def test_rank_puts_the_scarcest_first_and_says_what_was_not_searched(self):
        (self.root / "crafting").mkdir()
        rows = [{"id": i, "name": i, "item": "Ring", "lines": [LIFE], "finished": f} for i, f in (("many", "s-many"), ("few", "s-few"), ("new", ""))]
        (self.root / "crafting/top-gear.json").write_text(json.dumps({"creators": [], "league": "L", "overview": "o", "targets": rows}), encoding="utf-8")
        results = self.root.joinpath(*top_gear.RESULTS)
        results.mkdir(parents=True)
        for name, n in (("many", "1,000"), ("few", "10")):
            (results / f"0-s-{name}.tsv").write_text(f"# s-{name}: {n} listed, 0 read at 2026-01-01T10:00Z, tiers on 0 of 0 mods\n", encoding="utf-8")
        self.save("2026-01-01", *({"kind": "combo", "id": i, "total": 500} for i in ("many", "few", "new")))
        table = [line for line in self.run_it("rank").splitlines() if line.startswith("| ")][1:]
        self.assertEqual([line.split(" | ")[0] for line in table], ["| few", "| many", "| new"])
        self.assertIn("| 10 | 50.0 |", table[0])
        self.assertIn("not searched", table[2])

    def test_add_drops_account_names_and_refuses_other_files(self):
        file = self.root / "capture.jsonl"
        file.write_text(json.dumps({"kind": "character", "creator": "c", "account": "secret#1", "items": []}), encoding="utf-8")
        self.run_it("add", str(file))
        self.assertNotIn("secret", "".join(p.read_text(encoding="utf-8") for p in (self.root / "meta").rglob("*.jsonl")))
        file.write_text(json.dumps({"kind": "else"}), encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.run_it("add", str(file))


if __name__ == "__main__":
    unittest.main()
