#!/usr/bin/env python3
"""Runs test_womb.js: the Wombgifts tab inside the companion app in Chromium, and its sums, with a made-up tree and made-up prices.

    python projects/wombgift-planner/tests/test_wombgift_planner.py      needs node with playwright and its Chromium
"""
import subprocess
import sys
from pathlib import Path

sys.exit(subprocess.run(["node", str(Path(__file__).resolve().parent / "test_womb.js")], check=False, timeout=120).returncode != 0)
