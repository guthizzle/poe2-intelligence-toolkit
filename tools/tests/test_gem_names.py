"""Gem names from the 1.0.0 notes: every one leads to a gem, is removed, or has its text from poe2db (roadmap 5.7).

Run: python -m unittest tools/tests/test_gem_names.py
"""
import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import gem_catalogue  # noqa: E402
import keywords_build  # noqa: E402
import conditions  # noqa: E402
import find  # noqa: E402
import obtainable  # noqa: E402
from own_data import needs  # noqa: E402

with open(ROOT / "data" / "skill-gems-1_0" / "gems.csv", encoding="utf-8") as f:
    ROWS = list(csv.DictReader(f))
BY_NAME = {r["name"]: r for r in ROWS}


class GemNames(unittest.TestCase):
    @needs("captures")
    def test_no_name_is_left_unexplained(self):
        self.assertEqual([r["name"] for r in ROWS if r["data_status"].startswith("unknown")], [])

    def test_an_old_name_leads_to_a_gem_with_data(self):
        old = [r for r in ROWS if r["data_status"].startswith("old name")]
        self.assertGreater(len(old), 30)
        for r in old:
            new = BY_NAME[r["data_status"].split("read ")[1]]
            self.assertTrue(obtainable.gem_known(new), r["name"])
            # Projected Mirage became a meta gem with its new name; a skill never turns into a support or back.
            self.assertEqual(new["kind"] == "support", r["kind"] == "support", r["name"])

    def test_the_gem_the_notes_misname(self):
        self.assertIn("Elemental Confluence", BY_NAME["Elemental Armament III"]["data_status"])
        self.assertEqual(BY_NAME["Elemental Conflux"]["notes_1_0"], "not listed")

    def test_first_of_a_removed_family_is_removed_too(self):
        for name in ("Armour Break", "Inexorable Critical", "Frantic Rapid Attacks"):
            self.assertTrue(obtainable.gem_gone(BY_NAME[name]), name)

    def test_a_support_that_nothing_makes_is_gone(self):
        """Daze (once Discombobulate) left in 0.3.0. It has no tier and no source, and builds still wore it on 1 January 2027."""
        for name in ("Daze", "Magnetic Remnants", "Untouchable", "Malady", "Shield Throw", "Cast on Melee Kill"):
            self.assertTrue(obtainable.gem_gone(BY_NAME[name]), name)
            self.assertEqual(obtainable.check_gem(name)[0], "FAIL")
            self.assertNotIn(name, obtainable.allowed("supports") + obtainable.allowed("skills"))
        for name in ("Lundara's Gale", "Runic Infusion", "Zerphi's Infamy", "Grim Pillars", "Abundant Remnants I"):   # sold as itself, a runeshape combination, lineage, an uncut gem
            self.assertFalse(obtainable.gem_gone(BY_NAME[name]), name)
        self.assertFalse([t["thing"] for side in ("payoff", "enabler") for t in conditions.things(side) if t["thing"] in ("Spar", "Shock Siphon", "Poison I", "The Deepest Tower")])
        self.assertIn("daze", find.gone_gems())

    @needs("captures")
    def test_gems_pob_lacks_are_readable_but_not_offered_for_pob(self):
        self.assertTrue(obtainable.gem_known(BY_NAME["Break Endurance"]))
        self.assertFalse(obtainable.gem_gone(BY_NAME["Break Endurance"]))
        self.assertNotIn("Break Endurance", obtainable.allowed("supports"))
        self.assertTrue(obtainable.gem_gone(BY_NAME["Dreamer's Knell"]))

    def test_names_that_lost_or_gained_their_number(self):
        pob = {gem_catalogue.key(n) for n in ("Pin", "Thrill of the Kill I", "Bounty")}
        self.assertEqual(gem_catalogue.names_in_pob("Pin I", pob), ["Pin"])
        self.assertEqual(gem_catalogue.names_in_pob("Thrill of the Kill", pob), ["Thrill of the Kill I"])
        self.assertEqual(gem_catalogue.names_in_pob("Bounty", pob), ["Bounty"])
        self.assertEqual(gem_catalogue.names_in_pob("Nowhere", pob), ["Nowhere"])


class KeywordVersions(unittest.TestCase):
    QUOTES = {"R-1": [["poison is chaos damage per second", "lasts 4 seconds by default"]]}

    def check(self, text):
        return keywords_build.mark_checked([{"term": "Poison", "text": text}], self.QUOTES)[0]["client"]

    def test_same_text_is_checked(self):
        self.assertEqual(self.check("Poison is Chaos damage per second. It lasts 4 seconds by default."), ["R-1"])

    def test_a_changed_number_is_not(self):
        self.assertEqual(self.check("Poison is Chaos damage per second. It lasts 2 seconds by default."), [])

    def test_client_links_read_as_shown(self):
        self.assertEqual(keywords_build.norm("lowers [Total] [Resistances|Elemental Resistances]"), "lowers total elemental resistances")


if __name__ == "__main__":
    unittest.main()
