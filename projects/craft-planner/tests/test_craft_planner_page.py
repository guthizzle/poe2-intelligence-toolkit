#!/usr/bin/env python3
"""Runs test_crafts.js, test_listings.js, test_sim.js, test_plan.js, test_weapon.js, test_desk.js and test_fuzz.js: the app's Crafts and Listings views in Chromium with made-up data, and the crafting rules.

    python projects/craft-planner/tests/test_craft_planner_page.py      needs node with playwright and its Chromium
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
runs = [subprocess.Popen(["node", str(HERE / name)]) for name in ("test_crafts.js", "test_listings.js", "test_sim.js", "test_plan.js", "test_weapon.js", "test_bench.js", "test_screens.js", "test_desk.js", "test_fuzz.js")]
sys.exit(any([r.wait(timeout=120) for r in runs]))
