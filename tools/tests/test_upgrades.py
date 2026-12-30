#!/usr/bin/env python3
"""Tests for upgrades.py on a made-up build. Needs PoB: tools/pob_headless.py setup."""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import affix_check  # noqa: E402
import make_build  # noqa: E402
import upgrades as up  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

NAME = "Endgame (lvl 92)"
RING = ("Rarity: RARE\nMade Up\nSapphire Ring\nItem Level: 60\nImplicits: 1\n+25% to Cold Resistance\n+100 to maximum Life\n+10 to maximum Mana\n"
        "+20% to Fire Resistance\n+20% to Lightning Resistance\n+20 to Dexterity")
FINE = {"dps": 100.0, "ehp": 100.0, "move": 1.0, "fire_res": 75, "cold_res": 75, "lightning_res": 75, "chaos_res": 50, "rarity": 100, "spirit_unreserved": 0, "spirit": 0,
        "str": 10, "dex": 10, "int": 10, "req_str": 10, "req_dex": 10, "req_int": 10, "mana": 10, "mana_regen": 5, "mana_leech": 0, "mana_cost_ps": 5,
        "life_regen": 10, "life_leech": 0, "life_cost_ps": 0}
NEED = {"rarity": 100, "chaos": 50, "recovery": 8}


def plan():
    p = copy.deepcopy(make_build.EXAMPLE)
    p["loadouts"][0] |= {"name": NAME}
    p["loadouts"][0]["items"] |= {"Ring 1": {"base": "Sapphire Ring", "mods": ["+10 to maximum Mana"]}, "Boots": {"base": "Rawhide Boots", "mods": [], "runes": ["Lesser Body Rune"]}}
    return p


class Texts(unittest.TestCase):
    def test_a_modifier_takes_a_place_and_the_item_stays_one_that_can_exist(self):
        fire = {"text": "+(41-45)% to Fire Resistance", "ilvl": 82}
        have = up.affixes(RING)
        self.assertEqual([text for _, text in have], RING.split("\n")[6:])
        new = up.with_mod(RING, fire, have[2][0])
        self.assertIn("+43% to Fire Resistance", new)
        self.assertNotIn("+20% to Fire Resistance", new)
        self.assertIn("Item Level: 82", new)
        self.assertEqual(up.faults(new), 0)
        self.assertGreater(up.faults(up.with_mod(RING, fire, [])), 0, "a fourth suffix, and two of one group")

    def test_corrupting_and_anointing_add_a_line_above_the_modifiers(self):
        text = up.corrupted(RING, "(20-30)% increased Damage")
        self.assertIn("Implicits: 2\n{enchant}25% increased Damage\n+25% to Cold Resistance", text)
        self.assertTrue(text.endswith("\nCorrupted"))
        twice = up.anointed(up.anointed(RING, "Raw Power"), "Mana Blessing")
        self.assertIn("Implicits: 2\n{enchant}Allocates Mana Blessing", twice)
        self.assertNotIn("Raw Power", twice)


class Judging(unittest.TestCase):
    def test_what_a_change_may_not_break(self):
        self.assertEqual(up.broken(FINE, FINE, NEED), [])
        for change in ({"fire_res": 70}, {"chaos_res": 20}, {"rarity": 80}, {"dex": 5}, {"spirit_unreserved": -5}, {"mana_cost_ps": 9}, {"life_regen": 1}):
            with self.subTest(change):
                self.assertEqual(len(up.broken({**FINE, **change}, FINE, NEED)), 1)
        self.assertEqual(len(up.broken(None, FINE, NEED)), 1)

    def test_what_was_short_already_is_not_blamed_on_the_change(self):
        was = {**FINE, "fire_res": 40, "mana_cost_ps": 50, "dex": 5}
        self.assertEqual(up.broken({**was, "dps": 120.0}, was, NEED), [])
        self.assertEqual(len(up.broken({**was, "fire_res": 30}, was, NEED)), 1)
        self.assertEqual(up.broken({**was, "mana_cost_ps": 80}, was, NEED), [], "a dearer skill is shown, not judged")
        self.assertEqual(len(up.broken({**was, "mana_regen": 2}, was, NEED)), 1, "a build that runs dry gives up no mana")
        almost = {**FINE, "mana_cost_ps": 5.1}
        self.assertEqual(up.broken(almost, almost, NEED), [])
        self.assertEqual(len(up.broken({**almost, "mana_cost_ps": 9}, almost, NEED)), 1)


class Budget(unittest.TestCase):
    """The plan on made-up numbers: what a set gains is the sum of its parts, except that boots and gloves only work together."""
    PRICES = {"Amulet": 9.0, "Ring": 5.0, "Belt": 5.0, "Boots": 1.0, "Gloves": 1.0}
    GAIN = {"Amulet": 0.30, "Ring": 0.20, "Belt": 0.18, "Boots": 0.02, "Gloves": 0.02}

    def setUp(self):
        u = self.u = up.Upgrades.__new__(up.Upgrades)
        u.was, u.need, u.told_prices, u.a = FINE, NEED, [], mock.Mock(minutes=1)
        u.w = mock.Mock()
        u.w.map = lambda tries: [self.score({i["slot"] for i in t["items"]}) for t in tries]
        u.cost = lambda s: (self.PRICES[s.slot], "")
        self.options = u.measure([[up.Step("rune", s, s, {s: "x"})] for s in self.PRICES])
        patch = mock.patch.object(up.Upgrades, "late", False)
        patch.start()
        self.addCleanup(patch.stop)

    def score(self, slots):
        gain = sum(self.GAIN[s] for s in slots) + (0.25 if {"Boots", "Gloves"} <= slots else 0)
        return {**FINE, "dps": 100 * up.mana_fix.math.exp(gain)}

    def names(self, chosen):
        return {o.steps[0].slot for o in chosen}

    def test_two_cheaper_changes_beat_the_best_single_one(self):
        self.assertEqual(self.names(self.u.shopping(self.options[:3], 10)), {"Amulet"})
        self.assertEqual(self.names(self.u.plan(self.options[:3], 10)[0]), {"Ring", "Belt"})

    def test_what_only_pays_together_is_found_and_the_money_is_enough(self):
        for money, best in ((2, {"Boots", "Gloves"}), (7, {"Boots", "Gloves", "Ring"}), (12, {"Boots", "Gloves", "Ring", "Belt"}), (0.5, set())):
            with self.subTest(money):
                chosen, _ = self.u.plan(self.options, money)
                self.assertEqual(self.names(chosen), best)
                self.assertLessEqual(sum(self.u.bill(o) for o in chosen), money)

    def test_a_change_without_a_price_is_left_out_and_the_order_keeps_every_step(self):
        self.u.found = self.options
        self.u.cost = lambda s: (None if s.slot == "Ring" else self.PRICES[s.slot], "")
        self.assertEqual(self.names(self.u.priced([], 100)), set(self.PRICES) - {"Ring"})
        order = self.u.in_order(self.options[3:] + self.options[:1])
        self.assertEqual(self.names(order), {"Boots", "Gloves", "Amulet"})
        self.assertEqual([f.worth for f in order], sorted(f.worth for f in order))

    def test_your_own_price_comes_first(self):
        u = up.Upgrades.__new__(up.Upgrades)
        u.told_prices = [("amulet: +3 to level", 12.0)]
        self.assertEqual(u.cost(up.Step("rare", "Amulet", "+3 to Level of all Spell Skills", {"Amulet": RING}))[0], 12)
        self.assertEqual(u.cost(up.Step("attributes", "Tree", "2 attribute passives"))[0], 0)
        self.assertIsNone(u.cost(up.Step("corruption", "Amulet", "corrupted"))[0])


class Gems(unittest.TestCase):
    def test_steps_that_go_together_and_those_that_dont(self):
        a = up.Step("support", "Spark", "", gems={(1, 2): "Rage II"}, name="Rage II")
        self.assertTrue(a.clashes(up.Step("support", "Spark", "", gems={(1, 2): "Heft"}, name="Heft")), "one place")
        self.assertTrue(a.clashes(up.Step("support", "Spark", "", gems={(1, 3): "Rage III"}, name="Rage III")), "one kind of support")
        self.assertFalse(a.clashes(up.Step("support", "Spark", "", gems={(1, 3): "Heft"}, name="Heft")))

    def test_what_is_given_back_leaves_the_tree_in_one_piece(self):
        #  1 - 2 - 3 - 4   and   2 - 5,   with 6 to take behind 4 and 7 behind 5
        graph = {1: {2}, 2: {1, 3, 5}, 3: {2, 4}, 4: {3, 6}, 5: {2, 7}, 6: {4}, 7: {5}}
        tree = up.Leaves(graph, 1, {1, 2, 3, 4, 5}, [4, 5, 3])
        self.assertEqual(tree.given_back({6}), [5], "6 hangs on 4")
        self.assertEqual(tree.given_back({7}), [4])
        steps = [up.Step("passive", "Tree", "", take=(7,), tree=tree)]
        self.assertEqual(up.changes(steps), {"add": [7], "remove": [4]})
        self.assertIsNone(tree.given_back({6, 7}))
        both = [*steps, up.Step("passive", "Tree", "", take=(6,), tree=tree)]
        self.assertFalse(up.possible(both), "each alone can be had, both can't")
        asked = []
        x = up.Upgrades.__new__(up.Upgrades)
        x.w = mock.Mock(map=lambda rows: asked.extend(rows) or [None for _ in rows])
        x.need, x.was = {}, {}
        self.assertEqual(x.tried([both, steps]), [None, None])
        self.assertEqual(len(asked), 1)

    def test_an_item_as_the_game_copies_it(self):
        text = up.as_copied(up.corrupted(RING, "10% increased Damage") + "\n")
        self.assertIn("Rarity: Rare\nMade Up\nSapphire Ring\n--------\n10% increased Damage (enchant)\n+25% to Cold Resistance (implicit)\n--------\n+100 to maximum Life", text)
        self.assertEqual(up.market.read_item(text)["base"], "Sapphire Ring")


def up_lines(said):
    return [x for lines in json.loads(said)["not_offered_away"].values() for x in lines]


class Whole(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.folder = Path(folder.name)
        cls.build = cls.folder / "build.xml"
        make_build.make(plan(), cls.build)

    def run_tool(self, *argv):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["x", str(self.build), "--loadout", NAME, *map(str, argv)]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = up.main()
        return code, out.getvalue()

    def test_every_change_is_legal_and_the_order_adds_up_in_the_saved_file(self):
        new = self.folder / "new.xml"
        code, said = self.run_tool("--json", "--steps", "3", "--keep", "Belt", "-o", new)
        self.assertEqual(code, 0, said)
        got = json.loads(said)
        self.assertTrue(got["singles"])
        for f in got["singles"] + got["groups"] + got["order"]:
            for c in f["changes"]:
                self.assertTrue(c["price"])
                self.assertNotIn("Belt", c["items"])
                for raw in c["items"].values():
                    self.assertEqual([x for x in affix_check.check_item(raw) if x[0] == "FAIL"], [], raw)
        dps = [f["worth"] for f in got["order"]]
        self.assertEqual(dps, sorted(dps), "each step stands on the ones before")
        with Pob() as pob:
            pob.load(new)
            self.assertAlmostEqual(pob.loadout(NAME)["base"]["dps"] / got["order"][-1]["dps"], 1, places=3)
        self.assertEqual(self.run_tool("-o", new)[0], 2, "it never writes over a build")

    def test_an_attribute_passive_is_turned_and_turned_back(self):
        with Pob() as pob:
            pob.load(self.build)
            was = pob.loadout(NAME)["base"]
            node = next(n for n in pob.view()["nodes"] if n.get("attribute"))
            to = next(a for a in up.ATTRS if a != node["name"])
            m = pob.swap(attributes=[{"id": node["id"], "to": to}])
            self.assertGreater(m[up.ATTRS[to]], was[up.ATTRS[to]])
            self.assertEqual(pob.swap(), was)
            with self.assertRaises(PobError):
                pob.swap(attributes=[{"id": node["id"], "to": "Luck"}])

    def test_a_plan_stays_in_its_budget_and_is_never_worse_than_single_changes(self):
        code, said = self.run_tool("--json", "--budget", "3", "--slot", "Ring 1,Boots", "--price", "Ring 1: =1")
        self.assertEqual(code, 0, said)
        got = json.loads(said)
        self.assertTrue(got["order"])
        self.assertLessEqual(got["spent"], 3)
        self.assertGreaterEqual(got["order"][-1]["worth"], got["one_at_a_time"]["worth"])
        self.assertEqual(self.run_tool("--budget", "3", "--price", "Ring")[0], 2)

    def test_supports_and_passives_are_offered_and_written(self):
        new = self.folder / "gems.xml"
        code, said = self.run_tool("--json", "--kinds", "support,passive", "--steps", "2", "-o", new)
        self.assertEqual(code, 0, said)
        got = json.loads(said)
        kinds = {c["kind"] for f in got["singles"] for c in f["changes"]}
        self.assertIn("support", kinds)
        self.assertLessEqual(kinds, {"support", "passive"})
        gems = [n for f in got["order"] for c in f["changes"] for _, _, n in c.get("gems", [])]
        x, was = make_build.plan_of(new)["loadouts"][0], make_build.plan_of(self.build)["loadouts"][0]
        self.assertTrue(gems)
        self.assertTrue(set(gems) <= {g["name"] for s in x["skills"] for g in s["gems"]})
        self.assertEqual(len(x["passives"]), len(was["passives"]), "a passive taken is a passive given back")
        with Pob() as pob:
            pob.load(new)
            self.assertAlmostEqual(pob.loadout(NAME)["base"]["dps"] / got["order"][-1]["dps"], 1, places=2)

    def test_a_unique_worn_for_what_pob_cant_count_is_not_offered_away(self):
        for more, there in (((), {"Belt"}), (("--replace", "Belt"), set())):
            code, said = self.run_tool("--json", "--kinds", "unique", "--slot", "Belt", "--steps", "0", *more)
            self.assertEqual(code, 0, said)
            got = json.loads(said)
            self.assertEqual(set(got["not_offered_away"]), there)
        self.assertTrue(any("Rare monster" in x for x in up_lines(self.run_tool("--json", "--kinds", "unique", "--slot", "Belt", "--steps", "0")[1])))

    def test_the_way_to_a_finished_build(self):
        p = plan()
        x = p["loadouts"][0]
        x["items"]["Ring 1"] = RING
        x["items"]["Boots"] = "Rarity: RARE\nMade Up\nRawhide Boots\nItem Level: 82\nImplicits: 0\n+100 to maximum Life"
        x["skills"][0]["gems"] = ["Spark", "Elemental Focus"]
        x["skills"].append({"gems": ["Fireball"], "level": 9})
        x["passives"] = [*x["passives"], "Lightning Rod"]
        done = self.folder / "done.xml"
        make_build.make(p, done)
        code, said = self.run_tool("--json", "--target", done)
        self.assertEqual(code, 0, said)
        got = json.loads(said)
        words = [o["what"] for o in got["order"]]
        self.assertEqual(len(words), 5, words)
        for w in ("Ring 1: Made Up, Sapphire Ring", "Spark: Elemental Focus in place of Controlled Destruction", "Fireball: a new skill", "The tree: "):
            self.assertTrue(any(x.startswith(w) for x in words), (w, words))
        self.assertAlmostEqual(got["order"][-1]["dps"], got["finished"], places=3)
        self.assertEqual(json.loads(self.run_tool("--json", "--target", self.build)[1])["order"], [])

    def test_every_corruption_of_one_unique(self):
        code, said = self.run_tool("--json", "--corruptions", "Belt")
        self.assertEqual(code, 0, said)
        got = json.loads(said)
        self.assertGreater(len(got["outcomes"]), 5)
        self.assertIsNone(got["without"], "this Headhunter isn't corrupted")
        self.assertIn("+35 to maximum Life", {x["line"] for x in got["outcomes"]})
        life = next(x for x in got["outcomes"] if x["line"] == "+35 to maximum Life")
        self.assertGreater(life["ehp"], got["now"]["ehp"])

    def test_an_unknown_slot_is_named(self):
        self.assertEqual(self.run_tool("--slot", "Nose")[0], 1)


if __name__ == "__main__":
    unittest.main()
