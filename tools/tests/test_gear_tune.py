#!/usr/bin/env python3
"""Tests of gear_tune.py on an example build: what must hold, legal results, and a written file with the same numbers.

  python tools/pob_headless.py setup && python tools/tests/test_gear_tune.py
"""
import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import gear_search  # noqa: E402
import gear_tune  # noqa: E402
from pob_headless import Pob  # noqa: E402

BOW = HERE.parent.parent / "examples" / "lightning-arrow-deadeye.xml"


def tune(*args) -> tuple[int, str]:
    out = io.StringIO()
    with mock.patch.object(sys, "argv", ["gear_tune.py", *map(str, args)]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = gear_tune.main()
    return code, out.getvalue()


def seen(build: Path) -> tuple[dict, dict]:
    with Pob() as pob:
        return pob.load(build)["base"], pob.describe()["items"]


class Parts(unittest.TestCase):
    def test_steps_add_up(self):
        a, b = {"dps": 100, "life": 50, "skills": {"Spark": {"hit": 10}}}, {"dps": 120, "life": 60, "skills": {"Spark": {"hit": 5}}}
        d = gear_tune.step(a, b)
        self.assertEqual(gear_tune.after(a, d, d), {"dps": 144, "life": 70, "skills": {"Spark": {"hit": 2.5}}})
        self.assertEqual(a["skills"]["Spark"]["hit"], 10, "the numbers it starts from stay")

    def test_two_changes_of_one_thing_dont_go_together(self):
        ring, boots = gear_tune.Move("a", {"Ring 1": "x"}), gear_tune.Move("b", {"Boots": "y"}, {(1, 2): "Scattershot"})
        self.assertIsNone(ring.beside(gear_tune.Move("c", {"Ring 1": "z"})))
        self.assertEqual(ring.beside(boots).change(), {"items": [{"slot": "Ring 1", "raw": "x"}, {"slot": "Boots", "raw": "y"}],
                                                       "gems": [{"group": 1, "index": 2, "name": "Scattershot"}]})


    def test_the_same_change_to_the_same_gear_is_measured_once(self):
        t, asked = gear_tune.Tune.__new__(gear_tune.Tune), []
        t.known, t.items, t.groups = {}, {"Boots": "old"}, {1: ["Spark"]}
        t.w = mock.Mock(map=lambda changes: asked.extend(changes) or [{"dps": len(asked)} for _ in changes])
        a, b = gear_tune.Move("a", {"Ring 1": "x"}), gear_tune.Move("another name for a", {"Ring 1": "x"})
        first = t.ask([a, b])
        self.assertEqual((len(asked), first[0]), (1, first[1]))
        t.items["Boots"] = "new"
        self.assertNotEqual(t.ask([a]), first[:1], "other gear, so another answer")
        t.items["Boots"] = "old"
        self.assertEqual((t.ask([a]), len(asked)), (first[:1], 2))

    def test_new_modifiers_can_be_worn_at_the_loadouts_level(self):
        """A level 20 crossbow got a modifier that asks for level 60: nine times the damage, for nobody."""
        got = {n: gear_tune.wearable(n) for n in ("Levels 1-20 (lvl 20)", "Levels 40-60 (lvl 60)", "Full juice (lvl 97)", "")}
        self.assertEqual(list(got.values()), [26, 76, 82, 82])
        self.assertEqual([n * 4 // 5 for n in list(got.values())[:2]], [20, 60])

    def test_a_jewel_with_four_modifiers_gets_no_fifth(self):
        """Three suffixes and a prefix left "room" for a second prefix."""
        t = gear_tune.Tune.__new__(gear_tune.Tune)
        new = {"text": "9% increased X", "generation_type": "prefix", "groups": ["X"], "ilvl": 1, "domain": "item"}
        t.gear = mock.Mock(bases={"Ruby": {"item_class": "Jewel", "mod_pool": "j"}}, families={"j": [new]})
        t.aims, t.items, t.held, t.uncounted, t.a = mock.Mock(**{"no.return_value": False, "line_stays.return_value": False}), {"Jewel 1": ""}, set(), set(), mock.Mock(best_rolls=False)
        mod = lambda n, side: {"lines": [n], "kind": "normal", "side": side, "text": f"m{n}", "groups": {f"g{n}"}}  # noqa: E731
        for sides, added in ((("prefix", "suffix", "suffix", "suffix"), False), (("prefix", "suffix", "suffix"), True)):
            lines = ["Rarity: RARE", "A", "Ruby", "Implicits: 0", *(f"m{n}" for n in range(4, 4 + len(sides)))]
            with mock.patch.object(gear_tune, "worn_mods", lambda raw, lines=lines, sides=sides: (lines, "Ruby", [mod(n, s) for n, s in enumerate(sides, 4)])):
                self.assertEqual(any("+9%" in m.said for m in t.modifiers("Jewel 1")), added, sides)

    def test_the_second_weapon_set_is_tuned_and_one_weapon_in_both_sets_changes_in_both(self):
        """A build that fights with set 2 had its greatswords left alone, and an open prefix on each: 24% damage."""
        self.assertLessEqual({"Weapon 1 Swap", "Weapon 2 Swap"}, set(gear_tune.TUNED))
        self.assertEqual(gear_tune.twins({"Weapon 1": "a", "Weapon 1 Swap": "a", "Weapon 2": "b", "Weapon 2 Swap": "c"}), {"Weapon 1 Swap": "Weapon 1"})
        t = gear_tune.Tune.__new__(gear_tune.Tune)
        t.items, t.open, t.corruptible, t.legacied, t.socketed, t.supported, t.picks = {"Weapon 1": "a", "Weapon 1 Swap": "a"}, [], [], [], [], [], []
        t.catalysed, t.a = ["Weapon 1"], mock.Mock()
        with mock.patch.object(t, "catalysts", lambda slot: [gear_tune.Move("better", {slot: "z"})]):
            self.assertEqual([(m.items, m.where) for m in t.moves()], [({"Weapon 1": "z", "Weapon 1 Swap": "z"}, {"Weapon 1", "Weapon 1 Swap"})])

    def test_a_bought_item_keeps_its_lines_and_a_locked_one_stays(self):
        """Both greatswords of a build were real copies: the search put an essence over a fractured line, beside a line already crafted."""
        t = gear_tune.Tune.__new__(gear_tune.Tune)
        t.held, t.uncounted, t.aims = set(), set(), mock.Mock(**{"line_stays.return_value": False, "no.return_value": False})
        text = "Rarity: RARE\n{}\nGreatsword\nItem Level: 82\nImplicits: 0\n{{fractured}}Adds 96 to 136 Cold Damage\n160% increased Physical Damage"
        for name, free in (("Searched", [False, True]), ("Listed 8a457fc4", [False, False])):
            lines, _, mods = gear_search.worn_mods(text.format(name))
            self.assertEqual([not t.stays("Weapon 1", lines, m) for m in mods], free, name)

    def test_corruptions_and_legacies_as_moves(self):
        belt = "Rarity: UNIQUE\nMageblood\nUtility Belt\nImplicits: 0\nLegacy of Jade\nLegacy of Jade\nLegacy of Ruby\nLegacy of Topaz"
        t = gear_tune.Tune.__new__(gear_tune.Tune)
        t.items, t.aims = {"Belt": belt}, mock.Mock(**{"no.return_value": False, "line_stays.return_value": False})
        t.a = mock.Mock(corruptions="worn", best_rolls=False)
        self.assertEqual(t.corruptions("Belt"), [], "it isn't corrupted")
        t.a.corruptions = "all"
        first = t.corruptions("Belt")
        self.assertTrue(first)
        t.items["Belt"] = first[0].items["Belt"]
        self.assertIn(" > ", t.corruptions("Belt")[0].said)
        said = {m.said for m in t.legacies("Belt")}
        self.assertIn("Belt: Legacy of Ruby, Legacy of Topaz > Legacy of Jade, Legacy of Jade", said)
        self.assertIn("Belt: Legacy of Ruby > Legacy of Gold", said)

    def test_what_only_an_essence_gives_is_offered_once_an_item(self):
        t = gear_tune.Tune.__new__(gear_tune.Tune)
        t.a, t.held, t.uncounted = mock.Mock(best_rolls=False), set(), set()
        t.aims = mock.Mock(**{"no.return_value": False, "line_stays.return_value": False})
        t.gear = gear_tune.gear_search.Rares(82, crafted=True)
        mace = "Rarity: RARE\nTry\nWarmonger Hammer\nItem Level: 82\nImplicits: 0\n{}"
        base = next(n for n, b in t.gear.bases.items() if b["mod_pool"] == "one-hand-maces")
        extra = lambda lines: [m.said for m in t.modifiers("Weapon 1") if "Damage as Extra Lightning" in m.said]  # noqa: E731
        t.items = {"Weapon 1": mace.replace("Warmonger Hammer", base).format("10% increased Attack Speed")}
        self.assertEqual(len(extra(t)), 1)
        t.items = {"Weapon 1": mace.replace("Warmonger Hammer", base).format("+2 to Level of all Attack Skills\n+100 to Accuracy Rating")}
        self.assertEqual(extra(t), [], "it has its one essence modifier, and that is no prefix")

    def test_a_line_pob_cant_count_stays_until_it_is_banned(self):
        t = gear_tune.Tune.__new__(gear_tune.Tune)
        lines, mod = ["30% chance to gain Nature's Archon"], {"text": "30% chance to gain Nature's Archon", "lines": [0]}
        t.held, t.uncounted, t.aims = set(), {("Weapon 1", lines[0])}, mock.Mock(**{"no.return_value": False, "line_stays.return_value": False})
        self.assertTrue(t.stays("Weapon 1", lines, mod))
        self.assertFalse(t.stays("Ring 1", lines, mod))
        t.aims.no.return_value = True
        self.assertFalse(t.stays("Weapon 1", lines, mod))

    def test_out_of_time_isnt_nothing_better(self):
        """A slow computer got through no round in its 15 seconds, and it said that nothing better was found (2026-12-30)."""
        for late, why in ((True, "Out of time"), (False, "Nothing better found")):
            t = mock.Mock(late=late, done=[], uncounted=set(), ending=set(), open=set())
            t.aims.others.return_value, t.w.checks = [], 7
            with self.subTest(why), mock.patch.object(gear_tune, "Tune", return_value=t):
                code, said = tune(BOW, "--loadout", "x")
                self.assertEqual(code, 0)
                self.assertIn(why, said)

    def test_which_sockets_are_empty(self):
        import affix_check
        sockets = affix_check.sockets_of
        rare = "Rarity: RARE\nX\nCorsair Coat\n{}Implicits: 0"
        self.assertEqual(sockets(rare.format("")), ["None", "None"])
        self.assertEqual(sockets(rare.format("Sockets: S S\nRune: Body Rune\n")), ["Body Rune", "None"])
        self.assertEqual(sockets(rare.format("Corrupted\n")), [], "a corrupted item gets no new socket")
        self.assertEqual(sockets(rare.format("{enchant}{rune}+6% to all Elemental Resistances\n")), [], "a rune without its name is not an empty socket")
        self.assertEqual(sockets("Rarity: UNIQUE\nThrillsteel\nSpired Greathelm\nImplicits: 0"), ["None"])
        self.assertEqual(sockets("Rarity: MAGIC\nX\nCorsair Coat\nImplicits: 0"), [])


class Ailments(unittest.TestCase):
    def test_a_support_that_ends_the_shock_isnt_measured_with_the_shock_on(self):
        """It took Elemental Focus for 14% more while the enemy stayed shocked in PoB, 36% of the damage (31 Dec 2026)."""
        t = gear_tune.Tune.__new__(gear_tune.Tune)
        t.groups, t.asked_for, t.aims = {1: ["Spark", "Controlled Destruction"]}, {(1, 2)}, gear_tune.aims.Aims()
        t.a = mock.Mock(lineage=False, payoff=False, keep_gems=set())
        for ailing, tried in (([], True), (["conditionEnemyShocked"], False)):
            t.ailing = ailing
            self.assertEqual(any("> Elemental Focus" in m.said for m in t.supports(1)), tried)
        self.assertIn("Elemental Focus", t.ending)


class Whole(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "tuned.xml"

    def test_better_legal_and_the_file_says_the_same(self):
        code, said = tune(BOW, "-o", self.out, "--minutes", 1, "--supports", "main")
        self.assertEqual(code, 0, said)
        self.assertIn("Wrote", said)   # says why when there is no file
        self.assertNotIn("WARNING", said)
        (old, had), (new, has) = seen(BOW), seen(self.out)
        self.assertGreater(new["dps"], old["dps"])
        self.assertGreaterEqual(new["ehp"], 0.969 * old["ehp"])
        for k in ("fire_res", "cold_res", "lightning_res"):
            self.assertGreaterEqual(new[k], min(75, old[k]), k)
        self.assertGreaterEqual(new["rarity"], min(100, old["rarity"]))
        for slot, raw in has.items():
            if raw != had.get(slot):
                self.assertEqual(set(gear_search.cannot_exist(raw)) - set(gear_search.cannot_exist(had[slot])), set(), slot)

    def test_a_goal_and_a_line_of_ones_own(self):
        old, had = seen(BOW)
        goal = round(old["life"] + 40)
        code, said = tune(BOW, "-o", self.out, "--minutes", 1, "--goal", "[Lightning Arrow].hit", "--hold", f"life >= {goal}", "--free", "ehp", "--keep", "Boots")
        self.assertEqual(code, 0, said)
        self.assertIn("Wrote", said)   # says why when there is no file
        new, has = seen(self.out)
        self.assertGreaterEqual(new["life"], goal)
        self.assertEqual(has["Boots"], had["Boots"])

    def test_a_modifier_that_stays_and_one_that_is_banned(self):
        _, had = seen(BOW)
        line = gear_search.worn_mods(had["Gloves"])[2][0]["text"].split(" / ")[0]
        words = re.sub(r"[-+\d.%() ]*", "", line, count=1)
        code, said = tune(BOW, "-o", self.out, "--minutes", 0.25, "--slots", "Gloves", "--best-rolls", "--desecrated", "--bases", "--keep", f"modifier: Gloves = {words}", "--ban", "modifier: Attack Speed")
        self.assertEqual(code, 0, said)
        self.assertNotRegex(said, r"> .*Attack Speed")
        if self.out.exists():
            _, has = seen(self.out)
            self.assertIn(words, has["Gloves"])
            self.assertEqual(set(gear_search.cannot_exist(has["Gloves"])) - set(gear_search.cannot_exist(had["Gloves"])), set())

    def test_what_it_cant_do_is_said_at_once(self):
        for args, why in ((("--goal", "dsp"), "no number is called"), (("--slots", "Rign 1"), "nothing is worn in Rign 1"), (("--loadout", "Nope"), "Nope"),
                          (("--pick", "passive: x"), "a pick is"), (("--keep", "item: Goldrim"), "nothing in this loadout fits"), (("--supports", "Fireball"), "no enabled skill is called")):
            with self.subTest(args):
                code, said = tune(BOW, *args)
                self.assertEqual(code, 1)
                self.assertRegex(said, re.escape(why))

    def test_a_dead_pob_leaves_what_was_found(self):
        """Memory ran out after 12 minutes and the whole search was lost (2026-12-30)."""
        said = []
        t = gear_tune.Tune.__new__(gear_tune.Tune)
        t.say, t.began, t.end, t.now, t.done = said.append, 0.0, 0.0, {}, ["Ring 1: better"]
        t.told, t.w = (lambda m: ""), mock.Mock(checks=5)
        with mock.patch.object(t, "climb", side_effect=gear_tune.PobError("PoB stopped")):
            t.run()
        self.assertEqual(t.done, ["Ring 1: better"])
        self.assertTrue(any("STOPPED EARLY" in x for x in said))


if __name__ == "__main__":
    unittest.main()
