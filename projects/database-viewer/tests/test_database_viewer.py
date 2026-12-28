#!/usr/bin/env python3
"""Runs test_data.js: the Database section inside the companion app in Chromium, with made-up tables.

    python projects/database-viewer/tests/test_database_viewer.py      needs node with playwright and its Chromium
"""
import subprocess
import sys
from pathlib import Path

sys.exit(subprocess.run(["node", str(Path(__file__).resolve().parent / "test_data.js")], check=False, timeout=120).returncode != 0)
