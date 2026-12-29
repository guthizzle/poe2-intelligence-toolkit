---
id: D-buffs
title: Buffs and debuffs, 1.0.1
summary: All 3,677 buffs and debuffs of the client with the stats each gives, its limit, and the number for what a second one does.
game_version: 1.0.1
rows: 3677
source: dat-export f583c80 (BuffDefinitions, Stats) via tools/client_tables.py
updated: 2026-12-29
---

> **The tables are not in Git.** First setup builds them, and `python tools/get.py buffs` does it again at any time.

Tables `buff` and `buff_stat` of the game database. How two buffs combine: look whether they give the same stat (they add up), and whether its name ends in `_final` (it multiplies).

`python tools/db.py sql "select b.id, b.merge_mode, s.kind, s.stat from buff b join buff_stat s on s.buff_id = b.id where b.name in ('Onslaught', 'Tailwind')"`

The strength of a buff isn't here: the skill or item that applies it says it.

## Schema (`buffs.jsonl`)

| Column | Meaning |
|---|---|
| id, name, text | The client's id, and what the player reads. Hidden ones often have neither name nor text |
| hidden, ends_on_death, from_skill | 1 for yes |
| merge_mode | The client's number for what a second one of the same kind does. It gives no names. Seen: 13 ignite, chill, shock and Onslaught; 11 poison; 4 charges; 6 curses; 14 marks |
| most | How many at once, where the client has a limit |
| category | The client's number. Seen: 1 buff, 2 ailment or debuff, 3 charge, 5 curse, 18 hidden |
| works_by | The client's code behind it, where it isn't only stats |
| count_stat, most_stat | The stats that hold how many you have and how many you can have |
| stats | By kind: `gives` (its value comes from what applies it), `gives fixed`, `flag` (switched on while it lasts), `on you` (what modifiers check to know you have it) |

Column names are the export's own reading of the client; `merge_mode`, `category` and the four kinds are read from the rows, not documented.
