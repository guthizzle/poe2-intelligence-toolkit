#!/usr/bin/env python3
"""Ties each generated dataset in data/ to its source, so a hand edit or a stale build shows up in tools/check.py.

  python tools/datasets.py                         what each dataset was built from, and any problem
  python tools/datasets.py stamp data/uniques      accept the files as they are (after a deliberate hand fix)

Every build script calls stamp(), which writes data/<name>/_source.json beside the files it built:

  {"built_from": ["raw/2026-12-23_repoe-poe2-items.jsonl", "repoe-poe2@789d4e61846b"], "code": "0123456789ab", "fingerprint": "0123456789abcdef"}

"code" is the version of the scripts that built it, for the tables in BUILT_BY. A source is a file in research/raw/ or a pin in vendor/*.lock with the commit it was at. A dataset that stays on
an older pin on purpose says so by hand, and stamp() keeps the line while it applies:

  "keeps_older": {"pob-poe2@0123456789ab": "<why it is not rebuilt yet>"}

The fingerprint covers every file in the folder except README.md and _source.json. data/prices has its own
append-only check.
It catches accidents, not someone who stamps a wrong edit. Stdlib only.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA, RAW, VENDOR = ROOT / "data", ROOT / "research" / "raw", ROOT / "vendor"
BUILD = {
    "achievements-1_0": "get.py achievements --replace",
    "affinities": "get.py affinities --replace",
    "ascendancies": "ascendancy_build.py",
    "atlas-passives-1_0": "get.py atlas --replace",
    "atlas-tree": "get.py atlas_tree",
    "buffs": "get.py buffs --replace",
    "client-stats": "get.py client_stats --replace",
    "conditions": "get.py conditions --replace",
    "game-constants-1_0": "get.py constants --replace",
    "hideout-decorations": "get.py decorations --replace",
    "item-bases": "item_catalogue_build.py <repoe jsonl> <poe2db jsonl> --weights <later poe2db jsonl>",
    "item-mods": "item_catalogue_build.py <repoe jsonl> <poe2db jsonl> --weights <later poe2db jsonl>",
    "npc-dialogue": "get.py dialogue --replace",
    "monsters-1_0": "get.py monsters --replace",
    "keywords": "get.py keywords --replace",
    "ladder": "ladder_build.py, ladder_tree_build.py or creators_build.py <raw jsonl>",
    "passive-tree-diff-0_5-to-1_0": "tree_diff.py 0_5 1_0",
    "passives-1_0": "passives_build.py",
    "passive-weights": "tree_weights.py combine data/passive-weights/weights.jsonl",
    "skill-gems-1_0": "gem_catalogue.py",
    "pob-facts": "get.py pob_facts --replace",
    "stonefist": "get.py stonefist",
    "trade": "trade_data_build.py <raw note> <saved results>",
    "uniques": "uniques_build.py <raw jsonl>",
    "wombgift-rates": "get.py wombgift_rates --replace",
    "wombgift-tree": "get.py wombgift_tree",
    "world-areas-1_0": "get.py areas --replace",
}
# The scripts whose code decides what a table holds, where every copy builds it from the pins alone: with other code it is built again.
BUILT_BY = {
    "affinities": ("affinities_build.py",),
    "ascendancies": ("ascendancy_build.py",),
    "conditions": ("conditions_build.py", "pob/conditions.lua"),
    "keywords": ("keywords_build.py",),
    "passives-1_0": ("passives_build.py",),
    "pob-facts": ("pob_facts.py",),
    "skill-gems-1_0": ("gem_catalogue.py",),
    "uniques": ("pob_uniques_capture.py", "uniques_build.py"),
}
STAMP = "_source.json"
OWN_CHECK = {"prices"}
DATED = {"ladder", "passive-weights"}  # measured at one moment: each keeps the pin it was built with when the pin moves
PIN = re.compile(r"([a-z0-9\-]+)@([0-9a-f]{12})")


def count(path: Path) -> int:
    """How many rows a data file holds."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".jsonl":
        return sum(1 for line in text.splitlines() if json.loads(line))
    if path.suffix == ".md":  # one table row a line; a heading and a rule start each table
        lines = [x for x in text.splitlines() if x.startswith("|")]
        return len(lines) - 2 * sum(x.startswith("|---") for x in lines)
    with open(path, encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.reader(f, delimiter="\t" if path.suffix == ".tsv" else ",")) - 1


def pins() -> dict[str, str]:
    """{name: commit} of every pinned source."""
    out = {}
    for lock in VENDOR.glob("*.lock"):
        d = json.loads(lock.read_text(encoding="utf-8"))
        for name, source in [(s["name"], s) for s in d["sources"]] if "sources" in d else [(lock.stem, d)]:
            out[name] = source["commit"][:12]
    return out


def pin(name: str) -> str:
    """The pinned source as built_from writes it."""
    return f"{name}@{pins()[name]}"


def code_of(name: str) -> str:
    """The version of the scripts that build this table, "" when nobody keeps track of it."""
    texts = [(ROOT / "tools" / script).read_bytes().replace(b"\r\n", b"\n") for script in BUILT_BY.get(name, ())]
    return hashlib.sha256(b"\0".join(texts)).hexdigest()[:12] if texts else ""


def other_code(folder: Path) -> bool:
    """The table was built by an older version of its scripts. One from before this was written down doesn't say, and counts as older too.
    A table that also holds a capture of your own can't be built again from the pins, so it stays."""
    was = read(folder)
    return was.get("code", "") != code_of(folder.name) and not any(s.endswith(".jsonl") for s in was.get("built_from", []))


def files(folder: Path) -> list[Path]:
    """The built files: everything but the hand-written README and the stamp."""
    return sorted((p for p in folder.rglob("*") if p.is_file() and p not in (folder / "README.md", folder / STAMP) and "__pycache__" not in p.parts),
                  key=lambda p: p.relative_to(folder).as_posix())


def fingerprint(folder: Path) -> str:
    total = hashlib.sha256()
    for p in files(folder):
        content = p.read_bytes()
        if b"\0" not in content[:8000]:  # Windows checkouts may turn line ends into \r\n
            content = content.replace(b"\r\n", b"\n")
        total.update(f"{p.relative_to(folder).as_posix()}\0{hashlib.sha256(content).hexdigest()}\n".encode())
    return total.hexdigest()[:16]


def read(folder: Path) -> dict:
    """The dataset's stamp, empty when it has none."""
    path = folder / STAMP
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def stamp(folder: Path | str, sources: list[Path | str] | None = None, add: bool = False) -> None:
    """Record what the dataset was built from and what its files are now. `add` keeps the other sources, for a
    dataset built in parts; without `sources` only the fingerprint is renewed."""
    folder = DATA / folder if isinstance(folder, str) else folder
    was = read(folder)
    temp = Path(tempfile.gettempdir()).resolve()  # first-run setup reads the pin into a temporary file: the pin is the source
    names = [f"raw/{s.name}" if isinstance(s, Path) else s for s in sources or []
             if not isinstance(s, Path) or (RAW / s.name).exists() or temp not in s.resolve().parents]
    if add or not sources:
        names += [s for s in was.get("built_from", []) if s not in names]
    if not names:
        raise SystemExit(f"{folder.name}: what it was built from is unknown; run its build script")
    current = {f"{name}@{commit}" for name, commit in pins().items()}
    keeps = {s: why for s, why in was.get("keeps_older", {}).items() if s in names and s not in current}
    now = {"built_from": sorted(names), "keeps_older": keeps, "code": code_of(folder.name) if sources else was.get("code", ""), "fingerprint": fingerprint(folder)}
    (folder / STAMP).write_text(json.dumps({k: v for k, v in now.items() if v}, indent=1, ensure_ascii=False) + "\n",
                                encoding="utf-8", newline="\n")


def renew() -> str:
    """The command that brings this copy's own game tables to the pins: your saved ones when there are any, else built here."""
    import paths
    return "python tools/setup_toolkit.py" + ("" if paths.private("tables.tar.gz").exists() else " --rebuild")


def old_tables() -> list[str]:
    """Tables Git leaves out that were built from an older pin or by older code: merging main moves the pins and the code, and not these."""
    out, now = [], pins()
    for folder in sorted(p for p in DATA.iterdir() if p.is_dir() and p.name not in OWN_CHECK | DATED):
        was = read(folder) if files(folder) else {}
        old = [s for s in was.get("built_from", []) if (m := PIN.fullmatch(s)) and now.get(m[1], m[2]) != m[2] and s not in was.get("keeps_older", {})]
        if (old or was and other_code(folder)) and not in_git(folder):
            out.append(folder.name)
    return out


def in_git(folder: Path) -> bool:
    """False for a table this copy keeps out of Git."""
    return subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", f"data/{folder.name}/{STAMP}"], capture_output=True).returncode != 0


def problems() -> list[str]:
    """Datasets whose files or source don't match their stamp. One that isn't here at all is skipped."""
    out, now = [], pins()
    for folder in sorted(p for p in DATA.iterdir() if p.is_dir()):
        if folder.name in OWN_CHECK or not files(folder):
            continue
        where = f"data/{folder.name}"
        rebuild = f"rebuild with: python tools/{BUILD.get(folder.name, '<its build script>')}"
        was = read(folder)
        if not was.get("built_from") or not was.get("fingerprint"):
            out.append(f"{where}: no {STAMP} says what it was built from; {rebuild}")
            continue
        if was["fingerprint"] != fingerprint(folder):
            out.append(f"{where}: its files are not the ones that were built. To undo an accident: git checkout origin/main -- "
                       f"data/{folder.name}. After new source data, {rebuild}. After a deliberate hand fix: "
                       f"python tools/datasets.py stamp data/{folder.name}")
        # A dataset you added to a copy that keeps it out of Git: its captures aren't in that copy either.
        tracked = in_git(folder)
        stays = was.get("keeps_older", {})
        for source in was["built_from"]:
            m = PIN.fullmatch(source)
            if m and m[1] not in now:
                out.append(f"{where}: built_from names {source}, but vendor/ has no pin called {m[1]}")
            elif m and now[m[1]] != m[2] and source not in stays and folder.name not in DATED:
                out.append(f"{where}: built from {source}, but the pin is now {now[m[1]]}; "
                           f"{rebuild if tracked else 'load or build the new ones with: ' + renew()}, or say why it stays: "
                           f'"keeps_older": {{"{source}": "<reason>"}} in {where}/{STAMP}')
            elif not m and tracked and not (RAW / source.removeprefix("raw/")).is_file():
                out.append(f"{where}: built_from names {source}, which is not in research/raw/; {rebuild}")
    return out


def raw_changes() -> tuple[list[str], list[str]]:
    """(problems, warnings) for raw captures that differ from main. Data files never change once merged; notes in
    Markdown have been corrected in place before, so they only warn. Empty without git or origin/main."""
    def git(*args: str) -> str:
        p = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8")
        return p.stdout if p.returncode == 0 else ""

    base = git("merge-base", "origin/main", "HEAD").strip()
    if not base:
        return [], []
    bad, warnings = [], []
    listed = git("-c", "core.quotepath=off", "diff", "--name-status", "--no-renames", "--diff-filter=MDT", base, "--", "research/raw")
    for line in listed.splitlines():
        how, path = line.split("\t", 1)
        did = "removed" if how == "D" else "changed"
        if path.endswith("INDEX.md"):
            continue
        if path.endswith(".md"):
            warnings.append(f"{path}: a merged raw note was {did}. Fine for a front matter mistake; otherwise land a new entry")
        else:
            bad.append(f"{path}: a merged raw capture was {did}, and captures never change. Put it back with: "
                       f"git checkout {base[:12]} -- {path}   and land new data as a new file")
    return bad, warnings


def main(args: list[str]) -> int:
    if args[:1] == ["stamp"] and len(args) == 2:
        folder = (ROOT / args[1]).resolve() if (ROOT / args[1]).is_dir() else Path(args[1]).resolve()
        if folder.parent != DATA or folder.name in OWN_CHECK:
            raise SystemExit(f"{args[1]} is not a generated dataset in data/")
        stamp(folder)
        print(f"data/{folder.name}: fingerprint {read(folder)['fingerprint']}")
        return 0
    if args:
        raise SystemExit(__doc__)
    for folder in sorted(p for p in DATA.iterdir() if p.is_dir() and files(p) and p.name not in OWN_CHECK):
        was = read(folder)
        print(f"{folder.name}: {', '.join(was.get('built_from', ['unknown']))}"
              + "".join(f"; stays on {s}: {why}" for s, why in was.get("keeps_older", {}).items()))
    bad = problems()
    print("\n".join(bad) or "All match.")
    return 1 if bad else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main(sys.argv[1:]))
