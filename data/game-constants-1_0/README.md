---
id: D-game-constants-1_0
title: Game constants, 1.0.0c
summary: All 257 client GameConstants (stun, freeze, electrocute, ailment, culling, stealth, trap, party...).
game_version: 1.0.0c
rows: 257
source: R-0560 (GameConstants, dat-export 11785c7) via tools/client_tables.py
updated: 2026-12-22
---

> **The tables are not in this repository** and the setup command can't build them. This page describes them and how to build them
> yourself. Tools that use them say so when they are missing.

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
