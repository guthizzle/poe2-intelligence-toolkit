#!/usr/bin/env python3
"""Path of Building share codes: the text its Import/Export tab makes, which holds the whole build file.

Usage:
  python tools/share_code.py read <code, or a text file with one> -o <new build.xml>
  python tools/share_code.py make <build.xml>            # prints the code

Works on this machine only: nothing is uploaded, and a link such as pobb.in isn't opened. Every tool that takes a build
file through Pob.load takes a code or a text file with one as well. A code holds everything in the file, notes included.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import contextlib
import re
import sys
import tempfile
import zlib
from collections.abc import Iterator
from pathlib import Path

MOST = 60_000_000   # bytes a code may unpack to; the biggest real build file is about 3 MB
CODE = re.compile(r"[A-Za-z0-9+/_-]{40,}={0,2}")


class CodeError(ValueError):
    pass


def decode(code: str) -> str:
    """The build file in a share code. Says what is wrong with one that can't be read."""
    code = re.sub(r"\s+", "", code)
    if re.match(r"https?://", code):
        raise CodeError("that is a link, not a share code: open it and copy the code")
    if not CODE.fullmatch(code):
        raise CodeError("not a share code")
    code = code.rstrip("=").replace("+", "-").replace("/", "_")
    try:
        unpack = zlib.decompressobj()
        raw = unpack.decompress(base64.urlsafe_b64decode(code + "=" * (-len(code) % 4)), MOST)
    except (zlib.error, binascii.Error):
        raise CodeError("the share code is damaged") from None
    if unpack.unconsumed_tail:
        raise CodeError("the share code unpacks to far more than a build")
    if not unpack.eof:
        raise CodeError("the share code is cut off")
    return raw.decode("utf-8")


def encode(xml: str) -> str:
    return base64.urlsafe_b64encode(zlib.compress(xml.encode("utf-8"), 9)).decode("ascii")


@contextlib.contextmanager
def as_file(build: str | Path) -> Iterator[Path]:
    """The build as a file: itself when it is one, else its code unpacked for as long as it is needed."""
    path = None
    if not CODE.fullmatch(re.sub(r"\s+", "", str(build))) or len(str(build)) < 250 and Path(build).exists():
        path = Path(build)
        if path.suffix.lower() != ".txt":
            yield path
            return
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / f"{path.stem if path else 'share code'}.xml"
        out.write_text(decode(path.read_text(encoding="utf-8") if path else str(build)), encoding="utf-8", newline="")
        yield out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("read")
    r.add_argument("code")
    r.add_argument("-o", "--out", type=Path, required=True)
    m = sub.add_parser("make")
    m.add_argument("build", type=Path)
    a = p.parse_args()
    try:
        if a.cmd == "make":
            print(encode(a.build.read_text(encoding="utf-8")))
            return 0
        if a.out.exists():
            sys.exit(f"{a.out} is there already: give a new name")
        with as_file(a.code) as file:
            a.out.write_bytes(file.read_bytes())
    except (CodeError, OSError) as e:
        sys.exit(str(e))
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
