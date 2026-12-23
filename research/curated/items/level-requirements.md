---
id: items/level-requirements
title: What level an item asks for
summary: An item asks for its base's level or 80% of its highest modifier's level, whichever is higher; item level doesn't count.
domain: items
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0556]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Required level = the higher of the base's own level and 80% of the level of its highest modifier, rounded down. The item
level printed on the item doesn't count. It fits 18 of 21 worn magic and rare items, and the other three can be explained [S-0556].

## Numbers

| Highest modifier level | Item asks for at least |
|---|---|
| 82 | 65 |
| 75 | 60 |
| 65 | 52 |
| 54 | 43 |
| 35 | 28 |

So a ring or amulet, whose base asks for nothing, is never above level 65 through its modifiers up to level 82.

## How it works

- Modifier levels are in `data/item-mods/` (`python tools/mods.py`); base levels in `data/item-bases/`.
- For levelling gear, pick lower tiers on purpose: one level 75 modifier makes a ring wait until 60.
- `tools/ingame_build.py` knows only a rare's item level, so it uses 80% of that: never too low, sometimes too high.

## Pitfalls

- PoB's own base levels can differ: it has Pearlescent Amulet at 30, the client's table drops it from 8 [S-0556].

## Open questions

- None open. Check in game: Ctrl+C any rare ring with advanced descriptions on, which name each modifier's tier.
