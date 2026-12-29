# Filter base tiers

Id: `P-filter-base-tiers` · Status: active

## Goal

Tier every gear base in the owner's NeverSink-based "Endgame" FilterBlade filter
from what the community actually wears (poe.ninja base counts per item kind), instead
of NeverSink's fixed lists, and produce a filter FilterBlade can load.

## Layout

| Path | What |
|---|---|
| `tools/review_md.py` | Renders tiers.csv as a per-class review page with change marks. |
| `tools/build_tiers.py` | Reads a filter, D-item-bases and a usage file; writes `tiers.csv`, `tiers.md` and a patched copy of the filter. Never edits the input. With no usage file it reproduces the input byte for byte. |

## How the filter tiers bases

- The tool finds each list by its rule's tag (`$type->rr $tier->t1_top`, `$type->rr->jewellery $tier->t1`), never by its length, which
  changes with every version and every edit. `--against <tiers.csv>` compares a filter with an earlier run.
- Gear: four shared lists (t1..t4; 39 / 72 / 112 / 113 bases in 1.0.0.2026.345, 42 / 90 / 116 / 142 in 1.0.3.2026.358). Each list is
  repeated in `[[0800]]` unidentified mod tier, `[[1100]]` normal/magic crafting
  and `[[1500]]` rare gear rules, so the tool rewrites every copy.
- Jewellery: j1..j3 (5 / 9 / 19 bases, then 8 / 11 / 14), same sections.
- `[[0700]]` economy crafting bases are separate lists (not touched).
- Runeforged (Verisium) bases are in no list.

## Usage file

`usage.json`: list of characters `{"c": ascendancy, "w": weight, "i": [[slot, rarity, base, ilvl], ...]}`.
Weight = ascendancy share of the ladder / characters sampled for it. Rarity
`Rare`, `Magic` and `RunicRare` count; uniques do not.

## Rules

- Look things up through [refs.md](refs.md); don't copy library text here.
- Usage snapshots are landed in `research/raw/` (source_type ladder), not kept here.
- poe.ninja rate-limits per-character lookups hard (~50 fast calls -> about 1 h block). Use the search endpoint, 6+ s apart.

## Current run (2026-12-20)

Usage from R-0043 (poe.ninja, Conquerors of Wraeclast). Outputs for the owner are in the
workspace folder `workspace/data/filter-base-tiers/` (proposed tiers md/csv and the patched
filter). Rebuild:

```
python projects/filter-base-tiers/tools/build_tiers.py --filter <Endgame filter> \
  --bases data/item-bases/bases.jsonl --usage research/raw/2026-12-20_poe-ninja-base-usage.json --out <dir>
python projects/filter-base-tiers/tools/review_md.py <dir>/tiers.csv > <dir>/review.md
```
