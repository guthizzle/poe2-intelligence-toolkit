#!/usr/bin/env python3
"""Tests of the boss presets (juice_boss.py) and of the fight that spends mana use by use (mana_fight.py).

  python tools/tests/test_juice_boss.py
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import juice_boss as jb  # noqa: E402
import mana_fight as mf  # noqa: E402


def boss(preset="giga-juice", case="expected", **change):
    return jb.build_boss({**jb.PRESETS[preset], **change}, case)


class Boss(unittest.TestCase):
    def test_mana_that_comes_by_itself_counts_as_mana_to_spend(self):
        # the supports step gave up Payload though flask and Remnants paid for it: 23.7M to 21.5M (2027-01-01)
        seen = {"flask": None, "work": 1e6, "sure": 0.8}
        m = {"dps": 1e4, "mana_unreserved": 0, "mana": 1000, "mana_flask": 1.5}
        self.assertEqual(mf.spare(m, seen), 0)
        self.assertAlmostEqual(mf.spare(m, {**seen, "itself": 100, "found": 0.2}), 0.8 * (150 + 200))

    def test_the_older_presets_kept_their_numbers(self):
        self.assertEqual([boss("full-juice-city", c)["effective_hp"] for c in ("expected", "worst")], [56155563, 71674690])
        self.assertEqual([boss("full-juice-6mod", c)["effective_hp"] for c in ("expected", "worst")], [25052362, 40300193])
        self.assertEqual(boss("no-juice")["effective_hp"], 2252212)

    def test_the_low_end_is_the_librarys(self):
        self.assertAlmostEqual(boss("full-juice-city")["effective_hp_low_end"] / 1e6, 26, delta=0.5)

    def test_a_total_row_is_not_a_skill(self):
        """PoB lists stacked Necrotic Poison as its own row, bigger than the skill that made it; no gem has that name."""
        pob = mock.Mock()
        pob.with_settings.return_value = {"dps": 30e6}
        pob.saved_form.return_value = {"stats": {"CritChance": 50, "CritMultiplier": 3}}
        pob.view.return_value = {"sources": [{"name": "Snake", "dps": 1e6, "count": 1}, {"name": "Necrotic Poison DPS", "dps": 29e6, "count": 1}]}
        self.assertEqual(jb.live_ttk(pob, {"context": {"main_skill": "Snake"}}, boss())["damage_skill"], "Snake")

    def test_pob_works_out_the_biggest_hits_against_this_boss(self):
        """A physical hit partly taken as fire meets the boss's penetration, which dividing PoB's number afterwards missed."""
        pob = mock.Mock()
        pob.with_settings.side_effect = [{"dps": 30e6}, {"dps": 1, "phys_max_hit": 3500, "fire_max_hit": 4700, "cold_max_hit": 4700, "lightning_max_hit": 3800, "chaos_max_hit": 4900}]
        pob.saved_form.return_value = {"stats": {"PhysicalMaximumHitTaken": 4400, "FireMaximumHitTaken": 10000, "FireResist": 75}}
        pob.view.return_value = {"sources": []}
        got = jb.live_ttk(pob, {"context": {"main_skill": "Snake"}}, boss())["survival"]
        self.assertEqual((got["Physical"]["max_hit_in_juice"], got["Fire"]["max_hit_in_juice"]), (3500, 4700))
        self.assertIn("enemyFirePen", pob.with_settings.call_args.args[0])

    def test_giga_has_18_on_the_map_and_30_in_all(self):
        b = boss()
        self.assertEqual(b["modifiers"], {"map": 18, "on_the_boss": 6, "other_lines_on_the_boss": 6, "all": 30})
        self.assertEqual(b["effective_hp"], boss(case="worst")["effective_hp"])      # nothing left to roll
        self.assertGreater(b["effective_hp"], boss("full-juice-city", "worst")["effective_hp"])

    def test_giga_slows_life_recovery(self):
        self.assertAlmostEqual(jb.build_boss(jb.PRESETS["giga-juice"], "expected")["life_recovery_less_pct"], 45, delta=1)
        self.assertEqual(jb.build_boss(jb.PRESETS["full-juice-city"], "expected")["life_recovery_less_pct"], 0)

    def test_leech_shrinks_with_the_damage_the_boss_takes(self):
        """A Blood Mage's life lasted only because PoB's hits leech at the 40,000 cap, and a juiced boss takes a thirteenth of them (2026-12-30)."""
        m = {"life_leech": 1000.0, "life_on_hit": 100.0, "mana_leech": 0.0, "mana_on_hit": 0.0}
        hit = {"name": "Slam", "plain": 200_000.0, "crit_hit": 200_000.0, "crit": 50.0}
        got = jb.leeched(m, [hit], {"damage_taken_mult": 0.1}, "Slam")
        self.assertAlmostEqual(got["life_leech"], 100 + 900 * 0.5, msg="20,000 of the 40,000 that count; the gain on hit stays")
        self.assertEqual(jb.leeched(m, [hit], {"damage_taken_mult": 1.0}, "Slam"), m)
        self.assertEqual(jb.leeched(m, [], {"damage_taken_mult": 0.1}, "Slam"), m)

    def test_a_powerful_boss_has_twice_the_life(self):
        plain, powerful = (jb.build_boss({**jb.PRESETS["no-juice"], "powerful": p}, "expected") for p in (False, True))
        self.assertAlmostEqual(powerful["life"] / plain["life"], 2, places=5)
        self.assertIn("S-0611", powerful["unknowns"][0])

    def test_only_one_aura(self):
        with self.assertRaises(SystemExit):
            jb.apply_sets(jb.PRESETS["giga-juice"], ["boss_mods=Haste Aura,Siphons Flask Charges"])

    def test_a_resistant_boss_differs_by_element(self):
        b = boss(boss_mods=["Fire Resistant", "Chaos Resistant"])["res_by_element"]
        self.assertEqual((b["fire"]["cap"], b["cold"]["cap"], b["chaos"]["added"]), (85, 75, 50))
        self.assertEqual(round(b["fire"]["added"] - b["cold"]["added"]), 50)

    def test_a_skill_is_survived_by_all_it_carries(self):
        plain = {"base_hit_reference": 100, "damage_inc_pct": 0, "damage_final_mult": 1, "physical_damage_inc_pct": 0, "crit_bonus_pct": 100,
                 "extra_damage_as_pct": {"chaos": 50}}
        r = jb.skills_survived(plain, {t: 300 for t in ("Physical", "Fire", "Cold", "Lightning", "Chaos")})
        self.assertEqual(r["Physical"], {"pct": 200, "crit_pct": 100})   # 100 physical and 50 chaos for each plain hit


def press(seconds=1.0, cost=0.0, gain=0.0, deals=True):
    return {"skill": "x", "seconds": seconds, "cost": cost, "gain": gain, "leech": 0.0, "deals": deals}


FLASK = {"name": "test", "mana": 100.0, "seconds": 2.0, "per_use": 10, "charges": 20, "instant": 0.0}


class Fight(unittest.TestCase):
    def test_a_pool_that_covers_the_fight_never_waits(self):
        r = mf.play(mf.Pool(100, 0), [press(cost=10)], 5)
        self.assertEqual((r["killed"], r["time_s"], r["first_dry_s"], r["mana_left"]), (True, 5.0, None, 50))

    def test_a_short_pool_waits_for_mana(self):
        r = mf.play(mf.Pool(100, 10), [press(cost=60)], 3)       # 100 > 50 left, waits 1 s for the second, 5 s for the third
        self.assertEqual(r["first_dry_s"], 1.0)
        self.assertAlmostEqual(r["time_s"], 9.0, delta=0.1)

    def test_no_way_to_pay_is_no_kill(self):
        self.assertFalse(mf.play(mf.Pool(100, 0), [press(cost=60)], 5)["killed"])

    def test_building_charges_takes_time_and_deals_nothing(self):
        self.assertAlmostEqual(mf.play(mf.Pool(100, 0), [press(deals=False), press()], 3)["time_s"], 6.0, delta=0.05)

    def test_a_flask_runs_out_of_charges(self):
        r = mf.play(mf.Pool(200, 0, FLASK), [press(cost=50)], 60)
        self.assertEqual((r["killed"], r["flask_uses"]), (False, 2))

    def test_a_flask_siphon_eats_the_charges(self):
        r = mf.play(mf.Pool(200, 0, FLASK, siphon=True), [press(cost=5)], 60)
        self.assertEqual(r["flask_uses"], 0)                     # 20 charges are gone after 20 s, before the flask fits

    def test_boss_hits_come_out_of_the_mana_that_pays(self):
        free = mf.play(mf.Pool(100, 20), [press(0.5, cost=10)], 10)
        weak, strong = (mf.play(mf.Pool(100, gain, struck=(0.5, 2.0)), [press(0.5, cost=10)], 10) for gain in (20, 60))
        self.assertIsNone(free["first_dry_s"])
        self.assertNotIn("boss_hits", free)
        self.assertGreater(weak["time_s"], free["time_s"] + 1.5)        # 45 a second go out, 20 come back
        self.assertGreater(weak["hits_past_mana"], 0)
        self.assertEqual((strong["first_dry_s"], strong["hits_past_mana"], strong["time_s"]), (None, 0, free["time_s"]))

    def test_caught_in_the_drain_costs_the_whole_pool(self):
        free, caught = (mf.play(mf.Pool(100, 20, caught=(1.0, 1.0 + s)), [press(0.5, cost=10)], 5) for s in (0, 2.5))
        self.assertIsNone(free["first_dry_s"])
        self.assertGreater(caught["time_s"], free["time_s"] + 2)
        self.assertEqual(caught["lowest_mana"], 0)

    def test_areas_take_time_to_lay(self):
        main = {"name": "area", "limit": 6, "areas": 1, "mana": 50, "speed": 2, "duration": 20}
        r = mf.play_areas(mf.Pool(1000, 0), main, [], 10, 1.5, 0.1137)
        self.assertGreater(r["time_s"], 12)
        self.assertLess(r["time_s"], 15)
        self.assertIsNone(r["first_dry_s"])
        self.assertIsNotNone(mf.play_areas(mf.Pool(120, 10), main, [], 10, 1.5, 0.1137)["first_dry_s"])


CASTS = [{"name": "Engage", "mana": 100, "speed": 4, "crossbow": False}, {"name": "Slam", "mana": 300, "speed": 2, "crossbow": False},
         {"name": "Shot", "mana": 0, "speed": 20, "crossbow": True}]


class NoButton(unittest.TestCase):
    """Flasks nobody presses."""

    FLASKS = {f"Ultimate {kind.title()} Flask": {"gives": kind, "amount": n, "seconds": 3, "charges_used": 10, "charges": 75} for kind, n in (("mana", 310), ("life", 920))}

    def setUp(self):
        patch = mock.patch.object(mf.pob_facts, "flasks", lambda: self.FLASKS)
        patch.start()
        self.addCleanup(patch.stop)

    LAVIANGA = "Rarity: UNIQUE\nLavianga's Spirits\nUltimate Mana Flask\nQuality: 20\n75% reduced Amount Recovered\nThis Flask cannot be Used but applies its Effect constantly"
    LIFE = "Rarity: MAGIC\nUltimate Life Flask\nUltimate Life Flask"

    def test_laviangas_runs_by_itself(self):
        r = mf.runs_itself({"Flask 2": self.LAVIANGA}, self.LAVIANGA)
        self.assertEqual(r["flasks"], ["Lavianga's Spirits"])
        self.assertAlmostEqual(r["mana"], 310 * 1.2 * 0.25 / 3)
        self.assertAlmostEqual(mf.runs_itself({"Flask 2": self.LAVIANGA}, "", halved=True)["mana"], r["mana"] / 2)
        self.assertIsNone(mf.flask_of({"Flask 2": self.LAVIANGA}, self.LAVIANGA))

    def test_increased_flask_recovery_is_put_on_top(self):
        alone = mf.runs_itself({"Flask 2": self.LAVIANGA}, self.LAVIANGA)
        self.assertAlmostEqual(mf.flask_times(alone, {"mana_flask": 1.7, "life_flask": 1})["mana"], alone["mana"] * 1.7)
        self.assertEqual(mf.flask_times(alone, {}), alone)

    def test_a_flask_with_modifiers_has_pobs_numbers(self):
        flask = {"Flask 2": "Rarity: MAGIC\nUltimate Mana Flask\nUltimate Mana Flask\nQuality: 20\n50% increased Amount Recovered"}
        known = {"Flask 2": {"mana": 558.0, "seconds": 3.0, "per_use": 10, "charges": 75, "instant": 0.9}}
        self.assertAlmostEqual(mf.flask_of(flask, "")["mana"], 372)
        got = mf.flask_of(flask, "Mageblood", known)
        self.assertEqual((got["mana"], got["instant"], got["name"]), (558.0, 1.0, "Ultimate Mana Flask"))
        self.assertIsNone(mf.flask_of({"Flask 2": self.LAVIANGA}, self.LAVIANGA, {"Flask 2": known["Flask 2"]}))

    def test_a_life_flask_only_with_reverie(self):
        self.assertEqual(mf.runs_itself({"Flask 1": self.LIFE}, self.LIFE)["flasks"], [])
        reverie = "Non-Unique Life Flasks apply their Effects constantly"
        self.assertGreater(mf.runs_itself({"Flask 1": self.LIFE}, reverie)["life"], 0)


class Remnants(unittest.TestCase):
    MANA = {"name": "Mana Remnants", "support": False, "lines": ["Spawn a Remnant on Critically Hitting a target affected by an Elemental Ailment, no more than once every 2 seconds", "Each Remnant grants 300 Mana"]}
    LIFE = {"name": "Life Remnants", "support": False, "lines": ["Spawn a Remnant on Hitting a target, no more than once every 3 seconds", "Each Remnant grants 400 Life"]}
    POTENCY = {"name": "Remnant Potency", "support": True, "lines": ["Remnants from Supported Skills have\n25% increased effect"]}

    def found(self, *gems, lines=(), crits=1.0, ailing=1.0):
        return mf.remnants([{"gems": list(gems)}], list(lines), 5.0, crits, ailing, {"mana": 1000, "life": 2000})

    def test_scraps_that_pay_for_throws_count_as_remnants_collected(self):
        loop = [{"gems": [{"name": "Scrap Collector", "support": False, "lines": ["Gain an Ordnance after collecting 4 Scrap Parts"]}]}]
        pools, rune = {"mana": 1000, "life": 2000}, "Recover 3% of Maximum Mana when you collect a Remnant"
        self.assertAlmostEqual(mf.scraps(loop, [rune], 2.2, 0.2, pools)["mana"], 2 * 4 * 30)
        self.assertAlmostEqual(mf.scraps(loop, [rune], 2.2, 0.2, pools)["a_throw"], 2 * 4 * 0.03 / 2.2)   # of maximum mana, whatever the pool
        self.assertAlmostEqual(mf.scraps(loop, [rune, "15% chance for Remnants you create to grant their effects twice"], 2.2, 0.2, pools)["mana"], 240 / 1.15)
        self.assertEqual(mf.scraps(loop, [], 2.2, 0.2, pools)["mana"], 0)
        self.assertEqual(mf.scraps(loop, [rune], 0.1, 0.2, pools)["mana"], 0)
        self.assertEqual(mf.scraps([], [rune], 2.2, 0.2, pools)["mana"], 0)

    def test_overflow_is_only_held_when_the_remnants_pay_for_the_skill(self):
        said = mf.overflow(3000, 1000, 90, 0.5)
        self.assertIn("4,500", said)
        self.assertIn("2 uses", said)
        self.assertIn("not on a boss", said)
        self.assertIn("builds up", mf.overflow(3000, 40, 90, 0.5))

    def test_toughness_follows_the_mana_that_is_left(self):
        class Fake:
            def with_settings(self, sets=None):
                mana = 1500 if sets else 2000
                return {"mana": mana, "ehp": 1000 + 2 * mana, "phys_max_hit": 500 + mana}
        full, low = mf.tough_at(Fake(), [2000, 0])
        self.assertEqual((full["ehp"], full["phys_max_hit"]), (5000, 2500))
        self.assertEqual((low["ehp"], low["phys_max_hit"]), (1000, 500))

    def test_every_explosion_can_drop_a_scrap_and_found_says_how_many_you_collect(self):
        loop = [{"gems": [{"name": "Scrap Collector", "support": False, "lines": ["Gain an Ordnance after collecting 4 Scrap Parts", "85% Surpassing Chance to spawn a Scrap Part Remnant when one of your Grenades or Traps Detonates"]},
                          {"name": "Abundant Remnants II", "support": True, "lines": ["35% chance for Supported Skills to create an additional Remnant"]}]},
                {"gems": [{"name": "Payload", "support": True, "lines": ["Grenades fired by Supported Skills have 50% chance to activate a second time"]}]}]
        pools, rune = {"mana": 1000, "life": 2000}, "Recover 3% of Maximum Mana when you collect a Remnant"
        half = mf.scraps(loop, [rune], 2.0, 0.2, pools, 19, 0.5)
        self.assertAlmostEqual(half["a_throw"], 19 * 1.5 * 0.85 * 1.35 * 0.5 * 0.03)
        self.assertAlmostEqual(mf.scraps(loop, [rune], 2.0, 0.2, pools, 19, 0)["mana"], 1.8 * 4 * 30)   # never fewer than the throws need, never more without `found`
        twice = mf.scraps(loop, [rune, "Grenades have 15% chance to activate a second time"], 2.0, 0.2, pools, 19, 0.5)
        self.assertAlmostEqual(twice["a_throw"] / half["a_throw"], 1.65 / 1.5)

    def test_a_setting_can_be_assumed_for_one_command(self):
        import os
        from unittest import mock
        mf.fight_rows.settings.cache_clear()
        self.addCleanup(mf.fight_rows.settings.cache_clear)
        with mock.patch.dict(os.environ, {"POE2_ASSUME": "scraps_found=0.25"}):
            self.assertEqual(mf.fight_rows.setting("scraps_found"), 0.25)
        mf.fight_rows.settings.cache_clear()
        with mock.patch.dict(os.environ, {"POE2_ASSUME": "scrap=1"}), self.assertRaises(SystemExit):
            mf.fight_rows.settings()

    def setUp(self):
        self.half = mf.fight_rows.setting("remnants_found")

    def test_one_every_so_many_seconds_after_the_next_crit(self):
        self.assertAlmostEqual(self.found(self.MANA)["mana"], 300 / 3 * self.half)
        self.assertAlmostEqual(self.found(self.LIFE)["life"], 400 / 3.2 * self.half)   # a hit will do

    def test_none_without_crits_or_ailments(self):
        self.assertEqual(self.found(self.MANA, crits=0)["mana"], 0)
        self.assertEqual(self.found(self.MANA, ailing=0), {"mana": 0.0, "life": 0.0, "said": []})

    def test_supports_and_passives_help(self):
        lines = ["Remnants you create have 50% increased effect", "10% chance to create an additional Remnant", "Recover 3% of Maximum Mana when you collect a Remnant"]
        self.assertAlmostEqual(self.found(self.MANA, self.POTENCY, lines=lines)["mana"], (300 * 1.75 + 30) * 1.1 / 3 * self.half)


class Cycle(unittest.TestCase):
    def test_a_step_can_be_kept_up(self):
        casts = [{"name": n, "mana": 10, "speed": 2.0, "duration": d, "crossbow": False} for n, d in (("Despair", 8.0), ("Spark", 0))]
        a, b = mf.read_cycle("keep Despair*2, Spark*3", casts, "Spark", 0.0)[:2]
        self.assertEqual((a["skill"], a["keep"], a["lasts"], a["deals"]), ("Despair", 2, 8.0, False))
        self.assertNotIn("keep", b)
        with self.assertRaises(ValueError):
            mf.read_cycle("keep Spark", casts, "Spark", 0.0)

    def test_a_cycle_is_priced_by_pob(self):
        flurry = mf.read_cycle("Slam", [{**c, "speed": 4.0, "strikes": 8, "mana": 30, "mana_ps": 15, "cooldown": 0} for c in CASTS if c["name"] == "Slam"], "Slam", 0)[0]
        self.assertEqual((flurry["seconds"], flurry["cost"]), (2.0, 30), "one use lasts for all its strikes and pays once")
        c = mf.read_cycle("Engage*2, Slam@1.5+40", CASTS, "Slam", 0)
        self.assertEqual([(s["seconds"], s["cost"], s["gain"], s["deals"]) for s in c], [(0.25, 100, 0, False)] * 2 + [(1.5, 300, 40, True)])

    def test_at_speed_follows_the_gear_and_waits_for_no_cooldown(self):
        """A search with a saved cycle of Engage@speed stopped at the word."""
        strike = [{**CASTS[0], "name": "Engage", "speed": 4.0, "cooldown": 1.0}]
        for speed, seconds in ((4.0, 0.25), (5.0, 0.2)):
            step = mf.read_cycle("Engage@speed", [{**strike[0], "speed": speed, "cast": 0}], "Engage", 0)[0]
            self.assertEqual((step["seconds"], step["cooldown"]), (seconds, 0.0))

    def test_a_crossbow_shot_needs_its_cost(self):
        with self.assertRaisesRegex(ValueError, "no cost"):
            mf.read_cycle("Shot", CASTS, "Shot", 0)
        self.assertEqual(mf.read_cycle("Shot=24.2+38", CASTS, "Shot", 0)[0]["cost"], 24.2)
        self.assertEqual(mf.read_cycle("Slam@0.0", CASTS, "Slam", 0)[0]["seconds"], 0)   # sent off with another use

    def test_an_unknown_skill_is_refused(self):
        with self.assertRaisesRegex(ValueError, "has no skill"):
            mf.read_cycle("Smash", CASTS, "Slam", 0)


if __name__ == "__main__":
    unittest.main()
