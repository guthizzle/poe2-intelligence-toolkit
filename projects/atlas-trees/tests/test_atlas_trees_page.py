#!/usr/bin/env python3
"""Runs test_atlas.js: the Atlas tab inside the companion app in Chromium, with a made-up tree, farm and pictures.

    python projects/atlas-trees/tests/test_atlas_trees_page.py      needs node with playwright and its Chromium
"""
import subprocess
import sys
from pathlib import Path

sys.exit(subprocess.run(["node", str(Path(__file__).resolve().parent / "test_atlas.js")], check=False, timeout=120).returncode != 0)
