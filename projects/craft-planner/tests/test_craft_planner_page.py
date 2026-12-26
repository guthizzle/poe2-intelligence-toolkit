#!/usr/bin/env python3
"""Runs test_page.js: the craft planner page in Chromium, with made-up crafts.

    python projects/craft-planner/tests/test_craft_planner_page.py      needs node with playwright and its Chromium
"""
import subprocess
import sys
from pathlib import Path

sys.exit(subprocess.run(["node", str(Path(__file__).resolve().parent / "test_page.js")], check=False, timeout=120).returncode != 0)
