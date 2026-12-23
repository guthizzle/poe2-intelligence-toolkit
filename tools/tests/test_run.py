#!/usr/bin/env python3
"""Tests for tools/tests/run.py: a suite that ran nothing, skipped or failed must never look like a pass.

  python tools/tests/test_run.py
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402


class Judge(unittest.TestCase):
    def test_a_pass_reports_its_count(self):
        self.assertEqual(run.judge("unittest", 0, "...\nRan 25 tests in 3.6s\n\nOK\n"), (25, ""))
        self.assertEqual(run.judge("pytest", 0, "..   [100%]\n2 passed in 7.12s\n"), (2, ""))
        self.assertEqual(run.judge("lines", 0, "PASS a\nPASS b\n\nALL PASS\n"), (2, ""))
        self.assertEqual(run.judge("files", 0, "6 test files, 0 problems\n"), (6, ""))

    def test_nothing_ran_is_a_failure(self):
        for kind in run.COUNTS:
            self.assertEqual(run.judge(kind, 0, ""), (0, "ran no tests"))
        self.assertEqual(run.judge("unittest", 0, "Ran 0 tests in 0.000s\n\nOK\n"), (0, "ran no tests"))

    def test_a_skip_is_a_failure(self):
        for kind, out in (("unittest", "Ran 3 tests in 1s\n\nOK (skipped=1)\n"), ("pytest", "1 passed, 1 skipped in 2s\n"),
                          ("lines", "PASS a\nSKIP OCR tests (no tesseract)\n\nALL PASS\n")):
            self.assertIn("skipped tests", run.judge(kind, 0, out)[1])

    def test_an_error_is_a_failure_even_with_passes(self):
        self.assertEqual(run.judge("lines", 1, "PASS a\nFAIL b\n"), (1, "exit code 1"))

    def test_every_test_file_is_in_a_suite(self):
        """A test nobody runs is how five suites went unnoticed."""
        files = {p.relative_to(run.ROOT).as_posix() for top in ("tools", "projects", "harness") for p in (run.ROOT / top).rglob("test_*.py")}
        self.assertEqual(files, {s[3] for s in run.SUITES})

    def test_the_workflows_run_every_group(self):
        def groups(name):
            text = (run.ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            return set(re.findall(r"tools/tests/run\.py (\w+)", text))
        self.assertEqual(groups("check.yml"), {"quick", "video", "browser"})
        self.assertEqual(groups("pob.yml"), {"pob"})
        self.assertEqual({s[1] for s in run.SUITES}, {"quick", "video", "browser", "pob", "local"})  # local needs files GitHub must not have


if __name__ == "__main__":
    unittest.main()
