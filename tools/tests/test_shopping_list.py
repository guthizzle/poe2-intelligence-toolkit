#!/usr/bin/env python3
"""Tests for the shopping list's check of the poorest copies: Kalandra's Touch, items kept for a later stage, jewels, and rares that
one resistance each can't cap. Path of Building is stood in for by a small adder.

  python tools/tests/test_shopping_list.py
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import shopping_list as sl  # noqa: E402
import trade_link  # noqa: E402

PLANNER = sl.Planner()
NEEDED = {"req_str": 0, "req_dex": 0, "req_int": 0, "spirit_unreserved": 0}


class Names(unittest.TestCase):
    def test_a_base_newer_than_the_trade_list_has_a_link(self):
        found, group, _ = sl.tl.find_item("Enriched Bloodstone Amulet", PLANNER.items)
        self.assertEqual((found, group), ({"type": "Enriched Bloodstone Amulet"}, "accessory"))


class Adder:
    """Adds up what the worn items give, on top of `start`. Kalandra's Touch gives what the other ring gives."""

    def __init__(self, **start: float) -> None:
        self.start = start

    def loadout(self, title, level):
        pass

    def swap(self, items, remove):
        given = {x["slot"]: sl.gives([sl.resolve(ln) for ln in x["raw"].splitlines()]) for x in items}
        for x in items:
            if "Kalandra's Touch" in x["raw"]:
                given[x["slot"]] = given["Ring 2" if x["slot"] == "Ring 1" else "Ring 1"]
        total = {k: self.start.get(k, 0) + sum(g[k] for g in given.values()) for k in sl.NEEDS}
        return {**total, **{k + "_total": total[k] for k in sl.RES}, **NEEDED}


def entry(slot: str, raw: str, stages: list[int], stage: str = "one", cap: int = 80, **more) -> dict:
    return {"stage": stage, "slot": slot, "item": sl.parse(raw, PLANNER.bases), "raw": raw, "cap": cap, "warn": [], "floor": {}, "runes": {}, "stages": stages, **more}


def rare(base: str, *lines: str) -> str:
    return "\n".join(["Rarity: RARE", "Made Up", base, "Implicits: 0", *lines])


def unique(name: str, base: str, *lines: str, runes: tuple[str, ...] = ()) -> str:
    return "\n".join(["Rarity: UNIQUE", name, base, f"Implicits: {len(runes)}", *("{enchant}{rune}" + r for r in runes), *lines])


def stages(*names: str) -> list[dict]:
    return [{"title": n, "level": 90 + i, "start": 85, "alloc": [], "penalty": -60} for i, n in enumerate(names)]


def proved(start: dict, todo: list[dict], entries: list[dict]) -> list[dict]:
    """The rares of the set with their minimums, after the check."""
    rares = [e for e in entries if e["item"]["rarity"] == "RARE" and e["slot"] in sl.GEAR]
    sl.prove(sl.Checks(Adder(**start), todo, entries, {}), rares, PLANNER)
    return rares


class PoorestCopies(unittest.TestCase):
    def test_a_ring_beside_kalandras_touch_counts_twice(self):
        todo = stages("one")
        entries = [entry("Ring 1", rare("Sapphire Ring", "+40% to Cold Resistance"), [0]), entry("Ring 2", unique("Kalandra's Touch", "Ring", "Reflects opposite Ring"), [0])]
        ring = proved({"fire_res": 75, "cold_res": 15, "lightning_res": 75}, todo, entries)[0]
        self.assertEqual(ring["floor"], {"cold_res": 30})   # 15 + 2 x 30
        self.assertFalse(todo[0]["short"])

    def test_a_kept_unique_wears_the_runes_of_its_stage(self):
        todo = stages("one", "two")
        plain, runed = unique("Temporalis", "Silk Robe", "+10% to all Elemental Resistances"), unique("Temporalis", "Silk Robe", "+10% to all Elemental Resistances", runes=("+30% to Cold Resistance",))
        robe = entry("Body Armour", plain, [0, 1], later=[{"stages": [1], "raw": runed}])
        ring = entry("Ring 1", rare("Sapphire Ring", "+30% to Cold Resistance"), [0])
        proved({"fire_res": 75, "cold_res": 35, "lightning_res": 75}, todo, [robe, ring])
        self.assertEqual((todo[0]["weak"], todo[1]["weak"]), ([], []))   # without its rune the second stage would look 30% short
        again = {**robe, "item": sl.parse(runed, PLANNER.bases), "stage": "two", "first": id(robe)}
        self.assertEqual(sl.new_runes(again, [robe, ring, again]), "give it +30% to Cold Resistance")

    def test_a_ring_kept_over_stages_is_asked_for_all_it_has_when_one_resistance_is_too_little(self):
        todo = stages("one", "two")
        ring = entry("Ring 1", rare("Sapphire Ring", "+40% to Cold Resistance", "+40% to Lightning Resistance", "+40% to Fire Resistance"), [0, 1])
        other = entry("Ring 2", rare("Topaz Ring", "+40% to Lightning Resistance", "+40% to Cold Resistance", "+20 to Strength"), [0, 1])
        proved({"fire_res": 35, "cold_res": -5, "lightning_res": -5}, todo, [ring, other])
        self.assertFalse(todo[0]["short"] or todo[1]["short"])
        self.assertEqual(sum(e["floor"].get("cold_res", 0) for e in (ring, other)), 80)

    def test_an_armour_whose_defences_give_spirit_keeps_them_in_its_poorest_copy(self):
        item = sl.parse(rare("Falconer's Jacket", "+150 to Evasion Rating", "106% increased Evasion and Energy Shield", "+46 to maximum Energy Shield", "+40% to Fire Resistance", "20% faster start of Energy Shield Recharge"), PLANNER.bases)
        e = {"item": item, "floor": {"fire_res": 20}, "runes": {}, "cap": 90}
        self.assertNotIn("increased Evasion", sl.worst_copy(e))
        whole = sl.worst_copy({**e, "whole": True})
        for line in ("+150 to Evasion Rating", "106% increased Evasion and Energy Shield", "+46 to maximum Energy Shield", "+20% to Fire Resistance"):
            self.assertIn(line, whole)
        self.assertNotIn("Recharge", whole)

    def test_most_fire_resistance_is_no_fire_resistance(self):
        self.assertEqual(sl.gives(["+1% to Maximum Fire Resistance"])["fire_res"], 0)
        self.assertEqual(sl.gives(["+12% to Fire Resistance"])["fire_res"], 12)


class NamedBases(unittest.TestCase):
    def test_a_link_that_names_a_base_lets_it_be_worn(self):
        item = sl.parse(rare("Runeforged Viper Cap", "+30 to maximum Life", "+20% to Fire Resistance"), PLANNER.bases)
        got = PLANNER.rare(None, "Helmet", item, 21)
        self.assertEqual(got["job"]["f"]["lvl"], PLANNER.base_level("Runeforged Viper Cap"))
        self.assertGreater(got["need"], 21)


class Checked(unittest.TestCase):
    def test_every_boots_link_asks_for_movement_speed(self):
        """A reader found a link that took boots without any (1 January 2027)."""
        e = entry("Boots", rare("Daggerfoot Shoes", "30% increased Movement Speed", "+90 to maximum Life", "+120 to Evasion Rating", "+30% to Fire Resistance"), [0], kind="rare")
        e |= PLANNER.rare(None, "Boots", e["item"], 80)
        e |= {"last": 90, "counted": []}
        sl.rare_links(e, PLANNER)
        self.assertEqual(len(e["links"]), 2)
        for _, q in e["links"]:
            sl.check(q, PLANNER, "Standard")
            self.assertIn({"id": "explicit.stat_2250533757", "value": {"min": 25}}, [f for g in q["query"]["stats"] if g["type"] == "and" for f in g["filters"]])

    def test_a_list_loses_its_warning_once_the_build_has_its_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            mine, other = Path(d, "shopping-list.md"), Path(d, "notes.md")
            mine.write_text(f"# Shopping list: X\n\n{sl.UNCHECKED} not read yet.**\n\nRest\n", encoding="utf-8")
            other.write_text(sl.UNCHECKED, encoding="utf-8")
            self.assertEqual(sl.now_checked(Path(d)), ["shopping-list.md"])
            self.assertEqual(mine.read_text(encoding="utf-8"), "# Shopping list: X\n\nRest\n")
            self.assertEqual(other.read_text(encoding="utf-8"), sl.UNCHECKED)


class Jewels(unittest.TestCase):
    def link(self, raw: str) -> tuple[dict, str]:
        e = entry("Jewel 1", raw, [0], kind="rare")
        e |= PLANNER.rare(None, "Jewel 1", e["item"], 80)
        e |= {"last": 90, "counted": PLANNER.counted_on(e["item"])}
        sl.rare_links(e, PLANNER)
        for _, q in e["links"]:
            sl.check(q, PLANNER, "Standard")
        return e, sl.say(e, PLANNER, e["links"][1][1])

    def test_the_resistance_of_a_corrupted_jewel_is_asked_for_in_every_link(self):
        raw = "\n".join(["Rarity: RARE", "Made Up", "Sapphire", "Implicits: 1", "{enchant}+10% to Cold Resistance", "12% increased Spell Damage", "4% increased Cast Speed", "Corrupted"])
        e, said = self.link(raw)
        for _, q in e["links"]:
            self.assertIn({"id": "enchant.stat_4220027924", "value": {"min": 10}}, [f for g in q["query"]["stats"] if g["type"] == "and" for f in g["filters"]])
        self.assertIn("10%+ to cold resistance as an enchantment", said)

    def test_what_carries_the_damage_is_asked_for_in_every_link_and_never_as_one_of_several(self):
        class OneLine:
            def swap(self, items):
                return {"dps": 100.0 if "to Level of all Projectile Skills" in items[0]["raw"] else 60.0}
        raw = rare("Gold Amulet", "+3 to Level of all Projectile Skills", "+90 to maximum Life", "30% increased Mana Regeneration Rate")
        e = entry("Amulet", raw, [0], kind="rare")
        e["item"]["explicit"].sort()
        rows, _ = PLANNER.merge(e["item"]["explicit"], "accessory")
        e |= PLANNER.rare(None, "Amulet", e["item"], 80) | {"carries": PLANNER.carrying(OneLine(), "Amulet", e["item"], rows), "last": 90}
        self.assertEqual(len(e["carries"]), 1)
        sl.rare_links(e, PLANNER)
        for _, q in e["links"]:
            self.assertIn("explicit.stat_" + e["carries"][0].removeprefix("explicit.stat_"), [f["id"] for g in q["query"]["stats"] if g["type"] == "and" for f in g["filters"]])

    def test_a_mace_whose_damage_the_build_does_not_use_is_not_asked_for_it(self):
        class Fake:
            def __init__(self, gain):
                self.gain = gain

            def swap(self, items):
                return {"dps": 100.0 * (self.gain if "increased Physical Damage" in items[0]["raw"] else 1)}
        item = {"rarity": "RARE", "name": "Made Up", "base": "Torment Club", "ilvl": 82, "quality": 20, "sockets": "", "runes": [], "rune_lines": [], "implicit": [], "corrupted": False,
                "explicit": ["+4 to Level of all Melee Skills"]}
        self.assertFalse(PLANNER.weapon_damage_used(Fake(1.0), "Weapon 1", item))
        self.assertTrue(PLANNER.weapon_damage_used(Fake(1.5), "Weapon 1", item))

    def test_a_mace_with_a_rune_that_asks_for_intelligence_is_asked_for_all_it_takes_to_wear_and_use_it(self):
        class OneLine:
            def swap(self, items):
                return {"dps": 100.0 if "to Level of all Melee Skills" in items[0]["raw"] else 60.0}
        raw = "\n".join(["Rarity: RARE", "Made Up", "Torment Club", "Sockets: S S", "Rune: Legacy of Mjolner", "Implicits: 1", "{enchant}{rune}+200 Intelligence Requirement",
                         "+4 to Level of all Melee Skills", "94% increased Elemental Damage with Attacks", "35% reduced Attribute Requirements"])
        e = entry("Weapon 1", raw, [0], kind="rare")
        rows, _ = PLANNER.merge(e["item"]["explicit"], "weapon")
        e |= PLANNER.rare(None, "Weapon 1", e["item"], 80) | {"carries": PLANNER.carrying(OneLine(), "Weapon 1", e["item"], rows), "last": 90}
        sl.rare_links(e, PLANNER)
        for _, q in e["links"]:
            asked = {f["id"]: f.get("value") for g in q["query"]["stats"] if g["type"] == "and" for f in g["filters"]}
            self.assertEqual(asked["explicit.stat_9187492"], {"min": 4})
            self.assertEqual(asked["explicit.stat_3639275092"], {"max": -35})
            self.assertEqual(q["query"]["filters"]["equipment_filters"]["filters"]["rune_sockets"], {"min": 2})

    def test_the_legacies_of_a_mageblood_are_asked_for_in_every_link(self):
        raw = "\n".join(["Rarity: UNIQUE", "Mageblood", "Utility Belt", "Implicits: 1", "Has 2 Charm Slots", "Legacy of Silver", "Legacy of Jade", "Legacy of Quicksilver", "Legacy of Quicksilver"])
        e = entry("Belt", raw, [0], kind="unique")
        e |= PLANNER.unique(None, "Belt", e["item"], 80)
        sl.item_links(e, PLANNER)
        for _, q in e["links"]:
            asked = [f["id"] for g in q["query"]["stats"] for f in g["filters"]]
            self.assertEqual(sorted(x for x in asked if "|" in x), ["explicit.stat_264262054|11", "explicit.stat_264262054|7", "explicit.stat_264262054|8"])

    def test_a_copy_without_the_planned_corruption_still_has_to_be_bought(self):
        raw = "\n".join(["Rarity: UNIQUE", "Surefooted Sigil", "Jade Amulet", "Implicits: 1", "{enchant}+1 to Level of all Skills", "+60 to maximum Life", "Corrupted"])
        item = sl.parse(raw, PLANNER.bases)
        self.assertFalse(sl.has_all({"mods": ["+54 to maximum Life"]}, item))
        self.assertTrue(sl.has_all({"mods": ["+1 to Level of all Skills"]}, item))

    def test_an_anointment_and_a_corruption_are_named(self):
        item = sl.parse("\n".join(["Rarity: RARE", "Made Up", "Gold Amulet", "Implicits: 2", "{enchant}Allocates Resonance", "{enchant}+1 to Level of all Skills", "+90 to maximum Life", "Corrupted"]), PLANNER.bases)
        self.assertEqual(sl.by_hand(item), ". It must already be anointed with Resonance. The plan counts this corruption on it: +1 to Level of all Skills")

    def test_only_what_is_changed_after_buying_leaves_corrupted_copies_out(self):
        """Runes go into a corrupted item; an anointment and a catalyst don't (the owner, 2027-01-02)."""
        entry = lambda *lines, slot="Amulet": {"raw": (raw := "\n".join(lines)), "item": sl.parse(raw, PLANNER.bases), "slot": slot}  # noqa: E731
        self.assertTrue(sl.is_changed(entry("Rarity: RARE", "Made Up", "Gold Amulet", "Implicits: 1", "{enchant}Allocates Resonance", "+90 to maximum Life")))
        self.assertTrue(sl.is_changed(entry("Rarity: RARE", "Made Up", "Ruby Ring", "Catalyst: Flesh", "CatalystQuality: 20", "Implicits: 0", "+90 to maximum Life", slot="Ring 1")))
        bow = entry("Rarity: RARE", "Made Up", "Siege Crossbow", "Quality: 20", "Sockets: S S", "Rune: Iron Rune", "Implicits: 0", "+90 to maximum Life", slot="Weapon 1")
        self.assertFalse(sl.is_changed(bow))
        self.assertIn("needs its 20% quality already", sl.quality_note(bow))
        jewel = entry("Rarity: UNIQUE", "Megalomaniac", "Diamond", "Implicits: 1", "{enchant}Allocates Repeating Explosives", "Corrupted", slot="Jewel 1")
        self.assertEqual((sl.is_changed(jewel), jewel["item"]["explicit"], sl.by_hand(jewel["item"])), (False, ["Allocates Repeating Explosives"], ""))
        asked = lambda **job: sl.search({"how": "rare", "f": {"category": "accessory.amulet"}, **job}, PLANNER.filters, defence=1, must=[], some=[], at_least=0, base=False)["query"]  # noqa: E731
        self.assertTrue(sl.tl.unspoiled(asked(change=True)))
        self.assertEqual(asked(change=False, sockets=2)["filters"]["equipment_filters"]["filters"], {"rune_sockets": {"min": 2}})

    def test_cost_catalysts_and_gems_follow_the_links(self):
        """The list left out gems, catalysts and prices, so an agent wrote those parts by hand."""
        x = {"items": {"Ring 1": "Rarity: RARE\nMade Up\nRuby Ring\nCatalyst: Flesh\nCatalystQuality: 20\nImplicits: 0\n+90 to maximum Life"},
             "skills": [{"gems": [{"name": "Spark", "level": 20, "quality": 20}, {"name": "Rakiata's Flow", "level": 1}, "Heft"]}, {"gems": ["Bone Blast"], "from": "Weapon 1"}]}
        rows = [{"slot": "Ring 1", "what": "Made Up", "div": 10.0, "low": 5.0, "high": 20.0}, {"slot": "Spark", "what": "Rakiata's Flow", "div": 3.0}, {"slot": "Helmet", "what": "Legacy of Greymake", "div": None}]
        said = "\n".join(sl.the_rest(x, rows))
        self.assertIn("about 13 div (8 to 23), and no price is saved for Legacy of Greymake", said)
        self.assertIn("Flesh on Ring 1 (20%)", said)
        self.assertIn("- Spark 20/20: Rakiata's Flow (3 div), Heft", said)
        self.assertNotIn("Bone Blast", said, "a wand gives it, so there is nothing to buy")

    def test_a_second_socket_that_only_a_corruption_gives_is_named(self):
        item = {"rune_lines": [], "runes": ["Rune of Liberation", "Rune of Liberation"], "corrupted": True}
        self.assertIn("Needs 2 sockets", sl.by_hand(item, "Boots"))
        self.assertEqual(sl.by_hand(item, "Body Armour"), "")

    def test_a_second_copy_of_a_worn_unique_has_a_link(self):
        said = sl.second_copy("Goldrim", "Standard")
        self.assertIn("/Standard?q=", said)
        self.assertIn("Goldrim", said)

    def test_an_owned_rare_is_nothing_to_buy(self):
        mine = {"name": "Made Loop", "base": "Topaz Ring", "rarity": "rare", "worn_by": "", "mods": ["+30 to maximum Life"]}
        with mock.patch.object(sl.owned, "everything", return_value=[mine]):
            found = sl.in_stock(sl.parse("Rarity: RARE\nMade Loop\nTopaz Ring\nImplicits: 0\n+30 to maximum Life", PLANNER.bases))
            self.assertIs(found, mine)
            self.assertIsNone(sl.in_stock(sl.parse("Rarity: RARE\nNew Item\nTopaz Ring\nImplicits: 0\n+30 to maximum Life", PLANNER.bases)))

    def test_an_owned_unique_without_the_planned_lines_is_no_substitute(self):
        planned = {"explicit": ["Gain 12% of Damage as Extra Cold Damage", "2% increased Movement Speed"]}
        self.assertEqual(sl.other_lines({"mods": ["Gain 14% of Damage as Extra Cold Damage"]}, planned), ["2% increased Movement Speed"])

    def test_a_line_only_a_base_brings_is_asked_for_as_one(self):
        stats = trade_link.read_tsv("stats.tsv")
        for text, both in (("Has 2 Charm Slots", True), ("+1 Suffix Modifier allowed", True), ("+50 to maximum Life", False)):
            with self.subTest(text):
                ids = trade_link.find_stat(text, stats, "accessory")[0]
                self.assertEqual(any(i.startswith("implicit.") for i in ids), both)
                self.assertTrue(any(i.startswith("explicit.") for i in ids))

    def test_the_legacies_of_a_mageblood_are_asked_for(self):
        ours, = trade_link.unique("Mageblood")
        from_pob = {**ours, "some_copies": [], "explicit": ["Legacy of Gold", "Legacy of Quicksilver", "Legacy of Ruby",   # as a fresh copy has it
                                                            "All Mage's Legacies have (30-50)% increased effect per duplicate Mage's Legacy you have"]}
        worn = sl.parse("\n".join(["Rarity: UNIQUE", "Mageblood", "Utility Belt", "Implicits: 0", "Legacy of Quicksilver", "Legacy of Quicksilver",
                                   "Legacy of Gold", "All Mage's Legacies have 45% increased effect per duplicate Mage's Legacy you have"]), PLANNER.bases)
        for known in (ours, from_pob):
            with self.subTest(known=known["explicit"][0]), mock.patch.object(trade_link, "unique", return_value=[known]):
                found = PLANNER.unique(None, "Belt", worn, 80)
                self.assertIn("Legacy of Gold", found["want"])
                self.assertEqual(found["told"], ["it has to have Legacy of Quicksilver twice"])
                self.assertIn("Legacy of Gold", PLANNER.unique(None, "Belt", {**worn, "corrupted": True}, 80)["want"])

    def test_a_jewel_that_gives_none_is_asked_as_before(self):
        self.assertEqual(self.link(rare("Sapphire", "12% increased Spell Damage", "4% increased Cast Speed"))[0]["counted"], [])


if __name__ == "__main__":
    unittest.main()
