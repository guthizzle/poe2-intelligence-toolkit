#!/usr/bin/env python3
"""loot_filter.py and filter_rules.py on made-up filters: what a rule matches, limits by area level, the big jumps, the whole make."""
from __future__ import annotations

import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.append(str(Path(__file__).resolve().parents[2] / "projects/filter-base-tiers/tools"))
import build_tiers  # noqa: E402
import filter_rules as fr  # noqa: E402
import loot_filter as lf  # noqa: E402

LOOK = "\tSetFontSize 42\n\tSetTextColor 0 0 0 255\n\tSetBackgroundColor {} 105 90 255\n\tPlayAlertSound 2 {}\n"
NEVERSINK = "# VERSION:  9.9\n" + "\n".join([
    "Show # %H7 $type->currency $tier->b !currency_b\n\tClass == \"Stackable Currency\"\n\tBaseType == \"Chaos Orb\"\n" + LOOK.format(1, 300),
    "Show # $type->leveling->rare->remaining $tier->any\n\tRarity Rare\n\tAreaLevel <= 64\n",
    "Hide # $type->hidelayer $tier->final\n\tClass == \"Two Hand Swords\" \"Bows\" \"Boots\" \"Rings\"\n",
    "Show # $type->anyremaining $tier->restex\n\tSetFontSize 45\n"])
OWN = "\n".join([
    "Show # $type->currency $tier->b !currency_b\nClass == \"Stackable Currency\"\nBaseType == \"Chaos Orb\"\n" + LOOK.format(245, 89),
    "Show # $type->uniques $tier->t1 !u\n\tRarity Unique\n\tSetFontSize 45\n",
    "Show # $type->chancing $tier->chancea !c\n\tRarity Normal\n\tBaseType == \"Heavy Belt\"\n\tSetFontSize 45\n",
    "#Show # commented out\n#\tRarity Rare\n", "Hide\n\tClass == \"Two Hand Swords\" \"Bows\" \"Boots\" \"Rings\"\n"])


def sword(name, level, dps, cls="Two Hand Swords"):
    return {"name": name, "class_name": cls, "drop_level": level, "size": [2, 4], "tags": [], "release_state": "released", "requirements": {},
            "properties": {"physical_damage_min": dps, "physical_damage_max": dps, "attack_time": 1000}}


BOOK = [sword("Stick", 1, 10), sword("Twig", 5, 11), sword("Blade", 10, 20), sword("Late Blade", 12, 20.5), sword("Big Blade", 40, 40),
        sword("Bow", 1, 10, "Bows")]
BOOK += [{"name": f"Plain {cls}", "class_name": cls, "drop_level": 1, "size": [1, 1], "properties": {}} for cls in (*lf.ARMOUR, *lf.JEWELLERY)]
BOOK += [{"name": name, "class_name": "Rings", "drop_level": 1, "size": [1, 1], "properties": {}} for name in lf.RESISTS]


class Rules(unittest.TestCase):
    def test_every_line_must_hold_and_values_are_any_of(self):
        item = lf.item_at(BOOK, "Blade", 20, "Magic")
        self.assertTrue(fr.holds('BaseType == "Stick" "Blade"', item))
        self.assertFalse(fr.holds('BaseType == "Lade"', item))
        self.assertTrue(fr.holds('BaseType "lade"', item))
        self.assertTrue(fr.holds("Rarity Normal Magic", item))
        self.assertFalse(fr.holds("Rarity >= Rare", item))
        self.assertTrue(fr.holds("HasExplicitMod >=1 \"of X\"", {**item, "HasExplicitMod": ["of X"]}))

    def test_an_unknown_condition_stops_instead_of_passing(self):
        with self.assertRaises(fr.Unknown):
            fr.holds("Shiny True", lf.item_at(BOOK, "Blade", 20))
        self.assertTrue(fr.problems(fr.parse("Show\n\tShiny True\n"), {}))

    def test_continue_adds_its_look_and_goes_on(self):
        blocks = fr.parse("Show\n\tSetFontSize 20\n\tSetTextColor 1 1 1\n\tContinue\nHide\n\tSetFontSize 30\n")
        shown, _, look = fr.decide(blocks, lf.item_at(BOOK, "Blade", 20))
        self.assertFalse(shown)
        self.assertEqual(look, {"SetFontSize": "30", "SetTextColor": "1 1 1"})

    def test_limit_keeps_the_tighter_range_and_drops_what_cannot_happen(self):
        blocks = fr.parse("Show\n\tAreaLevel >= 60\nShow\n\tAreaLevel > 70\nShow\n\tRarity Rare\n")
        self.assertEqual([b.lines for b in fr.limit(blocks, 1, 64)], [["AreaLevel >= 60", "AreaLevel <= 64"], ["AreaLevel <= 64", "Rarity Rare"]])


class Priced(unittest.TestCase):
    """What a filter does with everything that has a price, and what a change to it moves."""
    TEXT = "\n".join(["Show # $type->currency $tier->a\n\tClass == \"Incubators\" \"Stackable Currency\"\n\tBaseType == \"Chaos Orb\"\n",
                      "Hide # $type->keys $tier->low\n\tClass == \"Vault Keys\"\n\tBaseType \"Old Key\"\n",
                      "Show # $type->gems $tier->high\n\tGemLevel >= 19\n\tBaseType \"Uncut Skill Gem\"\n",
                      "Hide # $type->uniques $tier->t3\n\tRarity Unique\n\tBaseType == \"Blade\"\n",
                      "Hide # $type->rest $tier->x\n\tClass == \"Skill Gems\" \"Two Hand Swords\"\n"])
    ROWS = {"currency/Chaos Orb": (0.03, ""), "fragments/Old Key": (9, ""), "uncut-gems/Uncut Skill Gem (Level 19)": (0.5, ""), "uncut-gems/Uncut Skill Gem (Level 3)": (0.001, ""),
            "unique-weapons/Good Sword": (4, "Blade")}

    def items(self, blocks):
        rows = {k.lower(): {"key": k, "divine": d, "note": base, "status": "poe.ninja"} for k, (d, base) in self.ROWS.items()} | {"wand with cast speed": {"key": "wand with cast speed", "status": "listed"}}
        return lf.priced_items(blocks, BOOK, mock.Mock(rows=rows), 82)

    def test_each_priced_item_gets_its_class_from_the_base_or_the_filters_own_rule(self):
        blocks = fr.parse(self.TEXT)
        self.assertEqual([(x["name"], x["item"]["Class"], x["shown"], x["rule"]) for x in lf.filter_verdicts(blocks, self.items(blocks))], [
            ("Old Key", "Vault Keys", False, "keys low"), ("Good Sword (Blade)", "Two Hand Swords", False, "uniques t3"),
            ("Uncut Skill Gem (Level 19)", "Skill Gems", True, "gems high"), ("Chaos Orb", "Stackable Currency", True, "currency a"),
            ("Uncut Skill Gem (Level 3)", "Skill Gems", False, "rest x")])

    def test_a_changed_filter_names_what_it_moves_and_what_it_leaves_open(self):
        new = self.TEXT.replace("GemLevel >= 19", "GemLevel >= 20").replace("Hide # $type->uniques", "Show # $type->uniques") + "Show # $type->crafted $tier->y\n\tHasExplicitMod \"Hale\"\n"
        old, new = fr.parse(self.TEXT), fr.parse(new)
        self.assertEqual([(x["name"], x["shown"], x["was"], x["rule"]) for x in lf.filter_diff(old, new, self.items(new))],
                         [("Good Sword (Blade)", True, "uniques t3", "uniques t3"), ("Uncut Skill Gem (Level 19)", False, "gems high", "rest x")])
        self.assertEqual(lf.changed_rules(old, new), ["crafted y", "gems high", "uniques t3"])

    def test_a_rule_it_cannot_read_is_said_and_not_guessed(self):
        self.assertIsNone(lf.filter_verdicts(fr.parse("Show\n\tShiny True\n"), self.items([]))[0]["shown"])


class BaseTiers(unittest.TestCase):
    """projects/filter-base-tiers: which list is which tier comes from the rules' tags."""
    LISTS = {"t1": "A", "t2": "B C", "t3": "D", "t4": "E F G", "j1": "R", "j2": "S", "j3": "T"}

    def lines(self, **more) -> list[str]:
        rule = lambda tag, names, n: f"#Show # %D3 $type->{tag} !look\n#\tBaseType == " + " ".join(f'"{x}"' for x in names.split()) + "\n\n"  # noqa: E731
        said = {**self.LISTS, **more}
        text = "".join(rule(f"rr $tier->{t}_top" if t[0] == "t" else f"rr->jewellery $tier->t{t[1]}", names, 0) for t, names in said.items())
        return (text + rule("ut->rare $tier->gear2a", "A", 0) + rule("other $tier->t1", "Z", 0)).splitlines(keepends=True)

    def test_lists_are_found_by_tag_whatever_their_length(self):
        found = build_tiers.tier_lists(self.lines())
        self.assertEqual({t: " ".join(names) for t, (names, _) in found.items()}, self.LISTS)
        self.assertEqual(len(found["t1"][1]), 2)      # the same list in another section is rewritten with it

    def test_a_filter_it_would_misread_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "rules for t4 hold different lists"):
            build_tiers.tier_lists(self.lines() + ["Show # $type->rr $tier->t4_a1\n", "\tBaseType == \"E\"\n"])
        with self.assertRaisesRegex(SystemExit, "holds the bases of t1"):
            build_tiers.tier_lists([x.replace("$tier->t1_top", "$tier->best") for x in self.lines()])

    def test_what_moved_since_a_saved_run(self):
        self.assertEqual(build_tiers.differences({"A": "t1", "B": "t2"}, {"A": "t1", "B": "t3", "C": "t4", "D": ""}), [("B", "t3", "t2"), ("C", "t4", "")])


class Jumps(unittest.TestCase):
    def test_small_steps_are_skipped_and_the_old_base_stays_a_little(self):
        found = lf.jumps([b for b in BOOK if b["class_name"] == "Two Hand Swords"], 1, 60, lf.damage)
        self.assertEqual([(b["name"], a, z) for b, a, z in found], [("Stick", 1, 12), ("Blade", 10, 42), ("Big Blade", 40, 60)])


class Make(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        folder = Path(self.dir.name)
        for level in ("1-REGULAR", "2-SEMI-STRICT", "4-VERY-STRICT"):
            (folder / lf.FILE.format(level)).write_text(NEVERSINK, encoding="utf-8")
        (folder / "own").write_text(OWN, encoding="utf-8")
        self.out = folder / "new.filter"
        self.argv = ["make", "Test", "--endgame", str(folder / "own"), "--neversink", str(folder), "--weapon", "Two Hand Swords:5-70",
                     "--sell", "Bow", "--also", "Twig:20-25", "--chance", "Blade", "-o", str(self.out)]
        old = lf.bases
        lf.bases = lambda: BOOK
        self.addCleanup(setattr, lf, "bases", old)

    def make(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(lf.main(self.argv), 0)
        return lf.read(str(self.out))

    def shown(self, blocks, name, area, rarity="Normal", **more):
        return fr.decide(blocks, lf.item_at(BOOK, name, area, rarity, **more))

    def test_weapons_come_and_go_in_the_owners_currency_look(self):
        blocks = self.make()
        self.assertEqual([self.shown(blocks, "Blade", a)[0] for a in (10, 42)], [True, True])
        self.assertEqual([self.shown(blocks, "Big Blade", a)[0] for a in (39, 40, 70, 71)], [False, True, True, False])
        look = self.shown(blocks, "Blade", 10)[2]
        self.assertEqual((look["SetBackgroundColor"], look["PlayAlertSound"]), ("245 105 90 255", "2 89"))
        self.assertEqual(self.shown(blocks, "Chaos Orb", 30, None, Class="Stackable Currency")[2], look)

    def test_bases_to_sell_show_magic_in_early_maps_only(self):
        blocks = self.make()
        self.assertEqual([self.shown(blocks, "Bow", a, r)[0] for a, r in ((74, "Magic"), (75, "Magic"), (78, "Magic"), (79, "Magic"), (75, "Normal"))],
                         [False, True, True, False, False])

    def test_a_base_asked_for_shows_and_the_weapon_look_beats_the_chance_look(self):
        blocks = self.make()
        self.assertEqual([self.shown(blocks, "Twig", a)[0] for a in (19, 20, 25, 26)], [False, True, True, False])
        self.assertEqual([self.shown(blocks, "Blade", a)[2]["SetFontSize"] for a in (42, 43)], ["42", "45"])

    def test_other_weapons_only_as_salvage(self):
        blocks = self.make()
        self.assertEqual([self.shown(blocks, "Bow", a, r)[0] for a, r in ((20, "Rare"), (46, "Rare"), (15, "Magic"), (16, "Magic"), (20, "Normal"))],
                         [True, False, True, False, False])

    def test_never_writes_over_a_filter_it_did_not_make(self):
        self.out.write_text("Show\n", encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.make()
        self.assertEqual(self.out.read_text(encoding="utf-8"), "Show\n")


if __name__ == "__main__":
    unittest.main()
