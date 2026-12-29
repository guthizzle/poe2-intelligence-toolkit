#!/usr/bin/env python3
"""Measure a burst (hit + damage over time) from a screen recording of an
enemy life bar. Built for Plague Bearer, works for any
"hit, then poison/ignite/bleed" test.

It only reads the pixels of a video file you recorded. It does not touch the
game, its memory or its files.

Commands (run from anywhere; see README.md for the full walkthrough):

  python burst_meter.py roi  VIDEO [--at SEC] [--out roi.json]
      Opens one frame; drag a box tightly INSIDE the enemy life bar, press
      Enter. Saves the box. Re-use it for every recording made at the same
      resolution.

  python burst_meter.py measure VIDEO --roi roi.json [--label NAME]
                        [--release SEC] [--hit-window 0.35] [--max-life N]
      Reads the bar frame by frame and splits the burst into:
        hit    = instant drop at release
        poison = extra drain after the hit, minus the drain/regen seen before
      Writes NAME.csv, NAME.json, NAME.png (curve) and NAME_strip.png (crops
      with the detected edge, to check the reading) next to the video.

  python burst_meter.py compare A.json B.json [...]
      Table of runs; ratios are against the first run. The key number is
      poison/hit: the hit is the stored amount (unscalable), so if a support
      changes poison/hit, it scaled the poison. That ratio does not depend
      on the enemy's max life, so different bosses are fine (same boss type
      is still better, because armour and chaos resistance act on the two
      parts differently).

Dependencies: numpy, opencv-python, matplotlib (optional, for NAME.png).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

try:
    import cv2
except ImportError:  # pragma: no cover
    sys.exit("Missing opencv. Run: pip install -r requirements.txt")


# ---------------------------------------------------------------- reading

def parse_roi(value: str) -> tuple[int, int, int, int]:
    p = Path(value)
    if p.suffix == ".json" and p.exists():
        d = json.loads(p.read_text())
        return int(d["x"]), int(d["y"]), int(d["w"]), int(d["h"])
    parts = [int(float(v)) for v in value.split(",")]
    if len(parts) != 4:
        sys.exit("--roi must be a roi.json file or x,y,w,h")
    return parts[0], parts[1], parts[2], parts[3]


def open_video(path: str) -> cv2.VideoCapture:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        sys.exit(f"Can't open video: {path}")
    return cap


def read_crops(path: str, roi) -> tuple[np.ndarray, list[np.ndarray]]:
    """All frames' crops of the bar (middle half of its rows) and times (s)."""
    x, y, w, h = roi
    r0, r1 = y + h // 4, y + max(h // 4 + 1, (3 * h) // 4)
    cap = open_video(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    times, crops, i = [], [], 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i == 0 and (frame.shape[1] < x + w or frame.shape[0] < y + h):
            sys.exit(f"ROI {roi} is outside the {frame.shape[1]}x{frame.shape[0]} video. "
                     "Recordings must use the same resolution as the ROI.")
        ms = cap.get(cv2.CAP_PROP_POS_MSEC)
        times.append(ms / 1000.0 if ms > 0 or i == 0 else i / fps)
        crops.append(frame[r0:r1, x:x + w].copy())
        i += 1
    cap.release()
    if len(crops) < 10:
        sys.exit("Video has fewer than 10 frames.")
    t = np.asarray(times)
    if not np.all(np.diff(t) > 0):  # some containers give bad timestamps
        t = np.arange(len(crops)) / fps
    return t, crops


def learn_colours(crops: list[np.ndarray], k: int, left_frac: float = 0.04):
    """Cluster bar colours; 'fill' = clusters found at the bar's left end.

    The left end of a life bar stays filled unless the enemy is almost dead,
    so whatever colours live there (red, or a poisoned tint) count as fill.
    The empty background and any 'recent damage' trail never reach it.
    """
    idx = np.linspace(0, len(crops) - 1, min(80, len(crops))).astype(int)
    lab = [cv2.cvtColor(crops[i], cv2.COLOR_BGR2LAB).reshape(-1, 3) for i in idx]
    pix = np.concatenate(lab).astype(np.float32)
    if len(pix) > 200_000:
        pix = pix[np.random.default_rng(0).choice(len(pix), 200_000, replace=False)]
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.5)
    _, _, centers = cv2.kmeans(pix, k, None, crit, 4, cv2.KMEANS_PP_CENTERS)
    w = crops[0].shape[1]
    lw = max(1, int(w * left_frac))
    left = np.concatenate([cv2.cvtColor(crops[i][:, :lw], cv2.COLOR_BGR2LAB).reshape(-1, 3)
                           for i in idx]).astype(np.float32)
    lab_left = nearest(left, centers)
    share = np.bincount(lab_left, minlength=k) / len(lab_left)
    fill = np.where(share >= 0.03)[0]
    return centers, fill, share


def nearest(pix: np.ndarray, centers: np.ndarray) -> np.ndarray:
    d = ((pix[:, None, :] - centers[None, :, :]) ** 2).sum(-1)
    return d.argmin(1)


def fill_fraction(crop: np.ndarray, centers, fill) -> float:
    h, w = crop.shape[:2]
    lab = cv2.cvtColor(crop, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)
    is_fill = np.isin(nearest(lab, centers), fill).reshape(h, w)
    cols = is_fill.mean(0) >= 0.5
    return 100.0 * cols.sum() / w


# ---------------------------------------------------------------- analysis

def median_filter(v: np.ndarray, n: int) -> np.ndarray:
    if n <= 1:
        return v.copy()
    pad = n // 2
    p = np.pad(v, pad, mode="edge")
    return np.array([np.median(p[i:i + n]) for i in range(len(v))])


def window_median(t, f, a, b, default=None):
    m = (t >= a) & (t <= b)
    return float(np.median(f[m])) if m.any() else default


def local_rate(t, f, span):
    """Drop rate (% of bar per s, positive = losing life) by local linear fit."""
    out = np.zeros_like(f)
    for i in range(len(t)):
        m = (t >= t[i] - span / 2) & (t <= t[i] + span / 2)
        if m.sum() >= 3:
            out[i] = -np.polyfit(t[m], f[m], 1)[0]
    return out


def find_release(t, f, hit_window):
    """Start of the biggest drop within one hit window."""
    best, bi = -1.0, 0
    for i in range(len(t)):
        j = np.searchsorted(t, t[i] + hit_window)
        if j >= len(t):
            break
        d = f[i] - f[j]
        if d > best:
            best, bi = d, i
    # move to the first frame that actually drops
    j = np.searchsorted(t, t[bi] + hit_window)
    for k in range(bi, j):
        if f[k] - f[k + 1] > 0.15:
            return float(t[k])
    return float(t[bi])


def analyse(t, f, release=None, hit_window=0.35, pre=1.5, window=None):
    fs = median_filter(f, 5)
    if release is None:
        release = find_release(t, fs, hit_window)
    warn = []
    # Baseline: drain (or regen, negative) before the release.
    m = (t >= release - pre) & (t <= release - 0.1)
    base = -np.polyfit(t[m], fs[m], 1)[0] if m.sum() >= 5 else 0.0
    if m.sum() < 5:
        warn.append("Less than ~0.5 s of footage before the release: baseline set to 0.")
    if abs(base) > 0.05:
        warn.append(f"Life was changing {base:+.2f} %/s before the release "
                    "(other poisons or regen). Subtracted, but cleaner to wait until it is flat.")
    before = window_median(t, fs, release - 0.25, release - 0.02, fs[0])
    ta = release + hit_window
    if t[-1] < ta + 0.6:
        sys.exit("Recording ends right after the release; keep recording until the poison is gone.")
    # Drain rate above baseline, by local fit.
    rate = local_rate(t, fs, 0.6) - base
    after = t > ta + 0.3
    peak = float(rate[after].max()) if after.any() else 0.0
    if window is not None:
        tend = min(release + window, float(t[-1]))
    else:
        # first pass: where the excess drain falls under 20% of its peak for 0.5 s
        thr = max(0.2 * peak, 0.1)
        tend1, run_start = float(t[-1]), None
        for i in np.where(after)[0]:
            if rate[i] < thr:
                run_start = t[i] if run_start is None else run_start
                if t[i] - run_start >= 0.5:
                    tend1 = float(run_start)
                    break
            else:
                run_start = None
        # second pass: a poison drains at a flat rate, so it ends where the
        # smoothed rate crosses half of that rate
        m = (t > ta) & (t < tend1)
        plateau = float(np.median(rate[m])) if m.sum() >= 3 else peak
        idx = np.where((t > ta) & (t <= tend1 + 0.3) & (rate >= 0.5 * plateau))[0]
        tend = float(t[idx[-1]]) if len(idx) else tend1
        if tend1 >= t[-1] - 0.05:
            warn.append("Drain had not stopped when the recording ended: poison total is a lower bound.")
    # Hit: extrapolate the drain right after the hit back to the release, so
    # poison ticking inside the hit window isn't counted as hit.
    m = (t >= ta) & (t <= min(ta + 0.5, tend))
    if m.sum() >= 3:
        a1, b1 = np.polyfit(t[m], fs[m], 1)
        line = lambda x: a1 * x + b1
    else:
        v = window_median(t, fs, ta, ta + 0.1, fs[-1])
        line = lambda x: v
    # The bar animates the drop over a few frames; date the hit at the
    # middle of the steep part.
    half = before - 0.5 * (before - line(release))
    k = np.where((t >= release) & (t <= ta) & (fs <= half))[0]
    t_hit = float(t[k[0]]) if len(k) else release
    at_release = line(t_hit)
    hit = before - at_release - base * (t_hit - release)
    # Poison: everything lost after that, measured a bit past the end (only
    # baseline is left there, and it is subtracted).
    tm = min(tend + 0.5, float(t[-1]) - 0.05)
    end_val = window_median(t, fs, tm - 0.05, tm + 0.05, float(fs[-1]))
    poison = at_release - end_val - base * (tm - t_hit)
    dur = max(tend - release, 1e-6)
    if end_val < 1.0:
        warn.append("Enemy reached ~0% life: it probably died, so the poison was cut short.")
    if hit < 0.5:
        warn.append("Hit drop under 0.5% of the bar: too small to measure well. Use a weaker target or check --release.")
    return {
        "release_s": round(release, 3),
        "hit_window_s": hit_window,
        "baseline_pct_per_s": round(float(base), 3),
        "life_before_pct": round(before, 2),
        "hit_pct": round(float(hit), 2),
        "poison_pct": round(float(poison), 2),
        "poison_duration_s": round(float(dur), 2),
        "poison_pct_per_s": round(float(poison / dur), 3),
        "poison_to_hit": round(float(poison / hit), 3) if hit > 0 else None,
        "drain_end_s": round(tend, 3),
        "warnings": warn,
    }


# ---------------------------------------------------------------- outputs

def write_strip(path, crops, t, f, every_s=0.25, scale=1.0):
    rows, last = [], -1e9
    for c, ti, fi in zip(crops, t, f):
        if ti - last < every_s:
            continue
        last = ti
        img = c.copy()
        h, w = img.shape[:2]
        if h < 6:
            img = cv2.resize(img, (w, 6), interpolation=cv2.INTER_NEAREST)
            h = 6
        x = int(round(fi / 100 * w))
        cv2.line(img, (min(x, w - 1), 0), (min(x, w - 1), h - 1), (255, 255, 0), 1)
        label = np.zeros((h, 70, 3), np.uint8)
        cv2.putText(label, f"{ti:6.2f}s", (2, h - 1), cv2.FONT_HERSHEY_PLAIN,
                    min(1.0, h / 12), (255, 255, 255), 1)
        rows.append(np.hstack([label, img]))
        if len(rows) >= 400:
            break
    cv2.imwrite(str(path), np.vstack(rows))


def write_plot(path, t, f, res, label):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return False
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(t, f, lw=1.2, color="#b33")
    r, te = res["release_s"], res["drain_end_s"]
    ax.axvline(r, color="#f90", lw=2, label=f"release, hit {res['hit_pct']}%")
    ax.axvspan(r, te, color="#3a3", alpha=0.18,
               label=f"poison {res['poison_pct']}% over {res['poison_duration_s']}s")
    ax.set_xlabel("time in video (s)")
    ax.set_ylabel("enemy life (% of bar)")
    ax.set_title(f"{label}: poison/hit = {res['poison_to_hit']}")
    ax.grid(alpha=0.3)
    ax.legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return True


# ---------------------------------------------------------------- commands

def cmd_roi(a):
    cap = open_video(a.video)
    cap.set(cv2.CAP_PROP_POS_MSEC, a.at * 1000)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        sys.exit("Couldn't read a frame at that time; try a smaller --at.")
    out = Path(a.out)
    try:
        title = "Drag a box INSIDE the enemy life bar (not its border), then Enter"
        cv2.namedWindow(title, cv2.WINDOW_NORMAL)
        x, y, w, h = cv2.selectROI(title, frame, showCrosshair=False)
        cv2.destroyAllWindows()
    except cv2.error:
        png = out.with_suffix(".png")
        cv2.imwrite(str(png), frame)
        sys.exit(f"No window available here. Saved {png}; read the bar's pixel box "
                 "from it and pass --roi x,y,w,h to measure.")
    if w == 0 or h == 0:
        sys.exit("No box selected.")
    out.write_text(json.dumps({"x": int(x), "y": int(y), "w": int(w), "h": int(h),
                               "video_size": [frame.shape[1], frame.shape[0]]}, indent=1))
    print(f"Saved {out}: x={x} y={y} w={w} h={h}")


def cmd_measure(a):
    roi = parse_roi(a.roi)
    video = Path(a.video)
    label = a.label or video.stem
    outdir = Path(a.out) if a.out else video.parent
    outdir.mkdir(parents=True, exist_ok=True)
    t, crops = read_crops(str(video), roi)
    if a.start is not None or a.end is not None:
        lo = a.start if a.start is not None else -1
        hi = a.end if a.end is not None else 1e9
        keep = [i for i, ti in enumerate(t) if lo <= ti <= hi]
        t, crops = t[keep], [crops[i] for i in keep]
    centers, fill, share = learn_colours(crops, a.k)
    f = np.array([fill_fraction(c, centers, fill) for c in crops])
    res = analyse(t, f, a.release, a.hit_window, window=a.window)
    res.update({"label": label, "video": video.name, "roi": list(roi), "frames": len(t),
                "fps": round(len(t) / max(t[-1] - t[0], 1e-6), 1),
                "fill_colour_clusters": int(len(fill))})
    if a.max_life:
        for key in ("hit", "poison"):
            res[f"{key}_life"] = round(res[f"{key}_pct"] / 100 * a.max_life)
        res["poison_dps_life"] = round(res["poison_pct_per_s"] / 100 * a.max_life)
    with open(outdir / f"{label}.csv", "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["time_s", "life_pct"])
        wr.writerows([[f"{ti:.4f}", f"{fi:.3f}"] for ti, fi in zip(t, f)])
    (outdir / f"{label}.json").write_text(json.dumps(res, indent=1))
    write_strip(outdir / f"{label}_strip.png", crops, t, f)
    plotted = write_plot(outdir / f"{label}.png", t, f, res, label)
    print(f"{label}: release at {res['release_s']} s")
    print(f"  hit     {res['hit_pct']:6.2f} % of bar")
    print(f"  poison  {res['poison_pct']:6.2f} % over {res['poison_duration_s']} s "
          f"({res['poison_pct_per_s']} %/s)")
    print(f"  poison/hit = {res['poison_to_hit']}")
    for w in res["warnings"]:
        print("  ! " + w)
    print(f"  wrote {label}.json, {label}.csv, {label}_strip.png" + (f", {label}.png" if plotted else "")
          + f" in {outdir}")


def cmd_compare(a):
    runs = [json.loads(Path(p).read_text()) for p in a.files]
    ref = runs[0]
    hdr = f"{'run':<24}{'hit %':>8}{'poison %':>10}{'dur s':>7}{'%/s':>7}{'poison/hit':>12}{'vs first':>10}"
    print(hdr)
    print("-" * len(hdr))
    for r in runs:
        ph, rp = r.get("poison_to_hit"), ref.get("poison_to_hit")
        vs = f"{(ph / rp - 1) * 100:+.0f}%" if ph and rp else "-"
        print(f"{r['label'][:23]:<24}{r['hit_pct']:>8.2f}{r['poison_pct']:>10.2f}"
              f"{r['poison_duration_s']:>7.2f}{r['poison_pct_per_s']:>7.2f}{str(ph):>12}{vs:>10}")
    print()
    print("Read it like this: a support that scales the nova's poison moves poison/hit")
    print("by roughly its own multiplier. Changes under ~10% are noise (bar is a few")
    print("hundred pixels wide). Duration supports also change 'dur s'.")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("roi", help="pick the life bar box on one frame")
    r.add_argument("video")
    r.add_argument("--at", type=float, default=1.0, help="time of the frame to show (s)")
    r.add_argument("--out", default="roi.json")
    r.set_defaults(fn=cmd_roi)
    m = sub.add_parser("measure", help="measure one recording")
    m.add_argument("video")
    m.add_argument("--roi", required=True, help="roi.json or x,y,w,h")
    m.add_argument("--label")
    m.add_argument("--release", type=float, help="release time in s (default: biggest drop)")
    m.add_argument("--hit-window", type=float, default=0.35, help="s after release counted as the hit")
    m.add_argument("--window", type=float, help="fixed s after release to stop counting poison")
    m.add_argument("--start", type=float, help="ignore video before this time (s)")
    m.add_argument("--end", type=float, help="ignore video after this time (s)")
    m.add_argument("--max-life", type=float, help="enemy max life, to convert % into damage")
    m.add_argument("--k", type=int, default=4, help="colour clusters (default 4)")
    m.add_argument("--out", help="output folder (default: next to the video)")
    m.set_defaults(fn=cmd_measure)
    c = sub.add_parser("compare", help="compare measured runs")
    c.add_argument("files", nargs="+")
    c.set_defaults(fn=cmd_compare)
    a = p.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import toolkit
    with toolkit.logged():
        main()
