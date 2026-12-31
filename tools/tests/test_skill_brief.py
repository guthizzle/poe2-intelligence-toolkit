#!/usr/bin/env python3
"""Tests for tools/skill_brief.py: what it says of a skill, and which skills a sentence names."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gem_page  # noqa: E402
import skill_brief  # noqa: E402
from own_data import needs  # noqa: E402


class Brief(unittest.TestCase):
    @needs("keywords")
    def test_it_finds_what_shares_the_rarer_words(self):
        page = skill_brief.brief("Cyclone")
        self.assertIn("Two Hand Sword", page)
        self.assertIn("Inflicts Bleeding", page)
        soaked = page.split("- Blood-Soaked:")[1].split("\n- ")[0]  # it stands in for the stance, and the skill's own text doesn't say so
        self.assertIn("Blood Reave", soaked)
        self.assertIn("Hiltless", soaked)
        self.assertNotIn("Undescribed", page)

    def test_it_stays_a_page(self):
        for name in ("Cyclone", "Ice Shot", "Whirling Assault", "Comet", "Essence Drain"):
            self.assertLess(len(skill_brief.brief(name)), 9000, name)

    def test_another_word_can_be_asked_for(self):
        self.assertIn("- Rage:", skill_brief.brief("Whirling Assault", ["Rage"]))

    def test_the_skills_a_job_names(self):
        self.assertEqual(gem_page.skills_in("Make a simple Ice Shot build"), ["Ice Shot"])
        self.assertEqual(gem_page.skills_in("Create a simple 1.0 build"), [])


if __name__ == "__main__":
    unittest.main()
