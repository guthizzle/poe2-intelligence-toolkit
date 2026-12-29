"""Where this installation keeps its private data. Every tool asks here; none hard-codes a private path.

Private data (prices, saved listings, ledger rows, sales, own builds, test results) stays out of Git. It lives in one
folder: the environment variable POE2_DATA_DIR, else "data_dir" in the git-ignored local/paths.json, else the git-ignored
workspace/ in this checkout. Set one of the first two when several machines or sessions share the data.
`python tools/paths.py` prints it. What belongs there: CLAUDE.md, "Where things go".
"""
from __future__ import annotations

import json
import os
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    """The private folder. It may not exist yet: `python tools/setup_toolkit.py` makes it."""
    chosen = os.environ.get("POE2_DATA_DIR")
    local = ROOT / "local" / "paths.json"
    if not chosen and local.exists():
        chosen = json.loads(local.read_text(encoding="utf-8")).get("data_dir")
    if not chosen:
        return ROOT / "workspace"
    path = Path(chosen).expanduser()
    if not path.is_absolute():
        raise SystemExit(f"the private data folder must be a full path, not {chosen!r} (POE2_DATA_DIR or local/paths.json)")
    return path


def private(*parts: str) -> Path:
    return data_dir().joinpath(*parts)


def prices() -> Path:
    """The one folder of dated prices."""
    return private("prices")


def raw(name: str) -> Path:
    """A capture that tools read numbers from: in research/raw where this copy keeps it, else in the private raw/ folder."""
    kept = ROOT / "research" / "raw" / name
    return kept if kept.exists() else private("raw", name)


def write_json(path: Path, data: object, indent: int | None = 1) -> Path:
    """A file for a page that can only read files. It is put in place at once, so that nobody reads half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{path.name}.{secrets.token_hex(3)}.part")
    part.write_text(json.dumps(data, ensure_ascii=False, indent=indent) + "\n", encoding="utf-8", newline="\n")
    part.replace(path)
    return path


_mine: dict[tuple[int, Path], Path] = {}  # the files this process adds to


def adding(path: Path) -> Path:
    """The file to append rows of `path` to. In Git, path itself. In the private folder, a file of this process's own beside
    it (verdicts.20261223-041502-9f3a1c.jsonl), because several sessions appending to one file there can lose rows."""
    if not path.is_relative_to(data_dir()):
        return path
    key = os.getpid(), path
    if key not in _mine:
        _mine[key] = path.with_name(f"{path.stem}.{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}-{secrets.token_hex(3)}{path.suffix}")
    return _mine[key]


def parts(path: Path) -> list[Path]:
    """Every file that holds rows of `path`: itself, then what sessions added beside it. Empty when nothing is saved yet."""
    return [p for p in (path, *sorted(path.parent.glob(f"{path.stem}.*-*{path.suffix}"))) if p.is_file()]


def ledger(name: str) -> list[Path]:
    """Every file with rows of a ledger: the one this toolkit ships, if any, then your own in the private folder."""
    shipped = ROOT / "ledgers" / f"{name}.jsonl"
    return [*([shipped] if shipped.is_file() else []), *parts(private("ledgers", f"{name}.jsonl"))]


def texts(files) -> dict[Path, str]:
    """The text of each of these files that can be read, in their order. Read side by side: a shared folder answers slowly, but many at once."""
    def one(path: Path) -> str | None:
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, ValueError):
            return None
    files = list(files)
    with ThreadPoolExecutor(16) as pool:
        return {p: t for p, t in zip(files, pool.map(one, files)) if t is not None}


def read_all(files) -> list[str]:
    """Like texts(), for files that must all be there: one that can't be read is an error."""
    files = list(files)
    if len(files) < 2:
        return [p.read_text(encoding="utf-8") for p in files]
    with ThreadPoolExecutor(16) as pool:
        return list(pool.map(lambda p: p.read_text(encoding="utf-8"), files))


def new_number(digits: int) -> int:
    """A number for a new row's id that no other session picks too: the millisecond, five random digits, then zeros to count up in."""
    return int(f"{time.time_ns() // 10**6}{secrets.randbelow(10**5):05d}") * 10 ** (digits - 18)


FOLDERS = {"builds": "builds, their guides and shopping lists", "ledgers": "verdicts, combos, PoB corrections and measurements; postmortems/",
           "prices": "dated prices and saved listings", "price-model": "what item_value.py learned from them; made again by itself", "raw": "captures that tools read", "tests": "in-game test results", "sales": "sales", "characters": "the player's own characters as build files",
           "tool-gaps": "tools that fell short", "web-gaps": "data looked up on the web", "logs": "job logs", "receipts": "job receipts"}


def shown(path: Path) -> str:
    """A path as printed: short inside the checkout, whole outside it."""
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        print(f"The private folder of this copy: {data_dir()}")
        for folder, holds in FOLDERS.items():
            print(f"  {folder + '/':<11} {holds}{'' if private(folder).is_dir() else ' (none yet)'}")
