#!/usr/bin/env python3
"""Whether a reply to the owner keeps to their rules on wording and pictures, before it is sent.

  python tools/message_check.py <message file> [--kind build|craft|price] [--show <file it comes with> ...]

  no-picture     it says what to take or refund on the passive tree, and comes with no picture (their words, 2026-12-30)
  act-names      it plans by campaign act: levels, then map tiers
  part-price     an item to list at a fraction of a currency, which the trade site doesn't take
  gamble         a craft called a gamble: it is "unproven"
  checker-words  words of our own checks, such as CONDITIONAL or a finding's name, which say nothing to the owner. Say what is uncertain, and the damage either way
  unanswered     with --asked: a skill, support, unique or passive that the owner named, and neither the reply nor the notes say a word about it
  walks          it says that you walk or move while using the skill, and leaves out how slowly (a build once moved at 9% of normal speed)
  long           over 1,500 characters: the detail belongs in what comes with it

It reads words only, not whether they are true. A line that starts with "Receipt" isn't judged. Exit code 1 when it finds something. Stdlib only.
"""
from __future__ import annotations

import argparse
import functools
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402

PICTURES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
LONG = 1500
TREE = re.compile(r"\b(refund|respec|allocat\w*|passives?|notables?|keystones?|(?:skill|passive|weapon set) points?|(?:your|the|passive) tree)\b", re.I)
ACTS = re.compile(r"\bacts? ?(?:\d|one\b|two\b|three\b|four\b|five\b|six\b|[IV]+\b)", re.I)
PART = re.compile(r"\b(?:list|relist|sell|ask|put up|price)\w*\b[^.\n]{0,50}?\b\d+\.\d+ ?(?:div|chaos|exalt|d\b)", re.I)
OURS = re.compile(r"\b(CONDITIONAL|UNEVALUATED|NUMBERS UNCHECKED|UNCONFIRMED|(?:set-defence|owner-bar|loose-small|idle-passive|idle-support|rests-on|full-dps|no-recovery|small-worth|chaos-resistance|boss-time|blocked-support))\b")


WALKS = re.compile(r"[^.\n;]*\b(?:walk|run|mov)(?:s|e|es|ing|ning)?\b[^.\n;,]{0,25}\b(?:while|as) (?:you |it |still )*(?:keep |hold |are )?(?:fir|shoot|attack|cast|us|hold|channel)\w*[^.\n;]*", re.I)
SAYS_SLOW = re.compile(r"\b(?:slow\w*|crawl\w*|can't|cannot|not|never|no|hardly|barely|almost|nearly|only)\b|n't\b|\d ?%|m/s", re.I)


def walks_said(text: str) -> str:
    """The first sentence that says you walk while using the skill, and not how slowly."""
    return next((m.group().strip() for m in WALKS.finditer(text) if not SAYS_SLOW.search(m.group())), "")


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
    if kind in ("", "build") and (said := walks_said(text)):
        out.append(("walks", f"it says that you walk while using the skill, and not how slowly: \"{said}\". Say the share of normal speed that build_check.py gives (slow-while-using)"))
    seen = re.sub(r"\[([^\]]*)\]\([^)\s]*\)", r"\1", text)     # a link's address isn't read
    if len(seen) > LONG:
        out.append(("long", f"{len(seen):,} characters, at most {LONG:,}: put the detail in what it comes with"))
    return out


def plain(text: str) -> str:
    """Letters and digits only, in small letters, without the apostrophes that people leave out."""
    text = re.sub("[\u2019'`]", "", text.lower())
    return " " + re.sub("[^a-z0-9]+", " ", text).strip() + " "


@functools.cache
def names() -> dict[str, str]:
    """{as people type it: the name} of what a player can name: gems, uniques, notables, keystones, bases. One word alone only for a unique, as "rage" and "volley" are ordinary words too."""
    con, out = db.game(), {}
    for sql, short in (("select name from gem", False), ("select name from unique_item", True), ("select name from passive where kind in ('notable', 'keystone')", False), ("select name from item_name", False)):
        for name, in con.execute(sql):
            if name and (len(words := plain(name).split()) > 1 or short and len(words[0]) > 7):
                out.setdefault(" ".join(words), name)
    return out


def unanswered(asked: str, *answers: str) -> list[str]:
    """What the request names and no answer does. A name inside a longer one that is there too doesn't count by itself."""
    said, given = plain(asked), " ".join(map(plain, answers))
    there = [n for n in names() if f" {n}" in said and (f" {n} " in said or f" {n}s " in said)]
    return sorted({names()[n] for n in there if n not in given and not any(n != m and n in m for m in there)})


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("message")
    p.add_argument("--kind", choices=("build", "craft", "price"), default="")
    p.add_argument("--show", action="append", default=[])
    p.add_argument("--asked", default="", help="the owner's request, as text or a file")
    a = p.parse_args()
    text = Path(a.message).read_text(encoding="utf-8")
    found = judge(text, a.kind, a.show)
    asked = Path(a.asked).read_text(encoding="utf-8") if a.asked and len(a.asked) < 200 and Path(a.asked).is_file() else a.asked
    if left := unanswered(asked, text) if asked else []:
        found.append(("unanswered", f"they named {', '.join(left)}: say for each whether it is in, and what it would change"))
    print("\n".join(f"{name}: {what}" for name, what in found) or "Nothing against it. Whether it is right, only a reader can say.")
    return 1 if found else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
