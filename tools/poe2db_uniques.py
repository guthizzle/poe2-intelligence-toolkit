#!/usr/bin/env python3
"""Capture every PoE2 unique item from poe2db.tw as a raw snapshot.

Usage:
  python tools/poe2db_uniques.py [--date YYYY-MM-DD] [--refetch]

Fetches https://poe2db.tw/us/Unique_item, every unique page it links, the
1.0.0 patch-notes page (for uniques named there but not yet listed), and
writes research/raw/<date>_poe2db-uniques.jsonl: one JSON object per unique,
as poe2db shows it. HTML is cached in vendor/poe2db/<date>/ (git-ignored),
so a re-run only re-parses unless --refetch is given.

Needs network access to poe2db.tw. Stdlib only.
"""
from __future__ import annotations

import concurrent.futures as cf
import datetime as dt
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import html_tree as H  # noqa: E402
import metrics  # noqa: E402
import pob_sync  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://poe2db.tw/us/"
UA = "Mozilla/5.0 (poe2-intelligence-toolkit research tool)"
NOTES_PAGE = "Version_1.0.0"
NOTE_RE = re.compile(r"^(?:\(NEW\)\s*)?(New|Reworked|Rebalanced) Unique item:\s*(.+?)\.?\s*(?:\(previously (.+?)\))?\.?$", re.I)
SKIP_PAIRS = {"The Market", "Icon"}


def slug(href: str) -> str:
    return urllib.parse.unquote(href.split("#")[0].rsplit("/", 1)[-1])


def name_to_slug(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_\-]", "", name.replace(" ", "_"))


def slug_candidates(name: str) -> list[str]:
    """poe2db page names are not always the item name with underscores
    (e.g. 'Blue Tongue' is 'Bluetongue'). Try a few spellings."""
    base = name_to_slug(name)
    out = [base, base.replace("_", ""), base.replace("-", "_"), base.replace("-", ""),
           base[:1] + base[1:].replace("_", "").lower(), base + "_Unique"]
    words = name.split()
    if len(words) > 1:
        out.append(name_to_slug(words[0] + "".join(w.lower() for w in words[1:])))
    return list(dict.fromkeys(out))


def norm(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower())


def pob_names() -> list[str]:
    """Unique names in the pinned PoB data, if fetched, so that 0.5 uniques
    missing from poe2db's list still get their page read."""
    folder = pob_sync.folder() / "src" / "Data" / "Uniques"
    names = []
    for f in sorted(folder.glob("*.lua")):
        names += [b.split("\n", 1)[0].strip() for b in re.findall(r"\[\[\n(.*?)\]\]", f.read_text(encoding="utf-8"), re.S)]
    return names


class Fetcher:
    def __init__(self, cache: Path, refetch: bool):
        self.cache, self.refetch = cache, refetch
        cache.mkdir(parents=True, exist_ok=True)

    def get(self, page: str) -> str | None:
        path = self.cache / (re.sub(r"[^A-Za-z0-9_\-.]", "_", page) + ".html")
        if path.exists() and not self.refetch:
            return path.read_text(encoding="utf-8")
        url = BASE + urllib.parse.quote(page)
        for attempt in range(3):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=60) as r:
                    text = r.read().decode("utf-8")
                path.write_text(text, encoding="utf-8")
                time.sleep(0.2)
                return text
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
                metrics.retry(f"poe2db answered {e.code}")
                time.sleep(2 * (attempt + 1))
            except Exception as e:
                metrics.retry(f"poe2db: {type(e).__name__}")
                time.sleep(2 * (attempt + 1))
        print(f"  failed: {url}", file=sys.stderr)
        return None


def lines_of(n: H.Node) -> list[str]:
    return [l for l in n.text(lines=True).split("\n") if l]


def keywords(n: H.Node) -> list[str]:
    return sorted({k.text() for k in n.find_all(lambda x: "KeywordPopups" in x.cls)} - {""})


def parse_list(text: str) -> tuple[list[dict], dict[str, list[list[str]]]]:
    """Unique_item page -> (entries, cultivated mods by slug)."""
    root = H.parse(text)
    entries, cultivated = [], {}
    for card in root.find_all(lambda n: "card" in n.cls):
        h = next((e for e in card.elements() if e.tag == "h5"), None)
        if h is None:
            continue
        section = re.sub(r"\s*/\s*\d+\s*$", "", h.text())
        for col in card.find_all(lambda n: "col" in n.cls):
            a = col.find(lambda n: n.tag == "a" and "UniqueItem" in n.cls and n.find(lambda m: "uniqueName" in m.cls) is not None) \
                or col.find(lambda n: n.tag == "a" and "UniqueItem" in n.cls)
            if a is None:
                continue
            s = slug(a.attrs.get("href", ""))
            if section.startswith("Cultivated"):
                for m in col.find_all(lambda n: "mutatedMods" in n.cls):
                    cultivated.setdefault(s, []).append(lines_of(m))
                continue
            entries.append({"slug": s, "list_section": section})
    return entries, cultivated


def parse_item(text: str) -> dict:
    root = H.parse(text)
    o: dict = {}
    pop = root.find(lambda n: "newItemPopup" in n.cls)
    if pop is not None:
        o["popup_kind"] = next((c for c in pop.cls if c.endswith("Popup") and c != "newItemPopup"), "")
        names = [x.text() for x in pop.find_all(lambda n: "itemName" in n.cls)]
        o["name"] = names[0] if names else ""
        o["base_type"] = names[1] if len(names) > 1 else ""
        o["properties"], o["requirements"] = [], ""
        o["implicit"], o["explicit"], o["other_lines"] = [], [], []
        o["corrupted"] = False
        stats = pop.find(lambda n: "Stats" in n.cls)
        for e in (stats.elements() if stats else []):
            c = e.cls
            if "separator" in c:
                continue
            line = {"text": e.text(), "keywords": keywords(e)}
            if "property" in c:
                o["properties"].append(e.text())
            elif "requirements" in c:
                o["requirements"] = re.sub(r"^Requires:\s*", "", e.text())
            elif "implicitMod" in c:
                o["implicit"].append(line)
            elif "explicitMod" in c:
                o["explicit"].append(line)
            elif "corrupted" in c:
                o["corrupted"] = True
            elif e.text():
                o["other_lines"].append({"class": " ".join(sorted(c)), **line})
        fl = pop.find(lambda n: "FlavourText" in n.cls)
        o["flavour"] = fl.text(lines=True) if fl else ""
    o["versions"] = []
    o["datamined_mods"] = []
    for card in root.find_all(lambda n: "card" in n.cls):
        h = next((e for e in card.elements() if e.tag == "h5"), None)
        if h is None:
            continue
        title = h.text()
        if title.startswith("Version history"):
            for tr in card.find_all(lambda n: n.tag == "tr"):
                tds = [x for x in tr.elements() if x.tag == "td"]
                if len(tds) == 2:
                    o["versions"].append({"version": tds[0].text(), "notes": lines_of(tds[1])})
            continue
        rows = {}
        for tr in card.find_all(lambda n: n.tag == "tr"):
            th = next((x for x in tr.elements() if x.tag == "th"), None)
            td = next((x for x in tr.elements() if x.tag == "td"), None)
            if th is not None and td is not None:
                rows[th.text()] = td
        if "Family" in rows and "Unique" in rows.get("GenerationType", H.Node("x", {})).text():
            o["datamined_mods"].append({
                "text": title,
                "family": rows["Family"].text(),
                "tags": [b.text() for b in rows["Craft Tags"].find_all(lambda n: "badge" in n.cls)] if "Craft Tags" in rows else [],
            })
    o["info"] = {}
    for nv in root.find_all(lambda n: "name-value" in n.cls):
        k = nv.find(lambda n: "name" in n.cls)
        v = nv.find(lambda n: "value" in n.cls)
        if k is not None and v is not None and k.text() not in SKIP_PAIRS:
            o["info"].setdefault(k.text(), []).append(v.text(lines=True))
    return o


def parse_notes(text: str) -> list[dict]:
    """Unique-item lines from the 1.0.0 notes page, with the lines under each."""
    lines = lines_of(H.parse(text).find(lambda n: n.tag == "body") or H.parse(text))
    out: list[dict] = []
    cur = None
    for line in lines:
        m = NOTE_RE.match(line)
        if m:
            cur = {"kind": m.group(1).lower(), "name": m.group(2).strip(), "previously": m.group(3) or "",
                   "late_addition": line.startswith("(NEW)"), "lines": []}
            out.append(cur)
        elif cur is not None and len(cur["lines"]) < 12 and not line.endswith(":") and len(line) < 400 \
                and not re.match(r"^(Unique Items|Skill Gems|Passive|Ascendancy|Items|Endgame|Bug Fixes)\b", line):
            cur["lines"].append(line)
        else:
            cur = None
    return out


def main() -> int:
    args = sys.argv[1:]
    date = args[args.index("--date") + 1] if "--date" in args else dt.date.today().isoformat()
    fetch = Fetcher(ROOT / "vendor" / "poe2db" / date, "--refetch" in args)

    listing = fetch.get("Unique_item")
    if listing is None:
        sys.exit("could not fetch the unique list")
    entries, cultivated = parse_list(listing)
    notes_html = fetch.get(NOTES_PAGE)
    notes = parse_notes(notes_html) if notes_html else []
    known = {e["slug"] for e in entries}
    known_names = {norm(e["slug"]) for e in entries}
    renamed = [m.group(1).strip() for n in notes for l in n["lines"]
               for m in [re.search(r"renamed to (?:the )?([A-Z][^.,;]+?)(?:[.,;]| and |$)", l)] if m]
    extra = [n["name"] for n in notes] + renamed + pob_names()
    for name in extra:
        if norm(name) in known_names or norm(re.sub(r"^The ", "", name)) in known_names:
            continue
        n = {"name": name}
        found = ""
        for cand in slug_candidates(n["name"]):
            text = fetch.get(cand)
            if text and 'UniquePopup' in text:
                rec = parse_item(text)
                if norm(rec.get("name", "")) == norm(n["name"]):
                    found = cand
                    break
        entries.append({"slug": found or name_to_slug(n["name"]), "list_section": "", "wanted_name": name})
        known.add(found or name_to_slug(n["name"]))
        known_names.add(norm(n["name"]))
    print(f"{len(entries)} uniques to read ({sum(1 for e in entries if not e['list_section'])} not on the list page)")

    def one(e: dict) -> dict:
        text = fetch.get(e["slug"])
        rec = {"slug": e["slug"], "url": BASE + e["slug"], "list_section": e["list_section"]}
        if e.get("wanted_name"):
            rec["wanted_name"] = e["wanted_name"]
        if text is None:
            return rec | {"missing_page": True}
        if text and 'UniquePopup' in text and e.get("wanted_name") and norm(parse_item(text).get("name", "")) != norm(e["wanted_name"]):
            return rec | {"missing_page": True, "note": "page name does not match"}
        rec |= parse_item(text)
        if rec.get("popup_kind") != "UniquePopup":
            return {"slug": e["slug"], "url": rec["url"], "list_section": e["list_section"],
                    "wanted_name": e.get("wanted_name", ""), "missing_page": True, "note": f"page is a {rec.get('popup_kind') or 'non-item'} page, not the unique"}
        if e["slug"] in cultivated:
            rec["cultivated_mods"] = cultivated[e["slug"]]
        return rec

    with cf.ThreadPoolExecutor(4) as pool:
        recs = list(pool.map(one, entries))

    out = ROOT / "research" / "raw" / f"{date}_poe2db-uniques.jsonl"
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"_meta": {"source": BASE + "Unique_item", "notes_page": BASE + NOTES_PAGE,
                                      "retrieved": date, "uniques": len(recs), "patch_note_entries": notes}},
                           ensure_ascii=False) + "\n")
        for r in sorted(recs, key=lambda r: r.get("name") or r["slug"]):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {out.relative_to(ROOT)} ({len(recs)} uniques, {len(notes)} patch-note entries)")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
