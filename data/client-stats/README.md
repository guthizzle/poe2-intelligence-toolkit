---
id: D-client-stats
title: Client stats, 1.0.1
summary: All 30,201 stats of the client, the pieces that modifiers, passives and buffs are made of, by the client's own names.
game_version: 1.0.1
rows: 30201
source: dat-export f583c80 (Stats) via tools/client_tables.py
updated: 2026-12-29
---

> **The tables are not in Git.** First setup builds them, and `python tools/get.py client_stats` does it again at any time.

Table `client_stat` of the game database. `modifier_stat`, `atlas_passive_stat`, `wombgift_effect` and `buff_stat` point at it, so one question finds everything
that gives a stat: `python tools/db.py sql "select buff_id from buff_stat where stat = 'attack_speed_+%'"`.

## Schema (`stats.tsv`)

| Column | Meaning |
|---|---|
| id | The client's name. `+%` adds to others of its kind, `+%_final` multiplies |
| semantic | The client's number for what is measured. Read from the names, not documented: mostly 1 a percentage, 3 a number, 4 yes or no |
| local, weapon_local | 1: works on the item it stands on, or on that weapon |
| virtual | 1: worked out from other stats |
| not_for_minions | 1: can't be given to minions |
