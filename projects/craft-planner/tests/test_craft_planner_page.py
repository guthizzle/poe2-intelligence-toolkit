#!/usr/bin/env python3
"""Runs test_page.js, test_app.js and test_sim.js: the craft planner page, its views for the app and the craft simulator, in Chromium with made-up crafts.

    python projects/craft-planner/tests/test_craft_planner_page.py      needs node with playwright and its Chromium
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.exit(any(subprocess.run(["node", str(HERE / name)], check=False, timeout=120).returncode for name in ("test_page.js", "test_app.js", "test_sim.js")))
