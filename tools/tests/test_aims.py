#!/usr/bin/env python3
"""Tests for tools/aims.py: the words for what a search keeps, bans and aims for, and the sets saved in the records database."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import aims  # noqa: E402
import gear_search  # noqa: E402
import records  # noqa: E402
from aims import Aims  # noqa: E402

M = {"dps": 100.0, "area": 2.0, "move": 1.2, "str": 300, "ehp": 5000, "skills": {"Spark": {"hit_dps": 40.0, "dot_dps": 10.0}}}
ITEMS = {"Boots": "Rarity: RARE\nX\nRawhide Boots\nImplicits: 0\n30% increased Movement Speed\n+80 to maximum Life", "Belt": "Rarity: UNIQUE\nHeadhunter\nHeavy Belt\nImplicits: 0"}


class Words(unittest.TestCase):
    def test_each_kind_says_what_stays(self):
        a = Aims(["item: Belt", "modifier: Boots = movement speed", "base: Weapon 1, Weapon 2", "rune: helmet", "anoint", "support: Spark = all", "passive: 12, 34", "Resonance", "tree: Act 4"])
        self.assertEqual(a.slots(ITEMS), {"Belt"})
        self.assertEqual([a.line_stays("Boots", x) for x in ("30% increased Movement Speed", "+80 to maximum Life")], [True, False])
        self.assertFalse(a.line_stays("Belt", "30% increased Movement Speed"))
        self.assertTrue(a.base_stays("Weapon 2") and a.runes_stay("Helmet") and a.anoint_stays() and a.support_stays("spark", "Rage"))
        self.assertFalse(a.support_stays("Fireball", "Rage"))
        self.assertEqual([a.names_passive(12, ""), a.names_passive(5, "x resonance"), a.names_passive(5, "12% more")], [True, True, False])
        self.assertEqual(a.trees(), ["Act 4"])

    def test_a_goal_that_names_life_weighs_it_alone(self):
        """Asked for dps * min(ehp, 25000) ** 0.6, a tree search still charged for every percent of life lost and stayed at 41k (+5% damage); now 27k and +21%."""
        import tree_search
        for goal, costs in (("dps * min(ehp, 25000) ** 0.6", 0.0), ("dps", 0.2), ("dps * ehp_hit", 0.2)):
            search = tree_search.Search.__new__(tree_search.Search)
            search.aims, search.base, search.life_goal, search.ehp_weight = Aims(goal=goal), {"ehp": 40000.0}, 0, tree_search.LOSS_WEIGHT - 0.2
            self.assertAlmostEqual(search.life_wanted()[1], costs, msg=goal)

    def test_a_rune_banned_by_name_is_a_rune_and_not_a_slot(self):
        a = Aims([], ["rune: Farrul's Rune of the Hunt, Iron Rune"])
        self.assertTrue(a.no("rune", "Farrul's Rune of the Hunt") and a.no("rune", "Iron Rune"))

    def test_an_effect_typed_in_and_in_the_goal_is_pointed_out(self):
        """A build's totals were 1.5 times too high: 50% more damage was typed in and stood in the goal as well."""
        typed = ["50% more Damage", "+100 to Spirit"]
        self.assertIn("50% more Damage. If both", Aims(goal="dps * 1.5").twice(typed))
        for goal, lines in (("dps * area ** 0.5", typed), ("dps", typed), ("dps * 1.5", ["+100 to Spirit"])):
            self.assertEqual(Aims(goal=goal).twice(lines), "")

    def test_a_list_with_commas_names_each(self):
        """--ban "support: A, B" banned nothing, as no gem has that whole name."""
        a = Aims([], ["support: Elemental Focus, Charge Inhibitor", "passive: Resonance, Far Shot", "support: Spark = Rapid Casting I, Spell Echo"])
        self.assertTrue(a.no("support", "Elemental Focus") and a.no("support", "Charge Inhibitor") and a.no("support", "Spell Echo", "Spark"))
        self.assertFalse(a.no("support", "Spell Echo", "Arc"))
        self.assertTrue(a.names_passive(1, "Far Shot", ban=True) and a.names_passive(1, "Resonance", ban=True))
        with self.assertRaises(aims.BadAim):
            Aims([], ["support: Elemental Fokus"])

    def test_words_without_a_kind_are_slots_or_a_passive(self):
        self.assertEqual([(w.kind, w.where or w.what) for w in Aims(["Ring 1, belt", "Heavy Blade"]).keep], [("item", "Ring 1"), ("item", "Belt"), ("passive", "Heavy Blade")])

    def test_names_and_rarities(self):
        self.assertEqual([Aims([x]).slots(ITEMS) for x in ("item: headhunter", "item: uniques", "item: rares")], [{"Belt"}, {"Belt"}, {"Boots"}])

    def test_a_slip_of_the_pen_is_refused(self):
        for bad in ("itme: Belt", "modifier: Bots = speed", "base: Headhunter", "item:"):
            with self.subTest(bad), self.assertRaises(aims.BadAim):
                Aims([bad])
        with self.assertRaises(aims.BadAim):
            Aims(ban=["tree"])
        self.assertEqual(Aims(["item: Ring 1", "modifier: Boots = Spirit", "item: Belt", "passive: no such"]).missing(items=ITEMS), ["item: Ring 1", "modifier: Boots = Spirit"])


class Goals(unittest.TestCase):
    def test_a_skill_alone_means_its_damage(self):
        a = Aims(goal="[Spark]")
        self.assertEqual((a.value(M), a.only_skill, a.skills), (50.0, "Spark", ["Spark"]))
        self.assertEqual(Aims(goal="dps * area ^ 2").value(M), 400)

    def test_a_line_that_falls_short_costs_and_is_told(self):
        a = Aims(hold=["move >= 1.3", "str >= 200"])
        self.assertEqual((list(a.short(M)), a.floors()), (["move >= 1.3"], {"str": 200}))
        self.assertGreater(a.cost(M), 0)
        self.assertEqual([x.split(":")[0] for x in a.told(M, M)], ["NOT REACHED", "kept"])

    def test_a_goal_the_build_has_nothing_of_is_refused(self):
        with self.assertRaises(aims.BadAim):
            Aims(goal="dps - 200").check(M)

    def test_the_gear_score_follows_the_goal(self):
        big, wide = {**M, "dps": 120.0}, {**M, "area": 3.0}
        need = {"aims": Aims(goal="dps * area")}
        self.assertGreater(gear_search.power(wide, need), gear_search.power(big, need))
        self.assertGreater(gear_search.power(big, {}), gear_search.power(wide, {}))

    def test_a_search_hands_its_words_on(self):
        a = Aims(["item: Belt"], ["passive: X"], "dps", ["move >= 1"])
        self.assertEqual(a.words(), ["--keep", "item: Belt", "--ban", "passive: X", "--hold", "move >= 1", "--goal", "dps"])


class Lines(unittest.TestCase):
    def test_a_kept_modifier_is_taken_over_as_it_is_worn(self):
        stay = gear_search.fixed(ITEMS["Boots"], "Boots", Aims(["modifier: Boots = movement speed"]))
        self.assertEqual([(m["as_is"], m["generation_type"]) for m in stay], [(("30% increased Movement Speed",), "prefix")])
        self.assertEqual(gear_search.fixed(ITEMS["Boots"], "Boots", Aims(["item: Belt"])), ())
        self.assertIsNone(gear_search.fixed(ITEMS["Belt"], "Belt", Aims(["base: Belt"])), "a unique's base is the unique")


class Travel(unittest.TestCase):
    def test_metres_a_second_are_written_out_for_the_loadout(self):
        a = mock.Mock(keep=[], ban=[], goal="", hold=["travel >= 10"], aims=None, build="b.xml", loadout="Late")
        with mock.patch.object(aims, "travelling", return_value="(max(3.7 * move, roll))") as asked:
            got = aims.of(a)
            self.assertEqual(got.short({"move": 2.0, "roll": 9.0}), {"(max(3.7 * move, roll)) >= 10": 0.1})
            self.assertEqual(got.short({"move": 2.0, "roll": 10.1}), {})
            a.hold = ["move >= 1"]
            aims.of(a)
        asked.assert_called_once_with("b.xml", "Late")
        with self.assertRaises(aims.BadAim):
            aims.travelling(None, None)

    def test_a_build_job_holds_travel_and_area_unless_its_own_words_speak_of_them(self):
        pob = mock.MagicMock()
        pob.__enter__.return_value = pob

        def held(kind="build", level=95, goal="", hold=()):
            pob.load.return_value = pob.loadout.return_value = {"context": {"level": level}, "base": {"area": 2.0}}
            with mock.patch("jobs.current", return_value={"kind": kind}), mock.patch("builds.least", return_value=10.0), mock.patch("pob_headless.Pob", return_value=pob), mock.patch("builtins.print"):
                return aims.usual(mock.Mock(build="b.xml", loadout="Late"), goal, list(hold))
        self.assertEqual(held(), ["travel >= 10", "area >= 1.9"])
        self.assertEqual(held(hold=["max(3.7 * move, roll) >= 8"]), ["area >= 1.9"])
        self.assertEqual(held(goal="dps * area"), ["travel >= 10"])
        self.assertEqual(held(level=40), [], "a campaign stage has no minimum of its own for travel")
        self.assertEqual(held(kind="craft"), [])


class Saved(unittest.TestCase):
    def test_a_set_is_saved_replaced_and_dropped(self):
        kept = []
        with mock.patch.object(records, "save", lambda kind, row: kept.append(row)), mock.patch.object(records, "kept", lambda kind: list({r["id"].lower(): r for r in kept}.values())):
            aims.save("Maps", ["item: Belt"], hold=["move >= 1", "travel >= 10"])
            aims.save("maps", goal="dps * area")
            self.assertEqual(aims.saved("MAPS")["goal"], "dps * area")
            aims.save("Tries", ["item: Belt"], check_only=True)
            with self.assertRaises(aims.BadAim):
                aims.saved("Tries")
            with self.assertRaises(aims.BadFormula):
                aims.save("bad", hold=["move"])
            aims.save("maps", drop=True)
            self.assertEqual(aims.sets(), {})


if __name__ == "__main__":
    unittest.main()
