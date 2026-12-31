#!/usr/bin/env python3
"""Tests for tools/craft_rules.py: what can't be made is refused, what clears a miss, what a lord omen offers; and that the app's rules are the tables'.

  python tools/tests/test_craft_rules.py
"""
import io
import contextlib
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import craft_rules  # noqa: E402
import craft_sim  # noqa: E402
from own_data import needs  # noqa: E402


class Tables(unittest.TestCase):
    def test_the_app_reads_the_same_rules(self):
        self.assertEqual(craft_sim.RULES.read_text(encoding="utf-8"), craft_sim.rules(), "run python tools/craft_sim.py rules")

    def test_every_row_points_at_something(self):
        con = craft_rules.tables()
        own = {t for t, in con.execute("select name from sqlite_master")}   # keys to the game's tables are checked when db/game.sqlite is built
        self.assertEqual([r for r in con.execute("pragma foreign_key_check") if r[2] in own], [])
        kinds = craft_rules.classes()
        for name, what, value in con.execute("select material, what, value from craft_material_fits"):
            self.assertTrue(value in {"rarity": ("normal", "magic", "rare"), "class": kinds}.get(what, ()) or what == "kind" and craft_rules.classes(value), (name, what, value))
        for name, in con.execute("select name from craft_material where name not in (select material from craft_material_fits) and family != 'socket'"):
            self.fail(f"{name} fits nothing")


class Possible(unittest.TestCase):
    """A craft that can't be made is refused."""

    def bad(self, *used, base="Sacred Focus", ilvl=80, want=("+1 to Level of all Spell Skills",), abyss_first=False) -> str:
        return "; ".join(craft_rules.impossible([base], ilvl, list(used), list(want), abyss_first))

    def test_two_threads_may_read_them(self):
        from concurrent.futures import ThreadPoolExecutor
        craft_rules.tables()
        with ThreadPoolExecutor(1) as other:
            self.assertTrue(other.submit(lambda: craft_rules.tables().execute("select 1").fetchone()).result())

    def test_basic_materials_stop_at_item_level_64(self):
        hide = "forgemarks-and-bloodmarks/Scarlet Hide"
        self.assertEqual(self.bad(hide), "Scarlet Hide stops at item level 64, and this Sacred Focus is 80")
        self.assertEqual(self.bad(hide, ilvl=64, want=()), "")
        self.assertEqual(self.bad("forgemarks-and-bloodmarks/Incurable Hide"), "")
        self.assertIn("stops at item level 64", self.bad("abyssal-bones/Gnawed Rib"))

    @needs("client items")
    def test_materials_for_another_kind_of_item(self):
        self.assertIn("doesn't work on a Sacred Focus", self.bad("forgemarks-and-bloodmarks/Sanguine Iron"))
        self.assertIn("no modifier for a Sacred Focus", self.bad("essences/Greater Essence of Sorcery Nobody Has"))
        self.assertIn("limits are unknown", self.bad("forgemarks-and-bloodmarks/Made-up Mark"))
        self.assertEqual(self.bad("currency/Exalted Orb"), "")

    def test_a_mod_the_base_cannot_roll(self):
        self.assertIn("can't roll", self.bad(want=["+3 to Level of all Melee Skills"]))
        self.assertEqual(self.bad(ilvl=30),
                         "'+1 to Level of all Spell Skills' needs item level 33, and this Sacred Focus is 30")
        self.assertIn("no base is called", self.bad(base="Sacred Fokus"))

    def test_lord_omens_are_listed_for_jewellery_and_refused_for_armour(self):
        for name, said in (("Sapphire Ring", "offered"), ("Sacred Focus", "don't work with ribs")):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                craft_rules.print_lords(next(b for b in craft_rules.db.rows(craft_rules.db.DATA / "item-bases" / "bases.jsonl") if b["name"] == name), [], 82)
            self.assertIn(said, out.getvalue())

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
        self.assertIn("Expansive Alloy", names("Grand Visage", "prefix"), "a pool page may name the kind of item where others give a level")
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


if __name__ == "__main__":
    unittest.main()
