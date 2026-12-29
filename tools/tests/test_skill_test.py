#!/usr/bin/env python3
"""Tests for the quick skill test (skill_test.py) on a made-up build. Needs PoB: tools/pob_headless.py setup."""
import contextlib
import copy
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import make_build  # noqa: E402
import skill_test as st  # noqa: E402
from pob_headless import Pob  # noqa: E402

NAME = "Endgame (lvl 92)"
SUPPORTS = {"Controlled Destruction": "ControlledDestruction", "Armour Implosion": "ArmourImplosion", "Elemental Focus": "ElementalFocus"}
UNIQUES = [("The Bringer of Rain", "Helmet", "Helmets"), ("Headhunter", "Belt", "Belts"), ("Prism of Belief", "Ring 1", "Rings")]


class Hands(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pob = Pob()
        cls.addClassCleanup(cls.pob.close)

    def slots(self, name, slot, kind, **hands):
        return [(c["slot"], bool(c["raw"])) for c in st.put_on(self.pob, name, slot, kind, {"Weapon 1": "", "Weapon 2": "", **hands})]

    def test_supports_that_eat_flask_charges_are_never_taken_for_granted(self):
        self.assertEqual([n for n in ("Ambrosia II", "Concoct I", "Heft", "Elemental Penetration") if st.eats_flask(n)], ["Ambrosia II", "Concoct I"])

    def test_a_skill_inside_a_totem_keeps_its_totem(self):
        self.assertEqual([st.held(g) for g in (["Sunder"], ["Sunder", "Heft"], [{"name": "Sunder"}, "Ancestral Warrior Totem", "Heft"])], [1, 1, 2])
        self.assertIn("--inside", st.alone("Ancestral Warrior Totem", None))
        self.assertEqual([st.alone("Sunder", None), st.alone("Sunder", "Ancestral Warrior Totem")], ["", ""])
        self.assertIn("Heft", st.alone("Sunder", "Heft"))

    def test_only_what_can_be_worn_together(self):
        self.assertEqual(self.slots("The Bringer of Rain", "Helmet", "Helmets", **{"Body Armour": "Body Armour"}), [("Helmet", True), ("Body Armour", False)])
        self.assertEqual(self.slots("Headhunter", "Belt", "Belts"), [("Belt", True)])
        two = {"Weapon 1": "Staff"}
        self.assertEqual(self.slots("Headhunter", "Weapon 2", "Foci", **two), [])          # no hand free
        self.assertEqual(self.slots("Headhunter", "Weapon 2", "Quivers", **two), [])       # quivers go with bows
        self.assertEqual(len(self.slots("Headhunter", "Weapon 2", "Quivers", **{"Weapon 1": "Bow"})), 1)
        self.assertEqual(self.slots("Headhunter", "Weapon 1", "Staves", **{"Weapon 2": "Focus"}), [("Weapon 1", True), ("Weapon 2", False)])


    def test_a_level_picks_the_gem_level_the_uniques_and_the_loadouts(self):
        self.assertEqual([st.gem_level_at("Viper Strike", n) for n in (1, 45, 52, 100)], [1, 11, 13, 20])
        early, every = st.uniques(20), st.uniques()
        self.assertTrue(0 < len(early) < len(every))
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "a.xml"
            file.write_text('<PathOfBuilding2><Tree><Spec title="Act 3 (lvl 40)"/><Spec title="Endgame (lvl 95)"/><Spec title="No level"/></Tree></PathOfBuilding2>', encoding="utf-8")
            with mock.patch("harness.components.builds.places", return_value=[None]), mock.patch("harness.components.builds.all_files", return_value=[mock.Mock(path=file)]):
                self.assertEqual([st.donors(at) for at in (45, 0)], [[(file, "Act 3 (lvl 40)")], [(file, "Endgame (lvl 95)")]])

    def test_a_quiver_goes_when_the_bow_does(self):
        bow = {"Weapon 1": "Bow", "Weapon 2": "Quiver"}
        self.assertEqual(self.slots("Headhunter", "Weapon 1", "Spears", **bow), [("Weapon 1", True), ("Weapon 2", False)])
        self.assertEqual(self.slots("Headhunter", "Weapon 1", "Bows", **bow), [("Weapon 1", True)])

    def test_a_second_weapon_for_a_skill_that_uses_two(self):
        def try_out(skill, base, other=""):
            raw = "Rarity: RARE\nTry\n{}\nImplicits: 0"
            items = {"Weapon 1": raw.format(base), **({"Weapon 2": raw.format(other)} if other else {})}
            got = st.second_weapon({"loadouts": [{"items": items, "passives": [], "skills": []}]}, skill)
            return got and (got[0]["loadouts"][0]["items"]["Weapon 2"] == items["Weapon 1"], got[0]["loadouts"][0]["passives"], got[1])
        self.assertEqual(try_out("Boneshatter", "Massive Greathammer"), (True, ["Giant's Blood"], "Giant's Blood"))
        self.assertEqual(try_out("Boneshatter", "Wooden Club"), (True, [], ""))
        self.assertIsNone(try_out("Boneshatter", "Wooden Club", "Wooden Club"))     # two already
        self.assertIsNone(try_out("Spark", "Wooden Club"))                           # its text says nothing of two weapons
        self.assertIsNone(try_out("Boneshatter", "Chiming Staff"))                   # no hand can hold two


class Whole(unittest.TestCase):
    def test_a_skill_in_borrowed_gear(self):
        plan = copy.deepcopy(make_build.EXAMPLE)
        plan["loadouts"][0] |= {"name": NAME, "custom": {"typed by hand": "500% more Damage"}}
        with tempfile.TemporaryDirectory() as tmp:
            donor, kept, out = Path(tmp) / "donor.xml", Path(tmp) / "kept.xml", io.StringIO()
            make_build.make(plan, donor)
            argv = ["skill_test.py", "Fireball", "--donor", str(donor), "--loadout", NAME, "--keep", str(kept)]
            with mock.patch.object(sys, "argv", argv), mock.patch.object(st, "uniques", lambda at=0: UNIQUES), \
                    mock.patch.object(st.mana_fix, "support_gems", lambda *_: SUPPORTS), contextlib.redirect_stdout(out):
                self.assertEqual(st.main(), 0)
            said = out.getvalue()
            made = make_build.plan_of(kept)["loadouts"][0]
            argv, two = ["skill_test.py", "Mudball", "Fireball", "Spark", "--donor", str(donor), "--loadout", NAME], io.StringIO()
            with mock.patch.object(sys, "argv", argv), mock.patch.object(st, "uniques", lambda at=0: []), mock.patch.object(st.mana_fix, "support_gems", lambda *_: SUPPORTS), \
                    contextlib.redirect_stdout(two), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(st.main(), 2)
        self.assertEqual([g["name"] for g in made["skills"][0]["gems"]][:1], ["Fireball"])
        self.assertEqual({g["name"] for g in made["skills"][0]["gems"][1:]}, {"Controlled Destruction", "Elemental Focus"})
        self.assertNotIn("Spark", [g["gems"][0]["name"] for g in made["skills"]], "the donor's own skill has to go")
        self.assertEqual(made["custom"], {}, "a hand-typed modifier belongs to the donor's skill")
        self.assertRegex(said, r"quick test of \d+ tries .*Not optimised")
        self.assertIn("no reason to drop it", said)
        rows = [r.split("|")[1].strip() for r in two.getvalue().split("| Skill |")[1].splitlines() if r.startswith("| ")]
        self.assertEqual((set(rows[:2]), rows[2]), ({"Fireball", "Spark"}, "Mudball"))

    def test_a_skill_that_isnt_in_the_game_is_refused(self):
        with mock.patch.object(sys, "argv", ["skill_test.py", "Mudball"]), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(st.main(), 2)


if __name__ == "__main__":
    unittest.main()
