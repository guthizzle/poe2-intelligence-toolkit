#!/usr/bin/env python3
"""Records what the Well of Souls offers each time the owner reveals a bone's line, and works out the odds from that.

  python tools/reveals.py show [--days 30]    the recorded reveals
  python tools/reveals.py odds                how often an option is a bone-only line, and how often each of those came, beside what is assumed
  python tools/reveals.py read <picture>      Windows: what is read from one screenshot of the whole game (to check the reader)

Nothing to press or type: tools/browsed.py runs it while Firefox is open. Once a second, while the game is in front, it looks for "The Well of
Souls" on the screen and then reads the three options, and the item if its tooltip is open (tools/screen_reader.py). Rows go in the table
`bone_reveal` of tools/records.py. One row is one set of options: a reroll (Omen of Abyssal Echoes) is another row, the same set seen again
is none. The text is matched to modifiers only when asked, so a better match needs no new reading. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path

import map_times
import records
import screen_reader
from screen_reader import Look, Sign, lines_of, plain

ROOT = Path(__file__).resolve().parent.parent
MODS = ROOT / "data/item-mods/mods.jsonl"

# Places on a screen 1080 high and 1920 wide, measured on frames of the window in patches 0.3 and 1.0: x, y, width, height. The window stood
# about 100 points higher in 1.0, so the title is looked for in a tall strip, and everything else is counted from where it was found.
LOOK = (370, -60, 1130, 620)          # the window and, right of it, the item's tooltip; the second number is counted from the title
OPTIONS = (370, 291, 520, 243)        # three options of equal height; counted from the title
TIP = (900, -60)                      # the tooltip starts right of here
ALIKE = 0.8                           # the same title compares at 0.99, everything else seen so far under 0.6
# The title, "The Well of Souls": two hexadecimal digits a point. A shape to compare with, not a picture.
SIGN = Sign((500, 140, 192, 280), bytes.fromhex(
    "0c120b0f22443631295f7a4b3f605e591b2d513b0a2d483b1f4c552544355040474138221958442146572f194f4e2c3a192b3a2c494b5882566d72584f75463e39273e54361a3b59"
    "5654615d624c4a143a252b34413f3e5955535568625c535e1a422f2e3b39644e6568805b705e7e7b7759636a4b8360636066615f6164656451657c7e7e7a6d7b697174786678545a"
    "0f0c23374739676650a25970b3cca0adafb4c6babac3b0abc5c3b6c9d2cec7c0d0d0c9cbc1bfb7adbac7cdb6b5a4b4b623362c35252b4451a6a6bacedce3ac7dc3a3d4b497c8e281"
    "92c29fa1b3b9b3d9e0bcb0bba3b2d192c2aba5c6a8a196c6111e2a1d1a2c4076b3b6d9cbdbe2d488db80a89f7dc8ef95a680bc83b5ac94dee896e3968eb4d6926ee5db82978f92d7"
    "2628131b0e2c576499aac6ced3c0d075e692b69b96cce496cc7ce193a69a89b6e4b0b2b09ad5bfb09ca4a9c48c989ca8253137160e21574d4e87aacac3c4a9ddd3cbbe9fd9d4d0d2"
    "c6d1c4c4c7d3d4dcdfd7d8d5ccc8d1d8dad6d8c9cbd0cfb610101c13302632503180836e5895c29d986e96bfa0c38da19fb2a3c0c9cfd0d7c4c3d1cdcccbcfccc1d2c9cbc9c2b1b5"))
IDLE, BUSY = 1.0, 0.35                # seconds between looks: without the window, and with it


# ---------------------------------------------------------------- from words to options
def under(place: tuple[int, int, int, int], top: int) -> tuple[int, int, int, int]:
    """A place counted from the title, on the screen."""
    return place[0], place[1] + top, place[2], place[3]


def options_of(words: list[list]) -> tuple[list[str], str]:
    """The three options (empty where nothing stands) and the item's tooltip. Places are counted from the corner of LOOK on a 1080 screen."""
    ox, oy, ow, oh = OPTIONS[0] - LOOK[0], OPTIONS[1] - LOOK[1], OPTIONS[2], OPTIONS[3]
    rows: list[list] = [[], [], []]
    for w in words:
        if ox <= w[1] < ox + ow and oy <= w[2] < oy + oh:
            rows[min(2, int((w[2] - oy) * 3 / oh))].append(w)
    tip = " / ".join(lines_of([w for w in words if w[4] >= TIP[0] - LOOK[0]]))
    return [" / ".join(lines_of(r)) for r in rows], tip if "requires" in plain(tip) else ""   # anything else there is no tooltip


def same(a: list[str], b: list[str], least: float = 0.9) -> bool:
    """The same options, read twice. The numbers count too: they are what tells two rolls of one line apart."""
    digits = lambda t: re.sub(r"\D", "", "".join(t))
    return SequenceMatcher(None, plain("".join(a)), plain("".join(b))).ratio() >= least and SequenceMatcher(None, digits(a), digits(b)).ratio() >= 0.8


def full(options: list[str]) -> bool:
    return all(len(plain(o)) >= 8 for o in options)


# ---------------------------------------------------------------- what is saved
def saved() -> list[dict]:
    return records.rows("reveals")


class Book:
    """The rows. A set of options already among the last forty is the same window opened again: the game keeps its offer."""

    def __init__(self) -> None:
        self.last = [[r["option_1"], r["option_2"], r["option_3"]] for r in records.monthly("reveals")[-40:]]

    def add(self, options: list[str], item: str, reads: int, now: datetime | None = None, version: str = "") -> bool:
        if any(same(options, old) for old in self.last):
            return False
        now = now or datetime.now(timezone.utc)
        records.add("reveals", {
            "id": f"{now:%Y%m%dT%H%M%S%f}"[:18], "at": f"{now:%Y-%m-%dT%H:%M:%SZ}", **{f"option_{n}": o for n, o in enumerate(options, 1)}, "item": item,
            "reads": str(reads), "sure": "yes" if reads > 1 else "no", "game_version": version})
        self.last = [*self.last[-39:], options]
        return True


class Visit:
    """One look into the Well: what was read so far. A set counts once it was read twice alike, or once when the window closed on it."""

    def __init__(self, book: Book, version: str = "") -> None:
        self.book, self.version = book, version
        self.now: list[str] | None = None
        self.reads, self.item, self.done = 0, "", False

    def take(self, options: list[str], item: str) -> None:
        if len(item) > len(self.item):
            self.item = item
        if not full(options):
            return
        if self.now and same(options, self.now):
            self.reads += 1
            if self.reads == 2 or (self.item and not self.done):
                self.save()
            return
        self.end()
        self.now, self.reads, self.done = options, 1, False

    def save(self) -> None:
        if self.now and not self.done:
            self.book.add(self.now, self.item, self.reads, version=self.version)
            self.done = True

    def end(self) -> None:
        self.save()
        self.now = None


class Watcher:
    """What tools/browsed.py runs in the background."""
    name = "bone reveals"

    def __init__(self) -> None:
        self.book, self.visit, self.before = Book(), None, b""

    def step(self, look: Look | None) -> float:
        sure, top = SIGN.find(look) if look else (0.0, 0)
        if sure < ALIKE:
            if self.visit:
                self.visit.end()
            self.visit, self.before = None, b""
            return IDLE
        self.visit = self.visit or Visit(self.book, map_times.game_version())
        now = look.grey(under(OPTIONS, top), (40, 20))
        if self.before and self.visit.done and self.visit.item and screen_reader.alike(now, self.before) > 0.98:
            return BUSY    # read already, and nothing changed
        self.before = now
        self.visit.take(*options_of(look.words(under(LOOK, top))))
        return BUSY


# ---------------------------------------------------------------- which modifier it is
def pattern(text: str) -> str:
    """A modifier's words without its numbers, as a reader would see them."""
    text = re.sub(r"\[([^\]|]*\|)?([^\]]*)\]", r"\2", text)
    return re.sub(r"[^a-z]", "", text.lower())


def catalogue() -> dict[str, dict]:
    """Every line a bone can bring: its words -> {"only": item kinds where just a bone brings it, "plain": kinds where orbs do, "sides", "lords", "text"}."""
    import db
    out: dict[str, dict] = {}
    for m in db.rows(MODS):
        only = m["domain"] == "desecrated"
        if m["generation_type"] not in ("prefix", "suffix") or not m["pools"] or not (only or m["domain"] in ("item", "misc")):
            continue
        x = out.setdefault(pattern(m["text"]), {"only": set(), "plain": set(), "sides": set(), "lords": set(), "text": m["text"]})
        x["only" if only else "plain"] |= set(m["pools"])
        x["sides"].add(m["generation_type"])
        if only:
            x["lords"] |= {t[:-4] for t in m["mod_tags"] if t in ("ulaman_mod", "amanamu_mod", "kurgal_mod")}
    return out


def match(option: str, lines: dict[str, dict], least: float = 0.82) -> dict | None:
    """The line an option is, forgiving what a reader gets wrong. None when nothing is near enough or two are about equally near."""
    mine = pattern(option)
    if mine in lines:
        return lines[mine]
    near = sorted(((SequenceMatcher(None, mine, k).ratio(), k) for k in lines if abs(len(k) - len(mine)) <= 0.4 * max(len(mine), 1)), reverse=True)[:2]
    if not near:
        return None
    lead = near[0][0] - (near[1][0] if len(near) > 1 else 0)
    # Half a line that is another whole line can't be told from it, so anything less sure than this stays unread.
    return lines[near[0][1]] if near[0][0] >= least and lead >= 0.02 else None


def judged(rows: list[dict]) -> list[dict]:
    """Each set with what its options are: "kinds" (only, plain or unread), their lines, the lord they share, the side, and the item kinds it can be."""
    lines, out = catalogue(), []
    for r in rows:
        got = [match(r[f"option_{n}"], lines) for n in (1, 2, 3)]
        found = [g for g in got if g]
        pools = set.intersection(*(g["only"] | g["plain"] for g in found)) if found else set()
        # Some words are a bone's line on one kind of item and an orb's on another: the kinds all three options fit decide.
        kinds = ["unread" if not g or not pools or (pools & g["only"] and pools & g["plain"]) else "only" if pools & g["only"] else "plain" for g in got]
        sides = set.intersection(*(g["sides"] for g in found)) if found else set()
        lords = set.intersection(*(g["lords"] for g in got)) if all(got) and kinds == ["only"] * 3 else set()
        out.append({**r, "kinds": kinds, "lines": got, "lord": min(lords) if len(lords) == 1 else "", "pools": pools, "side": min(sides) if len(sides) == 1 else ""})
    return out


def between(hits: int, of: int, z: float = 1.96) -> tuple[float, float]:
    """The range a chance most likely lies in (Wilson, 95%)."""
    if not of:
        return 0.0, 1.0
    p, d = hits / of, 1 + z * z / of
    mid, wide = (p + z * z / 2 / of) / d, z * math.sqrt(p * (1 - p) / of + z * z / 4 / of / of) / d
    return max(0.0, mid - wide), min(1.0, mid + wide)


# One option of three is always a bone-only line. Of the other two in 32 real sets, bow suffixes and dagger lines, 6 of 64 were one as well [R-0725].
COUNTED = (6, 64)


def shares(rows: list[dict] | None = None) -> list[float]:
    """How often an option beyond the first is a bone-only line too, from the counted sets and the owner's own: the least likely, the count, the most likely."""
    free = [r for r in judged(saved() if rows is None else rows) if "unread" not in r["kinds"] and not r["lord"] and "only" in r["kinds"]]
    hits, of = COUNTED[0] + sum(r["kinds"].count("only") - 1 for r in free), COUNTED[1] + 2 * len(free)
    low, high = between(hits, of)
    return [round(low, 3), round(hits / of, 3), round(high, 3)]


def odds(rows: list[dict]) -> dict:
    """What the sets say. Sets with a lord omen (all three of one lord) and sets on slots without bone-only lines say nothing about the share."""
    sets = [r for r in judged(rows) if "unread" not in r["kinds"]]
    free = [r for r in sets if not r["lord"] and "only" in r["kinds"]]
    more = sum(r["kinds"].count("only") - 1 for r in free)
    came: dict[str, Counter] = defaultdict(Counter)
    for r in sets:
        for g, k in zip(r["lines"], r["kinds"], strict=True):
            if k == "only":
                came[f"{min(r['pools']) if r['pools'] else '?'} {r['side']}".strip()][g["text"]] += 1
    low, high = between(more, 2 * len(free))
    return {"sets": len(rows), "read": len(sets), "lord": sum(bool(r["lord"]) for r in sets), "none": sum("only" not in r["kinds"] for r in sets), "free": len(free),
            "extra": more / (2 * len(free)) if free else None, "low": low, "high": high, "first": sum(r["kinds"][0] == "only" for r in free), "lines": came}


# ---------------------------------------------------------------- commands
def cmd_show(a) -> None:
    since = datetime.now(timezone.utc) - timedelta(days=a.days)
    rows = [r for r in saved() if r["at"] >= f"{since:%Y-%m-%dT%H:%M:%SZ}"]
    print(f"{len(rows)} reveals recorded in {a.days} days.")
    for r in judged(rows)[-a.last:]:
        print(f"\n{r['at']}  {r['item'].split(' / ')[0] or 'item not read'}{'  (lord omen)' if r['lord'] else ''}{'' if r['sure'] == 'yes' else '  (read once)'}")
        for n, k in enumerate(r["kinds"], 1):
            print(f"  {'bone only' if k == 'only' else 'ordinary ' if k == 'plain' else 'UNREAD   '}  {r[f'option_{n}']}")


def cmd_odds(a) -> None:
    o = odds(saved())
    print(f"{o['sets']} sets of three options recorded, {o['read']} read in full ({o['lord']} with a lord omen, {o['none']} without any bone-only line).")
    if o["free"]:
        print(f"Bone-only lines beyond the first: {o['extra']:.0%} of the other options, most likely {o['low']:.0%} to {o['high']:.0%} ({o['free']} sets).")
        print(f"The first option was a bone-only one in {o['first']} of {o['free']}.")
    low, at, high = shares()
    print(f"What the simulator uses: one option of three is always a bone-only line, each other one in {at:.0%} of cases ({low:.0%} to {high:.0%}): these sets and {COUNTED[1] // 2} "
          "from videos together. `python tools/craft_sim.py build` brings it up to date.")
    for pool, lines in sorted(o["lines"].items()):
        print(f"\n{pool}: {sum(lines.values())} bone-only lines")
        for text, n in lines.most_common():
            low, high = between(n, sum(lines.values()))
            print(f"  {n:>3}  {low:4.0%} to {high:4.0%}  {text}")


def cmd_read(a) -> None:
    """A screenshot, or a piece of one with its left top corner at --corner: what the watcher would have made of it."""
    if sys.platform != "win32":
        sys.exit("The text reader is part of Windows.")
    reader = screen_reader.Reader()
    try:
        for picture in a.picture:
            k, (cx, cy) = a.height / 1080, a.corner
            words = [[t, x / k + cx, y / k + cy, h / k, left / k + cx] for t, x, y, h, left in reader.words(Path(picture).resolve())]
            top = next((w[2] - 21 for w in words if plain(str(w[0])) == "souls" and 450 < w[1] < 750 and w[2] < 450), None)
            options, item = options_of([[t, x - LOOK[0], y - top - LOOK[1], h, left - LOOK[0]] for t, x, y, h, left in words]) if top else (["", "", ""], "")
            print(json.dumps({"picture": Path(picture).name, "title_at": top, "options": options, "item": item}, ensure_ascii=False))
    finally:
        reader.close()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show")
    s.add_argument("--days", type=int, default=30)
    s.add_argument("--last", type=int, default=20)
    s = sub.add_parser("read")
    s.add_argument("picture", nargs="+")
    s.add_argument("--height", type=int, default=1080, help="height of the whole screen")
    s.add_argument("--corner", type=int, nargs=2, default=[0, 0], metavar=("X", "Y"), help="where the picture's left top corner stands on a 1080 screen")
    sub.add_parser("odds")
    a = p.parse_args()
    {"show": cmd_show, "odds": cmd_odds, "read": cmd_read}[a.cmd](a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
