#!/usr/bin/env python3
"""Look up any monster: life at a level, armour, evasion, energy shield and resistances by rarity.

  python tools/monsters.py "Adorned Scarab"                     every variety with that name, at area level 80
  python tools/monsters.py "Zicoatl" --level 38                 part of a name is enough
  python tools/monsters.py --resist fire --level 80 --rarity unique    the monsters that resist an element, most first
  python tools/monsters.py capture <folder with the .datc64 files> --date <YYYY-MM-DD> --patch 1.0.0.5.3
  python tools/monsters.py build                                rebuild data/monsters-1_0 from the landed capture
  python tools/get.py monsters                                  the same table from the public client export, without a capture

Life is the client's base life at that level x the monster's own multiplier, x 29 for a unique (a boss). Magic and rare monsters
have more life than a normal one, but how much isn't in these tables. Nothing here includes map modifiers, tablets or Delirium: for
a juiced boss use tools/juice_boss.py. Path of Building's monster list keeps only the first resistance of a monster that has two or
more, so this table comes from the client; Path of Building adds where a monster lives and its Spirit cost as a Spectre.
To capture: tools/client_files.mjs with data/balance/{monstervarieties,monstertypes,monsterresistances}.datc64.
"""
from __future__ import annotations

import argparse
import csv
import difflib
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datasets  # noqa: E402
import db  # noqa: E402
import paths  # noqa: E402
import toolkit  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = datasets.DATA / "monsters-1_0"
RAW = "2026-12-23_client-monsters.tsv"
RESISTS = "2026-12-23_client-monster-resistances.tsv"
POB = datasets.VENDOR / "pob-poe2" / "src" / "Data"
ELEMENTS, RARITIES = ("fire", "cold", "lightning", "chaos"), ("normal", "magic", "rare", "unique")
UNIQUE_LIFE = 29  # the client's multiplier for a unique monster, checked on ten bosses in R-0656
COLUMNS = ["id", "name", "type", "life", "damage", "attack_ms", "range", "speed", "armour", "evasion", "energy_shield", "resistances"]


# ---------------------------------------------------------------- reading the client's tables
class Table:
    """A .datc64 file: a row count, rows of one width, then the texts and lists that the rows point to."""
    MARK = b"\xbb" * 8

    def __init__(self, file: Path):
        self.b = file.read_bytes()
        self.rows = struct.unpack_from("<I", self.b)[0]
        at = self.b.index(self.MARK, 4)
        while (at - 4) % self.rows:
            at = self.b.index(self.MARK, at + 1)
        self.width, self.heap = (at - 4) // self.rows, at

    def number(self, row: int, offset: int, kind: str = "i") -> int:
        return struct.unpack_from("<" + kind, self.b, 4 + row * self.width + offset)[0]

    def text(self, row: int, offset: int) -> str:
        start = end = self.heap + self.number(row, offset, "Q")
        while self.b[end:end + 2] != b"\0\0":
            end += 2
        return self.b[start:end].decode("utf-16-le")

    def list(self, row: int, offset: int, kind: str, step: int) -> list[int]:
        start = self.heap + self.number(row, offset + 8, "Q")
        return [struct.unpack_from("<" + kind, self.b, start + i * step)[0] for i in range(self.number(row, offset, "Q"))]


def capture(folder: Path, date: str, patch: str) -> list[Path]:
    """Write the two tables beside the client files, to be landed raw. Offsets were found by matching Path of Building's 609 monsters (R-0651)."""
    monsters, types, res = (Table(folder / f"{n}.datc64") for n in ("monstervarieties", "monstertypes", "monsterresistances"))
    if (monsters.width, types.width, res.width) != (1046, 50, 520):
        sys.exit("The tables have changed shape since 1.0.0.5.3: find the columns again before trusting them.")
    outs = [folder / f"{date}_{n}.tsv" for n in ("client-monsters", "client-monster-resistances")]
    kinds = [res.text(i, 0) for i in range(res.rows)]
    with outs[1].open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("resistance\telement\trarity\tfrom_level\tvalue\n")
        for i, name in enumerate(kinds):
            for n in range(16):
                values, levels = (res.list(i, 8 + (2 * n + k) * 16, "i", 4) for k in (0, 1))
                for v, lvl in zip(values, levels, strict=True):
                    if v:
                        fh.write(f"{name}\t{ELEMENTS[n // 4]}\t{RARITIES[n % 4]}\t{lvl}\t{v}\n")
    with outs[0].open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("\t".join(COLUMNS) + "\n")
        for i in range(monsters.rows):
            t = monsters.number(i, 8, "Q")
            own = [kinds[k] for k in types.list(t, 29, "Q", 16) if kinds[k] != "None"]
            fh.write("\t".join(str(x) for x in (
                monsters.text(i, 0), re.sub(r"\s+", " ", monsters.text(i, 272)).strip(), types.text(t, 0),
                *(monsters.number(i, o) for o in (284, 280, 288, 36, 24)), *(types.number(t, o) for o in (13, 17, 21)), " ".join(own))) + "\n")
    print(f"client {patch}: " + ", ".join(str(o) for o in outs) + "\nLand them with their page: python tools/land.py add <page> --file <each>")
    return outs


def from_export(csvs: Path, folder: Path) -> list[Path]:
    """The two tables of capture(), read from dat-export's CSV files instead of the client's own."""
    def table(name: str) -> list[dict]:
        csv.field_size_limit(10**9)
        with (csvs / f"{name}.csv").open(encoding="utf-8", newline="") as fh:
            return list(csv.DictReader(fh))

    def numbers(text: str) -> list[int]:
        return [int(x) for x in text.strip("[]").split(",") if x.strip()]

    monsters, types, res = table("MonsterVarieties"), table("MonsterTypes"), table("MonsterResistances")
    outs = [folder / "client-monsters.tsv", folder / "client-monster-resistances.tsv"]
    with outs[1].open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("resistance\telement\trarity\tfrom_level\tvalue\n")
        for r in res:
            columns = [v for k, v in r.items() if k not in ("rownum", "Id")]  # values, then their levels, for each rarity of each element
            if len(columns) != 32:
                sys.exit("MonsterResistances has changed shape: find its columns again (from_export in tools/monsters.py)")
            for n in range(16):
                for v, lvl in zip(numbers(columns[2 * n]), numbers(columns[2 * n + 1]), strict=True):
                    if v:
                        fh.write(f"{r['Id']}\t{ELEMENTS[n // 4]}\t{RARITIES[n % 4]}\t{lvl}\t{v}\n")
    with outs[0].open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("\t".join(COLUMNS) + "\n")
        for m in monsters:
            t = types[int(m["MonsterType"])]
            own = [res[k]["Id"] for k in numbers(t["MonsterResistances"]) if res[k]["Id"] != "None"]
            fh.write("\t".join((m["Id"], re.sub(r"\s+", " ", m["Name"]).strip(), t["Id"], *(m[c] or "0" for c in (
                "LifeMultiplier", "DamageMultiplier", "AttackSpeed", "MaximumAttackDistance", "MovementSpeed")),
                *(t[c] or "0" for c in ("Armour", "Evasion", "EnergyShieldFromLife")), " ".join(own))) + "\n")
    return outs


# ---------------------------------------------------------------- building
def read(file: Path) -> list[dict]:
    with file.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))


def pob_monsters() -> dict[str, dict]:
    """{monster id: {areas, spirit, life, resistances}} from Path of Building's Spectre list."""
    out = {}
    for block in re.split(r"\nminions\[", (POB / "Spectres.lua").read_text(encoding="utf-8"))[1:]:
        def field(key: str, block: str = block) -> str:
            hit = re.search(rf'^\t{key} = "?([^\n"]*?)"?,$', block, re.M)
            return hit[1] if hit else ""
        areas = re.search(r"spawnLocation = \{(.*?)\n\t\}", block, re.S)
        out[block.split('"')[1]] = {"areas": "; ".join(re.findall(r'"([^"]+)"', areas[1])) if areas else "", "spirit": field("spectreReservation"),
                                    "life": field("life"), "resistances": {e: int(float(field(f"{e}Resist") or 0)) for e in ELEMENTS}}
    return out


def build(raws: list[Path] | None = None, sources: tuple[str, ...] = ()) -> None:
    """Write data/monsters-1_0 from the two tables: the landed capture's, or the ones named, with where they came from."""
    raws = raws or [paths.raw(RAW), paths.raw(RESISTS)]
    pob = pob_monsters()
    rows = [{**r, "areas": pob.get(r["id"], {}).get("areas", ""), "spirit": pob.get(r["id"], {}).get("spirit", "")} for r in read(raws[0])]
    OUT.mkdir(exist_ok=True)
    with (OUT / "monsters.tsv").open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("\t".join([*COLUMNS, "spirit", "areas"]) + "\n")
        for r in sorted(rows, key=lambda r: (r["name"].lower(), r["id"])):
            fh.write("\t".join(r[c] for c in [*COLUMNS, "spirit", "areas"]) + "\n")
    (OUT / "resistances.tsv").write_bytes(raws[1].read_bytes())
    life = re.search(r"data\.monsterLifeTable = \{([^}]*)\}", (POB / "Misc.lua").read_text(encoding="utf-8"))[1]
    (OUT / "base-life.tsv").write_text("level\tlife\n" + "".join(
        f"{i}\t{int(v)}\n" for i, v in enumerate(filter(None, map(str.strip, life.split(","))), 1)), encoding="utf-8", newline="\n")
    datasets.stamp("monsters-1_0", [*raws, *sources, datasets.pin("pob-poe2")])
    print(f"built data/monsters-1_0: {len(rows)} monsters, {sum(1 for r in rows if ' ' in r['resistances'])} with more than one resistance entry")


# ---------------------------------------------------------------- answers
def tables() -> tuple[list[dict], list[dict], dict[int, int]]:
    if not (OUT / "monsters.tsv").exists():
        sys.exit("data/monsters-1_0 is not in this copy: fetch it with python tools/get.py monsters")
    return db.rows(OUT / "monsters.tsv"), db.rows(OUT / "resistances.tsv"), {int(r["level"]): int(r["life"]) for r in db.rows(OUT / "base-life.tsv")}


def resist(monster: dict, table: list[dict], rarity: str, level: int) -> dict[str, int]:
    """{element: %}: each of its entries counts, with the value for the highest level step it has reached."""
    out = dict.fromkeys(ELEMENTS, 0)
    for name in monster["resistances"].split():
        steps = {}
        for r in table:
            if r["resistance"] == name and r["rarity"] == rarity and int(r["from_level"]) <= level:
                steps[r["element"]] = int(r["value"])  # the rows go up by level
        for e, v in steps.items():
            out[e] += v
    return out


def life(monster: dict, base: dict[int, int], level: int, unique: bool = False) -> int:
    return (base[level] * int(monster["life"]) * (UNIQUE_LIFE if unique else 1) + 50) // 100


def bare_life(monster: dict, base: dict[int, int], level: int, unique: bool = False) -> int:
    """What is life of that: the share in the energy_shield column is Energy Shield instead (measured, S-0616)."""
    return round(life(monster, base, level, unique) * (1 - int(monster["energy_shield"] or 0) / 100))


def has_table() -> bool:
    return (OUT / "monsters.tsv").exists()


def attack_time(name: str) -> dict:
    """{"seconds", "why"} of one attack of the monster of this name. seconds is None when the client's own table says 0, as for five that can be
    Spectres (Riptide, Firebreather): it is published nowhere, so damage a second worked out from it means nothing. Several monsters of one name: the first with a time."""
    found = [int(r["attack_ms"]) for r in tables()[0] if r["name"].lower() == name.lower()]
    if not found:
        return {"seconds": None, "why": f"no monster is called {name!r}"}
    ms = next((x for x in found if x), 0)
    return {"seconds": ms / 1000 if ms else None, "why": "data/monsters-1_0" if ms else "not published: the client's own table says 0. Only a measurement in game settles it"}


def show(name: str, level: int) -> int:
    rows, res, base = tables()
    want = name.lower()
    hits = [r for r in rows if r["name"].lower() == want] or [r for r in rows if want in r["name"].lower()]
    if not hits:
        print(f"No monster in the client is called {name!r}. {toolkit.DECIDE}")
        return 1
    if len({r["name"] for r in hits}) > 12:
        print(f"{len(hits)} monsters match; name one: " + ", ".join(sorted({r['name'] for r in hits})[:40]))
        return 1
    same: dict[tuple, list[dict]] = {}
    for r in hits:
        same.setdefault((r["name"], *(r[c] for c in COLUMNS[3:])), []).append(r)
    for group in same.values():
        r = group[0]
        areas = "; ".join(dict.fromkeys(a for g in group for a in g["areas"].split("; ") if a))
        print(f"{r['name']} at level {level}: life {life(r, base, level):,} as a normal monster, {life(r, base, level, True):,} as a boss; "
              f"damage {r['damage']}% of a usual monster's, "
              + (f"one attack every {int(r['attack_ms']) / 1000:g} s" if int(r["attack_ms"]) else "attack time not published (the client's table says 0), so don't trust a damage a second for it, PoB's as a Spectre included"))
        print("  resistances (fire/cold/lightning/chaos): " + ", ".join(
            f"{q} {'/'.join(str(v) for v in resist(r, res, q, level).values())}" for q in RARITIES))
        print(f"  armour {r['armour']}%, evasion {r['evasion']}% of the usual, energy shield {r['energy_shield']}% of that life, so {bare_life(r, base, level, True):,} is a boss's real life"
              + (f"; Spectre: {r['spirit']} Spirit" if r["spirit"] else "") + (f"; found in {areas}" if areas else ""))
        print(f"  ids: {', '.join(g['id'].removeprefix('Metadata/Monsters/') for g in group[:4])}{f' and {len(group) - 4} more' if len(group) > 4 else ''}")
    print("Without map modifiers, tablets or Delirium. [data/monsters-1_0, client 1.0.0.5.3]")
    return 0


def by_resist(element: str, rarity: str, level: int) -> int:
    rows, res, _ = tables()
    found: dict[int, set[str]] = {}
    for r in rows:
        v = resist(r, res, rarity, level)[element]
        if v:
            found.setdefault(v, set()).add(r["name"])
    for v, names in sorted(found.items(), reverse=True):
        print(f"{v:+d}% {element} as a {rarity} monster at level {level}: {len(names)}: {', '.join(sorted(names)[:30])}{' ...' if len(names) > 30 else ''}")
    return 0


# ---------------------------------------------------------------- a boss fight read off the screen
FITS = 0.1                            # how far the measured life may lie from the tables' (once or twice) before the damage read isn't trusted
SECONDS = 5                           # hitting for less rests on a hit or two


def known(boss: str, level: int, measured: float) -> dict | None:
    """The monster behind a name read off the screen: its resistances, and how much of its life in the game's tables was measured.
    Several share a name; the one whose life, once or twice (a Powerful boss), comes nearest is taken. None when no name is near."""
    rows, table, base = tables()
    names = {r["name"].lower(): r["name"] for r in rows}
    if level not in base:
        return None
    of = lambda name: [(r, bare_life(r, base, level, True)) for r in rows if r["name"] == names[name]]  # noqa: E731
    near = difflib.get_close_matches(boss.lower(), names, 1, 0.8)
    if not near and measured:         # a name half misread counts when that monster's life fits too
        near = [n for n in difflib.get_close_matches(boss.lower(), names, 3, 0.6) if any(abs(measured / life - 1) <= FITS for _, life in of(n))]
    if not near:
        return None
    same = of(near[0])
    row, life = min(same, key=lambda x: min(abs(measured / x[1] - k) for k in (1, 2))) if measured else same[0]
    return {"name": row["name"], "life": life, "times": measured / life if measured else None, "resist": resist(row, table, "unique", level)}


def whole(boss: dict | None) -> bool:
    """Whether the damage read in a fight is all of it: the life worked out from it fits the game's tables, once or twice (a Powerful boss). boss: from known()."""
    return bool(boss) and boss["times"] is not None and min(abs(boss["times"] / k - 1) for k in (1, 2)) <= FITS


def trusted(fight: dict) -> bool:
    """The same for a saved fight."""
    return whole(known(fight["boss"] or "", int(fight["area_level"] or 0), float(fight["boss_life"] or 0)))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name", nargs="?", help="a monster's name, or capture or build")
    ap.add_argument("folder", nargs="?", type=Path, help="with capture: the folder with the .datc64 files")
    ap.add_argument("--level", type=int, default=80, choices=range(1, 101), metavar="1-100", help="area level (default 80)")
    ap.add_argument("--resist", choices=ELEMENTS, help="list monsters by this resistance")
    ap.add_argument("--rarity", choices=RARITIES, default="normal")
    ap.add_argument("--date", help="with capture: the date of the raw files")
    ap.add_argument("--patch", help="with capture: the client version")
    a = ap.parse_args()
    if a.name == "capture":
        if not (a.folder and a.date and a.patch):
            ap.error("capture needs a folder, --date and --patch")
        capture(a.folder, a.date, a.patch)
        return 0
    if a.name == "build":
        build()
        return 0
    if a.resist:
        return by_resist(a.resist, a.rarity, a.level)
    if not a.name:
        ap.error("name a monster, or use --resist")
    return show(a.name, a.level)


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
