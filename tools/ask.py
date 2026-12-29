#!/usr/bin/env python3
"""Ask the harness one question through its tools. Prints one JSON answer; the format is in harness/README.md.

  python tools/ask.py                                      the tools and what each is for
  python tools/ask.py get_market_history --help            one tool's arguments
  python tools/ask.py get_market_history "Fracturing Orb" --days 5
  python tools/ask.py get_verdicts --pitch "Eviscerate Assassin with a stance swap"
  python tools/ask.py get_market_history --json -          arguments as a JSON object from stdin (or after --json)
  python tools/ask.py --schemas                            every tool's name, description and input schema, for any AI client

The first plain argument fills the tool's first parameter. Give a list argument by repeating its flag. Read only: no
tool writes to the library, opens the network or searches the trade site. Exit code: 0 ok, 1 not found or ambiguous, 2 bad arguments,
3 can't be read on this machine, 4 error. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness import registry  # noqa: E402
from harness.core import STATUS_EXIT  # noqa: E402


def parser(tool) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog=f"ask.py {tool.name}", description=tool.description)
    props = tool.schema["properties"]
    first = next(iter(props), None)
    for key, spec in props.items():
        names = ["--" + key.replace("_", "-")] + (["--" + key] if "_" in key else [])
        text = spec["description"].replace("%", "%%")
        if "enum" in spec or "enum" in spec.get("items", {}):
            text += " One of: " + ", ".join(spec.get("enum") or spec["items"]["enum"])
        kind = spec["type"]
        if kind == "boolean":
            ap.add_argument(*names, dest=key, action=argparse.BooleanOptionalAction, help=text)
        elif kind == "array":
            ap.add_argument(*names, dest=key, action="append", help=text)
        else:
            ap.add_argument(*names, dest=key, type=int if kind == "integer" else str, help=text)
    if first and props[first]["type"] == "string":
        ap.add_argument("_first", nargs="?", metavar=first, help=f"same as --{first.replace('_', '-')}")
    ap.add_argument("--json", metavar="OBJECT", help="all arguments as one JSON object; - reads stdin")
    ap.add_argument("--pretty", action="store_true", help="indent the answer")
    return ap


def main(argv: list[str]) -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):  # Windows pipes default to a code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        for t in registry.tools().values():
            print(f"{t.name}\n    {t.description}")
        return 0
    if argv[0] == "--schemas":
        print(json.dumps(registry.schemas(), ensure_ascii=False, indent=1))
        return 0
    tool = registry.tools().get(argv[0])
    pretty = False
    if tool is None:
        out = registry.run(argv[0], {})
    else:
        got = parser(tool).parse_args(argv[1:])
        pretty = got.pretty
        if got.json is not None:
            try:
                args = json.loads((sys.stdin.read() if got.json == "-" else got.json).lstrip("\ufeff"))
            except ValueError as e:
                args = f"not JSON: {e}"  # refused by the argument check, in the usual format
        else:
            args = {k: v for k, v in vars(got).items() if v is not None and k not in ("_first", "json", "pretty")}
            if getattr(got, "_first", None) is not None:
                args.setdefault(next(iter(tool.schema["properties"])), got._first)
        out = registry.run(tool.name, args)
    print(json.dumps(out, ensure_ascii=False, indent=1 if pretty else None, separators=None if pretty else (",", ":")))
    return STATUS_EXIT[out["status"]]


if __name__ == "__main__":
    import toolkit
    with toolkit.logged():
        sys.exit(main(sys.argv[1:]))
