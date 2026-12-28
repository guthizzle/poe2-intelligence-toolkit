#!/usr/bin/env python3
"""Runs test_money.js: the Money tab inside the companion app in Chromium, with made-up sales.

    python projects/money-report/tests/test_money_page.py      needs node with playwright and its Chromium
"""
import subprocess
import sys
from pathlib import Path

sys.exit(subprocess.run(["node", str(Path(__file__).resolve().parent / "test_money.js")], check=False, timeout=120).returncode != 0)
