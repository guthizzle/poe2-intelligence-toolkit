#!/usr/bin/env python3
"""Tests for tools/item_value.py and tools/value_model.py on made-up listings. Run: python tools/tests/test_item_value.py"""
from __future__ import annotations

import contextlib
import io
import math
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import test_listings
from test_listings import row

sys.path[:0] = [str(test_listings.TOOLS), str(Path(test_listings.TOOLS).parent)]
import item_value  # noqa: E402
import listings  # noqa: E402
import sold  # noqa: E402
import value_model  # noqa: E402
from line_worth import KEY, Worth  # noqa: E402
from harness import registry  # noqa: E402

STAFF = test_listings.Nearest.STAFF
MELEE = "+4 to Level of all Melee Skills"


class Value(test_listings.Case):
    staff = test_listings.Nearest.staff

    def sword(self, n, price, level):
        return row(n, base="Greatsword", price=f"{price} divine", stats=f"pdps={600 + n} edps=0 quality=20 corrupted=0",
                   mods=f"{n + 50}% increased Physical Damage | {level} | +{n} to Strength")

    def market(self, *more):
        """Staves without melee levels ask about 10; swords ask 10 without and 80 with them."""
        self.add(*(self.staff(n, 10 + n % 3, "+20 to Dexterity", pdps=700 + 5 * n) for n in range(30)),
                 *(self.sword(n, 10 + n % 3, "+20 to Dexterity") for n in range(40, 60)), *(self.sword(n, 80 + n % 5, MELEE) for n in range(60, 80)), *more)

    def tool(self, *args) -> str:
        path = self.dir / "item.txt"
        path.write_text(STAFF, encoding="utf-8")
        out, old = io.StringIO(), sys.argv
        sys.argv = ["item_value.py", str(path), *args]
        try:
            with contextlib.redirect_stdout(out):
                item_value.main()
        finally:
            sys.argv = old
        return out.getvalue()

    def answer(self, *args) -> dict:
        return json.loads(self.tool("--json", *args))

    def factor(self, v, name) -> dict:
        return next(f for f in v["factors"] if f["name"] == name)

    def test_a_quick_price_far_under_any_real_sale_is_left_out(self):
        """A talisman of 36 divines was told to sell quickly at 1.4."""
        self.market()
        for share, said in ((0.3, True), (0.04, False)):
            low = {"middle_share": share, "low_share": share / 2, "high_share": share * 2, "sales": 145, "of": "gear"}
            with mock.patch.object(item_value.quick_sale, "saved", return_value={"most": 187}), mock.patch.object(item_value.quick_sale, "sells", return_value=low):
                self.assertEqual("TO SELL QUICKLY" in self.tool(), said, share)

    def test_a_white_base_is_not_learned_from(self):
        """Eighty white bases bought for crafts, at up to 55 divines, taught the price of a rare with few modifiers."""
        self.add(self.sword(60, 80, MELEE), row(61, base="Greatsword", price="30 divine", mods=" ", stats="corrupted=0"))
        self.assertEqual([i["div"] for i in item_value.saved(None)], [80.0])

    def test_a_line_seen_only_on_other_items_still_raises_the_price(self):
        self.market()
        v = self.answer()
        self.assertGreater(v["price"]["divine"], 20)
        self.assertLess(v["price"]["divine"], 200)
        self.assertIsNone(self.factor(v, "matches")["estimate"])
        self.assertEqual(v["missing"], [f"no {MELEE} on quarterstaves in the data"])
        self.assertEqual(v["lines"][0]["line"], MELEE)
        self.assertEqual((v["lines"][0]["on_this_kind"], v["lines"][0]["on_other_kinds"]), (0, 20))

    def test_the_table_names_what_is_missing_and_says_once_to_decide(self):
        self.market()
        out = self.tool()
        self.assertIn(f"| Missing | nothing | no {MELEE} on quarterstaves in the data | none | |", out)
        self.assertEqual(out.count(item_value.DECIDE), 1)
        self.assertRegex(out, r"\| Similar items \| [\d.]+ to [\d.]+ div \| 70 saved listings, 30 of this kind \(seen .+\) \| low \| x")

    def test_true_matches_count_and_make_it_surer(self):
        self.market(*(self.staff(n, 200) for n in range(90, 96)))
        v, blind = self.answer(), self.answer("--hide-matches")
        self.assertAlmostEqual(v["price"]["divine"], 200, delta=60)
        self.assertEqual((v["missing"], self.factor(v, "matches")["used"]), ([], True))
        self.assertGreater(abs(blind["price"]["divine"] - 200), abs(v["price"]["divine"] - 200))
        self.assertLess(v["price"]["typically_off_by"], blind["price"]["typically_off_by"])

    def test_a_rough_estimate_says_so_and_names_the_search(self):
        self.market()
        out = self.tool()
        self.assertIn("TOO ROUGH TO LIST BY", out)
        self.assertIn("TO SETTLE IT, one search", out)

    def test_what_a_corruption_added_and_a_locked_line_count(self):
        made = item_value.prepared("Dreaming Quarterstaff", ["F:" + MELEE, "E:12% increased Attack Speed"], {}, True)
        self.assertEqual(sorted(made["added"].values()), [1, 12])
        self.assertEqual((made["locked"], made["open"]), (1, 0))

    def test_leaving_a_listing_out_is_the_same_as_never_having_it(self):
        self.market()
        rows = item_value.saved(None)
        model = value_model.Model(rows)
        fewer = model.without({3}).estimate(rows[3])
        self.assertAlmostEqual(model.blind(3)[0] / fewer, 1, places=1)

    def test_the_triangles_give_what_the_solver_closes_in_on(self):
        self.market()
        model = value_model.Model(item_value.saved(None))
        goal = [y - model.middle for y in model.asks]
        for g, back in zip(goal, model.times(exact := model.exact(goal))):
            self.assertAlmostEqual(g, back, places=8)
        for a, b in zip(exact, model.solve(goal)):       # the solver stops a little short of it, how far depends on the machine
            self.assertAlmostEqual(a, b, delta=0.05)

    def test_a_model_is_of_no_use_once_the_listings_read_differently(self):
        self.market()
        rows = item_value.saved(None)
        model = value_model.Model(rows)
        self.assertEqual(item_value.behind(model, rows), {})
        self.assertIsNone(item_value.behind(model, [{**i, "features": {**i["features"], "another reading": 1}} for i in rows]))

    def test_another_copy_of_the_toolkit_reads_the_same_kept_listings(self):
        """A set took 140 to 319 s to price: every tool change made each copy read all the listings anew."""
        was = item_value.stamp()
        with mock.patch.object(item_value, "code", return_value="another version"):
            self.assertEqual(item_value.stamp(), was)
        with mock.patch.object(item_value, "reader", return_value="listings read otherwise"):
            self.assertNotEqual(item_value.stamp(), was)

    def test_a_kept_model_says_what_a_new_one_says(self):
        self.market()
        fresh, target = self.answer(), item_value.saved(None)[3]
        built = value_model.Model(item_value.saved(None))
        with mock.patch.dict(os.environ, {"POE2_DATA_DIR": str(self.dir)}):
            self.addCleanup(item_value.records.forget)
            self.addCleanup(item_value._learned.clear)
            first = self.answer()
            item_value._learned.clear()   # as in another process, which reads the kept file
            with mock.patch.object(item_value, "learn", side_effect=AssertionError("it was learned again")), mock.patch.object(item_value.subprocess, "Popen") as beside:
                second, (rows, kept) = self.answer(), item_value.learned()
                exact = kept.spread(target)
                self.add(self.staff(99, 500))
                after, still = item_value.learned()
                self.assertFalse(beside.called, "one new listing isn't worth learning again")
                self.add(*(self.staff(200 + n, 500 + n) for n in range(12)))
                more, same = item_value.learned()
                item_value._learned.clear()
                item_value.learned()
            self.assertEqual(beside.call_count, 1, "a second process learns them, and only one")
            item_value.cmd_learn()
            item_value._learned.clear()
            anew = item_value.learned()[1]
            self.assertFalse((self.dir / "price-model" / "learning").exists())
        self.assertEqual((first["price"], first["lines"]), (fresh["price"], fresh["lines"]))
        self.assertEqual(second, first)
        self.assertEqual((len(rows), len(after), len(more)), (70, 71, 83))
        self.assertEqual((len(still.items), len(same.items), len(anew.items)), (70, 70, 83), "the model may be older, the listings may not")
        self.assertEqual(kept.estimate(target), built.estimate(target))
        self.assertAlmostEqual(kept.without({3}).estimate(target), built.without({3}).estimate(target), places=9)
        self.assertAlmostEqual(exact, built.spread(target))
        built.factors = None   # the solver, which leaves REST over
        self.assertAlmostEqual(exact ** 2 - value_model.REST, built.spread(target) ** 2, places=2)

    def test_your_own_number_needs_a_reason_and_moves_the_price(self):
        self.market()
        before = self.answer()
        after = self.answer("--set", "damage=500", "--why", "a listing")
        self.assertGreater(after["price"]["divine"], before["price"]["divine"])
        self.assertEqual(self.factor(after, "damage")["trust"], "yours")
        line = self.answer("--set", "melee skills=x1", "--why", "a sale")
        self.assertLess(line["price"]["divine"], before["price"]["divine"])
        for bad in (["--set", "damage=500"], ["--set", "damage=500", "--why", " "], ["--set", "luck=5", "--why", "x"], ["--set", "damage=lots", "--why", "x"]):
            with self.assertRaises(SystemExit):
                self.tool(*bad)

    def test_what_was_said_stands_beside_the_sale(self):
        self.market()
        for _ in range(2):
            self.tool("--set", "price=150", "--why", "two like it sold")
        [said] = item_value.recorded()
        item, _ = listings.read_item(STAFF)
        sale = {"base": item["base"], "mods": item["mods"], "time": "2099-01-01T00:00Z"}
        self.assertIn("verdict 150 (two like it sold)", sold.told_before(sale, [said]))
        self.assertEqual(sold.told_before({**sale, "time": "2020-01-01T00:00Z"}, [said]), "")

    def test_an_empty_copy_says_so(self):
        v = self.answer()
        self.assertIsNone(self.factor(v, "similar")["estimate"])
        self.assertIn(v["price"] and v["price"]["because"], (None, "craft cost only"))
        self.assertIn("| Missing |", self.tool())

    def test_one_search_of_its_own_kind_is_enough_to_learn_from(self):
        self.add(*(self.staff(n, 10 + n, "+20 to Dexterity", pdps=700 + 5 * n) for n in range(12)))
        v = self.answer()
        self.assertTrue(self.factor(v, "similar")["used"])
        self.assertNotEqual(v["price"]["because"], "craft cost only")

    def test_lines_from_special_sources_are_known(self):
        self.assertIn(value_model.mods.shape("+1 to Level of all Spell Skills"), value_model.special())
        self.assertNotIn(value_model.mods.shape("+20 to Dexterity"), value_model.special())

    def test_a_cheap_item_somebody_would_fracture_gets_a_warning(self):
        mods = ["Adds 9 to 15 Cold damage to Attacks", "21% increased Spell Damage", "+149 to Evasion Rating", "I:+20% to Maximum Quality"]
        ring = lambda line, more=mods, **k: item_value.to_fracture({"base": "Breach Ring", "mods": [*more, line], "corrupted": False, **k})  # noqa: E731
        best = "25% increased Critical Hit Chance for Spells"
        self.assertEqual(ring(best)["one_in"], 4)
        self.assertEqual(ring(best)["search"]["mods"], [f"{best} :: 25:"])
        self.assertTrue(ring("+1 to Level of all Spell Skills"))
        self.assertIsNone(ring("22% increased Critical Hit Chance for Spells"))       # the best tier, but a poor roll
        self.assertIsNone(ring("18% increased Rarity of Items found"))                # ordinary drops have it too
        self.assertIsNone(ring(best, corrupted=True))
        self.assertIsNone(ring(best, mods[1:]))                                       # a Fracturing Orb needs four
        self.assertIsNone(ring(best, ["F:+149 to Evasion Rating", *mods]))

    def test_agents_get_the_same_answer(self):
        self.market()
        out = registry.run("get_item_value", {"item_text": STAFF}, log=False)
        self.assertEqual(out["status"], "ok", out)
        self.assertAlmostEqual(out["data"]["price"]["divine"], self.answer()["price"]["divine"], places=3)
        self.assertIn(item_value.DECIDE, " ".join(w["text"] for w in out["warnings"]))
        changed = registry.run("get_item_value", {"item_text": STAFF, "changes": ["price=90 because one sold at 90"]}, log=False)
        self.assertEqual(changed["data"]["verdict"], {"divine": 90, "why": "one sold at 90"})
        self.assertEqual(registry.run("get_item_value", {"item_text": STAFF, "changes": ["price=90"]}, log=False)["status"], "invalid")

    def test_damage_and_cost_only_count_when_set_by_hand(self):
        found = {"matches": {"estimate": 25.0}, "similar": {"estimate": 100.0}, "damage": {"estimate": 1.0}, "cost": {"estimate": 9.0}}
        self.assertAlmostEqual(item_value.combined(found)[0], 50)
        self.assertLess(item_value.combined(found, {"damage"})[0], 50)


class Unique(unittest.TestCase):
    def test_a_unique_is_sent_to_its_own_price(self):
        self.assertIn("is a unique", item_value.not_a_rare("Item Class: Belts\nRarity: Unique\nHeadhunter\nHeavy Belt\n--------\n+50 to maximum Life"))
        self.assertIn("Legacies decide", item_value.not_a_rare("Rarity: Unique\nMageblood\nUtility Belt\n--------\nLegacy of Gold\nLegacy of Ruby"))
        self.assertEqual(item_value.not_a_rare("Item Class: Belts\nRarity: Rare\nFoe Eye\nHeavy Belt"), "")

    def test_a_unique_is_held_against_its_own_rolls_and_the_copies_saved(self):
        """A price for a unique with a line past its range could not be finished, because this tool only stopped (2026-12-31)."""
        own = lambda fewer, life=100: [f"+{life} to maximum Life", "+12 to all Attributes", "9 Life Regeneration per second", f"Require {fewer} fewer enemies to be Surrounded"]  # noqa: E731
        row = lambda fewer, div: {"base": "Viper Cap", "mods": " | ".join(own(fewer, 110)), "div": div, "gone": None, "time": item_value.prices.when("2026-12-29T12:00Z")}  # noqa: E731
        with mock.patch.object(item_value.listings, "saved", return_value=[row(3, 2.0), row(4, 30.0)]):
            said = {n: item_value.unique_copies.beside("Constricting Command", "Viper Cap", own(n), 0.2) for n in (4, 5)}
        self.assertIn("about 30 div", said[4][-1], "the copy with a lower roll doesn't count")
        self.assertIn("2 saved copies ask 2 to 30 div; 1 of them", said[4][-2])
        self.assertIn("made with 2 to 4, so this is past the best", "\n".join(said[5]))
        self.assertTrue(said[5][-1].startswith("NO ESTIMATE"))
        self.assertIn("0.2 div", said[5][-1])


class Lines(unittest.TestCase):
    """Which lines are worth money comes from the listings, whatever the line is called."""

    @staticmethod
    def amulet(n, div, **lines):
        names = {"strength": "#% increased strength", "rarity": "#% increased rarity of items found", "mana": "# to maximum mana"}
        return {"base": "Gold Amulet", "pool": "amulets", "features": {names[k]: v for k, v in lines.items()}, "corrupted": False, "lines": 4, "div": div * (1 + n % 3 / 10)}

    def setUp(self):
        self.rows = [self.amulet(n, 100, strength=12, mana=50) for n in range(30)] + [self.amulet(n, 2, rarity=18, mana=50) for n in range(30)] + [self.amulet(n, 2, mana=50) for n in range(30)]
        self.worth = Worth.learned(self.rows)

    def test_a_line_on_dear_items_is_a_key_line_and_one_on_cheap_ones_is_not(self):
        self.assertTrue(self.worth.key("amulets", "#% increased strength"))
        self.assertFalse(self.worth.pays("amulets", "#% increased rarity of items found"))
        self.assertGreater(self.worth.weight("amulets", "#% increased strength"), 2)

    def test_another_kind_of_item_is_judged_by_what_is_known(self):
        self.assertGreater(self.worth.of("rings-1", "#% increased strength")[0], KEY)
        self.assertGreater(self.worth.of("rings-1", "#% increased strength")[1], self.worth.of("amulets", "#% increased strength")[1])

    def test_a_line_nobody_saved_is_unknown(self):
        self.assertIsNone(self.worth.of("amulets", "# to spirit"))

    def test_a_listing_without_the_dear_line_is_no_match(self):
        old = item_value.line_worth
        item_value.line_worth = lambda: self.worth
        try:
            got = item_value.price_match.match(self.amulet(0, 1, strength=12, mana=50), self.rows, item_value.line_worth())
        finally:
            item_value.line_worth = old
        self.assertEqual(len(got["near"]), 5)
        self.assertTrue(all("#% increased strength" in o["features"] for o in got["near"]))

    def test_it_reads_back_as_it_was_kept(self):
        self.assertEqual(Worth.restored(json.loads(json.dumps(self.worth.kept()))).rows, self.worth.rows)


class Top(unittest.TestCase):
    """Items near the best of their base. The base's numbers and the modifiers come from the game tables."""
    BOW = ["Adds 39 to 66 Physical Damage", "179% increased Physical Damage", "79% increased Physical Damage", "+181 to Accuracy Rating",
           "19% increased Attack Speed", "+4 to Level of all Projectile Skills", "66% increased Critical Hit Chance",
           "Bow Attacks have +192% Surpassing chance to fire an additional Projectile"]

    def setUp(self):
        self.wearers, self.price, self.worth = item_value.buyers, item_value.mirror, item_value.line_worth
        known = Worth({("bows", "bow attacks have #% surpassing chance to fire an additional projectile"): (2.0, 0.3, 19), ("bows", "#% increased critical hit chance"): (0.8, 0.2, 36),
                       ("bows", "# to accuracy rating"): (0.0, 0.2, 98), ("bows", "#% increased attack speed"): (-1.1, 0.2, 177), ("amulets", "#% increased rarity of items found"): (1.0, 0.1, 90),
                       ("body-armours", "res"): (1.6, 0.1, 200), ("", "res"): (1.6, 0.1, 3000)})
        item_value.line_worth = lambda: known
        item_value.buyers = lambda base: {"wear_it": 8000, "wear_a_rare_of_its_kind": 15000, "seen": "2026-12-24"}
        item_value.mirror = lambda: 2700.0

    def tearDown(self):
        item_value.buyers, item_value.mirror, item_value.line_worth = self.wearers, self.price, self.worth

    def bow(self, mods_=None, corrupted=False, **changed) -> dict:
        lines = [changed.get("lines", {}).get(x, x) for x in mods_ or self.BOW]
        return item_value.prepared("Warmonger Bow", lines, item_value.price_match.features(lines, {"pdps": 750, "quality": 20}), corrupted)

    PAST = {"179% increased Physical Damage": "205% increased Physical Damage", "Adds 39 to 66 Physical Damage": "Adds 43 to 75 Physical Damage"}   # what sanctifying can do
    ROBE = ["+105 to maximum Energy Shield", "+30 to maximum Energy Shield", "177% increased Energy Shield", "+47% to Fire Resistance", "+45% to Cold Resistance", "+25% to Chaos Resistance"]

    def robe(self, mods_=None) -> dict:
        return item_value.prepared("Vile Robe", mods_ or self.ROBE, item_value.price_match.features(mods_ or self.ROBE, {"es": 1341, "quality": 30}), False)

    @staticmethod
    def asks(item: dict, *divs: float) -> list[dict]:
        return [{**item, "div": d, "time": item_value.prices.when("2026-12-29T12:00Z"), "mods": ""} for d in divs]

    def test_a_bow_as_good_as_saved_ones_is_priced_like_any_other(self):
        self.assertAlmostEqual(self.bow()["share"], 1.0, places=2)
        self.assertIsNone(item_value.top_of_kind(self.bow(), self.asks(self.bow(), 4000, 8590)))
        self.assertEqual(item_value.top_of_kind(self.bow(), [])["times"], 1, "its damage is in the estimate already")

    def test_physical_damage_is_told_from_as_much_fire_and_cold(self):
        """Both kinds came to one total, so a purely physical greatsword was priced from fire and lightning ones (2026-12-30)."""
        kinds = {"physical": ["Adds 39 to 66 Physical Damage", "179% increased Physical Damage"], "fire": ["Adds 200 to 300 Fire Damage", "+181 to Accuracy Rating"]}
        ready = {k: item_value.prepared("Warmonger Bow", own, item_value.price_match.features(own, {"pdps": 500, "quality": 20}), False) for k, own in kinds.items()}
        self.assertEqual(ready["physical"]["physical"], 1.0)
        self.assertLess(ready["fire"]["physical"], 0.4)
        model = item_value.value_model.Model([x for k, div in (("physical", 60), ("fire", 20)) for x in self.asks(ready[k], *[div * (1 + n / 20) for n in range(8)])])
        self.assertGreater(model.estimate(ready["physical"]), 1.8 * model.estimate(ready["fire"]))
        self.assertIn("physical share", model.place(ready["fire"])[0])
        self.assertIsNone(self.robe()["physical"], "not a weapon")

    def test_defence_past_what_its_base_can_roll_raises_the_price(self):
        """A sanctified robe with more energy shield than its base can roll was priced at 28 divines by the ordinary robes saved, then only called one of a kind. Every item gets a price (2026-12-30)."""
        robe = self.robe()
        self.assertGreater(robe["defence"], 1.1)
        got = item_value.top_of_kind(robe, [])
        self.assertAlmostEqual(got["times"], math.exp(item_value.PAST_GROWS * (robe["defence"] - 1)), places=6)
        self.assertGreater(got["times"], 5)
        self.assertIsNone(item_value.top_of_kind(robe, self.asks(robe, 60)), "one as good is saved, so its ask counts")
        two = [{**o, "near_best": []} for o in self.asks(robe, 60, 80)]       # as much energy shield, with lines nobody wants
        self.assertEqual(item_value.top_of_kind(robe, two)["times"], 1, "only what is past the best saved counts")

    def test_defence_is_held_against_the_most_its_base_can_have(self):
        self.assertAlmostEqual(value_model.most_defence("Vile Robe", self.robe()["pool"]), 898, delta=2)
        self.assertGreater(value_model.most_defence("Feathered Raiment", self.robe()["pool"]), 0)
        self.assertIsNone(value_model.defence_share("Gold Ring", "rings", ["+45% to Fire Resistance"]))
        self.assertEqual(value_model.raises("36% increased Armour, Evasion and Energy Shield")[1], {"armour": 36, "evasion": 36, "energy_shield": 36})
        self.assertEqual(value_model.raises("36% increased Energy Shield Recharge Rate"), ({}, {}))

    def test_what_raises_its_own_modifiers_is_no_better_roll(self):
        plain = value_model.near_best("belts", ["+45% to Fire Resistance"], False)
        raised = value_model.near_best("belts", ["+50% to Fire Resistance", "12% increased Explicit Resistance Modifier magnitudes"], False)
        self.assertAlmostEqual(plain[0][1], raised[0][1], delta=0.05)

    def test_a_listing_with_far_less_defence_is_no_near_match(self):
        weak = self.robe(["+60 to maximum Energy Shield", "100% increased Energy Shield", *self.ROBE[3:]])
        got = item_value.price_match.match(self.robe(), self.asks(weak, 5, 6, 7), item_value.line_worth())
        self.assertEqual(got["near"], [])

    def test_an_item_written_down_without_its_numbers_gets_them_from_its_mods(self):
        head = "Item Class: Gloves\nRarity: Rare\nDoom Hold\nVaal Gloves\n--------\n"
        self.assertAlmostEqual(listings.shown_stats(head + "+20 to maximum Energy Shield\n100% increased Energy Shield\n")["es"], 1.2 * 71 * 2, places=3)
        self.assertEqual(listings.shown_stats(head + "Energy Shield: 90\n--------\n+20 to maximum Energy Shield\n"), {"es": 90})
        self.assertAlmostEqual(value_model.unshown("Warmonger Bow", self.BOW)["pdps"], 752, delta=1)
        staff = "Item Class: Quarterstaves\nRarity: Rare\nCorpse Goad\nDreaming Quarterstaff\n--------\n%s67% increased Physical Damage\nAdds 9 to 251 Lightning Damage\n120% increased Physical Damage\n24% increased Attack Speed\n"
        dps = lambda runes: sum(listings.shown_stats(staff.replace("%s", runes))[k] for k in ("pdps", "edps"))  # noqa: E731
        self.assertAlmostEqual(dps(""), 908, delta=1)
        self.assertAlmostEqual(dps("36% increased Physical Damage (rune)\nBonded: 40% increased effect of Fully Broken Armour (rune)\n--------\n"), 994, delta=1)   # as the trade site counted it on 2026-12-31

    def test_rune_lines_without_their_tags_are_not_its_own(self):
        item, _ = listings.read_item("Item Class: Body Armours\nRarity: Rare\nDoom Shell\nVile Robe\n--------\nQuality: +30%\n--------\n60% increased Armour, Evasion and Energy Shield\n"
                                     "Bonded: +60 to maximum Life\n--------\n177% increased Energy Shield\n+47% to Fire Resistance\n--------\nSanctified\n")
        self.assertEqual(listings.own_mods(item["mods"]), ["177% increased Energy Shield", "+47% to Fire Resistance"])
        self.assertTrue(item["sanctified"])

    def test_levels_above_the_natural_most_count_apart(self):
        five = self.bow(lines={"+4 to Level of all Projectile Skills": "+5 to Level of all Projectile Skills"})
        names = lambda i: {name for _, name, _ in value_model.top_parts(i, item_value.line_worth())}  # noqa: E731
        self.assertEqual((value_model.lacking(self.bow()), value_model.lacking(five)), (0, -1))
        self.assertIn("above natural levels", names(five) - names(self.bow()))

    def test_an_item_better_than_all_saved_gets_a_price_and_a_wide_range(self):
        v = {"item": {"base": "Ring", "corrupted": False}, "sales": None, "factors": [{"name": "matches", "listings": [], "estimate": None, "rests_on": "", "seen": [], "trust": "none", "used": False}],
             "to_fracture": None, "verdict": None, "missing": [], "clash": False, "changed": [], "lines": [], "buyers": None, "search": None,
             "price": {"divine": 100, "low": 50, "high": 200, "lowest": 26, "highest": 380, "confidence": "LOW", "because": "better than everything saved of its kind", "typically_off_by": 2.0,
                       "best_of_its_kind": {"times": 1, "why": "its lines are near the best rolls there are"}, "too_rough_to_list_by": True, "as_good_ask": []}}
        with contextlib.redirect_stdout(io.StringIO()) as out:
            item_value.show(v)
        self.assertIn("ESTIMATE 100 div, likely 50 to 200", out.getvalue())
        self.assertNotRegex(out.getvalue(), "(?i)mirror|minimum|no price")

    def test_only_the_tables_it_learns_from_make_an_old_model_of_no_use(self):
        import sqlite3
        def learner(**sizes):
            con = sqlite3.connect(":memory:")
            self.addCleanup(con.close)
            con.execute("create table built_from (file, size)")
            con.executemany("insert into built_from values (?, ?)", {"data/item-mods/mods.jsonl": 1, "schema/farming.sql": 1, **{k.replace("__", "/"): v for k, v in sizes.items()}}.items())
            item_value.learner.cache_clear()
            self.addCleanup(item_value.learner.cache_clear)
            with mock.patch.object(item_value.value_model.db, "game", lambda: con):
                return item_value.learner()
        self.assertEqual(learner(), learner(**{"schema__farming.sql": 2, "data__passive-weights": 9}))
        self.assertNotEqual(learner(), learner(**{"data__item-mods__mods.jsonl": 2}))

    def test_a_unique_is_not_learned_from_and_a_rare_is(self):
        self.assertTrue(item_value.is_unique(["+85 to maximum Life", "Require 2 fewer enemies to be Surrounded"]))
        self.assertFalse(item_value.is_unique(["+85 to maximum Life {P5}", "F:Greater Forgemark {P1}"]))
        self.assertFalse(item_value.is_unique(["+85 to maximum Life"]))

    def test_a_page_of_equal_dear_asks_shows_where_the_search_began(self):
        rows = lambda n, div: [{"id": f"{div}-{k}", "div": div, "time": 1, "search": "browsed", "price": f"{div} divine"} for k in range(n)]  # noqa: E731
        self.assertEqual(item_value.at_a_floor([*rows(50, 200), *rows(19, 300), *rows(60, 1)]), {f"200-{k}" for k in range(50)})

    def test_a_listing_up_for_over_a_day_counts_as_aged(self):
        seen = item_value.prices.when("2026-12-28T12:00Z")
        self.assertTrue(item_value.aged([{"time": seen, "listed": "2026-12-27T10:00Z"}]))
        self.assertFalse(item_value.aged([{"time": seen, "listed": "2026-12-28T10:00Z"}, {"time": seen, "listed": ""}]))

    def test_nothing_as_good_saved_is_said(self):
        self.assertIsNotNone(item_value.top_of_kind(self.bow(), [self.bow(["150% increased Physical Damage"])]))
        self.assertIsNone(item_value.top_of_kind(self.bow(), self.asks(self.bow(), 300)))

    def test_two_lines_that_add_up_are_two_near_perfect_ones(self):
        near = lambda line: value_model.standing(item_value.prepared("Gold Amulet", [line], {}, False), item_value.line_worth())[0]  # noqa: E731
        self.assertGreater(near("37% increased Rarity of Items found"), near("18% increased Rarity of Items found"))

    def test_lines_never_seen_together_are_at_most_low_confidence(self):
        found = {"similar": {"estimate": 100, "unsure": 0.3, "never_together": True}, "matches": {"estimate": None}}
        self.assertEqual((item_value.miss(found), item_value.because(found)), (item_value.APART, "its best lines never seen together"))
        self.assertGreater(item_value.miss(found)[0], item_value.ROUGH)
        found["similar"]["never_together"] = False
        self.assertEqual(item_value.miss(found)[2], "HIGH")

    def test_other_gear_has_no_share_of_damage(self):
        self.assertIsNone(value_model.natural_share("Gold Amulet", "amulets", ["+3 to Level of all Projectile Skills"]))


if __name__ == "__main__":
    unittest.main()
