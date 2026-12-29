#!/usr/bin/env python3
"""Tests for monsters.py: life and resistances of known monsters against poe2db's pages, and the reader on a made-up client table.

Run: python -m unittest tools/tests/test_monsters.py
"""
import contextlib
import io
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools" / "tests")]
import monsters  # noqa: E402
from own_data import needs  # noqa: E402

# poe2db, 2026-12-23 (R-0651): name, level, life, then fire/cold/lightning/chaos for normal and unique
POE2DB = [
    ("Adorned Scarab", 65, 9833, (0, -30, 30, 0)), ("Cannon Transcendent", 68, 11560, (30, 0, 30, 0)), ("Azak Stalker", 65, 9177, (0, 0, 0, 0)),
    ("Nameless Hulk", 68, 16514, (0, 0, 0, 0)), ("Faridun Bladedancer", 65, 7211, (0, 0, 0, 0)), ("Lightless Abomination", 79, 54674, (75, 0, -30, 0)),
]
BOSSES = [("Mighty Silverfist", 34, 57275), ("Zicoatl, Warden of the Core", 38, 89700), ("Mektul, the Forgemaster", 41, 117711),
          ("The Blind Beast", 46, 171129), ("Krutog, Lord of Kin", 47, 213252), ("Captain Hartlin", 47, 175476)]  # R-0656


@needs("monsters")
class Known(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.res, cls.base = monsters.tables()

    def named(self, name):
        return [r for r in self.rows if r["name"] == name]

    def test_life_and_resistances(self):
        for name, level, life, res in POE2DB:
            with self.subTest(name=name):
                self.assertIn((life, res), [(monsters.life(r, self.base, level), tuple(monsters.resist(r, self.res, "normal", level).values()))
                                            for r in self.named(name)])

    def test_bosses(self):
        for name, level, life in BOSSES:
            with self.subTest(name=name):
                self.assertIn(life, [monsters.life(r, self.base, level, True) for r in self.named(name)])

    def test_a_boss_gains_resistance_with_level(self):
        boss = self.named("Mektul, the Forgemaster")[0]
        self.assertEqual([monsters.resist(boss, self.res, "unique", lvl)["fire"] for lvl in (41, 63, 64, 75, 76)], [30, 30, 50, 50, 90])

    @unittest.skipUnless((monsters.POB / "Spectres.lua").exists(), "needs Path of Building's files")
    def test_every_monster_path_of_building_has(self):
        """Life agrees on all of them; its resistance is one this table has too, or it kept only the first of several."""
        ours = {r["id"]: r for r in self.rows}
        theirs = monsters.pob_monsters()
        self.assertGreater(len(theirs), 600)
        for i, p in theirs.items():
            self.assertEqual(int(ours[i]["life"]), round(float(p["life"]) * 100), i)
            if " " not in ours[i]["resistances"]:
                self.assertEqual(monsters.resist(ours[i], self.res, "normal", 80), p["resistances"], i)


    def test_an_attack_time_nobody_published_is_no_zero(self):
        self.assertIsNone(monsters.attack_time("Riptide")["seconds"])
        self.assertEqual(monsters.attack_time("Blood Elemental")["seconds"], 1.5)
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            monsters.show("Riptide", 80)
        self.assertIn("attack time not published", said.getvalue())


class Reader(unittest.TestCase):
    def test_table(self):
        text = "Fire".encode("utf-16-le") + b"\0\0\0\0"
        heap = monsters.Table.MARK + text + struct.pack("<2i", 7, -3)
        rows = b"".join(struct.pack("<QQQi", 8, 2, 8 + len(text), n) for n in (5, 6))
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "t.datc64"
            file.write_bytes(struct.pack("<I", 2) + rows + heap)
            t = monsters.Table(file)
        self.assertEqual((t.rows, t.width, t.text(1, 0), t.list(1, 8, "i", 4), t.number(1, 24)), (2, 28, "Fire", [7, -3], 6))


if __name__ == "__main__":
    unittest.main()
