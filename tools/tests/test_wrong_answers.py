#!/usr/bin/env python3
"""Tests for small wrong answers that were fixed once: zero-value gem lines, backwards ranges, "nothing matches",
built-in item quality, items worn twice.

  python tools/tests/test_wrong_answers.py
"""
import argparse
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import affix_check  # noqa: E402
import build_feel  # noqa: E402
import gem_catalogue as gems  # noqa: E402
import item_catalogue_build as items  # noqa: E402
import mods  # noqa: E402
import obtainable  # noqa: E402
import shopping_list  # noqa: E402
import support_check  # noqa: E402


def mod(text, side="suffix", ilvl=1):
    return {"text": text, "generation_type": side, "ilvl": ilvl}


class GemLines(unittest.TestCase):
    def lines(self, stats):
        desc = gems.Describer(None, Path("made-up"))
        desc.cache["skill_stat_descriptions"] = {
            "charges": 1, "low": 2, "high": 2,
            1: {"stats": ["charges"], 1: [{"text": "Grants {0} Frenzy Charges", "limit": [["#", "#"]]}]},
            2: {"stats": ["low", "high"], 1: [{"text": "Deals {0} to {1} Damage", "limit": [["#", "#"], ["#", "#"]]}]}}
        return desc.describe(stats, "skill_stat_descriptions")

    def test_a_stat_without_a_value_gives_no_line(self):
        self.assertEqual(self.lines({"charges": 0}), [])
        self.assertEqual(self.lines({"low": 0, "high": 0}), [])

    def test_a_stat_with_a_value_still_does(self):
        self.assertEqual(self.lines({"charges": 3}), ["Grants 3 Frenzy Charges"])
        self.assertEqual(self.lines({"low": 0, "high": 9}), ["Deals 0 to 9 Damage"])

    def test_an_unknown_lineage_level_says_what_the_others_need(self):
        with mock.patch.object(gems, "lineage_levels", lambda: {"A": "65", "B": "65", "C": "25", "D": "unknown"}):
            self.assertEqual(gems.lineage_requirement("unknown"), "unknown (treat as 65: 2 of the other 3 are)")
            self.assertEqual(gems.lineage_requirement("25"), "25")


class Ranges(unittest.TestCase):
    def test_ranges_read_low_to_high(self):
        for given, wanted in (("(22-14)% reduced Penalty", "(14-22)% reduced Penalty"),
                              ("(2.5-1.5) seconds", "(1.5-2.5) seconds"),
                              ("-(10-5)% to Resistances", "-(5-10)% to Resistances"),
                              ("(10--10)% increased", "(-10-10)% increased"),
                              ("(14-22)% increased", "(14-22)% increased")):
            self.assertEqual(items.clean(given), wanted)


class NothingMatches(unittest.TestCase):
    pools = {"item": [mod("10% increased Rarity", "prefix", 30)], "corrupted": [mod("Leech 3% Life", "corrupted")],
             "desecrated": [mod("5% increased Rarity", "suffix")], "conquerors": []}

    def ask(self, text, **given):
        a = argparse.Namespace(**{"text": text, "side": None, "source": "item", "ilvl": 82} | given)
        with mock.patch.object(mods, "load", lambda pool, source="item": self.pools[source]):
            return "\n".join(mods.nothing("Made-up Amulet", "amulets", self.pools[a.source], a))

    def test_names_the_other_source_and_its_command(self):
        self.assertIn('1 corrupted: python tools/mods.py "Made-up Amulet" "leech" --source corrupted', self.ask("leech"))

    def test_a_side_does_not_hide_corrupted_mods(self):
        self.assertIn("1 corrupted", self.ask("leech", side="prefix"))
        self.assertNotIn("desecrated", self.ask("rarity", side="prefix", ilvl=1))

    def test_says_when_the_item_level_hid_them(self):
        self.assertIn("--ilvl 30", self.ask("rarity", ilvl=1))

    def test_nothing_anywhere_says_only_that(self):
        self.assertEqual(self.ask("zzz"), "no item mod matches\n" + mods.toolkit.DECIDE)


class PatchedWeights(unittest.TestCase):
    """1.0.1 made some modifiers more frequent and added two to sceptres, while the sites still showed the old weights."""
    def test_a_weight_the_notes_changed_is_changed_once_and_says_so(self):
        for (pool, family), (old, times) in mods.mod_weights.PATCHED.items():
            for m in (m for m in mods.load(pool) if m["family"] == family and m["weight"] is not None):
                self.assertEqual((m["weight"], m["weight_source"].endswith("x notes")), (old * times, True), m["id"])

    def test_a_new_modifier_without_a_weight_does_not_hide_the_others_odds(self):
        for m in (m for m in mods.load("sceptres") if m["family"] in mods.mod_weights.NEW):
            self.assertEqual(m["weight"] is None, not any(o["weight"] for o in mods.load("sceptres")))


class BuiltInQuality(unittest.TestCase):
    def fails(self, base, implicit):
        """What is wrong with a ring at 40% catalyst quality that already holds three prefixes."""
        raw = "\n".join(["Rarity: RARE", "Made-up Coil", base, "CatalystQuality: 40", "Implicits: 1", implicit,
                         "+150 to maximum Mana", "+100 to maximum Life", "+100 to Evasion Rating"])
        return [what for level, what in affix_check.check_item(raw) if level == "FAIL"]

    def test_a_breach_ring_pays_no_prefix_for_its_own_quality(self):
        self.assertEqual(self.fails("Breach Ring", "+20% to Maximum Quality"), [])

    def test_another_ring_still_does(self):
        self.assertTrue(any("4 prefixes" in x for x in self.fails("Sapphire Ring", "+25% to Cold Resistance")))


class WornTwice(unittest.TestCase):
    def test_an_item_worn_again_later_does_not_crash_the_level_checks(self):
        slot = next(s for s in shopping_list.SOCKETS if s in shopping_list.GEAR)
        entries = [{"slot": slot, "windows": [(5, 9), (20, 30)]}, {"slot": slot, "windows": []}]
        checks = shopping_list.Checks(None, [{"level": 30, "start": 1}], entries, {1: 1})
        self.assertEqual((checks.points[0], checks.points[-1]), ((0, 5), (0, 30)))


class EasyToMisjudge(unittest.TestCase):
    """obtainable.py: an item can exist and still be the wrong one to build around (Prism of Belief +3, 2026-12-23)."""

    def looked_at(self, *items: str) -> dict:
        import obtainable
        import prices
        book = prices.Book.__new__(prices.Book)
        t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        book.used = {}
        book.rows = {"prism of belief +3 comet": {"key": "Prism of Belief +3 Comet", "time": t, "status": "listed", "asks": ["200d", "240d"]},
                     "unique-jewels/prism of belief": {"key": "unique-jewels/Prism of Belief", "time": t, "divine": 0.003},
                     "unique-armours/cheap robe": {"key": "unique-armours/Cheap Robe", "time": t, "divine": 2.0}}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "b.xml"
            path.write_text("<P><Items>" + "".join(f'<Item id="{n}">{x}</Item>' for n, x in enumerate(items, 1)) + '<ItemSet title="Endgame">'
                            + "".join(f'<Slot name="{n}" itemId="{n}"/>' for n in range(1, len(items) + 1)) + "</ItemSet></Items></P>", encoding="utf-8")
            return obtainable.cautions(path, book)

    def test_an_item_for_one_skill_is_priced_by_its_roll(self):
        got = self.looked_at("Rarity: UNIQUE\nPrism of Belief\nDiamond\nImplicits: 0\n{range:1}+3 to Level of all Comet Skills")
        said = " / ".join(why for _, why in got)
        self.assertIn("works for Comet only", said)
        self.assertIn("costs about 240 divines", said)

    def test_a_line_that_names_no_skill_is_pointed_out_and_other_items_are_not(self):
        self.assertIn("name the skill", " ".join(w for _, w in self.looked_at("Rarity: UNIQUE\nPrism of Belief\nDiamond\n+3 to Level of all Skills")))
        self.assertEqual(self.looked_at("Rarity: UNIQUE\nCheap Robe\nSilk Robe\n+1 to Level of all Skills",
                                        "Rarity: RARE\nX\nAmulet\n+3 to Level of all Minion Skills"), {})


class Gallery(unittest.TestCase):
    """build_view.py asks PoB again only about a build that changed."""

    def test_only_a_changed_build_is_read_again(self):
        import build_view as bv
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict("os.environ", {"POE2_DATA_DIR": tmp}), \
                mock.patch.object(bv, "ask_pob", side_effect=lambda entry, path: [(path.read_text(), {"dps": 1}, {}, None)]) as asked:
            one, two = Path(tmp) / "one.xml", Path(tmp) / "two.xml"
            one.write_text("a")
            two.write_text("b")
            both = lambda: [bv.read_file({"path": str(p)}, Path(tmp)) for p in (one, two)]  # noqa: E731
            first = both()
            self.assertEqual((both(), asked.call_count), (first, 2))
            two.write_text("c")
            again = both()
            self.assertEqual((again[0], again[1][0][0], asked.call_count), (first[0], "c", 3))
            for kept in (Path(tmp) / "build-views").iterdir():
                kept.write_bytes(b"cut short")
            self.assertEqual((both(), asked.call_count), (again, 5))


class Names(unittest.TestCase):
    def test_a_name_without_a_build_file(self):
        self.assertEqual([(k, lv) for k, _, lv, _ in obtainable.check_name("comet")], [("gem", "OK")])
        gone = next(r["name"] for r in obtainable.gem_rows() if obtainable.gem_gone(r))
        self.assertIn("FAIL", [lv for _, _, lv, _ in obtainable.check_name(gone)])
        self.assertEqual(obtainable.check_name("No Such Thing"), [])
        r = subprocess.run([sys.executable, str(Path(obtainable.__file__)), "Comett"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual((r.returncode, "Close: Comet" in r.stdout, "Traceback" in r.stderr), (1, True, False), r.stdout + r.stderr)

    def test_notables_only_one_ascendancy_can_have(self):
        plain, oracle = set(obtainable.allowed("notables")), set(obtainable.allowed("notables", ascendancy="Oracle"))
        self.assertNotIn("Hidden Forms", plain)
        self.assertIn("Hidden Forms", oracle)
        self.assertEqual(plain - oracle, set())
        self.assertIn("Thaumaturgic Generator", plain)
        with self.assertRaises(ValueError):
            obtainable.allowed("notables", ascendancy="Orcle")


class Gems(unittest.TestCase):
    def test_a_support_that_ignores_what_the_minions_do(self):
        support = {"excludeSkillTypes": ["Attack"], "ignoreMinionTypes": True}
        skill = {"skillTypes": {"Minion"}, "minionSkillTypes": {"Attack"}}
        self.assertTrue(support_check.can_support(support, skill))
        self.assertFalse(support_check.can_support({**support, "ignoreMinionTypes": None}, skill))
        self.assertTrue(support_check.types("ignoreMinionTypes = true,").get("ignoreMinionTypes"))

    def test_a_ticked_explosion_without_a_name_counts_for_full_dps(self):
        group = ET.fromstring('<Skill enabled="true" includeInFullDPS="true"><Gem enabled="true" nameSpec="" skillId="ExplodeShadowIllusionPlayer"/></Skill>')
        self.assertEqual(build_feel.full_dps(group, build_feel.gem_table()), (True, ["Explode Shadow Illusion"]))


if __name__ == "__main__":
    unittest.main()
