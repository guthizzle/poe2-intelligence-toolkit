---
id: D-pob-facts
title: Path of Building's own facts
summary: What Path of Building's files say that no other table holds: the passive tree's drawing, gem ids, skill levels, which stats it counts.
game_version: 1.0.1
rows: 14271
source: vendor/pob-poe2.lock (pinned commit) via tools/pob_facts.py
updated: 2026-12-31
---

> **The tables are not in Git.** First setup builds them, and `python tools/get.py pob_facts` does it again at any time. Moving the pin (`python tools/pob_sync.py --update`)
> makes them old: the next tool that needs them builds them again.

These rows say how Path of Building sees the game, for the tools that write or read its build files. For what the game itself says, use the client's tables:
passives in [passives-1_0](../passives-1_0/README.md), gems in [skill-gems-1_0](../skill-gems-1_0/README.md), bases in [item-bases](../item-bases/README.md).

| File | Rows | What one row is |
| --- | --- | --- |
| tree.jsonl | 5459 | a place on the passive tree: group, orbit, links, options, lines |
| tree-parts.jsonl | 2260 | another part of the tree file: a group, a class, a jewel socket |
| skills.jsonl | 1844 | a skill: its levels, attack damage by level, stats of a support |
| bases.jsonl | 1811 | a base: sockets, weapon damage by type, what a flask gives back |
| gems.jsonl | 1245 | a gem as a build file names it, and the skills it gives |
| counted.jsonl | 1039 | a skill stat it counts. One that is missing changes nothing in its numbers |
| spectres.jsonl | 609 | a monster a Spectre or companion gem can be bound to |
| uniques.jsonl | 4 | a unique that takes jewels |

`python tools/pob_facts.py` has the readers. Functions ask those, never the files of Path of Building.
