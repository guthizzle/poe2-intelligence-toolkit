#!/usr/bin/env python3
"""Which craft pays, judged by what the owner's own sales brought: whole crafts played from the base to the sale, ranked, improved and scored.

  python tools/craft_search.py routes [<craft> ...] [--runs 500]   every craft that can be played: profit a try after real sale shares, how often it loses, the
        most a start may cost, and what backs its price. "old" is the profit when every result brings 0.675 of its price, as other tools assume
  python tools/craft_search.py better <craft> ... [--seconds 40]   tries every other version of a craft that differs by one decision (material, omen, step left out,
        base), again and again, and prints the best. Runs crafts side by side
  python tools/craft_search.py score    how far off the crafts' prices were for items that sold or stayed unsold, the old way and this one
  python tools/craft_search.py note     saves what the crafts' prices say about the owner's listed items now, before anyone knows what they bring.
        my_listings.py check does it after each read of the listings
  python tools/craft_search.py check    the known mistakes, looked for in every craft of the list. craft_doc.py build runs it too

The crafts are crafting/steps.json (prices, bases) and crafting/guides.json (what to do) of the private folder, played by projects/craft-planner/play.js with the
rules and odds of the app's simulator. A craft without a walkthrough can't be played.

What a sale brings, as a share of the price in a craft's table: learned from the owner's items that sold, or stood unsold for a day, against what the table said before
that. Each base has its own share, pulled towards the share of all bases, and that one towards 0.675: few cases move it little. "sold" behind a craft: three or more
of these items are of its base. "asks": fewer, so its profit is unproven whatever it says.

Can't: say whether the odds were right (nobody records the tries that failed: craft_batches.py), count gold, or know how many buyers there are (craft_profit.py pace).
A start costs what the list allows at most. Stdlib only, and Node.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import craft_rules  # noqa: E402
import metrics  # noqa: E402
import paths  # noqa: E402
import price_error  # noqa: E402
import prices  # noqa: E402
import records  # noqa: E402
import sale_pace  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PLAY = ROOT / "projects/craft-planner/play.js"
SAID = ("crafting", "said.jsonl")
CHANCE, APART, SURE = 0.7, 0.4, 0.5     # logs: how far one item strays from its base's share, a base from all bases, and all bases from 0.675
GRID = [i * 0.05 - 3 for i in range(81)]
OWN = 3                                 # items of a base before its price counts as sold
LEAST = 1                               # divines: under this a sale says more about patience than about worth (price_error.py)
MADE = {"F": "roll", "D": "abyss", "C": "craft"}


def crafting(name: str) -> dict:
    path = paths.private("crafting", name)
    if not path.exists():
        raise SystemExit(f"no {path}: this needs the crafts of the craft planner (projects/craft-planner/README.md)")
    return json.loads(path.read_text(encoding="utf-8"))


# --- what a sale brings -------------------------------------------------------------
def normal(x: float, middle: float, off: float) -> float:
    return math.exp(-((x - middle) / off) ** 2 / 2) / off


def fits(case: dict, share: float) -> float:
    """Log of how well a share (log) fits one item: { list, sold, how, under }."""
    wide = math.hypot(price_error.GIVE, CHANCE) / price_error.GIVE     # evidence() counts in GIVE: shrink the distances instead
    worth, squeezed = math.log(case["list"]) + share, {**case}
    for k in ("sold", "under"):
        if case[k]:
            squeezed[k] = math.exp(worth + (math.log(case[k]) - worth) / wide)
    return price_error.evidence(squeezed, worth)


def shares(cases: list[dict]) -> dict:
    """{ "all": the share for a base without sales, "bases": { base: share } }. Works out every share on a grid, so the same cases always give the same numbers."""
    by: dict[str, list[dict]] = {}
    for c in cases:
        by.setdefault(c["base"], []).append(c)
    fit = {b: [math.exp(sum(fits(c, s) for c in own)) for s in GRID] for b, own in by.items()}
    near = [[normal(s, m, APART) for s in GRID] for m in GRID]
    mixed = {b: [max(sum(x * y for x, y in zip(row, n)), 1e-300) for n in near] for b, row in fit.items()}
    after = [math.log(normal(m, math.log(sale_pace.SOLD_AT), SURE)) + sum(math.log(mixed[b][i]) for b in by) for i, m in enumerate(GRID)]
    top = max(after)
    after = [math.exp(x - top) for x in after]
    out = {}
    for b, row in fit.items():
        weights = [(after[i] / mixed[b][i] * x * y, s) for i, n in enumerate(near) for x, y, s in zip(row, n, GRID)]
        out[b] = math.exp(sum(w * s for w, s in weights) / sum(w for w, _ in weights))
    return {"all": math.exp(sum(w * m for w, m in zip(after, GRID)) / sum(after)), "bases": out}


def outcomes(book: prices.Book) -> dict[str, dict]:
    """{listing id: what the owner's item taught: sold, how, under} for those that say something (price_error.verdict)."""
    import money
    import sold
    done, out = {x["id"]: x for x in money.sales(book)}, {}
    for i, seen in price_error.own_looks().items():
        sale = done.get(i)
        own = [s | {"div": sale["div"] if s["sold"] else sold.in_divines(s["price"], s["at"], book)} for s in price_error.steps(seen["looks"], sale)]
        said = price_error.verdict([s for s in own if s["div"]], sale, None)
        if "why" not in said:
            out[i] = said
    return out


def cases(book: prices.Book) -> list[dict]:
    """Every item whose price a craft's table said before it sold or stood unsold: { id, craft, base, list, sold, how, under }."""
    said, known = {}, outcomes(book)
    for r in sorted(records.rows("craft-said"), key=lambda r: r["at"]):
        said.setdefault(r["id"], r)
    return [{**r, **known[i]} for i, r in said.items() if i in known and r["list"] >= LEAST]


# --- playing ------------------------------------------------------------------------
def divines(text: str, chaos: float) -> float:
    """The first price in a text: "20 to 80 div" is 20."""
    m = re.search(r"([\d.]+)[^\d]*?(?:to [\d.]+ ?)?(chaos|div)", text or "")
    return float(m[1]) * (chaos if m[2] == "chaos" else 1) if m else 0.0


def sale(base: str, learned: dict) -> dict:
    """What a sale brings of its listed price, as play.js takes it. Never over 1: nobody pays more than is asked, even where our prices turned out too low.
    Above the dearest item of that base that sold, the share of a base without sales holds at most."""
    mine, all_ = min(learned["bases"].get(base, learned["all"]), 1), min(learned["all"], 1)
    return {"share": mine, "upto": learned.get("dearest", {}).get(base, 0), "above": min(mine, all_)}


def learn(known: list[dict]) -> dict:
    dearest: dict[str, float] = {}
    for c in known:
        if c["sold"]:
            dearest[c["base"]] = max(dearest.get(c["base"], 0), c["list"])
    return shares(known) | {"dearest": dearest}


def ready(plan: dict, guides: dict, costs: dict, learned: dict, only: list[str] = (), runs: int = 500) -> list[dict]:
    """The crafts as play.js takes them."""
    chaos, out = costs.get("Chaos Orb", 0.0), []
    for c in plan["crafts"]:
        g = guides.get(c["id"])
        if c["status"] == "old" or not g or not g.get("steps") or only and c["id"] not in only:
            continue
        out.append({"id": c["id"], "craft": {"prices": c.get("prices")}, "guide": g, "base": g["base"], "basePrice": divines((c.get("buy") or [{}])[0].get("most"), chaos),
                    "done": divines(c["list_at"], chaos), "sale": sale(g["base"], learned), "runs": runs})
    return out


def played(crafts: list[dict], costs: dict, task: str, only: list[str] | None = None, **more) -> list[dict]:
    """play.js on every craft, several at once."""
    ids = only or [c["id"] for c in crafts]
    hands = min(os.cpu_count() or 2, len(ids)) or 1

    def part(n: int) -> list[dict]:
        asked = {"sim": str(paths.private("crafting", "sim")), "prices": costs, "task": task, "crafts": crafts, "only": ids[n::hands], **more}
        done = subprocess.run(["node", str(PLAY)], input=json.dumps(asked), capture_output=True, text=True, encoding="utf-8")
        if done.returncode:
            raise SystemExit(f"play.js stopped: {done.stderr.strip()[-600:]}")
        return json.loads(done.stdout)

    with ThreadPoolExecutor(hands) as pool:
        out = [x for part_ in pool.map(part, range(hands)) for x in part_]
    metrics.count(played=len(out), failed=sum("failed" in x for x in out))
    return out


def material_prices() -> dict:
    """Fresh from the exchange feed, over what the simulator's data was made with."""
    import craft_sim
    saved = crafting("sim/index.json")["prices"]["div"]
    return {**saved, **craft_sim.costs(set(saved))["div"]}


# --- what the crafts say about the owner's items --------------------------------------
def lines(mods: list[str]) -> tuple[list[dict], list[str]]:
    """(the item's own lines as play.js takes them, its runes), from mods as our listings keep them."""
    own, runes = [], []
    for m in mods:
        mark, text = (m[0], m[2:]) if re.match(r"[A-Z]:", m) else ("", m)
        side, text = re.search(r"\{([PS])", m), re.sub(r"\s*\{[^}]*\}$", "", text)
        if mark == "R":
            runes.append(text)
        elif mark not in ("I", "E"):
            own.append({"text": text, "side": "prefix" if side and side[1] == "P" else "suffix", "made": MADE.get(mark, "roll"), "locked": mark == "F"})
    return own, runes


def told(plan: dict, guides: dict, costs: dict, items: dict[str, dict], at: str) -> list[dict]:
    """What the crafts' tables say each item lists for: rows for said.jsonl. items: {id: base and mods, as price_error.own_looks() has them}."""
    known = {b["name"] for b in crafting("sim/index.json")["bases"]}
    crafts = [{**c, "id": f"{c['id']}@{b}", "base": b} for c in ready(plan, guides, costs, {"all": 1, "bases": {}})
              for b in {c["base"], *(x["search"].get("item") for x in next(p for p in plan["crafts"] if p["id"] == c["id"]).get("buy", []) if x.get("search"))} & known]
    asked = []
    for i, x in items.items():
        base = price_error.readable(x["base"])
        if ids := [c["id"] for c in crafts if c["base"] == base]:
            own, runes = lines(x["mods"].split(" | "))
            asked.append({"id": i, "base": base, "rarity": "rare" if x["base"] == base else "magic", "lines": own, "runes": runes, "ids": ids})
    if not asked:
        return []
    done = subprocess.run(["node", str(PLAY)], input=json.dumps({"sim": str(paths.private("crafting", "sim")), "prices": costs, "task": "match", "crafts": crafts, "items": asked}),
                          capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise SystemExit(f"play.js stopped: {done.stderr.strip()[-600:]}")
    base = {x["id"]: x["base"] for x in asked}
    return [{"id": y["id"], "at": at, "craft": y["found"][0]["craft"].partition("@")[0], "base": base[y["id"]], "row": str(y["found"][0]["row"]), "list": round(y["found"][0]["list"], 4)}
            for y in json.loads(done.stdout) if y["found"]]


def keep(rows: list[dict]) -> None:
    if rows:
        with paths.adding(paths.private(*SAID)).open("a", encoding="utf-8", newline="\n") as fh:
            fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def note(book: prices.Book | None = None) -> int:
    """Saves what the tables say about items that have no saved word yet and haven't sold: a price known afterwards proves nothing."""
    import money
    seen = {r["id"] for r in records.rows("craft-said")} | {x["id"] for x in money.sales(book or prices.Book())}
    new = {i: x for i, x in price_error.own_looks().items() if i not in seen}
    rows = told(crafting("steps.json"), crafting("guides.json"), crafting("sim/index.json")["prices"]["div"], new, time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime())) if new else []
    keep(rows)
    return len(rows)


# --- known mistakes --------------------------------------------------------------------
def shape(text: str) -> str:
    return re.sub(r"\(?[+-]?\d[\d.]*(?:-\d[\d.]*)?\)?", "#", text).replace("+", "").lower().strip()


def most(text: str) -> float:
    """The sum of the highest rolls in a modifier's text: "Adds (1-3) to (62-90)" is 93."""
    return sum(float(b or a) for a, b in re.findall(r"\(?(\d[\d.]*)(?:-(\d[\d.]*))?\)?", text))


def rolls(base: dict) -> dict[str, float]:
    """{modifier without numbers: the highest it can be} for everything the pool's page lists: rolled, from a bone, an essence, a soul or corruption."""
    out: dict[str, float] = {}
    page = (ROOT / f"data/item-mods/pools/{base['mod_pool']}.md").read_text(encoding="utf-8")
    texts = [cell.strip() for ln in page.splitlines() if ln.startswith("| ") for cell in ln.split("|")]
    for text in [*texts, *(i["text"] for i in base.get("implicits", []))]:
        for part in {text, *text.split(" / ")}:
            out[shape(part)] = max(out.get(shape(part), 0), most(part))
    return out


def cant(search: dict) -> list[str]:
    """Modifiers a search asks for that its base can never have. 1.5 leaves room for quality and hybrid lines that add up."""
    base = craft_rules.bases().get(search.get("item") or "")
    if not base or not base["mod_pool"]:
        return []
    can, out = rolls(base), []
    for text in [*search.get("mod", []), *search.get("any", [])]:
        plain = re.sub(r"^fractured:\s*", "", text.partition("::")[0].strip(), flags=re.I)
        if plain.startswith("#") or re.search(r"modifiers|quality|elemental resistance|# total", plain, re.I):
            continue   # the site's own counts and sums
        if shape(plain) not in can:
            out.append(f"no {base['name']} can have {plain!r}")
        elif most(plain) > 1.5 * can[shape(plain)]:
            out.append(f"{plain!r} is more than a {base['name']} can roll ({can[shape(plain)]:g} at best)")
    return out


def claims_sale(proof: str) -> bool:
    """Whether a craft's own proof opens with a sale, and doesn't say that none like this one was seen."""
    return bool(re.match(r"(On [^.]*?)?you sold", proof, re.I)) and not re.search(r"\bno\b[^.]*\bsales? (has|have|was|were|seen|yet)", proof, re.I)


def backed(craft: dict, note_: str = "") -> bool:
    """Whether its text claims sales or calls it unproven. "Gamble" is for the game's own gambling, such as identifying rares."""
    return bool(re.search(r"\bsold\b", craft.get("proof") or "")) and not re.search(r"^(asks only|nobody|no sale)", craft.get("proof") or "", re.I) \
        or "unproven" in " ".join([note_, craft.get("summary") or "", *map(str, craft.get("notes") or [])]).lower()


def mistakes(plan: dict) -> tuple[list[str], list[str]]:
    """(what makes a craft wrong, what makes its price unsure), over the crafts that aren't old."""
    wrong, unsure = [], []
    notes = {n["id"]: n.get("note") or "" for n in plan.get("next", [])}
    for c in plan["crafts"]:
        if c.get("status") == "old":
            continue
        rows = [*c.get("buy", []), *c.get("searches", [])]
        wrong += [f"{c['id']}, {r.get('id')}: {x}" for r in rows for x in cant(r.get("search") or {})]
        for r in rows:
            s = r.get("search") or {}
            if any(f.startswith(("dps=", "pdps=", "edps=")) for f in s.get("filter", [])) and not s.get("item"):
                unsure.append(f"{c['id']}, {r.get('id')}: searches every {s.get('category')}, so its prices are for a mix of bases. Read them for one base")
            base = craft_rules.bases().get(s.get("item") or "")
            if base and any(f.startswith("pdps=") for f in s.get("filter", [])) and any("Physical" not in k and v for k, v in hits().get(base["name"], {}).items()):
                unsure.append(f"{c['id']}, {r.get('id')}: a {base['name']} has elemental damage of its own, which pdps leaves out")
        if c["id"] in notes and not backed(c, notes[c["id"]]):
            unsure.append(f"{c['id']}: its price rests on asks and nothing calls it unproven")
    return wrong, unsure


def hits() -> dict[str, dict]:
    """{base: {damage type: range}} from the simulator's data, {} without it."""
    global _HITS
    if _HITS is None:
        path = paths.private("crafting", "sim", "index.json")
        _HITS = {b["name"]: b.get("hit") or {} for b in json.loads(path.read_text(encoding="utf-8"))["bases"]} if path.exists() else {}
    return _HITS


_HITS: dict | None = None


# --- commands ------------------------------------------------------------------------
def cmd_routes(a) -> None:
    book = prices.Book()
    known = cases(book)
    learned, costs = learn(known), material_prices()
    plan, own = crafting("steps.json"), {}
    for c in known:
        own[c["base"]] = own.get(c["base"], 0) + bool(c["sold"])
    crafts = ready(plan, crafting("guides.json"), costs, learned, a.craft, a.runs)
    done = played(crafts, costs, "route")
    said, proof = {c["id"]: c for c in crafts}, {c["id"]: c.get("proof") or "" for c in plan["crafts"]}
    fine = [x for x in done if "failed" not in x and not x["stuck"]]
    for x in fine:
        n = own.get(x["base"], 0)
        x |= {"old": x["listed"] * sale_pace.SOLD_AT - x["orbs"] - said[x["id"]]["basePrice"], "sales": n, "sold": n >= OWN or claims_sale(proof[x["id"]]), "one_price": "finished" in x["rows"]}
    if a.json:
        print(json.dumps(fine))
        return
    for title, some in (("Backed by the owner's own sales", True), ("Unproven: the price rests on asks", False)):
        print(f"{title}\n  {'craft':15} {'base':22} {'profit':>7} {'+-':>4} {'old':>6} {'loses':>5} {'start':>6} {'pays to':>7} {'orbs':>5}  sale brings")
        for x in sorted((x for x in fine if x["sold"] == some), key=lambda x: -x["net"]):
            s = said[x["id"]]["sale"]
            print(f"  {x['id']:15} {x['base'][:22]:22} {x['net']:6.1f}{'*' if x['one_price'] else ' '} {2 * x['error']:4.1f} {x['old']:6.1f} {x['loses']:5.0%} {said[x['id']]['basePrice']:6.2f} {x['breaks']:7.2f} {x['spent']:5.2f}  "
                  + (f"{s['share']:.2f} of its price, from {x['sales']} sold" + (f"; {s['above']:.2f} over {s['upto']:.0f} div" if s["above"] < s["share"] else "") if x["sales"] else f"{s['share']:.2f}, no sale of this base to learn from") + ("; sell some early: see better" if x["stop"] else ""))
    for x in done:
        if x not in fine:
            print(f"not played: {x['id']}: {x.get('failed') or 'gets stuck: ' + x['stuck']['why']}")
    print(f"Divines a try, by {a.runs} tries each. start: the most the list allows for one; pays to: where the craft only breaks even, no price to pay. * its price table can't be read, so every finished one "
          f"counts as the lowest price it is listed at. Learned from {len(known)} own items. Gold isn't counted, nor how many buyers there are (craft_profit.py pace)")


def cmd_better(a) -> None:
    book = prices.Book()
    learned, costs = learn(cases(book)), material_prices()
    crafts = ready(crafting("steps.json"), crafting("guides.json"), costs, learned, runs=a.runs)
    if gone := set(a.craft) - {c["id"] for c in crafts}:
        raise SystemExit(f"no walkthrough to play for {', '.join(sorted(gone))}")
    for x in played(crafts, costs, "search", a.craft, seconds=a.seconds):
        if "failed" in x:
            print(f"{x['id']}: not played: {x['failed']}")
            continue
        b = x["best"]
        print(f"{x['id']} on {x['base']}: {x['net']:.1f} div a try, loses {x['loses']:.0%}" + ("" if x["path"] else f". No single change beat it by more than luck ({x['tried']} compared)"))
        for p in x["path"]:
            print(f"  {p['says']}: +{p['gain']:.1f}")
        if x["path"]:
            print(f"  then {b['net']:.1f} (+-{2 * b['error']:.1f}) div a try, loses {b['loses']:.0%}, a start may cost up to {b['breaks']:.1f}, orbs {b['spent']:.2f}")
        for k, v in b["stop"].items():
            print(f"  at {k}: " + " and ".join([*([f"sell it when it is worth {v['high']:.1f} or more"] if v["high"] is not None else []), *([f"stop when it is worth {v['low']:.1f} or less"] if v["low"] is not None else [])]))
        if x["cut"]:
            print("  time was up: more may be found with --seconds")
    print("Every version is priced by the craft's own table: read a new version's finished price before buying")


def compared(known: list[dict]) -> dict:
    """Each sold item priced without its own sale: { n, old, new: typical factor off, sums }."""
    off, total = {"old": [], "new": []}, {"old": 0.0, "new": 0.0, "real": 0.0}
    for n, c in enumerate(known):
        if c["how"] != "about":
            continue
        got = shares(known[:n] + known[n + 1:])
        for k, share in (("old", sale_pace.SOLD_AT), ("new", got["bases"].get(c["base"], got["all"]))):
            off[k].append(abs(math.log(share * c["list"] / c["sold"])))
            total[k] += share * c["list"]
        total["real"] += c["sold"]
    return {"n": len(off["old"]), **{k: round(math.exp(statistics.median(v)), 2) for k, v in off.items() if v}, "total": {k: round(v, 1) for k, v in total.items()}}


def cmd_score(a) -> None:
    known = cases(prices.Book())
    if not known:
        raise SystemExit("no item of the owner's has both a price from a craft's table and an outcome yet (craft_search.py note)")
    learned, got = shares(known), compared(known)
    print(f"{len(known)} own items had a price from a craft's table before anyone knew: {sum(bool(c['sold']) for c in known)} sold, {sum(not c['sold'] for c in known)} stood unsold for a day")
    for b, s in sorted(learned["bases"].items(), key=lambda x: -x[1]):
        mine = [c for c in known if c["base"] == b]
        note_ = ": its prices are too low, list higher" if s > 1.1 else ""
        print(f"  {b}: brings {s:.2f} of the listed price ({len(mine)} items, {sum(bool(c['sold']) for c in mine)} sold){note_}")
    print(f"  any other base: {learned['all']:.2f}")
    if got["n"]:
        t = got["total"]
        print(f"On {got['n']} sales, each priced without itself: the old {sale_pace.SOLD_AT} for all is typically {got['old']} times off, this {got['new']}. "
              f"Together they brought {t['real']} div; old said {t['old']}, this {t['new']}")
        metrics.count(sales=got["n"])
    print("Odds and profit can't be scored: nobody records the tries that failed. craft_batches.py plan and done would")


def cmd_check(a) -> int:
    wrong, unsure = mistakes(crafting("steps.json"))
    print("\n".join([*(f"WRONG: {x}" for x in wrong), *(f"unsure: {x}" for x in unsure)]) or "none of the known mistakes")
    return bool(wrong)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=["routes", "better", "score", "note", "check"])
    ap.add_argument("craft", nargs="*", help="crafts by their id in the list")
    ap.add_argument("--runs", type=int, default=500, help="tries of each craft")
    ap.add_argument("--seconds", type=int, default=40, help="better: how long to look, for each craft")
    ap.add_argument("--json", action="store_true", help="routes: everything it worked out")
    a = ap.parse_args()
    if a.do == "better" and not a.craft:
        ap.error("name the crafts to improve")
    if a.do == "note":
        print(f"saved what the crafts' prices say about {note()} more items")
        return 0
    return {"routes": cmd_routes, "better": cmd_better, "score": cmd_score, "check": cmd_check}[a.do](a) or 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
