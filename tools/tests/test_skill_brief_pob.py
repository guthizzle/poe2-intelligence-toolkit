#!/usr/bin/env python3
"""Tests what tools/skill_brief.py reads from PoB's files: damage by gem level, and supports PoB doesn't count. Needs them: tools/pob_headless.py setup."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import skill_brief  # noqa: E402
from own_data import needs  # noqa: E402


class InPob(unittest.TestCase):
    @needs("keywords")
    def test_supports_pob_leaves_out(self):
        said = "\n".join(skill_brief.uncounted_supports("Comet"))
        self.assertRegex(said, r"- Rakiata's Flow \(PoB counts it once the build's config has conditionEmpowered\)")
        self.assertIn("- Infusion Inhibitor: ", said)
        self.assertNotIn("Compressed Duration", said)   # its damage line is 0
        self.assertNotIn("- Living Lightning I:", said)

    def test_damage_by_level_and_slowing(self):
        said = "\n".join(skill_brief.in_pob("Earthquake"))
        self.assertIn("20: 125% (from character level 90)", said)
        self.assertIn("40: 331%", said)
        self.assertNotIn(", 1: ", said)
        self.assertIn("Your movement speed while using it: -40%", skill_brief.in_pob("Cyclone"))
        self.assertEqual(skill_brief.in_pob("No such skill"), [])


if __name__ == "__main__":
    unittest.main()
