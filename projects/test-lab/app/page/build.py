#!/usr/bin/env python3
"""Packs the test pool page (the artifact) into a folder ready to publish.

  python projects/test-lab/app/page/build.py <out folder> [--home "<folder on the PC>"]

--home: where the recorder and its results live on the owner's PC, if not in their user folder. Look at the live page first:
it is written there as HOME.
Writes index.html and files.json (the recorder and every test file). The page
puts those files on the owner's PC itself when the owner presses Start.
"""
import argparse
import json
import sys
from pathlib import Path

PAGE = Path(__file__).resolve().parent
APP = PAGE.parent


def main():
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("out", type=Path)
    ask.add_argument("--home", default="")
    args = ask.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    files = {"TestPool.cs": (APP / "TestPool.cs").read_text(encoding="utf-8")}
    for p in sorted((APP / "pool").glob("*.txt")):
        files["pool\\" + p.name] = p.read_text(encoding="utf-8")
    (out / "files.json").write_text(json.dumps(files, indent=0), encoding="utf-8")
    page = (PAGE / "index.html").read_text(encoding="utf-8")
    if page.count('const HOME = "";') != 1:
        sys.exit("index.html has no line for HOME any more: fix build.py")
    (out / "index.html").write_text(page.replace('const HOME = "";', f"const HOME = {json.dumps(args.home)};"), encoding="utf-8")
    print(f"{len(files) - 1} tests packed in {out}")


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
    import toolkit
    with toolkit.logged():
        main()
