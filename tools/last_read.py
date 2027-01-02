#!/usr/bin/env python3
"""The last reader: one fresh agent who sees exactly what the owner would see and says what they would object to (decision 0064).

  python tools/last_read.py pack build <file.xml> --asked "<the owner's request, word for word>" --message <file with the reply> --show <file> ...
                                  [--build <build>] [--loadout "<name>" ...] [--fine <check>="<why>"]
  python tools/last_read.py pack craft "<craft or list>" --asked "..." --message <file> [--show <file> ...]
  python tools/last_read.py pack concept "<the build's name>" --show <draft.xml> --asked "..." --message <the ten answers of its idea>
      BEFORE the other stages are made: one fresh agent plays the draft second by second, in a pack, between packs and on a boss. make_build.py waits for it in a build job
  python tools/last_read.py pack interim "<what the owner would do on it>" --show <a.xml> [--show <b.xml> ...] --asked "..." --message <file> [--loadout "<name>" ...]
      BEFORE any answer the owner would act on in the game while the build isn't finished: a class, a respec, something to buy, a loadout to level with.
      Then: task.py finish build <a.xml> [<b.xml> ...] --interim "<the same line>"
      makes the reader's folder: the request, the reply, everything that comes with it, what PoB shows of a .xml, a picture of each passive tree, and the owner's rules in their words.
      Prints the prompt for the reader. --loadout: only these, when the reply is about them. --asked may be a file. It refuses a reply that breaks a rule on wording
      (tools/message_check.py); --fine keeps one with a reason.
  python tools/last_read.py save <id> --reader <name> --worth yes|no --missing "<what they looked for, and what isn't there>" --verdict pass|fail [--objection "<topic>, <rule id, request or odd>: <cause> | <where> | <what would stop it> | <bug or source> | <same: id, or new: id>" ...] [--slips "..."]
  python tools/last_read.py answer <id> <objection's number> --why "..."        keeps something the reader objected to. The receipt says so to the owner
  python tools/last_read.py brief <build|craft|page|library>     what EVERY reviewer of such a thing gets first, whoever asks them: the big things before the small ones
  python tools/last_read.py show [<id>]
  python tools/last_read.py again <id>                          what pack would refuse that earlier one for today; a cause counts as caught only when it stands here

pack waits until the standing rules are met: every open fault and every open warning of a standing rule (review_checks.STANDING) is mended or has its reason, the in-game file beside the build is shown, and the reply
or the notes answer everything the request names. A concept's draft is asked the same, without what needs the other stages (review_checks.DRAFT), and its words have to match its file. Two minutes of a tool, not a reader's round.
Do it last: after build_check.py passes and the other reviewers are done, with the reply exactly as it will be sent, without its receipt line.
The reader is a new agent each time, never a reviewer or the maker, and gets the printed prompt and nothing else: no reasons, no findings, no earlier objections.
A fail means: a plain bug is fixed, with its test. What is at the source is fixed there, for everything made the same way; then ONE rebuild, one check, pack again, new reader.
pack refuses while a cause at the source is open, or one that came back from ANY earlier review of such a thing: tools/review_causes.py mend shows that it is gone on the earlier failures too.
Slips alone are a pass: mend those in the reply, without another reader. `task.py finish build|craft` wants a read that passed on these very files, and the receipt names it.
Not for the owner (a test build)? finish ... --skip last-read="<why>", and the receipt says so. PoB for .xml files: tools/pob_headless.py setup.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db  # noqa: E402
import idea_score  # noqa: E402
import ingame_build  # noqa: E402
import ledger  # noqa: E402
import message_check  # noqa: E402
import owner_rules  # noqa: E402
import paths  # noqa: E402
import receipt  # noqa: E402
import review_causes  # noqa: E402
import records  # noqa: E402
import shared_records  # noqa: E402

KINDS = ("build", "craft", "interim", "concept")
OF = {"interim": "build", "concept": "build"}      # whose rules hold for it
CAUSES = {**{k: k for k in KINDS}, **review_causes.READ_AS}      # where its causes are kept: a fail on an answer holds up no build
NUMBERS = {"dps": "Full DPS", "ehp": "effective life", "life": "life", "es": "Energy Shield", "armour": "armour", "evasion": "evasion", "fire_res": "fire resistance", "cold_res": "cold resistance",
           "lightning_res": "lightning resistance", "chaos_res": "chaos resistance", "rarity": "item rarity", "move": "movement speed (times normal)", "mana": "mana", "spirit": "Spirit"}
COLOUR = re.compile(r"\^(?:x[0-9A-Fa-f]{6}|\d)")
JOB = {"build": "Would this player want to play it? Say in a line each whether these hold up: the engine (which limit every character lives under does it break, and what does one press then do? None: say it is an ordinary build), where the damage comes from, clearing packs, speed, staying alive, the buttons, the tree as a whole, the price.",
       "craft": "Is it worth making? Say in a line each whether these hold up: can the base and materials be bought at that price, does the finished item sell at its price and to whom, what happens on a bad run, can they follow the steps.",
       "page": "Can the player do their task with it in EVERY case that can come up, or only in the ones shown? Play through the common case, the worst case and one nobody listed. Then use it as they will: choose from it, leave it and come back, do several things at once, make a mistake and recover. Then go through the text on the screen: what changes nothing for the player could go.",
       "library": "Would an agent build, craft, price or play better with it, and does its main answer follow from its sources? Only then the single claims."}
BIG = """BIG THINGS FIRST.
1. Is it worth making at all, this way? {job}
   Say "WORTH: yes" or "WORTH: no", and why in a sentence. A no is the whole finding: say what is wrong with the approach, and stop. Its details go when it changes.
2. Whatever else you find, ask why it is there before you write it down. Is it one slip, or the way the thing is made? What else does the same cause spoil? What would stop the whole kind? Call it "bug" when nothing lies behind it and a couple of lines mend it, and "source" for anything larger: a rule, a plan, a design, a missing check. Ten examples of one cause are one finding.
3. The cause that spoils most comes first. A slip is what wouldn't change anything the player chooses, buys, presses or expects: all slips go in one last line."""
CONCEPT = """This is a draft: one stage, before the others are made. Judge the IDEA. Don't object to stages, gear or prices that aren't there yet.
Play it second by second, and write down what you press, where you stand, what you spend and what is on the screen: 10 seconds in a pack, the way to the next one, and the second minute of a boss that hits back.
Which limit that holds every character back stops applying here (cooldowns, costs, slow recovery, hits bigger than your pool ...), and does the same source scale something else? None makes it an ordinary build: say so, it is no fail.
Where does it stop, wait, run dry or put you in danger? Then: which one thing does all the damage hang on, has anybody shown that it works, and what is left if it doesn't?
SCORES. After your verdict, one line for each of the ten questions, by these meanings. Say what you know it from: "measured" (a number in the folder), "game text" (a line you read) or "estimate", which can't score above 2. Then take the worst one and say what would lift it.
{meanings}
Each line: <question> | <0-3, or "none" when there is no interaction> | <measured, game text or estimate> | <why>
"""
MISSING = """4. WHAT IS MISSING? Everything here can be right and the best of it still not be there. Before you look at what is wrong, write down from your own knowledge what you would expect of such a thing at its best: {expect}.
   Then look which of them it has. Gone from the game since you learned it is no gap. What would change what they choose, buy or press is a finding like any other."""
EXPECT = {"build": "its usual supports, uniques, unique jewels, buffs, charms, runes, the passives and ascendancy choices everybody takes, and an answer to each thing that kills it",
          "craft": "a cheaper start, another method, a step that saves the item, somebody who buys it, a line that sells for more",
          "page": "what they need to choose, to buy, to come back to, and to get out of trouble", "library": "the case an agent will meet next, the number it needs, the version it holds for"}
TOPICS = ("idea", "damage", "clear", "speed", "defence", "mana", "buttons", "tree", "gear", "skills", "price", "steps", "page", "reply")
PROMPT = """You are the last reader before something goes to a Path of Exile 2 player. Everything you need is in the folder {folder}.
Use nothing else: no other folder, no saved notes, no earlier reviews, no search for who made this or why. If you were given a toolkit's rules, they are not your job here.
Be the player. You know the game well, asked for something in your own words, and look at the thing itself, not only at the reply.

{big}

{first_look}ROUND 1, the whole. Open {first} and every other file except {second} and {third}. Answer question 1.
{trees}ROUND 2, the parts: each group of passives, each skill with its links, each piece of gear, each step. What is it for, when doesn't it work, what could go in its place? Note only what you would ask about.
  Don't make excuses for the maker: "acceptable" or a reason you thought of yourself is something the player will ask. What stands under one condition (a weapon set, a state) belongs there, or is odd.
ROUND 3. Only now open {second}: what they have told us before. Hold the request and each of these against it.
Trade links and shopping lists are made only when they ask, so a build without them, or an old one beside it, is no finding. Whether the gear can exist and be had is.
You check no sums. Put what you found together by its cause (question 2), also what the reply admits. "pass" is a good answer when you would expect no complaint, and slips alone are a pass.
When your verdict stands, and not before, open {third}: is one of your causes named there already?
Answer with "WORTH: yes" or "WORTH: no" and your lines of round 1, then "MISSING: " with what you looked for and which of it isn't there, then "VERDICT: pass" or "VERDICT: fail", then one line for each cause, the worst first:
<one of {topics}>, <rule id, request or odd>: <the cause> | <where it shows, two or three places> | <what would stop the whole kind> | <bug or source> | <same: id from {third}, or new: two-to-four-words>
and last, if there are any, "slips: " with all of them in one line."""
TREES = """  THE TREES: open every picture of a passive tree before you read its list of passives. START is where the class begins. One line each:
  <picture> | does this tree make sense for this class? What does it take near its own start, and what near another class's? A long way round needs something at its end that nothing nearer gives
  <picture> | each branch to its end: how many points, what for, is that worth so many? A jewel socket or one passive at the end of a long branch is odd until the points pay
  <picture> | which passives do nothing here: a weapon that isn't held, an ailment nothing causes, damage that isn't dealt?
  Two trees of different classes with nearly the same passives: one was copied from the other. That is a fail, whatever the numbers say.
"""
INTERIM = """This is an answer on the way: they will act on it in the game (choose a class, respec, buy, level) before the build is finished. Don't object that parts are still missing where the reply says so.
Object to whatever could make them choose wrong: a side made with less care, a tree nobody who plays that class would take, a number that hangs on something odd.
"""
FEW_TREES = 3          # up to so many loadouts get a picture each; more share one, with the last by itself beside it
FIRST, SECOND, THIRD = "1-what-they-get.md", "2-what-they-have-said.md", "3-known-causes.md"


def now() -> str:
    return f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%M:%S.%fZ}"


def reads() -> list[dict]:
    """Every last read as it stands, oldest first."""
    with records.ONE_AT_A_TIME:
        return sorted(records.kept("last-reads"), key=lambda r: r["id"])


def one(which: str) -> dict:
    found = next((r for r in reads() if r["id"] == which), None)
    if not found:
        raise SystemExit(f"no last read is called {which!r}: python tools/last_read.py show")
    return found


# --- what the owner sees ----------------------------------------------------------
def clean(lines: list[str]) -> list[str]:
    return [t for x in lines if (t := COLOUR.sub("", x).strip())]


def loadout_text(name: str, view: dict, use: dict, by_set: dict[int, dict]) -> str:
    """One loadout as PoB shows it: numbers with each weapon set in hand, passives by the set they are on, skills with their links, gear. It judges nothing."""
    out = [f"# {name}", f"Level {view['context']['level']} {view['context'].get('ascendancy') or view['context'].get('class')}", "", "## Numbers"]
    for n, base in by_set.items():
        out.append((f"With weapon set {n} in hand: " if len(by_set) > 1 else "") + ", ".join(f"{word} {base[k]:,.4g}" if abs(base[k]) < 10 else f"{word} {base[k]:,.0f}" for k, word in NUMBERS.items() if base.get(k)))
    out += ["", "## Passives"]
    for n, title in ((0, "Always on"), (1, "Only with weapon set 1 in hand"), (2, "Only with weapon set 2 in hand")):
        rows = Counter((x["name"], "; ".join(x.get("stats") or [])) for x in view["nodes"] if (x.get("weapon_set") or 0) == n)
        if rows:
            out.append(f"### {title} ({sum(rows.values())})")
            out += [f"- {f'{k} x ' if k > 1 else ''}{title_}: {stats}" for (title_, stats), k in rows.items()]
    out += ["", "## Skills"]
    for g, sets in zip(view["groups"], use["groups"]):
        gems = [f"{x['name']} {x['level']}" + ("" if x["enabled"] else " (off)") for x in g["gems"] if x.get("name")]
        if gems and g["enabled"]:
            where = "" if sets["set1"] == sets["set2"] else f" [weapon set {1 if sets['set1'] else 2}]"
            label = COLOUR.sub("", g.get("label") or "").strip()
            out.append(f"- {' + '.join(gems)}{where}{f' ({label})' if label else ''}")
    out += ["", "## Gear"]
    for i in sorted(view["items"], key=lambda i: i["slot"]):
        out.append(f"- {i['slot']}: " + " | ".join(clean(i["lines"])))
    return "\n".join(out) + "\n"


def build_text(file: Path, only: list[str]) -> str:
    from pob_headless import Pob

    out = []
    with Pob() as pob:
        pob.load(file)
        names = pob.loadouts()
        if bad := [x for x in only if x not in names]:
            raise SystemExit(f"{file.name} has no loadout {', '.join(bad)}; it has {', '.join(names)}")
        for name in only or names or [""]:
            if name:
                pob.loadout(name)
            view = pob.view()
            two = any(x.get("weapon_set") for x in view["nodes"]) or any(i["slot"] == "Weapon 1 Swap" for i in view["items"])
            out.append(loadout_text(name or file.stem, view, pob.skill_use(), {n: pob.eval(weapon_set=n) for n in (1, 2)} if two else {1: view["base"]}))
    return "\n".join(out)


def pictures(file: Path, only: list[str], folder: Path) -> list[str]:
    """The passive trees as the owner sees them: names of the pictures made. Numbers and lists didn't show a reader that a tree crosses the whole map."""
    import tree_picture as tp

    trees = tp.trees(file, only or None)
    parts = [[t] for t in trees] if len(trees) <= FEW_TREES or only else [trees, trees[-1:]]
    out = []
    for part in parts:
        last = part[-1][0]
        colour, legend = tp.staged(part)
        if not colour:
            continue
        jewels, more = tp.named(file, last)
        alone = len(part) == 1
        name = re.sub(r'[<>:"/\\|?*.]', "-", f"{file.stem}, tree of {last if alone else 'every stage'}")
        made = tp.save(folder / name, colour, legend + more, f"{file.stem}: {last}" if alone else file.stem, jewels, tp.sets_of(file, last))
        out.append(made[-1].name)
        for f in made[:-1]:
            f.unlink()
    return out


def first_page(asked: str, message: str, files: list[str], drawn: list[str] = ()) -> str:
    return "\n".join(["# What they asked for, in their words", "", asked.strip(), "", "# What they would get back", "", "The reply:", "", message.strip(), "",
                      "It comes with these, in this folder: " + (", ".join(files) or "nothing"), *(["", f"Added for you, to see the trees by: {', '.join(drawn)}"] if drawn else [])]) + "\n"


def second_page(rules: list[dict], bars: list[str]) -> str:
    return "\n".join(["# What they have told us before", "Newer words count over older ones, and the request over both.", "",
                      *(f"- **{r['id']}**: {owner_rules.heading(r)}. They said ({r['said_at'][:10]}): \"{r['said']}\"" for r in rules), *(f"- **minimum**: {b}" for b in bars)]) + "\n"


# --- what comes back ------------------------------------------------------------------
# --- commands ------------------------------------------------------------------------
def reasoned(texts: list[str]) -> dict[str, str]:
    out = {}
    for text in texts:
        name, _, why = text.partition("=")
        if not why.strip():
            raise SystemExit(f'a reason is missing: {name}="<why>"')
        out[name.strip()] = why.strip()
    return out


def of_build(text: str, file: Path) -> list[tuple[str, str]]:
    """What a reply says of a build's damage against its last stage's fight."""
    import build_check
    rows = [r for r in build_check.check(file, reuse=True)["loadouts"] if r.get("fight_average") and r.get("dps")]
    return [("played-out", why)] if rows and (why := message_check.played_out(text, rows[-1]["dps"], rows[-1]["fight_average"])) and not any(not message_check.played_out(text, r["dps"], r["fight_average"]) for r in rows) else []


def fits(text: str) -> bool:
    try:
        return Path(text).is_file()
    except OSError:
        return False


def brief(kind: str) -> str:
    return BIG.format(job=JOB[kind]) + "\n" + MISSING.format(expect=EXPECT[kind])


def cmd_brief(a) -> int:
    print(brief(a.kind) + f"\nAnswer: one line for each cause, the worst first: <one of {', '.join(TOPICS)}>: <the cause> | <where it shows> | <what would stop the whole kind> | <bug or source>. Then \"MISSING: \" with what you looked for and didn't find, and one line with all slips.")
    return 0


def held_down(files: list[Path]) -> str:
    """The skill a build's damage is counted from, when it is one you hold down (Channelling), or nothing."""
    gems = [g.get("nameSpec") or "" for f in files if f.suffix.lower() == ".xml" for s in ET.parse(f).getroot().iter("Skill") if "true" == s.get("includeInFullDPS") == s.get("enabled") for g in s.iter("Gem") if g.get("enabled") != "false"]
    held = {name for name, in db.game().execute("select g.name from gem g join gem_label l on l.gem_id = g.id where g.kind = 'active' and l.kind = 'tag' and l.label = 'Channelling'")}
    return next((g for g in gems if g in held), "")


def in_words(kind: str, asked: str, message: str, files: list[Path], notes: str) -> list[tuple[str, str]]:
    """What the reply of such a thing may not go to a reader with: (the check, what to do)."""
    names = [f.name for f in files]
    out = message_check.judge(message, OF.get(kind, kind), files)
    if kind in ("build", "concept") and not message_check.dodges(message) and (skill := held_down(files)):
        out.append(("dodges", f"{skill} is held down, and a boss makes you let go of it. Play the fight out with a dodge every 4, 8 and 15 seconds, and say the damage for the one to expect: \"with a dodge every 8 seconds: 9.5M\". Under the bar? Change the idea, not the words"))
    if kind in ("build", "concept") and not message_check.pace(message):
        out.append(("pace", "the speed given is the one without a fight. Say the pace of a whole map beside it, with packs on the way (tools/map_speed.py prints it), and say so if either is under what the owner asks for"))
    if kind == "concept" and (open_ := ledger.unanswered(message)):
        out.append(("ten-answers", "the idea isn't thought through: " + "; ".join(open_)))
    if kind == "concept" and (lacks := message_check.played(message)):
        out.append(("played", " and ".join(f"ten seconds of {x}" for x in lacks) + ": write it second by second under those words (0 s, 1.2 s, 2 s ...): what you press, when it lands, what hits you, what runs low, what comes back"))
    if silent := message_check.unanswered(asked, message, notes):
        out.append(("unanswered", f"the request names {', '.join(silent)}, and neither the reply nor the notes say a word about it. Say for each whether it is in, what it would replace, and what it changes in damage and effective life"))
    if kind == "interim":
        out += message_check.answer(asked, message, notes, names)
    if kind == "build":
        out += [("left-out", x) for x in message_check.left_out(message, notes)] + [("best-case", message_check.BEST_CASE)] * message_check.best_case(message)
        gone = [n for f in files if f.suffix.lower() == ".xml" for n in message_check.taken_off(ET.parse(f).getroot())]
        out += message_check.beside(message, notes, names, "\n\n".join(f.read_text(encoding="utf-8") for f in files if f.suffix.lower() == ".md"), gone)
        out += message_check.told(asked, message, notes, "\n".join(f.read_text(encoding="utf-8") for f in files if f.suffix.lower() == ".build"),
                                  "\n\n".join(f.read_text(encoding="utf-8") for f in files if f.suffix.lower() == ".md"))
    return out


def in_file(file: Path, draft: bool = False) -> str:
    """What is open in a finished build's file, or in the draft of a concept, or nothing."""
    import build_check
    return build_check.told(open_) if (open_ := build_check.unsettled(file, draft)) else ""


def unlike(message: str, file: Path) -> list[tuple[str, str]]:
    """Numbers of a reply that are not the file's: whoever opens the file finds another one."""
    import build_check
    rows = build_check.check(file, reuse=True)["loadouts"]
    return [("unlike-file", f"the reply says {said}, and {file.name} has {has}. Take it from the file, or say beside it what it counts") for said, has in message_check.unlike(message, rows)]


def cmd_again(a) -> int:
    """What pack would refuse this earlier read for today: a mend has to show up here, or it never reaches the next one of its kind."""
    r, folder = one(a.id), paths.private("last-reads", a.id)
    files = [folder / x["name"] for x in r["shown"] if (folder / x["name"]).is_file()]
    had = [f for f in files if f.suffix == ".xml"]
    notes = "\n".join(ET.parse(f).getroot().findtext("Notes") or "" for f in had)
    said = [f"{name}: {what}" for name, what in in_words(r["kind"], r["asked"], r["message"], files, notes)]
    said += [x for f in had[:1] if r["kind"] in ("build", "concept") and not a.words and (x := in_file(f, r["kind"] == "concept"))]
    said += [f"{name}: {what}" for f in had[:1] if r["kind"] in ("build", "concept") and not a.words for name, what in unlike(r["message"], f)]
    print("\n".join(said) or "pack would take it as it was.")
    return 0


def cmd_pack(a) -> int:
    import jobs

    message = Path(a.message).read_text(encoding="utf-8")
    asked = Path(a.asked).read_text(encoding="utf-8") if fits(a.asked) else a.asked
    shown = [Path(f).expanduser() for f in a.show]
    if a.kind in ("interim", "concept") and not any(f.suffix.lower() == ".xml" for f in shown):
        raise SystemExit("an answer about a build rests on a build file: --show <file.xml> for each side. Without one, tell the owner that it is unchecked")
    if a.kind == "build":
        file = Path(a.subject).expanduser()
        if not file.is_file():
            raise SystemExit(f"no build file at {file}")
        shown = [file, *(f for f in shown if f.resolve() != file.resolve())]
    if gone := [str(f) for f in shown if not f.is_file()]:
        raise SystemExit(f"no such file: {', '.join(gone)}")
    if ours := [f.name for f in shown if f.name.endswith((".reasons.json", ".receipt.json"))]:
        raise SystemExit(f"the owner doesn't see {', '.join(ours)}, so the reader doesn't either")
    if len({f.name for f in shown}) < len(shown):
        raise SystemExit("two files have the same name: the reader couldn't tell them apart")
    fine = reasoned(a.fine)
    notes = "\n".join(ET.parse(f).getroot().findtext("Notes") or "" for f in shown if f.suffix.lower() == ".xml")
    if bad := [x for x in in_words(a.kind, asked, message, shown, notes) if x[0] not in fine]:
        raise SystemExit("Not packed. Every reader asks for this, so change the reply first:\n  " + "\n  ".join(f"{name}: {what}" for name, what in bad) + '\nOr, when it is right as it is: --fine <check>="<why>"')
    if a.kind == "build" and (beside := [f.name for f in ingame_build.rivals(shown[0].parent, ingame_build.base_name(shown[0])) if f.name not in {x.name for x in shown}]):
        raise SystemExit(f"Not packed: they also get {', '.join(beside)}. --show it, or the reader judges half of what they get")
    if a.kind == "interim" and (same := next((r["id"] for r in reversed(reads()) if r["kind"] == "interim" and r.get("verdict") == "fail" and r["message"].strip() == message.strip()), None)):
        raise SystemExit(f"Not packed: {same} failed with this very reply. Correct it first: python tools/last_read.py show {same}")
    job = jobs.current() or {}
    subject = Path(a.subject).name if a.kind == "build" else a.subject
    if held := review_causes.gate(CAUSES[a.kind], subject, job.get("id"), a.kind in ("interim", "concept"), asked):     # they act on an answer now, and an idea has no stages yet: only its own causes hold these up
        raise SystemExit("Not packed. " + held)
    if a.kind in ("build", "concept"):
        main = next(f for f in shown if f.suffix.lower() == ".xml")
        if open_ := in_file(main, a.kind == "concept"):
            raise SystemExit(f"Not packed: things a reader would only name again. Mend each kind at every stage at once, or give its reason in {receipt.reasons_file(main).name}; then rebuild once:\n{open_}")
        if "unlike-file" not in fine and (wrong := unlike(message, main)):
            raise SystemExit("Not packed:\n  " + "\n  ".join(w for _, w in wrong) + '\nOr --fine unlike-file="<why>"')
    if a.kind == "build":
        import text_numbers
        if "text-numbers" not in fine and (wrong := text_numbers.check(shown[0], message)):
            raise SystemExit("Not packed: the texts don't tell the build's own numbers. Mend them, or --fine text-numbers=\"<why>\":\n  " + "\n  ".join(wrong))
        if "played-out" not in fine and (why := of_build(message, shown[0])):
            raise SystemExit(f"Not packed: {why[0][1]}. Or --fine played-out=\"<why>\"")
    import builds
    of = {builds.find(a.build)["id"]} if a.build else {b for f in shown if (b := builds.of(f))} or owner_rules.named(f"{a.subject} {asked}")
    rules = [r for r in owner_rules.applying(OF.get(a.kind, a.kind), of) if r["id"] not in a.without]
    if not rules:
        print(shared_records.warning() or "note: none of the owner's rules are for this, so the reader has only the request", file=sys.stderr)
    number = f"LR-{datetime.now(timezone.utc):%y%m%d%H%M%S%f}"
    folder = paths.private("last-reads", number)
    folder.mkdir(parents=True)
    names, drawn = [], []
    for f in shown:
        shutil.copyfile(f, folder / f.name)
        names.append(f.name)
        if f.suffix.lower() == ".xml":
            (folder / f"{f.stem}, as Path of Building shows it.md").write_text(build_text(f, a.loadout), encoding="utf-8")
            names.append(f"{f.stem}, as Path of Building shows it.md")
            drawn += pictures(f, a.loadout, folder)
    (folder / FIRST).write_text(first_page(asked, message, names, drawn), encoding="utf-8")
    (folder / THIRD).write_text(review_causes.known_text(CAUSES[a.kind]), encoding="utf-8")
    (folder / SECOND).write_text(second_page(rules, owner_rules.bars(of) if of else []), encoding="utf-8")
    records.save("last-reads", {"id": number, "at": now(), "job_id": job.get("id"), "kind": a.kind, "subject": subject, "asked": asked, "message": message,
                                "shown": [{"name": f.name, "then": receipt.fingerprint(f)} for f in shown]})
    prompt = PROMPT.format(folder=folder, first=FIRST, second=SECOND, third=THIRD, trees=TREES if drawn else "", first_look={"interim": INTERIM, "concept": CONCEPT.replace("{meanings}", idea_score.meanings())}.get(a.kind, ""), big=brief(OF.get(a.kind, a.kind)), topics=", ".join(TOPICS))
    print(f"{number}: {len(rules)} rules, {len(names) + len(drawn)} files. Start ONE fresh agent, in the background, with exactly this and nothing else:\n\n{prompt}\n\n"
          f"Then: python tools/last_read.py save {number} --reader <the agent's name> --worth yes|no --missing \"<what they looked for, and what isn't there>\" --verdict pass|fail --objection \"<its line>\" ... --slips \"<its slips>\""
          + (" --scores <file with its ten score lines>" if a.kind == "concept" else ""))
    return 0


def cmd_save(a) -> int:
    r = one(a.id)
    if r.get("verdict"):
        raise SystemExit(f"{a.id} was already read by {r['reader']}. Changed it? Pack it again, for another reader")
    if before := next((x["id"] for x in reads() if x.get("reader") == a.reader and x["subject"] == r["subject"]), None):
        raise SystemExit(f"{a.reader} read this before ({before}). The last reader has to be a fresh one")
    if (a.verdict == "pass") == bool(a.objection):
        raise SystemExit("a pass has no objections, and a fail says at least one: --objection \"<rule or request>: <what>\"")
    if a.worth == "no" and (a.verdict == "pass" or len(a.objection) != 1):
        raise SystemExit("not worth making this way is a fail with one objection, the approach: its details go when it changes")
    if len(a.missing.split()) < 6:
        raise SystemExit("--missing: what the reader looked for and which of it isn't there. \"nothing\" alone says that nobody looked")
    if r["kind"] == "concept" and not a.scores:
        raise SystemExit("--scores: the file with the reader's ten score lines (python tools/idea_score.py meanings)")
    scores = idea_score.read(a.scores.read_text(encoding="utf-8").splitlines()) if a.scores else None
    found = [review_causes.sorted_found(CAUSES[r["kind"]], o) for o in a.objection]
    rows = [{"name": what.strip() or rule, "then": rule.strip() if what else "request"} for rule, _, what in (o.partition(":") for o in a.objection)]
    records.save("last-reads", {**r, "at": now(), "reader": a.reader, "verdict": a.verdict, "read_at": now(), "objections": rows, "slips": [{"name": a.missing, "then": "missing"}] + ([{"name": a.slips, "then": None}] if a.slips else [])})
    print(f"{a.id}: {a.verdict}." + ("" if a.verdict == "pass" else " Mend all of it, each where it comes from, then ONE rebuild, one check, and pack it again for a new reader. To keep one all the same: last_read.py answer " + a.id + " <n> --why \"...\""))
    if a.slips:
        print("Slips, mend them in the reply. No new reader for these.")
    if scores:
        print(idea_score.save(r["subject"], a.reader, scores, a.id, r.get("job_id")))
    if a.worth == "no":
        print("NOT WORTH MAKING THIS WAY: change the approach or drop it. Mend none of its details.")
    if found:
        print(review_causes.saw(CAUSES[r["kind"]], r["subject"], a.id, found, a.reader, r.get("job_id")))
    return 0


def cmd_answer(a) -> int:
    r = one(a.id)
    if not 1 <= a.n <= len(r.get("objections") or []):
        raise SystemExit(f"{a.id} has {len(r.get('objections') or [])} objections")
    if len(a.why.split()) < 5:
        raise SystemExit("--why must say it in a sentence: the owner reads it")
    records.save("last-reads", {**r, "at": now(), "answered": [x for x in r.get("answered") or [] if x["then"] != str(a.n)] + [{"name": a.why, "then": str(a.n)}]})
    if cause := next((x.partition(":")[2].strip() for x in reversed(r["objections"][a.n - 1]["name"].split("|")) if re.match(r"\s*(same|new):", x, re.I)), ""):
        review_causes.keep(cause, a.id, a.why)
    print(f"{a.id}: objection {a.n} stays, and the receipt says so.")
    return 0


def told(r: dict) -> str:
    out = [f"{r['id']} {r['kind']} {r['subject']}: {r.get('verdict') or 'being read'}{' by ' + r['reader'] if r.get('reader') else ''}"]
    why = {x["then"]: x["name"] for x in r.get("answered") or []}
    return "\n".join(out + [f"  {n}. {o['then']}: {o['name']}" + (f" (kept: {why[str(n)]})" if str(n) in why else "") for n, o in enumerate(r.get("objections") or [], 1)]
                     + [f"  {x['then'] or 'slips'}: {x['name']}" for x in r.get("slips") or []] + [f"  cause mended before this read, {x['then']}: {x['name']}" for x in r.get("causes") or []])


def cmd_show(a) -> int:
    print("\n".join(told(r) for r in ([one(a.id)] if a.id else reads()[-10:])) or "Nothing was read yet.")
    return 0


# --- for task.py finish -----------------------------------------------------------------
def standing(kind: str, file: Path | None, job_id: str | None) -> tuple[dict | None, str]:
    """(what the receipt says of the last read, why there is none that counts). A build's read has to be of these very bytes; a craft's of this job."""
    if kind in ("build", "interim"):
        print_ = receipt.fingerprint(file)
        found = [r for r in reads() if any(x["then"] == print_ for x in r.get("shown") or []) and r["kind"] in ("build", kind)]
    else:
        found = [r for r in reads() if r["kind"] == kind and job_id and r.get("job_id") == job_id]
    if not found:
        return None, "nobody read it as the owner would see it"
    r = found[-1]
    if not r.get("verdict"):
        return None, f"{r['id']} is still being read"
    why = {x["then"]: x["name"] for x in r.get("answered") or []}
    if left := [f"{o['then']}: {o['name']}" for n, o in enumerate(r.get("objections") or [], 1) if str(n) not in why]:
        return None, f"the last reader objects ({r['id']}): " + "; ".join(left)
    return {"id": r["id"], "reader": r["reader"], "kept": [{"objection": o["name"], "why": why[str(n)]} for n, o in enumerate(r.get("objections") or [], 1)]}, ""


def interim(files: list[Path]) -> tuple[list[dict], list[str]]:
    """(the reads that passed, why some file has none) of the builds an answer rests on. A read of the finished build counts too: it shows more."""
    got, why = [], []
    for f in files:
        read, unread = standing("interim", f, None)
        got += [read] if read and read not in got else []
        why += [f"{f.name}: {unread}"] if unread else []
    return got, why


def passed_in(job_id: str) -> bool:
    """Whether the newest answer on the way of this job was read and passed."""
    mine = [r for r in reads() if r["kind"] == "interim" and r.get("job_id") == job_id]
    if not mine:
        return False
    kept = {x["then"] for x in mine[-1].get("answered") or []}
    return bool(mine[-1].get("verdict")) and all(str(n) in kept for n, _ in enumerate(mine[-1].get("objections") or [], 1))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    x = sub.add_parser("pack")
    x.add_argument("kind", choices=KINDS)
    x.add_argument("subject")
    x.add_argument("--asked", required=True)
    x.add_argument("--message", required=True)
    x.add_argument("--show", action="append", default=[])
    x.add_argument("--build")
    x.add_argument("--loadout", action="append", default=[])
    x.add_argument("--fine", action="append", default=[], metavar="CHECK=WHY")
    x.add_argument("--without", action="append", default=[], metavar="RULE", help="only to test the reader: leave a rule out, to see whether they find the fault without it")
    x = sub.add_parser("save")
    x.add_argument("id")
    x.add_argument("--reader", required=True)
    x.add_argument("--verdict", choices=("pass", "fail"), required=True)
    x.add_argument("--worth", choices=("yes", "no"), required=True, help="what the reader said to the first question: is it worth making at all, this way")
    x.add_argument("--objection", action="append", default=[])
    x.add_argument("--missing", default="", help="what the reader looked for and didn't find")
    x.add_argument("--slips", default="")
    x.add_argument("--scores", type=Path, help="a concept: the reader's ten score lines")
    x = sub.add_parser("brief")
    x.add_argument("kind", choices=JOB)
    x = sub.add_parser("answer")
    x.add_argument("id")
    x.add_argument("n", type=int)
    x.add_argument("--why", required=True)
    x = sub.add_parser("again")
    x.add_argument("id")
    x.add_argument("--words", action="store_true", help="only what the reply, notes and lists say: no Path of Building, a second instead of minutes")
    x = sub.add_parser("show")
    x.add_argument("id", nargs="?")
    a = p.parse_args()
    return {"pack": cmd_pack, "save": cmd_save, "answer": cmd_answer, "brief": cmd_brief, "again": cmd_again, "show": cmd_show}[a.cmd](a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
