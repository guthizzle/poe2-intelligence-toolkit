#!/usr/bin/env python3
"""Tests for harness/core.py on made-up tools. Run: python harness/tests/test_core.py"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from harness import core  # noqa: E402
from harness.core import Answer, Problem, Tool, source  # noqa: E402

KEYS = {"v", "tool", "status", "tracked_version", "data", "trust", "sources", "warnings", "more", "error"}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["name"], "properties": {
    "name": {"type": "string", "description": "a name"},
    "n": {"type": "integer", "description": "a number", "default": 5, "minimum": 1, "maximum": 9},
    "kind": {"type": "string", "description": "a kind", "enum": ["a", "b"]},
    "mods": {"type": "array", "description": "mods", "items": {"type": "string"}},
    "new": {"type": "boolean", "description": "new", "default": False}}}


def ask(fn, args=None):
    return core.call(Tool("t", "d", SCHEMA, fn), {"name": "x"} if args is None else args, log=False)


def raiser(e):
    def fn(**_):
        raise e
    return fn


class Arguments(unittest.TestCase):
    def test_defaults_and_trim(self):
        seen = {}
        ask(lambda **k: seen.update(k) or Answer({}), {"name": " x "})
        self.assertEqual(seen, {"name": "x", "n": 5, "new": False})

    def test_bad_arguments_never_reach_the_tool(self):
        bad = [None, [], "x", {}, {"name": ""}, {"name": "  "}, {"name": 3}, {"name": "x", "n": "5"}, {"name": "x", "n": True},
               {"name": "x", "n": 0}, {"name": "x", "n": 10}, {"name": "x", "kind": "c"}, {"name": "x", "zzz": 1},
               {"name": "a\0b"}, {"name": "x" * 30000}, {"name": "\ud800"}, {"name": "x", "mods": "one"},
               {"name": "x", "mods": [1]}, {"name": "x", "mods": ["a"] * 51}, {"name": "x", "new": 1}]
        for args in bad:
            with self.subTest(args=repr(args)[:40]):
                out = core.call(Tool("t", "d", SCHEMA, lambda **_: self.fail("tool ran")), args, log=False)
                self.assertEqual(out["status"], "invalid")
                self.assertEqual(set(out), KEYS)
                self.assertTrue(out["error"]["message"])


class Envelope(unittest.TestCase):
    def test_trust_is_the_weakest_source(self):
        s = [source("a", "unique", "p", "1.0.0", "game-data"), source("b", "library", "p", "1.0.0c", "likely", reviewed=False)]
        out = ask(lambda **_: Answer({}, s))
        self.assertEqual(out["trust"], {"confidence": "likely", "reviewed": False, "game_version": "1.0.0c", "stale": False})
        self.assertEqual([w["code"] for w in out["warnings"] if w["code"] != "copy_behind"], ["unreviewed"])

    def test_missing_confidence_is_unknown_not_a_guess(self):
        s = source("a", "library", "p", None, "pretty sure")
        self.assertEqual((s["confidence"], s["game_version"]), ("unknown", "unknown"))

    def test_stale_and_raw_are_never_silent(self):
        out = ask(lambda **_: Answer({}, [source("a", "raw", "p", "1", "likely", stale=True)], independent=True))
        codes = {w["code"] for w in out["warnings"]}
        self.assertLessEqual({"stale", "verify_only"}, codes)
        self.assertIn("Not current", next(w["text"] for w in out["warnings"] if w["code"] == "stale"))

    def test_old_tools_failures_become_errors(self):
        for e, status in ((SystemExit("no pool"), "error"), (ValueError("x"), "error"), (Problem("not_found", "no"), "not_found"),
                          (FileNotFoundError(2, "gone", str(core.ROOT / "data" / "zzz")), "unavailable")):
            out = ask(raiser(e))
            self.assertEqual((out["status"], set(out)), (status, KEYS))
            self.assertIsNone(out["data"])
            self.assertNotIn(str(core.ROOT), json.dumps(out))

    def test_prints_are_swallowed(self):
        with mock.patch("sys.stdout") as stdout:
            ask(lambda **_: print("noise") or Answer({}))
        stdout.write.assert_not_called()


class Size(unittest.TestCase):
    def test_list_is_cut_whole_with_its_sources_and_says_so(self):
        rows = [{"t": "x" * 500} for _ in range(40)]
        s = [source(f"r{i}", "gem", "p", "1", "game-data") for i in range(40)]
        out = ask(lambda **_: Answer({"hits": rows}, s, independent=True, cut="hits", paired=True,
                                     page=lambda kept: core.next_call("t", offset=kept)))
        kept = len(out["data"]["hits"])
        self.assertLessEqual(core.size(out), core.BUDGET)
        self.assertEqual(len(out["sources"]), kept)
        self.assertEqual(out["more"]["next"]["args"], {"offset": kept})
        self.assertIn(str(40 - kept), out["more"]["reason"])

    def test_hard_cap_holds_for_one_huge_text(self):
        out = ask(lambda **_: Answer({"text": "line\n" * 20000}))
        self.assertLessEqual(core.size(out), core.HARD_CAP)
        self.assertIsNotNone(out["more"])


class Log(unittest.TestCase):
    def test_log_keeps_arguments_only_for_failures(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(core, "ROOT", Path(tmp)), mock.patch.dict(os.environ):
            os.environ.pop("POE2_LOG", None)
            t = Tool("t", "d", SCHEMA, lambda name, **_: Answer({}) if name == "good" else raiser(Problem("not_found", "no"))())
            core.call(t, {"name": "good"})
            core.call(t, {"name": "missing thing"})
            rows = [json.loads(x) for x in next((Path(tmp) / "local/logs").glob("*.jsonl")).read_text("utf-8").splitlines()]
            self.assertNotIn("args", rows[0])
            self.assertIn("missing thing", rows[1]["args"])
            os.environ["POE2_LOG"] = "0"
            core.call(t, {"name": "good"})
            self.assertEqual(len(rows), 2)


class Words(unittest.TestCase):
    def test_accents_and_apostrophes(self):
        self.assertEqual(core.words("Mórrigan’s Insight"), core.words("morrigans insight"))


if __name__ == "__main__":
    unittest.main()
