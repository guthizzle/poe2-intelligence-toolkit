#!/usr/bin/env python3
"""Path of Building's settings (its Config tab) in a build file: list them, change them in a copy, and list what PoB can't read.

Usage:
  python tools/build_settings.py list <build> [--loadout "<name>"] [--find "tailwind"]
      the settings that differ from PoB's defaults; with --find every setting of that name, with its choices
  python tools/build_settings.py set <build> -o <new build.xml> [--loadout "<name>"] "Tailwind Stacks=0" enemyIsBoss=Pinnacle ...
      a copy with those settings changed for that loadout (without --loadout: the one the file is on). Name a setting by its
      text in PoB or its short name; "=default" puts it back. PoB then loads the copy, and the numbers before and after are shown
  python tools/build_settings.py unread <build> [--loadout "<name>"]
      lines of worn items, passives and custom modifiers that PoB can't read, so its numbers leave them out. Gems aren't covered

<build> is a build file, a share code, or a text file with one. The build itself is never written to, and neither is a file
that is there already.
"""
from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_xml  # noqa: E402
import share_code  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

SHOWN = ("dps", "ehp", "life", "es", "mana")


def plain(text: str) -> str:
    return re.sub(r"[^a-z0-9%]+", " ", text.lower()).strip()


def pick(options: list[dict], name: str) -> dict:
    """The one setting meant: its short name, its whole text, or a part of the text only one has."""
    want = plain(name)
    for fits in (lambda o: o["var"] == name, lambda o: plain(o["label"]) == want, lambda o: want in plain(o["label"])):
        found = [o for o in options if fits(o)] if want else []
        if len(found) == 1:
            return found[0]
        if found:
            raise PobError(f"'{name}' fits {len(found)} settings: " + ", ".join(f"{o['var']} ({o['label']})" for o in found[:8]))
    raise PobError(f"PoB has no setting called '{name}'")


def typed(option: dict, value: str) -> dict[str, str]:
    """The value as the attribute PoB's file has for this kind of setting."""
    kind, text = option["type"], value.strip()
    if kind == "check":
        if text.lower() not in ("true", "false", "yes", "no", "on", "off"):
            raise PobError(f"{option['label']} is on or off, not '{value}'")
        return {"boolean": "true" if text.lower() in ("true", "yes", "on") else "false"}
    if kind == "list":
        for fits in (lambda c: c["value"].lower() == text.lower(), lambda c: plain(c["label"]) == plain(text)):
            for choice in filter(fits, option.get("choices") or []):
                return {"number" if choice["number"] else "string": choice["value"]}
        raise PobError(f"{option['label']} can be: " + ", ".join(f"{c['value']} ({c['label']})" for c in option.get("choices") or []))
    if kind == "text":
        return {"string": value}
    if not re.fullmatch(r"-?\d+(\.\d+)?", text):
        raise PobError(f"{option['label']} is a number, not '{value}'")
    return {"number": text}


def config_set(root: ET.Element, loadout: str | None) -> ET.Element:
    config = root.find("Config")
    sets = config.findall("ConfigSet") if config is not None else []
    if loadout is None:
        active = config.get("activeConfigSet") if config is not None else None
        found = [s for s in sets if s.get("id") == active] or sets[:1]
    else:
        found = [s for s in sets if (s.get("title") or "Default") == loadout] or (sets if len(sets) == 1 else [])
    if not found:
        raise PobError(f"the file has no settings of its own for {loadout or 'the loadout it is on'}: open and save it in PoB once")
    return found[0]


def changed(build: str | Path, out: Path, changes: dict[str, str], loadout: str | None = None) -> dict:
    """Write a copy with the settings changed and let PoB confirm it: {"before", "after", "set": [(label, old, new)], "shared": loadouts}."""
    if out.exists():
        raise PobError(f"{out} is there already: give a new name")
    with share_code.as_file(build) as file, Pob() as pob:
        info = pob.load(file)
        names = pob.loadouts()
        if loadout:
            info = pob.loadout(loadout)
        options = pob.settings(every=True)
        tree = build_xml.parse(file)
        section = config_set(tree.getroot(), loadout)
        new = {}
        for name, value in changes.items():
            option = pick(options, name)
            new[option["var"]] = (option, None if value.strip().lower() == "default" else typed(option, value))
        for var, (option, value) in new.items():
            for old in [i for i in section.findall("Input") if i.get("name") == var]:
                section.remove(old)
            if value:
                ET.SubElement(section, "Input", {"name": var, **value})
        out.parent.mkdir(parents=True, exist_ok=True)
        build_xml.write(tree, out, new=True)
        try:
            after = pob.load(out)
            if loadout:
                after = pob.loadout(loadout)
            now = {o["var"]: o["value"] for o in pob.settings(every=True)}
            for var, (option, value) in new.items():
                want = next(iter(value.values())) if value else option["default"]
                have = now[var] if now[var] is not None else option["default"]
                if have != want and not (value and "number" in value and float(have) == float(want)):
                    raise PobError(f"PoB reads {option['label']} as {have}, not {want}")
        except BaseException:  # a copy nobody has confirmed doesn't stay
            out.unlink()
            raise
    users = [n for n in names if n != loadout] if loadout and len(tree.getroot().findall("Config/ConfigSet")) == 1 else []
    return {"before": info["base"], "after": after["base"], "shared": users,
            "set": [(o["label"] or v, o["value"] if o["value"] is not None else o["default"], now[v] if now[v] is not None else o["default"]) for v, (o, _) in new.items()]}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=("list", "set", "unread"))
    p.add_argument("build")
    p.add_argument("changes", nargs="*", metavar="setting=value")
    p.add_argument("--loadout")
    p.add_argument("--find")
    p.add_argument("-o", "--out", type=Path)
    a = p.parse_intermixed_args()
    if (a.cmd == "set") != bool(a.changes and a.out) or any("=" not in c for c in a.changes):
        p.error("set needs -o <new file> and at least one setting=value; list and unread take neither")
    try:
        if a.cmd == "set":
            r = changed(a.build, a.out, dict(c.split("=", 1) for c in a.changes), a.loadout)
            for label, old, new in r["set"]:
                print(f"{label} {old} -> {new}")
            print("; ".join(f"{k} {r['before'][k]:,.0f} -> {r['after'][k]:,.0f}" for k in SHOWN))
            if r["shared"]:
                print(f"NOTE: the file has one set of settings, so this also changed: {', '.join(r['shared'])}")
            print(f"wrote {a.out}")
            return 0
        with Pob() as pob:
            pob.load(a.build)
            if a.loadout:
                pob.loadout(a.loadout)
            if a.cmd == "unread":
                lines = pob.unread()
                for u in lines:
                    print(f"{u['kind']}, {u['where']}: {u['line']}")
                print(f"{len(lines)} lines PoB can't read or only in part. Its numbers leave them out; the game doesn't. Gems aren't covered.")
                return 0
            for o in pob.settings(every=bool(a.find)):
                if a.find and plain(a.find) not in plain(f"{o['label']} {o['var']}"):
                    continue
                choices = "; can be " + ", ".join(f"{c['value']} ({c['label']})" for c in o["choices"]) if o.get("choices") else ""
                print(f"{o['var']}: {o['label']} {o['value'] if o['value'] is not None else o['default']} (default {o['default']}){choices}")
    except (PobError, share_code.CodeError) as e:
        sys.exit(str(e))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
