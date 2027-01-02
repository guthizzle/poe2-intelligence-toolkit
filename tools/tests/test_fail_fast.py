#!/usr/bin/env python3
"""Tests tools/fail_fast.py: what it sorts where, and that it stops at the first group that fails."""
import contextlib
import io
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fail_fast as ff  # noqa: E402


def finding(ident, level="fail", reason=None):
    return {"id": ident, "level": level, "what": "why", "reason": reason}


class FailFast(unittest.TestCase):
    def run_on(self, findings, exists=(), *words):
        check = types.SimpleNamespace(check=mock.Mock(return_value={"findings": findings}))
        out = io.StringIO()
        with mock.patch.object(ff, "exists", return_value=list(exists)), mock.patch.dict(sys.modules, build_check=check), mock.patch.object(sys, "argv", ["x", "a.xml", *words]), contextlib.redirect_stdout(out):
            return ff.main(), out.getvalue(), check.check.called

    def test_each_finding_goes_to_its_group_and_a_reason_settles_it(self):
        got = ff.sort_out([finding("class:x@l"), finding("mana:struck@l", "warn"), finding("clear@l", "warn"), finding("half-used@l", "warn"), finding("costly-or-narrow:y", "warn"), finding("level@l", reason="told")])
        self.assertEqual({g: len(x) for g, x in got.items()}, {"exists": 0, "legal": 1, "fight": 1, "plays": 1, "rest": 1})

    def test_what_cant_exist_stops_it_before_path_of_building(self):
        code, said, asked = self.run_on([], ["Allocates X: no recipe"])
        self.assertEqual((code, asked), (1, False))
        self.assertIn("STOPS AT exists", said)

    def test_it_stops_at_the_first_group_unless_all_are_asked_for(self):
        both = [finding("mana@l"), finding("clear@l")]
        self.assertNotIn("clear", self.run_on(both)[1])
        self.assertIn("clear", self.run_on(both, (), "--all")[1])
        self.assertEqual(self.run_on([])[0], 0)


if __name__ == "__main__":
    unittest.main()
