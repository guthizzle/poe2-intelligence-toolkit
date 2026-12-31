"""Whether a craft, price or research result says what its own commands showed. `task.py finish` asks this before a receipt is written; builds are held by build_check.py.

Each finding is a failed check of the receipt until the agent mends the result or gives the reason: --accept <id>="<why>". It judges what was written against what a tool
printed, never whether the tool is right. Imported only; stdlib only.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gaps  # noqa: E402

UNVALUED = ("listings.py", "trade_link.py", "trade_service.py")   # they show listings or a link, not what an item is worth
SAID = {"craft": 0.02, "research": 0.02, "price": 0.15}   # how far a number in the result may be from one that was printed: a price is rounded to whole coins and set to sell


def unpriced(result: str, runs: list[dict], no_price: bool = False) -> str:
    """Why these commands don't show a rare's price, or blank. no_price: the agent says the result names none. Listings that merely turned up are no valuation, and an estimate
    without true matches has to be called one."""
    valued = [r for r in runs if r["command"].startswith("item_value.py")]
    if no_price:
        return "the result names a price, so --no-price doesn't fit" if PRICE.search(result) else ""
    if not valued and (what := next((s for r in runs for s in UNVALUED if r["command"].startswith(s)), "")):
        return (f"{what} shows no worth. If the result names no price: --no-price. Otherwise save the copied item to a file and run: "
                "python tools/item_value.py <file>. If you disagree with it, change a factor: --set <factor>=<div> --why \"<the evidence>\"")
    if any(w in r["output"] for r in valued for w in ("| Missing |", "NO ESTIMATE", "TOO ROUGH")) and "estimate" not in result.lower():
        return "item_value.py has too little like it for a firm price, so it is your own decision: call it an estimate in the result and say what it rests on"
    return ""


PRICE = re.compile(r"\d\s*(?:div\b|divines?\b|chaos\b|exalt)", re.I)
MEASURED = re.compile(r"(\d[\d,]*(?:\.\d+)?)(?:\s*(?:to|-|and|or)\s*\+?(\d[\d,]*(?:\.\d+)?))?\s*(?:div\b|divines?\b|%|days?\b|chaos\b)|\b1 in (\d+)")
NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")


def unproven(result: str, runs: list[dict], own_methods: list[dict]) -> str:
    """Why a craft's odds and profit aren't shown by the tools that work them out, or blank. Rules and modifier lists only show that it can be made."""
    shown = []
    for r in runs:
        script, _, rest = r["command"].partition(" ")
        if script == "craft.py" and rest.startswith("best"):   # a craft with chances typed in proves nothing about the others, nor they about it
            shown += [b for b in re.split(r"\n(?=\S)", r["whole"]) if "--by-hand" not in b]
        elif script in ("craft.py", "money_route.py"):
            if "--by-hand" in r["whole"] or "worked out by hand" in r["whole"]:
                return "it rests on chances an agent typed in (craft.py by-hand)"
            shown.append(r["whole"])
    if not shown:
        return "no run of craft.py shows the odds or profit"
    if own := next((m["tool"] for m in own_methods if gaps.tool_name(m["tool"].split()[0]) in ("craft.py", "money_route.py")), ""):
        return f"the agent worked with its own method instead of {own}"
    missing = not_shown(result, shown)
    return f"craft.py's output doesn't have {', '.join(missing[:5])}" if missing else ""


def not_shown(result: str, shown: list[str], near: float = SAID["craft"]) -> list[str]:
    """The measured numbers of a result (with a unit or as odds) that none of these outputs has, within this share."""
    value = lambda text: float(text.replace(",", ""))  # noqa: E731
    known = [value(n) for n in NUMBER.findall(" ".join(shown))]
    said = [n for m in MEASURED.finditer(result) for n in m.groups() if n]
    return list(dict.fromkeys(n for n in said if not any(abs(value(n) - k) <= max(0.5 * 10 ** -len(n.partition(".")[2]), near * k) for k in known)))


def not_offered(runs: list[dict]) -> list[tuple[str, str]]:
    """(finding, words) for each craft the result rests on that has a fault the finder saw, or that separate readers haven't passed."""
    out = []
    for name in dict.fromkeys(m[1] for r in runs if not r["exit"] and (m := re.match(r"craft\.py show (\S+)", r["command"]))):
        import craft
        route = craft.route(name)
        if route.get("faults"):
            out.append(("craft-faults", f"{route['craft']}: {route['faults']}"))
        if (state := craft.reviewed(route["id"])) != "passed":
            out.append(("craft-readers", f"{route['craft']}: " + ("a reader failed it" if state == "failed" else "too few separate readers have passed it and its page (governance/jobs/craft.md, step 4)")))
    return out


def findings(kind: str, result: str, runs: list[dict], reasons: dict[str, str], no_price: bool = False, wrong_numbers: str = "") -> list[dict]:
    """What is wrong with this result, as findings of its receipt. wrong_numbers: what unproven() said of a craft."""
    found = not_offered(runs) if kind == "craft" else []
    if kind == "craft" and wrong_numbers:
        found.append(("numbers", wrong_numbers))
    if kind in ("price", "research") and not no_price and (missing := not_shown(result, [r["whole"] for r in runs], SAID[kind])):
        found.append(("numbers", f"none of its commands printed {', '.join(missing[:5])}. Name the command that shows it with --run, or say how you worked it out"))
    rows: dict[str, dict] = {}
    for ident, what in found:
        row = rows.setdefault(ident, {"id": ident, "loadout": "", "level": "fail", "what": what, "evidence": "tools/result_check.py", "reason": reasons.get(ident)})
        row["what"] = what if row["what"] == what else f"{row['what']}; {what}"
    return list(rows.values())
