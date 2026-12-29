"""Invents craft routes from the game's rules, the weights and saved prices, for tools/craft.py. It reads no list of crafts and no notes.

1. What sells: every modifier the base can roll is put on good saved listings, and what that does to the price says which lines are worth something.
2. Every way: from every kind of start on sale, the engine (projects/craft-planner/finder.js) tries every orb, omen, essence, bone and forgemark at every point.
3. The plan: at each point the best of going on, changing course or selling as it stands. What a miss still brings or can become counts in every step before it.
4. The check: the plan is played on fresh dice with real items. Prices are first learned from half of the listings. The other half, which the plan has never seen,
   judges it. Without this a search always promises too much: it picks what luck priced too high.

Nothing is assumed to be owned. Not a command. Stdlib only.
"""
from __future__ import annotations

import json
import math
import re
import statistics
import subprocess
import time
from collections import Counter, defaultdict

import craft_market as market
import listings
import metrics
import mods
import paths

ENGINE = mods.ROOT / "projects/craft-planner/finder.js"
WORTH = 1.35       # a line that makes the item less than this many times dearer is called junk
STEP = 2.0         # lines of one kind whose effect differs by less than this count as the same
NAMED = 4          # so many kinds of line a side are told apart; other good ones count by how good they are
RUNE = "Greater Iron Rune"   # what a finished weapon or armour gets in its sockets
LEARN = 14         # rounds of playing the plan and correcting the prices and odds of the places it really comes to
TRIES = 100        # plays of each start a round
GROW = 4           # rounds after which new places are looked at too
DOUBT = 0.35       # how far a price from one example is lowered; from n examples by this over the root of n. A plan picks what looks dear, so what few examples show is mostly luck
PLAIN = 8          # examples an old price of a place is worth beside those a round brings


class Engine:
    def __init__(self):
        self.run = subprocess.Popen(["node", "--max-old-space-size=4000", str(ENGINE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")

    def __call__(self, do: str, **task):
        self.run.stdin.write(json.dumps({"do": do, **task}) + "\n")
        self.run.stdin.flush()
        answer = json.loads(self.run.stdout.readline() or '{"failed": "the engine stopped"}')
        if "failed" in answer:
            raise RuntimeError(f"finder.js, {do}: {answer['failed']}")
        return answer["ok"]

    def look(self, items: list[dict]) -> list[dict]:
        return self("look", items=items)


def worthwhile(engine: Engine, pricer: market.Pricer, base: str, rows: list[dict], pool: list[dict], level: int) -> dict:
    """Which of the pool's modifiers matter: {"classes": {modifier: class}, "names": {class: words}}. Each one is put on up to six good listings in place of
    their worst line on that side, or of the line of the same kind."""
    good = sorted((r for r in rows if r["base"] == base and not r["corrupted"]), key=lambda r: -r["div"])
    good = good[: max(6, len(good) // 4)]
    good = good[:: max(1, len(good) // 6)][:6]
    texts: dict[tuple[str, str], dict] = {}
    for m in pool:
        if m["level"] <= level:
            texts.setdefault((m["side"], m["text"]), m)
    kinds = defaultdict(list)
    for (side, text), m in texts.items():
        kinds[side, m["family"]].append(text)
    same = {(side, market.shape(text)): m["family"] for (side, text), m in texts.items()}
    asked, tags = [], []
    price = lambda shown: pricer.models[0].estimate(market.as_item(base, shown)) if shown["lines"] else 0.0  # noqa: E731
    for n, r in enumerate(good):
        own = market.lines(r)
        left = [price(s) for s in engine.look([{"rarity": "rare", "lines": own[:k] + own[k + 1:]} for k in range(len(own))])]
        for (side, family), found in kinds.items():
            mine = [k for k, x in enumerate(own) if x["side"] == side]
            out = next((k for k in mine if same.get((side, mods.shape(own[k]["text"]))) == family), max(mine, key=left.__getitem__) if len(mine) == 3 else None)
            rest = [x for k, x in enumerate(own) if k != out]
            for text in (None, *found):
                asked.append({"rarity": "rare", "lines": rest + ([{"text": market.middle(text), "side": side}] if text else [])})
                tags.append((n, side, family, text))
    prices = [price(s) for s in engine.look(asked)]
    bare = {t[:3]: p for t, p in zip(tags, prices) if t[3] is None}
    effect = defaultdict(list)
    for t, p in zip(tags, prices):
        if t[3] is not None and bare[t[:3]]:
            effect[t[1], t[3]].append(math.log(p / bare[t[:3]]))
    effect = {k: math.exp(statistics.median(v)) for k, v in effect.items()}
    best = {k: max(effect.get((k[0], t), 1) for t in found) for k, found in kinds.items()}
    named = {}
    for side in ("prefix", "suffix"):
        top = sorted((k for k in best if k[0] == side and best[k] >= WORTH), key=lambda k: -best[k])[:NAMED]
        named |= {k: f"{side[0].upper()}{n}" for n, k in enumerate(top)}
    classes, names = {}, {}
    for m in sorted(pool, key=lambda m: m["level"]):
        times = effect.get((m["side"], m["text"]), 1)
        if times >= WORTH:
            size = int(math.log(times) / math.log(STEP))
            code = named.get((m["side"], m["family"]), "v") + str(size)
            classes[f"{m['id']}/{m['src']}"] = code
            names.setdefault(code, m["text"].replace("\n", " / ") + " or better" if code[0] != "v" else "another good line")
    return {"classes": classes, "names": names, "effect": {k: round(v, 2) for k, v in effect.items() if v >= WORTH}}


def words(shown: dict) -> str:
    """A place in words: its good lines, and how much else is on it."""
    good, junk = [], Counter()
    for text, side, _, locked, code in shown["lines"]:
        mark = " (locked)" if locked else ""
        if code != "x":
            good.append(text.replace("\n", " / ") + mark)
        else:
            junk[side] += 1
    room = {"normal": 0, "magic": 1, "rare": 3}[shown["rarity"]]
    sides = Counter(line[1] for line in shown["lines"])
    free = [f"{room - sides[s]} open {s}{'es' if room - sides[s] > 1 else ''}" for s in ("prefix", "suffix") if room > sides[s]]
    return "; ".join(filter(None, [", ".join(good) or "nothing good", f"{sum(junk.values())} other line{'s' if sum(junk.values()) > 1 else ''}" if junk else "", " and ".join(free),
                                   "" if shown["ready"] else "a bone's line to reveal"]))


class Finder:
    """Everything loaded for one base. say: gets a line of progress."""

    def __init__(self, base: str, level: int = 82, say=lambda text: None, honest: bool = True):
        self.base, self.level, self.say, self.clock = base, level, say, time.time()
        self.pool = listings.bases().get(base) or ""
        self.sim = paths.private("crafting", "sim")
        index = json.loads((self.sim / "index.json").read_text(encoding="utf-8"))
        self.kind = next((b["kind"] for b in index["bases"] if b["name"] == base), None)
        if not self.kind:
            raise SystemExit(f"{base} isn't a base this finder knows")
        self.lines = json.loads((self.sim / f"{self.pool}.json").read_text(encoding="utf-8"))["mods"]
        self.rows = market.saved(self.pool)
        self.own = sum(r["base"] == base for r in self.rows)
        if self.own < 12:
            raise SystemExit(f"only {self.own} saved listings of {base}: too few to price what comes out. Save one search for it first (governance/jobs/price.md)")
        self.priced_at = max(r["time"] for r in self.rows)
        self.cost, self.cost_at = index["prices"]["div"], index["prices"]["at"]
        gold = market.gold()
        self.cost = {n: p + gold.get(n, 0) for n, p in self.cost.items()}
        with metrics.step("what sales bring"):
            sales = market.own_sales(self.pool)
            self.sales, self.sales_made = market.brings(self.rows, sales), sales
        self.share = self.sales["share"]
        # A buyer who paid is better evidence than an ask: each sale counts as a listing at the ask it stands for.
        self.sold = {str(r["id"]) for r in sales}
        self.known = self.rows + [{**r, "div": r["div"] / self.share} for r in sales]
        self.engine = Engine()
        self.open({})
        self.learn = market.half(self.known, 0, 1) if honest else self.known
        with metrics.step("which lines are worth something"):
            self.found = worthwhile(self.engine, market.Pricer(base, self.learn), base, self.learn, self.lines, level)
        self.open(self.found["classes"])
        self.prices, self.judge = market.Pool(base, self.learn, True), market.Pool(base, market.half(self.known, 1, 1) if honest else self.known, market=self.known)
        self.note(f"{self.own} listings of {base}, {len(self.rows)} of its slot; {self.sales['sales']} own sales bring {self.share:.2f} of the price; lines that count: "
                  + ", ".join(dict.fromkeys(n for c, n in self.found["names"].items() if c[0] != "v")))

    def note(self, text: str) -> None:
        self.say(f"[{time.time() - self.clock:4.0f} s] {text}")

    def open(self, classes: dict) -> None:
        runes = 0 if self.kind in ("Amulet", "Ring", "Belt", "Quiver", "Jewel") else 2
        self.engine("open", sim=str(self.sim), base=self.base, cost=self.cost, classes=classes, ilvl=self.level, finish=[RUNE] * runes)

    def value(self, pool: market.Pool, shown: list[dict]) -> list[float]:
        return [p * self.share for p, _ in pool(shown)]

    def look_around(self, starts: list[dict], places: int, dear: float = 0.0, keep: int = 4) -> list[int]:
        """Explore from these starts, solve, play, correct the prices and odds, and again. Returns the starts that promise most, best first."""
        self.starts, prior = starts, defaultdict(list)
        with metrics.step("explore"):
            seen = self.engine("explore", starts=starts, most=places, seconds=25)
        self.keys, best = seen["from"], []
        real: dict[str, list[float]] = defaultdict(list)

        def learn(items: list[dict]) -> None:
            for s, v in zip(items, self.value(self.prices, items)):
                prior[s["key"]].append(v)
        learn(seen["items"])
        self.note(f"{seen['opened']} places looked at, {seen['places']} seen")
        tried: dict[int, list[tuple[float, int, float]]] = defaultdict(list)   # start: (what its plays made, plan, what that plan promised)
        for turn in range(LEARN):
            self.sell = {}
            for k, v in prior.items():
                r, few = real.get(k, []), min(len(v), PLAIN)
                self.sell[k] = (statistics.fmean(v) * few + sum(r)) / (few + len(r)) * (1 - DOUBT / math.sqrt(few + len(r)))
            for k, s in zip(self.keys, starts):   # nobody pays more for an item than what one like it is for sale at
                self.sell[k] = min(self.sell[k], s["cost"] * self.share)
            with metrics.step("solve"):
                solved = self.engine("solve", sell=self.sell, starts=self.keys, dear=dear)
            worth = solved["worth"]
            best = sorted(range(len(starts)), key=lambda i: starts[i]["cost"] - worth[self.keys[i]])
            with metrics.step("play and learn"):
                for i in dict.fromkeys(best[:keep] + sorted(tried, key=lambda i: -max(tried[i])[0])[:1]):
                    out = self.engine("play", start=starts[i], tries=TRIES, seed=100 + turn, learn=True)["out"]
                    values = self.value(self.prices, out)
                    for s, v in zip(out, values):
                        real[s["key"]].append(v)
                    tried[i].append((statistics.fmean(v - o["spent"] for v, o in zip(values, out)) - starts[i]["cost"], solved["plan"], worth[self.keys[i]]))
            if turn < GROW:
                learn(self.engine("grow", most=places // 6, seconds=5)["items"])
        # Of each start's plans, the one that made most in play. Its few plays flatter it, so it is judged on fresh dice later.
        self.plans = {i: max(found) for i, found in tried.items()}
        best = sorted(self.plans, key=lambda i: -self.plans[i][0])
        self.note("best starts: " + "; ".join(f"{self.plans[i][0]:+.1f}" for i in best[:keep]))
        return best

    def judged(self, i: int, tries: int = 1500, bank: float = math.inf) -> dict:
        """The plan from one start, played on fresh dice and priced by the listings it never saw, or by those it learned from when they say less."""
        s = self.starts[i]
        with metrics.step("play on fresh dice"):
            played = self.engine("play", start=s, plan=self.plans[i][1], tries=tries, seed=9, budget=min(bank - s["cost"], 1e9))
            out = played["out"]
            priced = min((pool(out) for pool in (self.judge, self.prices)), key=lambda found: sum(p for p, _ in found))   # the half that says less counts
        brings = [self.share * p for p, _ in priced]
        net = sorted(b - o["spent"] - s["cost"] for b, o in zip(brings, out))
        spent, n = sorted(o["spent"] + s["cost"] for o in out), len(out)
        backed = sum(b for b, (_, cap) in zip(brings, priced) if cap) / (sum(brings) or 1)
        mean = statistics.fmean(net)
        return {"start": s, "promised": self.plans[i][2] - s["cost"], "profit": mean, "error": statistics.stdev(net) / n ** 0.5, "typical": net[n // 2], "loses": sum(x < 0 for x in net) / n,
                "spent": statistics.fmean(spent), "spent_bad": spent[int(0.9 * n)], "spent_worst": spent[-1], "lost_bad": net[n // 10], "brings": statistics.fmean(brings), "uses": statistics.fmean(o["uses"] for o in out),
                "backed": backed, "ends": dict(Counter(o["end"] for o in out)), "used": {k: v / n for k, v in played["used"].items()},
                "top": [{"brings": b, "lines": [x[0] for x in o["lines"]], "dps": o["dps"][1], "def": o["def"]} for b, o in sorted(zip(brings, out), key=lambda x: -x[0])[:5]]}

    def plan(self, i: int, least: float = 0.01) -> list[dict]:
        """The places of a plan, most met first, each with what to do, what it is worth and where it leads."""
        out, paid = self.engine("plan", start=self.starts[i], plan=self.plans[i][1], least=least), self.starts[i]["cost"]
        for p in out:
            p["sells"], p["looks"] = self.sell.get(p["key"], 0.0), words(p["item"])
            p.setdefault("worth", p["sells"])   # met only after the plan was made
            p["role"] = "go on" if p["do"] else "sell" if p["sells"] >= paid else "salvage"
        first = out[0]["key"] if out else ""
        return sorted(out, key=lambda p: (p["key"] != first, -p["met"]))

    def close(self) -> None:
        self.engine.run.kill()
        for p in (self.prices, self.judge):
            p.pool.shutdown(cancel_futures=True)


def find(base: str, level: int = 82, bank: float = 1000.0, places: int = 1500, keep: int = 4, dears: tuple[float, ...] = (0.0,), say=print) -> tuple[Finder, list[dict]]:
    """The best plans for a base, judged, best first."""
    f = Finder(base, level, say)
    starts, done = market.starts(f.engine.look, f.rows, base, bank), []
    f.note(f"{len(starts)} kinds of start on sale up to {bank:g} divines")
    for dear in dears:
        for i in f.look_around(starts, places, dear, keep)[:keep]:
            r = f.judged(i, bank=bank)
            done.append(r | {"plan": f.plan(i), "dear": dear})
            f.note(f"{r['profit']:+.2f} a try (promised {r['promised']:+.2f}), loses {r['loses']:.0%}, spends {r['spent']:.2f}, 1 in 10 over {r['spent_bad']:.1f}: {words(f.engine.look([starts[i]])[0])}")
    return f, sorted(done, key=lambda r: -r["profit"])
