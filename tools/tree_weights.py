#!/usr/bin/env python3
"""Learn what passive nodes are worth from PoB runs, and use it to build trees faster.

Every PoB measurement goes into ledgers/pob-deltas.jsonl (one row per node
change, tagged with what the build scales). The ranker reads those rows to
score candidate notables for a new build, so the optimiser only asks PoB about
a shortlist instead of every reachable notable. Each run adds rows, so the
estimates get better with use (research/curated/build-craft/tree-weighting.md,
decision 0014).

Usage:
  python tools/tree_weights.py combine <out.jsonl>
      sum the ledger up per context and node, without build names, for a copy that
      ships without the ledger (data/passive-weights). Estimates stay within a rounding of the same.
  python tools/tree_weights.py measure <build.xml|pob-code.txt> [--loadout "<name>"] [--reach 8] [--no-log]
      learn from one build: leave-one-out on every allocated main-tree node,
      plus add-node and add-path for every notable/keystone within --reach
      points. Appends rows to the ledger.
  python tools/tree_weights.py rank <build> [--loadout "<name>"] [--top 20] [--reach 10] [--ehp-weight 0.3]
      shortlist candidate notables/keystones by estimated value per point,
      from the ledger (similar builds weigh more), falling back to a prior
      (stat-text tags x ladder share) where the ledger has nothing. No PoB
      calls beyond loading the build for its context.
  python tools/tree_weights.py optimise <build> --loadout "<name>" [--points N] [--from-nothing] [--minutes 5]
                               [--keep "<text>"] [--write copy.xml] [--ehp-weight 0.3]
      search a whole tree on every core (tools/tree_search.py), from the
      build's own tree and from an empty one, within a point budget. A jewel
      may move to a socket nearer by; --keep "item: Jewel <id>" holds it. Keeps
      resistances, Spirit, gear requirements and mana; never uses passives
      another ascendancy unlocks. The result is loaded in PoB again and refused
      if PoB drops a passive. Its picks are PoB-only: run them through
      tools/build_check.py and the review checklist before proposing any.
  python tools/tree_weights.py stages <build> [--stage "<name>" ...] [--best-at "<name>"] [--points N,N,...] [--from-nothing]
                               [--respec-at "<name>"] [--respec "65=<passive>,<passive>"] [--write copy.xml]
      the best tree of every stage at once: the last stage first (or --best-at),
      then each earlier one only from the passives of the one after it, and each
      later one only adding, so a stage never gives a passive back. An attribute
      passive gives the same attribute in every stage.
      --respec keeps passives only until a level: the stages before it may take them
      although the finished tree lacks them, the ones from it on never do. The stage right
      before keeps those it has now. Name every passive that goes, also the way to a keystone.
      levelling_tree.py and ingame_build.py accept the same words.
      --at "<stage>" "<options>" gives one stage its own goal and settings on top of the shared ones, and may repeat:
        --at "Levels 1-20 (lvl 20)" "--goal '[Spark].dps * move' --free-res --life-goal 900" --at "Levels 20-40 (lvl 40)" "--keep tree --points 46"
      --keep tree there holds the passives that stage has now, those already bought in the game, and --points then says how many
      it may have in all. The stages after it hold them too.
  python tools/tree_weights.py supports <build> --loadout "<name>" [--top 8] [--lineage]
      try every support 1.0 has in each support slot of the skills that count
      for Full DPS, one swap at a time. Changes nothing.
  python tools/tree_weights.py check-rank <build> [--reach 10] [--top 15]
      honesty check: measure every candidate on a build, compare with the
      ranker's order, report how many of the true best 5 the shortlist holds.

Objective = DPS % change + ehp_weight x eHP % change (PoB FullDPS, else the
main skill's CombinedDPS; PoB TotalEHP); optimise and stages take each percent of what
it adds to, so halving the damage costs as much as doubling it gains. A --goal that names ehp, such as
"dps * min(ehp, 25000) ** 0.6", weighs life alone, and --life-floor 0.5 then lets the search sell half of it. PoB can't model juice, re-hits or
clear: final bossing calls still go through tools/juice_boss.py.
Where PoB's DPS isn't what the build does, say what is, with optimise, supports or stages (gear_search.py takes the same words):
  a boss with 80% less from critical hits   --goal "hit_dps * (1 + crit/100 * (crit_multi - 1) * 0.2) / (1 + crit/100 * (crit_multi - 1)) + dot_dps"
  more hits from slow, wide projectiles     --goal "dps * area ** 0.5" --value "projectile speed=-0.3"     (area: the main skill's, never a curse's)
  duration PoB counts but a boss doesn't    --goal "dps / duration"
  leech has to pay a cost PoB leaves out    --hold "life_leech + life_regen >= 800"
  triggers, stages, mana refilled press by press, a timed window    --average sim, or --average <rule.py> (fight_average.py; not with stages)
Needs `python tools/pob_headless.py setup`. No third-party packages.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import job_guide  # noqa: E402
import aims  # noqa: E402
import fight_average  # noqa: E402
import tree_path as tp  # noqa: E402
import tree_picture  # noqa: E402
import build_stages  # noqa: E402
import build_xml  # noqa: E402
import builds  # noqa: E402
import db  # noqa: E402
from formula import BadFormula, NoSkill  # noqa: E402
from pob_headless import Pob, PobError, level_in, pinned_commit  # noqa: E402
import ledger  # noqa: E402
import levelling_tree  # noqa: E402
import metrics  # noqa: E402
import obtainable  # noqa: E402
import paths  # noqa: E402
import records  # noqa: E402
import runlog  # noqa: E402
import share_code  # noqa: E402
import skill_test  # noqa: E402
import weights_carry  # noqa: E402

LEDGER = ledger.path("pob-deltas")
COMBINED = ROOT / "data" / "passive-weights" / "weights.jsonl"  # the same measurements summed up, without build names
GAME_VERSION = weights_carry.GAME_VERSION
BY = "tree_weights.py"

# ---------------------------------------------------------------- context


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


# Skill types that change which passives matter (the rest are noise for this).
TYPE_TAGS = {"Attack", "Spell", "Projectile", "Area", "Melee", "Minion", "Bow", "Crossbow",
             "Totem", "Trap", "Channel", "Warcry", "Herald", "Chains", "Nova", "Strike",
             "Slam", "Grenade", "Remnant", "DamageOverTime"}


def context_tags(ctx: dict) -> list[str]:
    t = set()
    if ctx.get("main_skill"):
        t.add("skill:" + slug(ctx["main_skill"]))
    if ctx.get("ascendancy"):
        t.add("asc:" + slug(ctx["ascendancy"]))
    if ctx.get("class"):
        t.add("class:" + slug(ctx["class"]))
    for s in ctx.get("skill_types", []):
        if s in TYPE_TAGS:
            t.add("type:" + s.lower())
    dmg = ctx.get("damage", {})
    tot = sum(dmg.values()) or 1
    for k, v in dmg.items():
        if v / tot >= 0.15:
            t.add("dmg:" + k)
    ail = ctx.get("ailment_dps", {})
    for k, v in ail.items():
        if v > 0:
            t.add("ail:" + k)
    if ctx.get("crit", 0) >= 30:
        t.add("crit")
    if ctx.get("minion"):
        t.add("minion")
    return sorted(t)


TAG_WEIGHT = {"skill": 3.0, "asc": 2.0, "dmg": 2.0, "ail": 2.0, "crit": 1.5, "minion": 2.0}


def sim(a: list[str], b: list[str]) -> float:
    """Weighted Jaccard similarity of two context tag lists."""
    sa, sb = set(a), set(b)
    w = lambda x: TAG_WEIGHT.get(x.split(":")[0], 1.0)  # noqa: E731
    inter = sum(w(x) for x in sa & sb)
    union = sum(w(x) for x in sa | sb) or 1.0
    return inter / union


# Stat text -> what it scales (for the cold-start prior only).
STAT_TAGS = [
    (r"\bfire\b", ["dmg:fire"]), (r"\bcold\b", ["dmg:cold"]), (r"\blightning\b", ["dmg:lightning"]),
    (r"\bphysical\b", ["dmg:physical"]), (r"\bchaos\b", ["dmg:chaos"]),
    (r"\belemental\b", ["dmg:fire", "dmg:cold", "dmg:lightning"]),
    (r"\bspells?\b|cast speed", ["type:spell"]), (r"\battacks?\b|attack speed", ["type:attack"]),
    (r"\bprojectiles?\b", ["type:projectile"]), (r"\bbows?\b", ["type:bow"]),
    (r"\bcrossbows?\b", ["type:crossbow"]), (r"\bminions?\b|companion", ["minion"]),
    (r"critical", ["crit"]), (r"\bpoison", ["ail:poison"]), (r"\bbleed", ["ail:bleed"]),
    (r"\bignite", ["ail:ignite"]), (r"area of effect", ["type:area"]), (r"\bmelee\b", ["type:melee"]),
    (r"\btotems?\b", ["type:totem"]), (r"\bdamage over time\b", ["type:damageovertime"]),
]
GENERIC_DAMAGE = re.compile(r"increased damage|more damage|skill speed|\bdamage\b", re.I)
DEFENCE = re.compile(r"maximum life|energy shield|armour|evasion|resistance|block|deflect|"
                     r"damage taken|recoup|leech|regenerat", re.I)


def node_tags(n: dict) -> set[str]:
    text = " ".join(tp.stats(n)).lower()
    t = set()
    for pat, tags in STAT_TAGS:
        if re.search(pat, text):
            t.update(tags)
    if DEFENCE.search(text):
        t.add("defence")
    if not t and GENERIC_DAMAGE.search(text):
        t.add("generic")
    return t


# ---------------------------------------------------------------- ladder prior


_HEAT: dict | None = None


def heatmaps() -> dict:
    """{(ascendancy, skill): (characters, {node: share})} of the newest day the ladder's trees were saved, in the league trade is in."""
    global _HEAT
    if _HEAT is None:
        _HEAT, con = {}, records.connect("meta")
        now, = db.game().execute("select name from trade_league where n = 1").fetchone()
        newest = con.execute("select save from meta_search where what = 'heatmap' and league = ? order by taken_at desc limit 1", (now,)).fetchone()
        for ascendancy, skill, total, line in con.execute("select ascendancy, skill, characters, line from meta_search where what = 'heatmap' and characters > 0 and save = ?", newest or ("",)).fetchall():
            _HEAT[ascendancy or "", skill or ""] = (total, {n: c / total for n, c in con.execute("select node, characters from meta_node where save = ? and line = ?", (*newest, line))})
    return _HEAT


def ladder_share(ctx: dict, node: int) -> float:
    h = heatmaps()
    for key in ((ctx.get("ascendancy", ""), ctx.get("main_skill", "")), (ctx.get("ascendancy", ""), ""), ("", "")):
        if key in h:
            return h[key][1].get(node, 0.0)
    return 0.0


# ---------------------------------------------------------------- ledger


def read_ledger() -> list[dict]:
    """Every measurement here: your own rows, and the summed-up ones when this copy has them."""
    return (db.rows(COMBINED) if COMBINED.exists() else []) + records.rows("pob-deltas", own=True)


def combine(rows: list[dict]) -> list[dict]:
    """One row per context, node and kind of measurement: means and the number of runs, no build and no date."""
    sums: dict[tuple, list[float]] = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
    names: dict[str, str] = {}
    for r in rows:
        if r.get("change_kind") != "passive-cluster":
            continue
        zero = r["method"] == "add-node-zero"
        method = "add-path" if r["method"] == "add-path" else "add-node"
        for key in r["nodes"] if zero else [r["key"]]:
            s = sums[r["game_version"], r.get("pob_commit", ""), tuple(r["context"]), method, key]
            for i, v in enumerate((1, r["delta"]["dps_pct"], r["delta"]["ehp_pct"], r["cost"]["points"])):
                s[i] += v * r.get("runs", 1)  # a row can be a sum already
            if not zero:
                names[key] = r["name"]
    return [{"game_version": v, **({"pob_commit": pob} if pob else {}), "change_kind": "passive-cluster", "key": key, "name": names.get(key, ""), "method": method, "context": list(ctx),
             "runs": n, "cost": {"points": round(p / n, 2)}, "delta": {"dps_pct": round(d / n, 3), "ehp_pct": round(e / n, 3)}}
            for (v, pob, ctx, method, key), (n, d, e, p) in sorted(sums.items())]


class Logger:
    def __init__(self, build_path: Path, info: dict, pob: Pob, enabled: bool = True):
        self.enabled = enabled
        self.rows: list[dict] = []
        self.n = paths.new_number(ledger.OWN_DIGITS["pob-deltas"])
        self.head = {
            "date": dt.date.today().isoformat(), "game_version": GAME_VERSION,
            "build": build_path.name,
            "build_sha1": hashlib.sha1(build_path.read_bytes()).hexdigest()[:12],
            "pob_commit": pob.commit[:12], "evidence": ["tools/tree_weights.py"],
            "confidence": "pob-result", "by": BY,
        }
        self.ctx = context_tags(info["context"])
        self.base = info["base"]
        self.zeros: list[str] = []

    def add(self, key: int, name: str, method: str, points: int, without: dict, with_: dict, nodes=None):
        if not self.enabled:
            return
        if method == "add-node" and pct(with_["dps"], without["dps"]) == 0 and pct(with_["ehp"], without["ehp"]) == 0:
            self.zeros.append(str(key))  # one "add-node-zero" row per run keeps the ledger small
            return
        row = {"id": f"PD-{self.n:06d}", **self.head, "change_kind": "passive-cluster",
               "key": str(key), "name": name, "method": method, "context": self.ctx,
               "cost": {"points": points},
               "baseline": {"dps": round(self.base["dps"]), "ehp": round(self.base["ehp"])},
               "delta": {"dps_pct": pct(with_["dps"], without["dps"]),
                         "ehp_pct": pct(with_["ehp"], without["ehp"])}}
        if nodes:
            row["nodes"] = [str(x) for x in nodes]
        self.rows.append(row)
        self.n += 1

    def flush(self):
        if self.enabled and self.zeros:
            self.rows.append({"id": f"PD-{self.n:06d}", **self.head, "change_kind": "passive-cluster",
                              "key": "*", "name": f"{len(self.zeros)} nodes that added nothing",
                              "method": "add-node-zero", "context": self.ctx, "cost": {"points": 1},
                              "baseline": {"dps": round(self.base["dps"]), "ehp": round(self.base["ehp"])},
                              "delta": {"dps_pct": 0.0, "ehp_pct": 0.0}, "nodes": sorted(set(self.zeros), key=int)})
            self.n += 1
            self.zeros = []
        if self.enabled and self.rows:
            for r in self.rows:
                bad = ledger.row_problems("pob-deltas", r)
                if bad:
                    raise SystemExit(f"pob-deltas row rejected: {bad}")
            LEDGER.parent.mkdir(parents=True, exist_ok=True)
            with paths.adding(LEDGER).open("a", encoding="utf-8", newline="\n") as f:
                for r in self.rows:
                    f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
            ledger.write_index()
        n = len(self.rows)
        self.rows = []
        return n


def pct(a: float, b: float) -> float:
    """% change from b to a (what having the node adds), capped for zero bases."""
    if b <= 0:
        return 100.0 if a > 0 else 0.0
    return round(max(-100.0, min(1000.0, (a / b - 1) * 100)), 3)


# ---------------------------------------------------------------- estimates


class Estimator:
    """Node value per row type: % DPS and % eHP the node adds, for a context."""

    K0 = 0.5  # prior weight (in similarity units) when blending with learned rows

    def __init__(self, ctx: dict, rows: list[dict] | None = None, exclude_sha: str | None = None):
        self.ctx = ctx
        self.tags = context_tags(ctx)
        rows = read_ledger() if rows is None else rows
        self.node_rows: dict[str, list] = defaultdict(list)
        self.path_rows: dict[str, list] = defaultdict(list)
        kind_vals: dict[str, list] = defaultdict(list)
        nodes = tp.load_tree() if not hasattr(Tree, "_nodes") else Tree._nodes
        Tree._nodes = nodes
        for r in rows:
            if r.get("change_kind") != "passive-cluster" or not (counts := weights_carry.weight(r)):
                continue  # measured on an older version that wasn't compared with today's, or where this passive works otherwise now
            if exclude_sha and r.get("build_sha1") == exclude_sha:
                continue
            s = sim(self.tags, r.get("context", []))
            if s <= 0.05:
                continue
            d = r["delta"]
            s *= r.get("runs", 1) * counts
            item = (s, d["dps_pct"], d["ehp_pct"], r["cost"]["points"])
            if r["method"] == "add-node-zero":
                for k in r.get("nodes", []):
                    if one := weights_carry.weight({**r, "method": "add-node", "key": k, "nodes": []}):
                        self.node_rows[k].append((s * one, 0.0, 0.0, 1))
                continue
            if r["method"] in ("leave-one-out", "add-node"):
                self.node_rows[r["key"]].append(item)
                n = nodes.get(int(r["key"])) if r["key"].isdigit() else None
                if n and d["dps_pct"] > 0:
                    kind_vals[tp.kind(n)].append(d["dps_pct"])
            elif r["method"] == "add-path":
                self.path_rows[r["key"]].append(item)
        # typical DPS value of a useful node of each kind, to put the prior on the same scale
        self.typical = {k: sorted(v)[len(v) // 2] for k, v in kind_vals.items()}

    def prior(self, nodes: dict, i: int) -> tuple[float, float]:
        nt = node_tags(nodes[i])
        tags = set(self.tags)
        dmg_tags = {t for t in nt if t != "defence"}
        if dmg_tags:
            match = len(dmg_tags & tags) / len(dmg_tags) if "generic" not in dmg_tags else 0.6
        else:
            match = 0.0
        share = ladder_share(self.ctx, i)
        typical = self.typical.get(tp.kind(nodes[i]), 3.0 if tp.kind(nodes[i]) != "small" else 0.5)
        dps = typical * (0.6 * match + 0.4 * min(1.0, share * 1.5))
        ehp = 2.0 if "defence" in nt else 0.0
        return dps, ehp

    def node(self, nodes: dict, i: int) -> tuple[float, float, float, str]:
        """(dps %, ehp %, confidence, source) for one node."""
        rows = self.node_rows.get(str(i), [])
        pd, pe = self.prior(nodes, i)
        if not rows:
            return pd, pe, 0.0, "prior"
        w = sum(r[0] for r in rows)
        d = (sum(r[0] * r[1] for r in rows) + self.K0 * pd) / (w + self.K0)
        e = (sum(r[0] * r[2] for r in rows) + self.K0 * pe) / (w + self.K0)
        return d, e, w, "learned"

    def path(self, nodes: dict, path: list[int]) -> tuple[float, float, float, str]:
        target = path[-1]
        d = e = 0.0
        conf, src = 0.0, "prior"
        for i in path:
            a, b, c, s = self.node(nodes, i) if tp.kind(nodes[i]) != "attribute" else (0.0, 0.0, 0.0, "-")
            d, e = d + a, e + b
            if i == target:
                conf, src = c, s
        pr = self.path_rows.get(str(target), [])
        if pr and src == "prior":
            w = sum(r[0] for r in pr)
            d = sum(r[0] * r[1] for r in pr) / w
            e = sum(r[0] * r[2] for r in pr) / w
            conf, src = w, "learned-path"
        return d, e, conf, src


# ---------------------------------------------------------------- tree helpers


def build_file(path: str) -> Path:
    """Accept a PoB XML or a PoB code (.txt); codes are decoded to a temp XML."""
    p = Path(path)
    if p.suffix.lower() == ".xml":
        return p
    out = Path(tempfile.gettempdir()) / "tree_weights" / (p.stem + ".xml")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(share_code.decode(p.read_text(encoding="utf-8")), encoding="utf-8", newline="")
    return out


class Tree:
    def __init__(self, info: dict):
        self.nodes = tp.load_tree() if not hasattr(Tree, "_nodes") else Tree._nodes
        Tree._nodes = self.nodes
        self.g = tp.main_graph(self.nodes, info["alloc"])
        cls = info["context"]["class"]
        tp.seen_as(cls, info["context"].get("ascendancy"))
        starts = [i for i, n in self.nodes.items() if isinstance(n, dict) and cls in tp._vals(n.get("classesStart"))]
        self.start = starts[0]
        self.base_alloc = {int(x) for x in info["alloc"]}
        self.main = {i for i in self.base_alloc if i in self.g and i != self.start}
        # nodes not connected to the start (weapon-set points, From Nothing...): never refunded
        self.loose = self.main - tp.connected(self.g, self.start, self.main | {self.start})

    def name(self, i):
        return tp.view(self.nodes[i]).get("name", "?")

    def candidates(self, have: set[int], reach: int) -> dict[int, list[int]]:
        """Unallocated notables/keystones within reach points: target -> path."""
        hv = have | {self.start}
        prev = {s: None for s in hv}
        dist = {s: 0 for s in hv}
        q = list(hv)
        qi = 0
        while qi < len(q):
            u = q[qi]; qi += 1
            if dist[u] >= reach:
                continue
            for v in self.g.get(u, ()):
                if v not in prev:
                    prev[v] = u
                    dist[v] = dist[u] + 1
                    q.append(v)
        out = {}
        for v in prev:
            if v in hv or tp.kind(self.nodes[v]) not in ("notable", "keystone"):
                continue
            path = [v]
            while prev[path[-1]] not in hv:
                path.append(prev[path[-1]])
            out[v] = list(reversed(path))
        return out

    def branch(self, have: set[int], drop: int) -> set[int]:
        left = (have | {self.start}) - {drop}
        keep = tp.connected(self.g, self.start, left)
        return have - keep - self.loose


def objective(m: dict, base: dict, ehp_w: float) -> float:
    return pct(m["dps"], base["dps"]) + ehp_w * pct(m["ehp"], base["ehp"])


def res_ok(m: dict, base: dict) -> bool:
    return all(m[k] >= min(75, base[k]) for k in ("fire_res", "cold_res", "lightning_res"))


# ---------------------------------------------------------------- commands


def open_loadout(pob: Pob, path: Path, loadout: str | None, level: int | None = None) -> dict:
    info = pob.load(path)
    names = pob.loadouts()
    if loadout:
        if loadout not in names:
            sys.exit(f"{path.name} has no loadout '{loadout}'; it has {', '.join(names) or 'none'}")
        return {**pob.loadout(loadout, level), "alloc": [n["id"] for n in pob.view()["nodes"] if not n.get("granted")]}
    if len(names) > 1:
        print(f"note: {path.name} has {len(names)} loadouts and none was named, so this is the one it was saved on. Use --loadout.", file=sys.stderr)
    return info


def cmd_measure(pob: Pob, path: Path, reach: int, log: bool, loadout: str | None = None) -> int:
    info = open_loadout(pob, path, loadout)
    t = Tree(info)
    L = Logger(path, info, pob, log)
    base = info["base"]
    for i in sorted(t.main):
        if tp.kind(t.nodes[i]) == "attribute":
            continue
        m = pob.eval(remove=[i])
        L.add(i, t.name(i), "leave-one-out", 1, m, base)
    for target, path_ in sorted(t.candidates(t.main, reach).items()):
        m_path = pob.eval(add=path_)
        if len(path_) > 1:
            m_pre = pob.eval(add=path_[:-1])
            L.add(target, t.name(target), "add-node", 1, m_pre, m_path)
        else:
            L.add(target, t.name(target), "add-node", 1, base, m_path)
    n = L.flush()
    print(f"{path.name}: {info['context']['main_skill']} {info['context']['ascendancy']}; "
          f"{pob.evals} PoB evals, {n} ledger rows")
    return n


def ranked(est: Estimator, t: Tree, have: set[int], reach: int, ehp_w: float):
    out = []
    for target, path_ in t.candidates(have, reach).items():
        d, e, conf, src = est.path(t.nodes, path_)
        out.append(((d + ehp_w * e) / len(path_), target, path_, d, e, conf, src))
    out.sort(key=lambda x: -x[0])
    return out


def cmd_rank(pob: Pob, path: Path, top: int, reach: int, ehp_w: float, loadout: str | None = None) -> None:
    info = open_loadout(pob, path, loadout)
    t = Tree(info)
    est = Estimator(info["context"])
    print(f"{info['context']['main_skill']} {info['context']['ascendancy']}; context {context_tags(info['context'])}")
    import tree_search
    useless = tree_search.out_of_reach(t.nodes, set(t.g) - t.main, pob.view())
    good = [x for x in ranked(est, t, t.main, reach, ehp_w) if x[1] not in useless]
    print(f"{'score/pt':>8} {'pts':>3} {'dps%':>6} {'ehp%':>6} {'conf':>5} source       node")
    for s, target, path_, d, e, conf, src in good[:top]:
        print(f"{s:8.2f} {len(path_):3d} {d:6.1f} {e:6.1f} {conf:5.1f} {src:12} {tp.describe(t.nodes, target)}")
    for why in dict.fromkeys(useless.values()):
        if names := sorted({t.name(i) for i in t.candidates(t.main, reach) if useless.get(i) == why}):
            print(f"left out, as {why}: {', '.join(names)}")


def cmd_check_rank(pob: Pob, path: Path, reach: int, top: int, ehp_w: float, loadout: str | None = None) -> dict:
    info = open_loadout(pob, path, loadout)
    t = Tree(info)
    sha = hashlib.sha1(path.read_bytes()).hexdigest()[:12]
    est = Estimator(info["context"], exclude_sha=sha)  # never grade on rows from this build
    base = info["base"]
    r = ranked(est, t, t.main, reach, ehp_w)
    truth = []
    for s, target, path_, *_ in r:
        m = pob.eval(add=path_)
        truth.append((objective(m, base, ehp_w) / len(path_), target))
    truth.sort(key=lambda x: -x[0])
    best5 = {x[1] for x in truth[:5]}
    short = {x[1] for x in r[:top]}
    hit = len(best5 & short)
    order = {x[1]: k for k, x in enumerate(truth)}
    ranks = [order[x[1]] for x in r]
    n = len(ranks)
    rho = 1 - 6 * sum((k - v) ** 2 for k, v in enumerate(ranks)) / (n * (n * n - 1)) if n > 2 else float("nan")
    learned = sum(1 for x in r[:top] if x[6] != "prior")
    res = {"build": path.name, "candidates": n, "best5_in_shortlist": hit, "top": top,
           "spearman": round(rho, 3), "shortlist_learned": learned}
    print(json.dumps(res))
    return res


def values(given: list[str] | None) -> dict[str, float]:
    """--value "Curse Duration=0.2" as {"Curse Duration": 0.2}."""
    out = {}
    for x in given or []:
        words, _, worth = x.rpartition("=")
        try:
            out[words.strip()] = float(worth)
        except ValueError:
            words = ""
        if not words.strip():
            sys.exit(f'--value {x!r}: write "<effect>=<score for 1% more of it>", such as "Curse Duration=0.2"')
    return out


def with_conditions(path: Path, loadout: str | None, level: int | None, wanted: list[str] | None, folder: str) -> tuple[Path, list[str]]:
    """The build with the settings it always meets ticked, and those asked for by label: (the copy, or the build itself; what was turned on)."""
    import tree_search as ts
    tidy = Path(folder) / "tidy" / path.name
    tidy.parent.mkdir()
    path = tidy if ts.drop_old_choices(path, tidy) else path
    with Pob() as pob:
        info = open_loadout(pob, path, loadout, level)
        on = ts.met(pob, info)
        off = pob.conditions()["options"]
    for text in wanted or []:
        hit = [o for o in off if text.lower() in o["label"].lower()]
        exact = [o for o in hit if text.lower().rstrip("?:") == o["label"].lower().rstrip("?:")]
        if len(exact or hit) != 1:
            sys.exit(f"--on {text!r} fits {len(hit)} settings that are off" + (": " + "; ".join(o["label"] for o in hit[:8]) if hit else ""))
        on[(exact or hit)[0]["var"]] = ((exact or hit)[0]["label"], "you asked for it")
    if not on:
        return path, []
    copy = Path(folder) / path.name
    ts.turn_on(path, copy, loadout, list(on))
    return copy, [f"{label} ({why})" for label, why in on.values()]


PROOF = 6   # seconds kept back for loading the result in PoB
LIFE_WEIGHT = 0.1   # for a tree search: at 0.3 it traded away damage for life nobody asked for
SITUATION_GAP = 2   # % less gain standing still, moving or from afar that is worth saying
MOST_TOLD = 8          # settings that are off, told of with their passives
GIVEN_UP = 10       # % of damage lost that is worth saying


def knobs(a: argparse.Namespace) -> dict:
    """What the command line says about the search itself, for tree_search.Search."""
    return {"reach": a.reach, "ehp_weight": a.ehp_weight, "seed": a.seed, "value": values(a.value), "also": values(a.also), "skills": values(a.skill), "allow": a.allow, "life_floor": a.life_floor,
            "life_goal": a.life_goal, "extra_mana": a.extra_mana, "extra_life": a.extra_life, "bolts": a.bolts, "free_res": a.free_res, "refund": a.refund}


def trees_of(path: Path, loadouts: list[str]) -> set[int]:
    """The shared passives of these loadouts of a file."""
    out: set[int] = set()
    specs = {s.get("title"): s for s in build_xml.parse(path).getroot().iter("Spec")}
    for name in loadouts:
        if name not in specs:
            sys.exit(f"--keep \"tree: {name}\": {path.name} has no such loadout; it has {', '.join(map(str, specs))}")
        alone = {i for w in specs[name] if w.tag.startswith("WeaponSet") for i in (w.get("nodes") or "").split(",")}
        out |= {int(i) for i in (specs[name].get("nodes") or "").split(",") if i.strip() and i not in alone}
    return out


def spent(level: int, points: int, extra: float, beside: int = 0) -> str:
    """The warning for more points than the level gives, or ''. beside: passives of a weapon set's own, which the search leaves alone but which cost points too."""
    most = level_gives(level, extra)
    return (f"WARNING: {points + beside} passive points" + (f", {beside} of them in a weapon set" if beside else "") + f", but level {level} gives {most} with every quest point. "
            f"build_check.py refuses such a tree: use --points {most - beside}.") if points + beside > most else ""


def level_gives(level: int, extra: float) -> int:
    import build_stages
    return level - 1 + build_stages.quest_points(level) + int(extra or 0)


def within(search, level: int, points: dict, asked: bool) -> str:
    """Holds the search to the points this level leaves for the shared tree, when a number was asked for; says so, or warns of a tree that is over already."""
    beside = max((int(points.get(f"set{n}") or 0) for n in (1, 2, 3)), default=0)   # a weapon set point is spent in every set at once
    said = spent(level, search.points, points["extra"], beside)
    if said and asked and (most := level_gives(level, points["extra"]) - beside) > 0:
        said = f"--points {search.points} is more than level {level} gives with every quest point" + (f" beside the {beside} passives of a weapon set" if beside else "") + f": searching with {most}."
        search.points = most
    return said


GAIN = 0.5           # points of score or % of a goal under which a search found nothing
LIMITS = ("keep", "keep1", "keep2", "ban", "ban1", "ban2", "hold")
NOT_ASKED = {*LIMITS, "build", "minutes", "write", "out", "no_log", "no_picture", "again", "free_sockets", "cmd", "average"}
SEARCHED_BY = ("tree_weights", "tree_sets", "tree_search", "tree_rough", "small_passives", "aims", "tree_path", "build_check")


def search_key(path: Path, a: argparse.Namespace) -> tuple[str, list[str]]:
    """(all a tree search's answer depends on but its time and limits: the build without PoB's saved numbers, the options, the rule for averages, the code and PoB's version; its limits)."""
    root = build_xml.parse(path).getroot()
    for old in [*root.iter("Build")]:
        for x in list(old):
            old.remove(x)
    for name in ("Notes", "TreeView", "Import"):
        for x in root.findall(name):
            root.remove(x)
    here = Path(__file__).resolve().parent
    rule = [Path(f).read_text(encoding="utf-8") if f and Path(f).is_file() else f for f in map(os.environ.get, (fight_average.RULE, fight_average.CONSTANTS))]
    code = [metrics.fingerprint(compile((here / f"{n}.py").read_text(encoding="utf-8"), n, "exec", optimize=2)) for n in SEARCHED_BY]
    asked = {k: str(v) for k, v in vars(a).items() if k not in NOT_ASKED}
    return hashlib.sha256(repr([ET.tostring(root), sorted(asked.items()), rule, code, pinned_commit()]).encode()).hexdigest()[:16], [f"{k} {v}" for k in LIMITS for v in getattr(a, k, None) or []]


def known_fruitless(path: Path, a: argparse.Namespace) -> bool:
    """Says so and hands the build over as it is when this job already made this search without a gain."""
    said = "" if a.again else runlog.fruitless(*search_key(path, a), a.minutes)
    if said:
        print(said)
        if a.write:
            shutil.copyfile(path, a.write)
            print(f"Written to {a.write} as it was.")
    return bool(said)


def cmd_optimise(path: Path, a: argparse.Namespace) -> dict:
    """Search a whole tree on every core (tools/tree_search.py) and prove the result in PoB before showing it."""
    import tree_search as ts
    t0 = time.time()
    if a.write and Path(a.write).resolve() == path.resolve():
        sys.exit("the result goes in a copy, never over the build itself")
    if known_fruitless(path, a):
        return {}
    work = tempfile.TemporaryDirectory()
    ticked, on = with_conditions(path, a.loadout, a.level, a.on, work.name)
    want = aims.of(a)
    opened = Path(work.name) / "jewels" / path.name
    opened.parent.mkdir()
    spread = ts.spread_jewels(ticked, opened, a.loadout, a.level)
    with ts.Workers(opened if spread else ticked, a.loadout, a.level, skill=want.only_skill) as w:
        if not a.life_goal and not want.own_goal and w.info["context"]["level"] >= skill_test.ENDGAME and (least := builds.least("effective life") or 0) > w.info["base"]["ehp"]:
            a.life_goal = least
            print(f"Aiming for {least:,.0f} effective life, the owner's minimum for a finished build; it starts at {w.info['base']['ehp']:,.0f} (--life-goal sets another)")
        info, sha = w.info, hashlib.sha1(path.read_bytes()).hexdigest()[:12]
        L = Logger(path, info, w.pobs[0], not a.no_log and not w.pobs[0].rule)
        est = Estimator(info["context"], exclude_sha=sha if a.holdout else None)
        logged = []

        def log(tree: set[int], tries: list[list[int]]) -> None:
            if logged or not L.enabled:
                return  # the first round is new knowledge; later ones repeat it on trees nobody will play
            logged.append(True)
            scope = search.first | search.fixed_sets
            before, *after = w.measure([tree | search.fixed_sets] + [tree | set(p) | search.fixed_sets for p in tries], scope)
            for p, m in zip(tries, after):
                L.add(p[-1], tp.view(search.nodes[p[-1]]).get("name", "?"), "add-node" if len(p) == 1 else "add-path", len(p), before, m,
                      nodes=None if len(p) == 1 else p)

        search = ts.Search(w, est, points=a.points, shortlist=a.shortlist, from_nothing=a.from_nothing, free_sockets=True, jewels=spread, aims=want, must=trees_of(path, [t for t in want.trees() if t]),
                           say=lambda line: print(line, file=sys.stderr), log=log, **knobs(a))
        if gone := want.missing(passives={n["id"]: f"{n['name']} {' '.join(n['stats'] or [])}" for n in w.view["nodes"]}):
            sys.exit(f"nothing in this loadout fits --keep {'; '.join(map(repr, gone))}")
        if said := within(search, info["context"]["level"], w.view["points"], a.points is not None):
            print(said)
        got = search.run(max(1.0, a.minutes * 60 - (time.time() - t0) - PROOF))  # the time asked for covers opening and proving too
        proved = ts.prove(search, ticked, a.loadout, got, Path(a.write) if a.write else None)
        weak, better = search.weakest(got["tree"])
        skipped = search.skipped(got["tree"])
        rows = L.flush()
    work.cleanup()
    base, tree, nodes, base_level = search.base, got["tree"], search.nodes, info["context"]["level"]
    say = lambda ids: [f"{tp.describe(nodes, i)}" for i in sorted(ids, key=lambda i: (tp.kind(nodes[i]) != "keystone", tp.kind(nodes[i]) != "notable", i))]
    res = {"build": path.name, "loadout": a.loadout, "points": len(tree), "budget": search.points, "score": round(got["score"], 2),
           "dps": [round(base["dps"]), round(proved["dps"])], "ehp": [round(base["ehp"]), round(proved["ehp"])],
           "also": search.compare(proved), "mana_net": [round(search.mana(base), 1), round(search.mana(proved), 1)],
           "missing": search.shortfall(proved, search.first), "add": sorted(tree - search.first), "remove": sorted(search.first - tree),
           "turned_on": on, "skipped": [s._asdict() for s in skipped], "kept_for_you_to_judge": search.quiet, "checks": got["checks"], "progress": got["progress"], "seconds": round(time.time() - t0), "stopped": got["stopped"], "ledger_rows": rows}
    print(f"{path.name}, {a.loadout or 'its active loadout'}: DPS {base['dps']:,.0f} to {proved['dps']:,.0f} ({pct(proved['dps'], base['dps']):+.1f}%), "
          f"effective life {base['ehp']:,.0f} to {proved['ehp']:,.0f} ({pct(proved['ehp'], base['ehp']):+.1f}%), {len(tree)} of {search.points} points")
    for line in want.told(base, proved):
        print(line[0].upper() + line[1:])
    if other := want.others("passive", "tree", "item"):
        print(f"Not about passives, so this search has no part in it: {'; '.join(other)}")
    print("Also: " + ("; ".join(search.compare(proved)) or "no other number moved") + ".")
    print(f"Proved: PoB loads this tree with every passive connected and shows these numbers. {got['checks']} trees measured in {res['seconds']} s; stopped: {got['stopped']}.")
    if not want.own_goal and base["dps"] and pct(proved["dps"], base["dps"]) < -GIVEN_UP:
        print(f"WARNING: it gave up {-pct(proved['dps'], base['dps']):.0f}% of the damage" + (" for what the start lacked. " if search.shortfall(base, search.first) else " for effective life. ")
              + "If that is too much, lower --ehp-weight or --life-goal, or name what to hold on to with --keep.")
    gained = search.score(proved, tree) - search.score(base, search.first)
    if gained < GAIN and not res["missing"]:
        runlog.no_gain(*search_key(path, a), a.minutes, f"{gained:+.1f} points of score")
    if warned := beaten(tree == search.first, search.score(base, search.first), search.score(proved, tree)):
        print(warned)
    for line in on:
        print(f"turned on in PoB for both numbers, as the build always meets it or you asked: {line}")
    if res["missing"]:
        print(f"NOT FINISHED: it still lacks {res['missing']}")
    for word, ids in (("take", tree - search.first), ("give back", search.first - tree)):
        travel = [i for i in ids if tp.kind(nodes[i]) == "attribute"]
        print(f"{word} {len(ids)} ({len(travel)} attribute passives among them):")
        for line in say(set(ids) - set(travel)):
            print(f"  {line}")
    for i, why in search.locked.items():
        print(f"jewel socket {i} stayed, as {why}")
    if got["moved"]:
        print("Jewels to put in other sockets: " + ", ".join(f"{was} to {i}" for i, was in got["moved"].items()))
    if spare := sorted((search.loose & search.first) - tree - set(got["moved"].values())):
        print(f"{len(spare)} jewels left over ({', '.join(map(str, spare))}): what they bring doesn't pay for the way to a socket. Better jewels might")
    called = lambda i: "a jewel socket" if tp.kind(nodes[i]) == "jewel socket" else tp.view(nodes[i]).get("name", "?")  # noqa: E731
    if weak:
        print(f"What a point gives least, the way counted: {'; '.join(f'{called(i)} ({i}) {gain:.2f} for each of {len(b)} points' for gain, b, i in weak[:3])}. " + (f"The best cluster in reach gives {better[0][0]:.2f}." if better else "No cluster in reach gives anything."))
    for i, line in search.quiet.items():
        print(f"kept, PoB can't judge it: {line} ({i})" if i in tree else f"GIVEN BACK although PoB can't judge it: {line} ({i}). Its way costs more points than there are: more --points, or keep fewer")
    if search.mirages:
        for why in dict.fromkeys(search.mirages.values()):
            names = sorted({tp.view(nodes[i]).get("name", "?") for i, w in search.mirages.items() if w == why and i not in tree})
            if names:
                print(f"not taken, as {why}: {', '.join(names)}. --allow takes them.")
    for name, (was, now) in got["situations"].items():
        gain = pct(now, was) if was else 0.0
        if not want.own_goal and gain < pct(proved["dps"], base["dps"]) - SITUATION_GAP:
            print(f"{'WARNING: ' if gain < 0 else ''}{name} the damage goes {was:,.0f} to {now:,.0f} ({gain:+.1f}%): part of the gain needs another situation. "
                  "If that is how the build fights, set it so in PoB's configuration and search again.")
    if "culls" in got:
        names, without = got["culls"]
        print(f"{'WARNING: ' if without <= base['dps'] else ''}culling is part of the damage: without {', '.join(names)} this tree does {without:,.0f}, {pct(without, base['dps']):+.1f}% against the start. "
              "A cull only ends a fight sooner, and with a mark only for the one marked enemy. --ban \"Culling\" searches without it.")
    if (free := search.points - len(tree)) > 0:
        print(f"{free} points left over: no whole cluster they can buy adds to what was asked for, and no small passive beats the clusters in reach. Save them for the next cluster.")
    for line in search.told_alone(got):
        print(line)
    for line in got["unread"]:
        print(f"TAKEN with a line PoB can't read, so judge it yourself: {line}")
    if len(base_ways := search.first & search.travel_kind) + 5 < len(ways := tree & search.travel_kind):
        print(f"{len(ways)} attribute passives, {len(ways) - len(base_ways)} more than before.")
    if (lost := len(search.first - tree)) > 10 and base_level < 65:
        print(f"WARNING: it gives back {lost} passives. In a campaign that is a respec: use `stages`, where every stage only adds.")
    if base["ehp"] > proved["ehp"] and not a.life_goal:
        print("Effective life fell. If the build has a least it must keep, search again with --life-goal <N>.")
    for line in search.uncounted(search.first - tree):
        print(f"given back, and PoB doesn't count all it does: {line}")
    for i in sorted(i for i in tree - search.first if tp.kind(nodes[i]) == "keystone"):
        print(f"KEYSTONE taken, read all of it before you agree: {tp.describe(nodes, i)}")
    if any(tp.view(nodes[i]).get("name") == "Mind Over Matter" for i in tree - search.first):
        print("WARNING: it took Mind Over Matter. Every hit then empties the mana your skills are paid with, and mana comes back at half speed; PoB shows neither. "
              'If the build casts anything that costs mana in a fight, search again with --ban "Mind Over Matter".')
    ahead = [x for x in skipped if x.alone + x.gain > x.instead]
    if ahead:
        print("DECIDE: PoB counts these as nothing because a setting is off. With it on they beat the best clusters in reach. If the build really gets there, turn it on with --on and search again; if not, say why:")
    group = lambda x: f"{x.gain:+.1f}% for {x.points} points ({x.instead:+.1f}% for as many in clusters)"  # noqa: E731
    for x in ahead[:MOST_TOLD]:
        does, names = ts.what_does_it(x.label), dict.fromkeys(tp.view(nodes[i])["name"] for i in x.passives)
        print(f"  --on \"{x.label.rstrip('?:')}\": {', '.join(names)}: {group(x)}" + (f"; the setting alone {x.alone:+.1f}%" if abs(x.alone) >= 0.5 else "") + (f". {does}" if does else ""))
    if rest := [f"{x.label.rstrip('?:')} {group(x)}" for x in skipped if x not in ahead[:MOST_TOLD]][:MOST_TOLD]:
        print(f"Off too, and {'behind those' if len(ahead) > MOST_TOLD else 'worth less than what is in reach even when on'}: {'; '.join(rest)}.")
    if a.write and want.own_goal and gave_up(want.value(base), want.value(proved), bool(a.ban or len(search.first) > search.points or search.shortfall(base, search.first))):
        Path(a.write).unlink(missing_ok=True)
        print(f"NOT WRITTEN: the goal fell from {want.value(base):,.4g} to {want.value(proved):,.4g}, and the build it began with lacked nothing. "
              "Keep that tree; ask for less with --hold, give more points, or search longer with --minutes.")
    elif a.write:
        print(f"Written to {a.write}. Run tools/build_check.py on it.")
        picture(a, tree_picture.compared(search.first | search.fixed_sets, tree | search.fixed_sets), a.loadout or path.stem, a.loadout)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


def picture(a: argparse.Namespace, what: tuple, title: str = "", last: str | None = None) -> None:
    """The new tree drawn beside the file it was written to."""
    if not a.no_picture:
        jewels, more = tree_picture.named(Path(a.write), last or tree_picture.trees(Path(a.write))[-1][0])
        print(tree_picture.told(tree_picture.save(Path(a.write).with_suffix(""), what[0], what[1] + more, title, jewels)))


def beaten(same: bool, before: float, after: float) -> str:
    """What to say when a tree search found nothing better than the tree it began with."""
    if same:
        return ("NOTHING BETTER: the tree it began with is the best it found. Another search of it as it stands finds nothing either: "
                "change the gear, a gem or what it may do (--points, --ban) first, or go on with another part of the build.")
    if after < before:
        return (f"WORSE THAN THE START: this tree scores {before - after:.1f} less than the one it began with. Keep the old one, "
                "unless a --points, --ban or --from-nothing you asked for is why.")
    return ""


def gave_up(before: float, after: float, lacked: bool) -> bool:
    """Whether a search lost more than GIVEN_UP percent of its own goal with nothing to show for it: the start already met every hold and need."""
    return not lacked and after < before * (1 - GIVEN_UP / 100)


def support_rows(group: dict, allowed: dict[str, str], base: dict, measure, ehp_weight: float = 0.3) -> dict:
    """Each allowed support (name -> family) tried in each support slot of one socket group, one swap at a time.

    group: one of Pob.describe()["groups"]. measure: a list of changes for Pob.swap -> a list of metrics (None where PoB failed).
    {"skill", "tried", "swaps": [{"score", "old", "new", "dps_pct", "ehp_pct", "mana_ps"}], best first}
    """
    import support_check as sc
    gems = group["gems"]
    main = next(g["name"] for g in gems if not g.get("support") and g.get("enabled", True))
    active, bodies = sc.load(sc.DEFAULT_SRC)
    families = [allowed.get(g["name"], g["name"]) for g in gems]
    tries = [(k, g["name"], n) for k, g in enumerate(gems, 1) if g.get("support") for n, family in allowed.items()
             if n != g["name"] and family not in families[:k - 1] + families[k:] and not sc.blocked_by(n, bodies.get(n, ""), active.get(main) or set())]
    got = measure([{"gems": [{"group": group["index"], "index": k, "name": n}]} for k, _, n in tries])
    swaps = [{"score": round(objective(m, base, ehp_weight), 2), "old": old, "new": new, "dps_pct": pct(m["dps"], base["dps"]),
              "ehp_pct": pct(m["ehp"], base["ehp"]), "mana_ps": round(m["mana_cost_ps"] - base["mana_cost_ps"], 1)}
             for m, (_, old, new) in zip(got, tries) if m and res_ok(m, base)]
    return {"skill": main, "tried": len(tries), "swaps": sorted(swaps, key=lambda x: -x["score"])}


def supports_on(pob: Pob, group: int, allowed: dict[str, str], base: dict, ehp_weight: float = 0.3) -> dict:
    """support_rows for one socket group, by its number, of a build that is already open in one PoB."""
    def measure(changes):
        out = []
        for c in changes:
            try:
                out.append(pob.swap(**c))
            except PobError:
                out.append(None)
        return out
    return support_rows(next(g for g in pob.describe()["groups"] if g["index"] == group), allowed, base, measure, ehp_weight)


def try_supports(path: Path, loadout: str | None = None, level: int | None = None, ehp_weight: float = 0.3, lineage: bool = False, want: aims.Aims | None = None) -> dict:
    """support_rows for every skill that counts for Full DPS, with every support 1.0 has, on every core: {"base": metrics, "skills": [rows]}."""
    import mana_fix as mf
    w, want = mf.Workers(min(os.cpu_count() or 1, 8), str(path), loadout, level), want or aims.Aims()

    def seen(m: dict | None) -> dict | None:   # with the caller's own goal as its DPS, less what falling short of a line costs
        return {**m, "dps": want.value(m) * math.exp(-want.cost(m))} if m and (want.own_goal or want.holds) else m
    try:
        w.watch(want.skills)
        want.check(w.base)
        allowed, base = mf.support_gems(3, lineage, False), seen(w.base)
        groups = [g for g in w.pobs[0].describe()["groups"] if g["enabled"] and (g["full_dps"] or g["main"])
                  and any(not x.get("support") and x.get("enabled", True) for x in g["gems"])]
        want.refuse_missing(supports=[(g["gems"][0]["name"], x["name"]) for g in groups for x in g["gems"][1:]])
        rows = []
        for g in groups:
            skill = g["gems"][0]["name"]
            loose = {**g, "gems": [{**x, "support": x.get("support") and not want.support_stays(skill, x["name"])} for x in g["gems"]]}
            rows.append(support_rows(loose, {n: f for n, f in allowed.items() if not want.no("support", n, skill)}, base, lambda changes: [seen(m) for m in w.map(changes)], ehp_weight))
        return {"base": w.base, "skills": rows}
    finally:
        w.close()


def cmd_supports(path: Path, a: argparse.Namespace) -> None:
    got = try_supports(path, a.loadout, a.level, a.ehp_weight, a.lineage, want := aims.of(a))
    if want.own_goal or want.holds:
        print(f"DPS below is your goal {want.formula.text}" + (", less where a line you hold falls short" if want.holds else ""))
    for skill in got["skills"]:
        print(f"{skill['skill']}: {skill['tried']} swaps tried")
        sure = [x for x in skill["swaps"] if x["new"] in obtainable.sure_supports()]
        waits = [x for x in skill["swaps"] if x not in sure and x["score"] > 0][:5]
        for x in [*sure[:a.top], *waits]:
            if waits and x is waits[0]:
                print("  Only while something holds that PoB takes for granted and multiplies with every hit (read the gem: armour broken, a Bleeding to eat, a trigger that can go off once). Say how the build supplies it:")
            print(f"  {x['score']:+6.1f}  {x['old']} -> {x['new']}: DPS {x['dps_pct']:+.1f}%, effective life {x['ehp_pct']:+.1f}%, mana cost {x['mana_ps']:+.0f} a second"
                  + (f". Takes {takes}, which PoB counts as always there" if (takes := obtainable.fed_by(x["new"])) else ""))
    print("PoB sees damage on one enemy. Judge each by the job the old support does (clear, reach, triggers, life), and run tools/build_check.py on the result.")


def _no_trees(want: aims.Aims) -> aims.Aims:
    return aims.Aims([w for w in want.said["keep"] if not w.lower().startswith("tree")], want.said["ban"], want.said["goal"], want.said["hold"])


def stage_settings(a: argparse.Namespace, order: list[str]) -> dict[str, argparse.Namespace]:
    """The settings of each stage: the shared ones, with what --at gives that stage on top."""
    ap = argparse.ArgumentParser(prog="--at", add_help=False)
    search_options(ap)
    ap.add_argument("--minutes", type=float)
    ap.add_argument("--points", type=int, dest="own_points")
    out = {n: argparse.Namespace(**{**vars(a), "own_points": None}) for n in order}
    for name, options in a.at or []:
        if name not in out:
            sys.exit(f"--at {name!r} has to name one of the stages: {', '.join(order)}")
        ap.parse_args(shlex.split(options), out[name])
        if wrong := [t for t in aims.of(out[name]).trees() if t and t not in aims.of(a).trees()]:
            sys.exit(f"--at {name!r}: --keep tree holds this stage's own passives; \"tree: {wrong[0]}\" goes before --at, for all stages")
    return out


def cmd_stages(path: Path, a: argparse.Namespace) -> list[dict]:
    """The best tree of every stage, where each stage only adds to the one before.

    The first stage worked on (the last one, or --best-at) gets the best tree it can have. Those before it may use only its
    passives, each stage those of the one after it; those after it keep everything and add. So nothing is ever given back.
    """
    import tree_search as ts
    with Pob() as pob:
        pob.load(path)
        names = pob.loadouts()
        wanted = a.stage or [n for n in names if level_in(n)]
        missing = [n for n in wanted + ([a.respec_at] if a.respec_at else []) if n not in names]
        if missing or not wanted:
            sys.exit(f"{path.name} has no loadout {missing or 'with a level in its name'}; it has {', '.join(names) or 'none'}")
        order = sorted(wanted, key=lambda n: (level_in(n) or 101, wanted.index(n)))
    if a.write and Path(a.write).resolve() == path.resolve():
        sys.exit("the result goes in a copy, never over the build itself")
    work = tempfile.TemporaryDirectory()
    rows, source, plans, trees = [], path, [], {}
    if a.best_at and (a.respec_at or a.best_at not in order):
        sys.exit(f"--best-at takes one of the stages ({', '.join(order)}), and no --respec-at beside it")
    points = [int(x) for x in a.points.split(",")] if a.points else [None] * len(order)
    if len(points) != len(order):
        sys.exit(f"--points needs {len(order)} numbers, one for each of: {', '.join(order)}")
    want = aims.of(a)
    settled = -1                              # the last stage that stays as it is, with those before it
    for t in want.trees():
        if t not in order:
            if not t:
                sys.exit('--keep tree alone would hold every stage as it is: say which one with --at "<stage>" "--keep tree --points N"')
            sys.exit(f"--keep \"tree: {t}\" has to name one of the stages ({', '.join(order)}): it and those before it stay as they are")
        settled = max(settled, order.index(t))
    held, fixed = trees_of(path, order[:settled + 1]), ts.picks_in(path, order[:settled + 1])
    if settled == len(order) - 1:
        sys.exit(f"--keep \"tree: {order[-1]}\" leaves no stage to work on")
    if a.cut_from and (a.best_at or a.respec or a.respec_at or a.cut_from not in order or settled >= 0):
        sys.exit(f"--cut-from takes one of the stages ({', '.join(order)}), and no --best-at, respec or --keep tree beside it")
    pivot = order.index(a.cut_from or a.best_at) if a.cut_from or a.best_at else len(order) - 1
    if pivot <= settled:
        sys.exit(f"--best-at {a.best_at!r} is a stage that has to stay as it is")
    own = stage_settings(a, order)
    aim = {n: _no_trees(aims.of(o)) for n, o in own.items()}
    points = [own[n].own_points or points[k] or (build_stages.points(int(level_in(n))) if a.cut_from and k < pivot and level_in(n) else None) for k, n in enumerate(order)]
    bought = [n for n in order if "" in aims.of(own[n]).trees()]
    if a.cut_from:
        trees[a.cut_from] = trees_of(path, [a.cut_from])
        bought = [*bought, a.cut_from]
        print(f"{a.cut_from}: stays as it is, and the stages before it are cut from it")
    fixed = {**ts.picks_in(path, bought), **fixed}   # an attribute passive already bought keeps its attribute
    try:
        back, anew = levelling_tree.given_back([level_in(n) for n in order], levelling_tree.planned(a.respec or []), tp.load_tree())
    except levelling_tree.BadRespec as e:
        sys.exit(str(e))
    if anew and a.best_at:
        sys.exit("--best-at and a respec into any tree don't go together: name the passives that are given back")
    fresh = {order[n] for n in anew} | ({a.respec_at} if a.respec_at else set())
    for name in order[:settled + 1]:
        print(f"{name}: stays as it is")
    for name in [*reversed(order[settled + 1:pivot + (not a.cut_from)]), *order[pivot + 1:]]:
        n = order.index(name)
        later = order[n + 1] if n < pivot else None
        before = trees[order[n - 1]] if n > pivot else frozenset()
        want, mine = aim[name], own[name]
        since = max([k for k in range(1, n + 1) if order[k] in fresh], default=0)   # a respec into any tree ends what was held before it
        got_now = trees_of(path, [x for x in order[since:n + 1] if x in bought])
        source, on = with_conditions(source, name, None, mine.on, tempfile.mkdtemp(dir=work.name))
        with ts.Workers(source, name) as w:
            est = Estimator(w.info["context"])
            soon = back.get(n + 1, set()) if n + 1 < len(order) else set()        # given back when the next stage begins
            gone = set().union(*(ids for at, ids in back.items() if at <= n))    # given back by now
            inside = (trees[later] | soon) - gone if later and later not in fresh else None
            how = {"points": points[n], "inside": inside, "from_nothing": bool(inside is not None or before or a.from_nothing), "strict_skills": False, **knobs(mine)}
            how |= {"must": (before | held | got_now | soon & trees_of(path, [name])) - gone, "given": fixed, "ban": [str(i) for i in sorted(gone)]}
            try:
                search = ts.Search(w, est, aims=want, **how)
            except NoSkill as e:
                plain = aims.Aims(want.said["keep"], want.said["ban"])
                print(f"{name}: {e}, so this stage aims at Full DPS and holds none of your lines")
                search = ts.Search(w, est, aims=plain, **how)
            try:
                got = search.run(mine.minutes * 60)
            except PobError as e:
                sys.exit(f"{name}: {e}" + (". Name every passive the respec gives back, also those that join a keystone to the rest" if soon else ""))
            written = Path(work.name) / f"{len(rows)}.xml"  # each stage goes on top of the one before
            m = ts.prove(search, source, name, got, written)
            source = written
            rows.append({"loadout": name, "points": len(got["tree"]), "budget": search.points, "dps": [round(search.base["dps"]), round(m["dps"])],
                         "ehp": [round(search.base["ehp"]), round(m["ehp"])], "missing": search.shortfall(m, search.first)})
            after = trees[name] = got["tree"]
            travel = {i for i in after if i in search.travel_kind}
            has = {x: search.rooted[x] + sum(search.gives[i][k] for i in (after | search.fixed_sets) - travel if i in search.gives) for k, x in enumerate(ts.ATTRIBUTES)}
            plans.append({"name": name, "travel": travel, "has": has, "needs": {x: m["req_" + x] for x in ts.ATTRIBUTES}, "main": search.main})
            for line in on:
                print(f"{name}: turned on in PoB for both numbers, as the build always meets it or you asked: {line}")
            for line in [*search.aims.told(search.base, m), *search.told_alone(got)]:
                print(f"{name}: {line}")
            if search.given_up:
                print(f"{name}: left out for its few points, {len(search.given_up)} passives of the later tree that no number speaks for: jewel sockets, and what PoB can't judge. --keep \"passive: <name>\" holds one")
            if said := within(search, w.info["context"]["level"], w.view["points"], False):
                print(f"{name}: {said}")
            print(f"{name}: " + ("; ".join(search.compare(m)) or "no other number moved"))
            print(f"{name}: {len(after)} of {search.points} points, DPS {search.base['dps']:,.0f} to {m['dps']:,.0f} ({pct(m['dps'], search.base['dps']):+.0f}%), "
                  f"effective life {pct(m['ehp'], search.base['ehp']):+.0f}%" + (f"; still lacks {rows[-1]['missing']}" if rows[-1]["missing"] else "")
                  + (f"; {len(got['begun'])} of them are on the way to the next cluster" if got["begun"] else ""), flush=True)
    # Each stage picked its attributes by itself; a passive has to give the same in all of them.
    plans.sort(key=lambda p: order.index(p["name"]))
    rows.sort(key=lambda r: order.index(r["loadout"]))
    cuts = [0, *(n for n, p in enumerate(plans) if n and p["name"] in fresh), len(plans)]
    for start, stop in zip(cuts, cuts[1:]):
        picks = ts.shared_picks(plans[start:stop], fixed)
        for plan in plans[start:stop]:
            written = Path(work.name) / f"picks {plan['name'][:20].replace('/', ' ')} {len(list(Path(work.name).iterdir()))}.xml"
            ts.write(source, written, plan["name"], set(), set(), {i: picks[i] for i in plan["travel"]})
            source = written
    with Pob() as pob:
        pob.load(source)
        print("With one attribute for each attribute passive through all stages:")
        for plan, row in zip(plans, rows):
            m = pob.loadout(plan["name"])["base"]
            row["dps"][1], row["ehp"][1] = round(m["dps"]), round(m["ehp"])
            short = {x: m["req_" + x] - m[x] for x in ts.ATTRIBUTES if m["req_" + x] > m[x]}
            print(f"  {plan['name']}: DPS {m['dps']:,.0f}, effective life {m['ehp']:,.0f}" + (f"; SHORT of {short}" if short else ""))
    if a.write:
        shutil.copyfile(source, a.write)
        picture(a, tree_picture.staged([(name, trees.get(name) or trees_of(path, [name])) for name in order]), last=order[-1])
    work.cleanup()
    nodes = tp.load_tree()
    for n, ids in sorted(back.items()):
        had = sorted(ids & (trees.get(order[n - 1]) or trees_of(path, [order[n - 1]])))
        print(f"given back when '{order[n]}' begins: " + (", ".join(f"{nodes[i].get('name')} ({i})" for i in had) or "nothing, no stage before it took them"))
    print("Every stage only adds to the one before" + (f", except one respec into {', '.join(repr(n) for n in order if n in fresh)}" if fresh else "") + (", except for what --respec names" if back else "") + ". "
          + (f"Written to {a.write}. Run tools/build_check.py on it." if a.write else "Nothing was written: use --write copy.xml to keep it."))
    return rows


def search_options(ap: argparse.ArgumentParser) -> None:
    """The options every whole-tree search has (`knobs` reads them)."""
    aims.option(ap)
    ap.add_argument("--also", action="append", metavar="NUMBER=SCORE", help="count another number too: what 1%% more of it is worth in %% of damage, such as move=1 or area=0.25; may repeat. Without it they are only shown. "
                               "Any of: move, area, speed, duration, crit, life, es, armour, evasion, phys_max_hit, stun_threshold, ailment_threshold, mana_unreserved, mana_regen, life_regen, rarity")
    ap.add_argument("--skill", action="append", metavar='"NAME=SCORE"', help="what 1%% more damage of a skill outside Full DPS is worth (default 0.5 for each that has supports and hits hard; 0 leaves it out); may repeat")
    ap.add_argument("--allow", action="append", metavar="TEXT", help="may take passives with these words although PoB may count more than they do in play: damage taken from mana, no mana at all, 'within 2 metres' for a wide skill, knockback on a melee skill; may repeat")
    ap.add_argument("--free-res", action="store_true", help="resistances may fall: only for campaign stages that don't cap them")
    ap.add_argument("--refund", type=float, default=0, metavar="SCORE", help="what giving back one passive the loadout has costs, in %% of damage: for a character in play, so that only refunds that pay are made "
                    "(try 0.5 to 1; its worths a point then hold it too). The loadout has to hold the tree they have now")
    ap.add_argument("--life-floor", type=share, default=0.9, help="the least effective life to end with, as a share of today's: 0.96 or 96%% (default 0.9)")
    ap.add_argument("--life-goal", type=float, default=0, metavar="N", help="effective life to aim for: worth much more until there than past it (a high --ehp-weight has no such end)")
    ap.add_argument("--extra-mana", type=float, default=0, metavar="N", help="mana a second it may count on that PoB doesn't show, such as a flask's (quick_build.py works it out)")
    ap.add_argument("--extra-life", type=float, default=0, metavar="N", help="life a second it may count on that PoB doesn't show, such as a life flask's")
    ap.add_argument("--on", action="append", metavar="SETTING", help="also turn on this PoB setting, by its label; may repeat")
    ap.add_argument("--bolts", action="store_true", help="value extra crossbow bolts as if all hit one enemy; PoB counts one (T-0038 not run)")
    ap.add_argument("--value", action="append", metavar='"EFFECT=SCORE"', help="score for 1%% more of an effect PoB doesn't count, such as "
                    '"Curse Duration=0.2" (1 point is worth 1%% DPS); may repeat')
    ap.add_argument("--reach", type=int, default=7)
    ap.add_argument("--again", action="store_true", help="search although this job already did, on the same build with the same options, without a gain")
    ap.add_argument("--ehp-weight", type=float, default=LIFE_WEIGHT, help="what 1%% more effective life is worth in %% of damage (default %(default)s)")
    ap.add_argument("--seed", type=int, default=1)


def share(text: str) -> float:
    """0.96, 96% or 96: nobody means 96 times."""
    n = float(text.strip().rstrip("%"))
    return n / 100 if text.strip().endswith("%") or n > 5 else n


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("combine"); p.add_argument("out", type=Path)
    p = sub.add_parser("measure"); p.add_argument("build", nargs="+"); p.add_argument("--reach", type=int, default=8)
    p.add_argument("--no-log", action="store_true")
    p = sub.add_parser("rank"); p.add_argument("build"); p.add_argument("--top", type=int, default=20)
    p.add_argument("--reach", type=int, default=10); p.add_argument("--ehp-weight", type=float, default=0.3)
    p = sub.add_parser("check-rank"); p.add_argument("build", nargs="+"); p.add_argument("--top", type=int, default=15)
    p.add_argument("--reach", type=int, default=10); p.add_argument("--ehp-weight", type=float, default=0.3)
    p = sub.add_parser("optimise"); p.add_argument("build")
    p.add_argument("--points", type=int, help="passive points to spend on the main tree (default: as many as it spends now)")
    p.add_argument("--from-nothing", action="store_true", help="build the tree anew; only passives PoB can't judge and jewels with a radius stay")
    p.add_argument("--minutes", type=float, default=5, help="how long the whole command may take; it stops sooner when nothing helps")
    p.add_argument("--free-sockets", action="store_true", help=argparse.SUPPRESS)     # always so now; --keep "item: Jewel <id>" holds one
    fight_average.option(p)
    p.add_argument("--write", metavar="COPY.xml", help="write the build with the new tree here; the build itself is never changed")
    p.add_argument("--shortlist", type=int, default=40)
    p.add_argument("--no-log", action="store_true"); p.add_argument("--out", help="also save the result as JSON")
    p.add_argument("--holdout", action="store_true", help="ignore ledger rows from this same build (benchmarks)")
    p = sub.add_parser("supports"); p.add_argument("build"); p.add_argument("--top", type=int, default=8)
    p.add_argument("--ehp-weight", type=float, default=0.3); p.add_argument("--lineage", action="store_true", help="try lineage supports too")
    fight_average.option(p)
    aims.option(p)
    p = sub.add_parser("stages"); p.add_argument("build")
    p.add_argument("--stage", action="append", metavar="LOADOUT", help="a loadout that is a stage; may repeat (default: every one with a level in its name)")
    p.add_argument("--respec-at", metavar="LOADOUT", help="this stage may start from a whole new tree: the one full respec a campaign may have")
    p.add_argument("--respec", action="append", metavar="LEVEL[=PASSIVE,PASSIVE]", help="passives kept only until this level, by name or id; may repeat. A level alone lets that stage have any other tree")
    p.add_argument("--minutes", type=float, default=1, help="for each stage")
    p.add_argument("--cut-from", metavar="LOADOUT", help="this stage is finished: its tree stays, and each stage before it is that tree less its weakest branches, with all the points its level gives (or --points)")
    p.add_argument("--best-at", metavar="LOADOUT", help="this stage gets the best tree, the ones before it a part of that and the ones after it more: "
                   "one in the middle of a campaign often serves all stages better than the last")
    p.add_argument("--points", metavar="N,N,...", help="passive points of every stage, first to last (default: as many as each spends now)")
    p.add_argument("--at", nargs=2, action="append", metavar=("LOADOUT", "OPTIONS"), help="options of one stage on top of the shared ones, in quotes: a goal, --hold, --on, --points N, --keep tree ...; may repeat")
    p.add_argument("--from-nothing", action="store_true", help="build the last stage's tree anew too; without it that one starts from its own")
    p.add_argument("--write", metavar="COPY.xml")
    for name in ("optimise", "stages"):
        search_options(sub.choices[name])
        sub.choices[name].add_argument("--no-picture", action="store_true", help="don't draw the tree beside the file --write names")
    for name in ("measure", "rank", "check-rank", "optimise", "supports"):
        sub.choices[name].add_argument("--loadout", help="the loadout to work on, by its name in PoB")
        sub.choices[name].add_argument("--level", type=int, help="character level, when the loadout's name gives none")
    a = ap.parse_args()
    if a.cmd in ("optimise", "stages", "supports"):
        job_guide.say("build", "make")
    if getattr(a, "average", None):
        return fight_average.again(main, a)
    if a.cmd == "combine":
        rows = combine(read_ledger())
        a.out.write_text("".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows), encoding="utf-8", newline="\n")
        print(f"{len(rows)} rows in {a.out}")
        return 0
    if a.cmd in ("optimise", "stages"):
        import toolkit
        if a.cmd == "optimise":
            job_guide.by_turns("tree", Path(a.build))
        toolkit.turn(f"tree_weights.py {a.cmd} {a.build}")
    try:
        if a.cmd == "stages":
            cmd_stages(build_file(a.build), a)
            return 0
        if a.cmd in ("optimise", "supports"):
            path = build_file(a.build)
            with Pob() as pob:
                open_loadout(pob, path, a.loadout, a.level)
            (cmd_optimise if a.cmd == "optimise" else cmd_supports)(path, a)
            return 0
        with Pob() as pob:
            if a.cmd == "measure":
                for b in a.build:
                    pob.evals = 0
                    cmd_measure(pob, build_file(b), a.reach, not a.no_log, a.loadout)
            elif a.cmd == "rank":
                cmd_rank(pob, build_file(a.build), a.top, a.reach, a.ehp_weight, a.loadout)
            elif a.cmd == "check-rank":
                for b in a.build:
                    cmd_check_rank(pob, build_file(b), a.reach, a.top, a.ehp_weight, a.loadout)
    except (PobError, BadFormula) as e:
        sys.exit(str(e))
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
