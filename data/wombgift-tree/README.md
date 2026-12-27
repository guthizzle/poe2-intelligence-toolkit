---
id: D-wombgift-tree
title: Genesis Tree nodes and links
summary: Every Genesis Tree node of four gifts: what it does, its text and the nodes it is linked to.
game_version: 1.0.1
rows: 238
source: dat-export f583c80, the client's own tree file and poe2db's The_Genesis_Tree via tools/get.py
updated: 2026-12-27
---

> **The table is not in Git**, and first setup doesn't build it, because it needs Node.js to open the newest client's files:
> `python tools/get.py wombgift_tree` takes seconds. Run it again after a patch.

## Schema (`nodes.jsonl`, tables `wombgift_node`, `wombgift_effect`, `wombgift_link`)

| Column | Type | Meaning |
|---|---|---|
| id | text | The node's id in the client's tree |
| gift | text | Lavish, Ornate, Signet or Banded |
| name, text | text, list | As the game shows them |
| kind | text | small or notable |
| start | bool | The one node of its tree that can be taken first |
| effects | object | Client stat name and value |
| links | list | Ids of the nodes it is joined to |

Where a node is drawn isn't here: `projects/wombgift-planner/app/womb-map.js`.

## How to look things up

`python tools/ask.py get_wombgift_tree Banded --text Ravaging`.
