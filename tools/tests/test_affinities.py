#!/usr/bin/env python3
"""Tests for tools/affinities_build.py: made-up lines, then that every Affinity a unique grants is in the table.

  python tools/tests/test_affinities.py
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import affinities_build as ab  # noqa: E402
import datasets  # noqa: E402

LUA = '''return {
\t["greater glee affinity"] = {
\t\t"5% increased Glee",
\t\t"Laugh \\"loudly\\"",
\t\t["tag"] = "life",
\t},
\t["glee affinity"] = {
\t\t"1% increased Glee",
\t\t["tag"] = "life",
\t},
}
'''


class Affinities(unittest.TestCase):
    def test_bonuses_keep_their_order(self):
        greater, plain = ab.read(LUA)
        self.assertEqual((greater["id"], greater["rank"], greater["tag"]), ("greater-glee-affinity", "Greater", "life"))
        self.assertEqual(greater["bonuses"], ["5% increased Glee", 'Laugh "loudly"'])
        self.assertEqual(plain["rank"], "")

    def test_a_changed_file_is_refused(self):
        with self.assertRaises(SystemExit):
            ab.read(LUA.replace('\t\t["tag"] = "life",\n', "", 1))
        with self.assertRaises(SystemExit):
            ab.read(LUA + '["odd affinity"] = {')

    def test_every_affinity_a_unique_grants_is_there(self):
        have, uniques = datasets.DATA / ab.FILE, datasets.DATA / "uniques" / "uniques.jsonl"
        if not (have.exists() and uniques.exists()):
            self.skipTest("no game tables here")
        names = {a["name"] for a in map(ab.json.loads, have.read_text(encoding="utf-8").splitlines())}
        said = set(re.findall(r"Grants ((?:Lesser|Moderate|Greater) \w+ Affinity)", uniques.read_text(encoding="utf-8")))
        self.assertEqual(said - names, set())


if __name__ == "__main__":
    unittest.main()
