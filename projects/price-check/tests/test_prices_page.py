#!/usr/bin/env python3
"""Runs test_prices.js: the Price check section inside the companion app in Chromium, with made-up answers.

    python projects/price-check/tests/test_prices_page.py     needs node with playwright and its Chromium
"""
import subprocess
import sys
from pathlib import Path

sys.exit(subprocess.run(["node", str(Path(__file__).resolve().parent / "test_prices.js")], check=False, timeout=120).returncode != 0)
