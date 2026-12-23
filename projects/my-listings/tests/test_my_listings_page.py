#!/usr/bin/env python3
"""Runs the page's own tests: test_listing.js (reading an item) and test_page.js (the page in Chromium).

    python projects/my-listings/tests/test_my_listings_page.py      needs node with playwright and its Chromium
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.exit(max(subprocess.run(["node", str(HERE / name)], check=False, timeout=120).returncode != 0 for name in ("test_listing.js", "test_page.js")))
