"""Build the notable-creators dataset from a poe.ninja streamer-builds capture.

Usage: python tools/creators_build.py research/raw/<date>_poeninja-streamer-builds.jsonl

Input: a `_meta` line, then one line per creator ({"kind": "creator", ...})
and one per character ({"kind": "character", ...}, the in-page summary of
poe.ninja's character endpoint; see the raw entry). Tree notables come either
as names (`notables`, `asc`) or as PoB tree node ids (`ps`), resolved from
the pinned PoB checkout (python tools/pob_sync.py). Ladder shares come from the
newest league snapshot named in `_meta.ladder_snapshot`.

Writes data/ladder/<date>-creators/: INDEX.md and builds.md.
"""
from __future__ import annotations

import json
import re
import sys
from urllib.parse import quote
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402
import lua_table  # noqa: E402
import pob_sync  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def load_tree(ver: str = "1_0") -> dict:
    path = pob_sync.folder() / "src" / "TreeData" / ver / "tree.lua"
    if not path.exists():
        sys.exit(f"{path} missing: run python tools/pob_sync.py")
    return lua_table.loads(path.read_text(encoding="utf-8"))["nodes"]


def ladder_shares(snapshot: str) -> dict[str, tuple[int, str]]:
    """'Ascendancy: Skill' -> (characters, share text) from archetypes.md."""
    path = ROOT / "data" / "ladder" / snapshot / "archetypes.md"
    out: dict[str, tuple[int, str]] = {}
    if not path.exists():
        return out
    head = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            head = line[3:].strip()
        elif head and line.startswith("- Characters:"):
            m = re.match(r"- Characters: (\d+) \((.*)\)", line)
            if m:
                out[head] = (int(m.group(1)), m.group(2))
            head = None
    return out


def short_k(v) -> str:
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "-"
    if v >= 1e6:
        return f"{v / 1e6:.1f}M"
    if v >= 1e3:
        return f"{v / 1e3:.0f}k"
    return f"{v:.0f}"


def main_skill(ch: dict) -> tuple[str, float]:
    best = ("-", 0.0)
    for grp in ch.get("sk", []):
        for part in filter(None, (grp.get("d") or "").split(";")):
            name, _, num = part.partition(":")
            m = re.match(r"(\d+)(?:\+dot(\d+))?", num)
            if not m:
                continue
            val = float(m.group(1)) + float(m.group(2) or 0)
            if val > best[1]:
                best = (name, val)
    return best


def dps_skills(ch: dict) -> list[str]:
    names = []
    for grp in ch.get("sk", []):
        for part in filter(None, (grp.get("d") or "").split(";")):
            names.append(part.partition(":")[0])
    return names


def ladder_match(ch: dict, shares: dict) -> str:
    """Biggest 2026-12-20 archetype among the character's damaging skills."""
    best = None
    for sk in dps_skills(ch):
        hit = shares.get(f"{ch['cls']}: {sk}")
        if hit and (best is None or hit[0] > best[1][0]):
            best = (sk, hit)
    if not best:
        return "none of its skills is a listed archetype"
    return f"{best[0]}: {best[1][0]} ({best[1][1]})"


def passives(ch: dict, nodes: dict) -> tuple[list[str], list[str], list[str]]:
    if "notables" in ch:  # names already resolved in the capture
        return sorted(ch["notables"]), [], list(ch.get("asc", []))
    notables, keystones, asc = [], [], []
    for nid in filter(None, str(ch.get("ps", "")).split(",")):
        n = nodes.get(int(nid))
        if not isinstance(n, dict) or not n.get("name"):
            continue
        if n.get("ascendancyName"):
            if n.get("isNotable"):
                asc.append(n["name"])
        elif n.get("isKeystone"):
            keystones.append(n["name"])
        elif n.get("isNotable"):
            notables.append(n["name"])
    return sorted(notables), sorted(keystones), asc


def main(path: str) -> None:
    raw = Path(path)
    lines = [json.loads(x) for x in raw.read_text(encoding="utf-8").splitlines() if x.strip()]
    meta = lines[0]["_meta"]
    creators = {c["streamer"]: c for c in lines if c.get("kind") == "creator"}
    chars = [c for c in lines if c.get("kind") == "character"]
    nodes = load_tree()
    shares = ladder_shares(meta["ladder_snapshot"])
    out = ROOT / "data" / "ladder" / f"{meta['date']}-creators"
    out.mkdir(parents=True, exist_ok=True)

    rows, sections = [], []
    for ch in sorted(chars, key=lambda c: (creators[c["streamer"]]["order"], -c["lv"])):
        cr = creators[ch["streamer"]]
        skill, dps = main_skill(ch)
        d = ch["def"]
        lad_txt = ladder_match(ch, shares)
        url = (f"https://poe.ninja/poe2/builds/streamers/character/"
               f"{ch['ac']}/{quote(ch['nm'])}")
        rows.append(f"| {cr['name']} ({cr['tier']}) | [{ch['nm']}]({url}) | {ch['cls']} | {ch['lv']} | "
                    f"{ch['lg'].replace('Conquerors of Wraeclast', 'CoW')} | {skill} | "
                    f"{short_k(dps)} | {short_k(d.get('life'))} / {short_k(d.get('es'))} | "
                    f"{short_k(d.get('ehp'))} | {lad_txt} |")
        notables, keystones, asc = passives(ch, nodes)
        body = [f"## {cr['name']}: {ch['nm']}", ""]
        body.append(f"- Character: {ch['cls']} level {ch['lv']}, {ch['lg']}, account "
                    f"{ch['ac']}, updated {ch['up'][:10]}. [poe.ninja]({url})")
        body.append(f"- Main damage (poe.ninja calc): {skill} {short_k(dps)}. "
                    f"Ladder 2026-12-20 archetype: {lad_txt}.")
        body.append(f"- Defence: life {d.get('life')}, ES {d.get('es')}, mana {d.get('mana')}, "
                    f"spirit {d.get('spirit')}, eHP {d.get('ehp')}, lowest max hit "
                    f"{d.get('minHit')}, armour {d.get('ar')}, evasion {d.get('ev')}, "
                    f"block {d.get('block')}%, deflect {d.get('defl')}%, res "
                    f"{d.get('res')} (fire/cold/light/chaos), speed {d.get('ms')}%.")
        body.append(f"- Keystones: {', '.join(ch.get('ks') or keystones) or 'none'}.")
        body.append(f"- Ascendancy notables: {', '.join(asc) or 'none'}.")
        body.append(f"- Tree notables ({len(notables)}): {', '.join(notables)}.")
        body.append("- Gem groups (+ = support, @ = level):")
        for grp in ch.get("sk", []):
            dd = f" [dps {grp['d']}]" if grp.get("d") else ""
            body.append(f"  - {grp['g']}{dd}")
        body.append(f"- Items (U unique, R rare base, M magic, N other): {ch.get('it', '')}.")
        if ch.get("jw"):
            body.append(f"- Unique jewels: {ch['jw']}.")
        if ch.get("fl"):
            body.append(f"- Flasks and charms: {ch['fl']}.")
        sections.append("\n".join(body))

    src = meta["raw_id"]
    head = (f"Source: {src} (poe.ninja streamers view, captured {meta['captured']}). "
            "DPS and eHP are poe.ninja's own calculation (can be gamed; owner, "
            "2026-12-20). Ladder column = characters of that ascendancy + main "
            f"skill in data/ladder/{meta['ladder_snapshot']}/archetypes.md (the "
            "biggest one among the character's damaging skills; that file lists "
            "up to 4 main skills per ascendancy, so 'none' means niche, not zero).")
    (out / "INDEX.md").write_text(
        "---\n"
        f"id: D-ladder/{meta['date']}-creators\n"
        f"title: Notable creators' characters {meta['date']}\n"
        "summary: Current 1.0 characters of notable build creators (Fubgun, Jungroan...) with main skill, DPS, defences, ladder share.\n"
        "game_version: 1.0.0\n"
        f"snapshot: {meta['date']}\n"
        "---\n\n"
        f"# Notable creators' characters, {meta['date']}\n\n{head}\n\n"
        "Why these creators and how to weigh them: "
        "`research/curated/meta/notable-creators-1-0.md`. Full gem groups, "
        "items and tree per character: [builds.md](builds.md) "
        "(`sed -n '/^## <Creator>: /,/^## /p' builds.md`).\n\n"
        "| Creator (tier) | Character | Ascendancy | Lvl | League | Main skill | DPS | Life / ES | eHP | Ladder 2026-12-20 |\n"
        "|---|---|---|---|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n",
        encoding="utf-8")
    (out / "builds.md").write_text(
        "---\n"
        f"id: D-ladder/{meta['date']}-creators/builds\n"
        f"title: Notable creators' builds {meta['date']}\n"
        "summary: Per character: gem groups with supports, items, keystones, ascendancy and tree notables, defences.\n"
        "game_version: 1.0.0\n"
        f"snapshot: {meta['date']}\n"
        "---\n\n"
        f"# Notable creators' builds, {meta['date']}\n\n{head}\n\n"
        + "\n\n".join(sections) + "\n",
        encoding="utf-8")
    datasets.stamp("ladder", [raw, datasets.pin("pob-poe2")], add=True)
    print(f"wrote {out} ({len(chars)} characters, {len(creators)} creators)")


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        if len(sys.argv) != 2:
            sys.exit(__doc__)
        main(sys.argv[1])
