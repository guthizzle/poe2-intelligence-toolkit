#!/usr/bin/env python3
"""Tests for affix_check.py on three real items from a ladder export (the Flame Breath build, R-0393).

They are legal, and each once failed: a hybrid whose two lines PoB lists apart counted twice, a
Breach Ring's own "+20% to Maximum Quality" implicit was taken for an essence prefix, and real 1.0
mods PoB lacks (a Conquerors suffix, a desecrated Amanamu suffix) were called typed by hand.

  python tools/tests/test_affix_check.py
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import affix_check  # noqa: E402
from own_data import needs  # noqa: E402

ITEMS = {
    "Onslaught Veil": "Rarity: RARE\nOnslaught Veil\nVile Robe\nEnergy Shield: 1121\nCrafted: true\nPrefix: {desecrated}{range:0.25,1}LocalIncreasedEnergyShieldAndBase6\nPrefix: {range:0.8}LocalIncreasedEnergyShield11\nPrefix: {fractured}{range:0.333}LocalIncreasedEnergyShieldPercent8\nSuffix: {range:0.333}ChaosResist6\nSuffix: {range:0.75}LightningResist8\nSuffix: None\nItem Level: 83\nQuality: 25\nSockets: S S S\nRune: Perfect Iron Rune\nRune: Perfect Iron Rune\nRune: Perfect Iron Rune\nLevelReq: 65\nImplicits: 3\n{enchant}{rune}60% increased Armour, Evasion and Energy Shield\n{enchant}{rune}Bonded: +60 to maximum Life\n{enchant}{rune}Bonded: +60 to maximum Mana\n{tags:defences,energy_shield}{prefix}{fractured}{range:0.333333}(101-110)% increased Energy Shield\n{tags:defences,energy_shield}{prefix}{desecrated}{range:0.25}+(26-30) to maximum Energy Shield\n{tags:defences,energy_shield}{prefix}{range:0.8}+(91-96) to maximum Energy Shield\n{tags:defences,energy_shield}{prefix}{desecrated}{range:1}(39-42)% increased Energy Shield\n{tags:elemental_resistance,lightning_resistance,elemental,lightning,resistance}{suffix}{range:0.75}+(41-45)% to Lightning Resistance\n{tags:chaos_resistance,chaos,resistance}{suffix}{range:0.333333}+(24-27)% to Chaos Resistance\n{tags:conquerors_ezomyte_mod}{suffix}{fractured}{custom}{range:0.4}(15-20)% of Elemental Damage taken Recouped as Life\nCorrupted",
    "Torment Coil": "Rarity: RARE\nTorment Coil\nBreach Ring\nCrafted: true\nPrefix: {range:0.75,0.666667}AddedColdDamage8\nPrefix: {range:0.285714,0.7}AddedPhysicalDamage9\nPrefix: {range:0.5,0.727273}AddedLightningDamage8\nSuffix: {range:1}AllResistances5\nSuffix: {range:0.5}Strength8\nSuffix: None\nCatalyst: Reaver\nCatalystQuality: 40\nItem Level: 83\nLevelReq: 60\nImplicits: 1\n20% to Maximum Quality\n{tags:physical_damage,damage,physical,attack}{prefix}Adds 14 to 29 Physical Damage to Attacks\n{tags:elemental_damage,damage,elemental,cold,attack}{prefix}Adds 19 to 29 Cold damage to Attacks\n{tags:elemental_damage,damage,elemental,lightning,attack}{prefix}Adds 2 to 56 Lightning damage to Attacks\n{tags:attribute}{suffix}{range:0.5}+(31-33) to Strength\n{tags:cold_resistance,elemental_resistance,fire_resistance,lightning_resistance,elemental,fire,cold,lightning,resistance}{suffix}{range:1}+(15-16)% to all Elemental Resistances\n{tags:chaos_resistance,elemental_resistance,fire_resistance,unveiled_mod,amanamu_mod,elemental,fire,chaos,resistance}{suffix}{desecrated}{custom}{range:0}+(13-17)% to Fire and Chaos Resistances",
    "Storm Barrier": "Rarity: RARE\nStorm Barrier\nVaal Tower Shield\nArmour: 752\nCrafted: true\nPrefix: {desecrated}{range:0.25}LocalBlockChance2\nPrefix: {range:0.8,0.545455}LocalArmourAndStunThreshold4\nPrefix: {range:0.778}LocalIncreasedPhysicalDamageReductionRatingPercent8_\nSuffix: {range:0.75}LightningResist7\nSuffix: {range:1}ArmourAppliesToElementalDamage4\nSuffix: {fractured}{range:0.5}ReducedLocalAttributeRequirements4\nItem Level: 79\nQuality: 20\nSockets: S\nRune: Greater Iron Rune\nLevelReq: 75\nImplicits: 4\n{enchant}{rune}18% increased Armour, Evasion and Energy Shield\n{enchant}{rune}Bonded: +20 to maximum Life\n{enchant}{rune}Bonded: +20 to maximum Mana\nGrants Skill: Raise Shield\n{suffix}{fractured}30% reduced Attribute Requirements\n{tags:block}{prefix}{desecrated}{range:0.25}(20-24)% increased Block chance\n{prefix}{range:0.8}(27-32)% increased Armour\n{tags:defences,armour}{prefix}{range:0.777778}(101-110)% increased Armour\n{tags:elemental_resistance,lightning_resistance,elemental,lightning,resistance}{suffix}{range:0.75}+(36-40)% to Lightning Resistance\n{tags:defences,armour,elemental}{suffix}{range:1}+(32-37)% of Armour also applies to Elemental Damage\n{prefix}{range:0.545455}+(41-63) to Stun Threshold"
}


def fails(text):
    return [r for lv, r in affix_check.check_item(text) if lv == "FAIL"]


class RealItems(unittest.TestCase):
    def test_real_items_pass(self):
        for name, text in ITEMS.items():
            with self.subTest(name):
                self.assertEqual(fails(text), [])

    def test_a_fractured_line_goes_past_the_level_only_up_to_item_level_35(self):
        """Upgrading Forgemarks do that, and saved listings are full of it; a plan with such a crossbow could not be made."""
        item = "Rarity: RARE\nMade Up\nTense Crossbow\nItem Level: {}\nImplicits: 0\n{}+3 to Level of all Projectile Skills"
        self.assertEqual(fails(item.format(25, "{fractured}")), [])
        self.assertIn("mark it {fractured}", " ".join(fails(item.format(25, ""))))
        self.assertTrue(affix_check.group_and_level(["+3 to Level of all Projectile Skills"], [p for p in affix_check.ob.bases()["Tense Crossbow"] if p], 25))
        self.assertTrue([w for w in fails("Rarity: RARE\nMade Up\nStudded Boots\nItem Level: 60\nImplicits: 0\n{fractured}35% increased Movement Speed") if "too low" in w])

    def test_a_lone_damage_line_leaves_room_for_the_one_with_accuracy(self):
        """A greatsword with 160% increased Physical Damage and a free prefix was never offered the modifier of two lines: +10% damage a sword."""
        import gear_search
        head = "Rarity: RARE\nTest\nGreatsword\nItem Level: 82\nImplicits: 0\n160% increased Physical Damage\nAdds 42 to 72 Physical Damage"
        for text, groups in ((head, {"LocalPhysicalDamagePercent", "PhysicalDamage"}),
                             (head + "\n77% increased Physical Damage\n+188 to Accuracy Rating", {"LocalPhysicalDamagePercent", "PhysicalDamage", "LocalIncreasedPhysicalDamagePercentAndAccuracyRating"})):
            self.assertEqual(set().union(*(m["groups"] for m in gear_search.worn_mods(text)[2])), groups)

    def test_a_modifier_from_a_runes_own_pool_has_its_own_side(self):
        """Boots with Uhtred's Sidereus roll Dodge Roll distance as a prefix; it was taken for the desecrated suffix of half the size."""
        boots = ("Rarity: RARE\nMade Up\nNoble Sabatons\nItem Level: 82\nSockets: S\nRune: Uhtred's Sidereus\nImplicits: 1\n{enchant}{rune}Can roll Chronomancy modifiers\n"
                 "35% increased Movement Speed\n+0.5 metres to Dodge Roll distance\n+120 to maximum Life\n+43% to Fire Resistance\n+43% to Lightning Resistance\n+33 to Dexterity")
        self.assertEqual(fails(boots), [])
        self.assertTrue(fails(boots + "\n+43% to Cold Resistance"))

    def test_fourth_prefix_still_fails(self):
        robe = ITEMS["Onslaught Veil"].replace(
            "Corrupted", "{prefix}+(80-89) to maximum Life\nCorrupted")
        self.assertTrue(any("4 prefixes" in r for r in fails(robe)), fails(robe))

    def test_second_desecrated_still_fails(self):
        ring = ITEMS["Torment Coil"].replace(
            "{suffix}{range:0.5}+(31-33) to Strength",
            "{suffix}{desecrated}{range:0.5}+(31-33) to Strength")
        self.assertTrue(any("desecrated" in r for r in fails(ring)), fails(ring))

    def test_invented_custom_line_fails(self):
        ring = ITEMS["Torment Coil"].replace("+(13-17)% to Fire and Chaos Resistances",
                                             "+(13-17)% to Fire and Chaos and Cold Resistances")
        self.assertTrue(any("custom" in r for r in fails(ring)), fails(ring))

    def test_catalyst_quality_on_plain_ring_needs_essence(self):
        ring = ITEMS["Torment Coil"].replace("Breach Ring", "Ruby Ring").replace(
            "20% to Maximum Quality", "+(20-30)% to Fire Resistance")
        self.assertTrue(any("4 prefixes" in r for r in fails(ring)), fails(ring))

    def test_jewel_sockets_of_an_item_and_what_is_in_them(self):
        tabula, sword = "Rarity: UNIQUE\nTabula Rasa\nGarment\nSockets: J J J J J J\nImplicits: 0", "Rarity: RARE\nEdge\nOrnate Longsword\nImplicits: 1\n{enchant}Bejewelled"
        self.assertEqual([affix_check.jewel_sockets(t) for t in (tabula, sword, ITEMS["Storm Barrier"])], [6, 1, 0])
        texts = {"1": tabula, "2": sword, "3": ITEMS["Storm Barrier"], "9": "a jewel"}
        said = dict(affix_check.jewels_worn({"Body Armour": "1", "Body Armour Jewel Socket 1": "9", "Weapon 1": "2", "Weapon 1 Jewel Socket 1": "0", "Weapon 2": "3", "Weapon 2 Jewel Socket 1": "9"}, texts))
        self.assertIn("5 of its 6 jewel sockets hold no jewel", said["Body Armour"])
        self.assertIn("its jewel socket holds no jewel", said["Weapon 1"])
        self.assertIn("no jewel sockets, so the jewel", said["Weapon 2"])

    def test_the_jewel_sockets_of_a_unique_are_known_without_its_sockets_line(self):
        self.assertEqual(affix_check.jewel_sockets("Rarity: UNIQUE\nTabula Rasa\nGarment\nImplicits: 0"), 6)

    def test_each_catalyst_that_does_something_for_a_ring(self):
        ring = "Rarity: RARE\nLoop\nAmethyst Ring\nItem Level: 80\nImplicits: 1\n+10% to Chaos Resistance\n+60 to maximum Life\n+30 to Strength"
        got = affix_check.catalysed(ring)
        self.assertEqual(set(got), {"Flesh", "Adaptive"})
        self.assertIn("Catalyst: Flesh\nCatalystQuality: 20", got["Flesh"])
        self.assertEqual(set(affix_check.catalysed(got["Flesh"])), {"Flesh", "Adaptive"})
        self.assertEqual(affix_check.catalysed(ring + "\nCorrupted"), {})

    def test_a_catalyst_that_no_line_counts_is_pointed_out_and_its_tags_can_be_added(self):
        ring = "Rarity: RARE\nLoop\nAmethyst Ring\nCatalyst: Flesh\nCatalystQuality: 20\nItem Level: 80\nImplicits: 1\n+10% to Chaos Resistance\n+60 to maximum Life\n+30 to Strength"
        warned = [why for level, why in affix_check.check_item(ring) if level == "WARN"]
        self.assertEqual(len(warned), 1)
        self.assertIn("+60 to maximum Life", warned[0])
        tagged = affix_check.add_modifier_tags(ring)
        self.assertIn("{tags:resource,life}+60 to maximum Life", tagged)
        self.assertNotIn("}+10% to Chaos", tagged)
        self.assertEqual([lv for lv, _ in affix_check.check_item(tagged) if lv == "WARN"], [])
        self.assertEqual([lv for lv, _ in affix_check.check_item(ring.replace("Flesh", "Necrotic")) if lv == "WARN"], [])

    def test_an_upgraded_corruption_costs_a_modifier(self):
        amulet = ["+50 to Spirit", "19% increased Rarity of Items found", "8% increased maximum Life", "+3 to Level of all Melee Skills",
                  "40% increased Critical Hit Chance", "39% increased Critical Damage Bonus"]
        made = lambda level, lines, base="Solar Amulet", kind="RARE": "\n".join(  # noqa: E731
            [f"Rarity: {kind}", "Made Up", base, "Item Level: 82", "Implicits: 2", "{enchant}Allocates Bestial Rage", "{enchant}" + level, *lines, "Corrupted"])
        over = lambda text: [r for r in fails(text) if "corruption" in r]  # noqa: E731
        self.assertTrue(over(made("+2 to Level of all Skills", amulet)))
        self.assertEqual(over(made("+2 to Level of all Skills", amulet[:5])), [])
        self.assertEqual(over(made("+1 to Level of all Skills", amulet)), [])
        # A modifier no list has counts too: the item still holds six.
        self.assertTrue(over(made("+2 to Level of all Skills", [*amulet[:5], "30% increased Something Nobody Lists"])))
        jewel = ["18% increased Critical Damage Bonus", "18% increased Damage with Hits against Rare and Unique Enemies",
                 "12% increased Attack Damage", "4% increased Attack Speed"]
        self.assertTrue(over(made("+13% to Chaos Resistance", jewel, "Emerald")))
        self.assertEqual(over(made("+13% to Chaos Resistance", jewel[:3], "Emerald")), [])
        self.assertEqual(over(made("+7% to Chaos Resistance", jewel, "Emerald")), [])
        # Ranges differ by item: what is upgraded on a jewel is an ordinary corruption on a ring.
        self.assertEqual(over(made("+13% to Chaos Resistance", jewel, "Ruby Ring")), [])

    def test_a_unique_cannot_have_an_upgraded_corruption(self):
        raw = "Rarity: UNIQUE\nAstramentis\nStellar Amulet\nImplicits: 1\n{enchant}+%d to Level of all Skills\n+100 to all Attributes\nCorrupted"
        self.assertTrue(fails(raw % 2))
        self.assertEqual(fails(raw % 1), [])

    def test_more_sockets_than_the_base_can_have(self):
        made = lambda runes, more=(), base="Attuned Wand", end="": "\n".join(["Rarity: RARE", "Made Up", base, "Sockets: " + " ".join("S" * runes), *["Rune: Iron Rune"] * runes,  # noqa: E731
                                                                              f"Implicits: {len(more)}", *more, end])
        level = lambda text: [lv for lv, r in affix_check.check_item(text) if "socket" in r]  # noqa: E731
        self.assertEqual(level(made(1)), [])
        self.assertEqual(level(made(2)), ["UNCONFIRMED"])  # a copy that dropped with one more
        self.assertEqual(level(made(3)), ["FAIL"])
        self.assertEqual(level(made(2, end="Corrupted")), [])  # the Vaal Orb gave it
        self.assertEqual(level(made(2, ["{enchant}+1 to Level of all Skills"], end="Corrupted")), ["UNCONFIRMED"])
        self.assertEqual(level(made(2, base="Ashen Staff")), [])

    SPLENDOUR = "Rarity: UNIQUE\nAtziri's Splendour\nSacrificial Regalia\nSockets: S S S S S S\nImplicits: 0"

    @needs("client items")
    def test_a_unique_with_its_own_sockets(self):
        self.assertEqual(affix_check.sockets(self.SPLENDOUR.splitlines()), [])

    def test_a_unique_whose_sockets_this_copy_does_not_know_never_fails(self):
        with mock.patch.object(affix_check, "unique_sockets", lambda: {"atziri's splendour": None}):
            self.assertEqual([lv for lv, _ in affix_check.sockets(self.SPLENDOUR.splitlines())], ["UNCONFIRMED"])

    def test_an_infuser_takes_quality_past_the_maximum(self):
        ring = ITEMS["Torment Coil"].replace("CatalystQuality: 40", "CatalystQuality: 50")
        self.assertEqual(fails(ring), [])

    def test_a_three_line_hybrid_is_one_modifier(self):
        lines = ["96% increased Evasion and Energy Shield", "+130 to Evasion Rating", "+40 to maximum Energy Shield", "36% increased Evasion and Energy Shield",
                 "+34 to Evasion Rating", "+12 to maximum Energy Shield"]
        garb = "Rarity: RARE\nMade Up\nAssassin Garb\nItem Level: 82\nImplicits: 0\n"
        self.assertEqual(fails(garb + "\n".join(lines)), [])
        self.assertTrue(any("4 prefixes" in r for r in fails(garb + "\n".join(lines + ["+100 to maximum Life"]))))

    def test_a_jewel_holds_two_of_each(self):
        jewel = "Rarity: RARE\nMade Up\nRuby\nItem Level: 82\nImplicits: 0\n15% increased Attack Damage\n14% increased Melee Damage"
        self.assertEqual(fails(jewel), [])
        self.assertTrue(any("3 prefixes, limit 2" in r for r in fails(jewel + "\n15% increased Fire Damage")))

    def test_written_out_catalyst_quality_is_not_counted_twice(self):
        amulet = ("Rarity: RARE\nMade Up\nSolar Amulet\nCatalystQuality: 34\nItem Level: 82\nImplicits: 1\n+(10-15) to Spirit\n"
                  "{prefix}+(47-50) to Spirit\n{prefix}+(120-139) to maximum Life\n{prefix}{custom}20% to Maximum Quality")
        self.assertEqual(fails(amulet), [])
        self.assertTrue(any("4 prefixes" in r for r in fails(amulet + "\n{prefix}+(165-179) to maximum Mana")))

    @needs("client items")
    def test_two_crafted_modifiers_need_a_socket_and_a_game_export(self):
        wand = ("Rarity: RARE\nMade Up\nDueling Wand\n{id}Item Level: 82\n{sockets}Implicits: 0\n{{crafted}}+187 to maximum Mana\n"
                "{{crafted}}+1 to Level of all Spell Skills\n{{crafted}}29% increased Cast Speed\n{{crafted}}Gain 10% of Elemental Damage as Extra Cold Damage")
        real = wand.format(id="Unique ID: 0\n", sockets="Sockets: S S\n")
        self.assertEqual(fails(real), [])
        self.assertTrue(any("2 crafted" in r for lv, r in affix_check.check_item(real) if lv == "UNCONFIRMED"))
        for text in (wand.format(id="", sockets="Sockets: S S\n"), wand.format(id="Unique ID: 0\n", sockets="")):
            self.assertTrue(any("2 crafted" in r for r in fails(text)))

    @needs("client items")
    def test_a_line_from_a_bone_that_an_essence_also_gives_is_no_crafted_one(self):
        """A real amulet: this defence line stands in the essence list too, but the item says it was unveiled from a bone."""
        amulet = ("Rarity: RARE\nMade Up\nSolar Amulet\nUnique ID: 0\nItem Level: 82\nImplicits: 0\n{desecrated}{range:0.5}(15-25)% increased Global Armour, Evasion and Energy Shield\n"
                  "{crafted}+35% to Fire Resistance")
        self.assertFalse(any("crafted" in r for _, r in affix_check.check_item(amulet)))
        self.assertTrue(any("2 crafted" in r for _, r in affix_check.check_item(amulet.replace("{desecrated}", "{crafted}"))))

    @needs("client items")
    def test_a_line_no_list_has_fills_a_place(self):
        boots = "\n".join(["Rarity: RARE", "Made Up", "Sekhema Sandals", "Item Level: 82", "Implicits: 0", "35% increased Movement Speed", "+90 to maximum Life",
                           "+60 to maximum Mana", "+40% to Fire Resistance", "+40% to Cold Resistance"])
        extra = "\n12% increased Something Nobody Lists"
        self.assertEqual(fails(boots + extra), [])     # the sixth
        self.assertTrue(any("7 modifiers, limit 6" in r for r in fails(boots + "\n+40% to Lightning Resistance" + extra)))
        real = boots.replace("Item Level", "Unique ID: 0\nItem Level") + "\n+40% to Lightning Resistance" + extra
        self.assertEqual(fails(real), [])              # out of the game: then our list is what falls short

    @needs("client items")
    def test_no_rune_without_a_socket(self):
        step = "Rarity: UNIQUE\nSeven-League Step\nFeatherweight Boots\n%sImplicits: 0\n40%% increased Movement Speed"
        self.assertTrue(any("no socket" in r for r in fails(step % "Rune: Iron Rune\n")))
        self.assertEqual(fails(step % ""), [])
        sword = "Rarity: RARE\nMade Up\nMontante\nSockets: S\nRune: Iron Rune\nImplicits: 1\n"
        self.assertTrue(any("Bejewelled" in r for r in fails(sword + "Bejewelled")))
        self.assertEqual(fails(sword + "15% increased Area of Effect for Attacks"), [])

    def test_a_passive_needs_an_amulet_or_the_shard(self):
        crown = "Rarity: RARE\nMade Up\nCryptic Crown\n%sImplicits: 1\n{enchant}Allocates A Thirst for More"
        self.assertTrue(any("Raven-Touched" in r for r in fails(crown % "")))
        self.assertEqual(fails(crown % "Rune: Raven-Touched Shard\n"), [])
        self.assertEqual(fails((crown % "").replace("Cryptic Crown", "Solar Amulet")), [])
        self.assertEqual(fails("Rarity: UNIQUE\nMegalomaniac\nDiamond\nImplicits: 1\n{enchant}Allocates Goring"), [])
        with mock.patch.object(affix_check, "unique_facts", dict), mock.patch.object(affix_check, "unique_sockets", lambda: {"megalomaniac": None}):   # a copy with PoB's text only
            self.assertEqual(fails("Rarity: UNIQUE\nMegalomaniac\nDiamond\nImplicits: 1\n{enchant}Allocates Goring"), [])

    @needs("client items")
    def test_an_implicit_the_base_does_not_have(self):
        wraps = "Rarity: RARE\nMade Up\nSecured Wraps\nImplicits: 1\n%s\n+40%% to Fire Resistance"
        self.assertTrue(any("no such implicit" in r for r in fails(wraps % "+900 to maximum Life")))
        found = affix_check.check_item(wraps % "+149 to maximum Life")   # it can roll that, so it counts as a modifier
        self.assertEqual([lv for lv, r in found if "no such implicit" in r], ["UNCONFIRMED"])
        full = (wraps % "+149 to maximum Life") + "\n+60 to maximum Mana\nAdds 19 to 32 Physical Damage to Attacks\n+100 to Accuracy Rating"
        self.assertTrue(any("4 prefixes" in r for r in fails(full)), affix_check.check_item(full))

    def test_the_base_s_own_implicit_and_one_from_a_corruption(self):
        ring = "Rarity: RARE\nMade Up\nRuby Ring\nImplicits: 1\n%s\n+90 to maximum Life"
        self.assertEqual(affix_check.check_item(ring % "+(20-30)% to Fire Resistance"), [])
        self.assertTrue(any("above the highest roll" in r for r in fails(ring % "+80% to Fire Resistance")))
        added = (ring % "+25% to Fire Resistance").replace("Implicits: 1", "Implicits: 2\n+15% to Chaos Resistance")
        self.assertEqual(affix_check.check_item(added + "\nCorrupted"), [])        # what the corruption gave, without its tag
        self.assertTrue(affix_check.check_item(added))

    @needs("client items")
    def test_a_corruption_the_slot_of_a_unique_cannot_get(self):
        mask = "Rarity: UNIQUE\nThe Vertex\nTribal Mask\n%sImplicits: 1\n{enchant}%s\nCorrupted"
        self.assertTrue(any("no corruption gives this" in r for r in fails(mask % ("", "+35 to maximum Mana"))))
        self.assertEqual(fails(mask % ("Unique ID: 0\n", "+35 to maximum Mana")), [])
        line = next(m["text"] for m in affix_check.db.rows(affix_check.ob.ROOT / "data/item-mods/mods.jsonl")
                    if m["generation_type"] == "corrupted" and "helmets-dex-int" in (m["pools"] or []) and "\n" not in m["text"])
        self.assertEqual(fails(mask % ("", line)), [])


class EditedCopies(unittest.TestCase):
    """PoB keeps a game item's Unique ID when somebody edits the item."""
    REAL = "Rarity: RARE\nMade Up\nSolar Amulet\nUnique ID: abc\nImplicits: 0\n{range:0.5}+(10-20) to Spirit\n+80 to maximum Life"

    def told(self, *texts, ids=None, names=None):
        with mock.patch.object(affix_check, "real_items", return_value=(ids or {}, names or {})):
            return affix_check.check_against_owned(texts)

    def test_each_line_that_differs_from_the_owned_item_is_named(self):
        copy = self.REAL.replace("+80 to maximum Life", "+120 to maximum Life")
        self.assertEqual(self.told(self.REAL, ids={"abc": [self.REAL]}), {})
        self.assertRegex(self.told(copy, ids={"abc": [self.REAL]})[copy], r"has \+120 to maximum life, lacks \+80 to maximum life")
        self.assertIn(copy, self.told(copy, names={("made up", "solar amulet"): [self.REAL.replace("Unique ID: abc\n", "")]}))

    def test_a_new_rune_or_another_way_to_write_a_roll_is_no_edit(self):
        same = self.REAL.replace("{range:0.5}+(10-20) to Spirit", "+15 to Spirit\n{enchant}{rune}+20 to maximum Mana")
        self.assertEqual(self.told(same, ids={"abc": [self.REAL]}), {})

    def test_two_versions_in_one_file(self):
        copy = self.REAL.replace("+80", "+120")
        self.assertEqual(list(self.told(self.REAL, copy)), [copy])
        plain = copy.replace("Unique ID: abc\n", "")
        self.assertEqual(self.told(self.REAL, plain), {})     # it claims nothing

class Catalysts(unittest.TestCase):
    def test_a_catalysts_quality_lifts_the_highest_roll(self):
        """An amulet that was for sale with +162 to maximum Life was refused (2026-12-30)."""
        import obtainable
        text = "Rarity: RARE\nX\nGold Amulet\nItem Level: 80\n{}Implicits: 0\n+162 to maximum Life"
        self.assertEqual(obtainable.check_item(text.format("Catalyst: Flesh\nCatalystQuality: 20\n")), [])
        self.assertIn("CatalystQuality", obtainable.check_item(text.format(""))[0][2])


if __name__ == "__main__":
    unittest.main()
