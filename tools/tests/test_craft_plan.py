#!/usr/bin/env python3
"""The craft planner: it gives the odds already saved for three known crafts, and says "unknown" where nobody published a weight.

    python tools/tests/test_craft_plan.py

Stdlib only, no network. The expected odds are read from projects/profit-crafting/crafts.json.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import craft_plan as cp  # noqa: E402
import craft_rules  # noqa: E402
from own_data import needs  # noqa: E402

KNOWN = {c["id"]: c for c in json.loads(craft_rules.CRAFTS.read_text(encoding="utf-8"))["crafts"]}
EXTRA, CRIT = "of Damage as Extra >= 43", "Critical Hit Chance for Spells >= 70"
FINISH = ["Astrid's Creativity", "Transcendent Alloy + Omen of Dextral Crystallisation"]
PREFIX = "Greater Exalted Orb + Omen of Sinistral Exaltation"
MELEE = "+3 to Level of all Melee Skills"
NO_WEIGHTS = any(m["weight"] is None for m in cp.modlib.load("staves-cold"))


def fracture(**more) -> cp.Plan:
    return cp.Plan("Solar Amulet", 75, "rare", ["Fracturing Orb"], [MELEE + " fractured"], [MELEE], **{"others": 3, **more})


def cold(do: list[str] = FINISH) -> cp.Plan:
    return cp.Plan("Gelid Staff", 81, "magic", ["Greater Essence of Seeking", PREFIX + " x2", f"stop unless {EXTRA} x2", "Exalted Orb x2", *do],
                   [EXTRA + " x2", CRIT], ["+5 to Level of all Cold Spell Skills"])


@needs("client items")
class OmenOnlyWhenThereIsAChoice(unittest.TestCase):
    """A full side decides by itself what an alloy, essence or Exalted Orb can touch [crafting/essences]."""
    OMEN = "Omen of Dextral Crystallisation"

    def paid(self, others: list[str]) -> float:
        has = ["+5 to Level of all Cold Spell Skills", *others]
        return cp.Plan("Gelid Staff", 81, "rare", [f"Transcendent Alloy + {self.OMEN}"], ["increased Cast Speed"], has).run(200)[1][self.OMEN]

    def test_full_suffixes_need_no_omen(self):
        self.assertEqual(self.paid(["to Intelligence", "Critical Hit Chance for Spells", "increased Critical Spell Damage Bonus"]), 0)

    def test_an_open_suffix_does(self):
        self.assertEqual(self.paid(["to Intelligence", "increased Critical Spell Damage Bonus"]), 1)


@needs("client items")
class KnownCrafts(unittest.TestCase):
    def near(self, plan: cp.Plan, craft: str, material: str) -> None:
        chance, used = plan.run()
        saved = KNOWN[craft]
        self.assertAlmostEqual(chance, saved["outcomes"][0]["p"], delta=0.015)
        n = next(c.get("n", 1) for c in saved["costs"] if c["price"].endswith("/" + material))
        self.assertAlmostEqual(used[material], n, delta=0.02)

    def test_fracture(self):
        self.near(fracture(), "fracture-melee-amulet", "Fracturing Orb")

    @unittest.skipIf(NO_WEIGHTS, "this copy has no weights for staves")
    def test_lightning_staff(self):
        plan = cp.Plan("Voltaic Staff", 81, "magic", ["Greater Essence of Sorcery", PREFIX, "Exalted Orb x2", "Sanguine Iron on prefixes", *FINISH],
                       [EXTRA, CRIT], ["+5 to Level of all Lightning Spell Skills", "(70-79)% increased Critical Hit Chance for Spells"])
        with self.assertRaisesRegex(cp.Refused, "fits several"):
            cp.Plan("Voltaic Staff", 81, "magic", ["Regal Orb"], [EXTRA], ["Damage"])
        self.near(plan, "caster-staff-lightning", "Sanguine Iron")

    @unittest.skipIf(NO_WEIGHTS, "this copy has no weights for staves")
    def test_cold_staff_with_a_stop(self):
        self.near(cold(), "caster-staff-cold-double", "Transcendent Alloy")


class Limits(unittest.TestCase):
    def shown(self, plan: cp.Plan, prices: dict, buy: str | None = None) -> str:
        class Prices:
            def price(self, key, rank=2):
                if key not in prices:
                    raise KeyError(f"no price for {key!r}")
                return prices[key]

            def stamp(self):
                return "made-up prices"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cp.report(plan, Prices(), "start @3", buy)
        return out.getvalue()

    def test_cost_and_buy_price(self):
        text = self.shown(fracture(), {"start": 3.0, "currency/Fracturing Orb": 2.0, "made": 30.0}, "made")
        for line in ("cost of a try: 5 div", "chance: 25", "to buy it: 30 div, so making it is cheaper"):
            self.assertIn(line, text)
        self.assertRegex(text, r"cost of one finished item: (19|20)\.?\d* div")

    def test_misses_that_sell_count(self):
        prices = {"start": 3.0, "currency/Fracturing Orb": 2.0, "made": 30.0}
        plan = fracture()
        plan.worth = [([], 4.0)]
        text = self.shown(plan, prices, "made")
        self.assertRegex(text, r"a miss with anything else: 7[45]\.\d%, asks 4 div")
        # 25% x 30 + 75% x 4 = 10.5 in asks, sold at SOLD_AT, less 5 for the try
        profit = float(cp.re.search(r"profit of a try: ([+-][\d.]+) div", text)[1])
        self.assertAlmostEqual(profit, 10.5 * cp.SOLD_AT - 5, delta=0.3)
        self.assertIn("misses counted as worth nothing", self.shown(fracture(), prices, "made"))

    def test_the_dearest_fitting_miss_counts(self):
        plan = cp.Plan("Solar Amulet", 82, "rare", ["Fracturing Orb"], ["+3 to Level of all Melee Skills fractured"],
                       ["+3 to Level of all Melee Skills"], 3, [([], 1.0), (["+3 to Level of all Melee Skills"], 2.0)])
        chance, _ = plan.run()
        self.assertEqual([ask for _, ask in plan.worth], [2.0, 1.0])
        self.assertAlmostEqual(plan.missed[0] / plan.tries, 1 - chance)
        self.assertEqual(plan.missed[1], 0)

    def test_worth_is_read_or_refused(self):
        self.assertEqual(cp.worth(None, "crit >= 70 and extra >= 43 = 6"), (["crit >= 70", "extra >= 43"], 6.0))
        self.assertEqual(cp.worth(None, "= 0.1"), ([], 0.1))
        for bad in ("crit", "crit >= 70"):
            with self.assertRaisesRegex(cp.Refused, "--worth needs"):
                cp.worth(None, bad)

    def test_a_missing_price_is_unknown(self):
        text = self.shown(fracture(), {"currency/Fracturing Orb": 2.0})
        self.assertIn("cost of a try: unknown", text)
        self.assertIn("to buy it: unknown", text)
        self.assertNotIn("finished item:", text)

    @needs("client items")
    def test_unknown_weights_give_no_chance(self):
        blank = [{**m, "weight": None, "weight_source": "unknown"} for m in cp.modlib.load("staves-cold")]
        with mock.patch.object(cp.modlib, "load", return_value=blank):
            text = self.shown(cold(), {})
        self.assertIn("chance: unknown.", text)
        self.assertNotIn("%", text)

    @needs("client items")
    def test_repeating_a_step_until_the_item_has_it(self):
        made = cp.Plan("Solar Amulet", 82, "rare", ["Chaos Orb until to Spirit >= 43"], ["to Spirit >= 43", "+3 to Level of all Projectile fractured"],
                       ["+3 to Level of all Projectile fractured"], 3)
        chance, used = made.run()
        self.assertGreater(chance, 0.95)   # the fractured mod stays through every Chaos Orb
        self.assertAlmostEqual(used["Chaos Orb"], 143, delta=15)   # crafting/other-slots-for-profit gives about 143
        few = cp.Plan("Solar Amulet", 82, "rare", ["Chaos Orb until to Spirit >= 43 max 10"], ["to Spirit >= 43"], ["+3 to Level of all Projectile fractured"], 3)
        self.assertLessEqual(few.run(2000)[1]["Chaos Orb"], 10)

    def test_a_fracture_needs_no_weights(self):
        blank = [{**m, "weight": None} for m in cp.modlib.load("amulets")]
        with mock.patch.object(cp.modlib, "load", return_value=blank):
            self.assertAlmostEqual(fracture().run()[0], 0.25, delta=0.015)

    def test_refused(self):
        def plan(*do, base="Sacred Focus", ilvl=80, start="magic", want="energy shield", **more):
            return lambda: cp.Plan(base, ilvl, start, list(do), [want], **more).run(5)
        for make, why in ((plan("Regal Orb", start="normal"), "works on a magic item"),
                          (plan("Regal Orb", "Scarlet Hide on prefixes"), "stops at item level 64"),
                          (plan("Vaal Orb"), "isn't a step"), (plan("Greater Fracturing Orb"), "no Greater Fracturing"),
                          (plan("Regal Orb + Omen of Dextral Exaltation"), "isn't a pair"),
                          (plan("Greater Essence of Seeking", "Transcendent Alloy"), "2 crafted modifiers"),
                          (plan("Regal Orb", want="Movement Speed"), "can't roll"),
                          (plan("Regal Orb", base="Made-up Focus"), "no craftable base"),
                          (lambda: fracture(others=2).run(5), "at least 4 mods")):
            with self.subTest(why), self.assertRaisesRegex(cp.Refused, why):
                make()

    @needs("client items")
    def test_the_item_stays_legal(self):
        plan = cp.Plan("Sacred Focus", 80, "normal", ["Orb of Alchemy", "Exalted Orb x4", "Chaos Orb x3", "Orb of Annulment + Omen of Dextral Annulment"], ["energy shield"])
        try:
            plan.pool("prefix", 0), plan.pool("suffix", 0)
        except cp.Unknown:
            self.skipTest("this copy has no weights for foci")
        for seed in range(200):
            item = cp.Item(plan, cp.random.Random(seed))
            for s in plan.steps:
                item.follow(s)
            sides = [m["side"] for m in item.mods]
            groups = [g for m in item.mods for g in m["groups"]]
            self.assertLessEqual(max(sides.count("prefix"), sides.count("suffix")), 3)
            self.assertEqual(len(item.mods), 5)
            self.assertEqual(len(groups), len(set(groups)))


if __name__ == "__main__":
    unittest.main()
