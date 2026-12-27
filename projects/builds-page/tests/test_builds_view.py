#!/usr/bin/env python3
"""Runs test_view.js: the builds view in Chromium, with made-up builds and a stand-in for the app around it.

    python projects/builds-page/tests/test_builds_view.py      needs node with playwright and its Chromium
"""
import subprocess
import sys
from pathlib import Path

sys.exit(subprocess.run(["node", str(Path(__file__).resolve().parent / "test_view.js")], check=False, timeout=120).returncode != 0)
