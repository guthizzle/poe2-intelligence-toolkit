#!/usr/bin/env python3
"""What gloves turn into on a Martial Artist with Way of the Stonefist, which Path of Building leaves out.

  python tools/stonefist.py list ["area of effect"]                   every glove modifier with those words, before or after, and what it becomes
  python tools/stonefist.py worn build.xml [--loadout "<name>"]       the worn gloves changed over, and what the build then does in PoB
  python tools/stonefist.py worn build.xml --gloves gloves.txt        the same for other gloves, as copied in the game or from PoB

The passive turns the base into Fists of Stone and each explicit modifier into a stronger related one. The list is poe2db's, in the tables
stonefist_change and stonefist_modifier (`python tools/get.py stonefist` fills them, one page). Uniques have changes of their own, which aren't in it:
https://poe2db.tw/us/Way_of_the_Stonefist shows them. A changed roll stands as far along its range as the old one did in its own, which is our guess.
Lines PoB can't read are named: they count for nothing in its numbers. It changes no file.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402
import db  # noqa: E402
import poe2db_gems  # noqa: E402
from pob_headless import Pob, PobError  # noqa: E402

PAGE = "Way_of_the_Stonefist"
FILE = "stonefist/changes.jsonl"
PASSIVE = "Way of the Stonefist"
BASE = "Fists of Stone"
RANGE = re.compile(r"\((-?[\d.]+)-(-?[\d.]+)\)|(?<![\d.(-])(-?\d+(?:\.\d+)?)")
BADGE = re.compile(r'<span class="badge[^>]*>.*?</span>', re.S)
SIDES = {"Prefix": "prefix", "Suffix": "suffix", "Unique": "cultivated"}
MARKS = re.compile(r"\{[^}]*\}")


class Change(NamedTuple):
    was: str        # lines apart by a newline, rolls as (3-5)
    becomes: str
    side: str       # prefix, suffix or cultivated
    comes_from: str


# --- the page -------------------------------------------------------------------------
def words(cell: str) -> str:
    text = poe2db_gems.plain(BADGE.sub("", cell)).replace("—", "-").replace("–", "-")
    return "\n".join(x.strip() for x in text.split(" / ") if x.strip())


def read(page: str) -> list[Change]:
    """The rows of the page's table of glove modifiers."""
    start = page.find('<h5 class="card-header">Modifiers /')
    out = []
    for row in re.findall(r"<tr>(.*?)</tr>", page[start:page.find("</table>", start)] if start >= 0 else "", re.S):
        cells = re.findall(r"<td>(.*?)</td>", row, re.S)
        if len(cells) != 2:
            continue
        was, _, rest = cells[0].partition('<span class="badge')
        side, _, rest = rest.partition("</span>")
        out.append(Change(words(was), words(cells[1]), SIDES[side.rpartition(">")[2]], poe2db_gems.plain(rest)))
    return out


def build() -> str:
    """Reads the page anew and writes the table's file. Each row names the modifiers of data/item-mods/ with its text."""
    page = poe2db_gems.fetch(PAGE, again=True)
    found = read(page or "")
    if len(found) < 300:
        raise SystemExit(f"{poe2db_gems.SITE}{PAGE} gave {len(found)} modifiers where over 400 were: the page has changed or can't be reached")
    known: dict[str, list[str]] = {}
    for m in db.rows(datasets.DATA / "item-mods/mods.jsonl"):
        known.setdefault(m["text"].replace(" (Local)", "").lower(), []).append(m["id"])
    folder = datasets.DATA / "stonefist"
    folder.mkdir(parents=True, exist_ok=True)
    rows = [{"id": n, **c._asdict(), "modifiers": known.get(c.was.lower(), [])} for n, c in enumerate(found, 1)]
    (datasets.DATA / FILE).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    datasets.stamp(folder, [f"poe2db.tw/us/{PAGE}"])
    return f"built   stonefist: {len(rows)} glove modifiers and what each becomes; {sum(1 for r in rows if not r['modifiers'])} of them have no row in the modifier table"


# --- the change -----------------------------------------------------------------------
def changes() -> list[Change]:
    if not (datasets.DATA / FILE).exists():
        raise SystemExit("the table isn't here yet: python tools/get.py stonefist")
    return [Change(*(r[k] for k in Change._fields)) for r in db.rows(datasets.DATA / FILE)]


def find(text: str) -> list[Change]:
    """The changes with every one of these words, before or after."""
    wanted = text.lower().split()
    return [c for c in changes() if all(w in f"{c.was} {c.becomes} {c.comes_from}".lower() for w in wanted)]


def shape(text: str) -> str:
    return RANGE.sub("#", text).lower()


def numbers(text: str) -> list[tuple[float, float]]:
    return [(float(a or c), float(b or c)) for a, b, c in RANGE.findall(text)]


def share(rolled: str, was: str) -> float | None:
    """How far along its range a line rolled, 0 to 1, or None when it is no roll of this modifier."""
    if shape(rolled) != shape(was):
        return None
    at = []
    for (x, _), (lo, hi) in zip(numbers(rolled), numbers(was)):
        lo, hi = sorted((lo, hi))
        if not lo - 1e-6 <= x <= hi + 1e-6:
            return None
        at += [(x - lo) / (hi - lo)] if hi > lo else []
    return sum(at) / len(at) if at else 0.5


def rolled(text: str, far: float) -> str:
    """A modifier's text with every range at this share of its way."""
    def one(m: re.Match) -> str:
        if m[3] is not None:
            return m[0]
        whole = "." not in m[1] + m[2]
        x = float(m[1]) + (float(m[2]) - float(m[1])) * far
        return str(round(x)) if whole else f"{x:.2f}".rstrip("0").rstrip(".")
    return RANGE.sub(one, text)


def change(lines: list[str], known: list[Change]) -> list[tuple[list[str], str | None]]:
    """[(the old lines of one modifier, what they become or None)]. A modifier of two lines is looked for before those of one."""
    left, out = list(lines), []
    for c in sorted(known, key=lambda c: -c.was.count("\n")):
        parts = c.was.split("\n")
        while True:
            took, far = [], []
            for part in parts:
                hit = next(((x, s) for x in left if x not in took and (s := share(x, part)) is not None), None)
                if not hit:
                    break
                took.append(hit[0])
                far.append(hit[1])
            if len(took) < len(parts):
                break
            for x in took:
                left.remove(x)
            out.append((took, rolled(c.becomes, sum(far) / len(far))))
    return out + [([x], None) for x in left]


def transformed(item: dict, known: list[Change]) -> tuple[str, list[tuple[list[str], str | None]]]:
    """(the gloves as Fists of Stone, for PoB; what became of each explicit modifier). item: as pob.read_item gives it."""
    raw = item["raw"].splitlines()
    head = next(n for n, x in enumerate(raw) if x.startswith("Implicits: "))
    pairs = change([x["text"] for x in item["lines"] if x["kind"] == "explicit"], known)
    stay = [x for x in raw[head + 1:] if re.match(r"\{(enchant|rune)\}", x)]      # the old base's own lines go
    base = ("Runeforged " if any(x.startswith("Runeforged ") for x in raw[:head]) else "") + BASE
    own = [i["text"] for i in next(b["implicits"] for b in db.rows(datasets.DATA / "item-bases/bases.jsonl") if b["name"] == base) if i["text"]]
    about = [x for x in raw[:head] if re.match(r"(Sockets|Rune|Quality|Item Level|LevelReq): ", x)]
    body = [x for old, new in pairs for x in (new.split("\n") if new else old)]
    return "\n".join(["Rarity: RARE", item["name"], base, *about, f"Implicits: {len(stay) + len(own)}", *stay, *own, *body]), pairs


def worn(pob: Pob, gloves: str = "") -> dict:
    """The open loadout's gloves, or these, as they are and changed over: {"name", "raw", "pairs", "unread": lines PoB can't count, "as_is", "changed": metrics}."""
    raw = gloves or pob._ask({"cmd": "describe"})["items"].get("Gloves")
    if not raw:
        raise PobError("the loadout wears no gloves")
    item = pob.read_item(raw)
    if item["rarity"] == "UNIQUE":
        raise PobError(f"unique gloves have changes of their own, which this table lacks: {poe2db_gems.SITE}{PAGE}")
    new, pairs = transformed(item, changes())
    return {"name": item["name"], "raw": new, "pairs": pairs, "unread": [x["text"] for x in pob.read_item(new)["lines"] if not x["read"]],
            **{k: pob.swap(items=[{"slot": "Gloves", "raw": r}]) for k, r in (("as_is", raw), ("changed", new))}}


def says(found: dict, takes: bool) -> list[str]:
    out = [f"{found['name']} as {BASE}:"]
    for old, new in found["pairs"]:
        out.append(f"  {' / '.join(old)}  ->  {new.replace(chr(10), ' / ') if new else 'NO CHANGE KNOWN, kept as it is'}")
    a, b = found["as_is"], found["changed"]
    out.append(f"in PoB: {b['dps']:,.0f} DPS instead of {a['dps']:,.0f}" + (f" ({b['dps'] / a['dps'] - 1:+.0%})" if a["dps"] else "") + f", effective life {b['ehp']:,.0f} instead of {a['ehp']:,.0f}, resistances "
               f"{b['fire_res']:.0f}/{b['cold_res']:.0f}/{b['lightning_res']:.0f}/{b['chaos_res']:.0f} instead of {a['fire_res']:.0f}/{a['cold_res']:.0f}/{a['lightning_res']:.0f}/{a['chaos_res']:.0f}")
    out += [f"PoB can't read these, so they count for nothing above: {'; '.join(found['unread'])}"] if found["unread"] else []
    out += [] if takes else [f"NOTE: this loadout doesn't have {PASSIVE}, so its gloves stay as they are until it takes that passive"]
    return out


def takes_it(pob: Pob) -> bool:
    return any(n["name"] == PASSIVE for n in pob.view()["nodes"])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    show = sub.add_parser("list", help="what glove modifiers become")
    show.add_argument("words", nargs="?", default="")
    on = sub.add_parser("worn", help="a build's gloves changed over, measured in PoB")
    on.add_argument("build", type=Path)
    on.add_argument("--loadout")
    on.add_argument("--gloves", type=Path, help="a text file with other gloves")
    a = ap.parse_args()
    if a.do == "list":
        rows = find(a.words)
        for c in rows:
            print(f"{c.side}{' (' + c.comes_from + ')' if c.comes_from else ''}: {c.was.replace(chr(10), ' / ')}  ->  {c.becomes.replace(chr(10), ' / ')}")
        print(f"{len(rows)} modifiers")
        return 0 if rows else 1
    try:
        with Pob() as pob:
            pob.load(a.build)
            if a.loadout:
                pob.loadout(a.loadout)
            print("\n".join(says(worn(pob, a.gloves.read_text(encoding="utf-8") if a.gloves else ""), takes_it(pob))))
    except (PobError, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
