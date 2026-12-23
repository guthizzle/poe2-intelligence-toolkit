#!/usr/bin/env python3
"""Run every harness test. Run: python harness/tests/run.py"""
import os
import sys
import unittest
from pathlib import Path

if __name__ == "__main__":
    os.environ["POE2_LOG"] = "0"
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here.parent.parent))
    result = unittest.TextTestRunner().run(unittest.defaultTestLoader.discover(str(here), top_level_dir=str(here)))
    for test, why in result.skipped:  # a skip must never pass for cover
        print(f"SKIPPED {test}: {why}")
    sys.exit(not result.wasSuccessful())
