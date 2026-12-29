#!/usr/bin/env python3
"""Runs test_page.js and test_saved.js: the companion app in Chromium, with made-up files and a made-up PC.

    python projects/app/tests/test_app_page.py      needs node with playwright and its Chromium
"""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import gather  # noqa: E402

with tempfile.TemporaryDirectory() as folder:
    gather.gather(Path(folder))
    runs = [subprocess.Popen(["node", str(HERE / test), folder]) for test in ("test_page.js", "test_saved.js")]
    sys.exit(any([r.wait(timeout=120) for r in runs]))
