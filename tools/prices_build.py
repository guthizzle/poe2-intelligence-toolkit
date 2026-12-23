"""Build data/prices/<date>/ from a poe.ninja economy capture.

Usage: python tools/prices_build.py research/raw/<date>_poeninja-economy.jsonl [--raw-id R-NNNN]

Writes INDEX.md (rates, most valuable things, category list), one page per
poe.ninja category (sorted by value) and prices.tsv (every row, for grep).
If that day already has a snapshot, writes data/prices/<date>T<HHMM>/ instead.
Prices go to the private data folder when this copy doesn't keep them in Git (tools/paths.py).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402

TITLES = {
    "currency": "Currency", "fragments": "Fragments and keys", "abyssal-bones": "Abyssal bones",
    "uncut-gems": "Uncut gems", "lineage-support-gems": "Lineage support gems",
    "essences": "Essences", "soul-cores": "Soul cores and theses", "idols": "Idols",
    "runes": "Runes", "omens": "Omens", "expedition": "Expedition (artifacts, logbooks)",
    "liquid-emotions": "Liquid emotions (Delirium)", "breach-catalyst": "Breach catalysts",
    "verisium": "Verisium", "forgemarks-and-bloodmarks": "Forgemarks and bloodmarks",
    "unique-weapons": "Unique weapons", "unique-armours": "Unique armours",
    "unique-accessories": "Unique accessories", "unique-flasks": "Unique flasks",
    "unique-charms": "Unique charms", "unique-jewels": "Unique jewels",
    "unique-relics": "Unique relics", "unique-tablets": "Unique tablets",
    "precursor-tablets": "Precursor tablets",
}


def fmt(v) -> str:
    if v is None:
        return "-"
    v = float(v)
    if v >= 100:
        return f"{v:,.0f}"
    if v >= 1:
        return f"{v:.2f}".rstrip("0").rstrip(".")
    if v >= 0.01:
        return f"{v:.3f}".rstrip("0").rstrip(".")
    return f"{v:.5f}".rstrip("0").rstrip(".")


def pct(v) -> str:
    return "-" if v is None else f"{v:+.0f}%"


def cell(s) -> str:
    return str(s or "").replace("|", "/").replace("\n", " ")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--raw-id", default="own capture", help="the raw entry it came from, when captures are kept in research/raw")
    a = ap.parse_args()
    src = Path(a.src)
    rows = [json.loads(x) for x in src.read_text(encoding="utf-8").splitlines() if x.strip()]
    meta, rows = rows[0], rows[1:]
    date = meta["retrieved"][:10]
    ex = meta["rates_per_divine"]["Currency"]["exalted"]
    ch = meta["rates_per_divine"]["Currency"]["chaos"]
    out = paths.prices() / date
    if (out / "prices.tsv").exists() and f"captured {meta['retrieved']})" not in (out / "INDEX.md").read_text(encoding="utf-8"):
        # A second capture that day gets its own folder: a snapshot is never overwritten.
        date = f"{date}T{meta['retrieved'][11:16].replace(':', '')}"
        out = paths.prices() / date
    out.mkdir(parents=True, exist_ok=True)
    pages: dict[str, list[dict]] = {}
    for r in rows:
        pages.setdefault(r["page"], []).append(r)

    with (out / "prices.tsv").open("w", encoding="utf-8") as f:
        f.write("page\tname\tbase\tvariant\tcorrupted\tdivine\tlistings\tvolume_divine\tchange_7d_pct\n")
        for r in rows:
            f.write("\t".join(cell(x) for x in [
                r["page"], r["name"], r.get("base"), r.get("variant"),
                "1" if r.get("corrupted") else "", r.get("divine"), r.get("listings"),
                r.get("volume_divine"), r.get("change_7d_pct")]) + "\n")

    src_note = (f"Source: {a.raw_id} (poe.ninja economy, {meta['league']}, captured {meta['retrieved']}). "
                f"Values in Divine Orbs; 1 divine = {ex:g} exalted = {ch:g} chaos at capture.")
    for page, lst in pages.items():
        lst.sort(key=lambda r: -(r.get("divine") or 0))
        title = TITLES.get(page, page)
        item = lst[0]["kind"] == "item"
        lines = ["---", f"id: D-prices/{date}/{page}", f"title: {title} prices {date}",
                 f"summary: poe.ninja prices of {len(lst)} {title.lower()} on {date}, most valuable first.",
                 "game_version: 1.0.0c", f"snapshot: {date}", "---", "",
                 f"# {title}, {date}", "", src_note, ""]
        if item:
            lines.append("Listings = items poe.ninja saw listed (supply). A unique can appear more than once (corrupted, base variant). Roll ranges: `grep -A3 '\"name\": \"<Name>\"' " + src.as_posix() + "`.")
            lines += ["", "| Name | Base | Divine | Exalted | Listings | 7 days | Corrupted |", "|---|---|---|---|---|---|---|"]
            for r in lst:
                lines.append(f"| {cell(r['name'])} | {cell(r.get('base'))}{' (' + cell(r['variant']) + ')' if r.get('variant') else ''} | {fmt(r.get('divine'))} | {fmt((r.get('divine') or 0) * ex)} | {r.get('listings') or '-'} | {pct(r.get('change_7d_pct'))} | {'yes' if r.get('corrupted') else ''} |")
        else:
            lines.append("Volume = divine-equivalent traded through the currency exchange in poe.ninja's window (demand and liquidity).")
            lines += ["", "| Name | Group | Divine | Exalted | Volume (div) | 7 days |", "|---|---|---|---|---|---|"]
            for r in lst:
                lines.append(f"| {cell(r['name'])} | {cell(r.get('category'))} | {fmt(r.get('divine'))} | {fmt((r.get('divine') or 0) * ex)} | {fmt(r.get('volume_divine'))} | {pct(r.get('change_7d_pct'))} |")
        (out / f"{page}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    top = sorted(rows, key=lambda r: -(r.get("divine") or 0))
    top_items = [r for r in top if r["kind"] == "item"][:25]
    top_ex = [r for r in top if r["kind"] == "exchange"][:25]
    liquid = sorted([r for r in rows if r["kind"] == "exchange"], key=lambda r: -(r.get("volume_divine") or 0))[:20]
    idx = ["---", f"id: D-prices/{date}", f"title: poe.ninja price snapshot {date}",
           f"summary: Every poe.ninja PoE2 price category on {date}: currency, gems, runes, omens, uniques...",
           "game_version: 1.0.0c", f"snapshot: {date}", "---", "",
           f"# Price snapshot {date} ({meta['league']})", "", src_note,
           "Prices move daily: say the snapshot date whenever you quote one. Why things cost what they do: `research/curated/items/item-value.md`.", "",
           "| Category | File | Rows | Most valuable |", "|---|---|---|---|"]
    for page in pages:
        lst = pages[page]
        idx.append(f"| {TITLES.get(page, page)} | [{page}.md]({page}.md) | {len(lst)} | {cell(lst[0]['name'])} {fmt(lst[0].get('divine'))} div |")
    idx += ["", "All rows in one file for grep: [prices.tsv](prices.tsv) (`grep -i '<name>' prices.tsv`).", "",
            "## Most valuable uniques and tablets", "", "| Name | Base | Divine | Listings |", "|---|---|---|---|"]
    idx += [f"| {cell(r['name'])} | {cell(r.get('base'))} | {fmt(r['divine'])} | {r.get('listings')} |" for r in top_items]
    idx += ["", "## Most valuable exchange items", "", "| Name | Category | Divine | Volume (div) |", "|---|---|---|---|"]
    idx += [f"| {cell(r['name'])} | {TITLES.get(r['page'], r['page'])} | {fmt(r['divine'])} | {fmt(r.get('volume_divine'))} |" for r in top_ex]
    idx += ["", "## Most traded exchange items (volume)", "", "| Name | Category | Divine | Volume (div) |", "|---|---|---|---|"]
    idx += [f"| {cell(r['name'])} | {TITLES.get(r['page'], r['page'])} | {fmt(r['divine'])} | {fmt(r.get('volume_divine'))} |" for r in liquid]
    (out / "INDEX.md").write_text("\n".join(idx) + "\n", encoding="utf-8")
    print(f"wrote {out} ({len(rows)} rows, {len(pages)} pages)")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
