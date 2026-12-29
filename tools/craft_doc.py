#!/usr/bin/env python3
"""The craft steps document, made from one list of crafts: shopping list, steps, prices and every trade link.

  python tools/craft_doc.py build --out <folder>     craft-now.docx and old-crafts.docx, ready to import into the document, and
        page.json, the links and prices for the owner's craft planner page (projects/craft-planner/README.md)
  python tools/craft_doc.py links                    every trade link and what it asks for
  python tools/craft_doc.py check <file>             do the links in a saved copy (.docx or text) match the list?
  python tools/craft_doc.py template                 an empty craft to copy

The list is crafting/steps.json in the private folder (--file for another). Nobody writes a link, a material's price or
what a link asks for: a purchase from a player is a row under "buy" with a "search", and the link, its price limit and its
description all come from that row. A material is a name and a count, and its price comes from the official exchange feed.

It makes no document when
  - something to buy from a player has no search, count or highest price
  - a material isn't traded on the Currency Exchange (then it belongs under "buy")
  - a step uses a currency item that isn't on that craft's shopping list ("mentions" lists the ones only named)
  - a step says to buy something that is neither linked nor on the shopping list
  - a text holds a web address
  - a craft to make or to wait with has no "priced_at", the UTC time its sale prices were last read or it last sold
  - a craft has no way out at a step, none while buying or none while selling
  - a way out ("outs": what to do when a craft goes wrong, turns out differently, or its bases or price change) stands at a
    step that isn't there, or gives a worth without "sure": seen (that price was read, or one sold) or estimate
  - a search asks for a modifier its base can't have (tools/craft_search.py check, which also warns about prices that rest on asks or a mix of bases)
  - "next", the list of what to make now (id, count, since, note), names a craft that isn't there to make

Texts may hold **bold**, `code`, {link:<id>|words} for a search of the same craft, and {price:<item> + <item>} for what
those cost together now. "status" is make, wait or old; "old" moves a craft to the second document with its "why".
Links aren't tested on the trade site (tools/trade_link.py says why). Stdlib only.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import re
import sys
import time
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import craft_rules  # noqa: E402
import craft_search  # noqa: E402
import db  # noqa: E402
import exchange_feed  # noqa: E402
import paths  # noqa: E402
import prices  # noqa: E402
import trade_link  # noqa: E402

TEMPLATE = {
    "id": "short-name", "name": "What it makes", "status": "make", "amount": "1", "spend": "1 div", "list_at": "2 div",
    "priced_at": "2026-12-26T18:00Z",
    "proof": "What backs the price", "summary": "Who buys it and what you do, in two sentences.", "gold": "",
    "check_first": "Open {link:finished|finished ones}. Go on if ...",
    "buy": [{"id": "base", "name": "Magic Dreaming Quarterstaff", "count": 10, "most": "5 chaos", "note": "",
             "search": {"item": "Dreaming Quarterstaff", "rarity": "magic", "mod": ["100% increased Physical Damage"], "any": [],
                        "any_min": 1, "not": [], "filter": ["ilvl=80:", "corrupted=no"]}}],
    "searches": [{"id": "finished", "search": {"item": "Dreaming Quarterstaff", "rarity": "rare", "filter": ["dps=500:"]}}],
    "materials": [{"name": "Greater Exalted Orb", "count": 40, "for": "steps 2 and 3"},
                  {"name": "Sanguine Iron", "count": 1, "if": "only for a staff with one bad prefix"}],
    "mentions": [], "steps": ["First step.", "Second step."], "notes": ["A warning."],
    "outs": [{"at": 1, "when": "It misses", "do": "List it as it is.", "worth": "5 chaos", "sure": "estimate"},
             {"at": "buy", "when": "Fewer than 10 bases are for sale", "do": "Make as many as there are."},
             {"at": "sell", "when": "It hasn’t sold after 8 hours", "do": "Cut the price by a fifth, once."}],
    "sell": "Compare with {link:finished|finished ones}, then list once.",
    "tables": [], "prices": {"head": ["Result", "List at"], "rows": [["500 or more damage", "1 div"]]}, "stop": "after ten.", "wait_for": "",
}
BASES = trade_link.ROOT / "data" / "item-bases" / "bases.jsonl"
SHADE = {"head": "E8EDF3", "make": "CAECC8", "wait": "F9DCA4"}
WORDS = {"make": "Make now", "wait": "Wait"}
FILTERS = {"ilvl": "item level {}", "es": "{} energy shield", "dps": "{} damage", "pdps": "{} physical damage", "rune_sockets": "{} sockets"}
FLAGS = {"corrupted": "corrupted", "fractured_item": "fractured", "crafted": "crafted", "desecrated": "desecrated", "mirrored": "mirrored"}
TOKEN = re.compile(r"\*\*(.+?)\*\*|`(.+?)`|\{link:([\w-]+)\|([^}]+)\}|\{price:([^}]+)\}")
BLUE = '<w:color w:val="0563C1"/><w:u w:val="single"/>'
LOCKED = "fractured modifiers"
PLACES = {"buy": "While buying", "sell": "While selling"}
MARGIN = 1.15   # the most to pay for a material: this much over what it sold for


class Wrong(Exception):
    pass


# --- links ---

def asked(search: dict, most: str = "") -> argparse.Namespace:
    unknown = set(search) - {"item", "category", "rarity", "mod", "any", "any_min", "not", "filter", "base"}
    if unknown:
        raise Wrong(f"unknown part of a search: {', '.join(sorted(unknown))}")
    return argparse.Namespace(item=search.get("item"), category=search.get("category"), rarity=search.get("rarity"), mod=search.get("mod", []),
                              any=search.get("any", []), any_min=search.get("any_min", 1), no=search.get("not", []), filter=search.get("filter", []),
                              max_price=most, status="securable", base=search.get("base"),
                              league=json.loads((trade_link.DATA / "filters.json").read_text(encoding="utf-8"))["leagues"][0])


def make_link(search: dict, most: str = "") -> str:
    args = asked(search, most)
    if any(f.lower() in ("fractured_item=yes", "fractured_item=true") for f in args.filter):
        raise Wrong('"fractured_item=yes" finds items with any locked line: write the mod as "fractured: <mod>"')
    if any(m.lower().startswith("fractured:") for m in args.mod) and not any(LOCKED in m.lower() for m in args.mod):
        raise Wrong('a search for a fractured mod must say how many locked lines are fine: add the mod "# Fractured Modifiers :: 1:1"')
    try:
        return trade_link.link(trade_link.build(args)[0], args.league)
    except trade_link.NotFound as e:
        raise Wrong(str(e)) from None


def limits(value: str) -> str:
    lo, _, hi = value.partition(":")
    if lo and lo == hi:
        return f"exactly {lo}"
    return f"{lo} to {hi}" if lo and hi else f"up to {hi}" if hi else f"{lo}+"


def describe(search: dict) -> str:
    """What the link filters for, in words, from the same fields the link is made of."""
    def mod(text: str) -> str:
        words, sep, value = text.removeprefix("# ").partition("::")
        words = re.sub(r"^fractured:\s*", "fractured ", words, flags=re.I)
        return f"{words.strip()} ({limits(value.strip())})" if value.strip() else words.strip() + (" (any roll)" if sep else "")
    said = [mod(m) for m in search.get("mod", [])]
    if search.get("any"):
        said.append(f"any {search.get('any_min', 1)} of: " + ", ".join(mod(m) for m in search["any"]))
    said += ["no " + re.sub(r"^[+-]?\d+%? (to )?(increased )?", "", m.partition("::")[0].strip()) for m in search.get("not", [])]
    banned = []
    for item in search.get("filter", []):
        name, _, value = item.partition("=")
        if name in FLAGS and value in ("no", "false"):
            banned.append(FLAGS[name])
        elif name in FILTERS:
            said.append(FILTERS[name].format(limits(value)))
        else:
            said.append(f"{name.replace('_', ' ')}: {value}")
    if banned:
        said.append("not " + (", ".join(banned[:-1]) + " or " if banned[1:] else "") + banned[-1])
    return "; ".join(said)


# --- checks ---

def words(text: str) -> str:
    """Lower case, straight apostrophes and no plural s, so that "Omens of Whittling" is an "Omen of Whittling"."""
    return " " + " ".join(w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[a-z0-9']+", text.lower().replace("’", "'"))) + " "


def named(text: str, items: dict[str, str]) -> set[str]:
    """The exchange items a text names, the longest name first: "Greater Exalted Orb" isn't also an "Exalted Orb"."""
    left, found = words(text), set()
    for key in sorted(items, key=len, reverse=True):
        if key in left:
            found.add(items[key])
            left = left.replace(key, " | ")
    return found


def texts(craft: dict) -> list[str]:
    return [t for t in [craft.get("summary", ""), craft.get("check_first", ""), *craft.get("steps", []), *craft.get("notes", []), craft.get("sell", ""),
                        craft.get("stop", ""), craft.get("wait_for", ""), *(b.get("note", "") for b in craft.get("buy", [])), *(o.get(k, "") for o in craft.get("outs", []) for k in ("when", "do"))] if t]


def at_fault(row: dict, key: str, what: str) -> list[str]:
    try:
        at = datetime.fromisoformat(str(row[key]).replace("Z", "+00:00"))
        if at.tzinfo is None or at > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError
    except (KeyError, ValueError):
        return [f'"{key}" must be {what}, not in the future, like 2026-12-26T18:00Z']
    return []


def check_next(plan: dict) -> list[str]:
    """What to make now: each row names a craft that can be made, how many, and since when it has been asked for."""
    to_make, wrong = {c.get("id") for c in plan["crafts"] if c.get("status") == "make"}, []
    for row in plan.get("next", []):
        faults = at_fault(row, "since", "the UTC time it was put on the list")
        if row.get("id") not in to_make:
            faults.append("no craft to make has this id")
        if type(row.get("count")) is not int or row["count"] < 1:
            faults.append('"count" is a whole number')
        wrong += [f'"next", {row.get("id")}: {f}' for f in faults]
    return wrong


def without_outs(craft: dict) -> list[str]:
    """Where a craft has no way out yet."""
    at = {"a step" if isinstance(o.get("at"), int) else o.get("at") for o in craft.get("outs", [])}
    return [p for p in ("a step", *PLACES) if p not in at]


def check_outs(craft: dict) -> list[str]:
    wrong, last = [], len(craft.get("steps", []))
    for out in craft.get("outs", []):
        at, name = out.get("at"), f'the way out "{out.get("when", "?")}"'
        if not (at in PLACES if isinstance(at, str) else type(at) is int and 1 <= at <= last):
            wrong.append(f'{name}: "at" is a step from 1 to {last}, "buy" or "sell"')
        wrong += [f'{name} has no "{k}"' for k in ("when", "do") if not out.get(k)]
        if out.get("worth") and out.get("sure") not in ("seen", "estimate"):
            wrong.append(f'{name}: a "worth" needs "sure", seen or estimate')
    if without_outs(craft):
        wrong.append(f'no way out for {", ".join(without_outs(craft))}: add rows to "outs"')
    return wrong


def way_out(out: dict) -> str:
    return f"**{out['when'].rstrip('.')}.** {out['do']}" + (f" Worth {out['worth']} ({'seen' if out['sure'] == 'seen' else 'an estimate'})." if out.get("worth") else "")


def check_craft(craft: dict, sold: dict[str, float]) -> list[str]:
    wrong = []
    for key in ("id", "name", "status", "amount", "spend", "list_at", "proof", "summary", "steps", "sell", "stop"):
        if not craft.get(key):
            wrong.append(f'"{key}" is missing')
    if craft.get("status") not in WORDS:
        wrong.append('"status" is make, wait or old')
    if craft.get("status") == "wait" and not craft.get("wait_for"):
        wrong.append('a craft that waits needs "wait_for"')
    if craft.get("status") in WORDS:
        wrong += at_fault(craft, "priced_at", "the UTC time its sale prices were last read or it last sold")
    links = set()
    for row in craft.get("buy", []):
        links.add(row.get("id"))
        wrong += [f'"{row.get("name")}" is bought from a player and has no "{k}"' for k in ("id", "search", "count", "most") if not row.get(k)]
    for row in craft.get("searches", []):
        links.add(row.get("id"))
    listed = {m["name"] for m in craft.get("materials", [])}
    wrong += [f'"{n}" isn\'t sold on the Currency Exchange: put it under "buy" with a search, or check the name' for n in sorted(listed - set(sold))]
    items = {words(n): n for n in sold}
    for text in texts(craft):
        if re.search(r"https?://|www\.", text):
            wrong.append(f'a web address in "{text[:50]}": links are made from a "search"')
        used = {m[3] for m in TOKEN.finditer(text) if m[3]}
        wrong += [f"no search called {n!r} for a link in the text" for n in sorted(used - links)]
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            told = re.search(r"\bbuy\b(?! (these|this|it)\b)", re.sub(r"(don['’]t|do not|never) buy", "", sentence, flags=re.I), re.I)
            if told and "{link:" not in sentence and not named(sentence, items) & listed:
                wrong.append(f'a purchase without a link or a row on the shopping list: "{sentence}"')
    wrong += check_outs(craft)
    if craft_rules.abyss_after_bone(sorted(listed), craft.get("abyss_first", False)):
        wrong.append(craft_rules.ABYSS_AND_BONE)
    for text in craft.get("steps", []) + [o.get("do", "") for o in craft.get("outs", [])]:
        for name in sorted(named(text, items) - listed - set(craft.get("mentions", []))):
            wrong.append(f'a step uses {name}, which is not on the shopping list: "{text[:60]}"')
    return [f"{craft.get('name', craft.get('id', '?'))}: {w}" for w in wrong]


def load(path: Path, sold: dict[str, float]) -> dict:
    plan = json.loads(path.read_text(encoding="utf-8"))
    wrong = [w for c in plan["crafts"] if c.get("status") != "old" for w in check_craft(c, sold)]
    wrong += check_next(plan)
    try:
        bad, unsure = craft_search.mistakes(plan)
    except (OSError, ValueError, KeyError) as e:
        bad, unsure = [], [f"the known mistakes weren't looked for ({type(e).__name__}: {e})"]
    wrong += bad
    for x in unsure:
        print(f"WARNING: {x}", file=sys.stderr)
    wrong += [f"{c.get('name')}: an old craft needs \"why\"" for c in plan["crafts"] if c.get("status") == "old" and not c.get("why")]
    for craft in plan["crafts"]:
        for row in craft.get("buy", []) + craft.get("searches", []):
            if craft.get("status") != "old" and row.get("search"):
                try:
                    row["link"] = make_link(row["search"], row.get("most", ""))
                except Wrong as e:
                    wrong.append(f"{craft['name']}, {row.get('id')}: {e}")
    if wrong:
        raise Wrong("\n".join(wrong))
    return plan


# --- the document (a small .docx writer) ---

def money(div: float) -> str:
    return f"{div:.1f}".removesuffix(".0") if div >= 1 else f"{div:.2g}" if div >= 0.0001 else "0"


def most(div: float) -> str:
    """The highest price for a material, rounded up to two figures."""
    top = div * MARGIN
    step = 10 ** (math.floor(math.log10(top)) - 1)
    return f"{math.ceil(round(top / step, 6)) * step:.4f}".rstrip("0").rstrip(".")


class Docx:
    def __init__(self, sold: dict[str, float]):
        self.sold, self.body, self.rels, self.lists = sold, [], [], 0

    def run(self, text: str, props: str = "") -> str:
        return f'<w:r>{f"<w:rPr>{props}</w:rPr>" if props else ""}<w:t xml:space="preserve">{html.escape(text, quote=False)}</w:t></w:r>'

    def link(self, text: str, url: str) -> str:
        if url not in self.rels:
            self.rels.append(url)
        return f'<w:hyperlink r:id="link{self.rels.index(url)}">{self.run(text, BLUE)}</w:hyperlink>'

    def inline(self, text: str, links: dict[str, str], props: str = "") -> str:
        out, at = [], 0
        for m in TOKEN.finditer(text):
            out.append(self.run(text[at:m.start()], props) if m.start() > at else "")
            at = m.end()
            if m[1]:
                out.append(self.run(m[1], "<w:b/>"))
            elif m[2]:
                out.append(self.run(m[2], '<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New"/>'))
            elif m[3]:
                out.append(self.link(m[4], links[m[3]]))
            else:
                out.append(self.run(money(sum(self.sold[n.strip()] for n in m[5].split(" + "))) + " div", props))
        return "".join(out) + (self.run(text[at:], props) if at < len(text) else "")

    def para(self, text: str, links: dict[str, str] | None = None, style: str = "", number: bool = False) -> None:
        props = f'<w:pStyle w:val="{style}"/>' if style else ""
        if number:
            props += f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{self.lists}"/></w:numPr>'
        self.body.append(f"<w:p>{f'<w:pPr>{props}</w:pPr>' if props else ''}{self.inline(text, links or {})}</w:p>")

    def steps(self, rows: list[str], links: dict[str, str]) -> None:
        self.lists += 1
        for row in rows:
            self.para(row, links, "ListParagraph", True)

    def table(self, head: list[str], rows: list[list[str]], widths: list[int], links: dict[str, str] | None = None, shade: dict[tuple[int, int], str] | None = None) -> None:
        def cell(text: str, width: int, fill: str = "", bold: bool = False) -> str:
            tint = f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else ""
            return (f'<w:tc><w:tcPr><w:tcW w:w="{width * 15}" w:type="dxa"/>{tint}</w:tcPr>'
                    f'<w:p>{self.inline(text, links or {}, "<w:b/>" if bold else "")}</w:p></w:tc>')
        out = ['<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/><w:tblBorders>'
               + "".join(f'<w:{e} w:val="single" w:sz="4" w:space="0" w:color="D5DAE1"/>' for e in ("top", "left", "bottom", "right", "insideH", "insideV"))
               + '</w:tblBorders></w:tblPr><w:tblGrid>' + "".join(f'<w:gridCol w:w="{w * 15}"/>' for w in widths) + "</w:tblGrid>",
               "<w:tr><w:trPr><w:tblHeader/></w:trPr>" + "".join(cell(h, w, SHADE["head"], True) for h, w in zip(head, widths)) + "</w:tr>"]
        for r, row in enumerate(rows):
            out.append("<w:tr>" + "".join(cell(t, w, (shade or {}).get((r, c), "")) for c, (t, w) in enumerate(zip(row, widths))) + "</w:tr>")
        self.body.append("".join(out) + "</w:tbl>")

    def grid(self, head: list[str], rows: list[list[str]]) -> None:
        """A table with a wide first column and equal others."""
        self.table(head, rows, [300, *[372 // max(1, len(head) - 1)] * (len(head) - 1)])

    def save(self, path: Path) -> None:
        ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
        top = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        office = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        styles = "".join(f'<w:style w:type="paragraph" w:styleId="Heading{n}"><w:name w:val="heading {n}"/><w:pPr><w:outlineLvl w:val="{n - 1}"/></w:pPr>'
                         f'<w:rPr><w:b/><w:sz w:val="{40 - 6 * n}"/></w:rPr></w:style>' for n in (1, 2, 3))
        numbers = ('<w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/>'
                   '<w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
                   + "".join(f'<w:num w:numId="{n}"><w:abstractNumId w:val="0"/><w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num>'
                             for n in range(1, self.lists + 1)))
        kinds = "application/vnd.openxmlformats-officedocument.wordprocessingml."
        files = {
            "[Content_Types].xml": f'{top}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                                   + "".join(f'<Override PartName="/word/{n}.xml" ContentType="{kinds}{k}+xml"/>' for n, k in (("document", "document.main"), ("styles", "styles"), ("numbering", "numbering"))) + "</Types>",
            "_rels/.rels": f'{top}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{office}/officeDocument" Target="word/document.xml"/></Relationships>',
            "word/_rels/document.xml.rels": f'{top}<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="{office}/styles" Target="styles.xml"/><Relationship Id="rId2" Type="{office}/numbering" Target="numbering.xml"/>'
                                            + "".join(f'<Relationship Id="link{n}" Type="{office}/hyperlink" Target="{html.escape(u)}" TargetMode="External"/>' for n, u in enumerate(self.rels)) + "</Relationships>",
            "word/styles.xml": f'{top}<w:styles {ns}>{styles}<w:style w:type="paragraph" w:styleId="ListParagraph"><w:name w:val="List Paragraph"/></w:style></w:styles>',
            "word/numbering.xml": f"{top}<w:numbering {ns}>{numbers}</w:numbering>",
            "word/document.xml": f"{top}<w:document {ns}><w:body>{''.join(self.body)}<w:sectPr/></w:body></w:document>",
        }
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for name, text in files.items():
                z.writestr(name, text)


def now_doc(plan: dict, sold: dict[str, float], stamp: str) -> Docx:
    doc = Docx(sold)
    crafts = sorted((c for c in plan["crafts"] if c["status"] in WORDS), key=lambda c: list(WORDS).index(c["status"]))
    doc.para("Crafts to make now", style="Heading1")
    doc.para(f"Updated {stamp}. Work down the table. Each craft has its own section below, with the same number.")
    for line in plan.get("top", []):
        doc.para(line)
    doc.table(["Craft", "Now", "How many", "Spend", "List at", "Why trust it"],
              [[f"**{n}. {c['name']}**", WORDS[c["status"]], c["amount"], c["spend"], c["list_at"], c["proof"]] for n, c in enumerate(crafts, 1)],
              [150, 80, 84, 104, 110, 144], shade={(n, 1): SHADE[c["status"]] for n, c in enumerate(crafts)})
    for n, c in enumerate(crafts, 1):
        links = {r["id"]: r["link"] for r in c.get("buy", []) + c.get("searches", [])}
        doc.para(f"{n}. {c['name']}", style="Heading2")
        if c["status"] == "wait":
            doc.para(f"**Wait:** {c['wait_for']}", links)
        doc.para(c["summary"], links)
        if c.get("check_first"):
            doc.para(f"**Check first.** {c['check_first']}", links)
        if c.get("buy"):
            doc.para("Buy on the trade site", style="Heading3")
            doc.table(["Click to open the search", "How many", "Pay at most", "What the link asks for"],
                      [[f"{{link:{r['id']}|{r['name']}}}", str(r["count"]), r["most"], describe(r["search"])] for r in c["buy"]], [200, 76, 86, 310], links)
            for r in c["buy"]:
                if r.get("note"):
                    doc.para(r["note"], links)
        if c.get("materials"):
            doc.para("Buy at the Currency Exchange", style="Heading3")
            rows = [[m["name"], f"{m['count']}, {m['if']}" if m.get("if") else str(m["count"]), f"{most(sold[m['name']])} div", m.get("for", "")] for m in c["materials"]]
            doc.table(["Name to type", "How many", "Pay at most, each", "Used in"], rows, [210, 200, 126, 136])
            total = sum(m["count"] * sold[m["name"]] for m in c["materials"] if not m.get("if"))
            doc.para(f"Together about {money(total)} div at today's prices" + (", not counting the “only” rows." if any(m.get("if") for m in c["materials"]) else ".") + (f" Gold: {c['gold']}." if c.get("gold") else ""))
        for out in (o for o in c.get("outs", []) if o["at"] == "buy"):
            doc.para(way_out(out), links)
        doc.para("Make it", style="Heading3")
        doc.steps(c["steps"], links)
        at_steps = sorted((o for o in c.get("outs", []) if o["at"] not in PLACES), key=lambda o: o["at"])
        if at_steps:
            doc.para("If it goes differently", style="Heading3")
        for out in at_steps:
            doc.para(f"Step {out['at']}: {way_out(out)}", links)
        for note in c.get("notes", []):
            doc.para(note, links)
        for extra in c.get("tables", []):
            doc.para(extra["title"], style="Heading3")
            doc.grid(extra["head"], extra["rows"])
        doc.para("Sell it", style="Heading3")
        doc.para(c["sell"], links)
        if c.get("prices"):
            doc.grid(c["prices"]["head"], c["prices"]["rows"])
        for out in (o for o in c.get("outs", []) if o["at"] == "sell"):
            doc.para(way_out(out), links)
        doc.para(f"**Stop** {c['stop']}", links)
    doc.para("How sure these numbers are", style="Heading2")
    for line in plan.get("sure", []):
        doc.para(line)
    doc.para(f"Material prices are what they really sold for on the Currency Exchange in the hours before {stamp}. The most to pay is 15% above that.")
    return doc


def old_doc(plan: dict, sold: dict[str, float], stamp: str) -> Docx:
    doc = Docx(sold)
    doc.para("Old crafts", style="Heading1")
    doc.para("Don’t make these from here. Each line says why it stopped and what would bring it back.")
    doc.table(["Craft", "Why not now", "What would bring it back"], [[f"**{c['name']}**", c["why"], c.get("back", "")] for c in plan["crafts"] if c["status"] == "old"], [190, 270, 212])
    return doc


# --- the planner page ---

def same(value: object) -> str:
    """A row's search as the page's JSON.stringify writes it, so the page knows whether a link still fits the row."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def page_data(plan: dict, sold: dict[str, float], end: int) -> dict:
    """What the page can't work out itself. It reads the crafts from the list, so nothing of a craft's text is copied here."""
    bases = db.rows(BASES)
    kinds = {b["name"]: b["class_name"] for b in bases} | {b["item_class"].lower(): b["class_name"] for b in bases}
    crafts = [c for c in plan["crafts"] if c["status"] in WORDS]
    links = {f"{c['id']}/{r['id']}": {"for": same([r["search"], r.get("most", "")]), "url": r["link"], "asks": describe(r["search"])}
             for c in crafts for r in c.get("buy", []) + c.get("searches", [])}
    used = {m["name"] for c in crafts for m in c.get("materials", [])} | ({"Chaos Orb", "Exalted Orb"} & set(sold))  # the two for prices in divines
    used |= {n.strip() for c in crafts for t in texts(c) for m in TOKEN.finditer(t) if m[5] for n in m[5].split(" + ")}
    found = {}
    for c in crafts:
        search = next((r["search"] for r in c.get("buy", []) + c.get("searches", [])), {})
        found[c["id"]] = kinds.get(search.get("item") or search.get("category")) or str(search.get("category") or "other").capitalize()
    return {"sold_at": datetime.fromtimestamp(end, timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "sold": {n: float(f"{sold[n]:.6g}") for n in sorted(used)},
            "margin": MARGIN, "old_hours": prices.OLD.total_seconds() / 3600, "stale_hours": prices.STALE.total_seconds() / 3600, "kinds": found, "links": links}


# --- commands ---

def all_links(plan: dict) -> list[tuple[str, str, str, str]]:
    return [(c["name"], r.get("name", r["id"]), describe(r["search"]), r["link"]) for c in plan["crafts"] if c["status"] != "old" for r in c.get("buy", []) + c.get("searches", [])]


def links_in(path: Path) -> set[str]:
    if path.suffix == ".docx":
        with zipfile.ZipFile(path) as z:
            text = "\n".join(z.read(n).decode("utf-8") for n in z.namelist() if n.endswith((".rels", "document.xml")))
    else:
        text = path.read_text(encoding="utf-8")
    return {html.unescape(u) for u in re.findall(re.escape(trade_link.SITE) + r"[^\s\"'<>)\\]+", text)}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("do", choices=["build", "links", "check", "template"])
    p.add_argument("copy", nargs="?", help="check: the saved copy of the document")
    p.add_argument("--file", help="the list of crafts (default: crafting/steps.json in the private folder)")
    p.add_argument("--out", help="build: the folder to write to")
    a = p.parse_args()
    if a.do == "template":
        print(json.dumps(TEMPLATE, indent=1, ensure_ascii=False))
        return 0
    if (a.do == "build" and not a.out) or (a.do == "check" and not a.copy):
        p.error("build needs --out <folder>, check needs a file")
    end, items = exchange_feed.recent(6, prices.LEAGUE)
    sold = {n: price for n, (price, _, _) in items.items()}
    try:
        plan = load(Path(a.file) if a.file else paths.private("crafting", "steps.json"), sold)
    except Wrong as e:
        print(f"NO DOCUMENT:\n{e}", file=sys.stderr)
        return 1
    if a.do == "links":
        for craft, name, asks, link in all_links(plan):
            print(f"{craft} > {name}: {asks}\n  {link}")
        return 0
    if a.do == "check":
        want, have = {r[3]: f"{r[0]} > {r[1]}" for r in all_links(plan)}, links_in(Path(a.copy))
        for link in sorted(set(want) - have):
            print(f"MISSING: {want[link]}")
        for link in sorted(have - set(want)):
            print(f"NOT FROM THE LIST: {link[:200]}")
        print(f"{len(set(want) & have)} of {len(want)} links are in the copy, {len(have - set(want))} others")
        return 0 if set(want) == have else 1
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%d %B, %H:%M UTC", time.gmtime(end)).lstrip("0")
    now_doc(plan, sold, stamp).save(out / "craft-now.docx")
    old_doc(plan, sold, stamp).save(out / "old-crafts.docx")
    (out / "page.json").write_text(json.dumps(page_data(plan, sold, end), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if not a.file:
        import craft_sim  # reads the game tables, which the rest of this tool doesn't need
        try:
            print(f"{len(craft_sim.recipes())} crafts follow the usual weapon recipe and have a walkthrough on the page; any other needs one by hand (projects/craft-planner/README.md)")
        except (Exception, SystemExit) as why:  # noqa: BLE001 the document is done: say what the page misses, and go on
            print(f"WARNING: no walkthroughs made: {why}")
    print(f"wrote {out / 'page.json'}, {out / 'craft-now.docx'} ({len(all_links(plan))} trade links) and {out / 'old-crafts.docx'}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
