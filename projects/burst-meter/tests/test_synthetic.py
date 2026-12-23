#!/usr/bin/env python3
"""Self-test: render fake life-bar videos with known numbers, measure them.

  python tests/test_synthetic.py      (needs the same packages as the tool)

Each fake video has a noisy background, a drain from 'other poisons' that
stops before the release, a constant life loss, an animated hit, a yellow
'recent damage' trail and a green tint on the bar while poisoned. The tool
must recover the hit, the poison total and the poison/hit ratio.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent / "burst_meter.py"
W, H, FPS = 1280, 720, 60
BAR = (440, 40, 400, 14)  # x, y, w, h of the bar's inside


def life_at(t, hit, rate, dur, rel=4.0, base=0.2):
    v = 100 - base * t
    v -= 0.6 * min(t, 2.0)                       # other poisons until t=2
    if t >= rel:
        v -= hit * min(1.0, (t - rel) / 0.12)    # bar animates the hit
        v -= rate * min(max(t - rel - 0.12, 0), dur)
    return v


def render(path, hit, rate, dur, seconds=11.0, seed=0):
    rng = np.random.default_rng(seed)
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    x, y, w, h = BAR
    bg = rng.integers(0, 90, (H, W, 3), dtype=np.uint8)
    for i in range(int(seconds * FPS)):
        t = i / FPS
        frame = np.roll(bg, i * 3, axis=1)
        cv2.rectangle(frame, (x - 3, y - 3), (x + w + 2, y + h + 2), (60, 60, 60), 3)
        frame[y:y + h, x:x + w] = (18, 14, 14)                 # empty
        now, ago = life_at(t, hit, rate, dur), life_at(max(t - 0.4, 0), hit, rate, dur)
        poisoned = t < 2.0 or (4.0 <= t < 4.12 + dur)
        fill = (40, 120, 60) if poisoned else (30, 30, 170)    # green tint vs red
        px, pg = int(w * now / 100), int(w * ago / 100)
        frame[y:y + h, x + px:x + pg] = (60, 200, 230)         # yellow trail
        frame[y:y + h, x:x + px] = fill
        frame[y:y + h, x:x + w] = np.clip(frame[y:y + h, x:x + w].astype(int)
                                          + rng.integers(-12, 12, (h, w, 3)), 0, 255)
        vw.write(frame)
    vw.release()


def run(*args):
    out = subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True)
    if out.returncode:
        print(out.stdout, out.stderr)
        raise SystemExit("tool failed")
    return out.stdout


def main():
    cases = {"no_support": (12.0, 3.0, 4.0), "with_support": (12.0, 4.5, 4.0),
             "shorter": (12.0, 6.0, 2.0)}
    ok = True
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        roi = ",".join(map(str, BAR))
        for name, (hit, rate, dur) in cases.items():
            render(d / f"{name}.mp4", hit, rate, dur)
            run("measure", str(d / f"{name}.mp4"), "--roi", roi, "--label", name)
            r = json.loads((d / f"{name}.json").read_text())
            want_p = rate * dur
            good = (abs(r["hit_pct"] - hit) < 1.0 and abs(r["poison_pct"] - want_p) < 0.1 * want_p + 0.5
                    and abs(r["poison_to_hit"] - want_p / hit) < 0.12 * want_p / hit)
            ok &= good
            print(f"{'PASS' if good else 'FAIL'} {name}: hit {r['hit_pct']} (want {hit}), "
                  f"poison {r['poison_pct']} (want {want_p}), dur {r['poison_duration_s']} "
                  f"(want ~{dur}), baseline {r['baseline_pct_per_s']}")
        print(run("compare", *[str(d / f"{n}.json") for n in cases]))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
