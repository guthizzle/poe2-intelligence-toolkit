#!/usr/bin/env python3
"""Self-test for testlab.py on synthetic data with known answers.

  python tests/test_testlab.py      (prints PASS/FAIL lines, exit 1 on failure)

Video/OCR checks are skipped when opencv or tesseract are missing.
"""
from __future__ import annotations

import csv
import io
import shutil
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import testlab  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail else ""))
    if not ok:
        FAILS.append(name)


LOG = """2026/12/21 10:00:00 ***** LOG FILE OPENING *****
2026/12/21 10:00:01 751500000 3ef23181 [DEBUG Client 1] Generating level 79 area "MapCrypt" with seed 123
2026/12/21 10:00:02 751501000 3ef23181 [INFO Client 1] [SCENE] Set Source [Crypt]
2026/12/21 10:00:05 751504000 3ef23181 [INFO Client 1] : Screenshot saved.
2026/12/21 10:00:06 751505500 3ef23181 [INFO Client 1] : Testchar (Lich) is now level 90
2026/12/21 10:00:07 751506250 3ef23181 [INFO Client 1] The Raven: It was only a matter of time.
2026/12/21 10:00:08 751507000 3ef23181 [INFO Client 1] : Testchar has been slain.
2026/12/21 10:00:09 751508000 3ef23181 [WARN Client 1] Atlas input suspension DISABLED
2026/12/21 10:00:10 751509000 3ef23181 [INFO Client 1] @To Someone: hi
2026/12/21 10:00:11 751510000 3ef23181 [INFO Client 1] : AFK mode is now ON. Autoreply "x"
"""

ITEM = """Item Class: Wands
Rarity: Rare
Doom Song
Attuned Wand
--------
Requires: Level 78, 135 Int
--------
Item Level: 81
--------
Grants Skill: Level 20 Mana Drain
--------
+152 to maximum Mana
45% increased Mana Regeneration Rate
Gain 12% of Damage as Extra Lightning Damage
"""


def test_log(tmp: Path):
    p = tmp / "Client.txt"
    p.write_text(LOG, encoding="utf-8")
    evs = testlab.read_log(str(p), None, None, None)
    kinds = [e["kind"] for e in evs]
    check("log kinds", kinds == ["area", "scene", "marker", "levelup", "dialogue", "death", "chat", "marker"], str(kinds))
    lvl = next(e for e in evs if e["kind"] == "area")["fields"]["level"]
    check("log area level", lvl == "79")
    death = next(e for e in evs if e["kind"] == "death")
    check("log t=0 at first marker, ms resolution", death["t_s"] == 3.0, str(death["t_s"]))
    evs2 = testlab.read_log(str(p), "2026/12/21 10:00:06", "2026/12/21 10:00:08", None)
    check("log time window", [e["kind"] for e in evs2] == ["levelup", "dialogue", "death"])


def test_item():
    it = testlab.parse_item(ITEM)
    check("item name/base", it.get("name") == "Doom Song" and it.get("base") == "Attuned Wand")
    check("item class field", it["fields"].get("Item Class") == "Wands")
    mana = next(l for l in it["lines"] if "maximum Mana" in l["text"])
    check("item numbers", mana["numbers"] == [152.0])


def test_steps_compare():
    # regen 100/s sampled at 10 Hz, +487 at 3.0 s, -333 at 6.0 s
    rows, v = [], 1000.0
    for i in range(100):
        t = i / 10
        if i:
            v += 10
        if i == 30:
            v += 487
        if i == 60:
            v -= 333
        rows.append((t, v))
    st = testlab.find_steps(rows, 100)
    sizes = [round(s["size"]) for s in st]
    check("steps net of regen", len(st) == 2 and abs(sizes[0] - 487) <= 15 and abs(sizes[1] + 333) <= 15, str(sizes))
    rows2, v = [], 1000.0
    for i in range(100):
        v += 10 + (487 / 30 if 30 <= i < 60 else 0)
        rows2.append((i / 10, v))
    g = testlab.net_gain(rows2, 3.0, 3.5)
    check("gain over time, net of regen", abs(g["net_gain"] - 487) <= 10, str(g["net_gain"]))
    out = io.StringIO()
    with redirect_stdout(out):
        testlab.main(["compare", "--control", "487", "490", "484", "--variable", "244", "246", "241", "--ratio", "0.6"])
    check("compare verdict", "VERDICT: EFFECT" in out.getvalue(), out.getvalue().splitlines()[-1])
    out = io.StringIO()
    with redirect_stdout(out):
        testlab.main(["classify", "480", "250", "--hypotheses", "full=487", "halved=244"])
    lines = out.getvalue().splitlines()
    check("classify", "-> full" in lines[0] and "-> halved" in lines[1], " / ".join(lines))


def test_video(tmp: Path):
    try:
        import cv2
        import numpy as np
    except ImportError:
        print("SKIP video tests (no opencv)")
        return
    W, H, fps = 640, 360, 30
    # 1) mana number with regen + one pickup
    vid = tmp / "mana.mp4"
    vw = cv2.VideoWriter(str(vid), cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    truth = []
    for i in range(fps * 6):
        t = i / fps
        mana = int(1200 + 50 * t + (487 if t >= 3.0 else 0))
        truth.append((t, mana))
        fr = np.full((H, W, 3), (20, 15, 10), np.uint8)
        cv2.putText(fr, f"{mana}/3501", (420, 300), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (235, 235, 235), 2, cv2.LINE_AA)
        # bar for the fill test
        cv2.rectangle(fr, (40, 30), (40 + int(400 * (1 - t / 12)), 50), (30, 30, 200), -1)
        vw.write(fr)
    vw.release()
    if shutil.which("tesseract"):
        out = tmp / "mana.csv"
        testlab.main(["track", str(vid), "--box", "410,270,200,45", "--mode", "ocr", "--fps", "10", "--out", str(out)])
        rows = [(float(r["t"]), float(r["value"])) for r in csv.DictReader(out.open()) if r["value"] not in ("", "None")]
        exact = sum(1 for t, v in rows if any(abs(t - tt) < 0.02 and v == m for tt, m in truth))
        check("track ocr reads the number", exact >= 0.9 * len(rows) and len(rows) >= 50, f"{exact}/{len(rows)} exact")
        st = testlab.find_steps(rows, 150)
        check("ocr + steps find the +487 pickup", len(st) == 1 and abs(st[0]["size"] - 487) <= 20 and abs(st[0]["t_end"] - 3.0) <= 0.15,
              str([(s['t_end'], s['size']) for s in st]))
    else:
        print("SKIP OCR tests (no tesseract)")
    out = tmp / "bar.csv"
    testlab.main(["track", str(vid), "--box", "40,34,400,12", "--mode", "fill", "--fps", "10", "--out", str(out)])
    rows = [(float(r["t"]), float(r["value"])) for r in csv.DictReader(out.open())]
    err = max(abs(v - 100 * (1 - t / 12)) for t, v in rows)
    check("track fill follows the bar", err <= 1.5, f"max error {err:.2f}%")


def test_app_frames(tmp):
    """The app's frame folders: .jpg files, and frames.csv leaves out redone takes."""
    d = tmp / "strip"
    d.mkdir()
    for tick in (1000, 1050, 1100):
        (d / f"{tick:010d}.jpg").write_bytes(b"")
    (d / "frames.csv").write_text("frame,ms,phase,take\n0000001050.jpg,1050.0,a,2\n0000001100.jpg,1100.0,a,2\n")
    check("redone takes are left out", [f.stem for f in testlab.frame_files(d)] == ["0000001050", "0000001100"])
    check("frame clock starts at the first kept frame", testlab.frames_t0_tick(str(d)) == 1050)


def main():
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        test_log(tmp)
        test_item()
        test_steps_compare()
        test_app_frames(tmp)
        test_video(tmp)
    print(f"\n{'ALL PASS' if not FAILS else str(len(FAILS)) + ' FAILED'}")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
