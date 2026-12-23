#!/usr/bin/env python3
"""Tests that every build in examples/ is one a player could make. Needs Path of Building: python tools/pob_headless.py setup."""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


class Examples(unittest.TestCase):
    def test_every_example_is_legal(self):
        found = sorted((ROOT / "examples").glob("*.xml"))
        self.assertGreaterEqual(len(found), 3)
        for path in found:
            for tool in ("obtainable.py", "affix_check.py", "support_check.py"):
                with self.subTest(f"{path.name}, {tool}"):
                    ran = subprocess.run([sys.executable, str(ROOT / "tools" / tool), str(path)], capture_output=True, text=True, encoding="utf-8")
                    self.assertEqual(ran.returncode, 0, (ran.stdout + ran.stderr)[-600:])


if __name__ == "__main__":
    unittest.main()
