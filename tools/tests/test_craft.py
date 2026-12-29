#!/usr/bin/env python3
"""Tests for the route finder: its engine on a made-up item type, the price caps, and that a saved route reads back whole.

  python tools/tests/test_craft.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import craft  # noqa: E402
import craft_page  # noqa: E402
import craft_market as market  # noqa: E402
import price_match  # noqa: E402
import route_finder  # noqa: E402

MODS = [("Phys1", "prefix", 60, "Phys", "(50-60)% increased Physical Damage", 100), ("Phys2", "prefix", 1, "Phys", "(10-20)% increased Physical Damage", 900),
        ("Acc1", "prefix", 1, "Acc", "+(50-60) to Accuracy Rating", 1000), ("Dex1", "suffix", 1, "Dex", "+(20-30) to Dexterity", 1000), ("Speed1", "suffix", 1, "Speed", "(20-25)% increased Attack Speed", 1000)]
COST = {"Orb of Transmutation": 0.01, "Orb of Augmentation": 0.01, "Orb of Annulment": 0.2, "Regal Orb": 0.1}


def engine(folder: str) -> route_finder.Engine:
    file = {"pool": "sticks", "kind": "Warstaff", "class": "Sticks", "essences": {}, "runes": {},
            "mods": [{"id": i, "side": s, "src": "roll", "level": lv, "tier": 1, "family": f, "groups": [f], "text": t, "weight": w} for i, s, lv, f, t, w in MODS]}
    index = {"bases": [{"name": "Oak Stick", "pool": "sticks", "kind": "Warstaff", "level": 1, "implicits": [], "rate": 1.5, "hit": {"Physical": [40, 60]}}], "opens": {}, "prices": {"div": COST}}
    Path(folder, "sticks.json").write_text(json.dumps(file), encoding="utf-8")
    Path(folder, "index.json").write_text(json.dumps(index), encoding="utf-8")
    e = route_finder.Engine()
    e("open", sim=folder, base="Oak Stick", cost=COST, classes={"Phys1/roll": "P02"}, ilvl=82, finish=[])
    return e


class Engine(unittest.TestCase):
    """Only the big physical line is worth anything: 1 white in 20 gets it, and an Orb of Annulment clears a miss."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.e = engine(self.folder.name)
        self.addCleanup(self.e.run.stdout.close)
        self.addCleanup(self.e.run.stdin.close)
        self.addCleanup(self.e.run.wait)
        self.addCleanup(self.e.run.kill)

    def plan(self, price: float) -> tuple[float, dict]:
        start = {"rarity": "normal", "lines": [], "cost": 0.05}
        seen = self.e("explore", starts=[start], most=300, seconds=5)
        sell = {s["key"]: price if "P02" in s["key"] else 0.02 for s in seen["items"]}
        return self.e("solve", sell=sell, starts=seen["from"], dear=0)["worth"][seen["from"][0]], start

    def test_a_dear_goal_is_rolled_for_and_a_cheap_one_is_not(self):
        rich, start = self.plan(50.0)
        self.assertGreater(rich, 30)
        played = self.e("play", start=start, tries=400, seed=3, budget=1e9)["out"]
        hit = sum(any("Physical" in x[0] and x[4] != "x" for x in o["lines"]) for o in played)
        self.assertGreater(hit, 300, "a miss is worked on, not dropped")
        poor, _ = self.plan(0.03)
        self.assertLess(poor, 0.1)

    def test_every_point_says_where_it_leads(self):
        _, start = self.plan(50.0)
        places = self.e("plan", start=start, least=0.001)
        for p in places:
            self.assertEqual(bool(p["do"]), bool(p["to"]), p["key"])
            if p["to"]:
                self.assertAlmostEqual(sum(q for _, q in p["to"]), 1, places=6)

    def test_what_the_game_refuses_is_never_tried(self):
        found = self.plan(50.0)[1]
        first = self.e("choices", start=found, most=9)
        self.assertTrue(first and all(x["use"] == "Orb of Transmutation" for x in first), first)


class Prices(unittest.TestCase):
    """The model's price is capped by what a buyer could take instead."""

    def pricer(self, model: float, listed: list[tuple[float, float]]) -> market.Pricer:
        p = object.__new__(market.Pricer)
        p.models = [mock.Mock(estimate=lambda item: model)]
        p.same = [{"div": div, "features": {"es": good}} for div, good in sorted(listed)]
        return p

    def price(self, *a):
        with mock.patch.object(price_match, "as_good", lambda mine, other: other["es"] >= mine["es"]):
            return self.pricer(*a).item({"features": {"es": 5}})

    def test_the_second_cheapest_as_good_is_the_most_it_brings(self):
        self.assertEqual(self.price(40, [(3, 9), (10, 6), (20, 7), (1, 2)]), (10, 10))
        self.assertEqual(self.price(4, [(3, 9), (10, 6)]), (4, 10))

    def test_better_than_anything_listed(self):
        self.assertEqual(self.price(40, [(10, 3), (30, 4), (60, 2)]), (30, None))
        self.assertEqual(self.price(40, []), (24, None))


    def test_a_weak_item_never_costs_what_only_strong_ones_ask(self):
        """All saved listings came from a search for strong ones: nothing shows that anybody pays for a weak one."""
        strong = [(15 + n, 20) for n in range(12)]
        self.assertEqual(self.price(40, strong)[0], 0.0)
        self.assertEqual(self.price(40, [(2, 4), (1, 3), *strong])[0], 1)


class Saved(unittest.TestCase):
    def test_a_run_and_a_try_read_back_whole(self):
        run = {"id": "stick--magic@1", "craft": "stick--magic", "at": "2099-01-01T00:00:00Z", "name": "Oak Stick from a magic one", "base": "Oak Stick", "pool": "sticks", "start": "+4 to X", "start_rarity": "magic", "item_level": 82,
               "start_cost": 1.0, "start_most": 6.0, "start_listed": 3, "profit": 5.0, "promised": 4.0, "error": 0.5, "typical": 4.0, "loses": 0.1, "spent": 2.0, "spent_bad": 4.0, "sells_day": 9.0, "buyers_pool": "sticks", "proof": "market", "profit_day": 20.0,
               "priced_at": "2026-01-01T00:00Z", "places": [{"n": 1, "looks": "a", "role": "go on", "use": "Regal Orb", "marks": None, "cost": 0.1, "met": 1, "worth": 6, "sells": 1}, {"n": 2, "looks": "b", "role": "sell", "use": None, "met": 0.9, "worth": 7, "sells": 7}],
               "omens": [{"n": 1, "omen": "Omen of Dextral Coronation"}], "lines": [{"n": 1, "at_line": 1, "text": "+4 to X", "side": "suffix", "made": "roll", "locked": 0, "good": "+4 to X"}],
               "leads": [{"n": 1, "to_n": 2, "chance": 0.9}, {"n": 1, "to_n": None, "chance": 0.1}], "basis": [{"what": "odds", "basis": "community", "says": "x", "ref": "craft_weight", "seen": None}]}
        code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import craft; craft.save([json.loads(sys.argv[2])]); r = craft.route('stick--magic'); "
                "print(json.dumps([len(craft.best()), len(craft.best(bank=3)), r['places'][0]['omens'], r['places'][0]['to'], len(r['basis']), craft.steps(r), craft.headline(r)]))")
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run([sys.executable, "-c", code, str(ROOT / "tools"), json.dumps(run)], capture_output=True, text=True, env={**os.environ, "POE2_DATA_DIR": folder})
        self.assertEqual(done.returncode, 0, done.stderr)
        every, small, omens, to, basis, steps, head = json.loads(done.stdout.strip().splitlines()[-1])
        self.assertEqual((every, small, omens, to, basis), (1, 0, ["Omen of Dextral Coronation"], [[2, 0.9], [None, 0.1]], 1))
        self.assertIn("Use Regal Orb with Omen of Dextral Coronation", steps[1])
        self.assertIn("unproven", head)

    def test_the_id_of_a_craft_never_holds_a_roll(self):
        ids = {craft.craft_id("Oak Stick", {"rarity": "magic", "lines": [{"text": t}, {"text": "+4 to Level of all Melee Skills"}]}) for t in ("12% increased Physical Damage", "15% increased Physical Damage")}
        self.assertEqual(len(ids), 1)
        self.assertIn("p4-to-level", ids.pop())


class ForTheApp(unittest.TestCase):
    def test_a_price_is_a_whole_number_of_one_currency_and_never_more(self) -> None:
        for div, want in ((12.9, (12, "divine")), (3, (3, "divine")), (2.99, (59, "chaos")), (0.05, (1, "chaos")), (0.01, (1, "exalted"))):
            self.assertEqual(tuple(craft_page.asked(div, 0.05).values()), want)

    def test_a_search_asks_for_the_least_that_counts(self) -> None:
        for text, good, want in (("24% increased Attack Speed", "(20-22)% increased Attack Speed or better", "20% increased Attack Speed"), ("Adds 101 to 181 Fire Damage", "another good line", "Adds 90 to 162 Fire Damage"),
                                 ("+4 to Level of all Melee Skills", "+3 to Level of all Melee Skills or better", "+4 to Level of all Melee Skills")):
            self.assertEqual(craft_page.least({"text": text, "good": good}), want)


class ByHand(unittest.TestCase):
    def test_a_loop_costs_what_its_chance_says(self):
        places = [{"use": "Bone", "cost": 1.0, "to": [(2, 0.1), (1, 0.9)]}, {"use": None, "cost": 0, "to": []}]
        r = craft.played(places, 2.0, [20.0])
        self.assertAlmostEqual(r["spent"], 12.0, delta=0.3)   # the start and ten tries on average
        self.assertAlmostEqual(r["profit"], 8.0, delta=0.3)
        self.assertAlmostEqual(r["worth"][0], 10.0, delta=0.01)
        self.assertAlmostEqual(r["met"][0], 10.0, delta=0.3)


if __name__ == "__main__":
    unittest.main()
