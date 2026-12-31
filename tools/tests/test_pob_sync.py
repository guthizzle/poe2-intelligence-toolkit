#!/usr/bin/env python3
"""Tests for the pinned 0.5 Path of Building and for each dataset's own game version in search results.

  python tools/tests/test_pob_sync.py
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pob_sync  # noqa: E402


class OldVersion(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.vendor = Path(folder.name)
        patch = mock.patch.object(pob_sync, "VENDOR", self.vendor)
        patch.start()
        self.addCleanup(patch.stop)
        self.pin("0" * 40)

    def pin(self, commit):
        (self.vendor / "pob-poe2-old.lock").write_text(json.dumps({"commit": commit, "pob_version": "0.1.0"}), encoding="utf-8")

    def checkout(self):
        folder = self.vendor / "pob-poe2-old"
        folder.mkdir()
        for args in (["init", "-q"], ["-c", "user.name=a", "-c", "user.email=a@example.com", "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "a"]):
            subprocess.run(["git", *args], cwd=folder, check=True)
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=folder, capture_output=True, text=True).stdout.strip()

    def test_a_build_stops_without_it_and_says_how_to_fetch_it(self):
        with self.assertRaisesRegex(SystemExit, "0.1.0.*pob_sync.py --old"):
            pob_sync.old_checkout()

    def test_a_build_stops_at_another_commit(self):
        self.checkout()
        with self.assertRaises(SystemExit):
            pob_sync.old_checkout()

    def test_the_pinned_commit_is_used(self):
        self.pin(self.checkout())
        self.assertEqual(pob_sync.old_checkout(), (self.vendor / "pob-poe2-old", "0.1.0"))

    def test_the_old_version_cannot_be_moved(self):
        with mock.patch.object(sys, "argv", ["pob_sync.py", "--old", "--update"]), self.assertRaises(SystemExit):
            pob_sync.main()


if __name__ == "__main__":
    unittest.main()
