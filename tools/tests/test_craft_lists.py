#!/usr/bin/env python3
"""Tests for what the craft lists show and refuse, on made-up prices and crafts.

  python tools/tests/test_craft_lists.py
"""
import contextlib
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import craft_profit  # noqa: E402
import craft_rules  # noqa: E402
import prices  # noqa: E402
import sale_pace  # noqa: E402
import tablet_craft  # noqa: E402
from own_data import needs  # noqa: E402


def book(**rows) -> prices.Book:
    """A book holding only these rows: {key: {"divine": ..., "volume": ...} or {"asks": [...], "listed": ...}}."""
    b = prices.Book.__new__(prices.Book)
    b.as_of, b.used, b.seen, b.left_out = datetime(2026, 12, 22, 5, tzinfo=timezone.utc), {}, {}, []
    b.rows = {k.lower(): {"key": k, "time": b.as_of, "status": "listed", "listed": "", "asks": [], **r} for k, r in rows.items()}
    return b


class Supply(unittest.TestCase):
    BOOK = book(**{"rune": {"asks": ["150d", "150d"], "listed": "9"}, "junk": {"asks": ["1d", "1d"], "listed": "10000"},
                   "runes/A": {"divine": 2.0, "volume": 18093.4}, "runes/B": {"divine": 0.1, "volume": 0.4}, "base": {"asks": ["3d"], "listed": ""}})

    def test_the_best_paying_result_and_the_least_traded_material(self):
        results = [(0.2 * 150, "rune"), (0.8 * 1, "junk")]
        self.assertEqual(sale_pace.market(self.BOOK, results, ["runes/A", "base"]).split(), ["9", "18,093"])
        self.assertEqual(sale_pace.market(self.BOOK, results, ["runes/A", "runes/B"]).split(), ["9", "<1"])

    def test_what_nobody_counted_is_not_shown_as_a_number(self):
        self.assertEqual(sale_pace.market(self.BOOK, [(1, "base")], ["base"]).split(), ["?", "-"])

    def test_listings_are_called_supply(self):
        self.assertIn("supply, not demand", sale_pace.LEGEND)

    def test_the_middle_try(self):
        self.assertEqual(sale_pace.middle([(0.25, 100), (0.75, 1)]), 1)
        self.assertEqual(sale_pace.middle([(0.4, 1), (0.6, 5)]), 5)
        self.assertEqual(sale_pace.middle([(1.0, 7)]), 7)


class BlankPrice(unittest.TestCase):
    """The most a blank may cost is the price at which the tablet craft makes nothing."""

    def tablet(self, blank=None):
        orbs = {f"currency/{n}": {"divine": 0.001} for n in ("Orb of Transmutation", "Orb of Augmentation", "Orb of Alchemy", "Regal Orb", "Exalted Orb")}
        b = book(**orbs, **{"currency/Chaos Orb": {"divine": 0.04}, "blank": {"divine": 0.04}, "hit": {"divine": 1.0}, "dud": {"divine": 0.02}})
        t = {"blank": {"price": "blank"}, "dud": {"price": "dud"}, "pairs": {}, "suffixes": {"good": {"p": [0.05, 0.1, 0.2], "rare": {"price": "hit"}}}}
        return tablet_craft.Tablet("Made up", t, b, blank=blank)

    def test_a_blank_at_the_most_makes_nothing(self):
        self.assertAlmostEqual(self.tablet(str(self.tablet().most())).profit(), 0)

    def test_chaos_and_divines(self):
        self.assertAlmostEqual(self.tablet("3c").blank, 0.12)
        self.assertAlmostEqual(self.tablet("3c").most(), self.tablet("0.5").most())


class Possible(unittest.TestCase):
    """A craft that can't be made is refused, and every craft says who wears it or why nobody does."""

    FOCUS = {"worn": {"kind": "Focus", "bases": ["Sacred Focus"]}, "made": {"ilvl": 80, "mods": ["+1 to Level of all Spell Skills"]}}

    def bad(self, *materials, **change) -> str:
        return "; ".join(craft_rules.problems({**self.FOCUS, **change}, list(materials)))

    def test_basic_materials_stop_at_item_level_64(self):
        hide = "forgemarks-and-bloodmarks/Scarlet Hide"
        self.assertEqual(self.bad(hide), "Scarlet Hide stops at item level 64, and this Sacred Focus is 80")
        self.assertEqual(self.bad(hide, made={"ilvl": 64}), "")
        self.assertEqual(self.bad("forgemarks-and-bloodmarks/Incurable Hide"), "")
        self.assertIn("stops at item level 64", self.bad("abyssal-bones/Gnawed Rib"))

    @needs("client items")
    def test_materials_for_another_kind_of_item(self):
        self.assertIn("doesn't work on a Sacred Focus", self.bad("forgemarks-and-bloodmarks/Sanguine Iron"))
        self.assertIn("no modifier for a Sacred Focus", self.bad("essences/Greater Essence of Sorcery Nobody Has"))
        self.assertIn("limits are unknown", self.bad("forgemarks-and-bloodmarks/Made-up Mark"))
        self.assertEqual(self.bad("currency/Exalted Orb"), "")

    def test_a_mod_the_base_cannot_roll(self):
        self.assertIn("can't roll", self.bad(made={"ilvl": 80, "mods": ["+3 to Level of all Melee Skills"]}))
        self.assertEqual(self.bad(made={"ilvl": 30, "mods": ["+1 to Level of all Spell Skills"]}),
                         "'+1 to Level of all Spell Skills' needs item level 33, and this Sacred Focus is 30")
        self.assertIn("no base is called", self.bad(worn={"kind": "Focus", "bases": ["Sacred Fokus"]}))

    def test_two_crafted_modifiers_need_astrids(self):
        two = ("essences/Greater Essence of Seeking", "verisium/Transcendent Alloy")
        self.assertIn("2 crafted modifiers", self.bad(*two))
        self.assertEqual(self.bad(*two, craft_rules.SECOND_CRAFTED), "")

    def test_essence_of_the_abyss_cannot_clear_a_missed_reveal(self):
        both = ("abyssal-bones/Preserved Rib", craft_rules.ABYSS)
        self.assertIn("can't replace a desecrated modifier", self.bad(*both))
        self.assertNotIn("desecrated", self.bad(*both, abyss_first=True))
        self.assertNotIn("desecrated", self.bad(craft_rules.ABYSS))

    @needs("client items")
    def test_what_clears_a_missed_reveal(self):
        def names(base, side, *locked):
            return {r["name"] for r in craft_rules.clears(craft_rules.bases()[base], list(locked)) if r["side"] == side and not r["blocked"]}
        self.assertLessEqual({"Prismatic Alloy", "Protective Alloy", "Perfect Essence of Haste", "Perfect Essence of Battle"},
                             names("Dreaming Quarterstaff", "suffix"))
        self.assertIn("Prismatic Alloy", names("Suede Bracers", "prefix"))
        self.assertIn("Perfect Essence of Haste", names("Dreaming Quarterstaff", "suffix", "increased Attack Speed"))
        self.assertNotIn("Perfect Essence of Battle", names("Dreaming Quarterstaff", "suffix", "to Level of all Melee Skills"))
        gold = names("Gold Amulet", "prefix")
        self.assertIn("Perfect Essence of Enhancement", gold)
        self.assertFalse({craft_rules.ABYSS.split("/")[1], "Essence of the Breach", "Greater Essence of the Body"} & gold)
        with self.assertRaises(ValueError):
            craft_rules.clears(craft_rules.bases()["Gold Amulet"], ["no such modifier"])

    @needs("client items")
    def test_what_a_lord_omen_offers(self):
        def offered(base, omen, side, *locked):
            return next(r["mods"] for r in craft_rules.lords(craft_rules.bases()[base], list(locked), 82) if (r["omen"], r["side"]) == (omen, side))
        bow = offered("Guardian Bow", "Omen of the Liege", "suffix")
        self.assertEqual((len(bow), sum("increased Attack Speed" in m for m in bow)), (3, 1))
        self.assertEqual(len(offered("Guardian Bow", "Omen of the Liege", "suffix", "increased Attack Speed")), 2)
        ring = offered("Prismatic Ring", "Omen of the Sovereign", "suffix")
        self.assertIn("+(13-17)% to Lightning and Chaos Resistances", ring)

    def test_wearers_or_a_reason(self):
        for change in ({"worn": None}, {"not_worn": "a rune"}):
            self.assertIn("say who wears", self.bad(**change))
        self.assertEqual(self.bad(worn=None, not_worn="a rune"), "")
        self.assertIn("say the item level", self.bad(made=None))

    def test_a_refused_craft_is_left_out_of_the_list_with_its_reason(self):
        craft = {"id": "forge", "name": "x", **self.FOCUS, "costs": [{"item": "hide", "price": "forgemarks-and-bloodmarks/Scarlet Hide", "basis": "measured"}],
                 "outcomes": [{"name": "a", "p": 1, "p_basis": "sourced", "price": "a", "price_basis": "measured"}]}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "crafts.json"
            path.write_text(json.dumps({"crafts": [craft], "tablet_shared": {"prices": {}}}), encoding="utf-8")
            with mock.patch.object(craft_profit, "CRAFTS", path):
                data = craft_profit.load(mock.Mock(ref=lambda x: 1.0))
        self.assertEqual((data["crafts"], list(data["refused"])), ([], ["forge"]))

    def test_every_craft_we_have(self):
        self.assertEqual({k: v for k, v in craft_rules.every().items() if v}, {})


class OneAssumption(unittest.TestCase):
    """Every craft tool sells at the same share of the ask unless told otherwise, and says which."""

    def parsed(self, tool, *args):
        """The arguments the tool would work with."""
        seen = []
        names = [n for n in dir(tool) if n.startswith("cmd_")]
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(sys, "argv", ["tool", *args]))
            stack.enter_context(mock.patch.object(prices, "Book", lambda *_: book(x={"divine": 1})))
            for n in names:
                stack.enter_context(mock.patch.object(tool, n, seen.append))
            tool.main()
        return seen[0]

    @needs("prices")
    def test_the_default_is_the_same_everywhere(self):
        for tool, calls in ((craft_profit, (["list"], ["ev", "x"], ["risk", "x", "--bank", "1", "--goal", "2"], ["pace"], ["tablet"])),
                            (tablet_craft, (["list"], ["show", "x"], ["risk", "x"]))):
            for call in calls:
                self.assertEqual(self.parsed(tool, *call).haircut, sale_pace.SOLD_AT, call)

    def test_lists_say_it(self):
        self.assertEqual(sale_pace.assumption(sale_pace.SOLD_AT), "ASSUMED: every result sells, at 0.675 of its ask")
        self.assertEqual(sale_pace.assumption(0.9, 0.7), "ASSUMED: 70% of results sell, at 0.9 of its ask (the usual assumption is 0.675)")

    @needs("prices")
    def test_every_list_prints_it_on_the_saved_prices(self):
        for tool in ("craft_profit.py", "weapon_craft.py", "tablet_craft.py"):
            done = subprocess.run([sys.executable, str(ROOT / "tools" / tool), "list"], capture_output=True, encoding="utf-8")
            self.assertIn(sale_pace.assumption(sale_pace.SOLD_AT) + "\n", done.stdout, tool)


if __name__ == "__main__":
    unittest.main()
