#!/usr/bin/env python3
"""Runs test_campaign.js: the Campaign tab inside the companion app in Chromium, with a made-up run and pictures.

    python projects/campaign-stash/tests/test_campaign_page.py      needs node with playwright and its Chromium
"""
import subprocess
import sys
from pathlib import Path

sys.exit(subprocess.run(["node", str(Path(__file__).resolve().parent / "test_campaign.js")], check=False, timeout=120).returncode != 0)
