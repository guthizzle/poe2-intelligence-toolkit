#!/usr/bin/env python3
"""The promises every tool makes, checked on every registered tool with the real files.
Run: python harness/tests/test_contract.py"""
from __future__ import annotations

import functools
import io
import itertools
import json
import os
import socket
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools" / "tests")]
from harness import core, registry  # noqa: E402
import find  # noqa: E402
from own_data import HAVE, left_out, needs  # noqa: E402

KEYS = {"v", "tool", "status", "tracked_version", "data", "trust", "sources", "warnings", "more", "error"}
NASTY = ["([.*", "a\"b'c", "100% %s", "../../../etc/passwd", "你好", "\\", "-1", "zzzqqqxxx", "the of and", "; ls", "<b>", "x " * 5000]
SCHEMA_WORDS = {"type", "description", "enum", "default", "minimum", "maximum", "items"}


def run(name, args):
    noise = io.StringIO()
    with redirect_stdout(noise):
        out = registry.run(name, args, log=False)
    assert not noise.getvalue(), f"{name} printed {noise.getvalue()[:80]!r}"
    return out


@functools.cache
def example(name, args):
    """An example's answer, worked out once for all tests: with real saved data the dearest takes a minute."""
    return run(name, json.loads(args))


def hard_values(n):
    """The hard inputs for the n-th text field. With real saved records every call reads them again, so there each field gets three of
    the twelve in turn; a copy without any, as on GitHub and before a push, tries all twelve on every field."""
    return [NASTY[(3 * n + i) % len(NASTY)] for i in range(3)] if HAVE["records"]() and os.environ.get("POE2_ALL_TESTS") != "1" else NASTY


def tree_state():
    return subprocess.run(["git", "status", "--porcelain"], cwd=core.ROOT, capture_output=True, text=True).stdout


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = tree_state()
        real = socket.socket.connect

        def connect(sock, address):   # Path of Building waits behind a local socket, which is no network
            if sock.family != getattr(socket, "AF_UNIX", None):
                raise AssertionError("a tool opened the network")
            return real(sock, address)
        cls.no_net = mock.patch.object(socket.socket, "connect", connect)
        cls.no_net.start()
        cls.one_index = mock.patch.object(find, "Index", return_value=find.Index(), COLS=find.Index.COLS)   # else every call that searches the pages reads them all again
        cls.one_index.start()

    @classmethod
    def tearDownClass(cls):
        cls.no_net.stop()
        cls.one_index.stop()
        assert tree_state() == cls.before, "a tool changed files in the repository"

    def check(self, name, args, out):
        self.assertEqual(set(out), KEYS)
        self.assertEqual((out["v"], out["tool"]), (core.VERSION, name))
        self.assertIn(out["status"], core.STATUS_EXIT)
        self.assertEqual(out["data"] is None, out["status"] != "ok")
        self.assertEqual(out["error"] is None, out["status"] == "ok")
        self.assertLessEqual(core.size(out), core.HARD_CAP)
        self.assertNotIn(str(core.ROOT), json.dumps(out), "absolute path leaked")
        for w in out["warnings"]:
            self.assertIn(w["code"], core.WARNINGS)
        for s in out["sources"]:
            self.assertLessEqual({"ref", "kind", "path", "game_version", "confidence"}, set(s))
        codes = {w["code"] for w in out["warnings"]}
        if any(s.get("reviewed") is False for s in out["sources"]):
            self.assertIn("unreviewed", codes)
        for nxt in ((out["more"] or {}).get("next"), (out["error"] or {}).get("retry")):
            if nxt and nxt["tool"] in registry.tools():
                core.check_args(registry.tools()[nxt["tool"]], nxt["args"])

    def test_every_component_loads(self):
        registry.tools()
        self.assertEqual(registry.BROKEN, {})

    def test_schemas_are_portable(self):
        for name, t in registry.tools().items():
            with self.subTest(tool=name):
                self.assertRegex(name, r"^[a-z][a-z0-9_]{2,40}$")
                self.assertTrue(40 < len(t.description) < 1000)
                self.assertIs(t.schema["additionalProperties"], False)
                self.assertLessEqual(set(t.schema), {"type", "properties", "required", "additionalProperties"})
                for spec in t.schema["properties"].values():
                    self.assertLessEqual(set(spec), SCHEMA_WORDS)
                    self.assertTrue(spec["description"])

    @needs("prices", "records", "client items")
    def test_examples_answer_with_sources(self):
        for name, t in registry.tools().items():
            self.assertTrue(t.examples, f"{name} has no examples")
            for args in t.examples:
                with self.subTest(tool=name, args=args):
                    out = example(name, json.dumps(args))
                    self.check(name, args, out)
                    if ((out["error"] or {}).get("retry") or {}).get("tool") == "fetch_data" and os.environ.get("POE2_ALL_TESTS") != "1":
                        left_out.append(f"LEFT OUT {name} (needs {out['error']['retry']['args']['kind']})")   # a table each copy fetches when asked
                        continue
                    if name == "get_crafts" and (out["error"] or {}).get("code") == "no_match":
                        continue   # only crafts that separate readers passed are answered, and there may be none
                    if name == "get_craft_asking_prices" and (out["error"] or {}).get("code") == "no_match":
                        continue   # it takes the newest saved craft, and nobody may have listed what that one makes
                    if name == "get_own_listing_values" and (out["error"] or {}).get("code") == "no_match":
                        continue   # what the owner has for sale changes by the hour
                    if name == "get_exchange_moves" and (out["error"] or {}).get("code") == "no_match":
                        continue   # it compares the last hours, and those of this very hour may not be read yet
                    self.assertEqual(out["status"], "ok", out["error"])
                    self.assertTrue(out["sources"], "an answer without a source")
                    nxt = (out["more"] or {}).get("next")
                    if nxt and nxt["tool"] in registry.tools():
                        self.assertEqual(run(nxt["tool"], nxt["args"])["status"], "ok", nxt)

    def test_examples_answer_in_a_fresh_copy(self):
        """Without saved prices, records or client tables an example may find nothing, but it says so and never breaks."""
        for name, t in registry.tools().items():
            for args in t.examples:
                with self.subTest(tool=name, args=args):
                    out = example(name, json.dumps(args))
                    self.check(name, args, out)
                    self.assertIn(out["status"], ("ok", "not_found", "unavailable"), out["error"])

    def test_hard_inputs(self):
        fields = itertools.count()
        for name, t in registry.tools().items():
            props = t.schema["properties"]
            texts = [k for k, s in props.items() if s["type"] == "string" and "enum" not in s]
            base = {**{k: "x" for k in t.schema.get("required", [])}, **({"check_only": True} if "check_only" in props else {})}   # nothing made up goes into the owner's records
            for key in texts:
                for value in hard_values(next(fields)):
                    with self.subTest(tool=name, key=key, value=value[:20]):
                        args = {**base, key: value}
                        out = run(name, args)
                        self.check(name, args, out)
                        self.assertNotEqual(out["status"], "error", out["error"])
            with self.subTest(tool=name, args="unknown"):
                self.assertEqual(run(name, {**base, "nonsense": 1})["status"], "invalid")


if __name__ == "__main__":
    unittest.main()
