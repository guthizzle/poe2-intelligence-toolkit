#!/usr/bin/env python3
"""Tests for the gear search (gear_search.py) and the side-by-side tries (try_out.py) on a made-up build. Needs PoB: tools/pob_headless.py setup."""
import contextlib
import copy
import io
import re
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import craft_rules  # noqa: E402
import affix_check  # noqa: E402
import aims  # noqa: E402
import gear_search as gs  # noqa: E402
import make_build  # noqa: E402
import try_out  # noqa: E402

NAME = "Endgame (lvl 92)"
FINE = {"dps": 100.0, "ehp": 100.0, "move": 1.0, "fire_res": 75, "cold_res": 75, "lightning_res": 75, "chaos_res": 50, "rarity": 100, "spirit_unreserved": 0, "spirit": 0,
        "str": 10, "dex": 10, "int": 10, "req_str": 10, "req_dex": 10, "req_int": 10, "mana": 10, "mana_regen": 5, "mana_leech": 0, "mana_cost_ps": 5,
        "life_regen": 10, "life_leech": 0, "life_cost_ps": 0}
NEED = {"rarity": 100, "chaos": 50, "recovery": 8}


def plan():
    p = copy.deepcopy(make_build.EXAMPLE)
    p["loadouts"][0] |= {"name": NAME}
    p["loadouts"][0]["items"] |= {"Ring 1": {"base": "Sapphire Ring", "mods": ["+10 to maximum Mana"]}, "Boots": {"base": "Rawhide Boots", "mods": [], "runes": ["Lesser Body Rune"]}}
    return p


class Corrupting(unittest.TestCase):
    def test_a_new_corruption_can_be_taken_off_again(self):
        raw = "Rarity: RARE\nX\nGold Amulet\nItem Level: 82\nImplicits: 1\n16% increased Rarity of Items found\n+90 to maximum Life"
        line = gs.other_corruptions(raw, first=True)[0]
        self.assertEqual(gs.without_corruption(gs.with_corruption(raw, line)), raw)
        self.assertEqual(gs.without_corruption(raw), raw)


class Lending(unittest.TestCase):
    """A search from weak gear starts from another saved build's, within its own limits."""
    def able(self, slot, raw, **a):
        s = SimpleNamespace(a=SimpleNamespace(**{"no_corrupted": False, **a}), gear=SimpleNamespace(bases={"Withered Wand": {"item_class": "Wand"}, "Bone Wand": {"item_class": "Wand"},
                            "Gemini Bow": {"item_class": "Bow"}}), worn={"Weapon 1": gs.Worn("Rarity: RARE\nX\nWithered Wand")}, level_of=lambda slot: 70)
        return gs.Search.lendable(s, slot, raw)

    def test_the_searchs_own_limits_hold(self):
        rare = "Rarity: RARE\nX\nRawhide Boots\nItem Level: {}\nImplicits: 0"
        self.assertTrue(self.able("Boots", rare.format(70)))
        self.assertFalse(self.able("Boots", rare.format(82)))
        self.assertTrue(self.able("Boots", rare.format(70) + "\nCorrupted"))
        self.assertFalse(self.able("Boots", rare.format(70) + "\nCorrupted", no_corrupted=True))

    def test_only_the_kind_of_weapon_worn(self):
        self.assertTrue(self.able("Weapon 1", "Rarity: RARE\nX\nBone Wand"))
        self.assertFalse(self.able("Weapon 1", "Rarity: RARE\nX\nGemini Bow"))

    def test_sockets_without_corruption(self):
        self.assertEqual([gs.sockets().get(b) for b in ("Rawhide Boots", "Smuggler Coat", "Gemini Bow", "Withered Wand", "Ruby Ring")], [1, 2, 2, 1, None])


class Judging(unittest.TestCase):
    def test_what_a_build_must_keep(self):
        self.assertEqual(gs.lacks(FINE, NEED), [])
        for change in ({"fire_res": 60}, {"chaos_res": 20}, {"rarity": 80}, {"dex": 5}, {"spirit_unreserved": -5}, {"mana_cost_ps": 9}, {"life_regen": -4}):
            with self.subTest(change):
                self.assertEqual(len(gs.lacks({**FINE, **change}, NEED)), 1)
                self.assertLess(gs.score({**FINE, **change}, NEED), gs.score(FINE, NEED))

    def test_effective_life_under_the_goal_counts_hard_and_plenty_hardly(self):
        need = {**NEED, "life": 100}
        def gain(low, high):
            return gs.score({**FINE, "ehp": high}, need) - gs.score({**FINE, "ehp": low}, need)
        self.assertGreater(gain(50, 100), 3 * gain(100, 130))
        self.assertLess(gain(200, 400), gain(50, 100) / 10)
        self.assertEqual(len(gs.lacks({**FINE, "ehp": 80}, need)), 1)

    def test_mana_has_to_last_the_boss_fight_not_for_ever(self):
        fight = {"flask": {"mana": 300, "charges": 60, "per_use": 10, "seconds": 3}, "work": 1000.0, "sure": 0.8}
        m = {**FINE, "mana_cost_ps": 60, "mana_unreserved": 200}
        self.assertTrue(gs.lacks(m, NEED))
        self.assertEqual(gs.lacks(m, {**NEED, "fight": fight}), [], "ten seconds on a pool of 200 and two sips of the flask")
        self.assertTrue(gs.lacks(m, {**NEED, "fight": {**fight, "flask": None}}))
        self.assertTrue(gs.lacks({**m, "dps": 10.0}, {**NEED, "fight": fight}), "a long fight needs mana that comes back")

    def test_a_wanted_corruption_costs_the_copies_it_takes(self):
        """--budget with --corruptions all gave every rare the best corruption for nothing: 7.5M became 10.1M for the same money."""
        plain = "Rarity: RARE\nX\nSapphire Ring\nImplicits: 0\n+50 to maximum Life"
        line = gs.other_corruptions(plain, True)[0]
        with_it = gs.with_corruption(plain, line)
        s = mock.Mock(had={"Ring 1": plain})
        copies = gs.Search.corruption_copies(s, "Ring 1", with_it)
        self.assertGreater(copies, 20)
        self.assertEqual(copies % gs.VAAL_PARTS, 0)
        self.assertEqual(gs.Search.corruption_copies(s, "Ring 1", plain), 0)
        s.had = {"Ring 1": with_it}
        self.assertEqual(gs.Search.corruption_copies(s, "Ring 1", with_it), 0, "worn already")

    def test_rolls_at_the_middle_or_the_top(self):
        self.assertEqual([gs.rolled("(4-6)% increased Attack Speed", b) for b in (False, True)], [("5% increased Attack Speed",), ("6% increased Attack Speed",)])
        self.assertEqual(gs.rolled("(10-20)% reduced Poison Duration on you\n+(1-3) to X", True), ("20% reduced Poison Duration on you", "+3 to X"))

    def test_room_for_a_modifier(self):
        def mod(side, group):
            return {"generation_type": side, "groups": [group]}
        ring = gs.Worn(base={"item_class": "Ring"}, mods=(mod("prefix", "a"), mod("prefix", "b"), mod("prefix", "c")))
        self.assertFalse(ring.room(mod("prefix", "d")))
        self.assertTrue(ring.room(mod("prefix", "d"), without=0))
        self.assertFalse(ring.room(mod("prefix", "b"), without=0), "one of a group is all an item can have")
        self.assertTrue(ring.room(mod("suffix", "d")))
        jewel = gs.Worn(base={"item_class": "Jewel"}, mods=(mod("prefix", "a"), mod("prefix", "b")))
        self.assertFalse(jewel.room(mod("prefix", "c")))

    def test_runes_fit_their_slot_and_share_their_limit(self):
        self.assertIn("Rabbit Idol", gs.rune_names({"class_name": "Body Armours", "item_class": "Body Armour"}))
        self.assertNotIn("Rabbit Idol", gs.rune_names({"class_name": "Boots", "item_class": "Boots"}))
        self.assertNotIn("Amanamu's Gaze", gs.rune_names({"class_name": "Boots", "item_class": "Boots"}), "PoB doesn't count its drawback")
        self.assertIn("Amanamu's Gaze", gs.rune_names({"class_name": "Helmets", "item_class": "Helmet"}))
        self.assertEqual(gs.limits()["Rabbit Idol"], "Rabbit Idol")
        self.assertEqual(gs.limits()["Kurgal's Gaze"], gs.limits()["Tecrod's Gaze"])
        self.assertNotIn("Perfect Body Rune", gs.limits())
        self.assertFalse([n for n in gs.rune_names({"class_name": "Bows", "item_class": "Bow"}) + gs.rune_names({"class_name": "Boots", "item_class": "Boots"}) if n.endswith(("Vision Rune", "Tempered Rune"))], "gone from the game")

    def test_a_rune_needs_its_level_and_an_anoint_its_recipe(self):
        boots = {"class_name": "Boots", "item_class": "Boots"}
        self.assertIn("Perfect Body Rune", gs.rune_names(boots, 50))
        self.assertNotIn("Perfect Body Rune", gs.rune_names(boots, 49))
        fits = lambda target, *kind: craft_rules.socket_fits(target, *kind)  # noqa: E731
        for target, yes, no in (("Crossbow, Bow or Spear", ("Spear", "Spears"), ("Dagger", "Daggers")), ("Quarterstaff or Spear", ("Warstaff", "Quarterstaves"), ("Staff", "Staves")),
                                ("Armour", ("Focus", "Foci"), ("Wand", "Wands")), ("Armour", ("TowerShield", "Tower Shields"), ("Bow", "Bows")), ("Sword", ("Two Hand Sword", "Two Hand Swords"), ("Flail", "Flails")),
                                ("Martial Weapon, Wand or Staff", ("Staff", "Staves"), ("Sceptre", "Sceptres")), ("Caster Weapon", ("Sceptre", "Sceptres"), ("Bow", "Bows")), ("Weapon", ("Sceptre", "Sceptres"), ("Focus", "Foci"))):
            self.assertTrue(fits(target, *yes), (target, yes))
            self.assertFalse(fits(target, *no), (target, no))
        self.assertNotIn("Aldur's Legacy", gs.rune_names(boots), "it destroys the item")
        self.assertNotIn("Pure Energy", gs.anointable())
        self.assertGreater(len(gs.anointable()), 800)

    def test_mana_from_a_flask_counts(self):
        dry = {**FINE, "mana_cost_ps": 9}
        self.assertTrue(gs.lacks(dry, NEED))
        with mock.patch.dict(gs.mana_fix.EXTRA, flat=10):
            self.assertEqual(gs.lacks(dry, NEED), [])


    def test_one_ring_is_copied_at_endgame(self):
        self.assertEqual(gs.copy_slot({}, 89, set()), "")
        self.assertEqual(gs.copy_slot({}, 90, set()), "Ring 2")
        self.assertEqual(gs.copy_slot({"Ring 1": gs.KALANDRA}, 90, set()), "Ring 1")
        self.assertEqual(gs.copy_slot({}, 90, {"Ring 1"}), "")

    def test_a_copied_item_loses_a_rune_the_character_may_wear_once(self):
        s = gs.Search.__new__(gs.Search)
        s.gear, s.illegal, s.a, s.aims = gs.Rares(82), set(), mock.Mock(no_corrupted=False), aims.Aims()
        raw = "Rarity: RARE\nSearched\nGreatsword\nItem Level: 82\nRune: Fenumus' Rune of Agony\nRune: Adept Rune\nImplicits: 0"
        s.best_gear = False
        s.worn = {"Weapon 1": gs.Worn(raw), "Weapon 2": gs.Worn(raw)}
        first = s.start("Weapon 1")
        self.assertNotIn(first.runes[0], gs.limits())
        self.assertEqual((first.runes[1], s.illegal), ("Adept Rune", {"Weapon 1"}))
        s.worn["Weapon 1"] = first
        self.assertEqual(s.start("Weapon 2").runes[0], "Fenumus' Rune of Agony")

    def test_an_amulet_whose_base_gives_one_of_several_skills_is_told_apart(self):
        """The search swapped an Absent Amulet with Archmage for a new one, and then said Archmage lacked Spirit."""
        self.assertEqual([gs.one_of_many(f"Rarity: RARE\nX\n{base}\nImplicits: 0") for base in ("Absent Amulet", "Gold Amulet", "Greatsword")], [True, False, False])

    def test_it_keeps_its_base_and_skill_while_the_modifiers_change(self):
        """A draft's Absent Amulet with Archmage was left alone as a whole. That base also allows one prefix and one suffix fewer."""
        s = gs.Search.__new__(gs.Search)
        s.gear, s.illegal, s.a, s.aims, s.w, s.cheap = gs.Rares(82), set(), mock.Mock(no_corrupted=False, max_mods=6), aims.Aims(), SimpleNamespace(level=90), lambda *_: True
        s.worn = {"Amulet": gs.Worn("Rarity: RARE\nX\nAbsent Amulet\nImplicits: 1\nGrants Skill: Level 20 Archmage\n+50 to Spirit")}
        for used, want in (({}, ""), ({"Amulet": "Archmage"}, "Grants Skill: Level 20 Archmage")):
            s.used = used
            x = s.start("Amulet")
            self.assertEqual((x.grants, x.but(mods=()).grants, s.base_stays("Amulet")), (want, want, bool(used)))
        mod = lambda n, kind="prefix": {"generation_type": kind, "groups": [n], "text": n}  # noqa: E731
        self.assertTrue(x.but(mods=(mod("a"),)).room(mod("b")))
        self.assertFalse(x.but(mods=(mod("a"), mod("b"))).room(mod("c")))
        self.assertTrue(x.but(mods=(mod("a"), mod("b"))).room(mod("c", "suffix")))
        pob = SimpleNamespace(item_text=lambda **_: {"raw": "Rarity: RARE\nx\nAbsent Amulet\nImplicits: 3\n-1 Prefix Modifier allowed\n{variant:1}Grants Skill: Level (1-20) Trinity\n{variant:2}Grants Skill: Level (1-20) Archmage"})
        self.assertEqual(gs.shell(mock.Mock(**vars(pob)), "Absent Amulet", (), "", x.grants).split("\n")[3:], ["Implicits: 2", "Grants Skill: Level 20 Archmage", "-1 Prefix Modifier allowed"])

    def test_a_rare_typed_without_sockets_gets_them(self):
        s = gs.Search.__new__(gs.Search)
        s.gear, s.illegal, s.a, s.aims, s.w, s.cheap = gs.Rares(82), set(), mock.Mock(no_corrupted=False), aims.Aims(), SimpleNamespace(level=90), lambda *_: True
        s.best_gear = False
        s.worn = {"Weapon 1": gs.Worn("Rarity: RARE\nSearched\nGreatsword\nItem Level: 82\nRune: Adept Rune\nImplicits: 0")}
        got = s.start("Weapon 1").runes
        self.assertEqual((len(got), got[0]), (2, "Adept Rune"))
        s.aims = aims.Aims(keep=["rune: Weapon 1"])
        self.assertEqual(s.start("Weapon 1").runes, ("Adept Rune",))
        s.worn = {"Weapon 1": gs.Worn("Rarity: RARE\nSearched\nReflecting Staff\nItem Level: 82\nImplicits: 0")}
        got = s.start("Weapon 1").base
        self.assertEqual((got["item_class"], got["mod_pool"], got["name"] == "Reflecting Staff", s.illegal), ("Staff", "staves-plain", False, {"Weapon 1"}), "only a unique has that base")

    def test_the_best_gear_takes_iron_runes_where_it_wore_resistance(self):
        s = gs.Search.__new__(gs.Search)
        s.gear, s.illegal, s.a, s.aims, s.w, s.cheap = gs.Rares(82), set(), mock.Mock(no_corrupted=False, chaos=50), aims.Aims(), SimpleNamespace(level=95), lambda *_: True
        s.worn = {"Boots": gs.Worn("Rarity: RARE\nSearched\nRawhide Boots\nItem Level: 82\nRune: Perfect Desert Rune\nImplicits: 0")}
        s.now = FINE
        for best, rune in ((False, "Perfect Desert Rune"), (True, "Perfect Iron Rune")):
            s.best_gear = best
            self.assertEqual(s.start("Boots").runes[0], rune)
            self.assertEqual(s.no_rune("Perfect Desert Rune"), best)
        s.now = FINE | {"fire_res": 60}
        self.assertFalse(s.no_rune("Perfect Desert Rune"), "a cap is short")
        s.aims = aims.Aims(keep=["rune: Boots"])
        self.assertEqual(s.start("Boots").runes[0], "Perfect Desert Rune", "the owner's own keep wins")


MAGEBLOOD = """Rarity: UNIQUE
Mageblood
Utility Belt
Variant: Legacy of Amethyst
Variant: Legacy of Basalt
Variant: Legacy of Jade
Selected Variant: 1
Has Alt Variant: true
Selected Alt Variant: 2
Has Alt Variant Two: true
Selected Alt Variant Two: 3
Selected Alt Variant Three: 3
Allow Duplicate Variants: true
Implicits: 1
20% of Flask Recovery applied Instantly
All Mage's Legacies have 50% increased effect per duplicate Mage's Legacy you have
{variant:1}Legacy of Amethyst
{variant:2}Legacy of Basalt
{variant:3}Legacy of Jade"""
AXE = "Rarity: UNIQUE\nThe Example\nGreatsword\nImplicits: 0\n100% increased Physical Damage"


class Choices(unittest.TestCase):
    def test_a_first_corruption_and_another_one(self):
        self.assertEqual(gs.other_corruptions(AXE), (), "nothing on it to change")
        lines = gs.other_corruptions(AXE, True)
        self.assertGreater(len(lines), 5)
        one = gs.with_corruption(AXE, lines[0])
        self.assertEqual(one.split("\n")[3:], ["Implicits: 1", "{enchant}" + lines[0], "100% increased Physical Damage", "Corrupted"])
        two = gs.with_corruption(one, lines[1])
        self.assertEqual((two.count("Corrupted"), two.count("{enchant}"), lines[1] in two), (1, 1, True))
        self.assertEqual(set(gs.other_corruptions(one)), set(lines) - {lines[0]})
        self.assertEqual(gs.other_corruptions(AXE + "\nMirrored", True), ())

    def test_a_mageblood_is_priced_by_its_own_legacies(self):
        import unique_copies
        plain = gs.with_legacies(MAGEBLOOD, ("Legacy of Gold", "Legacy of Gold", "Legacy of Jade", "Legacy of Ruby"))
        seen = datetime(2026, 12, 28)
        saved = ({"div": 500.0, "legacies": gs.legacies(plain), "effect": 30.0, "slots": 1, "seen": seen}, {"div": 700.0, "legacies": gs.legacies(plain), "effect": 45.0, "slots": 2, "seen": seen})
        book = SimpleNamespace(rows={"unique-accessories/mageblood": {"time": seen}}, price=lambda key: 475.0)
        with mock.patch.object(unique_copies, "listed", lambda: saved), mock.patch.object(gs.obtainable.owned, "unique", lambda *_: None):
            ask = lambda raw: gs.obtainable.dearest(book, "Mageblood", raw=raw)  # noqa: E731
            with_effect = lambda x: unique_copies.EFFECT.sub(rf"\g<1>{x}\g<3>", plain)  # noqa: E731
            self.assertEqual([ask(with_effect(x))[0] for x in (28, 40)], [500, 700])
            self.assertIsNone(ask(with_effect(50)), "no copy for sale is that good")
            self.assertIsNone(ask(gs.with_legacies(plain, ("Legacy of Gold",) * 4)))
            self.assertEqual(ask("")[0], 475, "without its text it is any Mageblood")
            self.assertEqual(len(unique_copies.copies(plain)), 2)
            held = lambda n: with_effect(28).replace("\nLegacy", f"\nHas {n} Charm Slots\nLegacy", 1)  # noqa: E731
            self.assertEqual([ask(held(n)) and ask(held(n))[0] for n in (1, 2, 3)], [500, 700, None], "a copy that holds fewer charms is another item")
            self.assertIn("yours holds 3 charms", unique_copies.ask(held(3))[1])
            self.assertEqual([unique_copies.fewer_charms(held(n)) for n in (2, 3)], [None, 500])
            self.assertEqual([unique_copies.slots(x) for x in unique_copies.copies(held(2))], [1, 2])

    def test_the_legacies_of_a_mageblood(self):
        now = gs.legacies(MAGEBLOOD)
        self.assertEqual(now, ("Legacy of Amethyst", "Legacy of Basalt", "Legacy of Jade", "Legacy of Jade"))
        self.assertEqual(gs.legacies(AXE), ())
        self.assertEqual(gs.other_legacies(AXE), [])
        sets = gs.other_legacies(MAGEBLOOD)
        jade = ("Legacy of Jade",) * 4
        self.assertIn(jade, sets, "two changes at a time")
        self.assertNotIn(now, sets)
        new = gs.with_legacies(MAGEBLOOD + "\nCorrupted", jade)
        self.assertEqual((gs.legacies(new), "ariant" in new, new.split("\n")[-1]), (jade, False, "Corrupted"))

    def test_the_legacies_in_a_table_made_from_pob_alone(self):
        row = {"name": "Mageblood", "some_copies": [], "explicit": ["All Mage's Legacies have 50% increased effect", "Legacy of Jade", "Legacy of Gold"]}
        with mock.patch.object(gs.db, "rows", return_value=[row]):
            self.assertEqual(gs.every_legacy.__wrapped__(), ("Legacy of Gold", "Legacy of Jade"))
        self.assertEqual(len(gs.every_legacy()), 14)

    def test_what_a_slot_may_have(self):
        self.assertEqual(gs.slot_caps("boots=35, Ring 1 = 20"), {"Boots": 35, "Ring 1": 20})
        with self.assertRaises(gs.BadFormula):
            gs.slot_caps("Shoes=35")
        def mod(group):
            return {"generation_type": "prefix", "groups": [group]}
        few = gs.Worn(base={"item_class": "Ring"}, mods=(mod("a"), mod("b")), most=2)
        self.assertFalse(few.but().room(mod("c")))
        self.assertTrue(few.room(mod("c"), without=0))

    def test_life_pob_leaves_out(self):
        drained = {**FINE, "life_regen": -4}
        self.assertTrue(gs.lacks(drained, NEED))
        with mock.patch.dict(gs.mana_fix.EXTRA, life=20.0):
            self.assertEqual(gs.lacks(drained, NEED), [])
        with mock.patch.dict(gs.mana_fix.EXTRA, life=-50.0):
            self.assertIn("life -40 a second", gs.lacks(FINE, NEED))


class Budget(unittest.TestCase):
    def test_it_gives_up_what_does_least_for_its_price(self):
        s = gs.Search.__new__(gs.Search)
        dear, cheap, old = gs.Worn("dear"), gs.Worn("cheap"), gs.Worn("old")
        ring = gs.Worn("ring")
        points = {"dear": 5.0, "cheap": 4.9, "old": 1.0, "ring": 0.5, "none": 0.4}
        money = {"dear": 50.0, "cheap": 5.0, "old": 0.0, "ring": 8.0, "none": 0.0}
        s.a, s.end, s.open, s.copy, s.had = mock.Mock(budget=20), 0, ["Boots", "Ring 1"], "", {"Boots": "old"}
        s.worn, s.free = {"Boots": dear, "Ring 1": ring}, s.had
        s.bill = lambda slot, x: (money[x.raw], x.raw)
        s.cheaper = lambda slot: [old, cheap] if slot == "Boots" else [gs.Worn("none")]
        def total(change):
            return sum(points[x.raw] for x in {**s.worn, **change}.values())
        s.tries = lambda changes: [total(c) for c in changes]
        def take(change):
            s.worn.update(change)
            s.best = total({})
        s.take, s.best = take, total({})
        s.afford()
        self.assertEqual({k: x.raw for k, x in s.worn.items()}, {"Boots": "cheap", "Ring 1": "ring"})
        # a magic flask nobody has priced made the set cost endless, so all gear went for it: 0.7M damage for 2.65 of 25 div (2027-01-01)
        s.worn = {"Boots": dear, "Ring 1": ring, "Flask 1": gs.Worn("flask")}
        points["flask"], money["flask"] = 1.0, None
        s.afford()
        self.assertEqual({k: x.raw for k, x in s.worn.items()}, {"Boots": "cheap", "Ring 1": "ring", "Flask 1": "flask"})
        # the same for a piece it may change, when nothing it could be there has a price
        points["odd"], money["odd"] = 2.0, None
        s.open, s.worn = [*s.open, "Belt"], {"Boots": dear, "Ring 1": ring, "Belt": gs.Worn("odd")}
        cheaper = s.cheaper
        s.cheaper = lambda slot: [gs.Worn("odd")] if slot == "Belt" else cheaper(slot)
        s.afford()
        self.assertEqual({k: x.raw for k, x in s.worn.items()}, {"Boots": "cheap", "Ring 1": "ring", "Belt": "odd"})

    def test_a_copy_without_prices_keeps_the_set_and_says_so(self):
        """A set with 33% more damage went back to the worn one, for "0 of 1774 div" (2026-12-31)."""
        s = gs.Search.__new__(gs.Search)
        s.a, s.unpriced, s.afford = mock.Mock(budget=1774, campaign=False), "", mock.Mock()
        with mock.patch.object(gs, "rares_have_prices", return_value=False):
            s.to_budget()
        self.assertFalse(s.afford.called)
        self.assertIn("WARNING", s.unpriced)

    def test_prices_are_read_once_while_a_set_is_priced(self):
        fake = mock.Mock()
        learned = fake.learned
        with mock.patch.dict(sys.modules, item_value=fake):
            with gs.prices_read_once():
                self.assertIs(fake.learned(), fake.learned())
            self.assertEqual((learned.call_count, fake.learned), (1, learned))

    def test_campaign_defaults(self):
        def said(**k):
            return gs.settled(mock.Mock(**{"rarity": None, "chaos": None, "max_divines": None, "max_mods": None, "budget": None, "campaign": False, **k}))
        self.assertEqual((said().rarity, said().max_mods, said().max_divines), (100, 6, 100))
        early = said(campaign=True, chaos=30)
        self.assertEqual((early.rarity, early.chaos, early.max_mods, early.max_divines), (0, 30, 4, gs.TRIFLE))
        self.assertEqual(said(budget=20).max_divines, 20)


class Whole(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.folder = Path(folder.name)
        cls.build = cls.folder / "build.xml"
        make_build.make(plan(), cls.build)

    def run_tool(self, tool, *argv):
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["x", str(self.build), "--loadout", NAME, *map(str, argv)]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = tool.main()
        return code, out.getvalue()

    def test_a_kept_modifier_keeps_the_rune_it_rolls_under(self):
        """Boots with a kept Chronomancy modifier lost Uhtred's Sidereus to a better rune, and were then boots nobody can make."""
        p = plan()
        p["loadouts"][0]["items"]["Boots"] = {"base": "Rawhide Boots", "mods": ["+0.5 metres to Dodge Roll distance", "+20 to maximum Life"], "runes": ["Uhtred's Sidereus", "Lesser Body Rune"]}
        build = self.folder / "rolls.xml"
        make_build.make(p, build)
        args = mock.Mock(rarity=0, chaos=0, minutes=1, ilvl=82, keep=["modifier: Boots = Dodge Roll"], ban=[], goal="", hold=[], aims=None, life=0, max_divines=5, max_mods=6, no_corrupted=False, best_rolls=False)
        s = gs.Search(build, NAME, args)
        self.addCleanup(s.w.close)
        boots = s.start("Boots").but(mods=s.stay["Boots"])
        self.assertEqual([s.opens(boots, i) for i in range(len(boots.runes))], [r == "Uhtred's Sidereus" for r in boots.runes])
        self.assertIn("Uhtred's Sidereus", boots.runes)
        self.assertFalse(s.opens(boots.but(mods=()), boots.runes.index("Uhtred's Sidereus")), "nothing on it needs the rune any more")
        with mock.patch.object(gs.skill_test, "uniques", return_value=[]) as asked:
            s.uniques()
        asked.assert_called_with(s.w.level)

    def test_a_rune_is_tried_with_the_modifiers_it_opens(self):
        """Kolr's Hunt alone does next to nothing, so gloves never got the projectile modifiers it opens (2027-01-02)."""
        self.assertEqual(gs.opened("gloves-str-dex", "Iron Rune", 82), [])
        levels = lambda ilvl: [m["text"] for m in gs.opened("gloves-str-dex", "Kolr's Hunt", ilvl) if "Level of all Projectile" in m["text"]]  # noqa: E731
        self.assertEqual((levels(50), levels(82)), (["+1 to Level of all Projectile Skills"], ["+2 to Level of all Projectile Skills"]))
        p = plan()
        p["loadouts"][0]["items"]["Gloves"] = {"base": "Steelmail Gauntlets", "mods": ["+20 to maximum Life"], "runes": ["Iron Rune"]}
        build = self.folder / "opens.xml"
        make_build.make(p, build)
        args = mock.Mock(rarity=0, chaos=0, minutes=1, ilvl=82, keep=[], ban=[], goal="", hold=[], aims=None, life=0, max_divines=5, max_mods=6, no_corrupted=False, best_rolls=False, budget=None, campaign=False)
        s = gs.Search(build, NAME, args)
        self.addCleanup(s.w.close)
        s.worn["Gloves"] = s.start("Gloves")
        with mock.patch.object(s, "cheap", lambda key, name: name == "Kolr's Hunt"):
            s.runes("Gloves")
        x = s.worn["Gloves"]
        self.assertEqual(x.runes, ("Kolr's Hunt",))
        self.assertTrue(any("Projectile" in m["text"] and m["needs"] == "Kolr's Hunt" for m in x.mods if "needs" in m), x.mods)
        self.assertEqual(gs.obtainable.check_item(s.text(x)), [])
        self.assertTrue(s.opens(x, 0), "the rune stays while they are on it")
        self.assertTrue(any("needs" in m for m in s.shortlist("Gloves", x)))
        self.assertFalse(any("needs" in m for m in s.shortlist("Gloves", x.but(runes=("Iron Rune",)))), "without the rune they don't roll")

    def test_a_jewel_with_chosen_lines_is_tried_in_a_socket_further_on(self):
        """Megalomaniac was only tried where a jewel was worn: a player had to name it, and the socket two points away that did more."""
        args = mock.Mock(rarity=0, chaos=0, minutes=1, ilvl=82, keep=[], ban=[], goal="", hold=[], aims=None, life=0, max_divines=5, max_mods=6, no_corrupted=False, best_rolls=False)
        p, build = plan(), self.folder / "more passives.xml"
        p["loadouts"][0]["passives"] += ["Pure Energy", "Arcane Intensity", "Lightning Rod"]
        make_build.make(p, build)
        s = gs.Search(build, NAME, args)
        self.addCleanup(s.w.close)
        raw = gs.unique_copies.with_lines(s.pob.item_text(unique="Megalomaniac")["raw"], ["Allocates Repeating Explosives"])
        asked, real = [], s.w.map
        with mock.patch.object(s.w, "map", lambda jobs: asked.extend(jobs) or real(jobs)), mock.patch.object(gs, "FURTHER", 12):
            m, said = s.further("Megalomaniac", raw)
        self.assertGreater(m["dps"], 0)
        self.assertRegex(said, r"new jewel socket \d+ points? away \((\d+)\), for which .+ goes")
        self.assertTrue(asked)
        for job in asked:
            self.assertGreaterEqual(len(job["remove"]), len(job["add"]), "it costs no point the build doesn't have")
            self.assertEqual(job["items"][0]["slot"], f"Jewel {job['add'][-1]}")

    def test_an_item_whose_skill_the_build_uses_stays(self):
        p = plan()
        p["loadouts"][0]["items"]["Weapon 1"] = {"base": "Omen Sceptre", "mods": []}
        p["loadouts"][0]["items"].pop("Weapon 2", None)
        p["loadouts"][0]["skills"].append({"gems": ["Malice", "Clarity I"], "from": "Weapon 1"})
        build = self.folder / "sceptre.xml"
        make_build.make(p, build)
        args = mock.Mock(rarity=0, chaos=0, minutes=1, ilvl=82, keep=[], ban=[], goal="", hold=[], aims=None, life=0, max_divines=5, max_mods=6, no_corrupted=False, best_rolls=False)
        s = gs.Search(build, NAME, args)
        self.addCleanup(s.w.close)
        self.assertEqual(list(s.used), ["Weapon 1"])
        self.assertTrue(s.base_stays("Weapon 1"))
        self.assertLessEqual({"Weapon 1", "Boots"}, set(s.open), "its modifiers may change")
        groups = lambda: [[g["name"] for g in x["gems"]] for x in s.pob.describe()["groups"] if x.get("slot") == "Weapon 1" and "Malice" in str(x)]  # noqa: E731
        had = groups()
        s.pob.apply(items=[{"slot": "Weapon 1", "raw": s.text(s.start("Weapon 1"))}])
        self.assertEqual((had, groups()), ([["Malice", "Clarity I"]], [["Malice", "Clarity I"]]), "new modifiers leave the skill and its supports alone")

    def test_a_search_gives_legal_better_gear_and_leaves_the_rest(self):
        new = self.folder / "new.xml"
        code, said = self.run_tool(gs, "-o", new, "--quick", "--keep", "Belt", "--minutes", "1", "--rarity", "0")
        self.assertEqual(code, 0, said)
        made = make_build.plan_of(new)["loadouts"][0]
        self.assertIn("Headhunter", made["items"]["Belt"])
        self.assertIn("Withered Wand", made["items"]["Weapon 1"])
        self.assertIn(gs.KALANDRA, made["items"]["Ring 2"])
        self.assertIn("Rarity: RARE", made["items"]["Ring 1"])
        numbers = [int(x.replace(",", "")) for x in re.search(r"Full DPS ([\d,]+) to ([\d,]+)", said).groups()]
        self.assertGreater(numbers[1], numbers[0])
        self.assertNotIn("WARNING", said, "the written file has to show the numbers the search saw")
        self.assertEqual([x for raw in made["items"].values() for x in affix_check.check_item(raw)], [])
        self.assertEqual(self.run_tool(gs, "-o", new)[0], 2, "it never writes over a build")

    def test_a_set_for_the_campaign(self):
        new = self.folder / "early.xml"
        code, said = self.run_tool(gs, "-o", new, "--quick", "--campaign", "--slot-ilvl", "Boots=20", "--minutes", "0.5", "--two-rings")
        self.assertEqual(code, 0, said)
        items = make_build.plan_of(new)["loadouts"][0]["items"]
        self.assertLessEqual(len(gs.worn_mods(items["Boots"])[2]), 4)
        speed = [int(x) for x in re.findall(r"(\d+)% increased Movement Speed", items["Boots"])]
        self.assertLessEqual(max(speed, default=0), 20, "item level 20 has no better")

    def test_changes_side_by_side(self):
        best = self.folder / "best.xml"
        code, said = self.run_tool(try_out, "gem: Controlled Destruction > Elemental Focus", "item: Ring 1 + +100 to maximum Life; passive: -Raw Power", "rune: Boots 1 = Greater Body Rune",
                                   "skill: +Fireball, Elemental Focus", "item: Belt =", "gem: -Nonsense", "gem: +Elemental Focus on Spark; config: enemyDistance = 20",
                                   "gem: Controlled Destruction > Armour Break II", "--keep", "2", best)
        self.assertEqual(code, 0, said)
        self.assertIn("6. gem: -Nonsense\n   can't: no gem 'Nonsense'", said)
        self.assertEqual(said.count("can't:"), 1, said)
        self.assertEqual(said.count("NOBODY CAN GET THIS"), 1, said)
        self.assertIn("NOBODY CAN GET THIS: Armour Break II (can no longer be obtained", said)  # PoB still lists it
        x = make_build.plan_of(best)["loadouts"][0]
        self.assertIn("+100 to maximum Life", x["items"]["Ring 1"])
        self.assertLess(len(x["passives"]), len(make_build.plan_of(self.build)["loadouts"][0]["passives"]))

    def variants(self, build, *texts, more=()):
        """{variant: what try_out.py prints under it}."""
        out = io.StringIO()
        with mock.patch.object(sys, "argv", ["x", str(build), *texts, *map(str, more)]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = try_out.main()
        self.assertEqual(code, 0, out.getvalue())
        return {t: re.split(r"\n\d+\. ", out.getvalue().split(t + "\n", 1)[1])[0] for t in texts}

    def test_other_numbers_beside_each_variant_and_a_goal_that_picks_the_best(self):
        best = self.folder / "goal.xml"
        code, said = self.run_tool(try_out, "item: Ring 1 + +100 to maximum Life", "gem: -Controlled Destruction", "--show", "life, [Fireball].hit", "--goal", "life", "--best", best)
        self.assertEqual(code, 0, said)
        self.assertRegex(said, r"life [\d,]+ \(\+\d+\), \[Fireball\]\.hit not here, life")
        self.assertIn("Wrote variant 1", said)
        self.assertEqual(self.run_tool(try_out, "item: Belt =", "--show", "lifes")[0], 1)

    def test_groups_buffs_and_typed_lines(self):
        texts = ["socket: Despair in Blasphemy", "skill: +Spark again, Magnified Area II", "skill: +Spark", "skill: +Fireball", "buff: Satiated x10", "buff: Satiated x11", "buff: Onslaught", "custom: +100% more Damage",
                 "custom: +wibble", "custom: -nothing", "item: Boots + Wibble in your Storms", "item: Charm 1 = Silver Charm", "item: Weapon 1 = Windripper; skill: +Lightning Arrow; gem: +Magnified Area II on Perfect Squall", "passive: -Raw Power"]
        got = self.variants(self.build, *texts, more=["--loadout", NAME])
        self.assertNotIn("can't", got[texts[0]])
        self.assertNotIn("can't", got[texts[1]])
        self.assertIn('"skill: +Spark again, SUPPORT, ..."', got["skill: +Spark"])
        self.assertRegex(got["skill: +Fireball"], r"Fireball by itself: [\d,]+ a hit on average, .*uses a second, .*Mana a use")
        self.assertIn("Gain 20% of Damage as Extra Physical Damage; 10% increased maximum Life", got["buff: Satiated x10"])
        self.assertIn("stacks to 10", got["buff: Satiated x11"])
        self.assertIn("config: buffOnslaught = true", got["buff: Onslaught"])
        self.assertRegex(got["custom: +100% more Damage"], r"\+10\d\.\d% damage")
        self.assertIn("PoB doesn't use the typed line 'wibble'", got["custom: +wibble"])
        self.assertIn("no typed line contains 'nothing'", got["custom: -nothing"])
        self.assertIn("PoB leaves out, so the numbers say nothing of it: 'Wibble in your Storms' (Boots", got["item: Boots + Wibble in your Storms"])
        self.assertIn("counts as running", got["item: Charm 1 = Silver Charm"])
        self.assertNotIn("can't", got[texts[11]], "supports go on a skill that the new item grants")

    def test_a_change_never_spends_more_ascendancy_points_than_there_are(self):
        pob = mock.MagicMock()
        plan = {"loadouts": [{"name": "x", "custom": {}}]}
        with mock.patch.multiple(make_build, compose=mock.Mock(return_value=""), missing=mock.Mock(return_value=[])), mock.patch.object(try_out, "cannot_be_had", return_value=set()), \
                tempfile.TemporaryDirectory() as tmp:
            pob.view.return_value = {"points": {"used": 5, "ascendancy": 8}}
            try_out.measure(pob, plan, tmp)
            pob.view.return_value = {"points": {"used": 5, "ascendancy": 10}}
            with self.assertRaisesRegex(try_out.BadChange, "10 ascendancy points, and a character has 8"):
                try_out.measure(pob, plan, tmp)

    def test_a_passive_others_hang_on_says_so(self):
        nodes, x = make_build.tree_data()["nodes"], make_build.plan_of(self.build)["loadouts"][0]
        main, start, _, _ = make_build.graphs(nodes, "Sorceress", "Stormweaver")
        first = next(i for i in x["passives"] if i in main.get(start, ()))
        got = self.variants(self.build, f"passive: -{first}")
        self.assertIn("is NOT taken out: ", got[f"passive: -{first}"])
        self.assertIn("hang on it", got[f"passive: -{first}"])

    def test_jewels_whose_lines_differ_are_tried_line_by_line(self):
        # Heart of the Well and Megalomaniac gave +23% and +18% on a finished build, and no search had offered them (2027-01-01)
        import unique_copies as uc
        from pob_headless import Pob
        with Pob() as pob:
            raws = {n: pob.item_text(unique=n)["raw"] for n in uc.PICKED}
        places = {n: uc.choices(raw) for n, raw in raws.items()}
        self.assertEqual([len(places[n]) for n in uc.PICKED], [4, 1, 3, 3])
        self.assertIn("{range:0.5}+(1-3) to Level of all Comet Skills", places["Prism of Belief"][0])
        prefix, _, suffix, _ = places["Heart of the Well"]
        self.assertFalse(set(prefix) & set(suffix))
        self.assertTrue(all("Lesser" in x for x in places["Pale Sovereign's Demand"][0]) and all(x for p in places.values() for place in p for x in place))
        made = uc.with_lines(raws["Megalomaniac"], ["{enchant}Allocates Comet Tail"])
        self.assertNotIn("ariant", made)
        self.assertEqual(made.split("\n")[-3:], ["Implicits: 1", "{enchant}Allocates Comet Tail", "Corrupted"])

    def picking(self, **options):
        """A Search whose jewel is worth 1 plus what each line says it gives."""
        import unique_copies as uc
        raw = "Rarity: UNIQUE\nHeart of the Well\nDiamond\nVariant: Prefix A\nVariant: Prefix B\nVariant: Suffix C\nSelected Variant: 1\nSelected Alt Variant: 3\nImplicits: 0\n{variant:1}gives 10\n{variant:2}gives 30\n{variant:3}gives 20"
        s = gs.Search.__new__(gs.Search)
        s.a, s.aims, s.need, s.open, s.stay = SimpleNamespace(best_rolls=False, pick_lines=0, **options), aims.Aims(), {}, ["Helmet", "Jewel 1", "Jewel 2"], {}
        s.worn = {"Jewel 1": gs.Worn("gives 25"), "Jewel 2": gs.Worn("gives 5"), "Helmet": gs.Worn("x")}
        s.pob, s.text = SimpleNamespace(item_text=lambda unique: {"raw": raw}), lambda x: x.raw

        def tries(changes):
            s.got = [{"dps": 100 + sum(int(n) for x in {**s.worn, **c}.values() for n in re.findall(r"gives (\d+)", x.raw)), "ehp": 1} for c in changes]
            return [m["dps"] / 100 for m in s.got]
        s.tries, s.now, s.best = tries, {"dps": 130, "ehp": 1}, 1.3
        s.further = lambda name, raw: None
        s.take = lambda change: s.worn.update(change)
        with mock.patch.object(gs, "score", lambda m, need: m["dps"] / 100), mock.patch.object(uc, "PICKED", ("Heart of the Well",)):
            yield s

    def test_the_best_line_of_such_a_jewel_comes_first_and_the_weakest_jewel_goes(self):
        for s in self.picking():
            s.picked_jewels()
            self.assertEqual(s.offers, ["Heart of the Well in Jewel 2, its lines one by one: gives 30: +19% damage, +0% effective life; gives 20: +35% damage, +0% effective life"])
            self.assertEqual(s.worn["Jewel 2"].raw, "gives 5", "said, not worn: nobody knows what such a copy asks")
            s.further = lambda name, raw: ({"dps": 300, "ehp": 1}, "in a new jewel socket 2 points away")
            s.picked_jewels()
            self.assertEqual([x.partition(":")[0] for x in s.offers], ["Heart of the Well with its best line", "Heart of the Well with all 2 lines", "Heart of the Well in Jewel 2, its lines one by one"])
            s.a.pick_lines = 1
            s.picked_jewels()
            self.assertEqual(s.worn["Jewel 2"].raw.split("\n")[3:], ["Implicits: 0", "gives 30"])
            self.assertEqual(s.offers, [])
            s.free, s.book, s.corruption_copies, s.socketed = {}, None, lambda *_: 0, None
            with mock.patch.object(gs.obtainable, "dearest", return_value=(0.2, "poe.ninja")):
                paid, said = s.bill("Jewel 2", s.worn["Jewel 2"])
            self.assertIsNone(paid, "the cheapest Heart of the Well says nothing about one with a named line")
            self.assertIn("search for one", said)

    def test_a_campaign_reward_hangs_on_no_passive(self):
        # "Ancient Aegis is not taken out: Gembloom Skull hangs on it" (2027-01-01)
        nodes = make_build.tree_data()["nodes"]
        main, start, _, _ = make_build.graphs(nodes, "Sorceress", "Stormweaver")
        first = min(main[start])
        end = next(i for i in sorted(main[first]) if i != start)
        skull = next(i for i, n in nodes.items() if isinstance(n, dict) and n.get("name") == "Gembloom Skull")
        before = {"class": "Sorceress", "ascendancy": "Stormweaver", "loadouts": [{"passives": [start, first, end, skull]}]}
        said = "".join(try_out.still_there(before, {**before, "loadouts": [{"passives": [start, end, skull]}]}))
        self.assertIn(f"({end}) hangs on it: take it out too", said)
        self.assertNotIn("Gembloom Skull", said)

    def test_an_item_takes_the_skill_it_grants_along_and_uniques_take_runes(self):
        p = plan()
        p["level"] = 92
        p["loadouts"][0] |= {"name": ""}
        p["loadouts"][0]["items"] |= {"Weapon 1": {"base": "Omen Sceptre", "mods": []}, "Body Armour": {"unique": "Atziri's Splendour"}}
        p["loadouts"][0]["skills"].append({"gems": ["Malice", "Clarity I"], "from": "Weapon 1"})
        build = self.folder / "untitled.xml"
        with mock.patch.object(make_build, "missing", return_value=[]), try_out.Pob() as pob:
            build.write_text(make_build.compose(p, pob, []), encoding="utf-8")
        got = self.variants(build, "item: Weapon 1 = Withered Wand", "rune: Body Armour 1 = Soul Core of Tacati", "rune: Body Armour 1 = Soul Core of Azcapa")
        self.assertIn("with the old item goes its skill Malice", got["item: Weapon 1 = Withered Wand"])
        self.assertNotIn("can't", got["rune: Body Armour 1 = Soul Core of Tacati"])

    def test_another_base_keeps_the_modifiers_and_mends_attributes(self):
        p = plan()
        boots = "Rarity: RARE\nMade Up\nRawhide Boots\nItem Level: 82\nQuality: 20\nSockets: S\nRune: Perfect Body Rune\nImplicits: 0\n+100 to maximum Life\n+31% to Fire Resistance"
        x = p["loadouts"][0]
        x["items"]["Boots"] = boots
        p["loadouts"] = [x, {**copy.deepcopy(x), "name": "Maps (lvl 80)"}, {**copy.deepcopy(x), "name": "Barefoot (lvl 70)", "items": {}}]
        build, new = self.folder / "three.xml", self.folder / "based.xml"
        make_build.make(p, build)
        told = try_out.set_item_base(build, "Boots", "Vaal Greaves", new)
        self.assertIn("Barefoot (lvl 70): left as it is: nothing is worn in 'Boots'", told[2])
        self.assertTrue(any("attribute passive" in t and "to Strength" in t for t in told), told)
        made = make_build.plan_of(new)["loadouts"]
        for y in made[:2]:
            raw = y["items"]["Boots"]
            for line in ("Vaal Greaves", "Rune: Perfect Body Rune", "+100 to maximum Life", "+31% to Fire Resistance", "Quality: 20"):
                self.assertIn(line, raw)
        self.assertGreater(len(made[0]["attributes"]["str"]), 1)
        with self.assertRaises(try_out.BadChange):
            try_out.set_item_base(build, "Boots", "Vaal Greaves", new)


class Words(unittest.TestCase):
    def test_a_shortage_that_gets_much_worse_is_said(self):
        self.assertEqual(try_out.worse(["mana -199 a second"], ["mana -19 a second"]), ["mana -199 a second (it was mana -19 a second)"])
        self.assertEqual(try_out.worse(["mana -20 a second", "5 str of 80"], ["mana -19 a second", "6 str of 80"]), [])
        self.assertEqual(try_out.worse(["5 str of 80"], ["5 dex of 80"]), ["5 str of 80"])

    def test_gem_names_with_the_small_words_in_them(self):
        self.assertEqual(try_out.parted("+Rage III on Cast on Critical", " on "), ("+Rage III", "Cast on Critical"))
        self.assertEqual(try_out.parted("Cast on Critical > Cast on Block", " on "), ("Cast on Critical > Cast on Block", ""))
        self.assertEqual(try_out.parted("+Nonsense on Spark", " on "), ("+Nonsense", "Spark"))

    def test_a_gem_at_another_level(self):
        y = {"items": {}, "skills": [{"gems": ["Sunder", "Rage III"], "level": 20}, {"gems": ["Sunder", "Rage III"], "level": 20}]}
        try_out.change_level(y, "Sunder = 21")
        self.assertEqual([g["gems"] for g in y["skills"]], [[{"name": "Sunder", "level": 21}, "Rage III"]] * 2)
        with self.assertRaises(try_out.BadChange):
            try_out.change_level(y, "Sunder = high")

    def test_new_passives_are_paid_with_the_worst_branches(self):
        """What a cluster is worth was judged by dropping notables by hand."""
        nodes = try_out.tree_path.load_tree()
        big = [i for i, n in nodes.items() if isinstance(n, dict) and n.get("isNotable") and not n.get("ascendancyName")][:3]
        one, two, three, nine = [i for i, n in nodes.items() if isinstance(n, dict) and try_out.tree_path.kind(n) == "small"][:4]
        on = mock.Mock(tree={*big, one, two, three}, big=lambda gone: f"branch of {len(gone)}")
        order = [[(0.1, {big[0], one}, big[0]), (0.5, {big[1], two}, big[1]), (0.0, {big[2], three}, big[2])]]
        pob = mock.Mock(loadout=lambda name: {"context": {"class": "Monk"}}, view=lambda: {"nodes": []})
        plan = {"loadouts": [{"name": "A", "passives": [*big, nodes[big[0]]["name"], two], "attributes": {"str": [one, nine]}}], "pay": "dps", "said": ["old"], "spent": (10, {*big[:2], one, two})}
        rows = lambda scores, graph, start, tree, ends, offers: (sorted((b for b in order[0] if b[1] <= tree), key=lambda b: b[0]), [])  # noqa: E731
        with mock.patch("small_passives.OnBuild", return_value=on), mock.patch("small_passives.weakest", rows), mock.patch.object(try_out, "measure", return_value={"points": 9}):
            try_out.paid(pob, plan, {"points": 11}, "")
            self.assertEqual(plan["loadouts"][0]["passives"], [big[1], big[2], two], "the new branch stays although it gives least")
            self.assertEqual(plan["loadouts"][0]["attributes"], {"str": [nine]})
            self.assertEqual(plan["said"], ["Paid with the branches that give a point least: branch of 2 (2). 1 points are left over"])
            with self.assertRaisesRegex(try_out.BadChange, "no branch without the new"):
                try_out.paid(pob, plan, {"points": 30}, "")

    def test_skill_groups(self):
        def x(*groups):
            return {"items": {}, "skills": [{"gems": list(g), "full_dps": i == 0, "level": 19, "quality": 5} for i, g in enumerate(groups)]}
        y = x(["Sunder", "Rage III"], ["Blasphemy", "Enfeeble"], ["Despair", "Clarity II"], ["Sunder", "Rage III"])
        said = try_out.change_socket(y, "Despair in Blasphemy")
        self.assertEqual(said, "Clarity II went along into Blasphemy")
        self.assertEqual([try_out.name_of(g) for g in y["skills"][1]["gems"]], ["Blasphemy", "Enfeeble", "Despair", "Clarity II"])
        self.assertEqual(y["skills"][1]["gems"][2], {"name": "Despair", "level": 19, "quality": 5})
        self.assertEqual(len(y["skills"]), 3)
        try_out.change_socket(y, "Despair again in Cast on Critical")
        self.assertEqual([[try_out.name_of(g) for g in s["gems"]] for s in y["skills"] if "Despair" in map(try_out.name_of, s["gems"])],
                         [["Blasphemy", "Enfeeble", "Despair", "Clarity II"], ["Cast on Critical", "Despair"]])
        y["skills"].pop()
        try_out.change_gem(y, "+Clarity I on Enfeeble")
        self.assertEqual(try_out.name_of(y["skills"][1]["gems"][-1]), "Clarity I")
        try_out.change_skill(y, "-Enfeeble")
        self.assertNotIn("Enfeeble", map(try_out.name_of, y["skills"][1]["gems"]))
        try_out.change_gem(y, "Rage III > Rage II")
        self.assertEqual([g["gems"][1] for g in y["skills"] if g["gems"][0] == "Sunder"], ["Rage II", "Rage II"], "two forms of one skill share their supports")
        try_out.change_skill(y, "+Sunder again, Magnified Area II")
        try_out.change_gem(y, "+Heft on Sunder #3")
        self.assertEqual([g["gems"][1:] for g in y["skills"] if g["gems"][0] == "Sunder"], [["Rage II"], ["Rage II"], ["Magnified Area II", "Heft"]])


if __name__ == "__main__":
    unittest.main()
