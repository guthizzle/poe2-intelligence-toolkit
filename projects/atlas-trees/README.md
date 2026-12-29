# Atlas trees: the game's atlas tree, with an order for each farm

Id: `P-atlas-trees` · Status: active

## Goal

The owner opens their app beside the game and takes atlas points one after the other: the tree looks as it does in the game, each farm has its order, the option to
pick, its tablets and its maps. The game can't import an atlas tree (`endgame/atlas-tree`), so this replaces the import.

## Layout

| File | What it is |
|---|---|
| [`farming.sql`](../../schema/farming.sql) | The farms, as tables: name, why, tablets, maps, master, and for each tree the nodes to head for in order, what to leave out, the option to pick (`null`: any) and what the order rests on (`basis`). Nothing else says what to take |
| `app/atlas.js`, `app/atlas.css` | The view, `Views.atlas`, for the owner's [app](../app/README.md) |
| `tests/` | `test_atlas_trees_page.py` runs `test_atlas.js`: the view in the app in Chromium with a made-up tree (browser group of `tools/tests/run.py`) |
| [refs.md](refs.md) | Library pages used |

Addresses: `#atlas`, `#atlas--<farm>`, `#atlas--<farm>--<main, temple, breach, delirium, ritual, abyss or expedition>`.

## Where each thing comes from

| Data | Where | Filled by | From |
|---|---|---|---|
| Nodes, options, links, conditions, places | Tables `atlas_node`, `atlas_option`, `atlas_link`, empty in a fresh copy | `python tools/get.py atlas_tree` | The newest client's tree and texts, pinned client tables, poe2db for the node texts |
| Farms | `atlas_farm`, `atlas_farm_tree`, `atlas_farm_node`, `atlas_farm_pick` | By hand, in `schema/farming.sql` | The library; orders without a guide behind them are judgement, and `basis` says so |
| What the page reads | `app/atlas/atlas.json` in the private folder | `python tools/atlas_trees.py page` | Both of the above. The way between two goals is worked out: the fewest points, open nodes before locked ones |
| Pictures | `app/atlas/*.webp`, `icons.json` in the private folder | `python tools/atlas_trees.py art` | The newest client. The game maker's: never in Git |

After a patch: `get.py atlas_tree`, then `atlas_trees.py art` and `page`; both stop when a farm names a node or an option the game no longer has.
The owner's points are one document in the app's store, `prefs/atlas`: a number for each tree, so the main tree's count is shared by all farms.

## Keeping it still

- Everything on the canvas is drawn from one camera (`view`), and nothing is drawn while nothing changes. Hovering lights the frame's own shape behind it and changes nothing else.
- A number has one place beside its node, chosen once for a window size (`numbers()`), whatever is taken and however far it is zoomed. In a low window the main tree's later numbers come with the zoom.
- The wheel glides. Past the end of the zoom it gives a little and then goes through, out to all trees or into the one under the pointer; so does a pinch.
- On a phone a node's card covers the list, or stands on top when it would cover its own node.

## Limits

- 75 points take the whole main tree, so farms differ there only in the order and in the options picked.
- The page doesn't know what a character has in the game: the owner presses what they took.
