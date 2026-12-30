#!/usr/bin/env python3
"""Whether a reply to the owner keeps to their rules on wording and pictures, before it is sent.

  python tools/message_check.py <message file> [--kind build|craft|price] [--show <file it comes with> ...]

  no-picture     it says what to take or refund on the passive tree, and comes with no picture (their words, 2026-12-30)
  act-names      it plans by campaign act: levels, then map tiers
  part-price     an item to list at a fraction of a currency, which the trade site doesn't take
  gamble         a craft called a gamble: it is "unproven"
  checker-words  words of our own checks, such as CONDITIONAL or a finding's name, which say nothing to the owner. Say what is uncertain, and the damage either way
  long           over 1,500 characters: the detail belongs in what comes with it

It reads words only, not whether they are true. A line that starts with "Receipt" isn't judged. Exit code 1 when it finds something. Stdlib only.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

PICTURES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
LONG = 1500
TREE = re.compile(r"\b(refund|respec|allocat\w*|passives?|notables?|keystones?|(?:skill|passive|weapon set) points?|(?:your|the|passive) tree)\b", re.I)
ACTS = re.compile(r"\bacts? ?(?:\d|one\b|two\b|three\b|four\b|five\b|six\b|[IV]+\b)", re.I)
PART = re.compile(r"\b(?:list|relist|sell|ask|put up|price)\w*\b[^.\n]{0,50}?\b\d+\.\d+ ?(?:div|chaos|exalt|d\b)", re.I)
OURS = re.compile(r"\b(CONDITIONAL|UNEVALUATED|NUMBERS UNCHECKED|UNCONFIRMED|(?:set-defence|owner-bar|loose-small|idle-passive|idle-support|rests-on|full-dps|no-recovery|small-worth|chaos-resistance|boss-time|blocked-support))\b")


def judge(text: str, kind: str = "", shown: list[str] = ()) -> list[tuple[str, str]]:
    """[(id, what is wrong)] of a message and the names of the files it comes with."""
    text = "\n".join(x for x in text.splitlines() if not x.strip().startswith("Receipt "))
    out = []

    def found(name: str, pattern: re.Pattern, what: str) -> None:
        if m := pattern.search(text):
            out.append((name, f"{what}: \"{m.group().strip()}\""))
    if kind in ("", "build") and not any(Path(f).suffix.lower() in PICTURES for f in shown):
        found("no-picture", TREE, "it speaks of the passive tree and comes with no picture of it (tools/tree_picture.py)")
    found("act-names", ACTS, "it names a campaign act; the owner plans by level, then by map tier")
    found("part-price", PART, "nothing can be listed at a fraction of a currency")
    if kind in ("", "craft", "price"):
        found("gamble", re.compile(r"\bgambl\w+", re.I), "a craft without a sale is \"unproven\"")
    found("checker-words", OURS, "words of our own checks")
    seen = re.sub(r"\[([^\]]*)\]\([^)\s]*\)", r"\1", text)     # a link's address isn't read
    if len(seen) > LONG:
        out.append(("long", f"{len(seen):,} characters, at most {LONG:,}: put the detail in what it comes with"))
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("message")
    p.add_argument("--kind", choices=("build", "craft", "price"), default="")
    p.add_argument("--show", action="append", default=[])
    a = p.parse_args()
    found = judge(Path(a.message).read_text(encoding="utf-8"), a.kind, a.show)
    print("\n".join(f"{name}: {what}" for name, what in found) or "Nothing against it. Whether it is right, only a reader can say.")
    return 1 if found else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
