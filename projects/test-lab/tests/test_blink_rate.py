"""Synthetic check: camera jumps at a known interval are read back."""
import os
import subprocess
import sys

import numpy as np
import pytest
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "blink_rate.py")


@pytest.mark.parametrize("period", [0.56, 0.88])
def test_period(tmp_path, period):
    rng = np.random.default_rng(1)
    ground = Image.fromarray(rng.integers(0, 255, (180, 1000), dtype=np.uint8)).resize((8000, 1440), Image.BICUBIC)
    x, n, fps = 0.0, 0, 30
    with open(tmp_path / "frames.csv", "w") as f:
        f.write("frame,ms,phase\n")
        for phase, secs in (("run", 4), ("blink", 11)):
            due = period
            for i in range(secs * fps):
                x += 100 / fps
                if phase == "blink" and i / fps >= due:
                    x += 300
                    due += period
                name = f"{n:05d}.jpg"
                left = int(x) % 7000
                ground.crop((left, 60, left + 960, 600)).save(tmp_path / name, quality=60)
                f.write(f"{name},{n / fps * 1000:.1f},{phase}\n")
                n += 1
    out = subprocess.run([sys.executable, TOOL, str(tmp_path)], capture_output=True, text=True).stdout
    assert abs(float(out.split("median ")[1].split()[0]) - period) < 0.05
