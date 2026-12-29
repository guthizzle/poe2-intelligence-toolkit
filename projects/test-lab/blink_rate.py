#!/usr/bin/env python3
"""T-0036: seconds between Blinks from a T0036 capture folder.

A Blink moves the camera several metres between two frames. While running, the
ground patches of sprint_speed.py agree on one small shift; at a Blink they
disagree or shift far more. Those frames are the jumps.

    python blink_rate.py <folder>
"""
import argparse
import csv
import os
import sys
from pathlib import Path

import numpy as np

from sprint_speed import frame_shift, load


def shifts(folder):
    """[(seconds, phase, pixels moved since the frame before, patches that agree)]"""
    with open(os.path.join(folder, "frames.csv"), encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    out, prev, phase = [], None, None
    for r in rows:
        cur = load(os.path.join(folder, r["frame"]))
        if prev is not None and r["phase"] == phase:
            dx, dy, agree = frame_shift(prev, cur)
            out.append((float(r["ms"]) / 1000, phase, float(np.hypot(dx, dy)), agree))
        prev, phase = cur, r["phase"]
    return out


def blinks(rows, gap=0.2):
    """Times of the jumps in the blink stretch; frames within `gap` s are one jump."""
    run = [px for _, p, px, agree in rows if p == "run" and agree >= 3]
    if len(run) < 30:
        raise SystemExit(f"invalid: only {len(run)} usable run frames")
    limit = 4 * max(np.median(run), 2)
    times = []
    for t, p, px, agree in rows:
        if p == "blink" and (agree < 3 or px > limit) and (not times or t - times[-1] > gap):
            times.append(t)
    return times


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    times = blinks(shifts(ap.parse_args().folder))
    if len(times) < 8:
        raise SystemExit(f"invalid: only {len(times)} jumps found; check the frames")
    steps = np.diff(times)
    print(f"{len(times)} blinks, median {np.median(steps):.3f} s apart "
          f"(quartiles {np.percentile(steps, 25):.3f} to {np.percentile(steps, 75):.3f})")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import toolkit
    with toolkit.logged():
        main()
