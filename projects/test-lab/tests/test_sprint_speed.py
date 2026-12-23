"""Synthetic check: a scrolling ground at known speeds is read back correctly."""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "sprint_speed.py")


def make(folder, cry_speed):
    rng = np.random.default_rng(1)
    small = Image.fromarray(rng.integers(0, 255, (180, 900), dtype=np.uint8))
    ground = small.resize((3600, 720), Image.BICUBIC)
    x, n, t = 0.0, 0, 0.0
    with open(os.path.join(folder, "frames.csv"), "w") as f:
        f.write("frame,ms,phase\n")
        for phase, v, secs in (("sprint", 240, 4), ("run", 170, 4), ("cry", cry_speed, 5)):
            for _ in range(int(secs * 15)):
                im = ground.crop((int(x), 60, int(x) + 960, 600)).convert("RGB")
                im.paste((200, 60, 20), (430, 220, 530, 320))  # the character stays put
                name = f"{n:05d}.jpg"
                im.save(os.path.join(folder, name), quality=60)
                f.write(f"{name},{t * 1000:.1f},{phase}\n")
                n += 1
                t += 1 / 15
                x += v / 15


def run(folder):
    r = subprocess.run([sys.executable, TOOL, str(folder), "--cry", "8", "13"], capture_output=True, text=True)
    return r.stdout + r.stderr


def test_sprint_continues(tmp_path):
    make(tmp_path, 240)
    assert "H1 sprint continues" in run(tmp_path)


def test_sprint_ended(tmp_path):
    make(tmp_path, 170)
    assert "H0 sprint ended" in run(tmp_path)
