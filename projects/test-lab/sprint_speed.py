#!/usr/bin/env python3
"""T-0035: ground speed per frame from a T0035 capture folder.

Measures how far the ground moves between frames by phase correlation on
patches away from the character and the interface, then compares the "sprint"
and "run" stretches with the moments Ancestral Cry was active.

    python sprint_speed.py <folder>                    # speeds, writes speed.csv
    python sprint_speed.py <folder> --cry 41.0 48.5    # seconds the cry was up

Find the --cry times by looking at the frames (slams erupt under the
character); `speed.csv` lists the seconds and frame name of every row.
Vertical screen movement is stretched by --tilt (guess, 1.3) because the
camera looks down at an angle; runs go sideways, so it matters little.
"""
import argparse
import csv
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

# Patches as fractions of the frame (x0, y0, x1, y1): beside and above the
# character, clear of globes, skill bar and minimap.
PATCHES = [(.08, .22, .34, .50), (.08, .48, .34, .76), (.36, .08, .62, .34),
           (.66, .42, .92, .70), (.38, .62, .62, .80)]


def load(path):
    return np.asarray(Image.open(path).convert("L"), dtype=np.float32)


def shift(a, b):
    """(dx, dy, peak) moving patch a onto patch b."""
    win = np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1]))
    fa, fb = np.fft.rfft2((a - a.mean()) * win), np.fft.rfft2((b - b.mean()) * win)
    r = fb * np.conj(fa)
    c = np.fft.irfft2(r / (np.abs(r) + 1e-6), s=a.shape)
    y, x = np.unravel_index(np.argmax(c), c.shape)
    h, w = a.shape
    return (x - w if x > w // 2 else x), (y - h if y > h // 2 else y), float(c.max())


def frame_shift(a, b):
    h, w = a.shape
    found = []
    for x0, y0, x1, y1 in PATCHES:
        s = np.s_[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
        found.append(shift(a[s], b[s]))
    pts = np.array([f[:2] for f in found], dtype=float)
    med = np.median(pts, axis=0)
    agree = int((np.abs(pts - med).max(axis=1) <= 3).sum())
    return med[0], med[1], agree


def speeds(folder, tilt):
    with open(os.path.join(folder, "frames.csv"), encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    out, prev = [], None
    for r in rows:
        path = os.path.join(folder, r["frame"])
        if not os.path.isfile(path):
            prev = None
            continue
        img, t = load(path), float(r["ms"]) / 1000
        if prev is not None and prev[2] == r["phase"] and 0 < t - prev[1] < 0.3:
            dx, dy, agree = frame_shift(prev[0], img)
            out.append({"frame": r["frame"], "s": round(t, 3), "phase": r["phase"], "agree": agree,
                        "speed": round(float(np.hypot(dx, dy * tilt)) / (t - prev[1]), 1)})
        prev = (img, t, r["phase"])
    return out


def steady(rows):
    """Median speed of trusted rows, ignoring standing still and the first second."""
    if not rows:
        return None, 0
    t0 = rows[0]["s"]
    v = [r["speed"] for r in rows if r["agree"] >= 3 and r["s"] - t0 >= 1.0]
    if not v:
        return None, 0
    v = [x for x in v if x > 0.3 * np.percentile(v, 90)]
    return float(np.median(v)), len(v)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder")
    ap.add_argument("--cry", nargs=2, type=float, action="append", metavar=("FROM", "TO"))
    ap.add_argument("--tilt", type=float, default=1.3)
    a = ap.parse_args()
    rows = speeds(a.folder, a.tilt)
    if not rows:
        sys.exit("no usable frames")
    with open(os.path.join(a.folder, "speed.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    c, nc = steady([r for r in rows if r["phase"] == "sprint"])
    run, nr = steady([r for r in rows if r["phase"] == "run"])
    if c is None or run is None:
        sys.exit("control stretches unreadable: rerun")
    ratio = run / c
    print(f"sprint {c:.0f} px/s ({nc} frames), run {run:.0f} px/s ({nr} frames), run/sprint {ratio:.2f}")
    if ratio >= 0.85:
        sys.exit("INVALID: run and sprint are too close, the control failed")
    for t0, t1 in a.cry or []:
        v, n = steady([r for r in rows if r["phase"] == "cry" and t0 <= r["s"] <= t1])
        if v is None or n < 30:
            print(f"cry {t0}-{t1}: only {n} usable frames, need 30")
            continue
        q = v / c
        verdict = "H1 sprint continues" if abs(q - 1) <= 0.07 else (
            "H0 sprint ended" if abs(v / run - 1) <= 0.07 else "unclear")
        print(f"cry {t0}-{t1}: {v:.0f} px/s ({n} frames), cry/sprint {q:.2f} -> {verdict}")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import toolkit
    with toolkit.logged():
        main()
