"""Build data/ladder/<date>/ from a raw poe.ninja meta snapshot (jsonl).

Usage: python tools/ladder_build.py research/raw/<date>_poeninja-meta.jsonl [--since research/raw/<older>_poeninja-meta.jsonl]

--since also writes changes.md: what gained and lost share since the older snapshot of the same league.

Each jsonl line is one summarised poe.ninja builds search (see the raw .md
entry and decision 0008): {"params": {...}, "total": N, "dims": {dim:
[[name, count], ...]}, "rows": {...}, "dpsSkills": [[name, n], ...]}.
Counts are characters, so share = count / total of that search.
Stdlib only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def pct(c: int, t: int) -> str:
    if not t:
        return "-"
    v = 100 * c / t
    return f"{v:.0f}%" if v >= 1 else f"{v:.1f}%"


def fmt(n) -> str:
    if n is None:
        return "-"
    n = float(n)
    for div, suf in ((1e6, "M"), (1e3, "k")):
        if abs(n) >= div:
            return f"{n / div:.1f}{suf}".replace(".0", "")
    return f"{n:.0f}"


def q(r: dict, key: str) -> str:
    v = (r.get("rows") or {}).get(key)
    return " / ".join(fmt(x) for x in v) if v else "-"


def top(r: dict, dim: str, n: int, skip: set[str] | None = None) -> str:
    t = r["total"]
    items = [(a, c) for a, c in r["dims"].get(dim, [])
             if (not skip or a not in skip) and not (dim == "items" and a.startswith(("Rare ", "Magic ")))][:n]
    return ", ".join(f"{a} {pct(c, t)}" for a, c in items) or "-"


def table(r: dict, dim: str, n: int, head: str) -> list[str]:
    t = r["total"]
    out = [f"| {head} | Characters | Share |", "|---|---|---|"]
    rows = [(a, c) for a, c in r["dims"].get(dim, [])
            if not (dim == "items" and a.startswith(("Rare ", "Magic ", "Normal ")))]
    for a, c in rows[:n]:
        out.append(f"| {a} | {c} | {pct(c, t)} |")
    return out


def front(id_: str, title: str, summary: str, date: str, version: str) -> list[str]:
    return ["---", f"id: {id_}", f"title: {title}", f"summary: {summary}",
            f"game_version: {version}", f"snapshot: {date}", "---", ""]


def moved(new: dict, old: dict, dim: str) -> list[tuple[str, float, float]]:
    """[(name, old share, new share)] in percent of that search, biggest change first. A name that either search leaves out
    counts as 0 only where that search listed fewer than its limit of 200; else it is left out, since its share is unknown."""
    def shares(r: dict) -> tuple[dict[str, float], bool]:
        rows = r["dims"].get(dim, [])
        return {a: 100 * c / r["total"] for a, c in rows}, len(rows) >= 200
    (a, a_cut), (b, b_cut) = shares(old), shares(new)
    rows = [(k, a.get(k, 0.0), b.get(k, 0.0)) for k in {*a, *b}
            if (k in a or not a_cut) and (k in b or not b_cut) and not (dim == "items" and k.startswith(("Rare ", "Magic ")))]
    return sorted(rows, key=lambda x: (-abs(x[2] - x[1]), x[0]))


def changes_page(recs: list[dict], old: list[dict], head: list[str]) -> list[str]:
    """What moved between two snapshots of one league: whole-ladder shares, then each ascendancy's archetypes."""
    new_all, old_all = (next(r for r in x if not r["params"]) for x in (recs, old))
    def points(rows: list, n: int, least: float) -> list[str]:
        rows = [r for r in rows if abs(r[2] - r[1]) >= least][:n]
        return ["| Name | Before | Now | Change |", "|---|---|---|---|"] + [
            f"| {k} | {x:.1f}% | {y:.1f}% | {y - x:+.1f} |" for k, x, y in rows] if rows else [f"Nothing moved by {least} points or more."]
    out = head
    for title, dim, n, least in (("Ascendancies", "class", 30, 0.1), ("Main skills", "skills", 25, 0.5), ("Uniques", "items", 25, 0.5),
                                 ("Keystones and key passives", "keypassives", 15, 0.5), ("Weapon setups", "weaponmode", 10, 0.5),
                                 ("Anoints", "anointed", 10, 0.3)):
        out += [f"## {title}", ""] + points(moved(new_all, old_all, dim), n, least) + [""]
        if dim == "skills":   # a skill can enter this list because poe.ninja lists it differently, not because more play it
            all_gems = {k: y - x for k, x, y in moved(new_all, old_all, "allskills")}
            odd = [f"{k} ({y - x:+.1f} here, {all_gems[k]:+.1f} by socketed gem)" for k, x, y in moved(new_all, old_all, dim) if abs(y - x) >= 2 and k in all_gems and abs(all_gems[k]) < abs(y - x) / 2]
            out += ["poe.ninja began to list these differently, their use hardly changed: " + "; ".join(odd) + ".", ""] if odd else []
    size = [{(r["params"]["class"], r["params"]["skills"]): r["total"] for r in x if set(r["params"]) == {"class", "skills"}} for x in (recs, old)]
    both = sorted(((k, size[1][k], v) for k, v in size[0].items() if k in size[1]), key=lambda x: -abs(x[2] - x[1]))
    out += ["## Archetypes in both snapshots", "", "| Archetype | Characters before | Now | Change |", "|---|---|---|---|"]
    out += [f"| {c}: {s} | {x} | {y} | {100 * (y - x) / x:+.0f}% |" for (c, s), x, y in both[:30]]
    fresh = sorted((k for k in size[0] if k not in size[1]), key=lambda k: -size[0][k])
    out += ["", "Now a main damage skill of its ascendancy, not in the older snapshot: " + (", ".join(
        f"{c}: {s} ({size[0][c, s]})" for c, s in fresh) or "none") + "."]
    return out


def main(src: Path, since: Path | None = None) -> None:
    lines = [json.loads(x) for x in src.read_text(encoding="utf-8").splitlines() if x.strip()]
    meta = lines[0]
    assert meta.get("_meta"), "first line must be the _meta record"
    date, version, raw_id = meta["date"], meta["game_version"], meta["raw_id"]
    snap = meta.get("snapshot", date)  # folder name: date, or date-league for other leagues
    recs = lines[1:]
    overall = next(r for r in recs if not r["params"])
    by_asc = {r["params"]["class"]: r for r in recs if list(r["params"]) == ["class"]}
    combos = [r for r in recs if set(r["params"]) == {"class", "skills"}]
    out = ROOT / "data" / "ladder" / snap
    (out / "by-ascendancy").mkdir(parents=True, exist_ok=True)
    T = overall["total"]
    src_line = f"Source: {raw_id} (poe.ninja builds search, {meta['league']}, captured {meta['captured']}). Counts are indexed characters (level {meta['level_range']}), not players."

    # overview
    o = front(f"D-ladder/{snap}/overview", f"Ladder overview {snap}",
              f"All {T} characters: ascendancy shares, defence and DPS quartiles, damage types, weapons.", date, version)
    o += [f"# Ladder overview, {snap}", "", src_line, "",
          "Life, ES, eHP and DPS are 25th / 50th / 75th percentiles of the 100 characters poe.ninja lists first for that search (a sample, not the whole ascendancy). ES>life = share of those 100 with more energy shield than life. Main damage skills = most common `dps.skill` in the same 100.", "",
          "| Ascendancy | Characters | Share | Life | ES | eHP | ES>life | DPS | Main damage skills (of 100 listed) |",
          "|---|---|---|---|---|---|---|---|---|"]
    for name, c in overall["dims"]["class"]:
        r = by_asc.get(name)
        if not r:
            continue
        ds = ", ".join(f"{a} {n}" for a, n in (r.get("dpsSkills") or [])[:4])
        o.append(f"| [{name}](by-ascendancy/{slug(name)}.md) | {c} | {pct(c, T)} | {q(r,'life')} | {q(r,'es')} | {q(r,'ehp')} | {r['rows'].get('esOverLife','-')} | {q(r,'dps')} | {ds} |")
    o += ["", f"Whole ladder (100 listed): life {q(overall,'life')}, ES {q(overall,'es')}, eHP {q(overall,'ehp')}, DPS {q(overall,'dps')}.", ""]
    o += ["## Damage and crit traits", ""] + table(overall, "traits", 9, "Trait") + [""]
    o += ["## Weapon setups", ""] + table(overall, "weaponmode", 20, "Weapons") + [""]
    (out / "overview.md").write_text("\n".join(o) + "\n", encoding="utf-8")

    before = [json.loads(x) for x in since.read_text(encoding="utf-8").splitlines() if x.strip()] if since else []
    if before:
        assert before[0]["league"] == meta["league"], "--since must be a snapshot of the same league"
        then = before[0]["date"]
        page = front(f"D-ladder/{snap}/changes", f"What changed on the ladder, {then} to {snap}",
                     f"Shares that moved from {then} to {snap}: ascendancies, skills, uniques, keystones, archetypes.", date, version)
        page = changes_page(recs, before[1:], page + [
            f"# What changed on the ladder, {then} to {snap}", "",
            f"Sources: {before[0]['raw_id']} and {raw_id} (poe.ninja, {meta['league']}). Shares are of all level {meta['level_range']} characters "
            f"indexed on each day ({next(r for r in before[1:] if not r['params'])['total']} and {T}). poe.ninja keeps about the same number of "
            "characters, so a share falls when others rise. Changes are in percentage points, largest first.", ""])
        (out / "changes.md").write_text("\n".join(page) + "\n", encoding="utf-8")

    # skills, uniques, keystones, anoints, spirit gems
    for fname, dim, n, head, summ in [
        ("skills.md", "skills", 60, "Main skill", "Top 60 skills poe.ninja counts as main skills (includes buffs, curses, heralds), whole ladder."),
        ("all-skills.md", "allskills", 60, "Gem (any socket)", "Top 60 gems socketed anywhere, including supports, whole ladder."),
        ("uniques.md", "items", 80, "Unique", "Top 80 uniques worn (rares and magics left out), whole ladder."),
        ("keystones.md", "keypassives", 40, "Keystone / notable", "Top 40 keystones and key passives allocated, whole ladder."),
        ("anoints.md", "anointed", 30, "Anointed passive", "Top 30 anointed passives, whole ladder."),
        ("spirit-gems.md", "spiritgems", 40, "Spirit gem", "Top 40 Spirit-reserving gems (auras, heralds, companions), whole ladder."),
    ]:
        page = front(f"D-ladder/{snap}/{fname[:-3]}", f"{head} usage {snap}", summ, date, version)
        page += [f"# {head} usage, {snap}", "", src_line, ""] + table(overall, dim, n, head)
        (out / fname).write_text("\n".join(page) + "\n", encoding="utf-8")

    # archetypes (class + main damage skill)
    a = front(f"D-ladder/{snap}/archetypes", f"Archetypes {snap}",
              "Each ascendancy's main damage skills with their supports, uniques, keystones, weapons and defences.", date, version)
    a += [f"# Archetypes, {snap}", "", src_line, "",
          "One section per ascendancy + main skill (a search filtered by both). Shares are of that archetype's characters. Supports = gems linked to the skill.", ""]
    for r in sorted(combos, key=lambda r: -r["total"]):
        cl, sk = r["params"]["class"], r["params"]["skills"]
        link = next((k for k in r["dims"] if k.startswith("linkedgems")), None)
        a += [f"## {cl}: {sk}", "",
              f"- Characters: {r['total']} ({pct(r['total'], by_asc[cl]['total'])} of {cl})",
              f"- Supports: {top(r, link, 12) if link else '-'}",
              f"- Uniques (rares and magics left out): {top(r, 'items', 10)}",
              f"- Keystones/key passives: {top(r, 'keypassives', 8)}",
              f"- Other skills: {top(r, 'skills', 8, {sk})}",
              f"- Spirit gems: {top(r, 'spiritgems', 6)}",
              f"- Weapons: {top(r, 'weaponmode', 3)}",
              f"- Anoints: {top(r, 'anointed', 4)}",
              f"- Defences (100 listed): life {q(r,'life')}, ES {q(r,'es')}, eHP {q(r,'ehp')}, ES>life {r['rows'].get('esOverLife','-')}",
              ""]
    (out / "archetypes.md").write_text("\n".join(a) + "\n", encoding="utf-8")

    # by ascendancy
    idx = ["# Ladder by ascendancy, " + date, "", "One page per ascendancy, by share.", "",
           "| Ascendancy | File | Characters | Summary |", "|---|---|---|---|"]
    for name, c in overall["dims"]["class"]:
        r = by_asc.get(name)
        if not r:
            continue
        ds = ", ".join(x for x, _ in (r.get("dpsSkills") or [])[:3])
        summ = f"{name}, {pct(c, T)} of ladder; main damage: {ds}."
        p = front(f"D-ladder/{snap}/by-ascendancy/{slug(name)}", f"{name} on the ladder {snap}", summ, date, version)
        p += [f"# {name}, {snap}", "", src_line, "",
              f"- Characters: {c} ({pct(c, T)} of ladder)",
              f"- Main damage skills (of 100 listed): " + ", ".join(f"{x} {n}" for x, n in (r.get("dpsSkills") or [])[:8]),
              f"- Defences (100 listed): life {q(r,'life')}, ES {q(r,'es')}, eHP {q(r,'ehp')}, ES>life {r['rows'].get('esOverLife','-')}; DPS {q(r,'dps')}",
              f"- Damage traits: {top(r, 'traits', 9)}",
              f"- Weapons: {top(r, 'weaponmode', 6)}", "",
              "## Main skills (as poe.ninja counts them)", "", top(r, "skills", 15), "",
              "## Spirit gems", "", top(r, "spiritgems", 12), "",
              "## Uniques (rares and magics left out)", "", top(r, "items", 25), "",
              "## Keystones and key passives", "", top(r, "keypassives", 15), "",
              "## Anoints", "", top(r, "anointed", 10), ""]
        mine = [x for x in combos if x["params"]["class"] == name]
        if mine:
            p += ["## Archetypes", "", "Supports per main damage skill: see [../archetypes.md](../archetypes.md#" + "), [".join(
                slug(f"{name}: {x['params']['skills']}") for x in mine) + ")."]
        (out / "by-ascendancy" / f"{slug(name)}.md").write_text("\n".join(p) + "\n", encoding="utf-8")
        idx.append(f"| {name} | [{slug(name)}.md]({slug(name)}.md) | {c} | {summ} |")
    (out / "by-ascendancy" / "INDEX.md").write_text("\n".join(idx) + "\n", encoding="utf-8")

    files = [("overview.md", "Ascendancy shares with defence/DPS quartiles and main damage skills; damage traits; weapon setups."),
             ("archetypes.md", "Ascendancy + main skill: supports, uniques, keystones, weapons, defences. Grep '## <Ascendancy>'."),
             ("skills.md", "Main skills, whole ladder."), ("all-skills.md", "Every socketed gem incl. supports, whole ladder."),
             ("uniques.md", "Top 80 uniques worn, whole ladder."), ("keystones.md", "Keystones and key passives, whole ladder."),
             ("anoints.md", "Anointed passives, whole ladder."), ("spirit-gems.md", "Spirit gems (auras, heralds, companions), whole ladder."),
             ("by-ascendancy/INDEX.md", "One page per ascendancy."),
             ("ceilings.md", "Highest DPS and eHP per ascendancy and archetype (#1/#10/#50, gamed-calc flags). Built by tools/ladder_tree_build.py."),
             ("tree/INDEX.md", "Passive tree heatmaps and notable shares per ascendancy and archetype; sample characters with PoB codes. Built by tools/ladder_tree_build.py.")]
    if before:
        files.insert(1, ("changes.md", f"What gained and lost share since {before[0]['date']}."))
    si = [f"# Ladder snapshot {snap}", "", src_line, "", "| File | Holds |", "|---|---|"]
    si += [f"| [{f}]({f}) | {s} |" for f, s in files]
    (out / "INDEX.md").write_text("\n".join(si) + "\n", encoding="utf-8")
    datasets.stamp("ladder", [src] + ([since] if since else []), add=True)
    print(f"built {out.relative_to(ROOT)}: {len(by_asc)} ascendancies, {len(combos)} archetypes")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        main(Path(sys.argv[1]), Path(sys.argv[3]) if sys.argv[2:3] == ["--since"] else None)
