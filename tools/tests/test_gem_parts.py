#!/usr/bin/env python3
"""What a gem's page says: the numbers of what comes with it, and gems only poe2db has.

    python tools/tests/test_gem_parts.py
"""
import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import poe2db_gems  # noqa: E402

GEMS = ROOT / "data" / "skill-gems-1_0"
PAGE = """<html><div class="property">Attack, AoE</div><div class="property">Tier: <span>3 (Item Level 33)</span></div>
<div class="property">Attack Damage: <span>(21\u201465)% of base</span></div><div class="requirements"><span>Requires</span>: +5 Dex</div>
<div class="secDescrText">Turns you <b>into</b> bees.</div><div class="explicitMod">You take (12\u201479) to (19\u2014118) Damage</div>
<div class="explicitMod"><span class="secondary collapse">hidden [1]</span></div>
<div>Additional Effects From Quality:</div><div class="qualityMod">(0\u201410)% increased Swarm</div><div class="default fst-italic">How to use</div>"""


def part(slug: str, level: int) -> str:
    return (GEMS / "gems" / f"{slug}.md").read_text(encoding="utf-8").partition(f"## Level {level}\n")[2].partition("\n## ")[0]


class Pages(unittest.TestCase):
    def test_a_banner_says_what_its_aura_gives(self):
        for slug, line in (("war-banner", "more Attack damage"), ("dread-banner", "Maximum"), ("defiance-banner", "Armour")):
            self.assertIn(line.lower(), part(slug, 20).lower(), slug)
            self.assertNotIn("(no stats)", part(slug, 20))

    def test_an_ammunition_gem_says_what_its_bolt_does(self):
        text = part("explosive-shot", 20)
        self.assertIn("Damage multiplier: 4.05", text)
        self.assertIn("Causes Secondary Explosion on hitting an Ignited target", text)

    def test_a_number_with_a_fixed_and_a_growing_half_is_their_sum(self):
        self.assertIn("Aftershock radius is 3 metres", part("earthquake", 20))   # 1.8 and 1.2

    def test_a_djinn_has_every_command(self):
        text = part("navira-the-last-mirage", 1)
        for name in ("Navira's Embrace", "Navira's Fracturing", "Navira's Well", "Navira's Oasis"):
            self.assertIn(name, text)
        self.assertNotRegex(text, r"Deals [\d.]+ to [\d.]+ Cold Damage", "PoB works out a minion's damage")

    def test_attack_skills_have_their_damage_multiplier(self):
        with open(GEMS / "gems.csv", encoding="utf-8") as f:
            rows = {r["name"]: r for r in csv.DictReader(f)}
        self.assertEqual((rows["Sunder"]["dmg_mult_1"], rows["Sunder"]["dmg_mult_max"]), ("1.6", "6.53"))
        self.assertGreater(sum(bool(r["dmg_mult_max"]) for r in rows.values()), 100)


class Poe2db(unittest.TestCase):
    def test_a_page_is_read(self):
        g = poe2db_gems.read(PAGE)
        self.assertEqual((g["tags"], g["tier"], g["colour"], g["max_level"], g["multiplier"]), ("Attack, AoE", "3", "green", 20, [0.21, 0.65]))
        self.assertEqual(g["stats"], {1: ["You take 12 to 19 Damage"], 20: ["You take 79 to 118 Damage"]})
        self.assertEqual((g["description"], g["quality"]), ("Turns you into bees.", ["10% increased Swarm"]))

    def test_a_page_without_a_gem_is_nothing(self):
        self.assertIsNone(poe2db_gems.read("<html>not found</html>"))


if __name__ == "__main__":
    unittest.main()
