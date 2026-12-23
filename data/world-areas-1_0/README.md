---
id: D-world-areas-1_0
title: World areas, 1.0.0c
summary: Every 1.0 client area (558): act, area level, kind, waypoint, bosses, connections, how hidden ones are reached.
game_version: 1.0.0c
rows: 558
source: R-0560 (WorldAreas, dat-export 11785c7) and R-0521 (reach notes) via tools/client_tables.py
updated: 2026-12-22
---

> **The tables are not in Git.** `python tools/setup_toolkit.py` builds them on your machine from Path of Building
> ([governance/setup.md](../../governance/setup.md)). Counts, sources and samples on this page describe the fuller build from client data;
> a Path of Building build has slightly fewer rows, and mod weights are mostly unknown in it.

Campaign shape (from R-0560): six acts, towns Clearfell Encampment, The Ardura Caravan,
Ziggurat Encampment, Kingsmarch, The Hideaway, All That Remains; campaign area levels Act 1 1-15,
Act 2 16-31, Act 3 33-45, Act 4 46-53, Act 5 54-60, Act 6 61-64; endgame starts at 65.

## Look things up

| You know | Open |
|---|---|
| An act | [by-act/INDEX.md](by-act/INDEX.md), then one act page: every area by level with its boss, waypoint and exits |
| An area or boss name | `grep -i '<name>' areas.tsv` |
| A map's level or boss | grep [by-act/endgame.md](by-act/endgame.md) |

## Schema (`areas.tsv`)

| Column | Type | Meaning |
|---|---|---|
| row | int | WorldAreas row |
| id | text | Client id (G1_2 = Act 1 area 2; Map* = endgame map; Conquerors_* = 1.0 league areas) |
| name | text | Display name |
| act | int | 1-6 campaign, 10 endgame (utility rows default to 1) |
| level | int | Area level |
| kind | text | campaign, town, map, conquerors, trial, expedition, hideout, dev (test/[DNT]/world-map rows), other |
| waypoint | 0/1 | Has a waypoint |
| parent_town | text | Area id of the town it hangs off |
| connections | text | `;`-separated area ids it links to |
| bosses | text | Declared boss monsters (`; `-separated) |
| reach | text | How an unusual area is reached (R-0521's 68-row audit), else empty |

## How it is built and refreshed

`python tools/client_tables.py capture --csv <dat-export csv> --date <date>` lands the raw
tables; `python tools/client_tables.py build --date <date>` writes this folder. Bump the
date (raw is immutable) and the raw id in the tool when the client changes.
