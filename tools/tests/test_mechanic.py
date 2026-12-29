#!/usr/bin/env python3
"""Tests of mechanic.py and support_check.py --fits: the Frenzy Charge list against a separate read of the data, and the supports of a skill.

  python tools/pob_headless.py setup && python tools/tests/test_mechanic.py
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import find  # noqa: E402
import mechanic  # noqa: E402
import obtainable  # noqa: E402
import support_check  # noqa: E402

FRENZY = mechanic.affecting("Frenzy Charge")


class Frenzy(unittest.TestCase):
    def names(self, *what, source=None):
        return {name.split(" (")[0].split(" in ")[0] for d in what or mechanic.DOES for s, rows in FRENZY[d].items() if source in (None, s) for name, _ in rows}

    def test_every_plus_to_the_maximum(self):
        """R-0308 found Fervour, gloves and Darkray Vectors by hand; the ring and the idol are in the same data."""
        plus = {name.split(" (")[0].split(" in ")[0].split(",")[0]: re.search(r"\+\d", line)[0]
                for rows in FRENZY["maximum"].values() for name, line in rows if "+" in line}
        self.assertEqual(plus, {"Fervour": "+1", "corrupted": "+1", "corruption upgrade": "+2", "Darkray Vectors": "+1", "Grip of Kulemak": "+1", "Idol of Kraityn": "+1"})

    def test_none_is_missed_that_the_raw_text_holds(self):
        say = re.compile(r"Frenzy Charge|Frenzy(,| and| or) \w+( (and|or) \w+)? Charge")
        gone = obtainable.uniques()[1]
        uniques = {u["name"] for u in map(json.loads, (ROOT / "data/uniques/uniques.jsonl").read_text(encoding="utf-8").splitlines())
                   if u["stats"] != "not-published" and u["name"].lower() not in gone and say.search(json.dumps([v for k, v in u.items() if k != "flavour"]))}
        self.assertGreater(len(uniques), 5)
        self.assertLessEqual(uniques, self.names(source="uniques"))
        gems = {r["name"]: r for r in obtainable.gem_rows() if not obtainable.gem_gone(r) and obtainable.gem_known(r)}
        said = {n for n, r in gems.items() if (m := re.search(r"^> (.*)$", (mechanic.skill_brief.build_view.GEMS / r["file"]).read_text(encoding="utf-8"), re.M)) and say.search(m[1])}
        self.assertGreater(len(said), 20)
        self.assertLessEqual(said, self.names(source="skills") | self.names(source="supports"))

    def test_what_each_line_does(self):
        for line, what in (("+1 to Maximum Frenzy Charges", "maximum"), ("Consumes Parried on Hit to grant 1 Frenzy Charge", "gains"),
                           ("Supported Skills will consume a Frenzy Charge on use if possible", "spends"), ("60% more Damage per Frenzy Charge Consumed", "scales with it"),
                           ("5% increased Skill Speed if you've consumed a Frenzy Charge Recently", "scales with it"),
                           ("40% increased Endurance, Frenzy and Power Charge Duration", "duration"), ("Requires 1 Frenzy Charge to use", "other"),
                           ("5% Surpassing Chance to gain a Frenzy Charge per Rage Consumed", "gains")):
            self.assertEqual(mechanic.does(line, "Frenzy Charge"), what, line)

    def test_shared_and_unnamed_charges(self):
        self.assertIn("Perpetual Charge", self.names("spends"))  # "Power, Frenzy or Endurance Charges"
        self.assertIn("Charge Profusion II", {name for name, _ in mechanic.any_kind("Frenzy Charge")})
        self.assertEqual(mechanic.any_kind("Tailwind"), [])


class OtherWords(unittest.TestCase):
    def test_all_the_words_in_any_order_and_form(self):
        for asked in ("life reserved on enemies", "reserve enemies' life", "enemy life reservation"):
            self.assertLessEqual({"Blood Price", "Whispers of the Flesh"}, {name.split(" (")[0] for _, name, _ in mechanic.loosely(asked)}, asked)
        self.assertEqual(mechanic.loosely("Tailwind"), [], "one word has no other order")

    def test_find_names_them_when_asked_for_sources(self):
        self.assertIn("Blood Price", find.sources_hint("sources of life reserved on enemies"))
        self.assertEqual(find.sources_hint("how does rage work"), "")


class Supports(unittest.TestCase):
    def test_spiral_volley(self):
        names = support_check.fits("Spiral Volley")
        self.assertEqual(len(names), 238)  # Path of Building added Break Posture in 0.28.0; Armour Break, Inexorable Critical and Frantic Rapid Attacks left in 1.0
        self.assertNotIn("Rapid Attacks I", support_check.fits("Spark"))
        with self.assertRaises(SystemExit):
            support_check.fits("Spiral Volleyball")


if __name__ == "__main__":
    unittest.main()
