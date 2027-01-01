#!/usr/bin/env python3
"""The Crafts page beside a pretend game, for the reader who only uses it: they press, type and paste like a player, and what a material or a reveal gives comes out by the game's rules.

    python tools/craft_desk.py open <folder> <craft id> [<more ids>] [--bases 3] [--seed 1]    starts it: the page with those crafts, and bases of the first one in the bag
    python tools/craft_desk.py do <folder> "<thing>" ["<thing>" ...]                           does them one after the other and prints what comes of each
    python tools/craft_desk.py close <folder>

On the page: see | press <words on a button or link> | type <field> = <value> | paste <item number> | width <pixels> | back | list
In the game: bag | item <n> | use <n> | <material> [| <omen>] [| on <words of the line it is for>] | reveal <n> | again <n> (the second look) | take <n> <1 to 3>
Every look at the page is also saved as a picture in the folder. It stays open between calls, and ends by itself after an hour without one. Nothing here reaches the game or the app.
"""
from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

DESK = Path(__file__).resolve().parents[1] / "projects" / "craft-planner" / "desk.js"
WAIT = 30    # seconds until the browser has to be there


def start(folder: Path, ids: list[str], bases: int, seed: int) -> str:
    import craft
    import craft_page
    import craft_sim
    import prices
    routes = [craft.route(i) for i in ids]
    made = craft_page.page([r | {"sure": min(r["profit"], r["promised"] or 0), "sure_day": 0.0} for r in routes], [], prices.Book().rate("c"))
    made["crafts"].sort(key=lambda c: [r["craft"] for r in routes].index(c["id"]))
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "port").exists():
        raise SystemExit(f"{folder} has a desk already: close it, or take another folder")
    pool = craft_sim.bases()[made["crafts"][0]["base"].lower()]["pool"]
    (folder / "desk.json").write_text(json.dumps({"crafts": made["crafts"], "openers": made["openers"], "chaos": made["chaos"], "sim": str(craft_sim.exported(pool)), "bases": bases, "seed": seed}), encoding="utf-8")
    with open(folder / "log.txt", "w", encoding="utf-8") as log:
        subprocess.Popen(["node", str(DESK), str(folder)], stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    for _ in range(WAIT * 5):
        time.sleep(0.2)
        if (folder / "port").exists():
            return ask(folder, json.dumps(["bag", "see"]))
        if (folder / "failed").exists():
            raise SystemExit((folder / "failed").read_text(encoding="utf-8"))
    raise SystemExit(f"the page didn't open: {(folder / 'log.txt').read_text(encoding='utf-8')[-800:]}")


def ask(folder: Path, text: str) -> str:
    try:
        port = int((folder / "port").read_text())
        with socket.create_connection(("127.0.0.1", port), timeout=110) as s:
            s.sendall(text.encode())
            s.shutdown(socket.SHUT_WR)
            return b"".join(iter(lambda: s.recv(65536), b"")).decode("utf-8")
    except (FileNotFoundError, ConnectionRefusedError):
        raise SystemExit(f"no desk is open in {folder}: craft_desk.py open") from None


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="what", required=True)
    o = sub.add_parser("open")
    o.add_argument("folder", type=Path)
    o.add_argument("craft", nargs="+")
    o.add_argument("--bases", type=int, default=3)
    o.add_argument("--seed", type=int, default=1)
    d = sub.add_parser("do")
    d.add_argument("folder", type=Path)
    d.add_argument("thing", nargs="+")
    sub.add_parser("close").add_argument("folder", type=Path)
    a = p.parse_args()
    folder = a.folder.resolve()
    if a.what == "open":
        print(start(folder, a.craft, a.bases, a.seed))
    elif a.what == "do":
        print(ask(folder, json.dumps(a.thing)))
    else:
        print(ask(folder, "close"))
        (folder / "port").unlink()
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
