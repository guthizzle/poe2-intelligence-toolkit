#!/usr/bin/env python3
"""The player's own characters: which there are, and any of them as a PoB build file that every other tool reads.

  python tools/characters.py account "<poe.ninja profile link>"    once: whose characters. Kept in the private folder
  python tools/characters.py list            every character with class, level and league, and which ones are saved here
  python tools/characters.py open <name>     the page to open in a browser and the script to run there; its answer goes to `save`
  python tools/characters.py save <name> <file> [--account crafting-alt]    what the script returned, a PoB share code, or a build file saved by PoB
  python tools/characters.py show <name>     level, passives, gear and gems of the saved one, how old it is, and its path

`list` works from anywhere. One character needs a browser: poe.ninja shows its character pages to people and stops programs with a
check, which nobody gets round. Needs, once: the player signs in with their Path of Exile account on https://poe.ninja/account and
leaves the profile public. Any level works. poe.ninja reads characters now and then by itself; for today's state, or one it never read,
the player presses "Refresh character" on that character's page, signed in. That access ends after 90 days; until it is given again the pages stay old, and `list`, `save` and `show` say so.
Without poe.ninja: the player imports the character in Path of Building and saves it, or copies its share code, and `save` takes that.
--league <part of its name> tells two characters of one name apart. Everything goes to the private folder's characters/. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import accounts  # noqa: E402
import build_xml  # noqa: E402
import paths  # noqa: E402
import records  # noqa: E402
import share_code  # noqa: E402

SITE = "https://poe.ninja"
CONNECT = f"{SITE}/account"
PROFILE = re.compile(r"(?:https?://)?poe\.ninja/(?:poe2/)?profile/([^/?#\s]+)")
ACCESS = timedelta(days=90)       # how long poe.ninja may read an account, from its account page (2026-12-28)
OLD = timedelta(hours=12)         # a character read longer ago than this may wear something else now
FALLBACK = "Or import the character in Path of Building, save it there, and give that file or its share code to `save`."


class Problem(Exception):
    pass


def folder() -> Path:
    return paths.private("characters")


def now() -> datetime:
    return datetime.now(timezone.utc)


def when(text: str | None) -> datetime | None:
    """A time as poe.ninja writes it. It gives up to seven decimals, more than Python reads."""
    return datetime.fromisoformat(re.sub(r"\.\d+", "", text).replace("Z", "+00:00")) if text else None


def ago(then: datetime | None) -> str:
    if not then:
        return "never"
    hours = (now() - then).total_seconds() / 3600
    return f"{max(hours * 60, 0):.0f} min ago" if hours < 1 else f"{hours:.0f} h ago" if hours < 48 else f"{hours / 24:.0f} days ago"


def account() -> dict:
    said, old = records.newest_setting("account"), folder() / "account.json"   # the file is from before settings were rows
    if not said and old.exists():
        was = json.loads(old.read_text(encoding="utf-8"))
        records.set_setting("account", was["account"], was["connected"])
        said = records.newest_setting("account")
    if not said:
        raise Problem(f'no account is set. The player connects it on {CONNECT}, then: python tools/characters.py account "<profile link>"')
    return {"account": said["value"], "connected": said["at"]}


def access(own: dict) -> str:
    """A warning when poe.ninja's access to the account has run out or soon will, else nothing."""
    ends = when(own["connected"]) + ACCESS
    left = (ends - now()).days
    if left > 7:
        return ""
    state = f"ended about {ends:%d %B %Y}" if ends < now() else f"ends about {ends:%d %B %Y}"
    return (f"WARNING: poe.ninja's 90 days of access to the account {state}. Then characters stay as they last were. The player connects again "
            f"on {CONNECT}, and you run `characters.py account` with the profile link again.")


def set_account(link: str) -> str:
    found = PROFILE.search(link)
    name = found[1] if found else link.strip().replace("#", "-")
    if not re.fullmatch(r"[^\s/?#]+-\d{3,6}", name):
        raise Problem("that is no poe.ninja profile link: it looks like https://poe.ninja/poe2/profile/<account>-<number>")
    records.set_setting("account", name, now().isoformat(timespec="seconds"))
    return "Saved. poe.ninja's 90 days are counted from now."


def fetch(own: dict) -> list[dict]:
    """The character list of the profile page. The number at the end of the address marks a version, and a high one gives the newest list."""
    url = f"{SITE}/poe2/api/profile/characters/{own['account']}/{int(now().timestamp())}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "poe2-intelligence-toolkit/1.0"}), timeout=30) as r:
            rows = json.load(r)
    except urllib.error.HTTPError as e:
        why = {403: "it stopped this program with a check, which nobody gets round", 404: "it knows no such public profile",
               429: "too many requests: leave it alone for an hour"}.get(e.code, "")
        raise Problem(f"poe.ninja answered {e.code}{': ' + why if why else ''}. Open {SITE}/poe2/profile/{own['account']} in a browser to read the "
                      f"list there. If that shows nothing either, the profile is private or its access has ended: {CONNECT}. {FALLBACK}") from None
    except (OSError, ValueError) as e:
        raise Problem(f"poe.ninja gave no list ({e}). {FALLBACK}") from None
    if not isinstance(rows, list) or not all(isinstance(r, dict) and r.get("name") for r in rows):
        raise Problem("poe.ninja's list has changed its form: tools/characters.py needs a look")
    if not rows:
        raise Problem(f"the profile lists no characters. The player checks on {CONNECT} that it is connected and public. {FALLBACK}")
    return rows


def pick(rows: list[dict], name: str, league: str | None) -> dict:
    hits = [r for r in rows if r["name"].casefold() == name.casefold() and (not league or league.casefold() in r["league"].casefold())]
    if not hits:
        raise Problem(f"no character called {name}{f' in {league}' if league else ''} on the profile. python tools/characters.py list. A new one "
                      f"shows once the player has refreshed the list on poe.ninja, signed in. {FALLBACK}")
    return hits[0]       # the list is newest first


def saved(name: str) -> Path:
    if not re.fullmatch(r"\w+", name):
        raise Problem(f"{name!r} is no character name")
    return folder() / f"{name.lower()}.xml"


def note(name: str) -> dict:
    """What is known about a saved character besides its build."""
    file = saved(name).with_suffix(".json")
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def of_class(kind: str) -> dict:
    """The saved character of this class or ascendancy that was read last, or {}."""
    found = [json.loads(f.read_text(encoding="utf-8")) for f in folder().glob("*.json") if f.stem != "account"]
    return max((n for n in found if kind and n.get("class") == kind), key=lambda n: when(n.get("updated")) or datetime.min.replace(tzinfo=timezone.utc), default={})


def starting_point(cls: str) -> tuple[str, bool]:
    """(what a build of this class that is being played starts from, in words; whether that is known well enough). cls as builds.py keeps it: "Warrior, Titan"."""
    kind = cls.rpartition(",")[2].strip()
    if not (who := of_class(kind)):
        return f"no {kind or 'character'} of the owner is read yet, so what they wear is unknown: python tools/characters.py list", False
    read = when(who.get("updated"))
    old = not read or now() - read > OLD
    unnamed = accounts.of(who) == accounts.UNKNOWN
    return (f"{who['name']}, level {who['level']} {kind}, read {ago(read)}: python tools/characters.py show {who['name']}" + ("; read it again first" if old else "")
            + (f"; its gear counts as nobody's: save it with --account {accounts.MAIN} or {accounts.ALT}" if unnamed else "")), not old and not unnamed


def account_of_profile() -> str:
    """The account the other characters from the connected profile belong to. One profile is one account, so it is no guess; unknown when they don't agree."""
    found = {accounts.of(n) for f in folder().glob("*.json") if f.stem != "account" and not (n := json.loads(f.read_text(encoding="utf-8"))).get("from")} - {accounts.UNKNOWN}
    return found.pop() if len(found) == 1 else accounts.new()


def list_all() -> str:
    own = account()
    out, league = [], None
    for r in sorted(fetch(own), key=lambda r: r["league"]):
        if r["league"] != league:
            league = r["league"]
            out.append(f"\n{league}")
        kept = note(r["name"]) if saved(r["name"]).exists() else {}
        kept = kept if kept.get("league") in (None, league) else {}
        kind = r.get("className") or kept.get("class") or "class unknown"
        read = f"read {ago(when(r['updated']))}" if r.get("updated") else "never read by poe.ninja: needs Refresh character"
        out.append(f"  {r['name']:24} {r['level']:>3}  {kind:24} {read}" + (f"; saved here, {ago(when(kept['updated']))}" if kept else ""))
    out += ["", f'"Refresh character" is on each character\'s page, for the signed-in player: {SITE}/poe2/profile/{own["account"]}']
    return "\n".join([*out, "One of them as a build file: python tools/characters.py open <name>", access(own)]).strip()


def open_page(name: str, league: str | None) -> str:
    own = account()
    r = pick(fetch(own), name, league)
    page = f"{SITE}/poe2/profile/{own['account']}/{r['leagueUrl']}/character/{r['name']}"
    if not r.get("updated"):
        raise Problem(f"poe.ninja never read {r['name']}. The player opens {page} signed in and presses Refresh character. {FALLBACK}")
    script = (Path(__file__).parent / "character_page.js").read_text(encoding="utf-8")
    return "\n".join(x for x in (
        access(own), f"1. Open in a browser (a person's, or a browser tool): {page}",
        f"   poe.ninja read it {ago(when(r['updated']))}. For today's state the signed-in player presses Refresh character there first.",
        "   If it shows a bot check, stop and let the player pass it.",
        "2. Run this script there, once per character and with some seconds between two.",
        f"3. Write what it returns to a file, every line as it is, and run: python tools/characters.py save {r['name']} <file>",
        "   Each line has its own sum, so a line copied wrongly is named.", "", script) if x is not None)


def unpack(text: str) -> tuple[str, dict]:
    """The build in what the page's script returned, a share code or a build file, and what the script said about it."""
    text = text.strip()
    if text.startswith("<"):
        return text, {}
    if text.startswith("FAILED"):
        raise Problem(text)
    if not text.startswith("{"):
        return share_code.decode(text), {}
    first, *lines = text.splitlines()
    about, parts, bad = json.loads(first), {}, []
    for line in filter(str.strip, lines):
        n, total, part = (*line.split(), "", "", "")[:3]
        if not n.isdigit() or f"{zlib.adler32(part.encode()):x}" != total:
            bad.append(n)
        else:
            parts[int(n)] = part
    bad += [str(n) for n in range(max(parts, default=0) + 1) if n not in parts and str(n) not in bad]
    if bad:
        raise Problem(f"these lines were copied wrongly or are missing: {', '.join(bad)}. Correct them in the file and save again")
    code = "".join(parts[n] for n in sorted(parts))
    if f"{zlib.adler32(code.encode()):x}" != about.pop("sum"):
        raise Problem("the last lines are missing. Copy the whole answer")
    return share_code.decode(code), about


def save(name: str, file: Path, account: str | None = None) -> str:
    path = saved(name)
    try:
        text = file.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise Problem(f"can't read {file}: {e}") from None
    try:
        xml, about = unpack(text)
        root = ET.fromstring(xml)
    except (share_code.CodeError, ET.ParseError, ValueError) as e:
        raise Problem(f"that holds no PoB build: {e}") from None
    build = root.find("Build")
    if root.tag != "PathOfBuilding2" or build is None:
        raise Problem("that is no Path of Building (PoE2) build")
    if about and about["name"].casefold() != name.casefold():
        raise Problem(f"that is {about['name']}, not {name}")
    if not about:   # from PoB: nothing says when the character was read, so the file's own time stands in
        ascended = build.get("ascendClassName")
        about = {"name": name, "level": int(build.get("level", 0)), "class": ascended if ascended not in (None, "None") else build.get("className"),
                 "updated": datetime.fromtimestamp(file.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"), "from": "Path of Building"}
    before = accounts.of(note(name)) if path.with_suffix(".json").exists() else accounts.UNKNOWN
    about["account"] = account or (before if before != accounts.UNKNOWN else accounts.new() if about.get("from") else account_of_profile())
    if about["account"] == accounts.UNKNOWN:
        print("note: no build counts this character's gear as owned until it is saved with --account main or crafting-alt", file=sys.stderr)
    folder().mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() != xml.encode("utf-8"):   # an earlier state may still be wanted, to compare
        old = folder() / "earlier"
        old.mkdir(exist_ok=True)
        stamp = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
        path.replace(old / f"{path.stem}.{stamp:%Y%m%d-%H%M%S}.xml")
    path.write_bytes(xml.encode("utf-8"))
    path.with_suffix(".json").write_text(json.dumps(about), encoding="utf-8")
    import owned
    try:
        owned.page()          # what a character wears is owned: the app's Gear page follows
    except (OSError, SystemExit) as e:
        print(f"note: the Gear page wasn't updated ({e}): python tools/owned.py page", file=sys.stderr)
    held = subprocess.run([sys.executable, str(Path(__file__).with_name("boss_kills.py")), "copy", name], capture_output=True, text=True, encoding="utf-8")   # a command of its own: it needs PoB
    if held.returncode:
        print(f"note: its boss fights weren't held against this copy ({held.stderr.strip()[-200:]}): python tools/boss_kills.py copy {name}", file=sys.stderr)
    elif held.stdout.strip():
        print(held.stdout.strip())
    return show(name)


def show(name: str) -> str:
    path = saved(name)
    if not path.exists():
        raise Problem(f"{name} isn't saved here. python tools/characters.py open {name}")
    root, about = build_xml.parse(path).getroot(), note(name)
    build = root.find("Build")

    def active(group: str, one: str, key: str) -> ET.Element | None:
        top = root.find(group)
        rows = top.findall(one) if top is not None else []
        return next((r for r in rows if r.get("id") == top.get(key)), rows[0] if rows else None)

    items = {i.get("id"): (i.text or "").strip().splitlines() for i in root.iter("Item")}
    worn, sockets = active("Items", "ItemSet", "activeItemSet"), []
    specs = root.findall("Tree/Spec")
    spec = specs[min(int(root.find("Tree").get("activeSpec", 1)), len(specs)) - 1] if specs else None
    gear = []
    for slot in worn.iter("Slot") if worn is not None else []:
        if lines := items.get(slot.get("itemId")):
            rarity = lines[0].partition(":")[2].strip().lower()
            title = ", ".join(lines[1:3]) if rarity in ("rare", "unique") else lines[1]
            gear.append(f"  {slot.get('name')}: {title} ({rarity})")
    if spec is not None:
        sockets = [s for s in spec.iter("Socket") if s.get("itemId") in items]
    skills = active("Skills", "SkillSet", "activeSkillSet")
    gems = []
    for skill in skills.iter("Skill") if skills is not None else []:
        names = [f"{g.get('nameSpec')} {g.get('level')}" if not n else str(g.get("nameSpec")) for n, g in enumerate(skill.iter("Gem"))]
        if names:
            gems.append("  " + " > ".join(names))
    read = when(about.get("updated"))
    wears = any(not re.match(r"  (Flask|Charm)", g) for g in gear)
    out = [f"{about.get('name', name)}: level {build.get('level')} {about.get('class') or build.get('ascendClassName')}"
           + (f", {about['league']}" if about.get("league") else ""),
           f"Read {ago(read)}" + (f", from {about['from']}" if about.get("from") else ""),
           f"Passives: {len([n for n in (spec.get('nodes') or '').split(',') if n]) if spec is not None else 0} nodes, class start and ascendancy counted; "
           f"{len(sockets)} jewels", "Gear:" if wears else "Gear: WEARS NOTHING but what is listed. The stash can't be seen, so ask before you assume a piece", *gear,
           "Gems:", *(gems or ["  none"]), f"File: {path}"]
    if read and now() - read > OLD:
        out.append(f"WARNING: this is {ago(read).removesuffix(' ago')} old. For today's state the player presses Refresh character on its poe.ninja page, then "
                   f"`open` and `save` again. If that changes nothing, the 90 days of access have ended: {CONNECT}. {FALLBACK}")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    sub.add_parser("account").add_argument("link")
    sub.add_parser("list")
    p = sub.add_parser("open")
    p.add_argument("name")
    p.add_argument("--league")
    p = sub.add_parser("save")
    p.add_argument("name")
    p.add_argument("file", type=Path)
    p.add_argument("--account", choices=accounts.NAMES, help="whose it is; a character saved before keeps its account")
    sub.add_parser("show").add_argument("name")
    a = ap.parse_args()
    try:
        print({"account": lambda: set_account(a.link), "list": list_all, "open": lambda: open_page(a.name, a.league),
               "save": lambda: save(a.name, a.file, a.account), "show": lambda: show(a.name)}[a.do]())
    except Problem as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
