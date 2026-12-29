---
id: D-passives-1_0
title: Main-tree passives, 1.0.1
summary: Full text of every 1.0 main-tree passive (keystones, notables, small, quest rewards, the anointed jewel socket), its ids and the emotions that anoint it.
game_version: 1.0.1
rows: 2041
source: tools/passives_build.py on PoB 0.28.0 (b949cfcb0de8), src/TreeData/1_0/tree.lua
updated: 2026-12-24
---

> **The tables are not in Git.** `python tools/setup_toolkit.py` builds them on your machine from Path of Building
> ([governance/setup.md](../../governance/setup.md)). Counts, sources and samples on this page describe the fuller build from client data;
> a Path of Building build has slightly fewer rows, and mod weights are mostly unknown in it.

Ascendancy passives are in [data/ascendancies](../ascendancies/README.md); what changed since 0.5 is in
[passive-tree-diff-0_5-to-1_0](../passive-tree-diff-0_5-to-1_0/README.md).

## Schema (`passives.jsonl`)

| Column | Meaning |
|---|---|
| name, kind | As in game; keystone, notable, jewel socket (only Zarokh's Gift, which an anoint gives), small or quest reward |
| ids | Every passive on the tree with this name and text (the game's passive skill ids) |
| stats | Its lines. A choice reads `Choice <name>: <text>` |
| anoint | The three emotions that put it on an amulet, in order. Not there: it can't be anointed |
| needs | The ascendancy or passive you need first (the Oracle-only ones name Oracle) |

`nodes.tsv` has every node of the tree (5,459): node, name, kind, ascendancy. It also holds what says nothing or stands elsewhere: attribute
nodes, sockets, starts, ascendancy passives and the pictures of a mastery. In the database it is the table `tree_node`.

## How to look things up

`python tools/find.py --open passive/coagulation`, or `python tools/find.py --node "Attack Speed"`, which also has the small ones and
what past PoB runs measured. By effect: `python tools/mechanic.py "Remnant"`.

Rebuild: `python tools/pob_sync.py && python tools/passives_build.py`.
