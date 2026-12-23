"""Capture a dated poe.ninja PoE2 economy snapshot (every price category).

Usage: python tools/prices_capture.py [--league "Conquerors of Wraeclast"] [--date YYYY-MM-DD] [--suffix b]

Writes research/raw/<date><suffix>_poeninja-economy.jsonl (use --suffix for a
second capture on the same day, so the first stays immutable; a copy that
keeps no prices in Git writes to its private folder instead): a `_meta` line, then one
line per priced entry. Exchange categories (currency, omens, runes, gems...)
come from /poe2/api/economy/exchange/current/overview; item categories
(uniques, precursor tablets) from /poe2/api/economy/stash/current/item/overview.
All values are in Divine Orbs (poe.ninja's primary currency for PoE2).
poe.ninja's economy API is reachable from the container (the builds API is
not: Cloudflare 403). Calls are spaced 1.5 s apart.

Build the dataset afterwards with python tools/prices_build.py <jsonl>.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paths  # noqa: E402
import prices  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://poe.ninja/poe2/api/economy"
# poe.ninja page slug -> API type (read from the site's own requests, 2026-12-21)
EXCHANGE = {
    "currency": "Currency", "fragments": "Fragments", "abyssal-bones": "Abyss",
    "uncut-gems": "UncutGems", "lineage-support-gems": "LineageSupportGems",
    "essences": "Essences", "soul-cores": "SoulCores", "idols": "Idols",
    "runes": "Runes", "omens": "Ritual", "expedition": "Expedition",
    "liquid-emotions": "Delirium", "breach-catalyst": "Breach",
    "verisium": "Verisium", "forgemarks-and-bloodmarks": "Forgemarks",
}
STASH = {
    "unique-weapons": "UniqueWeapons", "unique-armours": "UniqueArmours",
    "unique-accessories": "UniqueAccessories", "unique-flasks": "UniqueFlasks",
    "unique-charms": "UniqueCharms", "unique-jewels": "UniqueJewels",
    "unique-relics": "UniqueSanctumRelics", "unique-tablets": "UniqueTablets",
    "precursor-tablets": "PrecursorTablets",
}


def get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "poe2-intelligence-toolkit/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def mods(lst) -> list[str]:
    return [m.get("text", "") for m in (lst or [])]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--league", default=prices.LEAGUE)
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--suffix", default="", help="second capture on one day, e.g. b")
    a = ap.parse_args()
    lg = urllib.parse.quote_plus(a.league)
    # Captures are kept beside the prices built from them: in research/raw when those are in Git, else in the private folder.
    folder = ROOT / "research" / "raw" if paths.prices().is_relative_to(ROOT / "data") else paths.private("prices", "captures")
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / f"{a.date}{a.suffix}_poeninja-economy.jsonl"
    if out.exists():
        raise SystemExit(f"{out} exists; raw is immutable, pass --suffix")
    lines = []
    rates = {}
    for slug, t in EXCHANGE.items():
        j = get(f"{BASE}/exchange/current/overview?league={lg}&type={t}")
        rates[t] = j.get("core", {}).get("rates")
        names = {i["id"]: i for i in j.get("items", [])}
        for ln in j.get("lines", []):
            it = names.get(ln["id"], {})
            lines.append({
                "kind": "exchange", "page": slug, "type": t, "name": it.get("name", ln["id"]),
                "category": it.get("category"), "divine": ln.get("primaryValue"),
                "volume_divine": ln.get("volumePrimaryValue"),
                "change_7d_pct": (ln.get("sparkline") or {}).get("totalChange"),
            })
        time.sleep(1.5)
    for slug, t in STASH.items():
        j = get(f"{BASE}/stash/current/item/overview?league={lg}&type={t}")
        rates[t] = j.get("core", {}).get("rates")
        for ln in j.get("lines", []):
            lines.append({
                "kind": "item", "page": slug, "type": t, "name": ln.get("name"),
                "base": ln.get("baseType"), "category": ln.get("category"),
                "level": ln.get("levelRequired"), "divine": ln.get("primaryValue"),
                "listings": ln.get("listingCount"), "corrupted": bool(ln.get("corrupted")),
                "variant": ln.get("variant"),
                "change_7d_pct": (ln.get("sparkLine") or {}).get("totalChange"),
                "implicits": mods(ln.get("implicitModifiers")),
                "explicits": mods(ln.get("explicitModifiers")),
            })
        time.sleep(1.5)
    meta = {"kind": "_meta", "league": a.league,
            "retrieved": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "unit": "divine", "rates_per_divine": rates, "rows": len(lines)}
    with out.open("w", encoding="utf-8") as f:
        f.write(json.dumps(meta, ensure_ascii=False) + "\n")
        for ln in lines:
            f.write(json.dumps(ln, ensure_ascii=False) + "\n")
    print(f"wrote {out} ({len(lines)} rows)")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
