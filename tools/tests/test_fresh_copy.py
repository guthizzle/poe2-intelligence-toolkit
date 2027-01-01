#!/usr/bin/env python3
"""Tests for a copy that starts empty: private ledgers, summed-up tree weights, missing modifier weights, tests left out.

  python tools/tests/test_fresh_copy.py
"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import find  # noqa: E402
import ledger  # noqa: E402
import mod_weights  # noqa: E402
import mods  # noqa: E402
import own_data  # noqa: E402
import records  # noqa: E402
import run  # noqa: E402
import tree_weights as tw  # noqa: E402


TOOLS = Path(__file__).resolve().parent.parent
HEAD = ["page", "name", "base", "variant", "corrupted", "divine", "listings", "volume_divine", "change_7d_pct"]


class PrivateLedgers(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.addCleanup(records.forget)  # Windows can't delete an open database
        (self.tmp / "git").mkdir()
        self.enterContext(mock.patch.object(ledger, "DIR", self.tmp / "git"))
        self.enterContext(mock.patch.dict(os.environ, POE2_DATA_DIR=str(self.tmp / "own")))

    def test_a_ledger_not_in_git_is_private_and_its_absence_is_said(self):
        self.assertEqual(ledger.path("verdicts"), self.tmp / "own" / "ledgers" / "verdicts.jsonl")
        self.assertEqual(ledger.rows("verdicts"), [])
        self.assertIn("No verdicts saved yet", ledger.none_yet("verdicts"))
        self.assertNotIn(str(self.tmp), ledger.none_yet("verdicts"), "a private path must not be printed")

    COMBO = {"game_version": "1.0.0c", "build": "made up", "evidence": ["T-0001"], "confidence": "unverified", "by": "test",
             "pieces": ["A", "B"], "claim": "x", "result": "works", "why": "y"}

    def git(self) -> str:
        return (self.tmp / "git" / "combos.jsonl").read_text(encoding="utf-8")

    def test_a_new_combo_stays_out_of_git_and_is_read_with_the_shipped_ones(self):
        (self.tmp / "git" / "combos.jsonl").write_text(json.dumps(self.COMBO | {"id": "C-0004", "date": "2026-12-23"}) + "\n", encoding="utf-8")
        before = self.git()
        new = ledger.add("combos", self.COMBO)
        self.assertEqual(self.git(), before)
        self.assertEqual([r["id"] for r in ledger.rows("combos")], ["C-0004", new["id"]])
        self.assertEqual(ledger.problems(own=True), [])
        self.assertEqual(ledger.none_yet("combos"), "")

    def test_a_shared_combo_loses_the_builds_name_and_counts_once(self):
        (self.tmp / "git" / "combos.jsonl").write_text("", encoding="utf-8")
        new = ledger.add("combos", self.COMBO)["id"]
        with mock.patch.object(ledger, "write_index"):
            ledger.share([new])
            with self.assertRaises(SystemExit):
                ledger.share([new])
        self.assertNotIn("made up", self.git())
        self.assertEqual([r["id"] for r in ledger.rows("combos")], [new])

    def test_a_shared_correction_can_be_reworded_and_yours_keeps_its_build(self):
        row = {"game_version": "1.0.0c", "build": "made up", "evidence": ["T-0001"], "confidence": "likely", "by": "test", "mechanic": "m",
               "skill": "Spark", "pob": 900000, "game": 450000, "unit": "DPS", "basis": "game-text", "status": "known-miss", "correction": "Halve it."}
        new = ledger.add("predictions", row)["id"]
        with mock.patch.object(ledger, "write_index"):
            with self.assertRaises(SystemExit):
                ledger.share([new], {"basis": "a guess"})
            self.assertFalse((self.tmp / "git" / "predictions.jsonl").exists())
            ledger.share([new], {"pob": 2, "game": 1, "unit": "x"})
        shipped, = ledger.rows("predictions", own=False)
        self.assertEqual((shipped["build"], shipped["pob"], shipped["unit"]), ("any", 2, "x"))
        self.assertEqual([(r["id"], r["build"], r["pob"]) for r in ledger.rows("predictions")], [(new, "made up", 900000)])

    def test_verdicts_are_never_shared(self):
        new = ledger.add("verdicts", {"game_version": "1.0.0c", "build": "made up", "evidence": ["T-0001"], "confidence": "confirmed", "by": "test",
                                      "subject": "x", "kind": "build", "verdict": "liked", "tags": ["max-power"], "quote": "x", "lesson": "x", "watch": []})["id"]
        with self.assertRaises(SystemExit):
            ledger.share([new])

    def test_sessions_adding_at_once_lose_nothing_and_share_no_id(self):
        row = {"game_version": "1.0.0c", "build": "made up", "evidence": ["T-0001"], "confidence": "unverified", "by": "test",
               "change": "x", "slot": "ring", "roll": "any", "delta": {"dps_pct": 1}, "price": {"divine": 1, "source": "test"}}
        script = ("import sys, json; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import ledger; ledger.DIR = Path(sys.argv[2])\n"
                  "for _ in range(5): ledger.add('stat-prices', json.loads(sys.argv[3]))")
        args = [sys.executable, "-c", script, str(TOOLS), str(self.tmp / "git"), json.dumps(row)]
        running = [subprocess.Popen(args) for _ in range(6)]
        self.assertEqual([p.wait() for p in running], [0] * 6)
        rows = ledger.rows("stat-prices")
        self.assertEqual((len(rows), len({r["id"] for r in rows})), (30, 30))
        self.assertEqual([p for r in rows for p in ledger.row_problems("stat-prices", {k: v for k, v in r.items() if k != "_line"})], [])
        self.assertEqual(len(list((self.tmp / "own" / "ledgers").iterdir())), 6, "one file per session")


class CombinedWeights(unittest.TestCase):
    CONTEXT = ["asc:titan", "class:warrior", "dmg:physical", "type:attack", "type:melee"]

    def row(self, key, dps, method="add-node", **more):
        return {"game_version": tw.GAME_VERSION, "change_kind": "passive-cluster", "key": key, "name": f"node {key}", "method": method,
                "context": self.CONTEXT, "cost": {"points": 1}, "delta": {"dps_pct": dps, "ehp_pct": 0.0}, "build": "My Build.xml", "date": "2026-12-22", **more}

    def test_same_mean_and_weight_and_no_build(self):
        rows = [self.row("116", 1.0), self.row("116", 4.0), self.row("*", 0.0, "add-node-zero", nodes=["116", "4"])]
        out = tw.combine(rows)
        self.assertEqual([(r["key"], r["runs"], r["delta"]["dps_pct"]) for r in out], [("116", 3, 1.667), ("4", 1, 0.0)])
        self.assertEqual([r["runs"] for r in tw.combine(out)], [3, 1], "summing up again must not lose runs")
        self.assertNotIn("My Build", json.dumps(out))
        self.assertFalse({"build", "date", "build_sha1"} & set(out[0]))

        def mean(source):
            got = tw.Estimator.__new__(tw.Estimator)
            with mock.patch.object(tw, "context_tags", return_value=self.CONTEXT):
                got.__init__({}, source)
            vals = got.node_rows["116"]
            return sum(v[0] for v in vals), sum(v[0] * v[1] for v in vals) / sum(v[0] for v in vals)
        with mock.patch.object(tw.Tree, "_nodes", {}, create=True):
            for a, b in zip(mean(rows), mean(out)):
                self.assertAlmostEqual(a, b, places=2)


class MissingWeights(unittest.TestCase):
    def test_weights_nobody_gave_are_unknown(self):
        row = {"id": "Life1", "text": "+5 to Life", "ilvl": 1, "family": "Life", "generation_type": "prefix", "domain": "item", "pools": ["rings"], "weight_in_pool": {}}
        with mock.patch.object(mod_weights, "COE", Path("no such file")):
            self.assertEqual(mod_weights.coe_weights(), ({}, {}))
            self.assertEqual(mod_weights.weigh("rings", [row]), {"Life1": (None, "unknown")})
            self.assertEqual(mod_weights.weigh("rings", [row | {"weight_in_pool": {"rings": 7}}]), {"Life1": (7, "poe2db")})

    @own_data.needs("client items")
    def test_a_side_without_odds_is_still_listed(self):
        """Its modifiers with a known weight used to vanish, "left out by --floor or --has"."""
        out, rows = io.StringIO(), mods.load("rings")
        for n, m in enumerate(m for m in rows if m["generation_type"] == "suffix"):
            m["weight"] = m["weight"] if n else None
        with mock.patch.object(mods, "load", lambda *_: rows), mock.patch.object(sys, "argv", ["mods.py", "Gold Ring", "resistance", "--side", "suffix"]), \
                contextlib.redirect_stdout(out):
            mods.main()
        self.assertGreater(len([x for x in out.getvalue().splitlines() if x.startswith("suffix")]), 20)


class PrivatePrices(unittest.TestCase):
    """get_item once looked for the snapshot in this checkout, wherever the prices were."""

    def test_get_item_reads_a_snapshot_outside_the_checkout(self):
        sys.path.insert(0, str(mods.ROOT))
        import prices
        from harness import registry
        with tempfile.TemporaryDirectory() as tmp:
            day = Path(tmp) / "2026-12-22T1440"
            day.mkdir()
            (day / "INDEX.md").write_text(f"---\ngame_version: 1.0.0c\n---\n\npoe.ninja economy, {prices.LEAGUE}, captured 2026-12-22T14:40Z\n", encoding="utf-8")
            row = dict.fromkeys(HEAD, "") | {"page": "currency", "name": "Fracturing Orb", "divine": "2.5", "listings": "9"}
            (day / "prices.tsv").write_text("\t".join(HEAD) + "\n" + "\t".join(row[h] for h in HEAD) + "\n", encoding="utf-8")
            with mock.patch.object(prices, "PRICES", Path(tmp)):
                out = registry.run("get_item", {"name": "Fracturing Orb"}, log=False)
        self.assertEqual(out["status"], "ok", out["error"])
        self.assertEqual(out["data"]["price"]["divine"], 2.5)
        self.assertNotIn(tmp, json.dumps(out), "a private path must not be shown")


class LeftOut(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.object(own_data, "left_out", []))
        self.enterContext(mock.patch.dict(own_data.HAVE, {"prices": lambda: False, "records": lambda: True}))
        self.enterContext(mock.patch.dict(os.environ))
        os.environ.pop("POE2_ALL_TESTS", None)

    def test_only_what_lacks_its_data_is_left_out_and_named(self):
        def test_a():
            pass

        class Both:
            def test_b(self): ...
            def test_c(self): ...
        self.assertIs(own_data.needs("records")(test_a), test_a)
        self.assertEqual(own_data.left_out, [])
        self.assertIsNone(own_data.needs("prices", "records")(Both))
        self.assertEqual(len(own_data.left_out), 2)
        self.assertEqual(run.LEFT_OUT.findall("\n".join(own_data.left_out)), ["prices", "prices"])

    def test_all_data_leaves_nothing_out(self):
        os.environ["POE2_ALL_TESTS"] = "1"
        self.assertFalse(own_data.leave_out("x", "prices"))

    def test_a_suite_with_every_test_left_out_still_fails(self):
        self.assertEqual(run.judge("unittest", 0, "Ran 0 tests in 0.000s\n\nOK\nLEFT OUT a (needs prices)\n")[1], "ran no tests")

    def test_the_tests_see_no_open_job(self):
        """A blind job open in this copy hid pages that the search tests look for."""
        with tempfile.TemporaryDirectory() as folder:
            (probe := Path(folder) / "probe.py").write_text(
                f"import sys, unittest\nsys.path.insert(0, {str(run.ROOT / 'tools')!r})\nimport jobs, runlog\n"
                "class T(unittest.TestCase):\n    def test_it(self):\n        self.assertFalse(runlog.CURRENT.exists())\n"
                "        self.assertIsNone(jobs.current())\nunittest.main()\n", encoding="utf-8")
            self.assertEqual(run.run(("probe", "quick", "unittest", str(probe)))[:2], (1, ""))


class Search(unittest.TestCase):
    def test_empty_ledgers_are_not_missing_data(self):
        """Else a copy without verdicts could never say that something isn't in the library."""
        with mock.patch.object(records, "rows", return_value=[]):
            self.assertEqual(find.missing_data(), "")


if __name__ == "__main__":
    unittest.main()
