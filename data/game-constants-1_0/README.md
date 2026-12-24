---
id: D-game-constants-1_0
title: Game constants, 1.0.1
summary: All 261 client GameConstants (stun, freeze, electrocute, ailment, culling, stealth, trap, party...).
game_version: 1.0.1
rows: 261
source: R-0686 (GameConstants, dat-export f583c80) via tools/client_tables.py
updated: 2026-12-24
---

> **The tables are not in Git.** First setup builds them, and `python tools/get.py constants` does it again at any time.
> It gives 261 rows.

The client's own tuning numbers. `Effective` = value / divisor. Names are the client's; the
client does not say what each one does, so read a curated page (mechanics/buildup-and-stun,
mechanics/poison, mechanics/recovery...) before you interpret one.

## Schema (`constants.md`)

| Column | Type | Meaning |
|---|---|---|
| Id | text | Constant name, e.g. `FreezeDamageScale` |
| Value | int | Raw value |
| Divisor | int | Divide by this |
| Effective | number | Value / divisor |

## How to look things up

`grep -i '<word>' constants.md` (for example `Freeze`, `Culling`, `Stealth`, `Party`).
`Player` suffixes are the version that applies to players.

## How it is built and refreshed

Built with D-world-areas-1_0 by `python tools/client_tables.py build`.
