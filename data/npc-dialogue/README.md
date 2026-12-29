---
id: D-npc-dialogue
title: NPC dialogue options, 1.0.1
summary: All 2,650 dialogue options of the client with their NPC, script and the quest flags that open, close or switch them off.
game_version: 1.0.1
rows: 2650
source: dat-export f583c80 (NPCTalk, NPCs, QuestFlags) via tools/client_tables.py
updated: 2026-12-29
---

> **The tables are not in Git.** First setup builds them, and `python tools/get.py dialogue` does it again at any time.

Tables `npc_line`, `npc_line_flag`, `npc` and `quest_flag` of the game database. A line that needs the flag `NEVER_SET` is switched off (R-0691, S-0584): 226 of them.

Every switched-off line, or with another flag every line behind that one:

`python tools/db.py sql "select l.id, n.name, l.text from npc_line l join npc n on n.id = l.npc_id join npc_line_flag f on f.line_id = l.id where f.kind = 'needs' and f.flag = 'NEVER_SET'" --limit 300`

What isn't here: the words the NPC answers, checks the server makes, and objects in the world. The few objects switched off by the same flag are listed in R-0692.

## Schema

| File | Columns |
|---|---|
| `lines.jsonl` | id (the row in the client's NPCTalk), npc, text (the option), script, flags: `needs`, `blocked by`, `sets` |
| `npcs.tsv` | id, name, flag (the quest flag the client keeps with that NPC) |
| `flags.tsv` | id: every quest flag of the client |

The three flag columns have no name in the export (`[rid]_28`, `_44`, `_60`); what they do is read from lines that need each other's flags (R-0691, R-0693).
