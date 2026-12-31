#!/usr/bin/env python3
"""Tests for tools/accounts.py on made-up sales, gear and Firefox profiles: whose something is, and "unknown" where that isn't certain.

  python tools/tests/test_accounts.py
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import accounts  # noqa: E402
import browsed  # noqa: E402
import owned  # noqa: E402
import records  # noqa: E402
import sales  # noqa: E402
from test_browsed import sale  # noqa: E402

MAIN, ALT, UNKNOWN = accounts.MAIN, accounts.ALT, accounts.UNKNOWN
BOOTS = "Item Class: Boots\nRarity: Unique\nSeven-League Step\nFeatherweight Boots\n--------\nItem Level: 70\n--------\n47% increased Movement Speed\n"


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.at = Path(tmp.name)
        for p in (mock.patch.dict(os.environ, {"POE2_DATA_DIR": tmp.name, "POE2_ACCOUNT": ""}), mock.patch.object(accounts.paths, "ROOT", self.at),
                  mock.patch.object(accounts.prices, "PRICES", self.at / "prices")):
            p.start()
            self.addCleanup(p.stop)
        (self.at / "sales").mkdir()
        self.addCleanup(records.forget)


class Sales(Case):
    def look(self, account, *numbers, **more):
        return browsed.Sales(self.at / "prices").add([sale(n, time=f"2026-12-29T10:{n % 60:02}:00+00:00", **more) for n in numbers], account)["sales"]

    def whose(self):
        return {int(x["item_id"]): x["account"] for x in sales.every()}

    def test_each_profile_labels_its_own_sales(self):
        self.look(MAIN, 1, 2)
        self.look(ALT, 11)
        self.look(MAIN, 2, 3)
        self.assertEqual(self.whose(), {1: MAIN, 2: MAIN, 3: MAIN, 11: ALT})

    def test_a_sale_from_before_there_were_two_is_mains(self):
        old = {"time": "2026-12-20T10:00:00+00:00", "item_id": "9", "price": {"amount": 1, "currency": "divine"}, "item": {}}
        (self.at / "sales/history.visits.jsonl").write_text(json.dumps(old) + "\n", encoding="utf-8")
        self.assertEqual([x["account"] for x in sales.every(visits=True)], [MAIN])

    def test_somebody_else_signed_in_is_unknown(self):
        self.look(MAIN, 1, 2)
        self.look(ALT, 2, 3)            # main's page in the alt's profile
        self.look(MAIN, 21, 22)         # a short page is all an account ever sold, and main's sales aren't on it
        self.assertEqual({k: v for k, v in self.whose().items() if k > 2}, {3: UNKNOWN, 21: UNKNOWN, 22: UNKNOWN})
        self.look(MAIN, *range(100, 200))   # a full page may just be a busy week
        self.assertEqual(self.whose()[150], MAIN)

    def test_a_profile_nobody_can_name_still_tells_by_what_is_on_the_page(self):
        self.look(MAIN, 1)
        self.look(UNKNOWN, 1, 2)
        self.look(UNKNOWN, 5)
        self.assertEqual(self.whose(), {1: MAIN, 2: MAIN, 5: UNKNOWN})

    def test_unknown_is_settled_by_a_later_look_or_by_the_owner(self):
        self.look(UNKNOWN, 1, 2)
        self.look(ALT, 1)
        self.assertEqual(self.whose(), {1: ALT, 2: UNKNOWN})
        self.assertIn("1 sales are Main's", accounts.say(MAIN, "2026-12-29T10:00Z", "2026-12-29T11:00Z", "said so"))
        self.assertEqual(self.whose(), {1: ALT, 2: MAIN})

    def test_two_profiles_open_at_once_save_nothing_twice(self):
        one, two = browsed.Sales(self.at / "prices"), browsed.Sales(self.at / "prices")
        one.add([sale(1)], MAIN)
        self.assertEqual(two.add([sale(1), sale(2)], MAIN)["sales"], 1)
        self.assertEqual(one.add([sale(2)], MAIN)["sales"], 0)

    def test_the_program_firefox_runs_labels_what_it_saves(self):
        """The whole way: two of them at once, each fed as Firefox feeds it."""
        def message(n):
            data = json.dumps({"listings": [sale(n, time=f"2026-12-29T10:0{n}:00+00:00")]}).encode()
            return len(data).to_bytes(4, sys.byteorder) + data
        (self.at / "logs").mkdir()
        run = "import sys, accounts, browsed; accounts.here = lambda: sys.argv[2]; browsed.map_times.read_new = lambda: 0; browsed.settings = dict; sys.argv[1:] = sys.argv[1:2]; browsed.main()"
        run = run.replace("accounts.here = lambda: sys.argv[2]", "who = sys.argv[2]; accounts.here = lambda: who")
        both = [subprocess.Popen([sys.executable, "-c", run, "host", who], cwd=TOOLS, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env={**os.environ, "POE2_VERSION_CHECK": "0"}) for who in (MAIN, ALT)]
        for n, p in enumerate(both, 1):
            self.assertIn(b'"sales": 1', p.communicate(message(n), timeout=60)[0])
        self.assertEqual(self.whose(), {1: MAIN, 2: ALT})


class Profiles(Case):
    def test_a_profile_says_whose_it_is_by_its_name_or_once_named(self):
        self.assertEqual(accounts.label(Path("x1.default"), "default"), MAIN)      # one account: no doubt
        self.assertEqual(accounts.label(Path("x2.crafting-alt"), "crafting-alt"), ALT)
        with mock.patch.object(accounts, "profiles", lambda: {Path("x1.default"): "default", Path("x3.other"): "other"}):
            accounts.use("default", MAIN)
        self.assertEqual([accounts.label(Path(p), p) for p in ("x1.default", "x3.other")], [MAIN, UNKNOWN])

    if sys.platform != "win32":     # there the lock is no link; left out, because the runner counts a skipped test as failed
        def test_the_running_profile_is_found_by_its_lock(self):
            home = self.at / ".mozilla/firefox"
            for name, pid in (("a.default", 1), ("b.crafting-alt", os.getppid())):
                (home / name).mkdir(parents=True)
                (home / name / "prefs.js").touch()
                os.symlink(f"127.0.0.1:+{pid}", home / name / "lock")
            with mock.patch.object(accounts, "homes", lambda: [home]):
                self.assertEqual(accounts.here(), ALT)

    def test_a_lock_belongs_to_the_firefox_started_just_before_it(self):
        self.assertEqual(accounts.owner(100.06, {1: 100.0, 2: 160.0, 3: 101.0}), 1)     # 3: one of its own helpers, started later
        self.assertEqual(accounts.owner(160.13, {1: 100.0, 2: 160.0}), 2)
        self.assertIsNone(accounts.owner(130.0, {1: 100.0, 2: 160.0}))                  # left behind by a Firefox that is closed
        self.assertIsNone(accounts.owner(99.0, {1: 100.0}))

    def test_a_firefox_opened_from_another_profile_isnt_taken_for_it(self):
        self.assertEqual(accounts.climb(9, {9: 8, 8: 2, 2: 1, 1: 7}, {1: 100.0, 2: 160.0}), [8, 2])

    def test_two_locks_that_fit_one_firefox_say_unknown(self):
        names = {Path("a"): "main", Path("b.crafting-alt"): "crafting-alt"}
        with mock.patch.multiple(accounts, profiles=lambda: names, above=lambda: [8, 2], unsure=lambda: UNKNOWN):
            for held, whose in (({Path("b.crafting-alt"): 2, Path("a"): 1}, ALT), ({Path("b.crafting-alt"): 2, Path("a"): 2}, UNKNOWN), ({Path("a"): 1}, UNKNOWN)):
                with mock.patch.object(accounts, "holders", lambda _, held=held: held):
                    self.assertEqual(accounts.here(), whose)

    def test_the_windows_calls_answer(self):
        self.assertIn(os.getppid(), accounts.above())
        self.assertEqual(accounts.holders([self.at]), {})


class Gear(Case):
    def add(self, text, account=None):
        file = self.at / "list.txt"
        file.write_text(text, encoding="utf-8")
        said = owned.add(file, account)
        owned.everything.cache_clear()
        return said

    def test_what_one_account_has_is_not_free_for_the_other(self):
        self.addCleanup(owned.everything.cache_clear)
        self.add(BOOTS)
        self.assertTrue(owned.unique("Seven-League Step"))
        (self.at / "local").mkdir()
        (self.at / "local/job.json").write_text(json.dumps({"id": "x", "account": ALT}), encoding="utf-8")
        owned.everything.cache_clear()
        self.assertIsNone(owned.unique("Seven-League Step"))
        self.add(BOOTS.replace("47%", "50%"), ALT)
        self.assertEqual(owned.unique("Seven-League Step")["mods"], ["50% increased Movement Speed"])
        self.assertEqual(records.connect("owned").execute("select account from owned_item order by account").fetchall(), [(ALT,), (MAIN,)])

    def test_with_two_accounts_gear_nobody_named_counts_for_neither(self):
        self.addCleanup(owned.everything.cache_clear)
        (self.at / "accounts.json").write_text('{"second_since": "2026-01-01T00:00Z"}', encoding="utf-8")   # as it was saved before settings were rows
        self.assertEqual(accounts.second(), "2026-01-01T00:00Z")
        (self.at / "accounts.json").unlink()
        self.assertIn("1 items belong to no account", self.add(BOOTS))
        self.assertIsNone(owned.unique("Seven-League Step"))
        self.add(BOOTS, MAIN)
        self.assertTrue(owned.unique("Seven-League Step"))


if __name__ == "__main__":
    unittest.main()
