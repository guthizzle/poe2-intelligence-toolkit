#!/usr/bin/env python3
"""Tests of event_pairs.py: it finds the two combinations the hand search missed, and both sides of each event hold what they must.

  python tools/pob_headless.py setup && python tools/tests/test_event_pairs.py
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import event_pairs  # noqa: E402


def names(event):
    return [{event_pairs.bare(name) for _, name, _ in side} for side in event_pairs.sides(event)]


class Pairs(unittest.TestCase):
    def test_the_sprint_bomber(self):
        """A weak skill that hits its own user, and an explosion that goes off on any hit taken."""
        makers, reactors = names("hit taken")
        self.assertIn("Queen's Procession", makers)
        self.assertIn("Shadow Illusion", reactors)
        self.assertNotIn("Feeding Frenzy I", makers)      # its minions take more damage, which is no hit

    def test_the_discharge_loop(self):
        self.assertIn("Elemental Discharge", names("ailment used up")[1])
        own = next(t for t in event_pairs.triggered() if t["id"] == "TriggeredElementalDischargePlayer")
        self.assertIsNone(own["cooldown"])
        self.assertGreater(own["base"], 300)
        self.assertIn("DOUBTFUL, 1 s", event_pairs.limit(own))      # level 1 has a cooldown and the later levels have none

    def test_a_bleeding_or_poisoned_target(self):
        makers, reactors = names("bleeding or poison put on")
        self.assertLessEqual({"Rake", "Poisonburst Arrow", "Snakebite", "Deep Cuts I"}, makers)
        self.assertLessEqual({"Haemocrystals", "Blood Hunt", "Bloodthirst", "Cobra Lash", "Crippling Toxins", "Shattered Moon"}, reactors)
        self.assertFalse({"Haemocrystals", "Bloodmoon Crystals"} & makers)          # they say that they can't
        self.assertFalse({"Snakebite", "Low Tolerance", "Chaos Inoculation"} & reactors)      # what puts it on, wants it absent or stops it

    def test_payoff_gems_are_marked(self):
        """A Payoff gem can't put back what it uses up, so it is no loop by itself."""
        self.assertIn("PAYOFF", event_pairs.payoff("Elemental Discharge"))
        self.assertIn("DOUBTFUL", event_pairs.payoff("Elemental Discharge"))       # the triggered hit has no line that forbids it
        self.assertIn("PAYOFF", event_pairs.payoff("Static Shocks (<<support_context_attack>>)"))
        self.assertNotIn("DOUBTFUL", event_pairs.payoff("Static Shocks"))
        for other in ("Shadow Illusion", "Ice Fragments"):      # many skills are called Ice Fragments, few of them from a Payoff gem
            self.assertEqual(event_pairs.payoff(other), "")

    def test_every_event_has_both_sides(self):
        for event in event_pairs.EVENTS:
            makers, reactors = event_pairs.sides(event)
            self.assertTrue(makers and reactors, event)

    def test_cooldowns_are_read(self):
        by_id = {t["id"]: t for t in event_pairs.triggered()}
        self.assertEqual(by_id["TriggeredFanTheFlamesSpellPlayerTwo"]["cooldown"], 0.1)
        self.assertTrue(all(t["name"] for t in by_id.values()))

    def test_granted_skills_without_a_page(self):
        """Described by the library's notes, or named as missing: never silently left out."""
        self.assertTrue(event_pairs.notes("Queen's Procession"))
        self.assertIn("His Grave Command", {skill for skill, _ in event_pairs.corpus()[1]})


if __name__ == "__main__":
    unittest.main()
