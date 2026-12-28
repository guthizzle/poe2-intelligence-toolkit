#!/usr/bin/env python3
"""Runs test_recorder_page.js: the item recorder in the companion app, in Chromium, with a pretend PC and store.

    python projects/test-lab/tests/test_recorder_page.py      needs node with playwright and its Chromium
"""
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "app"))
import gather  # noqa: E402

with tempfile.TemporaryDirectory() as folder:
    gather.gather(Path(folder))
    code = subprocess.run(["node", str(HERE / "test_recorder_page.js"), folder], check=False, timeout=120).returncode
sys.exit(code != 0)
