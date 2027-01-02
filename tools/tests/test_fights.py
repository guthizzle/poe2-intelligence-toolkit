#!/usr/bin/env python3
"""Tests the fight simulation on made-up numbers worked out by hand (fight_play.py), its rows and saved plans (fight_rows.py), and how rows and PoB's
numbers become a fight (fights.py). No PoB needed: test_fights_pob.py has that part."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import db  # noqa: E402
import fight_play as fp  # noqa: E402
import fight_rows as rows  # noqa: E402
import fights  # noqa: E402
import mana_fight  # noqa: E402
import records  # noqa: E402
from fight_play import Ailment, Blow, Change, Trigger  # noqa: E402


def every(seconds, gap=1.0, skill="x"):
    return [(i * gap, gap, skill) for i in range(int(seconds / gap))]


def part(**more):
    """A row as Pob.parts gives it."""
    return {"name": "Slam", "id": "SlamPlayer", "set": 1, "part": "Slam", "skill_part": None, "plain": 100.0, "crit_hit": 200.0, "crit": 0.0, "lo": 1.0, "hi": 1.0, "speed": 2.0, "hits_ps": 2.0, "mult": 1.0,
            "dot_dps": 0.0, "cooldown": 0.0, "stored": 0, "duration": 0, "projectiles": 0, "shotgun": False, "crossbow": False, "triggered": False, "triggers_ps": 0, "minion": False, "held": False,
            "detonation": 0.0, "limit": 0, "cast": 0.5, "mana": 0, "life": 0, "mana_ps": 0, "life_ps": 0, "supports": [], "ailments": {}, "group": 1, "nth": 1, "picked": True, "counted": True, "count": 1, "main": True, **more}


BASE = {"mana_unreserved": 100, "mana_regen": 0, "mana_leech": 0, "life": 1000, "life_regen": 0, "life_leech": 0, "poison_rate": 1.0}


def told(**more):
    return {"main": "Slam", "plan": {}, "chances": {}, "runs_itself": 0.0, "changes": [], **more}


def sim(*parts, m=BASE, seconds=20, n=20, **more):
    return fights.simulate(list(parts), told(**more), m, seconds=seconds, n=n)


SIGIL = {"name": "Sigil", "grows": "mana spent", "mana_share": 0.5, "every_s": 1, "lasts": 10.0, "factors": [0.5, 0.75, 1.0], "basis": "game text", "why": "why", "source": "page"}


class Stages(unittest.TestCase):
    def line(self, presses, spent, grows="mana spent", lasts=10.0, seconds=20):
        return fp.stage_times(presses, spent, skill="sigil", grows=grows, step=50, every=1, lasts=lasts, factors=[1, 2, 3], seconds=seconds)

    def test_a_stage_comes_with_the_mana_spent_and_never_faster_than_one_a_second(self):
        self.assertEqual(self.line(every(5), {"x": 25})[:3], [(0.0, 1), (1.0, 2), (3.0, 3)])
        fast = self.line(every(3, 0.5), {"x": 500})
        self.assertEqual(fast[:3], [(0.0, 1), (1.0, 2), (2.0, 3)])

    def test_it_starts_again_when_it_ends_or_is_pressed(self):
        self.assertIn((10.0, 1), self.line(every(20), {"x": 50}))   # placed again by itself
        pressed = [*every(4), (4.0, 1.0, "sigil"), (5.0, 1.0, "x"), (30.0, 1.0, "x")]
        line = self.line(pressed, {"x": 50}, seconds=40)
        self.assertIn((4.0, 1), line)
        self.assertEqual(line[-1], (14.0, 1))   # nobody placed it again
        self.assertEqual(self.line([], {}, grows="time", lasts=0.0), [(0.0, 1), (1.0, 2), (2.0, 3)])

    def test_the_damage_follows_the_stages(self):
        r = fp.fight([Blow("a", "x", 100, each=1, speed=1)], [], every(4), seconds=4, power=[(0.0, 0.5), (2.0, 1.0)])
        self.assertAlmostEqual(r["damage"], 100 * (0.5 + 1 + 1 + 1))   # a hit lands as its use ends

    def test_a_loadout_says_how_often_it_has_all_of_them(self):
        m = {**BASE, "mana": 100, "mana_unreserved": 1e6}
        r = sim(part(mana=50, cast=1.0, speed=1.0, hits_ps=1.0), m=m, stages=[SIGIL])
        steady = sim(part(mana=50, cast=1.0, speed=1.0, hits_ps=1.0), m=m)
        self.assertLess(r["cases"]["likely"]["dps"], steady["cases"]["likely"]["dps"])
        self.assertTrue(any("has them all" in t and "placed again" in t for t in r["assumed"]))

    def test_a_triggered_main_skill_without_a_cycle_keeps_pobs_stages(self):
        r = sim(part(triggered=True), m={**BASE, "mana": 100}, stages=[SIGIL])
        self.assertTrue(any("save it with plan --cycle" in t for t in r["assumed"]))


def step(skill, seconds=1.0, **more):
    return {"skill": skill, "seconds": seconds, "cost": 0.0, "life": 0.0, "gain": 0.0, "leech": 0.0, "deals": True, "cooldown": 0.0, "stored": 1, **more}


class Typed(unittest.TestCase):
    def test_a_triggered_skill_without_a_rate_hits_as_often_as_the_plan_says(self):
        zero = part(name="Stampede", id="StampedePlayer", part="Stampede", triggered=True, speed=0, hits_ps=0, main=False, counted=False, plain=1000.0)
        self.assertAlmostEqual(sim(part(), zero)["cases"]["likely"]["dps"], sim(part())["cases"]["likely"]["dps"], delta=1)
        r = sim(part(), zero, plan={"counts": "Stampede@2.5", "why": "counted by hand"}, seconds=60, n=40)
        self.assertAlmostEqual(r["cases"]["likely"]["dps"] - 200, 2500, delta=80)
        self.assertTrue(any("2.5 times a second, as the plan says (counted by hand)" in t for t in r["assumed"]))

    def test_the_names_and_rates_are_kept_apart(self):
        self.assertEqual(records.counts_of("Comet: Fire-Infused; Vivid Stampede@2.5"), [("Comet: Fire-Infused", None), ("Vivid Stampede", 2.5)])
        self.assertEqual(records.counts_of(None), [])


class KeptUp(unittest.TestCase):
    def test_it_is_pressed_again_only_as_one_runs_out(self):
        presses = fp.press_times([step("curse", keep=1, lasts=5.0, deals=False), step("x")], 13)
        self.assertEqual([t for t, _, s in presses if s == "curse"], [0.0, 5.0, 10.0])
        self.assertEqual(len(presses), 13)
        self.assertEqual(fp.lying(presses, "curse", 5.0, 1)[:2], [(0.0, 0.0), (1.0, 1.0)])

    def test_scraps_pay_by_the_throw_and_grow_with_the_pool(self):
        throw = lambda mana, **more: sim(part(name="Slam Grenade", stored=3, mana=50), m={**BASE, "mana": mana, "mana_regen": 10}, main="Slam Grenade", **more)["cases"]["likely"]["dps"]  # noqa: E731
        self.assertLess(throw(100), throw(100, a_throw=0.2))
        self.assertLess(throw(100, a_throw=0.2), throw(250, a_throw=0.2))   # a search that adds maximum mana gets it back

    def test_mana_that_takes_the_hits_too_pays_for_less(self):
        throw = lambda regen, **more: sim(part(name="Slam Grenade", stored=3, mana=10), m={**BASE, "mana": 100, "mana_regen": regen}, main="Slam Grenade", **more)  # noqa: E731
        likely = lambda r: r["cases"]["likely"]["dps"]  # noqa: E731
        self.assertLess(likely(throw(30, shielded=True)), likely(throw(30)) * 0.8)
        self.assertAlmostEqual(likely(throw(200, shielded=True)), likely(throw(200)), delta=1e-6)
        self.assertTrue(any("the boss hits" in x for x in throw(30, shielded=True)["assumed"]))

    def test_defy_uses_the_skill_without_the_mana(self):
        throw = lambda **more: sim(part(name="Slam Grenade", stored=3, mana=50), m={**BASE, "mana": 100, "mana_regen": 1}, main="Slam Grenade", **more)["cases"]["likely"]["dps"]  # noqa: E731
        self.assertLess(throw(), throw(without_mana={"Slam Grenade"}))

    def test_with_nothing_else_to_press_it_waits_and_mana_comes_back(self):
        cycle = [step("tornado", keep=2, lasts=10.0, cost=50.0)]
        self.assertEqual([t for t, _, _ in fp.press_times(cycle, 15)], [0.0, 1.0, 10.0, 11.0])
        pool = fp.Pool(100, 10, longest=60)
        r = fp.play_cycle(pool, cycle, 20)
        self.assertTrue(r["killed"])
        self.assertIsNone(r["first_dry_s"])
        self.assertAlmostEqual(pool.t, 21, delta=0.1)   # full damage from the second one on

    def test_a_kept_skill_on_cooldown_leaves_room_for_the_others(self):
        presses = fp.press_times([step("wall", keep=1, lasts=2.0, cooldown=6.0), step("x")], 12)
        self.assertEqual([t for t, _, s in presses if s == "wall"], [0.0, 6.0])

    def test_unrolled_gives_every_press_and_the_whole_time(self):
        got = fp.unrolled([step("a", keep=1, lasts=4.0)], 20)
        self.assertEqual((len(got), sum(s["seconds"] for s in got)), (5, 20.0))
        plain = [step("a")]
        self.assertIs(fp.unrolled(plain, 20), plain)

    def test_the_damage_counts_only_while_it_lies_there(self):
        more = {"name": "Tornado", "duration": 5.0, "speed": 1.0, "cast": 1.0, "hits_ps": 4.0}
        r = sim(part(**more), main="Tornado", plan={"cycle": "keep Tornado*2"}, seconds=60, n=30)
        self.assertAlmostEqual(r["cases"]["likely"]["dps"], 400, delta=25)
        poor = sim(part(**{**more, "mana": 100}), m={**BASE, "mana_regen": 10}, main="Tornado", plan={"cycle": "keep Tornado*2"}, seconds=60, n=30)
        self.assertLess(poor["cases"]["likely"]["dps"], 200)
        self.assertTrue(any("keeps 2 Tornado up" in t for t in poor["assumed"]))


class Play(unittest.TestCase):
    def test_hits_and_crits_are_what_pob_would_say(self):
        r = fp.fights([Blow("a", "x", 100, 300, 0.25, 0.5, 1.5, each=2, speed=1)], [], every(50), n=200, seconds=50)
        self.assertAlmostEqual(r["dps"], 2 * 150, delta=3)
        self.assertAlmostEqual(r["hits_ps"]["a"], 2, delta=0.01)

    def test_the_same_seed_gives_the_same_fight(self):
        a, b, c = (fp.fight([Blow("a", "x", 100, 300, 0.25, each=1, speed=1)], [], every(50), seconds=50, seed=s)["damage"] for s in (1, 1, 2))
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_a_boss_dies_when_its_life_is_dealt(self):
        r = fp.fight([Blow("a", "x", 100, each=1, speed=1)], [], every(50), life=350, seconds=50)
        self.assertEqual((r["killed"], r["time_s"]), (True, 4))
        slow = fp.fight([Blow("a", "x", 0, each=1, speed=1, ailments={"bleed": Ailment(100, 100, 1, 1, 8)})], [], every(50), life=250, seconds=50)
        self.assertAlmostEqual(slow["time_s"], 3.5)   # from the first hit at 1 s

    def test_only_the_strongest_bleed_counts_and_all_necrotic_poisons_do(self):
        one = lambda kind, most: fp.fight([Blow("a", "x", 0, each=1, speed=1, ailments={kind: Ailment(10, 10, 1, 1, 5, most)})], [], every(21), seconds=20)["damage"]
        self.assertAlmostEqual(one("bleed", 1), 190)
        self.assertAlmostEqual(one("poison", 3), 10 + 20 + 30 * 17)
        self.assertAlmostEqual(one("poison", 0), 10 + 20 + 30 + 40 + 50 * 15)

    def test_a_weaker_bleed_takes_over_when_the_strong_one_ends(self):
        s = fp.Stack(1)
        s.add([10, 5, False, 0])
        s.add([4, 8, False, 3])
        self.assertEqual((s.rate, s.left(3)), (10, 20))
        s.expire(5)
        self.assertEqual(s.rate, 4)

    def test_aggravated_from_the_next_hit_on(self):
        hit = Blow("a", "x", 0, each=1, speed=0.25, ailments={"bleed": Ailment(10, 10, 1, 1, 3.5)})
        hit2 = Blow("b", "y", 0, each=1, speed=1)
        presses = [(0, 1, "x"), (1, 1, "y")]
        plain = fp.fight([hit, hit2], [], presses, seconds=10)["damage"]
        self.assertAlmostEqual(plain, 35)
        doubled = fp.fight([hit, hit2], [], presses, [Change("aggravate", "hit")], seconds=10)["damage"]
        self.assertAlmostEqual(doubled, 10 + 50)
        young = fp.fight([hit, hit2], [], presses, [Change("aggravate", "hit", age=4)], seconds=10)["damage"]
        self.assertAlmostEqual(young, 35)
        self.assertAlmostEqual(fp.fight([hit, hit2], [], presses, [Change("aggravate", "bleed")], seconds=10)["damage"], 70)

    def test_a_poison_comes_back(self):
        a = Blow("a", "x", 0, each=1, speed=1, ailments={"poison": Ailment(10, 10, 1, 1, 2)})
        r = fp.fight([a], [], [(0, 1, "x"), (1, 1, "x")], [Change("one at a time", "poison"), Change("return", "poison ends", 1, seconds=16, size=0.5)], seconds=30)
        self.assertAlmostEqual(r["dealt"]["poison"], 20)     # the second hit finds one there
        self.assertAlmostEqual(r["dealt"]["necrotic"], 80)

    def test_a_trigger_waits_for_its_cooldown_and_keeps_uses(self):
        a, t = Blow("a", "x", 0, each=10, speed=1), Blow("t", None, 100)
        r = fp.fight([a, t], [Trigger("t", "hit", frozenset({"a"}), 1, 1, 1, blow=1)], every(20), seconds=20)
        self.assertAlmostEqual(r["uses"]["t"], 20, delta=1)
        kept = fp.fight([a, t], [Trigger("t", "hit", frozenset({"a"}), 1, 1, 5, blow=1)], [(0, 1, "x")], seconds=20)
        self.assertEqual(kept["uses"]["t"], 5)
        none = fp.fight([a, t], [Trigger("t", "crit", frozenset({"a"}), 1, 1, 5, blow=1)], every(20), seconds=20)
        self.assertEqual(none["uses"]["t"], 0)

    def test_two_that_set_each_other_off_go_on_by_themselves(self):
        a, b, c = Blow("a", "x", 1, each=1, speed=1), Blow("b", None, 1, delay=0.1), Blow("c", None, 1, delay=0.1)
        t = [Trigger("b", "hit", frozenset({"a", "c"}), 1, 0.5, 1, blow=1), Trigger("c", "hit", frozenset({"b"}), 1, 0.5, 1, blow=2)]
        r = fp.fight([a, b, c], t, [(0, 1, "x")], seconds=20)
        self.assertLess(r["hits"]["b"], 3)      # the cooldown breaks a chain that is faster than it

    def test_energy_pays_for_each_trigger_and_what_is_left_stays(self):
        spell, bolt = Blow("Wall", None, 100.0), Blow("Bolt", "Bolt", 0.0, each=1, speed=1)
        x = Trigger("Wall", "energy", frozenset(), 1.0, 0.2, blow=0, gains={"Bolt": (30.0, 1.0)}, cost=100.0, most_energy=500.0)
        self.assertEqual(fp.fight([spell, bolt], [x], every(20, skill="Bolt"), seconds=20)["uses"]["Wall"], 6)      # 20 casts give 600
        self.assertEqual(fp.fight([spell, bolt], [x], every(20, skill="Other"), seconds=20)["uses"]["Wall"], 0)
        x = Trigger("Wall", "energy", frozenset(), 1.0, 4.0, blow=0, gains={"Bolt": (100.0, 1.0)}, cost=100.0, most_energy=200.0)
        self.assertEqual(fp.fight([spell, bolt], [x], every(20, skill="Bolt"), seconds=20)["uses"]["Wall"], 5)      # at 1, 5, 9, 13, 17 s
        self.assertEqual(fp.fight([spell, bolt], [x], every(2, skill="Bolt") + [(18.0, 1.0, "Other")], seconds=20)["uses"]["Wall"], 2)   # the second waits for the cooldown

    def test_crystals_read_the_bleed_that_is_left(self):
        bleed, hit = Blow("a", "x", 0, each=1, speed=1, ailments={"bleed": Ailment(100, 100, 1, 1, 10)}), Blow("h", "y", 0, each=1, speed=1)
        crystals = Trigger("c", "hit bleeding", frozenset({"h"}), 1, 0.5, 1, 1.5, share=0.08, balls=4, balls_aggravated=2)
        r = fp.fight([bleed, hit], [crystals], [(0, 1, "x"), (1, 1, "y")], seconds=20)
        self.assertAlmostEqual(r["dealt"]["c"], 4 * 0.08 * 100 * 7.5)     # hit at 2 s, burst at 3.5 s, the bleed ends at 11 s
        more = fp.fight([bleed, hit], [crystals], [(0, 1, "x"), (1, 1, "y")], [Change("aggravate", "bleed")], seconds=20)
        self.assertAlmostEqual(more["dealt"]["c"], 6 * 0.08 * 200 * 7.5)
        full = fp.fight([bleed, hit], [Trigger("c", "hit bleeding", frozenset({"h"}), 1, 0.5, 1, 1.5, share=0.08, balls=4, most=3)], [(0, 1, "x"), (1, 1, "y")], seconds=20)
        self.assertEqual(full["hits"]["c"], 3)

    def test_what_lies_there_waits_and_has_a_limit(self):
        a = Blow("a", "x", 100, each=2, delay=4, most=2)
        r = fp.fight([a], [], every(6), seconds=30)
        self.assertEqual(r["hits"]["a"], 4 + 4)     # uses 1, 2, then 5 and 6 once those erupted

    def test_several_hits_of_one_use_a_second_apart(self):
        r = fp.fight([Blow("a", "x", 100, each=1, speed=1, lands=2, again=1)], [], [(0, 1, "x")], seconds=1.5)
        self.assertEqual(r["hits"]["a"], 1)

    def test_a_build_up_starts_low(self):
        r = fp.fight([Blow("a", "x", 100, each=1, speed=1)], [], every(11), ramp=(0.5, 10), seconds=10)
        self.assertAlmostEqual(r["damage"], sum(50 + 5 * t for t in range(1, 11)))

    def test_the_next_use_echoes_and_only_that_one(self):
        a, copies = Blow("a", "x", 100, each=1, speed=1), fp.Echo("copies", frozenset({"x"}), 3, 0.5, after="wake", lasts=5)
        presses = [(0, 1, "x"), (1, 1, "wake"), (2, 1, "x"), (3, 1, "x"), (4, 1, "wake"), (10, 1, "x")]     # the last one comes too late
        r = fp.fight([a], [], presses, seconds=20, echoes=[copies])
        self.assertEqual((r["hits"]["a"], r["hits"]["copies"], r["dealt"]["copies"]), (4, 3, 150))

    def test_every_use_echoes_while_what_it_needs_is_up(self):
        a = Blow("a", "x", 100, each=1, speed=1)
        r = fp.fight([a], [], [(0, 1, "forge"), *((t, 1, "x") for t in range(1, 9))], seconds=20, echoes=[fp.Echo("m", frozenset({"x"}), 1, 0.5, needs="forge", needs_s=5)])
        self.assertEqual(r["hits"]["m"], 5)
        slow = fp.fight([a], [], [(0, 1, "forge"), *((t, 1, "x") for t in range(1, 9))], seconds=20, echoes=[fp.Echo("m", frozenset({"x"}), 1, 0.5, needs="forge", needs_s=5, wait=2)])
        self.assertEqual(slow["hits"]["m"], 3)

    def test_lucky_hits_keep_pobs_average(self):
        import fights
        self.assertAlmostEqual(fights.lucky_share(0.5, 1.5), 0)
        self.assertAlmostEqual(fights.lucky_share(0.4, 1.3), 1)      # a third of the way down from the biggest is the average
        a = Blow("a", "x", 100, lo=0.4, hi=1.3, lucky=1, each=1, speed=1)
        self.assertAlmostEqual(fp.fights([a], [], every(60), seconds=60, n=100)["dps"] * 60 / 59, 100, delta=2)

    def test_life_is_a_cost_too(self):
        step = {"skill": "x", "seconds": 1.0, "cost": 0.0, "life": 40.0, "gain": 0.0, "leech": 0.0, "deals": True}
        r = fp.play_cycle(fp.Pool(10, 0), [step], 5, fp.Pool(100, 10))
        self.assertGreater(r["life_waited_s"], 0)
        self.assertGreater(r["lowest_life"], 0)
        self.assertEqual(fp.play_cycle(fp.Pool(10, 0), [step], 5, fp.Pool(100, 40))["life_waited_s"], 0)

    def test_a_cooldown_runs_on_beside_other_skills(self):
        step = lambda name, **k: {"skill": name, "seconds": 1.0, "cost": 0.0, "gain": 0.0, "leech": 0.0, "deals": True, **k}
        times = [t for t, _, s in fp.press_times([step("a", cooldown=3, stored=1), step("b")], 9) if s == "a"]
        self.assertEqual(times, [0, 3, 6])


class Impaled(unittest.TestCase):
    """Impales one skill leaves and another takes out, in numbers worked out by hand."""
    foe = fp.Impales(most=3)

    def go(self, *blows, foe=None, seconds=4, n=4):
        return fp.fight(list(blows), [], every(n), seconds=seconds, impales=foe or self.foe)

    def test_a_hit_stores_its_share_and_the_next_attack_takes_it_out(self):
        r = self.go(Blow("spike", "x", 100, each=1, speed=1, leaves=1, stores=0.5), Blow("swarm", "", 0, rate=1, takes=1))
        self.assertAlmostEqual(r["dealt"]["Impales taken out"] % 50, 0)
        self.assertGreater(r["dealt"]["Impales taken out"], 100)
        self.assertEqual(self.go(Blow("spike", "x", 100, each=1, speed=1, leaves=1, stores=0.5))["dealt"]["Impales taken out"], 0)

    def test_the_boss_holds_so_many_and_no_more(self):
        spikes = Blow("spike", "x", 100, each=1, lands=10, speed=1, leaves=1, stores=0.5, let_go=0.4)
        r = fp.fight([spikes, Blow("swarm", "", 0, rate=20, takes=1)], [], [(0.0, 1.0, "x")], seconds=5, impales=self.foe)
        self.assertAlmostEqual(r["dealt"]["Impales taken out"], 150)

    def test_poison_makes_what_comes_out_bigger(self):
        spikes = Blow("spike", "x", 100, each=1, speed=1, leaves=1, stores=0.5)
        plain, more = (self.go(spikes, Blow("swarm", "", 0, rate=5, takes=1, erupts=e))["dealt"]["Impales taken out"] for e in (0, 0.2))
        self.assertAlmostEqual(more, plain * 1.2)

    def test_broken_armour_raises_the_physical_part_and_comes_back(self):
        foe = fp.Impales(most=3, armour=1, broken_s=1.5, broken_more=0.25)
        r = self.go(Blow("a", "x", 100, each=1, speed=1, phys=0.8, breaks=1), foe=foe)
        self.assertAlmostEqual(r["damage"], 100 + 120 + 100 + 120)   # broken by the 1st and the 3rd hit, 1.5 s each

    def test_a_build_counts_the_minions_only_in_the_likely_case(self):
        blank = {"impales": 0, "extracts": 0, "impale_magnitude": 0, "phys": 0.0, "breaks": 0, "bodies": 0, "foe_armour": 0, "foe_broken": False, "foe_takes": 1.0}
        minion = part(name="Swarm", id="SwarmPlayer", part="Bite", plain=1.0, crit_hit=1.0, minion=True, picked=True, counted=False, main=False, group=2, hits_ps=5.0, **{**blank, "extracts": 1})
        r = sim(part(**{**blank, "impales": 1, "impale_magnitude": 2.0, "phys": 0.5}), minion)
        self.assertGreater(r["cases"]["likely"]["dps_by"]["Impales taken out"], 0)
        self.assertEqual(r["cases"]["low"]["dps_by"]["Impales taken out"], 0)
        self.assertTrue(any("nobody filmed it" in t for t in r["assumed"]))

    def test_a_channel_that_is_let_go_takes_that_long_too(self):
        with mock.patch.object(rows, "release", lambda i: {"seconds": 0.5, "basis": "estimate", "why": "why", "source": "page"} if i == "SlamPlayer" else None):
            spikes = part(held=True, speed=10.0, mult=20, hits_ps=40.0)   # 20 spikes for each half second held
            alone = sim(spikes)
            typed = fights.simulate([spikes], told(plan={"cycle": "Slam"}), BASE, seconds=20, n=5)
        for r in (alone, typed):   # a cycle once took PoB's tick for the whole use
            self.assertAlmostEqual(r["cases"]["likely"]["hits_ps"]["Slam"], 20, delta=0.5)


class Rules(unittest.TestCase):
    def test_every_rule_names_a_gem_that_exists_and_says_why(self):
        con = db.game()
        if con.execute("select count(*) from gem").fetchone()[0]:
            for table in ("fight_hit", "fight_trigger"):
                self.assertEqual(con.execute(f"select name from {table} where gem is not null and gem not in (select id from gem)").fetchall(), [])
        for table in ("fight_hit", "fight_trigger"):
            for r in rows._table(table):
                self.assertTrue(r["why"] and r["source"], r["name"])
                lows = [r[k] for k in ("low", "likely", "high") if r[k] is not None]
                self.assertEqual(lows, sorted(lows), r["name"])

    def test_lines_are_read_with_their_numbers(self):
        got = rows.changes(["50% chance to Aggravate Bleeding on targets you Critically Hit with Attacks", "Bleeding you inflict is Aggravated on Tuesdays"])
        self.assertEqual([(r["does"], r["event"], r["chance"]) for r in got], [("aggravate", "crit", 50.0)])


class Compose(unittest.TestCase):
    def test_without_rules_or_ailments_it_is_pobs_number(self):
        r = sim(part(crit=50.0, hits_ps=3.0, mult=1.5), seconds=100, n=100)
        self.assertAlmostEqual(r["cases"]["likely"]["dps"], 3 * 150, delta=6)
        self.assertEqual(r["cases"]["low"], r["cases"]["high"])

    def test_a_skill_that_lets_go_once_hits_once_a_use(self):
        r = sim(part(held=True, speed=1.0, hits_ps=0.75), seconds=40, n=1)
        self.assertAlmostEqual(r["cases"]["likely"]["hits_ps"]["Slam"], 0.75, delta=0.03)
        r = sim(part(held=True, speed=1.0, hits_ps=0.75), seconds=40, n=1, plan={"cycle": "Slam@1"})
        self.assertAlmostEqual(r["cases"]["likely"]["hits_ps"]["Slam"], 1, delta=0.03)

    def test_a_use_of_many_strikes_pays_once(self):
        rows = [part(mana=90, mana_ps=20.0, life=45, life_ps=10.0, speed=2.0, strikes=9)]
        step = fights.cycle_of(rows, {"main": "Slam", "plan": {}})[0]
        self.assertEqual((step["seconds"], step["cost"], step["life"]), (0.5, 10.0, 5.0))

    def test_a_spell_set_off_by_energy_is_as_often_as_what_you_cast_pays_for(self):
        wall = part(name="Wall", strike=False, id="WallPlayer", group=1, triggered=True, speed=5.0, hits_ps=5.0, cooldown=0.2, stored=1, mana=10)
        bolt = part(name="Bolt", strike=False, id="BoltPlayer", group=2, plain=1.0, crit_hit=1.0, counted=False, main=False, speed=2.0, hits_ps=2.0, mana=1)
        energy = {"invocations": [{"id": "S", "name": "Slinger", "group": 1, "per_second": 40.0, "most": 500, "cost": 100.0, "half": 1.0, "spells": [{"id": "WallPlayer", "name": "Wall", "cost": 100}]}],
                  "casts": [{"id": "BoltPlayer", "name": "Bolt", "base_cast": 0.5, "share": 1}]}
        rows, rich = [wall, bolt], {**BASE, "mana_unreserved": 1e6}
        know = fights.feeding(rows, told(main="Wall", energy=energy))
        self.assertEqual(know["plan"]["cycle"], "Bolt")
        r = fights.simulate(rows, know, rich, seconds=50, n=2)
        self.assertAlmostEqual(r["cases"]["likely"]["uses_ps"]["Wall"], 0.4, delta=0.021)            # 20 Energy a cast, two casts a second, 100 a trigger
        self.assertEqual([s["cost"] for s in fights.with_triggered_mana(fights.cycle_of(rows, know), rows, know)], [3.0])   # its own mana and a fifth of the wall's
        self.assertTrue(any("Slinger needs Energy" in x for x in fights.leaves_out(rows, know)))
        self.assertTrue(any("sets it off for 100 Energy" in x for x in r["assumed"]))

    def test_an_unknown_hit_rate_is_a_range(self):
        r = sim(part(shotgun=True, projectiles=6), seconds=20)
        self.assertEqual([round(r["cases"][c]["hits_ps"]["Slam"] / 2) for c in fights.CASES], [1, 3, 6])
        self.assertTrue(any("1 to 6" in a for a in r["assumed"]))

    def test_doubled_bleeding_is_earned_where_a_line_says_how(self):
        bleed = {"bleed": {"plain": 200.0, "crit": 200.0, "lo": 1, "hi": 1, "on_hit": 100, "on_crit": 100, "seconds": 8, "most": 1, "doubled": True}}
        always = sim(part(plain=0.001, ailments=bleed))["cases"]["likely"]["dps"]
        earned = sim(part(plain=0.001, ailments=bleed), changes=[{"does": "aggravate", "event": "crit", "text": "a"}])["cases"]["likely"]["dps"]
        self.assertAlmostEqual(always, 2 * earned, delta=1)      # it never crits, so nothing aggravates

    def test_a_support_that_sets_off_crystals(self):
        big = part(ailments={"bleed": {"plain": 100.0, "crit": 100.0, "lo": 1, "hi": 1, "on_hit": 100, "on_crit": 100, "seconds": 8, "most": 1}})
        r = sim(big, part(name="Spin", id="SpinPlayer", part="Spin", group=2, main=False, supports=["SupportHaemocrystalsPlayer"], plain=1.0), plan={"cycle": "Slam, Spin@4"})
        low, high = (r["cases"][c]["dps_by"]["Haemocrystals"] for c in ("low", "high"))
        self.assertTrue(0 < low < high)

    def test_a_cost_nobody_can_pay_slows_it_down(self):
        self.assertLess(sim(part(mana=50, cast=0.5), m={**BASE, "mana_regen": 10})["cases"]["likely"]["dps"], 100)
        self.assertLess(sim(part(life=500))["cases"]["likely"]["dps"], 100)

    def test_a_part_pob_has_not_picked_counts_only_when_asked(self):
        both = [part(), part(part="Blast", set=2, picked=False, counted=False, main=False, plain=1000.0)]
        r = sim(*both)
        self.assertEqual(r["left_out"], ["Slam: Blast"])
        self.assertAlmostEqual(sim(*both, plan={"counts": "Slam: Blast"})["cases"]["likely"]["dps"] / r["cases"]["likely"]["dps"], 11, delta=0.1)


class Plans(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(records.forget)
        self.folder = Path(folder.name)
        for p in (mock.patch.dict(os.environ, {"POE2_DATA_DIR": folder.name}), mock.patch.object(records, "FILE", self.folder / "records.sqlite")):
            p.start()
            self.addCleanup(p.stop)
        records.forget()
        self.build = self.folder / "builds" / "a.xml"
        self.build.parent.mkdir()
        self.build.write_text("<x/>", encoding="utf-8")

    def test_another_build_at_the_same_place_has_no_plan_of_this_one(self):
        """Two agents both named their draft /tmp/a.xml, and one got the other's plan."""
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "a.xml"
            file.write_text('<PathOfBuilding><Build level="90" ascendClassName="Titan"/></PathOfBuilding>', encoding="utf-8")
            rows.save_plan(file, "*", {"cycle": "A"}, "first")
            self.assertEqual(rows.plan_of(file, "End")["cycle"], "A")
            file.write_text('<PathOfBuilding><Build level="90" ascendClassName="Invoker"/></PathOfBuilding>', encoding="utf-8")
            self.assertEqual(rows.plan_of(file, "End"), {})

    def test_the_newest_plan_counts_and_an_empty_one_takes_it_back(self):
        self.assertEqual(rows.plan_of(self.build, "End"), {})
        rows.save_plan(self.build, "*", {"cycle": "A"}, "first")
        rows.save_plan(self.build, "*", {"cycle": "B*2", "extra_mana": 5}, "second")
        self.assertEqual(rows.plan_of(self.build, "End"), {"cycle": "B*2", "extra_mana": 5, "why": "second"})
        rows.save_plan(self.build, "End", {"cycle": "C"}, "for this one")
        self.assertEqual((rows.plan_of(self.build, "End")["cycle"], rows.plan_of(self.build, None)["cycle"]), ("C", "B*2"))
        rows.copy_plans(self.build, self.folder / "copy.xml")
        self.assertEqual(rows.plan_of(self.folder / "copy.xml", "End")["cycle"], "C")
        rows.save_plan(self.build, "End", {}, "wrong")
        self.assertEqual(rows.plan_of(self.build, "End")["cycle"], "B*2")
        with self.assertRaises(ValueError):
            rows.save_plan(self.build, "*", {"cicle": "A"}, "typo")

    def test_a_plan_from_before_the_rows_is_taken_in(self):
        old = Path(f"{self.build}.fight.json")
        old.write_text(json.dumps({"*": {"cycle": "Old", "extra_mana": 0, "why": "w"}}), encoding="utf-8")
        self.assertEqual(rows.plan_of(self.build, "End")["cycle"], "Old")
        old.unlink()
        self.assertEqual(rows.plan_of(self.build, "End")["cycle"], "Old")


class Searching(unittest.TestCase):
    def test_a_cooldown_starts_when_the_skill_takes_effect(self):
        comet = {"skill": "Comet", "seconds": 2.0, "cooldown": 4.0, "stored": 1, "cost": 0.0, "life": 0.0, "gain": 0.0, "leech": 0.0, "deals": True}
        starts = lambda **k: [t for t, _, _ in fp.press_times([{**comet, **k}], 13)]  # noqa: E731
        self.assertEqual(starts(lands=2.0), [0.0, 6.0, 12.0])   # a spell: the whole cast, then the cooldown
        self.assertEqual(starts(lands=1.0), [0.0, 5.0, 10.0])
        self.assertEqual(rows.lands({"lands": "end"}), 1.0)

    def test_a_try_that_takes_a_pressed_skill_away_is_worth_nothing(self):
        score = fights.Score({"told": {}, "fighters": []})
        m = {"dps": 5.0, "parts": [part()], "mana_unreserved": 1, "mana_regen": 1, "mana_leech": 0, "life": 1}
        with mock.patch.object(fights, "simulate", side_effect=mana_fight.NoSuchSkill("the loadout has no skill 'Sigil of Power'")):
            got = score.put_on(m)
        self.assertEqual((got["dps"], got["peak_dps"], got["sim_high"]), (0.0, 5.0, 0.0))


class ScoreOfAChangedBuild(unittest.TestCase):
    """try_out.py --average sim said +0% for a rune whose Remnants' mana paid for half the damage: the fight was the unchanged build's."""

    def test_the_fight_is_worked_out_again_and_played_as_before(self):
        asked = []

        class Bench:
            rule = None

            def watch(self):
                asked.append(self.rule.fighters)

        def work_out(pob, build, loadout, plan):
            self.assertIsNone(pob.rule, "worked out by PoB's own numbers")
            if loadout == "broken":
                raise ValueError("it no longer has that skill")
            return {"told": {"plan": plan, "runs_itself": 7.0}, "fighters": [[1, 1, "Spark"]]}

        bench, score = Bench(), fights.Score({"told": {"plan": {"cycle": "Spark"}, "runs_itself": 300.0}, "fighters": []})
        score.known = {"old": {}}
        bench.rule, score.work_out = score, work_out
        for loadout in ("Endgame", "broken"):
            score.renew(bench, None, loadout)
            self.assertEqual((score.constants["told"], score.known, bench.rule), ({"plan": {"cycle": "Spark"}, "runs_itself": 7.0}, {}, score))
        self.assertEqual(asked, [[[1, 1, "Spark"]]] * 2)


class EveryHit(unittest.TestCase):
    def test_what_a_hit_gives_counts_for_the_small_grenades_too(self):
        rows = [part(part="Primary", hits_ps=6.0), part(part="Mini", hits_ps=6.0, count=18, main=False), part(name="Other", main=False)]
        m = {**BASE, "mana_leech": 6.0, "mana_on_hit": 6.0, "life_leech": 50.0, "life_on_hit": 18.0}   # 1 mana and 3 life a hit, and 32 life leeched
        got = fights.all_hits(rows, m)
        self.assertEqual((got["mana_leech"], got["life_leech"]), (6.0 * 19, 50.0 + 18.0 * 18))
        self.assertEqual(fights.all_hits(rows, BASE), BASE)


if __name__ == "__main__":
    unittest.main()
