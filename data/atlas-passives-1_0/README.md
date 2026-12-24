---
id: D-atlas-passives-1_0
title: Atlas passive nodes, 1.0.1
summary: All 432 1.0 atlas passive nodes: core tree and 6 league trees (Incursion = Temple), with kind and stat ids.
game_version: 1.0.1
rows: 432
source: R-0686 (dat-export f583c80) via tools/client_tables.py
updated: 2026-12-24
---

> **The tables are not in Git.** First setup builds them, and `python tools/get.py atlas` does it again at any time.
> It gives 432 nodes. 49 of them carry a more exact Kind: the older table missed some nodes with a choice.

What each node does is in stat ids (`map_..._chance_+%=50`), not display text. For what the
tree means and which nodes juicers pick, read research/curated/endgame/atlas-tree.md first.

## Schema (`nodes.md`, one table per tree)

| Column | Meaning |
|---|---|
| Section | Tree section or colour group |
| Name | Node name |
| Kind | small, notable or keystone; `/choice` when you pick one of several effects on it, `/choice-option` for one of those effects |
| Stats | `stat_id=value; ...` |
| Id | Client id |

## How to look things up

`grep -i '<node name or stat word>' nodes.md`; tree headings are `## <Tree> (N nodes)`.

## How it is built and refreshed

Built with D-world-areas-1_0 by `python tools/client_tables.py build` from the R-0271 dump.
