#!/usr/bin/env python3
"""Packs the test pool page (the artifact) into a folder ready to publish.

  python projects/test-lab/app/page/build.py <out folder>

Writes index.html and files.json (the recorder and every test file). The page
puts those files on the owner's PC itself when the owner presses Start.
"""
import json
import shutil
import sys
from pathlib import Path

PAGE = Path(__file__).resolve().parent
APP = PAGE.parent


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    files = {"TestPool.cs": (APP / "TestPool.cs").read_text(encoding="utf-8")}
    for p in sorted((APP / "pool").glob("*.txt")):
        files["pool\\" + p.name] = p.read_text(encoding="utf-8")
    (out / "files.json").write_text(json.dumps(files, indent=0), encoding="utf-8")
    shutil.copy(PAGE / "index.html", out / "index.html")
    print(f"{len(files) - 1} tests packed in {out}")


if __name__ == "__main__":
    main()
