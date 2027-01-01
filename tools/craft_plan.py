"""A craft's whole plan, for the page: every kind of item the route finder knows, with its worth, its price and its next step.

The page (projects/craft-planner/app/plan.js) works everything out from this one table and the finder's own rules: the steps, the results, which line to take at a reveal, every price.
So the page can't say anything the plan doesn't. Used by tools/craft.py (saves it), tools/craft_page.py (puts it in the page's file) and tools/craft_follow.py (checks it).
"""
from __future__ import annotations

import gzip
import json
import subprocess
from pathlib import Path

import craft_sim
import paths

RUN = Path(__file__).resolve().parents[1] / "projects" / "craft-planner" / "plan_run.js"
TRIES = 6000


def file(run: str) -> Path:
    return paths.private("crafts", "plans", run.replace("@", "-") + ".json.gz")


def save(run: str, plan: dict) -> None:
    path = file(run)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps(plan, separators=(",", ":"), ensure_ascii=False).encode(), mtime=0))


def has(run: str) -> bool:
    return file(run).exists()


def told(run: str) -> dict:
    return json.loads(gzip.decompress(file(run).read_bytes()))


def whole(run: str, base: str) -> dict:
    """What plan.js needs to answer for an item: the finder's table, and the lines and chances of its kind of item."""
    plan, kind = told(run), craft_sim.bases()[base.lower()]["pool"]
    folder = craft_sim.exported(kind)
    index = json.loads((folder / "index.json").read_text(encoding="utf-8"))
    return {"base": next(b for b in index["bases"] if b["name"] == base), "pool": json.loads((folder / f"{kind}.json").read_text(encoding="utf-8")), "opens": index["opens"], "shares": index["reveals"],
            "classes": plan["classes"], "start": plan["item"], "planned": plan["planned"], "share": plan.get("share", 1.0), "states": plan["states"], "acts": plan["acts"]}


def work_out(made: dict, tries: int = TRIES) -> dict:
    done = subprocess.run(["node", str(RUN)], input=json.dumps({"craft": made, "tries": tries}), capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise SystemExit(f"{RUN.name}: {done.stderr.strip()[-800:]}")
    return json.loads(done.stdout)


def onto(made: dict, r: dict, buy) -> dict:
    """The page's craft with its whole plan, and every figure from crafts played by it. Its places go, all but the start: the page looks the item in hand up in the plan."""
    made = made | {"plan": whole(r["id"], r["base"])}
    out, cost = work_out(made), craft_sim.material_prices()["div"]
    s = out["sums"]
    day = s["mean"] * min(made["sells"], 10, made.get("listed") or 10)
    keep = [b for b in made["rests"] if not b[0].startswith(("a last step", "sanctifying", "going on"))]
    return made | {k: s[k] for k in ("middle", "loses", "lost", "spent", "bad", "worst", "brings")} | {
        "sure": s["mean"], "profit": s["mean"], "day": round(day, 4), "uses": round(s["steps"]), "third": None if made["third"] is None else round(s["brings"] * 2 / 3 - s["spent"], 2),
        "buy": buy(r | {"sure": s["mean"], "typical": s["middle"]}, cost["Chaos Orb"]),
        "needs": {"list": [[n, a, b, cost.get(n), c] for n, a, b, c in out["needs"] if a >= 0.05], "rare": [[n, cost.get(n)] for n, a, _, _ in out["needs"] if a < 0.05], "rounds": None, "last": made["needs"].get("last"), "orb": cost.get("Artificer's Orb")},
        "rests": [["the profit", "worked out", f"{TRIES:,} crafts played by the steps this page gives"], *keep],
        "places": [made["places"][0] | {"to": [], "beside": "", "order": None}], "ends": out["ends"], "missed": out["missed"]}
