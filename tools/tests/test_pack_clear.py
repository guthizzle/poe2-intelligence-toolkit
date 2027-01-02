#!/usr/bin/env python3
"""Tests of clearing packs on made-up screens (pack_play.py) and of what a build's words stand for (pack_clear.py). No PoB needed."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pack_clear as pc  # noqa: E402
from pack_play import Burst, Monster, Skill, Store, clear, clears, doomed  # noqa: E402

HIT = {"seconds": 1.0, "hit": 100.0, "crit_hit": 100.0, "crit": 0.0}


def row(n, gap=1.0, life=100.0):
    return [Monster(1 + i * gap, 7.0, life, life, 0) for i in range(n)]


def go(skill, bursts=(), monsters=None, seed=1, store=None):
    return clear(skill, list(bursts), monsters or row(5), speed=5.0, high=14.0, seed=seed, store=store)


class Play(unittest.TestCase):
    def test_the_area_level_can_be_said(self):
        """Tiers 1 to 5 are area level 65 to 69, and a level 80 character was judged on level 80 monsters."""
        import pack_clear
        self.assertEqual([pack_clear.field_of(80)["area_level"], pack_clear.field_of(80, 69)["area_level"]], [80, 69])
        self.assertLess(pack_clear.field_of(80, 69)["life"], pack_clear.field_of(80)["life"])

    def test_one_target_needs_a_use_each_and_an_area_one_for_all(self):
        self.assertEqual(go(Skill(**HIT))["uses"], 5)
        self.assertEqual(go(Skill(**HIT, radius=4.0, reach=6.0))["uses"], 1)

    def test_shards_go_off_at_the_next_hit_and_set_off_those_beside_them(self):
        palm = {"seconds": 1.0, "hit": 1.0, "crit_hit": 1.0, "crit": 0.0, "reach": 6.5, "coat": 3.8, "shard_radius": 1.1, "shard_hit": 100.0, "shard_crit_hit": 100.0}
        self.assertEqual(go(Skill(**palm))["uses"], 2)                                      # the first only coats, the second runs through all five
        self.assertGreater(go(Skill(**{**palm, "shard_radius": 0.1}))["uses"], 2)           # no blast reaches the next one
        self.assertEqual(go(Skill(**{**palm, "hit": 200.0}), monsters=row(1))["uses"], 1)   # the palm itself kills

    def test_a_bolt_goes_on_through_those_behind_and_jumps_to_those_nearby(self):
        bolt = {**HIT, "hit": 100.0, "crit_hit": 100.0, "reach": 12.0}
        self.assertEqual(go(Skill(**bolt))["uses"], 5)
        self.assertEqual(go(Skill(**bolt, pierces=4.0))["uses"], 1)
        self.assertEqual(go(Skill(**bolt, chains=4.0, chain_reach=2.0))["uses"], 1)
        self.assertEqual(go(Skill(**bolt, chains=4.0, chain_reach=0.2))["uses"], 5)                       # nobody that near
        self.assertGreater(go(Skill(**bolt, chains=4.0, chain_reach=2.0, chain_share=0.5))["uses"], 1)    # too weak after it jumped

    def test_poison_kills_after_you_are_done(self):
        r = go(Skill(**{**HIT, "hit": 1.0}, radius=4.0, reach=6.0, poison=30.0, poison_chance=1.0, poison_s=5.0))
        self.assertEqual((r["uses"], r["left"]), (1, 0))
        self.assertAlmostEqual(r["seconds"] - r["busy"], 3.3 - 1, delta=0.15)   # 99 life at 30 a second; busy until the use is over
        self.assertEqual(r["by"], {"poison": 5})

    def test_regular_poison_spreads_and_necrotic_poison_does_not(self):
        spread = Burst("Herald", "spread", 1.0, 1.8, most=5, needs="regular poison")
        one = {**HIT, "hit": 1.0, "poison": 60.0, "poison_chance": 1.0, "poison_s": 8.0}
        plain, regular, necrotic = go(Skill(**one)), go(Skill(**one), [spread]), go(Skill(**one, necrotic=True), [spread])
        self.assertLess(regular["uses"], plain["uses"])
        self.assertEqual(necrotic["uses"], plain["uses"])

    def test_a_plague_burst_needs_poison_of_any_kind_and_grows_with_it(self):
        burst = Burst("Plague", "plague", 1.0, 1.0, share=1.0, needs="poison", grows=1.0)
        one = {**HIT, "hit": 1.0, "poison": 60.0, "poison_chance": 1.0, "poison_s": 8.0, "necrotic": True}
        self.assertIn("Plague", go(Skill(**one), [burst])["by"])
        self.assertNotIn("Plague", go(Skill(**HIT), [burst])["by"])

    def test_an_explosion_that_needs_a_hit_is_not_set_off_by_poison(self):
        boom = Burst("Boom", "explode", 1.0, 1.5, share=1.0, needs="hit")
        self.assertEqual(go(Skill(**HIT), [boom])["uses"], 3)    # each kill takes the next one along, and what an explosion kills doesn't explode
        self.assertEqual(go(Skill(**HIT), [Burst("Any", "explode", 1.0, 1.5, share=1.0)])["uses"], 1)    # one after another, the whole row
        self.assertNotIn("Boom", go(Skill(**{**HIT, "hit": 1.0}, poison=60.0, poison_chance=1.0, poison_s=8.0), [boom])["by"])

    def test_overkill_burns_the_rest_of_a_pack_and_wildfire_carries_it_on(self):
        one = {**HIT, "hit": 2000.0, "crit_hit": 2000.0}
        ash, wild = Burst("Ash", "burn", 1.0, 1.5, share=0.5), Burst("Ash", "burn", 1.0, 1.5, share=0.5, wild=1.5)
        plain, burns, spreads = go(Skill(**one)), go(Skill(**one), [ash]), go(Skill(**one), [wild])
        self.assertIn("Ash", burns["by"])
        self.assertLess(burns["uses"], plain["uses"])
        self.assertLessEqual(spreads["uses"], burns["uses"])
        self.assertNotIn("Ash", go(Skill(**HIT), [ash])["by"])    # a hit that only just kills leaves nothing to burn with

    def test_what_was_lit_explodes_and_sets_off_the_next(self):
        one = {**HIT, "hit": 2000.0, "crit_hit": 2000.0}
        ash = Burst("Ash", "burn", 1.0, 1.5, share=0.5)
        death = Burst("Death", "explode", 1.0, 2.0, share=1.2, needs="ignite", lit="Ash")
        self.assertNotIn("Death", go(Skill(**one), [death])["by"], "nothing lit them")
        chained = go(Skill(**one), [ash, death])
        self.assertIn("Death", chained["by"])
        self.assertLessEqual(chained["seconds"], go(Skill(**one), [ash])["seconds"])
        mine = Burst("Death", "explode", 1.0, 2.0, share=1.2, needs="ignite", lit="hit")
        self.assertLess(go(Skill(**one, ignite=10.0, ignite_chance=1.0, ignite_s=5.0), [mine])["uses"], 5)
        self.assertEqual(go(Skill(**one), [mine])["uses"], 5, "a skill that doesn't ignite sets nothing off")

    def test_a_blast_has_its_own_damage_and_the_skills_own_ignite_kills(self):
        small, large = (go(Skill(**HIT), [Burst("Ice", "blast", 1.0, 1.5, needs="hit", flat=x, flat_crit=x)]) for x in (1.0, 100.0))
        self.assertEqual((small["uses"], large["by"]["Ice"] > 0), (5, True))
        self.assertLess(large["uses"], 5)
        weak = {**HIT, "hit": 50.0, "crit_hit": 50.0}
        burnt = go(Skill(**weak, ignite=30.0, ignite_chance=1.0, ignite_s=5.0))
        self.assertIn("ignite", burnt["by"])
        self.assertLess(burnt["uses"], go(Skill(**weak))["uses"])

    def test_an_explosion_is_as_large_as_path_of_building_says(self):
        pob = mock.Mock(parts=lambda **_: [{"id": "EnemyExplode", "name": "Boom", "part": "This Source Only, Ignoring Chance", "plain": 300.0, "crit_hit": 300.0, "crit": 0, "foe_life": 1000.0}], costs=lambda: [{"name": "Boom", "detail": {"radius": 2.5}}])
        b = {"name": "Explosive Impact", "does": "explode", "needs": None, "chance": 0.05, "life_share": 0.1, "radius_m": 2, "radius_basis": "estimate", "pob_id": None, "line": "x"}
        (got,) = pc.sized(pob, b, [], "Spark", 0.5)
        self.assertEqual((got["life_share"], got["radius_m"]), (0.15, 2.5))
        fiery = {**b, "name": "Fiery Death", "needs": "ignite", "line": "Enemies Ignited by Supported Skills have #% chance to explode on death"}
        said = [{"from": "Fiery Death", "line": "Enemies Ignited by Supported Skills have 60% chance to explode on death", "inside": ["Herald of Ash", "Spark"]}]
        self.assertEqual([(x["lit"], x["chance"]) for x in pc.sized(pob, fiery, said, "Spark", 1.0)], [("Herald of Ash", 0.6), ("hit", 0.6)])

    def test_what_a_leap_sets_off_is_judged_when_it_hits_harder(self):
        class Two:
            def parts(self):
                leap = {"name": "Leap Slam", "id": "LeapSlamPlayer", "plain": 10.0, "hits_ps": 1.5, "speed": 1.5, "mult": 1}
                return [leap, {"name": "Thunderous Impact", "id": "TriggeredThunderousImpactPlayer", "plain": 900.0, "hits_ps": 9.0, "speed": 1.5, "mult": 6}]
        self.assertEqual(pc.carried(Two(), "Leap Slam"), "Thunderous Impact")

    def test_a_skill_that_has_to_poison_first_needs_one_more_use(self):
        self.assertEqual(go(Skill(**HIT, radius=4.0, reach=6.0, first=1, poison_s=5.0))["uses"], 2)

    def test_splash_hits_those_beside_the_target_and_poisons_them_first(self):
        self.assertEqual(go(Skill(**HIT, splash=1.0))["uses"], 2)
        serpent = {**HIT, "radius": 1.0, "reach": 6.0, "first": 1, "poison_s": 9.0}
        near = lambda: row(5, 0.8)  # noqa: E731
        self.assertLess(go(Skill(**serpent, splash=1.5), (), near())["uses"], go(Skill(**serpent), (), near())["uses"])

    def test_a_store_fills_from_poison_and_is_let_go_when_full(self):
        slow = {**HIT, "hit": 1.0, "poison": 10.0, "poison_chance": 1.0, "poison_s": 60.0, "seconds": 2.0}
        full = lambda most: Store("Plague Bearer", 0.5, most, 1000.0, 9.0, 0.5)  # noqa: E731
        without, with_it, never = go(Skill(**slow)), go(Skill(**slow), store=full(15.0)), go(Skill(**slow), store=full(1e9))
        self.assertGreater(with_it["let_go"], 0)
        self.assertLess(with_it["busy"], without["busy"])
        self.assertEqual({**never, "held": 0.0}, without)

    def test_a_line_hits_all_in_front_of_you_and_nobody_beside_it(self):
        line = Skill(**HIT, line=9.0, half=0.5, reach=6.0)
        self.assertEqual(go(line)["uses"], 1)
        self.assertEqual(go(line, (), [Monster(2, 7, 100, 100, 0), Monster(2, 10, 100, 100, 0)])["uses"], 2)
        self.assertEqual(go(Skill(**HIT, line=9.0, half=0.5, reach=6.0, splash=3.0), (), [Monster(2, 7, 100, 100, 0), Monster(2, 10, 100, 100, 0)])["uses"], 1)

    def test_more_lines_reach_those_beside_the_first_and_hit_nobody_twice(self):
        three = Skill(**HIT, line=9.0, half=0.5, reach=6.0, lines=3, fan=60.0)
        beside = lambda: [Monster(3, 7, 100, 100, 0), Monster(1.5, 9.6, 100, 100, 0), Monster(1.5, 4.4, 100, 100, 0)]  # noqa: E731
        one = Skill(**HIT, line=9.0, half=0.5, reach=6.0)
        self.assertEqual((go(three, (), beside())["uses"], go(one, (), beside())["uses"]), (1, 3))
        self.assertEqual(go(Skill(**HIT, line=9.0, half=0.5, reach=6.0, lines=3), (), row(1, life=250.0))["uses"], 3)    # all on one spot
        self.assertLess(go(Skill(**HIT, line=9.0, half=0.5, reach=6.0, lines=2.5, fan=60.0), (), beside())["uses"], 3)

    def test_a_skill_around_you_hits_while_you_walk(self):
        spin = go(Skill(**{**HIT, "seconds": 0.2}, radius=1.0, walking=True), (), row(5, 2.0))
        still = go(Skill(**{**HIT, "seconds": 0.2}, radius=1.0, reach=1.0), (), row(5, 2.0))
        self.assertEqual(spin["left"], 0)
        self.assertLessEqual(spin["seconds"], still["seconds"])

    def test_a_limit_of_poisons_holds(self):
        m = Monster(0, 0, 100, 100, 0, [[10, 9, True], [10, 9, True]])
        self.assertTrue(doomed(m, 0, 0))
        self.assertFalse(doomed(m, 0, 1))

    def test_a_use_that_jumps_from_enemy_to_enemy_goes_on_with_every_kill(self):
        """Eviscerate was judged by one strike as a whole use."""
        jumps = {**HIT, "seconds": 0.1, "radius": 6.0, "reach": 6.0, "jumps": 2.0}
        r = go(Skill(**jumps, per_kill=1.0), (), row(5))
        self.assertEqual((r["uses"], r["strikes"], r["left"]), (1, 5, 0))
        self.assertAlmostEqual(r["seconds"], 0.5, delta=0.15)
        self.assertEqual(go(Skill(**jumps), (), row(4))["uses"], 2)          # two strikes a use, one enemy each
        self.assertEqual(go(Skill(**jumps, splash=3.0), (), row(4))["uses"], 1)      # and with splash the ones beside them too
        far = lambda: row(8, 2.0)  # noqa: E731
        self.assertLess(go(Skill(**jumps, per_kill=1.0, grows=0.2, grows_most=1.0), (), far())["uses"], go(Skill(**{**jumps, "radius": 3.0}, per_kill=1.0), (), far())["uses"])

    def test_what_a_use_needs_first_takes_its_time_before_each(self):
        jumps = {**HIT, "seconds": 0.1, "radius": 6.0, "reach": 6.0, "jumps": 2.0}
        free, paid = go(Skill(**jumps), (), row(4)), go(Skill(**jumps, before=1.0, before_reach=6.0), (), row(4))
        self.assertEqual((free["uses"], paid["uses"]), (2, 2))
        self.assertAlmostEqual(paid["seconds"] - free["seconds"], 2.0, delta=0.15)

    def test_a_grenade_waits_for_its_fuse_and_nobody_throws_at_the_same_pack_meanwhile(self):
        r = go(Skill(**{**HIT, "seconds": 0.2}, radius=4.0, reach=12.0, fuse=2.0))
        self.assertEqual((r["uses"], r["left"]), (1, 0))
        self.assertAlmostEqual(r["seconds"], 2.0, delta=0.15)

    def test_the_ring_of_small_grenades_kills_those_the_first_blast_missed(self):
        near = lambda: [Monster(5, 7, 100, 100, 0), *(Monster(5 + 2.5 * dx, 7 + 2.5 * dy, 100, 100, 0) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))]  # noqa: E731
        one = {**HIT, "seconds": 0.2, "radius": 1.0, "reach": 12.0, "fuse": 0.4}
        ringed = Skill(**one, ring=18, ring_radius=1.5, ring_near=1.0, ring_far=4.0, ring_fuse=0.6, ring_share=1.0)
        self.assertGreater(go(Skill(**one), (), near())["uses"], go(ringed, (), near())["uses"])
        self.assertGreaterEqual(go(ringed, (), near())["seconds"], 1.0)

    def test_the_same_screens_for_every_skill(self):
        field = {"packs": 2, "size": 5, "spread": 1.0, "magic": 0.0, "magic_life": 1.0, "life": 100.0, "wide": 24.0, "high": 14.0}
        a, b = (clears(Skill(**HIT, radius=2.0), [], n=4, seed=1, speed=5.0, **field) for _ in range(2))
        self.assertEqual(a, b)
        self.assertEqual(a["left"], 0)


class Words(unittest.TestCase):
    def test_what_the_build_wears_is_found_by_its_words(self):
        lines = ["Each Poison affecting enemies you kill is Spread to 5 enemies within 1.8 metres", "Enemies you kill have a 7% chance to explode, dealing a quarter of their maximum Life as Chaos damage"]
        self.assertEqual({r["name"] for r in pc.bursts_of(lines)}, {"Herald of Plague", "Kulemak explosion"})
        self.assertEqual([r["name"] for r in pc.bursts_of(lines, ["bursting plague"], ["Herald of Plague", "Kulemak explosion"])], ["Bursting Plague"])
        with self.assertRaises(ValueError):
            pc.bursts_of([], ["Nothing"])

    def test_fissures_are_counted_from_the_supports_and_the_chance(self):
        self.assertEqual(pc.fissures(["Supported Skills deal 40% less Damage"]), 1)
        self.assertEqual(pc.fissures(["Supported Skills create 2 additional fissures"]), 3)
        self.assertAlmostEqual(pc.fissures(["Supported Skills create an additional fissure", "Skills which create Fissures have a 20% chance to create an additional Fissure", "10% Surpassing Chance to create an additional Fissure",
                                            "Notable Passive Skills in Radius also grant 4% Surpassing Chance to create an additional Fissure"]), 2.3)

    def test_a_seed_that_waits_for_other_damage_is_known_by_its_words(self):
        page = (Path(pc.__file__).parent.parent / "data/skill-gems-1_0/gems/living-bomb.md").read_text(encoding="utf-8")
        self.assertRegex(page, pc.WAITS)

    def test_uses_on_one_monster(self):
        s = Skill(**{**HIT, "crit": 0.5, "crit_hit": 300.0}, hits=2.0)      # 400 a use on average
        self.assertEqual(pc.on_one(s, {"life": 400.0, "magic_life": 2.5}), {"normal": 1, "magic": 3})

    def test_a_skill_that_uses_up_charges_takes_the_rest_of_its_cycle_along(self):
        """Two Engages in one weapon set and Eviscerate in the other: two presses before each use, and the change of weapons is instant [R-0714]."""
        costs = [{"name": n, "group": g, "mana": 1, "mana_ps": 0, "speed": 4.0, "strikes": 1, "crossbow": False, "cooldown": 0, "cast": 0.25, "lands": "middle", "stored": 0, "duration": 0,
                  "prices": [], "detail": {"range": 2.3}} for g, n in enumerate(("Engage", "Eviscerate"), 1)]
        pob = mock.Mock(file="a.xml", costs=lambda: costs)
        with mock.patch.object(pc.fight_rows, "plan_of", return_value={"cycle": "Engage*2, Eviscerate"}):
            seconds, near, said = pc.needed_first(pob, {}, "Eviscerate", ["RequiresCharges"])
            self.assertEqual((seconds, near), (0.5, 2.3))
            self.assertIn("Engage*2", said)
            self.assertEqual(pc.needed_first(pob, {}, "Eviscerate", [])[0], 0.0)
        with mock.patch.object(pc.fight_rows, "plan_of", return_value={}):
            self.assertIn("too fast", pc.needed_first(pob, {}, "Eviscerate", ["RequiresCharges"])[2])

    def test_a_ring_gets_its_size_from_the_part_pob_shows(self):
        parts = [{"set": n, "group": 1, "picked": n == 2, "plain": p, "crit_hit": p, "projectiles": c, "detonation": 0.5} for n, p, c in ((1, 200.0, 1), (2, 100.0, 18))]
        s = Skill(**HIT, radius=0.7)
        pc.ring(s, pc.fight_rows.pack_skill("ClusterGrenadePlayer"), parts, 1.0)
        self.assertEqual((s.radius, s.ring_radius, s.ring, s.ring_share, s.hit), (1.25, 0.7, 18, 0.5, 200.0))

    def test_a_steered_circle_is_as_large_as_the_game_says_not_as_far_as_it_reaches(self):
        row = pc.fight_rows.pack_skill("WyvernFlameBreathPlayer")
        for shown, real in ((7.0, 2.0), (4.9, 1.4)):
            s = pc.Skill("Flame Breath", 100.0, 0.5, 0.0)
            s.radius = shown
            pc.shape(s, row, 0.0)
            self.assertAlmostEqual(s.radius, real)

    def test_the_screen_follows_the_level(self):
        self.assertEqual(pc.field_of(100)["area_level"], 80)
        self.assertLess(pc.field_of(33)["life"], pc.field_of(80)["life"] / 10)

    def test_frostbolts_explosion_waits_for_a_wall(self):
        self.assertEqual(pc.fight_rows.pack_skill("FrostboltPlayer")["terrain_part"], "Explosion")
        self.assertIsNone(pc.fight_rows.pack_skill("SunderPlayer")["terrain_part"])


if __name__ == "__main__":
    unittest.main()
