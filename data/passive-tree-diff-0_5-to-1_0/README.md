---
id: D-passive-tree-diff-0_5-to-1_0
title: Passive tree changes, 0.5 to 1.0.0
summary: Every new, removed, changed and relinked passive node (main tree and ascendancies) from 0.5 to 1.0.0.
game_version: 1.0.0
rows: 1962
source: tools/tree_diff.py on PoB data, vendor/pob-poe2.lock commit fe64d19f4060 (PoB 0.27.0)
updated: 2026-12-23
---

> **The tables are not in this repository** and the setup command can't build them. This page describes them and how to build them
> yourself. Tools that use them say so when they are missing.

## Files

| File | Use |
|---|---|
| `changes.md` | Readable list grouped by change type, main tree vs ascendancy, then kind. Grep a node or ascendancy name. |
| `changes.csv` | Same rows, for tools. |

## Schema (`changes.csv`)

| Column | Meaning |
|---|---|
| change | `new`, `removed`, `changed`, `relinked` (same node, connections differ) |
| what_changed | For `changed`: which of name, stats, kind, ascendancy, options differ |
| id | PoB node id (the game's passive skill id) |
| kind | keystone, notable, jewel socket, attribute, small, quest reward (campaign), ascendancy start |
| ascendancy | Ascendancy name, empty for the main tree |
| name_old / name_new | Node name in 0.5 / 1.0 (empty if absent) |
| stats_old / stats_new | Stat lines joined with ` \| `, then each choice of a choice node as `Choice <name>: <text>` |

## Counts

| Change | Main tree | Ascendancies |
|---|---|---|
| New | 481 (6 keystones, 101 notables, 48 jewel sockets, 12 attribute, 295 small, 19 quest rewards) | 91 (4 ascendancy starts, 51 notables, 36 small) |
| Removed | 96 (1 keystone, 19 notables, 76 small) | 13 small |
| Changed | 890 (3 keystones, 287 notables, 600 small) | 65 (43 notables, 22 small) |
| Relinked | 318 | 8 |

## How to read it

- Nodes are matched by id. GGG sometimes reuses an id for a different node;
  those show as `changed` with `name,stats` (e.g. Chayula's Embrace the
  Darkness -> Shared Teachings). Treat a full name+stats change as removed+new.
- Stat order is ignored; only real wording or number changes count.
- Class-variant options on switchable nodes (new in 1.0 with the new classes)
  show as `options` changes.
- Ignored: in 0.5 PoB stored Pathfinder's Traveller's Wisdom choices (Damage /
  Defences / Cost Efficiency) on every attribute node; 1.0 data doesn't. The
  notable itself is unchanged, so this is a data-format difference, not a
  game change.
- Group/position renumbering is ignored; `relinked` means the node's
  connections changed, so paths through it may differ.
- Source is PoB's tree data, not the game client. A few values may still be
  corrected upstream.
- A node with no name, or a new, removed or changed one with no text and no
  choices, is left out. Only an ascendancy's start may have a name alone.

## What changed on 2026-12-23 (PoB 0.25.0 to 0.27.0)

The first version was built from PoB's launch-day tree. The one before this
rebuild is in git history (commit edcae81). 14 rows went and 26 came.

| Rows | Why |
|---|---|
| -5 class starts (relinked) | PoB corrected their connections, and they match 0.5 again |
| -4 ascendancy starts (changed) | PoB had wrong names for Invoker, Lich, Warbringer and Gemling Legionnaire (such as "Master of the Elements"); they never changed |
| -2 Pathfinder smalls (removed) | Path of the Sorceress and Path of the Warrior are still in 1.0; PoB had lost them |
| -1 Path Seeker (changed) | the same: its choices are back |
| -1 The Mhacha's Gift (changed) | up to 2 Owl Feathers, as in 0.5; PoB said 3 at launch (conflict noted in D-ascendancies/spirit-walker) |
| -1 Self Sacrificing (changed) | the same effect in 0.5 and 1.0, only worded differently |
| +19 quest rewards | campaign rewards PoB now lists as nodes: Spirit skulls, boons, tattoos, relics |
| +6 Pierce nodes (changed) | Pierce chance became Surpassing chance: Piercing Shot, Clean Shot, Shrapnel and three small nodes |
| +1 Blood Mage small | Minion Damage, missing before |

247 other rows have new text. Nearly all are choice nodes that now show their
choices; the rest are PoB's own wording fixes, such as Shredding Force "up to 50%".

## Refresh

`python tools/pob_sync.py` (after `--update` if needed), then
`python tools/tree_diff.py 0_5 1_0`; update `rows`, counts and `source` above.
