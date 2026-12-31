#!/usr/bin/env python3
"""get_item and filter_uniques against the real files, with damaged copies where the point is what happens then.
Run: python harness/tests/test_items.py"""
from __future__ import annotations

import contextlib
import datetime as dt
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "tests")]
from harness import core, registry  # noqa: E402
from harness.components import items  # noqa: E402
import db  # noqa: E402  (tools/ is on the path once core is imported)
import find  # noqa: E402
import game_index  # noqa: E402
import obtainable  # noqa: E402
import prices  # noqa: E402
from own_data import needs  # noqa: E402

RealBook = prices.Book
RealIndex = find.Index
ONE_INDEX = mock.patch.object(find, "Index", return_value=RealIndex())  # building it for every call takes most of a minute


def setUpModule():
    ONE_INDEX.start()


def tearDownModule():
    ONE_INDEX.stop()


def item(name, **args):
    return registry.run("get_item", {"name": name, **args}, log=False)


def uniques(**args):
    return registry.run("filter_uniques", args, log=False)


def codes(out):
    return {w["code"] for w in out["warnings"]}


def book_at(text):
    """Prices as they were known then, so a test doesn't depend on the day."""
    return mock.patch.object(prices, "Book", lambda: RealBook(prices.when(text)))


class Names(unittest.TestCase):
    @needs("prices")
    def test_case_accents_and_apostrophes_do_not_matter(self):
        for name in ("Morrigan's Insight", "Mórrigan's Insight", "morrigans insight", "MÓRRIGAN’S INSIGHT"):
            with self.subTest(name=name):
                out = item(name)
                self.assertEqual((out["status"], out["data"]["name"]), ("ok", "Morrigan's Insight"))
                self.assertEqual(out["data"]["price"]["key"], "lineage-support-gems/Mórrigan's Insight")

    @needs("client items")
    def test_one_name_two_kinds_is_ambiguous_until_told(self):
        out = item("Requiem")
        self.assertEqual((out["status"], set(out["error"]["choices"])), ("ambiguous", {"Requiem (gem)", "Requiem (unique)"}))
        self.assertEqual(item("Requiem", kind="unique")["data"]["kind"], "unique")
        self.assertEqual(item("Requiem (gem)")["data"]["kind"], "gem", "a choice must work as it is given")

    def test_same_kind_twice_takes_the_real_gem_and_lists_the_other(self):
        out = item("Spark")
        self.assertEqual(out["sources"][0]["ref"], "gem/spark")
        self.assertEqual(out["data"]["also"], ["gem/spark-uniqueearthboundtriggeredspark"])
        self.assertIn("partial_data", codes(out))

    def test_shared_base_name_takes_the_highest_level(self):
        out = item("Ascetic Garb")
        self.assertEqual((out["data"]["drop_level"], len(out["data"]["also"])), (51, 1))

    def test_a_rune_is_not_ambiguous_with_its_own_base_row(self):
        self.assertEqual(item("Iron Rune")["data"]["kind"], "rune")

    def test_part_of_a_name(self):
        self.assertIn("Doedre's Undoing (gem)", item("doedre")["error"]["choices"])
        out = item("tiara")
        self.assertEqual(out["error"]["choices"][0], "Ancestral Tiara (base)")
        self.assertFalse(any("Rune" in c for c in out["error"]["choices"]))

    @needs("client items")
    def test_typo_and_old_name(self):
        self.assertEqual(item("mageblod")["error"]["choices"], ["Mageblood (unique)"])
        self.assertEqual(item("Infernoclasp")["data"]["name"], "Molten Tenet")

    def test_wrong_kind_says_what_it_is(self):
        out = item("Mageblood", kind="gem")
        self.assertEqual((out["status"], out["error"]["choices"]), ("not_found", ["Mageblood (unique)"]))

    @needs("client items")
    def test_every_retry_answers(self):
        for name in ("doedre", "Requiem", "tiara"):
            retry = item(name)["error"]["retry"]
            self.assertEqual(registry.run(retry["tool"], retry["args"], log=False)["status"], "ok")


class Facts(unittest.TestCase):
    def test_unique_text_is_the_datasets(self):
        out = item("The Flame of Hope")
        row = next(u for u in find.facts(find.UNIQUES) if u["name"] == "The Flame of Hope")
        self.assertEqual((out["data"]["implicit"], out["data"]["explicit"]), (row["implicit"], row["explicit"]))
        self.assertEqual(out["sources"][0]["confidence"], "game-data")

    @needs("client items")
    def test_name_only_unique_says_so(self):
        self.assertIn("partial_data", codes(item("Graveturn Bell")))
        self.assertEqual(item("The River")["data"]["name"], "Viper's Pledge", "the notes' name for it finds the item itself")

    @needs("client items")
    def test_official_notes_beat_the_listed_mods(self):
        out = item("Molten Tenet")
        self.assertTrue(out["data"]["patch_notes_1_0"])
        self.assertTrue(any("official notes" in w["text"] for w in out["warnings"]))


class Existence(unittest.TestCase):
    def setUp(self):
        obtainable.uniques.cache_clear()
        self.addCleanup(obtainable.uniques.cache_clear)
        self.pob = Path(self.enterContext(tempfile.TemporaryDirectory()))

    @needs("client items")
    def test_without_pob_removal_is_not_checked(self):
        with mock.patch.object(obtainable, "POB", self.pob):
            out = item("Graveturn Bell")
        self.assertEqual(out["data"]["obtainable"]["status"], "not checked")
        self.assertIn("pob_unavailable", codes(out))

    def test_with_pob(self):
        (self.pob / "Data" / "Uniques").mkdir(parents=True)
        (self.pob / "Data" / "Uniques" / "belt.lua").write_text("[[\nMageblood\nHeavy Belt\nSource: No longer obtainable\n]]", encoding="utf-8")
        with mock.patch.object(obtainable, "POB", self.pob):
            gone, there = item("Mageblood"), item("Indigon")
        self.assertEqual(gone["data"]["obtainable"]["status"], "no")
        self.assertIn("not_obtainable", codes(gone))
        self.assertEqual(there["data"]["obtainable"]["status"], "listed")
        self.assertIn("listed_is_not_obtainable", codes(there))

    def test_gems_and_bases(self):
        gone = next(r for r in obtainable.gem_rows() if r["notes_1_0"] == "unobtainable")
        for name, state in ((gone["name"], "no"), ("Stout Crossbow", "no"), ("Ambush", "unconfirmed"), ("Contagion", "listed")):
            with self.subTest(name=name):
                self.assertEqual(item(name)["data"]["obtainable"]["status"], state)


@needs("prices")
class Prices(unittest.TestCase):
    def test_every_version_of_a_unique_is_shown(self):
        with book_at("2026-12-22T15:00"):
            out = item("Indigon")
        price = out["data"]["price"]
        self.assertEqual((price["divine"], price["base"], price["at"]), (0.00329, "Magus Tiara", "2026-12-22T14:40Z"))
        self.assertEqual([(v["base"], v["divine"]) for v in price["versions"]], [("Magus Tiara", 0.00329), ("Runemastered Magus Tiara", 1.0)])
        text = next(w["text"] for w in out["warnings"] if w["code"] == "any_roll_price")
        self.assertIn("2 versions", text)

    def test_number_is_the_price_tools(self):
        for name, key in (("Fracturing Orb", "currency/Fracturing Orb"), ("Mageblood", "unique-accessories/Mageblood")):
            self.assertEqual(item(name)["data"]["price"]["divine"], RealBook().price(key))

    def test_a_gem_never_gets_the_price_of_a_unique_with_its_name(self):
        self.assertIsNone(item("Briarpatch", kind="gem")["data"]["price"])
        self.assertIsNotNone(item("Briarpatch", kind="unique")["data"]["price"])

    def test_freshness_edges(self):
        for at, fresh, code in (("2026-12-23T02:40", "fresh", None), ("2026-12-23T02:41", "old", "price_old"),
                                ("2026-12-23T14:40", "old", "price_old"), ("2026-12-23T14:41", "too-old", "price_too_old")):
            # Leave out snapshots saved after this test was written.
            book = RealBook(prices.when("2026-12-22T15:00"))
            book.as_of = prices.when(at)
            with self.subTest(at=at), mock.patch.object(prices, "Book", lambda: book):
                out = item("Fracturing Orb")
                self.assertEqual(out["data"]["price"]["freshness"], fresh)
                self.assertEqual(codes(out) & {"price_old", "price_too_old"}, {code} - {None})

    def test_unreadable_prices_cost_only_the_price(self):
        for error in (SystemExit("INDEX.md does not say when"), FileNotFoundError("x"), ValueError("1.2x")):
            with self.subTest(error=repr(error)), mock.patch.object(prices, "Book", side_effect=error):
                out = item("Contagion")
                self.assertEqual((out["status"], out["data"]["price"]), ("ok", None))
                self.assertIn("source_unavailable", codes(out))
                self.assertEqual(item("Fracturing Orb")["status"], "unavailable")


class MissingData(unittest.TestCase):
    def test_a_missing_file_is_never_not_found(self):
        with tempfile.TemporaryDirectory() as empty, mock.patch.object(find, "ROOT", Path(empty)), mock.patch.object(game_index, "ROOT", Path(empty)), \
                mock.patch.object(find, "Index", RealIndex):
            for name in ("Mageblood", "Contagion", "zzzqqqxxx"):
                out = item(name)
                self.assertEqual(out["status"], "unavailable", name)
                self.assertIn("source_unavailable", codes(out))
            self.assertEqual(uniques(mechanics=["minion"])["status"], "unavailable")

    def test_tables_from_path_of_building_alone_never_say_an_item_does_not_exist(self):
        with mock.patch.object(items, "short_tables", return_value="They lack some."):
            self.assertEqual(item("zzzqqqxxx")["status"], "unavailable")
            self.assertEqual(item("Magebloood")["status"], "not_found")  # a likely spelling was offered instead
            self.assertIn("More uniques may fit", str(uniques(mechanics=["minion"])["warnings"]))

    def test_which_tables_are_short(self):
        for built, short in ((["pob-poe2-old@1", "pob-poe2@2"], True), (["pob-poe2@2", "raw/x.jsonl"], False)):
            with contextlib.closing(sqlite3.connect(":memory:")) as con, mock.patch.object(db, "game", return_value=con):
                con.execute("create table source (name, dataset)")
                self.assertEqual(items.short_tables(), "")
                con.executemany("insert into source values (?, 'uniques')", [(b,) for b in built])
                self.assertEqual(bool(items.short_tables()), short)


class Filter(unittest.TestCase):
    CASES = [({"build": "chayula poison build", "new_in_1_0": True}, ["--new", "--for", "chayula poison build"]),
             ({"mechanics": ["minion"], "slot": "helmet", "max_level": 60}, ["--mech", "minion", "--slot", "helmet", "--max-level", "60"]),
             ({"mechanics": ["poison", "chaos"]}, ["--mech", "poison,chaos"]),
             ({"text": "culling strike"}, ["--text", "culling strike"])]

    def test_same_names_in_the_same_order_as_the_command(self):
        for args, flags in self.CASES:
            with self.subTest(args=args):
                got, call = [], {"tool": "filter_uniques", "args": {**args, "limit": 40}}
                while call:
                    out = registry.run(call["tool"], call["args"], log=False)
                    got += [u["name"] for u in out["data"]["uniques"]]
                    call = (out["more"] or {}).get("next")
                r = subprocess.run([sys.executable, str(core.ROOT / "tools" / "find.py"), "--uniques", "--all", *flags],
                                   capture_output=True, text=True, encoding="utf-8")
                want = [line[2:].rsplit(" (", 1)[0] for line in r.stdout.splitlines() if line.startswith("- ")]
                self.assertTrue(want)
                self.assertEqual(got, want)
                self.assertEqual(out["data"]["total"], len(want))

    @needs("client items")
    def test_unjudged_names_are_always_passed_on(self):
        for args in ({"mechanics": ["poison"], "new_in_1_0": True}, {"text": "no modifier says this", "new_in_1_0": True}):
            out = uniques(**args)
            self.assertEqual(out["status"], "ok")
            self.assertLessEqual({"Requiem", "Graveturn Bell"}, set(out["data"]["cannot_judge"]))
            self.assertIn("partial_data", codes(out))

    def test_bad_filters(self):
        out = uniques(mechanics=["nope"])
        self.assertEqual((out["status"], out["error"]["code"]), ("invalid", "unknown_value"))
        self.assertGreater(len(out["error"]["choices"]), 50)
        self.assertEqual(uniques(build="hello there")["status"], "invalid")
        self.assertEqual(uniques()["status"], "invalid")
        self.assertEqual(uniques(slot="Helmet")["status"], "invalid")

    def test_mechanic_spelling(self):
        self.assertEqual(uniques(mechanics=["Energy Shield"])["data"]["filters"]["mechanics"], ["energy-shield"])

    @needs("client items")
    def test_slots_are_the_datasets(self):
        self.assertEqual({u["slot"] for u in find.facts(find.UNIQUES)}, set(items.SLOTS))

    def test_short_answer_says_what_is_left(self):
        out = uniques(slot="weapon", limit=40)
        self.assertLessEqual(core.size(out), core.BUDGET)
        self.assertEqual(out["more"]["next"]["args"]["offset"], len(out["data"]["uniques"]))


class ToolsUsed(unittest.TestCase):
    def test_find_still_has_what_is_used_here(self):
        self.assertEqual(RealIndex.COLS, "kind, ref, title, head, body, path, line, label")


if __name__ == "__main__":
    unittest.main()
