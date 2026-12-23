---
id: D-monsters-1_0
title: Monsters, 1.0.0c
summary: All 3,465 monsters of the client: life, damage, armour, evasion, energy shield, resistances by rarity and level.
game_version: 1.0.0c
rows: 3465
source: R-0651 (client 1.0.0.5.3) + PoB 0.27.0 (areas, Spirit, base life) via tools/monsters.py build
updated: 2026-12-23
---

> **The tables are not in Git.** First setup builds them, and `python tools/get.py monsters` does it again at any time.
> It reads the pinned dat-export; the result is byte for byte the table of the client capture named above.

`python tools/monsters.py "<name>" --level <area level>` does the sums. `--resist fire --rarity unique` lists who resists what.

## Schema

`monsters.tsv`, one row per client variety (one name can have several):

| Column | Meaning |
|---|---|
| id, name, type | Client ids and the name in game |
| life, damage | % of the client's base for the level (`base-life.tsv`). A unique has 29 times that life |
| attack_ms, range, speed | Attack time in ms, attack range, movement speed |
| armour, evasion | % of the base for the level |
| energy_shield | % of its life |
| resistances | Names of its entries in `resistances.tsv`; all of them count |
| spirit, areas | Spirit as a Spectre and where it lives, for the 609 monsters Path of Building lists |

`resistances.tsv`: entry, element, rarity, from_level, value (%). Not listed means 0.

## Limits

- Bare monsters: no map modifiers, tablets, atlas passives or Delirium. How much more life magic and rare monsters have isn't in it.
- Whether a boss's resistance steps or slides between the listed levels isn't in the client table; the tool steps.
- Some rows are never placed in the game, such as `[ANY MONSTER]`.
- Path of Building keeps one resistance per monster. Where the two differ, this table is the one poe2db agrees with (R-0651).

## Refresh (new patch)

Once dat-export has the patch: move its pin in `vendor/repoe-poe2.lock` and run `python tools/get.py monsters`. When it is late, read the client yourself:

1. In a scratch folder: `npm install --ignore-scripts pathofexile-dat`, then `node <repo>/tools/client_files.mjs <patch> <out>
   data/balance/monstervarieties.datc64 data/balance/monstertypes.datc64 data/balance/monsterresistances.datc64`.
2. `python tools/monsters.py capture <out> --date <day> --patch <patch>`, then land both files with a raw page (`tools/land.py`).
3. Point `RAW` in `tools/monsters.py` at them and run `python tools/monsters.py build`. `tools/tests/test_monsters.py` compares every
   monster Path of Building has: if a column moved, it fails.
