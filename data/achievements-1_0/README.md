---
id: D-achievements-1_0
title: Achievements and challenges, 1.0.0c
summary: All 113 achievements and league challenges: name, objective, how many sub-items, every sub-item (e.g. Liberator's 131 bosses).
game_version: 1.0.0c
rows: 113
source: R-0560 (Achievements, AchievementItems, AchievementSetsDisplay; dat-export 11785c7) via tools/client_tables.py
updated: 2026-12-22
---

> **The tables are not in this repository** and the setup command can't build them. This page describes them and how to build them
> yourself. Tools that use them say so when they are missing.

Sets: 1, 2, 3, 5, 7 are league Challenges (7 = Conquerors of Wraeclast, 1.0, ids `100*`); 6 and 8
are Achievements (6 = new 1.0 `FR*` rows, 8 = older carry-overs). Which older sets the 1.0 UI
still shows is not in the client tables.

## Schema (`achievements.md`, one table per set)

| Column | Meaning |
|---|---|
| Id | Client id |
| Name | Display name |
| Objective | Display text, plus flags: softcore only, hardcore only, items hidden (checklist not shown) |
| Needs | Sub-items needed (`all` when every item is) |
| Items | Every sub-item; `xN` = completions needed; unnamed items show their client suffix |

## How to look things up

`grep -i '<name or word>' achievements.md`.

## How it is built and refreshed

Built with D-world-areas-1_0 by `python tools/client_tables.py build`.
