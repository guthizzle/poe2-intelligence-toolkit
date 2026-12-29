---
id: D-hideout-decorations
title: Hideout decorations, 1.0.1
summary: All 708 hideout decorations that exist in PoE2, with the hash a .hideout file uses, category, cost kind, looks and the hideout it comes with.
game_version: 1.0.1
rows: 708
source: dat-export f583c80 (HideoutDoodads, HideoutDoodadCategory, Hideouts, MtxTypes, MtxTypeGameSpecific, WorldAreas) via tools/decorations.py
updated: 2026-12-28
---

> **The table is not in Git.** First setup builds it, and `python tools/get.py decorations` does it again at any time.

For making or checking a hideout file. Ask it with `get_decorations`, `python tools/decorations.py list "<words>"` or `db.py sql` on the table `decoration`.
What the owner has, how big a piece is and saved layouts aren't here: they are `decoration_owned`, `decoration_size` and `hideout_piece` in the records database.

## Schema (`decorations.tsv`)

| Column | Meaning |
|---|---|
| id | The hash that a `.hideout` file gives a decoration |
| name | Display name. A few are shared (three wells) |
| category | The heading it stands under in the game's list |
| paid | 1: from the shop, a pack or a reward; 0: found while playing |
| variations | How many looks it has; `fv` in a file counts them from 0. 0 for people and stashes |
| hideouts | The hideouts it comes with |
| picture | The client's icon |
| models | The client's 3D model of each look, in order, with `;` between them |

The client holds PoE1's decorations too. A PoE2 one has `bool_57` = 1, a column nobody has named: inferred, and it agreed with poe2db on the seven compared.
