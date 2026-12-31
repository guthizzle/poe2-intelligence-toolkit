#!/usr/bin/env python3
"""The last reader: one fresh agent who sees exactly what the owner would see and says what they would object to (decision 0064).

  python tools/last_read.py pack build <file.xml> --asked "<the owner's request, word for word>" --message <file with the reply> --show <file> ...
                                  [--build <build>] [--loadout "<name>" ...] [--fine <check>="<why>"]
  python tools/last_read.py pack craft "<craft or list>" --asked "..." --message <file> [--show <file> ...]
  python tools/last_read.py pack interim "<what the owner would do on it>" --show <a.xml> [--show <b.xml> ...] --asked "..." --message <file> [--loadout "<name>" ...]
      BEFORE any answer the owner would act on in the game while the build isn't finished: a class, a respec, something to buy, a loadout to level with.
      Then: task.py finish build <a.xml> [<b.xml> ...] --interim "<the same line>"
      makes the reader's folder: the request, the reply, everything that comes with it, what PoB shows of a .xml, a picture of each passive tree, and the owner's rules in their words.
      Prints the prompt for the reader. --loadout: only these, when the reply is about them. --asked may be a file. It refuses a reply that breaks a rule on wording
      (tools/message_check.py); --fine keeps one with a reason.
  python tools/last_read.py save <id> --reader <name> --verdict pass|fail [--objection "<rule id, or request>: <what, where>" ...]
  python tools/last_read.py answer <id> <objection's number> --why "..."        keeps something the reader objected to. The receipt says so to the owner
  python tools/last_read.py show [<id>]

Do it last: after build_check.py passes and the other reviewers are done, with the reply exactly as it will be sent, without its receipt line.
The reader is a new agent each time, never a reviewer or the maker, and gets the printed prompt and nothing else: no reasons, no findings, no earlier objections.
A fail means: fix it, pack again, new reader. `task.py finish build|craft` wants a read that passed on these very files, and the receipt names it.
Not for the owner (a test build)? finish ... --skip last-read="<why>", and the receipt says so. PoB for .xml files: tools/pob_headless.py setup.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import message_check  # noqa: E402
import owner_rules  # noqa: E402
import paths  # noqa: E402
import receipt  # noqa: E402
import records  # noqa: E402
import shared_records  # noqa: E402

KINDS = ("build", "craft", "interim")
OF = {"interim": "build"}      # whose rules hold for it
NUMBERS = {"dps": "Full DPS", "ehp": "effective life", "life": "life", "es": "Energy Shield", "armour": "armour", "evasion": "evasion", "fire_res": "fire resistance", "cold_res": "cold resistance",
           "lightning_res": "lightning resistance", "chaos_res": "chaos resistance", "rarity": "item rarity", "move": "movement speed (times normal)", "mana": "mana", "spirit": "Spirit"}
COLOUR = re.compile(r"\^(?:x[0-9A-Fa-f]{6}|\d)")
PROMPT = """You are the last reader before something goes to a Path of Exile 2 player. Everything you need is in the folder {folder}.
Use nothing else: no other folder, no saved notes, no records of earlier reviews, no search for who made this or why. If you were given a toolkit's rules, they are not your job here.
Put yourself in the player's place. They know the game well, asked for something in their own words, and look at the thing itself, not only at the reply.
{interim}ROUND 1. Open {first} and every other file except {second}. Then write one line for every part before you go on: each group of passives, each skill with its links, each piece of gear, each step, each finished item.
  <part> | what it is for | when it works, and when it doesn't | whole, or what is missing or could go in its place | odd or not, and why
  Don't make excuses for the maker. "Acceptable", "slightly odd" or a reason you thought of yourself is odd: the player will ask why, and nothing they get answers it.
  A group is what stands together under one condition: go through what is in it, and ask of each kind of thing there why it is under that condition. An item is all its lines together: who wears it, and what is still open on it.
  On a page or picture, go through every piece of text on the screen: what would the player do differently without it? One that changes nothing is odd, and could go.
{trees}ROUND 2. Only now open {second}: what they have told us before. Hold the request and each of these against everything.
You are not checking sums. Say what this player would write back about: every "odd" of round 1 that you still can't explain, also when no rule names it or the reply admits it, then what round 2 found.
The choices that shape the result come before the wording. "pass" is a good answer when you would expect no complaint.
Answer with your lines of round 1, then one line "VERDICT: pass" or "VERDICT: fail", then one line for each objection, the worst first:
<rule id, or request, or odd>: <what it is and exactly where, in one or two sentences>"""
TREES = """  THE TREES: open every picture of a passive tree and look at it before you read its list of passives. START is where the class begins. Then answer for each, one line a question:
  <picture> | does this tree make sense for this class? What does it take near its own start, and what near another class's? A long way round needs something at its end that nothing nearer gives
  <picture> | each branch from the main path to its end: how many points, what for, and is that worth so many? A jewel socket or one passive at the end of a long branch is odd until the points pay
  <picture> | which passives do nothing here? Hold each named one against the skills and gear: a weapon that isn't held, an ailment nothing causes, a kind of damage that isn't dealt
  Two trees of different classes that take nearly the same passives: one was copied from the other. That is a fail, whatever the numbers say.
"""
INTERIM = """This is an answer on the way: they will act on it in the game (choose a class, respec, buy, level) before the build is finished. Don't object that parts are still missing where the reply says so.
Object to whatever could make them choose wrong: a side that was made with less care, a tree that nobody who plays that class would take, a number that hangs on something odd.
"""
FEW_TREES = 3          # up to so many loadouts get a picture each; more share one, with the last by itself beside it
FIRST, SECOND = "1-what-they-get.md", "2-what-they-have-said.md"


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


# --- commands ------------------------------------------------------------------------
def reasoned(texts: list[str]) -> dict[str, str]:
    out = {}
    for text in texts:
        name, _, why = text.partition("=")
        if not why.strip():
            raise SystemExit(f'--fine needs a reason: --fine {name}="<why>"')
        out[name.strip()] = why.strip()
    return out


def fits(text: str) -> bool:
    try:
        return Path(text).is_file()
    except OSError:
        return False


def cmd_pack(a) -> int:
    import jobs

    message = Path(a.message).read_text(encoding="utf-8")
    asked = Path(a.asked).read_text(encoding="utf-8") if fits(a.asked) else a.asked
    shown = [Path(f).expanduser() for f in a.show]
    if a.kind == "interim" and not any(f.suffix.lower() == ".xml" for f in shown):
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
    if bad := [x for x in message_check.judge(message, OF.get(a.kind, a.kind), [f.name for f in shown]) if x[0] not in fine]:
        raise SystemExit("Not packed. Change the reply first:\n  " + "\n  ".join(f"{name}: {what}" for name, what in bad) + '\nOr, when it is right as it is: --fine <check>="<why>"')
    import builds
    about = {builds.find(a.build)["id"]} if a.build else {b for f in shown if (b := builds.of(f))} or owner_rules.named(f"{a.subject} {asked}")
    rules = [r for r in owner_rules.applying(OF.get(a.kind, a.kind), about) if r["id"] not in a.without]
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
    (folder / SECOND).write_text(second_page(rules, owner_rules.bars(about) if about else []), encoding="utf-8")
    job = jobs.current() or {}
    records.save("last-reads", {"id": number, "at": now(), "job_id": job.get("id"), "kind": a.kind, "subject": Path(a.subject).name if a.kind == "build" else a.subject, "asked": asked, "message": message,
                                "shown": [{"name": f.name, "then": receipt.fingerprint(f)} for f in shown]})
    prompt = PROMPT.format(folder=folder, first=FIRST, second=SECOND, trees=TREES if drawn else "", interim=INTERIM if a.kind == "interim" else "")
    print(f"{number}: {len(rules)} rules, {len(names) + len(drawn)} files. Start ONE fresh agent, in the background, with exactly this and nothing else:\n\n{prompt}\n\n"
          f"Then: python tools/last_read.py save {number} --reader <the agent's name> --verdict pass|fail --objection \"<its line>\" ...")
    return 0


def cmd_save(a) -> int:
    r = one(a.id)
    if r.get("verdict"):
        raise SystemExit(f"{a.id} was already read by {r['reader']}. Changed it? Pack it again, for another reader")
    if before := next((x["id"] for x in reads() if x.get("reader") == a.reader and x["subject"] == r["subject"]), None):
        raise SystemExit(f"{a.reader} read this before ({before}). The last reader has to be a fresh one")
    if (a.verdict == "pass") == bool(a.objection):
        raise SystemExit("a pass has no objections, and a fail says at least one: --objection \"<rule or request>: <what>\"")
    rows = [{"name": what.strip() or rule, "then": rule.strip() if what else "request"} for rule, _, what in (o.partition(":") for o in a.objection)]
    records.save("last-reads", {**r, "at": now(), "reader": a.reader, "verdict": a.verdict, "read_at": now(), "objections": rows})
    print(f"{a.id}: {a.verdict}." + ("" if a.verdict == "pass" else " Fix what they object to and pack it again for a new reader. To keep one all the same: last_read.py answer " + a.id + " <n> --why \"...\""))
    return 0


def cmd_answer(a) -> int:
    r = one(a.id)
    if not 1 <= a.n <= len(r.get("objections") or []):
        raise SystemExit(f"{a.id} has {len(r.get('objections') or [])} objections")
    if len(a.why.split()) < 5:
        raise SystemExit("--why must say it in a sentence: the owner reads it")
    records.save("last-reads", {**r, "at": now(), "answered": [x for x in r.get("answered") or [] if x["then"] != str(a.n)] + [{"name": a.why, "then": str(a.n)}]})
    print(f"{a.id}: objection {a.n} stays, and the receipt says so.")
    return 0


def told(r: dict) -> str:
    out = [f"{r['id']} {r['kind']} {r['subject']}: {r.get('verdict') or 'being read'}{' by ' + r['reader'] if r.get('reader') else ''}"]
    why = {x["then"]: x["name"] for x in r.get("answered") or []}
    return "\n".join(out + [f"  {n}. {o['then']}: {o['name']}" + (f" (kept: {why[str(n)]})" if str(n) in why else "") for n, o in enumerate(r.get("objections") or [], 1)])


def cmd_show(a) -> int:
    print("\n".join(told(r) for r in ([one(a.id)] if a.id else reads()[-10:])) or "Nothing was read yet.")
    return 0


# --- for task.py finish -----------------------------------------------------------------
def standing(kind: str, file: Path | None, job_id: str | None) -> tuple[dict | None, str]:
    """(what the receipt says of the last read, why there is none that counts). A build's read has to be of these very bytes; a craft's of this job."""
    if kind in ("build", "interim"):
        print_ = receipt.fingerprint(file)
        found = [r for r in reads() if any(x["then"] == print_ for x in r.get("shown") or []) and (kind == "interim" or r["kind"] == "build")]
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
    x.add_argument("--objection", action="append", default=[])
    x = sub.add_parser("answer")
    x.add_argument("id")
    x.add_argument("n", type=int)
    x.add_argument("--why", required=True)
    x = sub.add_parser("show")
    x.add_argument("id", nargs="?")
    a = p.parse_args()
    return {"pack": cmd_pack, "save": cmd_save, "answer": cmd_answer, "show": cmd_show}[a.cmd](a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
