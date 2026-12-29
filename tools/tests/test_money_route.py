#!/usr/bin/env python3
"""Tests for the way from nothing to a mirror: what a try may risk, one unproven item at a time, and the file the app reads.

  python tools/tests/test_money_route.py
"""
import random
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import money_route as mr  # noqa: E402

STAGES = [{"n": 1, "from_div": 0, "name": "Start", "farm": "Sell gems", "stop": "", "farm_hour": 0, "gear": 0}, {"n": 2, "from_div": 10, "name": "Then", "farm": "Farm", "stop": "nothing sells.", "farm_hour": 5, "gear": 0}]
FED = [STAGES[0] | {"farm_hour": 1}, STAGES[1]]
WAY = {"hours": 7, "farm": 0, "rise": 0, "share": 1.0, "mirror": None}


def craft(name: str, **other) -> dict:
    return {"craft": name, "base": name, "id": name + "@1", "buyers_pool": name, "proof": "sales", "start_cost": 1.0, "spent": 2.0, "spent_bad": 4.0, "profit": 5.0, "typical": 4.0, "value": 5.0, "a_day": 2.0, "sells_day": 3.0} | other


class Played(unittest.TestCase):
    def test_one_try_never_risks_more_than_half(self):
        run = mr.played([craft("dear", spent_bad=30.0)], 100, WAY, random.Random(1), STAGES[:1])   # nothing farmed: never 60
        self.assertEqual((run["days"], dict(run["made"])), (None, {}))

    def test_money_grows_to_the_mirror(self):
        run = mr.played([craft("cheap", spent_bad=2.0)], 100, WAY, random.Random(1), STAGES)
        self.assertLess(run["days"], 60)
        self.assertLess(run["reached"][2], run["days"])

    def test_an_unproven_craft_waits_for_its_sale(self):
        kept, mr.SOLD = mr.SOLD, 0
        try:
            made = mr.played([craft("new", proof="market"), craft("old")], 1e9, WAY | {"farm": 1}, random.Random(1), FED)["made"]
        finally:
            mr.SOLD = kept
        self.assertEqual(sum(n for (_, c), n in made.items() if c == "new"), 1)
        self.assertGreater(sum(n for (_, c), n in made.items() if c == "old"), 10)

    def test_farming_fills_the_hours_and_a_rising_mirror_takes_longer(self):
        still, rising = (mr.played([], 300, WAY | {"farm": 1, "rise": r}, random.Random(1), FED)["days"] for r in (0, 20))
        self.assertLess(still, rising)

    def test_the_average_try_makes_its_value(self):
        dice = random.Random(1)
        r = craft("a")
        tries = [mr.one(r, dice, 1.0) for _ in range(20000)]
        self.assertAlmostEqual(sum(b - s for s, b in tries) / len(tries), r["value"], delta=0.3)


class Dropped(unittest.TestCase):
    def test_a_dropped_route_is_never_shown_and_the_next_plan_is(self):
        saved, routes = {}, [{"id": "route-1", "at": "2026-05-03"}]
        with mock.patch.object(mr.records, "connect"), mock.patch.object(mr.craft, "asked", lambda query, args=(): routes[-1:] if "from money_route " in query else []), \
                mock.patch.object(mr.records, "setting", saved.get), mock.patch.object(mr.records, "set_setting", saved.__setitem__), mock.patch("builtins.print"):
            mr.cmd_drop(mock.Mock(why="a price was wrong"))
            with self.assertRaisesRegex(SystemExit, "a price was wrong"):
                mr.newest()
            routes.append({"id": "route-2", "at": "2026-05-04"})
            self.assertEqual(mr.newest()["id"], "route-2")


class Page(unittest.TestCase):
    PICK = {"stage": 2, "craft": "oak--magic", "base": "Oak Stick", "want": ["+1 to Level", "5 Fire"], "start_rarity": "magic", "start_cost": 1.0, "start_seen": "2026-05-02T10:00Z", "item_level": 82, "spent": 2.0, "spent_bad": 4.0, "loses": 0.2,
            "proof": "market", "sure": 9.0, "value": 3.0}

    @mock.patch.object(mr.prices, "Book", lambda: mock.Mock(rate=lambda unit: 0.02))   # a copy without saved prices has no rate
    def test_what_the_app_reads(self):
        route = {"id": "r", "at": "2026-05-03T10:00:00Z", "mirror": 100.0, "tries": 5, "picks": [self.PICK], "outlook": [WAY | {"middle": 20, "high": mr.DAYS + 1}, WAY | {"share": 0.7, "middle": mr.DAYS + 1, "high": mr.DAYS + 1}]}
        tips = [{"stage": 1, "note": "", "text": "A gem is {Gem}, a rune {Rune}."}, {"stage": 0, "note": "Gold", "text": "Buy it."}]
        p = mr.page(route, STAGES, tips, {"Gem": 1.5})
        self.assertEqual([s["now"] for s in p["stages"]], ["Sell gems", "Craft Oak Stick"])
        self.assertEqual(p["stages"][0]["do"], ["A gem is 1.5 div, a rune price unknown."])
        line = p["stages"][1]["crafts"][0]
        self.assertEqual((line["id"], line["most"], line["profit"], line["unproven"]), ("oak--magic", "5 div", "9.0 div", True))
        self.assertEqual(line["start"], "Buy a magic one with +1 to Level and 5 Fire, or better. Last seen at 1.0 div on 2 May.")
        self.assertIn("20% of them lose money", line["do"])
        self.assertIn("a third less than we think, one makes 3.0 div", line["do"])
        self.assertIn(f"1 in 10 takes longer than {mr.DAYS}", " ".join(p["notes"][0]["list"]))
        self.assertIn(f"30% lower: more than {mr.DAYS} days", p["notes"][0]["list"][2])
        self.assertEqual(p["notes"][1], {"name": "Gold", "craft": True, "list": ["Buy it."]})

    def test_one_craft_a_pool(self):
        by = {"a": {"buyers_pool": "x"}, "b": {"buyers_pool": "x"}, "c": {"buyers_pool": "y"}}
        self.assertEqual([c for _, c in mr.varied([(3, "a"), (2, "b"), (1, "c")], by)], ["a", "c"])


if __name__ == "__main__":
    unittest.main()
