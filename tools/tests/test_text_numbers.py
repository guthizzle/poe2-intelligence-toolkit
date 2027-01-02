"""The texts of a build tell its own numbers: tables in notes and reply, and the Spirit a gem label says is left."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import obtainable  # noqa: E402
import text_numbers as tn  # noqa: E402

NAMES = ["Levels 60-80 (lvl 80)", "Tiers 1-5 (lvl 82)", "Full juice (lvl 95)", "Low life, full juice (lvl 95)"]
M = {n: {"dps": 21_630_000, "ehp": 32_671, "phys_max_hit": 5_094, "mana": 4_582, "spirit_unreserved": 5} for n in NAMES}


class Texts(unittest.TestCase):
    def test_a_row_finds_its_loadout(self):
        for row, name in (("80", NAMES[0]), ("Tier 5", NAMES[1]), ("Full juice", NAMES[2]), ("Low life", NAMES[3]), ("Level 7", None)):
            self.assertEqual(tn.loadout_of(row, NAMES), name, row)

    def test_rounded_as_it_is_written(self):
        for told, ok in (("21.6M", True), ("22M", True), ("21.8M", False), ("10M to 21M", None)):
            self.assertIs(tn.same(told, 21_630_000), ok, told)
        self.assertTrue(tn.same("32,700", 32_671))
        self.assertFalse(tn.same("33,400", 32_671))

    def test_what_differs_is_named(self):
        notes = "Level       PoB      Effective life\nFull juice  21.6M    32,700\nLow life    21.6M    33,400\n"
        reply = "| | PoB | Effective life |\n|---|---|---|\n| Full juice | 21.6M | 32,671 |\n"
        found = tn.differ(M, notes, reply, {NAMES[2]: ["6 Spirit is left, too little"], NAMES[3]: ["5 Spirit is left"]})
        self.assertEqual([x.partition(":")[0] for x in found], ["table", "tables", "label"])
        self.assertIn("33,400", found[0])


class Voices(unittest.TestCase):
    def test_its_sockets_are_no_notable(self):
        def fails(n):
            return [x for x in obtainable.check_item(f"Rarity: UNIQUE\nVoices\nSapphire\nImplicits: 0\nAllocates {n} Sinister Jewel sockets") if x[0] == "FAIL"]
        self.assertEqual(fails(4), [])
        self.assertTrue(fails(5))


if __name__ == "__main__":
    unittest.main()
