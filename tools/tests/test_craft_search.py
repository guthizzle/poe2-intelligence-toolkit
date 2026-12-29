#!/usr/bin/env python3
"""Crafts judged by real sales: what a sale brings, the known mistakes, and whole crafts played with a made-up item type.

    python tools/tests/test_craft_search.py

Needs Node for the played ones. No network, and nothing is written to the real private folder.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import craft_search as cs  # noqa: E402

COSTS = {"Orb of Augmentation": 0.1, "Greater Orb of Augmentation": 0.1, "Chaos Orb": 0.05, "Exalted Orb": 0.1}
MODS = [{"id": i, "side": side, "src": "roll", "level": 1, "tier": 1, "family": i, "groups": [i], "text": text, "weight": weight} for i, side, text, weight in (
    ("Phys", "prefix", "(50-60)% increased Physical Damage", 100), ("Acc", "prefix", "+(50-60) to Accuracy Rating", 300),
    ("Skill", "suffix", "+4 to Level of all Melee Skills", 100))]
STICK = {"name": "Oak Stick", "pool": "sticks", "kind": "Warstaff", "level": 1, "implicits": [], "rate": 1.0, "hit": {"Physical": [400, 400]}}
GUIDE = {"base": "Oak Stick", "ilvl": 80, "start": {"rarity": "magic", "mods": [{"is": "+# to level of all melee skills", "min": 4}]}, "steps": [
    {"id": "clean", "title": "Clean", "use": "Exalted Orb", "when": {"rarity": "rare"}, "next": [{"go": "aug"}]},
    {"id": "aug", "title": "Augment", "use": "Orb of Augmentation", "when": {"rarity": "magic"}, "next": [
        {"if": {"last": {"is": "#% increased physical damage"}}, "say": "A hit.", "go": "done"}, {"say": "List the miss at 1 div.", "go": "new"}]}]}
CRAFT = {"id": "stick", "status": "make", "list_at": "10 div", "buy": [{"id": "base", "most": "10 chaos", "search": {"item": "Oak Stick"}}], "proof": "Asks only.",
         "prices": {"head": ["Damage", "List at"], "rows": [["600 or more", "10 div"], ["500 to 599", "4 div"], ["under 500", "1 div"]]}}


def sold(base, list_, div, how="about", under=None):
    return {"base": base, "list": list_, "sold": div, "how": how, "under": under}


class Shares(unittest.TestCase):
    def test_no_sales_leave_the_usual_share(self):
        self.assertAlmostEqual(cs.shares([])["all"], 0.675, places=2)

    def test_a_base_follows_its_own_sales_and_the_others_a_little(self):
        got = cs.shares([sold("Club", 20, 6)] * 5)
        self.assertLess(got["bases"]["Club"], 0.5)
        self.assertTrue(got["bases"]["Club"] < got["all"] < 0.675)

    def test_an_item_that_stays_unsold_lowers_the_share(self):
        got = cs.shares([sold("Club", 20, None, None, 10)] * 3)
        self.assertLess(got["bases"]["Club"], 0.6)

    def test_nobody_pays_more_than_is_asked_and_dear_items_need_their_own_proof(self):
        got = cs.sale("Staff", cs.learn([sold("Staff", 10, 12)] * 6))
        self.assertEqual((got["share"], got["upto"]), (1, 10))
        self.assertLess(got["above"], 1)

    def test_each_sale_is_scored_without_itself(self):
        got = cs.compared([sold("Club", 20, 6), sold("Club", 10, 3), sold("Club", 30, 9)])
        self.assertEqual(got["n"], 3)
        self.assertLess(got["new"], got["old"])


class Mistakes(unittest.TestCase):
    BASES = {"Oak Stick": {"name": "Oak Stick", "mod_pool": "sticks", "implicits": []}}

    def found(self, craft, next_=()):
        with mock.patch.object(cs.craft_rules, "bases", return_value=self.BASES), mock.patch.object(cs, "rolls", return_value={"# to level of all melee skills": 4, "adds # to # fire damage": 100}), \
                mock.patch.object(cs, "hits", return_value={"Oak Stick": {"Physical": [1, 2], "Lightning": [1, 9]}}):
            return cs.mistakes({"crafts": [{**CRAFT, **craft}], "next": list(next_)})

    def test_a_modifier_the_base_cannot_have(self):
        wrong, _ = self.found({"searches": [{"id": "x", "search": {"item": "Oak Stick", "mod": ["+50 to Spirit", "+7 to Level of all Melee Skills", "fractured: Adds 40 to 60 Fire Damage ::", "# Fractured Modifiers :: 1:1"]}}]})
        self.assertEqual(len(wrong), 2)

    def test_prices_for_a_mix_of_bases_and_elemental_damage_left_out(self):
        _, unsure = self.found({"searches": [{"id": "x", "search": {"category": "warstaff", "filter": ["dps=500:"]}}, {"id": "y", "search": {"item": "Oak Stick", "filter": ["pdps=500:"]}}]})
        self.assertEqual(len(unsure), 2)

    def test_asks_have_to_be_called_unproven(self):
        self.assertTrue(self.found({}, [{"id": "stick"}])[1])
        self.assertFalse(self.found({}, [{"id": "stick", "note": "Unproven."}])[1])
        self.assertTrue(self.found({}, [{"id": "stick", "note": "A gamble."}])[1])

    def test_a_sale_of_something_else_is_no_proof(self):
        self.assertTrue(cs.claims_sale("You sold two for 5 div."))
        self.assertFalse(cs.claims_sale("You sold the smaller one for 5 div. No bigger sale has been seen."))
        self.assertFalse(cs.claims_sale("Asks only: 19 finished ones."))


@unittest.skipUnless(shutil.which("node"), "left out: needs Node")
class Played(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        sim = Path(folder.name) / "crafting" / "sim"
        sim.mkdir(parents=True)
        (sim / "index.json").write_text(json.dumps({"bases": [STICK], "opens": {}, "prices": {"div": COSTS}}), encoding="utf-8")
        (sim / "sticks.json").write_text(json.dumps({"pool": "sticks", "kind": "Warstaff", "class": "Sticks", "mods": MODS, "essences": {}, "runes": {}}), encoding="utf-8")
        patch = mock.patch.object(cs.paths, "private", lambda *p: Path(folder.name, *p))
        patch.start()
        self.addCleanup(patch.stop)

    def crafts(self, share=0.5, **craft):
        return cs.ready({"crafts": [{**CRAFT, **craft}]}, {"stick": GUIDE}, COSTS, {"all": share, "bases": {}}, runs=2000)

    def test_profit_is_chance_times_price_times_share_less_cost(self):
        x = cs.played(self.crafts(), COSTS, "route")[0]
        # Starts at the step that fits a magic item. A hit, 1 in 4, has 600 damage or more: 10 div. A miss is laid aside at 1 div. The base costs 0.5, the orb 0.1.
        self.assertAlmostEqual(x["net"], (0.25 * 10 + 0.75 * 1) * 0.5 - 0.6, delta=0.15)
        self.assertAlmostEqual(x["breaks"], x["net"] + 0.5, places=6)
        self.assertAlmostEqual(x["loses"], 0.75, delta=0.04)
        self.assertEqual(x["net"], cs.played(self.crafts(), COSTS, "route")[0]["net"])

    def test_an_unreadable_price_table_counts_the_lowest_listed_price(self):
        x = cs.played(self.crafts(prices=None, list_at="4 to 9 div"), COSTS, "route")[0]
        self.assertEqual(x["rows"]["finished"]["list"], 4)

    def test_a_change_is_only_taken_when_it_helps(self):
        x = cs.played(self.crafts(), COSTS, "search", seconds=20)[0]
        self.assertGreaterEqual(x["best"]["net"], x["net"])
        self.assertTrue(all(p["gain"] > 0 for p in x["path"]))

    def test_an_item_gets_the_price_of_the_table_before_it_sells(self):
        mods = "F:+4 to Level of all Melee Skills {S1} | 55% increased Physical Damage {P1}"
        with mock.patch.object(cs.price_error, "readable", return_value="Oak Stick"):
            rows = cs.told({"crafts": [CRAFT]}, {"stick": GUIDE}, COSTS, {"a": {"base": "Oak Stick", "mods": mods}}, "2026-01-01T00:00Z")
        self.assertEqual([(r["id"], r["craft"], r["row"], r["list"]) for r in rows], [("a", "stick", "600", 10)])


if __name__ == "__main__":
    unittest.main()
