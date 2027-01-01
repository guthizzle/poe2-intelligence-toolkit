#!/usr/bin/env python3
"""Which reserving skills a build can pay for, and with what: every mix of the ones you want with every source of Spirit, ranked.

  python tools/spirit_setups.py build.xml --loadout "Full juice (lvl 95)" --want "Herald of Ash, Magnified Area II" --want "Despair in Blasphemy"
  python tools/spirit_setups.py build.xml --loadout "..." --curses --buffs --drop "Berserk" -o new.xml

--want       a reserving skill with its supports, a curse "in Blasphemy", or anything in try_out.py's words ("item: Jewel 123 = ..."); may repeat
--curses     every curse, in Blasphemy;   --buffs   every reserving gem the class can hold. Of many, those that do most alone go on
--drop       a skill worn now that may go to make room; may repeat

First the sources, each measured with everything wanted switched on: a Spirit or reservation line in the place of each modifier of a rare
(also desecrated ones), corruptions, runes, uniques, the anointment, and passives up to five away, paid with the passives that do least. For each the
Spirit it frees and what it costs in damage and effective life. Then the setups: which of the wanted skills together, paid by which
sources, measured whole in PoB beside the build as it is. A setup breaks nothing the build keeps (tools/upgrades.py has the rules).

-o writes the best setup, --pick N the Nth. --keep, --ban, --goal, --hold (tools/aims.py) and --average work as in every search.
PoB's numbers: a curse or aura it doesn't count shows no gain. One that nothing fits is listed with the Spirit it lacks.
"""
from __future__ import annotations

import argparse
import itertools
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fight_average  # noqa: E402
import gear_search as gs  # noqa: E402
import make_build  # noqa: E402
import obtainable  # noqa: E402
import quick_build  # noqa: E402
import tree_path  # noqa: E402
import try_out  # noqa: E402
import upgrades as up  # noqa: E402
from pob_headless import PobError  # noqa: E402

GIVES = re.compile(r"(?:to|increased|to Maximum) Spirit\b(?! Reservation)|increased (?:Spirit )?Reservation Efficiency", re.I)
TOGETHER = 6      # wanted and droppable things that are tried in every mix
SOURCES = 14      # sources that setups are paid with
AT_ONCE = 4       # sources in one setup
SETS = 12         # mixes that are paid for and measured
PAID = 6          # ways to pay that are measured for each mix, in up to ROUNDS rounds
ROUNDS = 3


def wanted(text: str) -> str:
    """A --want as try_out.py's words."""
    if re.match(rf"(?:{'|'.join(try_out.KINDS)}):", text):
        return text
    skill, meta = try_out.parted(text, " in ")
    return f"socket: {skill} in {meta}" if meta and "," not in text else f"skill: +{text}"


def curses() -> list[str]:
    tags = {n: obtainable.gem_index()[n.lower()]["tags"].split(", ") for n in obtainable.allowed("skills")}
    return [f"socket: {n} in Blasphemy" for n, t in tags.items() if "Curse" in t and "AoE" in t]


def buffs(plan: dict) -> list[str]:
    have = {s for g in plan["loadouts"][0]["skills"] for s in try_out.skills_in(g)}
    return [f"skill: +{n}" for n in obtainable.allowed("skills") if quick_build.is_buff(n) and n.lower() not in have and obtainable.gem_index()[n.lower()]["source"] == "gem"]


def plainly(text: str) -> str:
    text = re.sub(r"; level: .+ = (\d+)$", r" at level \1, the most its attributes allow", text)
    return re.sub(r"^(?:socket: |skill: \+?)", "", text) if not text.startswith("skill: -") else "without " + text[8:]


def short_of(m: dict, was: dict) -> bool:
    """Whether an attribute falls short of what gear and gems ask, more than it did."""
    return any(m[a] < m["req_" + a] and m[a] - m["req_" + a] < was[a] - was["req_" + a] for a in up.ATTRS.values())


def turns_mend(u: up.Upgrades, m: dict) -> bool:
    """Whether turning attribute passives alone gives every attribute that is short: then the gem keeps its level."""
    step = u.level_out(m)
    to = [b for _, b in step.attributes] if step else []
    return all(m[k] + 5 * to.count(a) >= m["req_" + k] for a, k in up.ATTRS.items())


def lowered(text: str, try_it, was: dict):
    """(a wanted gem at the highest level whose attributes the build has, its variant as try_it gives it); None when level 1 asks too much as well, or it is no gem to add."""
    found = re.match(r"(?:skill: \+|socket: )([^,;]+?)(?= in |,|$)", text)
    low, high, best = 1, 19, None
    while found and low <= high:
        n = (low + high + 1) // 2
        got = try_it([f"{text}; level: {found[1]} = {n}"])
        if got and not short_of(got[2], was):
            low, best = n + 1, got
        else:
            high = n - 1
    return best


class Source:
    """One way to get Spirit: the change, the Spirit it frees, and what it does to the build otherwise."""

    def __init__(self, found: up.Found, was: dict):
        self.step, self.found = found.steps[0], found
        self.spirit = found.m["spirit_unreserved"] - was["spirit_unreserved"]
        self.cost = max(0.0, -found.worth)

    @property
    def each(self) -> float:
        return self.cost / self.spirit


def sources(u: up.Upgrades) -> list[Source]:
    """Every single change that frees Spirit on the build u has open, cheapest for its Spirit first. One that breaks something else isn't there."""
    u.gear = gs.Rares(u.a.ilvl, u.gear.turned, desecrated=True)
    steps = [s for s in u.anoints() if GIVES.search("\n".join(notable(s.name)))]
    steps += [s for s in u.unique_steps() if any(GIVES.search(up.plain(x)) for raw in s.items.values() for x in raw.split("\n"))]
    steps += u.passives(GIVES)
    if any("empty Charm slot" in t for t in u.raw.values()):
        steps += [up.Step("charm", s, f"{s}: left empty, which the line on empty Charm slots pays for", {s: ""}) for s, t in u.raw.items() if s.startswith("Charm") and t]
    for slot in u.open:
        if u.fixed(slot):
            continue
        steps += [s for s in u.enchants(slot) if GIVES.search(s.says)]
        steps += [s for s in u.rune_steps(slot) if any("{rune}" in x and GIVES.search(x) for x in s.items[slot].split("\n"))]
        if u.is_rare(slot):
            mods = [m for m in u.gear.families.get(u.pool(slot) or "", []) if GIVES.search(m["text"])]
            steps += u.swaps(slot, mods)
    guarded = {s for s in u.uncounted()}
    got = [Source(f, u.was) for f in u.measure([[s] for s in steps if s.kind != "unique" or not set(s.items) & guarded]) if not f.breaks]
    return sorted((x for x in got if x.spirit > 0.5), key=lambda x: (x.each, -x.spirit))


def notable(name: str) -> list[str]:
    nodes = make_build.tree_data()["nodes"]
    return next((tree_path.stats(n) for n in nodes.values() if isinstance(n, dict) and n.get("name") == name), [])


def few(found: list[Source], per: int = 2) -> list[Source]:
    """The best sources of each place: the cheapest for its Spirit, and the one that frees most."""
    out: list[Source] = []
    places: dict[tuple, list[Source]] = {}
    for x in found:
        places.setdefault((x.step.kind, x.step.name if x.step.kind == "passive" else x.step.slot), []).append(x)
    for rows in places.values():
        best = rows[:per]
        out += best + [x for x in [max(rows, key=lambda x: x.spirit)] if x not in best]
    return sorted(out, key=lambda x: x.each)[:SOURCES]


def ways_to_pay(found: list[Source], need: float) -> list[tuple[Source, ...]]:
    """Mixes of sources that free this much Spirit, the cheapest first, none with a source it could do without."""
    out = []
    for n in range(1, AT_ONCE + 1):
        for mix in itertools.combinations(found, n):
            total = sum(x.spirit for x in mix)
            if total < need - 0.01 or any(total - x.spirit >= need - 0.01 for x in mix) or any(a.step.clashes(b.step) for a, b in itertools.combinations(mix, 2)):
                continue
            out.append(mix)
    return sorted(out, key=lambda mix: sum(x.cost for x in mix))


class Setup:
    def __init__(self, picks: list[str], plan: dict, m: dict, steps: list[up.Step], was: dict, need: dict):
        self.picks, self.plan, self.m, self.steps, self.worth = picks, plan, m, steps, up.worth(m, was)
        self.breaks = up.broken(m, was, need)


def rank_spirit_setups(build: Path, loadout: str | None, want: list[str], drop: list[str] = (), also_curses: bool = False, also_buffs: bool = False, options: argparse.Namespace | None = None) -> dict:
    """{"was": numbers now, "sources": [Source], "setups": [Setup] best first, "short": [(what, Spirit it lacks)], "broken", "cant": notes}.
    want and drop as on the command line."""
    a = options or up.settled(up.parser().parse_args([str(build)]))
    plan = try_out.one_loadout(build, loadout)
    title = plan["loadouts"][0]["name"]
    toggles = [wanted(w) for w in want] + [f"skill: -{d}" for d in drop]
    more = [t for t in (curses() if also_curses else []) + (buffs(plan) if also_buffs else []) if t not in toggles]
    out: dict = {"cant": []}
    with tempfile.TemporaryDirectory() as tmp:
        first = Path(tmp) / "as-it-is.xml"
        make_build.make(plan, first)
        u = up.Upgrades(first, title, a)
        try:
            was, need = u.was, u.need
            crew = u.w

            def tried(texts: list[str]) -> tuple[list[str], dict, dict] | None:
                pob = crew.free.get()
                try:
                    changed, m = try_out.tried(pob, {**plan, "lost": []}, "; ".join(texts), tmp) if texts else (plan, was)
                    return texts, changed, u.seen([m])[0]
                except try_out.CANT as e:
                    if len(texts) == 1:
                        out["cant"].append(f"{plainly(texts[0])}: {e}")
                    return None
                finally:
                    crew.free.put(pob)

            alone = [r for r in crew.pool.map(tried, [[t] for t in toggles + more]) if r]
            for i, r in enumerate(alone):
                if r[0][0] in toggles and short_of(r[2], was) and not turns_mend(u, r[2]) and (less := lowered(r[0][0], tried, was)):
                    toggles[toggles.index(r[0][0])], alone[i] = less[0][0], less
            usable = [r[0][0] for r in alone if r[0][0] in toggles]
            gains = sorted((r for r in alone if r[0][0] in more and up.worth(r[2], was) > up.WORTH), key=lambda r: -up.worth(r[2], was))
            usable = [*usable, *(r[0][0] for r in gains[:max(0, TOGETHER - len(usable))])]
            if len(usable) > TOGETHER:
                raise make_build.BadPlan(f"{len(usable)} wanted and droppable skills are too many to mix; {TOGETHER} at most")
            if not usable:
                return {**out, "was": was, "sources": [], "setups": [], "short": []}
            mixes = [r for r in crew.pool.map(tried, [list(c) for n in range(1, len(usable) + 1) for c in itertools.combinations(usable, n)]) if r]

            def opened(of: dict) -> up.Upgrades:
                """u with this plan open in every PoB instead."""
                file = Path(tmp) / f"mix-{id(of)}.xml"
                make_build.make({k: v for k, v in of.items() if k not in try_out.OWN}, file)

                def load(pob):
                    pob.load(file)
                    return pob.loadout(title)["base"]
                crew.base = list(crew.pool.map(load, crew.pobs))[0]
                crew.watch(u.aims.skills)
                u.build, u.first, u.was, u.pob = file, crew.base, u.seen([crew.base])[0], crew.pobs[0]
                return u

            _, richest, _ = max(mixes, key=lambda r: (-r[2]["spirit_unreserved"], len(r[0])))
            found = sources(opened(richest))
            use, rows, floor = few(found), [], min(0, was["spirit_unreserved"])
            pay = {id(r): ways_to_pay(use, -r[2]["spirit_unreserved"]) if r[2]["spirit_unreserved"] < floor else [()] for r in mixes}
            out["short"] = [(", ".join(map(plainly, r[0])), -r[2]["spirit_unreserved"]) for r in mixes if not pay[id(r)]]
            hope = sorted((r for r in mixes if pay[id(r)]), key=lambda r: -(up.worth(r[2], was) - sum(x.cost for x in pay[id(r)][0])))[:SETS]
            for texts, changed, m in hope:
                v, lack = opened(changed), -m["spirit_unreserved"]
                for _ in range(ROUNDS):   # reservation efficiency is worth less on a build that reserves less
                    tries = [[x.step for x in p] for p in (ways_to_pay(use, lack)[:PAID] if m["spirit_unreserved"] < floor else [()])]
                    got = [f for f in v.tried(tries) if f]
                    # a curse gem or a better base may ask for an attribute: passives that have it to spare are turned
                    turn = [[*f.steps, step] for f in got if (step := v.level_out(f.m))]
                    now = [Setup(texts, changed, f.m, f.steps, was, need) for f in [*got, *(f for f in v.tried(turn) if f)]]
                    rows += now
                    if not now or any(not s.breaks for s in now) or (most := max(s.m["spirit_unreserved"] for s in now)) >= floor:
                        break
                    lack += max(1.0, -most)
            out["broken"] = [s for s in rows if s.breaks]
            best: dict[tuple, Setup] = {}
            for s in sorted((s for s in rows if not s.breaks), key=lambda s: -s.worth):
                best.setdefault(tuple(s.picks), s)
            u.build = first
            return {**out, "was": was, "sources": found, "setups": list(best.values()), "price": u.price}
        finally:
            u.w.close()


def write(setup: Setup, out: Path) -> None:
    plan = {k: v for k, v in setup.plan.items() if k not in try_out.OWN}
    up.put_in(plan["loadouts"][0], setup.steps, {})
    make_build.make(plan, out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("build", type=Path)
    ap.add_argument("--loadout")
    ap.add_argument("--want", action="append", default=[], metavar="SKILL")
    ap.add_argument("--drop", action="append", default=[], metavar="SKILL")
    ap.add_argument("--curses", action="store_true")
    ap.add_argument("--buffs", action="store_true")
    ap.add_argument("--show", type=int, default=8)
    ap.add_argument("--pick", type=int, default=1, help="with -o: which setup of the list")
    ap.add_argument("-o", "--out", type=Path, help="save the build with that setup (this loadout alone)")
    up.aims.option(ap)
    fight_average.option(ap)
    a = ap.parse_args()
    if a.average:
        return fight_average.again(main, a)
    if not (a.want or a.curses or a.buffs):
        ap.error("say what the Spirit is for: --want, --curses or --buffs")
    if a.out and a.out.exists():
        print(f"{a.out} exists already: this never writes over a build", file=sys.stderr)
        return 2
    options = up.settled(up.parser().parse_args([str(a.build)]))
    for k in ("keep", "ban", "goal", "hold", "aims"):
        setattr(options, k, getattr(a, k))
    try:
        got = rank_spirit_setups(a.build, a.loadout, a.want, a.drop, a.curses, a.buffs, options)
    except (make_build.BadPlan, up.aims.BadFormula, PobError, OSError) as e:
        print(e, file=sys.stderr)
        return 1
    was, price = got["was"], got.get("price")
    print(f"as it is: {was['dps']:,.0f} Full DPS, {was['ehp']:,.0f} effective life, {was['spirit_unreserved']:.0f} Spirit free of {was['spirit']:.0f}")
    for line in got["cant"]:
        print(f"  can't: {line}")
    print("\nSources of Spirit, cheapest for what they free (measured with everything wanted on):")
    for x in few(got["sources"]):
        m = x.found.m
        print(f"  {x.spirit:+4.0f}  {100 * (m['dps'] / max(x.found.was['dps'], 1e-9) - 1):+5.1f}% damage {100 * (m['ehp'] / x.found.was['ehp'] - 1):+5.1f}% life  {x.step.slot}: {x.step.says}" + (f". Price: {price(x.step)}" if x.step.kind != "rare" else ""))
    if not got["sources"]:
        print("  none that breaks nothing else")
    print("\nSetups, best first:")
    for n, s in enumerate(got["setups"][:a.show], 1):
        print(f"{n:3}. {', '.join(map(plainly, s.picks))}: {up.percent(s.m['dps'], was['dps'])} damage, {up.percent(s.m['ehp'], was['ehp'])} effective life, {s.m['spirit_unreserved']:.0f} Spirit left"
              + ("" if s.worth > up.WORTH else " (no better than now)"))
        for step in s.steps:
            print(f"     {'with' if step.kind == 'attributes' else 'paid with'} {step.slot}: {step.says}. Price: {price(step)}")
    if not got["setups"]:
        print("  none")
    seen = {tuple(s.picks) for s in got["setups"]}
    for s in sorted(got.get("broken", []), key=lambda s: (len(s.breaks), -s.worth)):
        if tuple(s.picks) not in seen and len(seen) < len(got["setups"]) + 3:
            seen.add(tuple(s.picks))
            print(f"  {', '.join(map(plainly, s.picks))} can be paid, but would leave the build with {', '.join(s.breaks)}")
    for what, lack in got["short"][:5]:
        print(f"  nothing here frees the {lack:.0f} Spirit for {what}")
    if a.out:
        if not 1 <= a.pick <= len(got["setups"]):
            print("nothing written: there is no such setup", file=sys.stderr)
            return 1
        write(got["setups"][a.pick - 1], a.out)
        print(f"Wrote setup {a.pick} to {a.out}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
