#!/usr/bin/env python3
"""Runs test_gear.js: the Gear tab inside the companion app in Chromium, with made-up gear.

    python projects/gear-page/tests/test_gear_page.py      needs node with playwright and its Chromium
"""
import subprocess
import sys
from pathlib import Path

sys.exit(subprocess.run(["node", str(Path(__file__).resolve().parent / "test_gear.js")], check=False, timeout=120).returncode != 0)
