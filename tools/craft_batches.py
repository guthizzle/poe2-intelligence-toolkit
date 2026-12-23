#!/usr/bin/env python3
"""Compare finished craft batches with what was predicted, so the odds, costs and the selling share rest on real results.

  python tools/craft_batches.py plan focus-forge --tries 10        save the prediction first; prints the batch's id
  python tools/craft_batches.py done <id> --got "300+ ES=2" --got "250-299 ES=1" --got "under 250 ES=7" --spent 19.5 \\
      --sold "300+ ES=2.6d" [--tries 10]
  python tools/craft_batches.py done focus-forge --tries 10 --at 2026-12-23T04:00 --got ...     no plan was saved: the prediction
        is worked out now from the prices known at that moment, and is labelled so
  python tools/craft_batches.py sold <id> "250-299 ES=2.1d"        a later sale of the same batch
  python tools/craft_batches.py show [<id>]                        every finished batch beside its prediction, then all together

--got counts every try, by the result names that `plan` prints. --spent is what the whole batch cost, --sold is one item's real
sale price, both in divines ("2.6d") or another currency of tools/prices.py ("70c", "300e"). Only a sale you made counts as
one: what isn't reported sold is "not reported sold", also when its listing is gone. One batch proves little: `show` says how likely a
result this far from the prediction is by luck. Nothing is changed in the craft files. Results stay in your private data folder
(crafting/batches.jsonl). Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import craft_profit  # noqa: E402
import paths  # noqa: E402
import sale_pace  # noqa: E402
import weapon_craft  # noqa: E402
from prices import UNITS, Book, when  # noqa: E402

FILE = ("crafting", "batches.jsonl")
LUCK = 0.05  # a result less likely than this is pointed out


def now() -> str:
    return f"{datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}"


# --- the prediction ---------------------------------------------------------------
def predict(craft: str, book: Book) -> dict:
    """What the craft tools say about one try at these prices: cost, and each result's chance and asking price."""
    if not book.rows:
        raise SystemExit(book.empty())
    data = craft_profit.load(book)
    found = next((c for c in data["crafts"] if c["id"] == craft), None)
    if found:
        cost = craft_profit.cost(found)
        results = {o["name"]: {"p": o["p"], "ask": o["price"]} for o in found["outcomes"]}
    else:
        weapons = weapon_craft.load(book, skip=True)
        if craft not in weapons["crafts"]:
            why = {**dict(data["missing"]), **data["refused"], **weapons.get("refused", {})}.get(craft)
            raise SystemExit(f"{craft}: {why}" if why else f"no craft {craft!r}; have: "
                             + ", ".join([*(c["id"] for c in data["crafts"]), *weapons["crafts"]]))
        c = weapon_craft.prepare(weapons["crafts"][craft])
        rng, n = random.Random(1), 10_000
        made = [weapon_craft.make(c, weapons["costs"], rng) for _ in range(n)]
        cost = sum(m[0] for m in made) / n
        lows = [need for need, _ in c["asks"]]
        band = [[need for need in lows if dps >= need][-1] for _, dps, _ in made]
        results = {}
        for i, need in enumerate(lows):
            mine = [weapon_craft.ask(c, dps, levels) for b, (_, dps, levels) in zip(band, made) if b == need]
            name = f"{need}-{lows[i + 1] - 1} DPS" if i + 1 < len(lows) else f"{need}+ DPS"
            results[name] = {"p": len(mine) / n, "ask": sum(mine) / len(mine) if mine else weapon_craft.ask(c, need)}
    return {"cost": round(cost, 4), "results": {k: {"p": round(v["p"], 5), "ask": round(v["ask"], 4)} for k, v in results.items()},
            "share": sale_pace.SOLD_AT, "prices": book.stamp().splitlines()[0]}


# --- the file: a line per event, never rewritten ------------------------------------
def batches() -> dict[str, dict]:
    """{id: batch} with its later events folded in."""
    lines = [json.loads(x) for p in paths.parts(paths.private(*FILE)) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    out: dict[str, dict] = {}
    for r in sorted(lines, key=lambda r: (r["at"], r["event"] != "plan")):
        b = out.setdefault(r["id"], {"sold": []})
        b["sold"] = b["sold"] + r.get("sold", [])
        if r["event"] != "sold":
            b |= {k: v for k, v in r.items() if k not in ("sold", "event")}
    return out


def save(row: dict) -> None:
    file = paths.private(*FILE)
    file.parent.mkdir(parents=True, exist_ok=True)
    with paths.adding(file).open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def divines(text: str, book: Book) -> float:
    try:
        return round(float(text[:-1]) * book.rate(text[-1]), 4) if not text[-1].isdigit() else float(text)
    except (KeyError, ValueError, IndexError):
        raise SystemExit(f"{text!r} isn't a price: a number and one of {', '.join(['d', *UNITS])}, such as 2.6d") from None


def pairs(given: list[str], results: dict) -> list[tuple[str, str]]:
    out = [tuple(x.strip() for x in g.rpartition("=")[::2]) for g in given]
    for name, _ in out:
        if name not in results:
            raise SystemExit(f"{name!r} isn't a result of this craft; have: {', '.join(results)}")
    return out


# --- the comparison ---------------------------------------------------------------
def luck(hits: int, n: int, p: float) -> float:
    """Chance of a count at least as unlikely as this one when the predicted chance is right."""
    each = [math.comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(n + 1)]
    return min(1.0, sum(x for x in each if x <= each[hits] * (1 + 1e-9)))


def compare(b: dict) -> str:
    want, n, got = b["predicted"], b["tries"], b["got"]
    lines = [f"{b['id']}  {b['craft']}, {n} tries, finished {b['at']}",
             f"prediction {'saved before the batch' if b['before'] else 'worked out AFTERWARDS from the prices known then'}; {want['prices']}",
             f"  {'result':34}{'predicted':>10}{'got':>6}{'by luck':>9}"]
    for name, r in want["results"].items():
        chance = luck(got.get(name, 0), n, r["p"])
        lines.append(f"  {name:34}{r['p'] * n:10.1f}{got.get(name, 0):6}{chance:9.0%}" + ("  UNLIKELY if the odds were right" if chance < LUCK else ""))
    spent = b.get("spent")
    lines.append(f"cost a try: predicted {want['cost']:.3g}, real {'not given' if spent is None else format(spent / n, '.3g')} div")
    if b["sold"]:
        asked = sum(want["results"][name]["ask"] for name, _ in b["sold"])
        real = sum(div for _, div in b["sold"])
        lines.append(f"sold {len(b['sold'])} of {n} for {real:.4g} div: {real / asked:.1%} of the predicted ask (assumed {want['share']:.1%})")
    lines.append(f"not reported sold: {n - len(b['sold'])}")
    if spent is not None and b["sold"]:
        guess = n * (sum(r["p"] * r["ask"] for r in want["results"].values()) * want["share"] - want["cost"])
        lines.append(f"profit so far {sum(d for _, d in b['sold']) - spent:+.4g} div; predicted {guess:+.4g} when all of it sells")
    return "\n".join(lines)


def together(done: list[dict]) -> str:
    """The selling share over every batch: the one number all craft tools assume."""
    asked = sum(b["predicted"]["results"][name]["ask"] for b in done for name, _ in b["sold"])
    n = sum(len(b["sold"]) for b in done)
    if not n:
        return f"No sale reported yet, so the assumed {sale_pace.SOLD_AT:.1%} of the ask is still untested."
    share = sum(d for b in done for _, d in b["sold"]) / asked
    return (f"All batches: {n} sales at {share:.1%} of the predicted ask; the craft tools assume {sale_pace.SOLD_AT:.1%} "
            "(SOLD_AT in tools/sale_pace.py)." + (" Too few to change it: 30 is a fair start." if n < 30 else ""))


# --- commands ---------------------------------------------------------------------
def cmd_plan(a) -> None:
    said = predict(a.craft, Book())
    row = {"event": "plan", "id": f"CB-{paths.new_number(18)}", "at": now(), "craft": a.craft, "tries": a.tries, "before": True, "predicted": said}
    save(row)
    print(f"{row['id']}  {a.craft}, {a.tries} tries at {said['cost']:.3g} div each; {said['prices']}")
    for name, r in said["results"].items():
        print(f"  {name:34}{r['p'] * a.tries:8.1f} expected, ask {r['ask']:.3g}")
    print(f"when it is finished: python tools/craft_batches.py done {row['id']} --got \"<result>=<count>\" ... --spent <divines>")


def find(known: dict, bid: str) -> dict:
    if bid not in known:
        raise SystemExit(f"no batch {bid}; have: {', '.join(known) or 'none'}")
    return known[bid]


def cmd_done(a) -> None:
    book = Book()
    if a.batch.startswith("CB-"):
        b = find(batches(), a.batch)
        if "got" in b:
            raise SystemExit(f"{a.batch} is finished already; add later sales with: sold {a.batch} \"<result>=<price>\"")
        if a.at:
            raise SystemExit("--at is for a batch without a saved plan")
    else:
        if not a.at or not a.tries:
            raise SystemExit("a batch without a saved plan needs --tries and --at, the time it was started")
        b = {"id": f"CB-{paths.new_number(18)}", "craft": a.batch, "before": False, "predicted": predict(a.batch, Book(when(a.at)))}
    n = a.tries or b["tries"]
    results = b["predicted"]["results"]
    got: dict[str, int] = {}
    for name, count in pairs(a.got, results):
        if not count.isdigit():
            raise SystemExit(f"{count!r} isn't a count")
        got[name] = got.get(name, 0) + int(count)
    if sum(got.values()) != n:
        raise SystemExit(f"--got adds up to {sum(got.values())}, and the batch has {n} tries: count the misses too")
    row = {"event": "done", "id": b["id"], "at": now(), "craft": b["craft"], "tries": n, "before": b["before"], "predicted": b["predicted"],
           "got": got, "sold": [[name, divines(p, book)] for name, p in pairs(a.sold, results)]}
    if a.spent:
        row["spent"] = divines(a.spent, book)
    check_sales({**row, "sold": b.get("sold", []) + row["sold"]})
    save(row)
    print(compare(batches()[b["id"]]))


def check_sales(b: dict) -> None:
    for name in {name for name, _ in b["sold"]}:
        n = sum(x == name for x, _ in b["sold"])
        if n > b["got"].get(name, 0):
            raise SystemExit(f"{n} sales of {name!r}, and the batch made {b['got'].get(name, 0)}")


def cmd_sold(a) -> None:
    b = find(batches(), a.batch)
    if "got" not in b:
        raise SystemExit(f"{a.batch} isn't finished: use done first")
    new = [[name, divines(p, Book())] for name, p in pairs(a.sale, b["predicted"]["results"])]
    check_sales({**b, "sold": b["sold"] + new})
    save({"event": "sold", "id": a.batch, "sold": new, "at": now()})
    print(compare(batches()[a.batch]))


def cmd_show(a) -> None:
    known = batches()
    if a.batch:
        find(known, a.batch)
    done = [b for i, b in known.items() if "got" in b and a.batch in (None, i)]
    for b in done:
        print(compare(b) + "\n")
    waiting = [f"{i} ({b['craft']}, {b['tries']} tries, planned {b['at']})" for i, b in known.items() if "got" not in b and a.batch in (None, i)]
    if waiting:
        print("planned, no result yet: " + "; ".join(waiting))
    if not known:
        print("No batch saved yet. Before the next craft: python tools/craft_batches.py plan <craft> --tries <n>")
    elif not a.batch:
        print(together(done))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("craft")
    p.add_argument("--tries", type=int, required=True)
    p = sub.add_parser("done")
    p.add_argument("batch", help="the id that plan printed, or a craft's id")
    p.add_argument("--got", action="append", required=True)
    p.add_argument("--sold", action="append", default=[])
    p.add_argument("--spent")
    p.add_argument("--tries", type=int)
    p.add_argument("--at")
    p = sub.add_parser("sold")
    p.add_argument("batch")
    p.add_argument("sale", nargs="+")
    p = sub.add_parser("show")
    p.add_argument("batch", nargs="?")
    a = ap.parse_args()
    {"plan": cmd_plan, "done": cmd_done, "sold": cmd_sold, "show": cmd_show}[a.cmd](a)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main()
