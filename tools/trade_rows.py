"""Turns trade site replies into the rows `python tools/listings.py add` saves. Seller names are dropped here, first thing."""
from __future__ import annotations

import re

MOD_KINDS = [("fractured", "F:"), ("explicit", ""), ("desecrated", "D:"), ("crafted", "C:"), ("implicit", "I:"),
             ("enchant", "E:"), ("rune", "R:")]
ITEM = ("base", "ilvl", "stats", "mods")


def plain(text: str) -> str:
    text = re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", text)
    return re.sub(r"\s+", " ", re.sub(r"\s*\n\s*", " / ", text)).strip()


def without_seller(reply: dict) -> dict:
    """What is worth keeping of one listing: the item, its price and when it was put up."""
    listing = reply["listing"]
    price = listing.get("price")
    return {"id": reply["id"], "item": reply["item"], "listing": {"indexed": listing["indexed"],
            "price": {"amount": price["amount"], "currency": price["currency"]} if price else None}}


def from_page(kept: dict, base: str) -> dict:
    """A listing read off the trade page. A magic item's name hides its base, so that comes from the search. The page shows
    a weapon's damage and speed but no damage per second."""
    item = kept["item"]
    if base and base in item["baseType"]:
        item["baseType"] = base
    shown = item.get("shown") or {}
    speed = re.search(r"[\d.]+$", shown.get("aps") or "")
    for name, field in (("pdps", "pdamage"), ("edps", "edamage")) if speed else ():
        hits = re.findall(r"(\d+)-(\d+)", (shown.get(field) or "").replace(",", ""))
        if hits:
            item.setdefault("extended", {})[name] = float(speed[0]) * sum(int(a) + int(b) for a, b in hits) / 2
    return kept


def sales(reply: dict) -> dict:
    """The owner's own sales with only the time, the item and the price, so nothing about a buyer is ever saved."""
    return {"result": [{"time": x["time"], "item_id": x["item_id"], "item": x["item"],
                        "price": {k: x["price"][k] for k in ("amount", "currency")}} for x in reply["result"]]}


def tier(item: dict, kind: str, i: int, mod) -> str:
    """Tiers such as P1 or S2, from the mod itself or from the item's "extended" part. Blank when the site gives none."""
    x = item.get("extended") or {}
    if isinstance(mod, dict) and isinstance(mod.get("mods"), list):
        parts = mod["mods"]
    else:
        hashes = (x.get("hashes") or {}).get(kind) or []
        known = (x.get("mods") or {}).get(kind) or []
        numbers = hashes[i][1] if i < len(hashes) and len(hashes[i]) > 1 else []
        parts = [known[n] for n in numbers or [] if n < len(known)]
    found = [mod.get("tier") if isinstance(mod, dict) else None, *((p or {}).get("tier") for p in parts)]
    found = list(dict.fromkeys(str(t) for t in found if t))
    return f" {{{'+'.join(found)}}}" if found else ""


def row(kept: dict) -> dict:
    item, listing = kept["item"], kept["listing"]
    x = item.get("extended") or {}
    stats = [f"{k}={int(x[k] + 0.5)}" for k in ("es", "ev", "ar", "pdps", "edps") if x.get(k)]
    if item.get("sockets"):
        stats.append(f"sockets={len(item['sockets'])}")
    quality = next((p for p in item.get("properties") or [] if plain(p.get("name") or "") == "Quality"), None)
    if quality:
        stats.append("quality=" + str(int(re.search(r"\d+", quality["values"][0][0])[0])))
    stats.append(f"corrupted={1 if item.get('corrupted') else 0}")
    if item.get("sanctified"):
        stats.append("sanctified=1")
    mods = [mark + plain(m if isinstance(m, str) else m.get("description") or "") + tier(item, kind, i, m)
            for kind, mark in MOD_KINDS for i, m in enumerate(item.get(f"{kind}Mods") or [])]
    price = listing["price"]
    return {"id": kept["id"], "price": f"{price['amount']:g} {price['currency']}" if price else "",
            "listed": listing["indexed"][:16] + "Z", "base": item["baseType"], "ilvl": item["ilvl"],
            "stats": " ".join(stats), "mods": " | ".join(mods)}


def limits(query: dict) -> str:
    """Price limits and order of the search: they decide which asks could be seen at all."""
    price = ((((query.get("query") or {}).get("filters") or {}).get("trade_filters") or {}).get("filters") or {}).get("price") or {}
    out = [f"floor={price['min']}" if price.get("min") else "", f"cap={price['max']}" if price.get("max") else "",
           "cheapest=1" if (query.get("sort") or {}).get("price") == "asc" else ""]
    return " ".join(x for x in out if x)


def dump(search: str, query: dict, total: int, first: tuple[str, list[dict]], again: list[tuple[str, list[str], list[dict]]]) -> str:
    """Text for `listings.py add`. first: (time, listings). again: (time, ids asked for, listings the site still had)."""
    at, rows = first[0], [row(k) for k in first[1]]
    lim = limits(query)
    cut = total > len(rows) and "cheapest" in lim
    if cut:
        lim += f" slice={total}"  # the search found more than were read, so these are only its cheapest

    def line(state: str, time: str, r: dict) -> str:
        stats = f"{r['stats']} {lim}".strip() if r.get("base") else ""
        return "\t".join(str(v) for v in [state, time, search, r["id"], r.get("price", ""), r.get("listed", ""),
                                          r.get("base", ""), r.get("ilvl", ""), stats, r.get("mods", "")])

    lines = [line("listed", at, r) for r in rows]
    was = {r["id"]: r for r in rows}
    for time, asked, listings in again:
        seen = {k["id"]: row(k) for k in listings}
        for i in asked:
            now = seen.get(i)
            if now is None:
                lines.append(line("gone", time, {"id": i}))
            elif all(now[k] == was[i][k] for k in ITEM):  # the item is written again only if it changed
                lines.append(line("still", time, {k: now[k] for k in ("id", "price", "listed")}))
            else:
                lines.append(line("still", time, now))
    mods = [m for r in rows for m in r["mods"].split(" | ") if m]
    tiers = sum(m.endswith("}") for m in mods)
    return "\n".join([f"# {search}: {total} listed, {len(rows)} read at {at}, tiers on {tiers} of {len(mods)} mods"
                      + (", CHEAPEST SLICE ONLY: no price for a good one" if cut else ""), *lines,
                      *(f"# name\t{k['id']}\t{k['item']['name']}" for k in first[1] if k["item"].get("name"))])  # a rare's own name, for the owner's list
