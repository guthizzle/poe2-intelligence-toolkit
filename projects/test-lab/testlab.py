#!/usr/bin/env python3
"""Read in-game test results from hard data (P-test-lab).

Claude runs this, not the owner. It reads only files: the game's own Client.txt
log, the clipboard text the game copies on Ctrl+C, F8 screenshots and screen
recordings. It never touches the game process or its memory (decision 0011).

Commands:

  log CLIENT_TXT [--since T] [--until T] [--tail-mb 50] [--grep RE] [--json OUT]
      Events from the game log with millisecond ticks: F8 screenshot
      markers, AFK markers, areas (with area level), level ups, deaths,
      passives, NPC dialogue, chat. T is "YYYY/MM/DD HH:MM:SS" (local time).

  item TEXT_FILE [...]
      Parse item or gem text copied with Ctrl+C / Ctrl+Alt+C into fields,
      sections and numbers.

  session FOLDER
      Summarise a capture session written by the test pool app (app/) or capture/capture.ps1: manifest,
      log events, clipboard copies, screenshots and region frames, all on one
      clock.

  ocr IMAGE [...] [--box x,y,w,h | --region NAME] [--regions FILE] [--stats|--numbers]
      Text from a screenshot (or a box in it). --stats pulls "Label: number"
      pairs; with two images it prints what changed. --numbers reads one
      number (or 123/456) from a tight box: the reliable mode for game font.

  frames VIDEO --every 1.0 --out DIR [--start S] [--end S]
      Stills from a recording (for calibrating regions or a visual check).

  track VIDEO --box x,y,w,h | --region NAME  [--mode ocr|fill] [--axis x|y]
              [--fps 10] [--start S] [--end S] --out SERIES.csv
      A number (ocr: e.g. "1234/3501" above the mana globe) or a fill level
      (fill: boss life bar, globe) per frame. Also takes a folder of PNG
      frames from capture.ps1 instead of a video.

  gain SERIES.csv --at T [T ...] --window W [--pre 2] [--align-ms TICK]
      Net change over W seconds after each event time, beyond the trend
      before it (recovery that arrives over time, flasks, pickups).
      --align-ms puts a capture-frame series on the log clock: pass the
      Client.txt tick of the marker and give --at in seconds from it.

  steps SERIES.csv [--min-change N] [--baseline 2.0]
      Sudden changes in a series, net of the steady trend (regen, drain):
      time, size, and the trend rate around it.

  compare --control A B C --variable D E F [--threshold X | --ratio R]
      Control vs variable: mean, spread, difference, and a verdict against
      the protocol's pass/fail threshold. Values are numbers or JSON/CSV
      files with --key.

  classify VALUE [VALUE ...] --hypotheses NAME=X NAME=Y [--tolerance 0.1]
      Which predicted value each measurement matches (within tolerance).

Needs numpy and opencv-python for video/image commands, and the tesseract
binary for OCR. log, item, steps, compare and classify need only Python.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import shutil
import statistics
import subprocess
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_REGIONS = HERE / "capture" / "regions.json"
TS_FMT = "%Y/%m/%d %H:%M:%S"


def cv():
    try:
        import cv2  # noqa: F401
        import numpy  # noqa: F401
    except ImportError:
        sys.exit("This command needs numpy and opencv-python: pip install -r requirements.txt")
    import cv2
    import numpy as np
    return cv2, np


# ------------------------------------------------------------------ Client.txt

LINE = re.compile(r"^(\d{4}/\d\d/\d\d \d\d:\d\d:\d\d) (\d+) (\S+) \[(\w+) Client \d+\] (.*)$")
RULES = [
    ("marker", re.compile(r"^: (Screenshot saved\.)$")),
    ("marker", re.compile(r"^: (AFK mode is now (?:ON|OFF))")),
    ("marker", re.compile(r"^: (DND mode is now (?:ON|OFF))")),
    ("area", re.compile(r'^Generating level (?P<level>\d+) area "(?P<code>[^"]+)" with seed (?P<seed>\d+)')),
    ("scene", re.compile(r"^\[SCENE\] Set Source \[(?P<name>[^\]]+)\]")),
    ("levelup", re.compile(r"^: (?P<char>\S+) \((?P<cls>[^)]+)\) is now level (?P<level>\d+)")),
    ("death", re.compile(r"^: (?P<char>\S+) has been slain\.")),
    ("passive", re.compile(r"^Successfully allocated passive skill id: (?P<pid>[^,]+), name: (?P<name>.+)")),
    ("passive", re.compile(r"^Successfully unallocated passive skill id: (?P<pid>[^,]+), name: (?P<name>.+)")),
    ("join", re.compile(r"^: (?P<char>\S+) has (?:joined|left) the area\.")),
    ("chat", re.compile(r"^(?P<ch>[#$%&@])(?P<who>[^:]+): (?P<msg>.*)")),
    ("system", re.compile(r"^: (?P<msg>.+)")),
    ("dialogue", re.compile(r"^(?P<npc>[A-Z][\w' ,.-]{0,40}): (?P<msg>.+)")),
]


def parse_log_line(line: str) -> dict | None:
    m = LINE.match(line.rstrip("\r\n"))
    if not m:
        return None
    when, tick, src, level, rest = m.groups()
    ev = {"time": when, "tick_ms": int(tick), "src": src, "level": level, "text": rest}
    for kind, rx in RULES:
        mm = rx.match(rest)
        if mm:
            ev["kind"] = kind
            fields = {k: v for k, v in mm.groupdict().items() if v is not None}
            if fields:
                ev["fields"] = fields
            return ev
    ev["kind"] = "other"
    return ev


def read_log(path: str, since: str | None, until: str | None, tail_mb: float | None,
             grep: str | None = None, keep_other: bool = False) -> list[dict]:
    p = Path(path)
    size = p.stat().st_size
    start = 0
    if tail_mb and size > tail_mb * 1e6 and not since:
        start = int(size - tail_mb * 1e6)
    rx = re.compile(grep) if grep else None
    out = []
    with p.open("rb") as fh:
        fh.seek(start)
        if start:
            fh.readline()
        for raw in fh:
            line = raw.decode("utf-8", "replace")
            if since and line[:19] < since:
                continue
            if until and line[:19] > until:
                break
            ev = parse_log_line(line)
            if ev is None:
                continue
            if rx:
                if rx.search(ev["text"]):
                    ev["kind"] = "match"
                    out.append(ev)
                continue
            if ev["kind"] == "other" and not keep_other:
                continue
            out.append(ev)
    # In-game messages (system lines, NPC dialogue) share one source hash
    # (3rd column). Engine lines that merely look like "Name: text" don't.
    game_src = [e["src"] for e in out if e["kind"] in ("system", "marker", "levelup", "death", "join", "chat")]
    if game_src:
        main_src = max(set(game_src), key=game_src.count)
        out = [e for e in out if e["kind"] != "dialogue" or e["src"] == main_src]
    t0 = next((e["tick_ms"] for e in out if e["kind"] == "marker"), out[0]["tick_ms"] if out else 0)
    for e in out:
        e["t_s"] = round((e["tick_ms"] - t0) / 1000.0, 3)
    return out


def cmd_log(a):
    evs = read_log(a.path, a.since, a.until, a.tail_mb, a.grep)
    if a.json:
        Path(a.json).write_text(json.dumps(evs, indent=1, ensure_ascii=False), encoding="utf-8")
    for e in evs:
        print(f"{e['t_s']:>10.3f}s  {e['time']}  {e['kind']:<8} {e['text'][:110]}")
    print(f"{len(evs)} events (t=0 is the first marker).", file=sys.stderr)


# ------------------------------------------------------------------ clipboard item text

NUM = re.compile(r"[-+]?\d+(?:\.\d+)?")


def parse_item(text: str) -> dict:
    text = text.replace("\r\n", "\n").strip()
    sections = [[ln for ln in s.split("\n") if ln.strip()] for s in re.split(r"\n-{4,}\n", text)]
    item: dict = {"sections": sections, "fields": {}, "lines": []}
    head = sections[0] if sections else []
    for ln in head:
        if ":" in ln:
            k, v = ln.split(":", 1)
            item["fields"][k.strip()] = v.strip()
    names = [ln for ln in head if ":" not in ln]
    if names:
        item["name"] = names[0]
        if len(names) > 1:
            item["base"] = names[1]
    for sec in sections[1:]:
        for ln in sec:
            nums = [float(x) for x in NUM.findall(ln)]
            entry = {"text": ln, "numbers": nums}
            if ":" in ln:
                k, v = ln.split(":", 1)
                entry["label"] = k.strip()
                item["fields"].setdefault(k.strip(), v.strip())
            item["lines"].append(entry)
    return item


def cmd_item(a):
    for p in a.paths:
        it = parse_item(Path(p).read_text(encoding="utf-8", errors="replace"))
        print(json.dumps({"file": p, **{k: v for k, v in it.items() if k != "sections"}},
                         indent=1, ensure_ascii=False))


# ------------------------------------------------------------------ OCR

def load_regions(path: str | None) -> dict:
    p = Path(path) if path else DEFAULT_REGIONS
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8")).get("regions", {})


def get_box(a) -> tuple[int, int, int, int] | None:
    if getattr(a, "box", None):
        v = [int(float(x)) for x in a.box.split(",")]
        if len(v) != 4:
            sys.exit("--box is x,y,w,h")
        return tuple(v)  # type: ignore[return-value]
    if getattr(a, "region", None):
        r = load_regions(getattr(a, "regions", None)).get(a.region)
        if not r or "unknown" in json.dumps(r):
            sys.exit(f"Region {a.region!r} is not calibrated in the regions file (see README, calibration).")
        return int(r["x"]), int(r["y"]), int(r["w"]), int(r["h"])
    return None


def prep_for_ocr(img, scale: float = 3.0):
    cv2, np = cv()
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    g = cv2.resize(g, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    _, b = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if b.mean() < 127:  # light text on dark background: make it dark on white
        b = 255 - b
    return cv2.copyMakeBorder(b, 12, 12, 12, 12, cv2.BORDER_CONSTANT, value=255)


def tesseract(img, psm: int = 6, whitelist: str | None = None) -> str:
    cv2, _ = cv()
    if not shutil.which("tesseract"):
        sys.exit("tesseract is not installed (apt install tesseract-ocr).")
    ok, png = cv2.imencode(".png", img)
    cmd = ["tesseract", "stdin", "stdout", "--psm", str(psm)]
    if whitelist:
        cmd += ["-c", f"tessedit_char_whitelist={whitelist}"]
    r = subprocess.run(cmd, input=png.tobytes(), capture_output=True)
    return r.stdout.decode("utf-8", "replace").strip()


STAT = re.compile(r"^(?P<label>[A-Za-z][A-Za-z '%/()-]*?)\s*[:\s]\s*(?P<value>[-+]?\d[\d,]*(?:\.\d+)?)\s*(?P<unit>%|/s|s)?\s*$")


def stats_from_text(text: str) -> dict[str, float]:
    out = {}
    for ln in text.splitlines():
        m = STAT.match(ln.strip())
        if m:
            out[m["label"].strip()] = float(m["value"].replace(",", ""))
    return out


def read_image(path: str):
    cv2, _ = cv()
    img = cv2.imread(path)
    if img is None:
        sys.exit(f"Can't read image {path}")
    return img


def crop(img, box):
    if box is None:
        return img
    x, y, w, h = box
    if y + h > img.shape[0] or x + w > img.shape[1]:
        sys.exit(f"Box {box} is outside the {img.shape[1]}x{img.shape[0]} image (other resolution?).")
    return img[y:y + h, x:x + w]


def cmd_ocr(a):
    box = get_box(a)
    results = []
    for p in a.paths:
        c = crop(read_image(p), box)
        if a.numbers:
            v, mx = ocr_number(c)
            results.append({"file": p, "value": v, "max": mx})
            continue
        txt = tesseract(prep_for_ocr(c, a.scale), a.psm)
        res = {"file": p, "text": txt}
        if a.stats:
            res["stats"] = stats_from_text(txt)
        results.append(res)
    if a.stats and len(results) == 2:
        s0, s1 = results[0]["stats"], results[1]["stats"]
        print(f"{'stat':<40} {'A':>12} {'B':>12} {'B-A':>10}")
        for k in sorted(set(s0) | set(s1)):
            v0, v1 = s0.get(k), s1.get(k)
            d = "" if v0 is None or v1 is None else f"{v1 - v0:+.2f}"
            print(f"{k:<40} {str(v0):>12} {str(v1):>12} {d:>10}")
    else:
        print(json.dumps(results, indent=1, ensure_ascii=False))


# ------------------------------------------------------------------ video / frames

def frame_files(folder: Path) -> list[Path]:
    """<ms>.png (capture.ps1) or <ms>.jpg (the test pool app), in time order. A
    frames.csv beside them leaves out the takes that were redone."""
    files = [f for f in folder.iterdir() if f.suffix in (".png", ".jpg")]
    lst = folder / "frames.csv"
    if lst.exists():
        keep = {r["frame"] for r in csv.DictReader(lst.open(encoding="utf-8-sig"))}
        files = [f for f in files if f.name in keep]
    return sorted(files, key=lambda f: int(re.sub(r"\D", "", f.stem) or 0))


def frames_t0_tick(src: str) -> float | None:
    p = Path(src)
    if not p.is_dir():
        return None
    ticks = [int(re.sub(r"\D", "", f.stem) or 0) for f in frame_files(p)]
    return float(min(ticks)) if ticks else None


def iter_frames(src: str, fps: float | None, start: float, end: float | None):
    """Yield (t_seconds, frame). src is a video file or a folder of frames
    named <ms>.png or <ms>.jpg (frame_files)."""
    cv2, _ = cv()
    p = Path(src)
    if p.is_dir():
        files = frame_files(p)
        if not files:
            sys.exit(f"No frames in {src}")
        t0 = int(re.sub(r"\D", "", files[0].stem))
        for f in files:
            t = (int(re.sub(r"\D", "", f.stem)) - t0) / 1000.0
            if t < start or (end is not None and t > end):
                continue
            yield t, cv2.imread(str(f))
        return
    cap = cv2.VideoCapture(src)
    if not cap.isOpened():
        sys.exit(f"Can't open video {src}")
    vfps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    step = max(1, round(vfps / fps)) if fps else 1
    if start:
        cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    i = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        ms = cap.get(cv2.CAP_PROP_POS_MSEC)
        t = ms / 1000.0 if ms > 0 else start + i / vfps
        i += 1
        if end is not None and t > end:
            break
        if (i - 1) % step:
            continue
        yield t, frame
    cap.release()


def cmd_frames(a):
    cv2, _ = cv()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for t, fr in iter_frames(a.video, 1.0 / a.every, a.start, a.end):
        cv2.imwrite(str(out / f"frame_{t:08.2f}s.png"), fr)
        n += 1
    print(f"Wrote {n} frames to {out}")


SLASH = re.compile(r"(\d[\d,]*)\s*/\s*(\d[\d,]*)")


def ocr_number(img) -> tuple[float | None, float | None]:
    txt = tesseract(prep_for_ocr(img), psm=7, whitelist="0123456789/,")
    m = SLASH.search(txt)
    if m:
        return float(m[1].replace(",", "")), float(m[2].replace(",", ""))
    nums = re.findall(r"\d[\d,]*", txt)
    return (float(nums[0].replace(",", "")) if nums else None), None


def fill_level(img, ref_hsv, axis: str, tol: float) -> float:
    """% of the box (from the 'full' end) filled with the reference colour."""
    cv2, np = cv()
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.int16)
    dh = np.abs(hsv[..., 0] - ref_hsv[0])
    dh = np.minimum(dh, 180 - dh)
    match = (dh <= 12) & (np.abs(hsv[..., 1] - ref_hsv[1]) <= tol * 255) & (hsv[..., 2] >= ref_hsv[2] * 0.45)
    if axis == "x":
        lines = match.mean(0) >= 0.5          # columns, full end on the left
    else:
        lines = match.mean(1)[::-1] >= 0.5    # rows, full end at the bottom
    if not lines.any():
        return 0.0
    # contiguous run from the full end, allowing 1-pixel gaps (text overlays)
    n, gap = 0, 0
    for v in lines:
        if v:
            n += 1 + gap
            gap = 0
        else:
            gap += 1
            if gap > max(2, len(lines) // 50):
                break
    return 100.0 * n / len(lines)


def cmd_track(a):
    cv2, np = cv()
    box = get_box(a)
    if box is None:
        sys.exit("track needs --box or --region")
    rows, cache, ref = [], {}, None
    for t, fr in iter_frames(a.video, a.fps, a.start, a.end):
        c = crop(fr, box)
        if a.mode == "ocr":
            key = hashlib.md5(prep_for_ocr(c, 1.0).tobytes()).hexdigest()
            if key not in cache:
                cache[key] = ocr_number(c)
            v, mx = cache[key]
            rows.append((round(t, 3), v, mx))
        else:
            if ref is None:
                hsv = cv2.cvtColor(c, cv2.COLOR_BGR2HSV)
                edge = hsv[:, : max(2, c.shape[1] // 25)] if a.axis == "x" else hsv[-max(2, c.shape[0] // 25):, :]
                ref = np.median(edge.reshape(-1, 3), axis=0)
            rows.append((round(t, 3), round(fill_level(c, ref, a.axis, a.tol), 3), None))
    with open(a.out, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["t", "value", "max"])
        w.writerows(rows)
    t0 = frames_t0_tick(a.video)
    if t0 is not None:  # frame folder from capture.ps1: same ms clock as Client.txt
        Path(a.out).with_suffix(".meta.json").write_text(json.dumps({"t0_tick_ms": t0}))
    good = [r for r in rows if r[1] is not None]
    print(f"{len(rows)} samples, {len(good)} read, {len(cache) or len(rows)} distinct crops -> {a.out}")
    if a.mode == "ocr" and len(good) < 0.8 * len(rows):
        print("WARNING: under 80% of frames read. Check the box with `frames` and recalibrate.")


# ------------------------------------------------------------------ series analysis

def read_series(path: str) -> list[tuple[float, float]]:
    out = []
    with open(path, newline="") as fh:
        for r in csv.DictReader(fh):
            if r.get("value") not in (None, "", "None"):
                out.append((float(r["t"]), float(r["value"])))
    return out


def median3(v: list[float]) -> list[float]:
    return [statistics.median(v[max(0, i - 1): i + 2]) for i in range(len(v))]


def find_steps(series, min_change: float, baseline_s: float = 2.0, merge_s: float = 0.4):
    """Steps = sample-to-sample changes that stand out from the local trend.

    The trend (regen, steady drain) is the median per-second change in the
    `baseline_s` seconds around each sample; a step is the part of a change
    beyond it, at least min_change. Neighbouring step samples within merge_s
    are one step."""
    t = [s[0] for s in series]
    v = median3([s[1] for s in series])
    rate = [0.0] * len(v)
    for i in range(1, len(v)):
        lo, hi = t[i] - baseline_s / 2, t[i] + baseline_s / 2
        rs = [(v[j] - v[j - 1]) / (t[j] - t[j - 1]) for j in range(1, len(v))
              if lo <= t[j] <= hi and t[j] > t[j - 1]]
        rate[i] = statistics.median(rs) if rs else 0.0
    steps = []
    for i in range(1, len(v)):
        dt = t[i] - t[i - 1]
        resid = (v[i] - v[i - 1]) - rate[i] * dt
        if abs(resid) >= min_change:
            if steps and t[i - 1] - steps[-1]["t_end"] <= merge_s and math.copysign(1, resid) == math.copysign(1, steps[-1]["size"]):
                steps[-1]["size"] += resid
                steps[-1]["t_end"] = t[i]
                steps[-1]["after"] = v[i]
            else:
                steps.append({"t_start": t[i - 1], "t_end": t[i], "before": v[i - 1], "after": v[i],
                              "size": resid, "trend_per_s": rate[i]})
    # Re-measure each step on the raw values: level just before and just
    # after, each brought to the step's midpoint along the trend.
    raw = [s[1] for s in series]
    for s in steps:
        tc = (s["t_start"] + s["t_end"]) / 2
        r = s["trend_per_s"]
        pre = [raw[j] - r * (t[j] - tc) for j in range(len(t)) if s["t_start"] - 0.6 <= t[j] <= s["t_start"]]
        post = [raw[j] - r * (t[j] - tc) for j in range(len(t)) if s["t_end"] <= t[j] <= s["t_end"] + 0.6]
        if pre and post:
            s["size"] = statistics.median(post) - statistics.median(pre)
        s["size"] = round(s["size"], 2)
        s["trend_per_s"] = round(r, 2)
    return steps


def cmd_steps(a):
    st = find_steps(read_series(a.series), a.min_change, a.baseline)
    print(f"{'start s':>8} {'end s':>8} {'before':>9} {'after':>9} {'step (net)':>11} {'trend/s':>9}")
    for s in st:
        print(f"{s['t_start']:>8.2f} {s['t_end']:>8.2f} {s['before']:>9.1f} {s['after']:>9.1f} {s['size']:>+11.1f} {s['trend_per_s']:>9.1f}")
    if a.json:
        Path(a.json).write_text(json.dumps(st, indent=1))


def net_gain(series, at: float, window: float, pre: float = 2.0) -> dict:
    """Change over [at, at+window] beyond the trend measured in [at-pre, at].

    For gains that arrive over time (recovery over 3 s, a flask) rather than
    as one step. `at` is usually an F8 marker time from the log."""
    t = [s[0] for s in series]
    v = [s[1] for s in series]
    before = [(t[i], v[i]) for i in range(len(t)) if at - pre <= t[i] < at]
    if len(before) < 3:
        sys.exit(f"Not enough samples in the {pre} s before t={at}")
    n = len(before)
    mt = sum(x for x, _ in before) / n
    mv = sum(y for _, y in before) / n
    den = sum((x - mt) ** 2 for x, _ in before) or 1.0
    rate = sum((x - mt) * (y - mv) for x, y in before) / den
    v0 = mv + rate * (at - mt)
    after = [v[i] for i in range(len(t)) if at + window - 0.3 <= t[i] <= at + window + 0.3]
    if not after:
        sys.exit(f"No samples around t={at + window}")
    v1 = statistics.median(after)
    return {"at": at, "window": window, "trend_per_s": round(rate, 2), "start": round(v0, 1),
            "end": round(v1, 1), "net_gain": round(v1 - v0 - rate * window, 1)}


def cmd_gain(a):
    series = read_series(a.series)
    if a.align_ms is not None:  # series t in ms ticks (capture frames) -> seconds from marker
        series = [((x * 1000.0 + series_t0(a.series) - a.align_ms) / 1000.0, y) for x, y in series]
    out = [net_gain(series, at, a.window, a.pre) for at in a.at]
    for g in out:
        print(json.dumps(g))
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1))


def series_t0(path: str) -> float:
    meta = Path(path).with_suffix(".meta.json")
    return json.loads(meta.read_text())["t0_tick_ms"] if meta.exists() else 0.0


def load_values(items: list[str], key: str | None) -> list[float]:
    vals = []
    for it in items:
        p = Path(it)
        if p.exists() and p.suffix == ".json":
            d = json.loads(p.read_text())
            vals += [float(x[key]) for x in d] if isinstance(d, list) else [float(d[key])]
        elif p.exists() and p.suffix == ".csv":
            with p.open() as fh:
                vals += [float(r[key or "value"]) for r in csv.DictReader(fh) if r.get(key or "value")]
        else:
            vals.append(float(it))
    return vals


def summary(v: list[float]) -> dict:
    return {"n": len(v), "mean": statistics.fmean(v), "sd": statistics.stdev(v) if len(v) > 1 else 0.0,
            "min": min(v), "max": max(v)}


def cmd_compare(a):
    c, x = load_values(a.control, a.key), load_values(a.variable, a.key)
    sc, sx = summary(c), summary(x)
    diff = sx["mean"] - sc["mean"]
    ratio = sx["mean"] / sc["mean"] if sc["mean"] else float("nan")
    noise = max(sc["max"] - sc["min"], 3 * sc["sd"])
    se = math.sqrt((sc["sd"] ** 2) / sc["n"] + (sx["sd"] ** 2) / sx["n"]) if sc["n"] > 1 and sx["n"] > 1 else float("nan")
    tval = diff / se if se and not math.isnan(se) else float("nan")
    print(f"control : n={sc['n']} mean={sc['mean']:.3f} sd={sc['sd']:.3f} range={sc['min']:.3f}..{sc['max']:.3f}")
    print(f"variable: n={sx['n']} mean={sx['mean']:.3f} sd={sx['sd']:.3f} range={sx['min']:.3f}..{sx['max']:.3f}")
    print(f"difference {diff:+.3f}  ratio {ratio:.3f}  control noise {noise:.3f}  Welch t {tval:.2f}")
    beyond_noise = abs(diff) > noise
    verdict = []
    if a.threshold is not None:
        verdict.append(f"|diff| {'>=' if abs(diff) >= a.threshold else '<'} threshold {a.threshold}")
        passed = abs(diff) >= a.threshold and beyond_noise
    elif a.ratio is not None:
        verdict.append(f"ratio {ratio:.3f} vs threshold {a.ratio}")
        passed = (ratio >= a.ratio if a.ratio >= 1 else ratio <= a.ratio) and beyond_noise
    else:
        passed = beyond_noise
    verdict.append("difference is beyond control noise" if beyond_noise else "difference is within control noise")
    print("VERDICT:", "EFFECT" if passed else "NO EFFECT", "-", "; ".join(verdict))
    if sc["n"] < 2:
        print("WARNING: one control run gives no noise estimate; the protocol needs at least 2.")


def cmd_classify(a):
    hyps = {}
    for h in a.hypotheses:
        k, v = h.split("=", 1)
        hyps[k] = float(v)
    for v in load_values(a.values, a.key):
        best = min(hyps, key=lambda k: abs(v - hyps[k]))
        err = abs(v - hyps[best]) / abs(hyps[best]) if hyps[best] else abs(v)
        ok = err <= a.tolerance
        others = ", ".join(f"{k} {abs(v - x) / abs(x) * 100 if x else 0:.0f}% off" for k, x in hyps.items() if k != best)
        print(f"{v:>10.2f} -> {best if ok else 'NONE'} ({err * 100:.1f}% off {best}; {others})")


# ------------------------------------------------------------------ session folder

def cmd_session(a):
    root = Path(a.folder)
    man = json.loads((root / "manifest.json").read_text(encoding="utf-8-sig")) if (root / "manifest.json").exists() else {}
    print(json.dumps(man, indent=1))
    t0 = None
    log = root / "client.txt"
    if log.exists():
        evs = read_log(str(log), None, None, None)
        t0 = next((e for e in evs if e["kind"] == "marker"), None)
        print(f"\nLog: {len(evs)} events")
        for e in evs:
            print(f"  {e['t_s']:>9.3f}s {e['kind']:<8} {e['text'][:100]}")
    clip = root / "clipboard.jsonl"
    if clip.exists():
        print("\nClipboard copies:")
        for ln in clip.read_text(encoding="utf-8-sig").splitlines():
            if not ln.strip():
                continue
            c = json.loads(ln)
            it = parse_item(c["text"])
            print(f"  {c.get('time')}  {c.get('label', ''):<10} {it.get('name', '?')} | {it.get('base', '')} | {len(it['lines'])} lines")
    frames = root / "frames"
    if frames.exists():
        for sub in sorted(p for p in frames.iterdir() if p.is_dir()):
            n = len(frame_files(sub))
            print(f"\nFrames: {sub.name}: {n} (track with: testlab.py track {sub} --box x,y,w,h ...)")
    shots = sorted(root.glob("screenshots/*.png"))
    if shots:
        print(f"\nScreenshots: {len(shots)}")
    if t0:
        print(f"\nClock: t=0 is the first marker at {t0['time']} (tick {t0['tick_ms']}).")


# ------------------------------------------------------------------ main

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)

    p = sp.add_parser("log")
    p.add_argument("path")
    p.add_argument("--since")
    p.add_argument("--until")
    p.add_argument("--tail-mb", type=float, default=50)
    p.add_argument("--grep")
    p.add_argument("--json")
    p.set_defaults(fn=cmd_log)

    p = sp.add_parser("item")
    p.add_argument("paths", nargs="+")
    p.set_defaults(fn=cmd_item)

    p = sp.add_parser("session")
    p.add_argument("folder")
    p.set_defaults(fn=cmd_session)

    for name, fn in (("ocr", cmd_ocr), ("track", cmd_track)):
        p = sp.add_parser(name)
        if name == "ocr":
            p.add_argument("paths", nargs="+")
            p.add_argument("--stats", action="store_true")
            p.add_argument("--numbers", action="store_true", help="digits only (tight box round one number or 123/456)")
            p.add_argument("--scale", type=float, default=3.0)
            p.add_argument("--psm", type=int, default=6)
        else:
            p.add_argument("video")
            p.add_argument("--mode", choices=["ocr", "fill"], default="ocr")
            p.add_argument("--axis", choices=["x", "y"], default="x")
            p.add_argument("--tol", type=float, default=0.35)
            p.add_argument("--fps", type=float, default=10)
            p.add_argument("--start", type=float, default=0.0)
            p.add_argument("--end", type=float)
            p.add_argument("--out", required=True)
        p.add_argument("--box")
        p.add_argument("--region")
        p.add_argument("--regions")
        p.set_defaults(fn=fn)

    p = sp.add_parser("frames")
    p.add_argument("video")
    p.add_argument("--every", type=float, default=1.0)
    p.add_argument("--start", type=float, default=0.0)
    p.add_argument("--end", type=float)
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_frames)

    p = sp.add_parser("steps")
    p.add_argument("series")
    p.add_argument("--min-change", type=float, required=True)
    p.add_argument("--baseline", type=float, default=2.0)
    p.add_argument("--json")
    p.set_defaults(fn=cmd_steps)

    p = sp.add_parser("gain")
    p.add_argument("series")
    p.add_argument("--at", type=float, nargs="+", required=True, help="event times (s, series clock)")
    p.add_argument("--window", type=float, required=True)
    p.add_argument("--pre", type=float, default=2.0)
    p.add_argument("--align-ms", type=float, help="Client.txt tick of t=0 (marker) to put frame series on the log clock")
    p.add_argument("--json")
    p.set_defaults(fn=cmd_gain)

    p = sp.add_parser("compare")
    p.add_argument("--control", nargs="+", required=True)
    p.add_argument("--variable", nargs="+", required=True)
    p.add_argument("--key")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--threshold", type=float)
    g.add_argument("--ratio", type=float)
    p.set_defaults(fn=cmd_compare)

    p = sp.add_parser("classify")
    p.add_argument("values", nargs="+")
    p.add_argument("--hypotheses", nargs="+", required=True)
    p.add_argument("--tolerance", type=float, default=0.10)
    p.add_argument("--key")
    p.set_defaults(fn=cmd_classify)

    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import toolkit
    with toolkit.logged():
        main()
