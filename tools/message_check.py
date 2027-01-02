#!/usr/bin/env python3
"""Whether a reply to the owner keeps to their rules on wording and pictures, before it is sent.

  python tools/message_check.py <message file> [--kind build|craft|price] [--show <file it comes with> ...]

  no-picture     it says what to take or refund on the passive tree, and comes with no picture (their words, 2026-12-30)
  act-names      it plans by campaign act: levels, then map tiers
  part-price     an item to list at a fraction of a currency, which the trade site doesn't take
  gamble         a craft called a gamble: it is "unproven"
  checker-words  words of our own checks, such as CONDITIONAL or a finding's name, which say nothing to the owner. Say what is uncertain, and the damage either way
  left-out       --whole: a finished build's reply without the biggest hit it lives through, or nothing in reply or notes on mana and on ailments. Reader after reader asked for the same three
  best-case      --whole: the first damage number told is the best case, not the one to expect
  played-out     last_read.py pack build: the damage is told as Path of Building's number alone, where the played-out boss fight gives clearly less
  unanswered     with --asked: a skill, support, unique or passive that the owner named, and neither the reply nor the notes say a word about it
  dodges         last_read.py pack: the main skill is held down, and nothing says what it does on a boss that makes you let go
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


SET = (("the biggest hit it lives through, beside effective life", re.compile(r"\b(?:biggest|largest|hardest|worst|single|one|maximum|max)\b[^.\n|]{0,40}\bhits?\b|\bhits? (?:of|up to|for)\b", re.I), False),
       ("whether the mana lasts, and on what", re.compile(r"\bmana\b", re.I), True),
       ("which ailments it puts on, and what it does about those put on you", re.compile(r"\b(?:ailments?|freez\w*|frozen|shock\w*|ignit\w*|bleed\w*|poison\w*|chill\w*)\b", re.I), True),
       ("what to wear while a dear piece can't be bought", re.compile(r"\buntil (?:then|you|it|one)\b|\bif (?:none|you (?:can't|don't) (?:find|get|afford)|(?:it|one) isn't)\b|\bsecond choice\b|\bmeanwhile\b|\bwhile (?:none|you save|it isn't)\b", re.I), True))   # what, how it reads, whether the notes may say it
EXPECTED = re.compile(r"\bexpect|played|real|\bfight", re.I)
MILLIONS = re.compile(r"(\d+(?:\.\d+)?) ?(?:M|million)\b")


BEST_CASE = "the first damage number has to be the one to expect, and say so, at every stage. Path of Building counts every hit and every setting: that number comes second"


def left_out(text: str, notes: str = "") -> list[str]:
    """What the reply of a finished build doesn't say, of the few things every reader asked for."""
    return [what for what, words, either in SET if not words.search(text) and not (either and words.search(notes))]


def played_out(text: str, dps: float, average: float) -> str:
    """Why the damage told is the best case: no number, and no range, near what the whole boss fight gives."""
    told = [float(x) * 1e6 for x in MILLIONS.findall(text)]
    near = any(abs(n / average - 1) < 0.15 for n in told) or any(a <= average <= b for a, b in zip(told, told[1:])) if average else True
    return "" if near or not told or average > 0.9 * dps else f"Path of Building says {dps / 1e6:.1f}M, and the boss fight played out averages {average / 1e6:.1f}M: give that too, and what it hangs on"


DODGES = re.compile(r"\bdodg\w*|\b(?:let|lets|letting) go\b|\bbr(?:eak|eaks|oken|eaking)\b[^.\n]{0,12}\boff\b|\binterrupt\w*", re.I)


def dodges(text: str) -> bool:
    """Whether a damage number is told for a boss that makes you let go of the skill."""
    return any(DODGES.search(part) and MILLIONS.search(part) for line in text.splitlines() for part in re.split(r"(?<=[.!?])\s", line))


FILED = (("effective_life", "effective life", re.compile(r"(\d[\d,]{3,}|\d+(?:\.\d+)?k) effective life\b|\beffective life:? (\d[\d,]{3,}|\d+(?:\.\d+)?k)\b", re.I)),
         ("travel_speed", "m/s of travel", re.compile(r"\b(\d+(?:\.\d+)?) ?m/s (?:by |when |while )?(?:roll|travel|between|walk|run|mov)\w*", re.I)),
         ("dps", "Full DPS", re.compile(r"\b(\d+(?:\.\d+)?)M Full DPS\b", re.I)))
MANA_BACK = re.compile(r"\bmana\b[^.\n]{0,60}?\b(\d+(?:\.\d+)?)(?: a second)? (?:comes? |is |gets? )?(?:in|back)\b", re.I)
LIKE = 0.04              # rounding


PACE = re.compile(r"\b(?:whole|full|real) map\b|\b(?:with|through|between|counting|including)\b[^.\n]{0,25}\bpacks?\b[^.\n]{0,40}\bm/s|\bm/s\b[^.\n]{0,40}\b(?:with|counting|including)\b[^.\n]{0,25}\bpacks?\b", re.I)
SPEED = re.compile(r"\b\d+(?:\.\d+)? ?m/s\b", re.I)


def pace(text: str) -> bool:
    """A reply that gives a speed gives the one of a map too: the packs on the way, with the time the skill takes for them."""
    return not SPEED.search(text) or bool(PACE.search(text))


def unlike(text: str, rows: list[dict]) -> list[tuple[str, str]]:
    """(what the reply says, what the file has) for each number that no loadout of the file has."""
    out = []
    for key, what, pattern in FILED:
        has = [float(r[key]) for r in rows if r.get(key)]
        for m in pattern.finditer(text):
            n = next(x for x in m.groups() if x)
            value = float(n.replace(",", "").rstrip("kK")) * (1000 if n[-1] in "kK" else 1_000_000 if key == "dps" else 1)
            if has and not any(abs(value - h) <= LIKE * h for h in has):
                out.append((m[0].strip(), f"{' / '.join(f'{h:,.0f}' if h > 1000 else f'{h:g}' for h in has)} {what}"))
    back = [float(r["mana_in"]) for r in rows if r.get("mana_in")]
    if back and (m := MANA_BACK.search(text)) and not any(abs(float(n) - h) <= max(1, LIKE * h) for n in re.findall(r"\d+(?:\.\d+)?", text) for h in back):
        out.append((f"mana comes back at {m[1]} a second", f"{' / '.join(f'{h:g}' for h in back)}; give that and what is added to it, such as a flask that is never pressed"))
    return out


def best_case(text: str) -> bool:
    """Whether the first damage number told isn't the one to expect: nothing in its sentence, or over or before its cell, says so."""
    above: list[str] = []
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else []
        above = (above or cells) if cells else []
        for i, part in enumerate(cells or re.split(r"(?<=[.!?:])\s", line)):
            if MILLIONS.search(part):
                return not EXPECTED.search(" ".join((part, cells[0], above[i] if i < len(above) else "") if cells else (part,)))
    return False


# An answer on the way (a part to add, a class, a purchase): what a reader of a finished build gets from the build's own checks has to be in its words.
LOOKS_FOR = re.compile(r"\b(?:find|look(?:ing)? for|(?:need|want) (?:some|any|a way|to find)|something like|any (?:way|idea)s?|what else)\b", re.I)
RULED_OUT = re.compile(r"^\W*(?:also )?(?:(?:tried|looked at|ruled out|checked|no gain|out)\b[^:\n]{0,40}:)([^\n]*)", re.I | re.M)
PAID = re.compile(r"\b(?:what it costs|(?:ways?|have|need) to pay|costs?:?\W{0,6}(?:you )?\d+ (?:spirit|(?:passive )?points?|mana)|you(?:'d)? lose|you give up)\b", re.I)
IN_ONE = re.compile(r"\b(?:all in|after paying|with (?:it|that|both) paid|paid for|net|in one sum|left over|together)\b[^\n]*\d|\|[^|\n]*\b(?:paid|paying|all in|net|with it, without)\b", re.I)
UNPROVEN = re.compile(r"\b(?:nobody|no one) has (?:yet )?(?:tried|tested|shown|timed|played|seen|checked)|\b(?:untested|unproven|not proven|by its text|as its text reads|my own model)\b|\b(?:not|neither is|isn't|hasn't been|never) (?:been )?(?:tested|tried|proven)\b", re.I)
WITHOUT = re.compile(r"\bif not\b|\bif (?:only )?half\b[^\n]*\d|\bif\b[^.:\n]*?(?:n't\b|\bnot\b|\bonly\b|\bfails?\b)[^\n]*\d|\bwithout (?:it|that|them|this)\b[^\n]*\d", re.I)
WHOLE = re.compile(r"\beffective life\b", re.I)


LEVEL = re.compile(r"[^.\n]*\bgem level \d+\b[^.\n]*", re.I)
WHY = re.compile(r"\b(?:because|since|so that|as far as|the most|the highest|enough|needs?|until|from|to fit|fits)\b", re.I)
NOW = re.compile(r"^\W*(?:now|today|before|as it is|current\w*)\b", re.I)
PLACED = re.compile(r"\b\d+ (?:\w+ )?points?\b|\bin place of\b|\binstead of\b|\brefund\w*\b|\breplac\w*\b", re.I)


def ruled_out(asked: str, text: str) -> int:
    """How many things the reply rules out by name that the request didn't name."""
    told = [x.strip() for line in RULED_OUT.findall(text) for x in re.split(r"[,;]|\band\b|\. ", re.sub(r"\([^)]*\)", "", line)) if re.search(r"[A-Za-z]{3}", x)]
    return sum(not any(w in plain(asked) for w in [plain(" ".join(re.findall(r"[A-Z][\w']+", x)[:3]) or x)] if w.strip()) for x in told)


def tables(text: str) -> list[list[list[str]]]:
    out: list[list[list[str]]] = [[]]
    for line in text.splitlines():
        if line.lstrip().startswith("|"):
            if not re.fullmatch(r"[\s|:-]+", line):
                out[-1].append([c.strip() for c in line.strip().strip("|").split("|")])
        elif out[-1]:
            out.append([])
    return [x for x in out if x]


@functools.lru_cache(None)
def notables() -> frozenset[str]:
    return frozenset(r[0] for r in db.game().execute("select name from passive where kind in ('notable', 'keystone')"))


def answer(asked: str, text: str, notes: str = "", shown: list[str] = ()) -> list[tuple[str, str]]:
    """What an answer on the way leaves out. On 2027-01-01 three faults that were mended for finished builds came back in one: the mends ran on builds only."""
    out = []
    if LOOKS_FOR.search(asked) and ruled_out(asked, text) < 3:
        out.append(("others-tried", "they asked you to find something, and their examples only say what kind. Go through everything of that kind the character can have (event_pairs.py \"<event>\", pack_clear.py bursts, find.py), and give one line "
                                    "\"Also ruled out: <name> (<why, or its number>), ...\" with three or more they didn't name. Nothing found? End with what would help instead"))
    head = next((p for p in re.split(r"\n\s*\n", text.strip()) if not p.lstrip().startswith("|")), "")
    if any(NOW.match(row[0]) for t in tables(text) for row in t[1:]) or any(NOW.match(c) for t in tables(text) for c in t[0][1:]):
        if not re.search(r"\d", head):
            out.append(("verdict", f"the first lines have to carry the number they rest on, the best gain of the table and why it is or isn't worth it: {head.strip()[:120]!r}"))
    loose = [f for f in shown if Path(f).suffix.lower() in (".xml", ".build", ".md", ".html") and Path(f).stem.lower() not in text.lower()]
    if loose and not re.search(r"\b(?:files?|lists?|planner)\b", text, re.I):
        out.append(("files", f"{', '.join(loose)} comes with it, and the reply doesn't say what it is or what to do with it. A line for each, or leave it out"))
    takes = "\n".join(x for x in text.splitlines() if re.search(r"\b(?:take|pay|pays|allocate)\b", x, re.I))
    if (taken := [n for n in notables() if " " in n and n in takes]) and not PLACED.search(text):
        out.append(("placed", f"{', '.join(sorted(taken)[:4])}: say how many points, what goes out for it, and from where"))
    if odd := next((x for x in LEVEL.findall(text) if not WHY.search(x)), ""):
        out.append(("placed", f"a level without its reason: {odd.strip()[:100]!r}"))
    if PAID.search(text) and not IN_ONE.search(text):
        out.append(("one-sum", "the gain stands in one place and its price in another: give the numbers with the price paid (\"all in: ...\"), for each way to pay, also what Path of Building can't see, such as a charm's buff. "
                               "Measured in one go: python tools/try_out.py <build.xml> \"<the gain>; <what pays for it>\""))
    if loose := [p for p in re.split(r"\n\s*\n|\n(?=[-*] )", text) if UNPROVEN.search(p) and not WITHOUT.search(p)]:
        out.append(("if-not", f"something here rests on what nobody has shown: say right there what is left if it doesn't hold, with a number (\"If not, ...\"): {loose[0].strip()[:120]!r}"))
    if MILLIONS.search(text) and best_case(text):
        out.append(("best-case", BEST_CASE))
    if MILLIONS.search(text) and WHOLE.search(text):      # it hands over a whole build, finished or not
        out += [("left-out", x) for x in left_out(text, notes)]
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("message")
    p.add_argument("--kind", choices=("build", "craft", "price"), default="")
    p.add_argument("--show", action="append", default=[])
    p.add_argument("--asked", default="", help="the owner's request, as text or a file")
    p.add_argument("--whole", action="store_true", help="it hands over a finished build")
    p.add_argument("--answer", action="store_true", help="it is an answer on the way: something to add, choose, buy or respec to")
    a = p.parse_args()
    text = Path(a.message).read_text(encoding="utf-8")
    found = judge(text, a.kind, a.show)
    found += [("left-out", x) for x in left_out(text)] + [("best-case", BEST_CASE)] * best_case(text) if a.whole else []
    asked = Path(a.asked).read_text(encoding="utf-8") if a.asked and len(a.asked) < 200 and Path(a.asked).is_file() else a.asked
    found += answer(asked, text, "", a.show) if a.answer else []
    if left := unanswered(asked, text) if asked else []:
        found.append(("unanswered", f"they named {', '.join(left)}: say for each whether it is in, and what it would change"))
    print("\n".join(f"{name}: {what}" for name, what in found) or "Nothing against it. Whether it is right, only a reader can say.")
    return 1 if found else 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
