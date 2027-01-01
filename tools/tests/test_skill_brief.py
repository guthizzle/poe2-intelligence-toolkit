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
            self.assertLess(len(skill_brief.brief(name)), 10000, name)

    def test_a_line_fits_by_the_tags(self):
        fit, grenade = skill_brief.gem_fit.fits_line, frozenset({"Attack", "Projectile", "Grenade", "Fire", "AoE"})
        self.assertEqual(fit("20% increased Grenade Damage with Attacks", grenade), {"Grenade", "Attack"})
        self.assertEqual(fit("20% increased Damage while Surrounded", grenade), set())
        for line in ("30% increased Melee Damage", "Spells fire 2 additional Projectiles", "20% increased Cold Damage"):
            with self.subTest(line=line):
                self.assertIsNone(fit(line, grenade))
        self.assertIsNone(fit("20% increased Damage with Bows", grenade, "Crossbow"))
        self.assertEqual(fit("20% increased Damage with Crossbows", grenade, "Crossbow"), set())

    @needs("conditions", "keywords")
    def test_its_tags_lead_to_states_it_never_names(self):
        text = "\n".join(skill_brief.states_of(skill_brief.obtainable.gem_index()["cluster grenade"]))
        self.assertIn("Surrounded: brought about by Constricting Command", text)
        self.assertIn("its own Fire hits", text)
        self.assertNotIn("Melee Damage", text)

    def test_another_word_can_be_asked_for(self):
        self.assertIn("- Rage:", skill_brief.brief("Whirling Assault", ["Rage"]))

    def test_the_skills_a_job_names(self):
        self.assertEqual(gem_page.skills_in("Make a simple Ice Shot build"), ["Ice Shot"])
        self.assertEqual(gem_page.skills_in("Create a simple 1.0 build"), [])


if __name__ == "__main__":
    unittest.main()
