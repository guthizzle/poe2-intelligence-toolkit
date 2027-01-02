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
  after-use      last_read.py pack build: the notes give what a blow may do right after a use, when the mana is down, and the reply gives only the full state
  not-for-sale   last_read.py pack build: the notes say that nobody has seen a piece for sale or knows its price, and the reply doesn't
  new-tree       last_read.py pack build: the notes give back passives, and the reply doesn't say so, or no picture shows that change by itself
  bar-price      last_read.py pack build: a number is under the owner's bar, and nothing says what reaching it would take
  left-in-table  last_read.py pack build: a row of a table that comes with it gains damage and effective life, isn't in the build, and the reply is silent about it
  taken-off      last_read.py pack build: a unique or charm of the loadout before it at the same level is gone, and the reply doesn't name it
  unanswered     with --asked: a skill, support, unique or passive that the owner named, and neither the reply nor the notes say a word about it
  dodges         last_read.py pack: the main skill is held down, and nothing says what it does on a boss that makes you let go
  walks          it says that you walk or move while using the skill, and leaves out how slowly (a build once moved at 9% of normal speed)
  corrupted-link a trade link, here or in a file it comes with, whose Corrupted filter isn't set (the owner, 2027-01-02)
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
import trade_link  # noqa: E402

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
    if open_ := trade_link.unset(text + "\n".join(Path(f).read_text(encoding="utf-8", errors="replace") for f in shown if Path(f).suffix.lower() in (".md", ".html", ".txt") and Path(f).is_file())):
        out.append(("corrupted-link", f"trade links that show corrupted items too: {', '.join(dict.fromkeys(open_))}. Make them again with tools/trade_link.py, which sets Corrupted to No (--filter corrupted=yes when one is wanted)"))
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
       ("what to wear while a dear piece can't be bought", re.compile(r"\buntil (?:then|you|it|one)\b|\bif (?:none|you (?:can't|don't) (?:find|get|afford)|(?:it|one) isn't)\b|\bsecond choice\b|\bmeanwhile\b|\bwhile (?:none|you save|it isn't)\b", re.I), False))   # what, how it reads, whether the notes may say it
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


MOMENT = re.compile(r"(?<![\d.])\d{1,2}(?:\.\d+)? ?s\b")     # "0 s", "2.5 s": a moment in the fight


def played(text: str) -> list[str]:
    """Which of the two walks an idea lacks: ten seconds of a boss and ten of a pack, each with three moments at least. Faults in the rhythm show here and in no number."""
    lines = [x for x in text.splitlines() if x.strip()]
    return [what for what in ("a boss", "a pack") if not any(re.search(rf"ten seconds of {what}\b", x, re.I) and len(set(MOMENT.findall(" ".join(lines[i:i + 8])))) >= 3 for i, x in enumerate(lines))]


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


AFTER = re.compile(r"(?:right |just )?after (?:a|each|every|the) (?:throw|use|cast|shot|attack|slam)\b", re.I)
UNSEEN = re.compile(r"\b(?:seen|saw|found) no (?:such |single )?cop(?:y|ies)|\bno (?:such )?cop(?:y|ies)\b[^.\n]{0,30}\b(?:seen|saw|found|for sale)|\b(?:nobody|no one) has a price|\bno price (?:for|is)\b", re.I)
BACK = re.compile(r"\bgive back (\d+) passives", re.I)
UNDER = re.compile(r"\bunder (?:the|your) (\d+)\b(?![.,]?\d| ?(?:M|million|k)\b)", re.I)
GAIN = re.compile(r"^\s*\+(\d+(?:\.\d+)?) ?%")
WORTH_SAYING = 2   # percent of both damage and effective life: less is within what a roll changes


def beside(text: str, notes: str, shown: list[str] = (), beside_it: str = "", gone: list[str] = ()) -> list[tuple[str, str]]:
    """What a finished build's reply keeps from its own notes, lists and gear. beside_it: the other texts it comes with; gone: what taken_off found."""
    out = []
    if any(re.search(r"\bhit\b", x, re.I) and AFTER.search(x) for x in notes.split("\n")) and not AFTER.search(text):
        out.append(("after-use", "the notes say what a blow may do right after a use, when the mana is down. Put it beside the full one: that is the state it fights in"))
    if UNSEEN.search(notes) and not UNSEEN.search(text):
        out.append(("not-for-sale", "the notes say that a piece was never seen for sale, or has no price. Say it where the reply gives the number that hangs on it, and lead with the best version whose pieces were seen"))
    if (m := BACK.search(notes)) and int(m[1]) > 9:
        if not re.search(rf"\b{m[1]} (?:passives|points)\b|\brespec", text, re.I):
            out.append(("new-tree", f"{m[1]} passives are given back, and the reply doesn't say so"))
        if not any(Path(f).suffix.lower() in PICTURES and not re.search(r"\ball\b", f, re.I) for f in shown):
            out.append(("new-tree", "no picture shows that change by itself: tree_picture.py --was <the file with the tree before> --loadout <it>"))
    everything = "\n".join((text, notes, beside_it))
    for bar in dict.fromkeys(UNDER.findall(everything)):
        if not re.search(rf"(?<![\d.,]){bar}\b[^.\n]{{0,40}}\b(?:would (?:take|need|cost)|takes|needs|costs|can't be reached|is out of reach)\b", everything, re.I):
            out.append(("bar-price", f"it stays under the {bar} they asked for. Measure what {bar} would take and cost, and say it in the notes"))
    for table in tables(beside_it):
        head = [c.lower() for c in table[0]]
        at = [next((i for i, c in enumerate(head) if w in c), None) for w in ("damage", "effective life")]
        for row in table[1:] if None not in at else ():
            got = [GAIN.match(row[i]) if i < len(row) else None for i in at]
            names = re.findall(r"[A-Z][\w']+(?: (?:of |the )*[A-Z][\w']+)+", row[0]) + [row[0].split(",")[0]]
            if all(got) and all(float(m[1]) >= WORTH_SAYING for m in got) and "(in" not in row[0] and not any(n.lower() in text.lower() for n in names):
                out.append(("left-in-table", f"{row[0]!r} gains damage and effective life by your own table. Build it in, or say in the reply what stands against it"))
    if left := [n for n in gone if n.lower() not in text.lower()]:
        out.append(("taken-off", f"{', '.join(left)} was worn in the loadout before it, at the same level, and is gone. Name it, with what stands in its place"))
    return out


MORE = re.compile(r"\b(?:more|max(?:imum)?|bigger|higher|highest|most) (?:max(?:imum)? )?(mana|life|damage|dps|speed|rarity|armour|evasion|energy shield)\b", re.I)
WORN = re.compile(r"\b(amulet|robe|body armour|helmet|gloves|boots|belt|rings?|quiver|shield|crossbow|bow|staff)\b", re.I)
COSTS = re.compile(r"\b(?:about|costs?|asks?) (?:about |around |from )?(\d{2,5})(?: div)?(?: more)?\b(?! (?:to|seconds|metres|%|mana|damage|effective|energy))", re.I)
WHY_APART = re.compile(r"\b(?:estimate|guess|craft\w*|mak(?:e|ing) (?:it|one)|buying|bought ready)\b", re.I)


def told(asked: str, text: str, notes: str, game_file: str = "", beside_it: str = "") -> list[tuple[str, str]]:
    """Whether a finished build's reply answers the words of the request, and its prices and in-game file fit the version it recommends. game_file: the .build's text."""
    out, latest = [], asked.rsplit("The latest message", 1)[-1]
    first = next((p for p in text.split("\n\n") if p.strip()), "")
    for stat in dict.fromkeys(m.lower() for m in MORE.findall(latest)):
        word = "damage|PoB|M\\b" if stat in ("damage", "dps") else re.escape(stat)
        if not re.search(rf"\d[\d,.]*M?%? (?:[\w']+ )?(?:{word})", first, re.I):
            out.append(("asked-first", f"they asked for more {stat}, and the first lines give no number for it. Rank the versions by what was asked, start from what the owner has, and open with that number, then and now"))
    if re.search(r"\bto finish\b", notes, re.I) and re.search(r"\byour own \w+", text, re.I) and not re.search(r"\bfinish|\bstill needs?\b|\blines? to add\b", text, re.I):
        out.append(("not-ready", "the notes say a piece the owner has still has to be finished, and the reply reads as if it can be worn now. Say there what is still to be done to it"))
    pick = re.search(r"^\|\s*\*\*([^*|]+)\*\*\s*\|", text, re.M)
    if game_file and pick and pick[1].lower() not in game_file.lower():
        out.append(("in-game-end", f"the reply recommends {pick[1]!r}, and the in-game file never names it: it ends at another version. Make the recommended one its last stage (in_game stages, with a respec where its tree is another)"))
    if re.search(r"\bBoons?\b", notes) and re.search(r"\bcapped|\bcap everything|\bcaps\b", text, re.I) and not re.search(r"\bBoons?\b|\blogbook", text):
        out.append(("needs-quest", "the numbers and the resistances count Boons from quests, and the reply doesn't name them: whoever follows it ends up short. Name all a version needs in its list of changes: quests, jewels, runes"))
    return out + ceiling(text, beside_it) + apart(notes)


def ceiling(text: str, beside_it: str) -> list[tuple[str, str]]:
    """A "most" in the reply that the maker's own table of ideas beats. Saying what it is limited to ("with your gear") is fine."""
    out = []
    for line in text.split("\n"):
        if not (m := re.search(r"\b(mana|life|damage|speed)\b[^.]{0,30}\b(?:near its ceiling|ceiling|at its limit|maxed)\b", line, re.I)) or re.search(r"\bwith (?:your|this|the same)\b", line, re.I):
            continue
        said = [int(x.replace(",", "")) for x in re.findall(r"\d{1,3}(?:,\d{3})+", line)]
        found = [(int(x.replace(",", "")), row[0]) for t in tables(beside_it) if m[1].lower() in " ".join(t[0]).lower()
                 for row in t[1:] for i, h in enumerate(t[0]) if h.strip().lower() == m[1].lower() and i < len(row) for x in re.findall(r"^\d{1,3}(?:,\d{3})+", row[i].strip())]
        if said and found and max(found)[0] > max(said):
            out.append(("false-ceiling", f"the reply calls {max(said):,} {m[1].lower()} the top, and your own table has {max(found)[0]:,}: {max(found)[1]!r}. Offer the best of it as a choice with its cost, or say what the top is limited to"))
    return out


def apart(notes: str) -> list[tuple[str, str]]:
    """Two prices more than three times apart for the same kind of piece with the same % line, where neither says what makes the difference."""
    seen: dict[str, list[tuple[int, str]]] = {}
    for step in re.split(r"\n(?= {0,3}\d+\. )|\n\s*\n", notes):
        said, worn = re.split(r"(?<=[.:]) (?=[A-Z])|\n", step), None
        for before, part in zip(["", *said], said):
            near = f"{before} {part}"
            for m in COSTS.finditer(part):
                piece = (WORN.findall(part[:m.start()]) or WORN.findall(before) or [worn])[-1]
                if piece and re.search(r"% (?:increased )?(?:maximum )?mana\b", f"{before} {part[:m.start()]}") and not WHY_APART.search(near):
                    seen.setdefault(piece.lower(), []).append((int(m[1]), part.strip()[:60]))
            worn = (WORN.findall(part) or [worn])[-1]
    return [("priced-apart", f"two {piece}s with the same kind of line cost {min(v)[0]} and {max(v)[0]}: {min(v)[1]!r} and {max(v)[1]!r}. Price both the same way, or say what makes the difference (crafted or bought, an estimate, no copy seen)")
            for piece, v in seen.items() if max(v)[0] > 3 * min(v)[0]]


def taken_off(root) -> list[str]:
    """Uniques and charms worn in one loadout and not in the next of the same level. root: a Path of Building file's XML."""
    titled = {i.get("id"): next((ls[1] for ls in [[x.strip() for x in (i.text or "").strip().splitlines()]] if len(ls) > 1 and ls[0] == "Rarity: UNIQUE"), "") for i in root.iter("Item")}
    level = re.compile(r"\(lvl (\d+)\)")
    sets = [(level.search(s.get("title") or ""), {titled.get(x.get("itemId"), "") for x in s.iter("Slot")} - {""}) for s in root.iter("ItemSet")]
    return list(dict.fromkeys(n for (a, had), (b, has) in zip(sets, sets[1:]) if a and b and a[1] == b[1] for n in sorted(had - has)))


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
