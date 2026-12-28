---
id: D-atlas-tree
title: Atlas trees as the game draws them
summary: Every node of the main atlas tree and the six league trees: its words, options, links, place on the screen and what opens it.
game_version: 1.0.1
rows: 281
source: dat-export f583c80, the client's own tree file and texts and poe2db's atlas-skill-tree via tools/get.py
updated: 2026-12-28
---

> **The table is not in Git**, and first setup doesn't build it, because it needs Node.js to open the newest client's files:
> `python tools/get.py atlas_tree` takes about a minute. Run it again after a patch.

Only nodes on the screen are here. `atlas-passives-1_0` also lists the 151 that aren't: options, and nodes the client keeps but doesn't show.

## Schema (`nodes.jsonl`, tables `atlas_node`, `atlas_option`, `atlas_link`)

| Column | Type | Meaning |
|---|---|---|
| id | text | The node's id in the client's tree |
| tree | text | Core (the main tree), Incursion (the Temple), Breach, Delirium, Ritual, Abyss or Expedition |
| name, text | text, list | As the game shows them |
| kind | text | start, small, notable or keystone |
| free | bool | Costs no point |
| needs | text | What has to be done before it opens, in the game's words. Empty when nothing |
| x, y | number | Where it stands, in the client's units |
| icon | text | The client's picture |
| options | list | Name and text of each choice, in the game's order |
| links | list | Ids of the nodes it is joined to |

## How to look things up

`python tools/ask.py get_atlas_tree Breach --text Wombgift`. The order to take points in for a farm: `python tools/atlas_trees.py plan`.
