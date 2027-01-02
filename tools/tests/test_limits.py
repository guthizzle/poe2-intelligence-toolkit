"""Tests for tools/limits.py: what breaks a limit is found, held against the right skills, and named with its price."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import engine  # noqa: E402
import event_pairs  # noqa: E402
import ledger  # noqa: E402
import limits  # noqa: E402


class Words(unittest.TestCase):
    def test_a_line_is_put_under_the_limit_it_breaks(self):
        for line, limit in (("Warcries do not expend their Cooldown when used", "cooldown"), ("Recover 3% of Maximum Mana when you collect a Remnant", "recovery"), ("All Damage is taken from Mana before Life", "the size of a hit"),
                            ("Life Leech can Overflow maximum Life", "a maximum"), ("Convert 100% of maximum Energy Shield to maximum Mana", "one stat, one job"), ("You count as on Low Life", "a condition"),
                            ("Enemies in your Presence have no Elemental Resistances", "the enemy's defence"), ("Skills Cost Divinity instead of Mana or Life", "cost")):
            self.assertIn(limit, limits.breaks(line), line)
        self.assertIn("cost", limits.breaks("Skills Gain 1% of Damage as Chaos Damage per 3 Life Cost"))
        self.assertNotIn("cost", limits.breaks("Supported Skills cannot consume Cold Infusions"))
        for line in ("20% increased maximum Life", "Cannot be used more than once per second", "You have no Lightning Resistance", "15% increased Attack Speed"):
            self.assertEqual(limits.breaks(line), [], line)

    def test_outright_is_more_than_a_little(self):
        self.assertTrue(limits.outright("Warcries do not expend their Cooldown when used"))
        self.assertTrue(limits.outright("Recover 50% of maximum Life when you Heavy Stun a Rare or Unique Enemy"))
        self.assertFalse(limits.outright("Grenade Skills have +1 Cooldown Use"))
        self.assertFalse(limits.outright("Skills have (10-15)% chance to not remove Charges but still count as consuming them"))


class Found(unittest.TestCase):
    names = staticmethod(lambda skill, limit: {event_pairs.bare(p["name"]) for p in limits.for_skill(skill)[limit] if p["outright"]})

    def test_what_breaks_a_cooldown_is_held_against_the_right_skills(self):
        self.assertIn("Warcaller's Bellow", self.names("seismic cry", "cooldown"))
        self.assertNotIn("Scrap Collector", self.names("seismic cry", "cooldown"))
        self.assertIn("Scrap Collector", self.names("explosive grenade", "cooldown"))
        self.assertNotIn("Warcaller's Bellow", self.names("explosive grenade", "cooldown"))
        self.assertNotIn("Bloodstalker", self.names("explosive grenade", "cooldown"))      # "this Skill's Cooldown" is its own

    def test_a_refill_that_one_class_alone_can_gather(self):
        best = max(r for r in limits.gives_back("cluster grenade") if r[2] == "maximum mana")
        self.assertEqual(best[3], "Shaman")
        self.assertGreater(best[0], engine.BIG)
        self.assertEqual([r for r in limits.gives_back("spark") if r[3] == "Shaman" and r[0] > engine.BIG], [])

    def test_a_refill_comes_with_its_price_and_counts_rage(self):
        share, _, _, _, how = max(r for r in limits.gives_back("seismic cry") if r[2] == "maximum life")
        self.assertGreater(share, .5)
        self.assertIn("BUT Lose all Rage", how)

    def test_a_refill_by_rage_burned_and_by_the_length_of_a_cooldown(self):
        how = {name: [r[4] for r in limits.gives_back(name) if r[2] == "maximum life"] for name in ("maul", "cluster grenade", "spark")}
        self.assertTrue(any("Invigorating Hate" in x for x in how["maul"]))
        self.assertTrue(any("Second Wind III" in x and "10 s of cooldown" in x for x in how["cluster grenade"]))
        self.assertFalse(any("Invigorating Hate" in x or "Second Wind" in x for x in how["spark"]))

    def test_a_skill_that_spends_every_charge_is_paid_for_each(self):
        share = {name: max([r[0] for r in limits.gives_back(name) if r[2] == "maximum mana"], default=0) for name in ("falling thunder", "rend")}
        self.assertGreater(share["falling thunder"], 2.5 * share["rend"])

    def test_what_left_the_game_breaks_nothing(self):
        self.assertEqual([p["name"] for p in limits.pieces() if "Kingsguard" in p["name"] and p["source"] == "runes"], [])

    def test_every_limit_has_something_that_breaks_it(self):
        text = limits.the_map()
        for name in limits.LIMITS:
            self.assertIn(f"## {name}:", text)
        self.assertEqual({p["limit"] for p in limits.pieces() if p["outright"]}, set(limits.LIMITS))
        self.assertIn("Mind Over Matter", text)


class Pitch(unittest.TestCase):
    def test_a_broken_limit_alone_is_no_build(self):
        self.assertIn("its main skill", ledger.not_a_build_yet("Turn human: burn all Rage and heal 1% of life for each"))
        self.assertEqual(ledger.not_a_build_yet("Falling Thunder Invoker: each Power Charge is 50% more damage and pays mana back, which is the life bar; its wave clears packs while you dash on"), [])
        self.assertEqual(ledger.not_a_build_yet("Falling Thunder Invoker: each Power Charge is 50% more damage and pays mana back, which is the life bar"), ["how it clears", "how it moves fast"])
        self.assertNotIn("its main skill", ledger.not_a_build_yet("Shaman with Maul"))        # a skill that an item gives

    def test_an_idea_answers_ten_questions_with_sources_that_exist(self):
        pages = {"gem/spark": "Spark", "mechanics/leech": "Leech"}
        said = {q: f"{q[0].upper()}{q[1:]}? So it does [gem/spark]." for q in ("what makes it OP", "what skill", "what resource", "how does it do damage", "how does it clear", "how does it move fast", "how does it survive", "what does it need")}
        said |= {"int": "3. What interaction, if any? None.", "press": "What do you press? 0 s Spark."}

        def left(**more):
            return ledger.unanswered("\n".join({**said, **more}.values()), pages)
        self.assertEqual(left(), [])
        self.assertEqual(len(ledger.unanswered("A fine build", pages)), 10)
        self.assertIn("still unknown", left(**{"how does it clear": "How does it clear? It chains, unproven [gem/spark]."})[0])
        self.assertIn("no source named", left(**{"what resource": "What resource? Mana."})[0])
        self.assertIn("gem/sparkle", left(**{"what skill": "**What skill?** [gem/sparkle]"})[0])
        self.assertEqual(left(int="What interaction, if any? It leeches [mechanics/leech#rate]."), [])
        with mock.patch.object(ledger, "rows", return_value=[{"id": "C-0001", "confidence": "pob-result", "claim": "much"}, {"id": "C-0002", "confidence": "measured", "claim": "much"}]):
            self.assertIn("only calculated", left(**{"what skill": "What skill? [C-0001]"})[0])
            self.assertEqual(left(**{"what skill": "What skill? [C-0002]"}), [])


if __name__ == "__main__":
    unittest.main()
