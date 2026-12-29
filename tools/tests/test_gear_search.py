#!/usr/bin/env python3
"""Tests for the gear search (gear_search.py) and the side-by-side tries (try_out.py) on a made-up build. Needs PoB: tools/pob_headless.py setup."""
import contextlib
import copy
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import affix_check  # noqa: E402
import gear_search as gs  # noqa: E402
import make_build  # noqa: E402
import try_out  # noqa: E402

NAME = "Endgame (lvl 92)"
FINE = {"dps": 100.0, "ehp": 100.0, "move": 1.0, "fire_res": 75, "cold_res": 75, "lightning_res": 75, "chaos_res": 50, "rarity": 100, "spirit_unreserved": 0, "spirit": 0,
        "str": 10, "dex": 10, "int": 10, "req_str": 10, "req_dex": 10, "req_int": 10, "mana": 10, "mana_regen": 5, "mana_leech": 0, "mana_cost_ps": 5,
        "life_regen": 10, "life_leech": 0, "life_cost_ps": 0}
NEED = {"rarity": 100, "chaos": 50, "recovery": 8}


def plan():
    p = copy.deepcopy(make_build.EXAMPLE)
    p["loadouts"][0] |= {"name": NAME}
    p["loadouts"][0]["items"] |= {"Ring 1": {"base": "Sapphire Ring", "mods": ["+10 to maximum Mana"]}, "Boots": {"base": "Rawhide Boots", "mods": [], "runes": ["Lesser Body Rune"]}}
    return p


class Judging(unittest.TestCase):
    def test_what_a_build_must_keep(self):
        self.assertEqual(gs.lacks(FINE, NEED), [])
        for change in ({"fire_res": 60}, {"chaos_res": 20}, {"rarity": 80}, {"dex": 5}, {"spirit_unreserved": -5}, {"mana_cost_ps": 9}, {"life_regen": -4}):
            with self.subTest(change):
                self.assertEqual(len(gs.lacks({**FINE, **change}, NEED)), 1)
                self.assertLess(gs.score({**FINE, **change}, NEED), gs.score(FINE, NEED))

    def test_effective_life_under_the_goal_counts_hard_and_plenty_hardly(self):
        need = {**NEED, "life": 100}
        def gain(low, high):
            return gs.score({**FINE, "ehp": high}, need) - gs.score({**FINE, "ehp": low}, need)
        self.assertGreater(gain(50, 100), 3 * gain(100, 130))
        self.assertLess(gain(200, 400), gain(50, 100) / 10)
        self.assertEqual(len(gs.lacks({**FINE, "ehp": 80}, need)), 1)

    def test_mana_has_to_last_the_boss_fight_not_for_ever(self):
        fight = {"flask": {"mana": 300, "charges": 60, "per_use": 10, "seconds": 3}, "work": 1000.0, "sure": 0.8}
        m = {**FINE, "mana_cost_ps": 60, "mana_unreserved": 200}
        self.assertTrue(gs.lacks(m, NEED))
        self.assertEqual(gs.lacks(m, {**NEED, "fight": fight}), [], "ten seconds on a pool of 200 and two sips of the flask")
        self.assertTrue(gs.lacks(m, {**NEED, "fight": {**fight, "flask": None}}))
        self.assertTrue(gs.lacks({**m, "dps": 10.0}, {**NEED, "fight": fight}), "a long fight needs mana that comes back")

    def test_rolls_at_the_middle_or_the_top(self):
        self.assertEqual([gs.rolled("(4-6)% increased Attack Speed", b) for b in (False, True)], [("5% increased Attack Speed",), ("6% increased Attack Speed",)])
        self.assertEqual(gs.rolled("(10-20)% reduced Poison Duration on you\n+(1-3) to X", True), ("20% reduced Poison Duration on you", "+3 to X"))

    def test_room_for_a_modifier(self):
        def mod(side, group):
            return {"generation_type": side, "groups": [group]}
        ring = gs.Worn(base={"item_class": "Ring"}, mods=(mod("prefix", "a"), mod("prefix", "b"), mod("prefix", "c")))
        self.assertFalse(ring.room(mod("prefix", "d")))
        self.assertTrue(ring.room(mod("prefix", "d"), without=0))
        self.assertFalse(ring.room(mod("prefix", "b"), without=0), "one of a group is all an item can have")
        self.assertTrue(ring.room(mod("suffix", "d")))
        jewel = gs.Worn(base={"item_class": "Jewel"}, mods=(mod("prefix", "a"), mod("prefix", "b")))
        self.assertFalse(jewel.room(mod("prefix", "c")))

    def test_runes_fit_their_slot_and_share_their_limit(self):
        self.assertIn("Rabbit Idol", gs.rune_names("Body Armour", {"class_name": "Body Armours", "item_class": "Body Armour"}))
        self.assertNotIn("Rabbit Idol", gs.rune_names("Boots", {"class_name": "Boots", "item_class": "Boots"}))
        self.assertNotIn("Amanamu's Gaze", gs.rune_names("Boots", {"class_name": "Boots", "item_class": "Boots"}), "PoB doesn't count its drawback")
        self.assertIn("Amanamu's Gaze", gs.rune_names("Helmet", {"class_name": "Helmets", "item_class": "Helmet"}))
        self.assertEqual(gs.limits()["Rabbit Idol"], "Rabbit Idol")
        self.assertEqual(gs.limits()["Kurgal's Gaze"], gs.limits()["Tecrod's Gaze"])
        self.assertNotIn("Perfect Body Rune", gs.limits())

    def test_mana_from_a_flask_counts(self):
        dry = {**FINE, "mana_cost_ps": 9}
        self.assertTrue(gs.lacks(dry, NEED))
        with mock.patch.dict(gs.mana_fix.EXTRA, flat=10):
            self.assertEqual(gs.lacks(dry, NEED), [])


    def test_one_ring_is_copied_at_endgame(self):
        self.assertEqual(gs.copy_slot({}, 89, set()), "")
        self.assertEqual(gs.copy_slot({}, 90, set()), "Ring 2")
        self.assertEqual(gs.copy_slot({"Ring 1": gs.KALANDRA}, 90, set()), "Ring 1")
        self.assertEqual(gs.copy_slot({}, 90, {"Ring 1"}), "")

    def test_a_copied_item_loses_a_rune_the_character_may_wear_once(self):
        s = gs.Search.__new__(gs.Search)
        s.gear, s.illegal, s.a = gs.Rares(82), set(), mock.Mock(no_corrupted=False)
        raw = "Rarity: RARE\nSearched\nGreatsword\nItem Level: 82\nRune: Fenumus' Rune of Agony\nRune: Adept Rune\nImplicits: 0"
        s.worn = {"Weapon 1": gs.Worn(raw), "Weapon 2": gs.Worn(raw)}
        first = s.start("Weapon 1")
        self.assertNotIn(first.runes[0], gs.limits())
        self.assertEqual((first.runes[1], s.illegal), ("Adept Rune", {"Weapon 1"}))
        s.worn["Weapon 1"] = first
        self.assertEqual(s.start("Weapon 2").runes[0], "Fenumus' Rune of Agony")


class Whole(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.folder = Path(folder.name)
        cls.build = cls.folder / "build.xml"
        make_build.make(plan(), cls.build)

    def run_tool(self, tool, *argv):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["x", str(self.build), "--loadout", NAME, *map(str, argv)]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = tool.main()
        return code, out.getvalue()

    def test_an_item_whose_skill_the_build_uses_stays(self):
        p = plan()
        p["loadouts"][0]["items"]["Weapon 1"] = {"base": "Omen Sceptre", "mods": []}
        p["loadouts"][0]["items"].pop("Weapon 2", None)
        p["loadouts"][0]["skills"].append({"gems": ["Malice", "Clarity I"], "from": "Weapon 1"})
        build = self.folder / "sceptre.xml"
        make_build.make(p, build)
        args = mock.Mock(rarity=0, chaos=0, minutes=1, ilvl=82, keep=[], ban=[], goal="", hold=[], aims=None, life=0)
        s = gs.Search(build, NAME, args)
        self.addCleanup(s.w.close)
        self.assertEqual(list(s.used), ["Weapon 1"])
        self.assertNotIn("Weapon 1", s.open)
        self.assertIn("Boots", s.open)

    def test_a_search_gives_legal_better_gear_and_leaves_the_rest(self):
        new = self.folder / "new.xml"
        code, said = self.run_tool(gs, "-o", new, "--quick", "--keep", "Belt", "--minutes", "1", "--rarity", "0")
        self.assertEqual(code, 0, said)
        made = make_build.plan_of(new)["loadouts"][0]
        self.assertIn("Headhunter", made["items"]["Belt"])
        self.assertIn("Withered Wand", made["items"]["Weapon 1"])
        self.assertIn(gs.KALANDRA, made["items"]["Ring 2"])
        self.assertIn("Rarity: RARE", made["items"]["Ring 1"])
        numbers = [int(x.replace(",", "")) for x in re.search(r"Full DPS ([\d,]+) to ([\d,]+)", said).groups()]
        self.assertGreater(numbers[1], numbers[0])
        self.assertNotIn("WARNING", said, "the written file has to show the numbers the search saw")
        self.assertEqual([x for raw in made["items"].values() for x in affix_check.check_item(raw)], [])
        self.assertEqual(self.run_tool(gs, "-o", new)[0], 2, "it never writes over a build")

    def test_changes_side_by_side(self):
        best = self.folder / "best.xml"
        code, said = self.run_tool(try_out, "gem: Controlled Destruction > Elemental Focus", "item: Ring 1 + +100 to maximum Life; passive: -Raw Power", "rune: Boots 1 = Greater Body Rune",
                                   "skill: +Fireball, Elemental Focus", "item: Belt =", "gem: -Nonsense", "gem: +Elemental Focus on Spark; config: enemyDistance = 20",
                                   "gem: Controlled Destruction > Armour Break II", "--keep", "2", best)
        self.assertEqual(code, 0, said)
        self.assertIn("6. gem: -Nonsense\n   can't: no gem 'Nonsense'", said)
        self.assertEqual(said.count("can't:"), 1, said)
        self.assertEqual(said.count("NOBODY CAN GET THIS"), 1, said)
        self.assertIn("NOBODY CAN GET THIS: Armour Break II (can no longer be obtained", said)  # PoB still lists it
        x = make_build.plan_of(best)["loadouts"][0]
        self.assertIn("+100 to maximum Life", x["items"]["Ring 1"])
        self.assertLess(len(x["passives"]), len(make_build.plan_of(self.build)["loadouts"][0]["passives"]))


if __name__ == "__main__":
    unittest.main()
