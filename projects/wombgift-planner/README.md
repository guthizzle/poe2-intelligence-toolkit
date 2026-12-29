# Wombgift planner: the whole Genesis Tree, with what each node is worth

Id: `P-wombgift-planner` · Status: active

## Goal

The owner sees all four Genesis Trees at once, opens one, places points under the game's own rules and sees in chaos what each node adds, what the tree can still drop, and
what a gift is worth against its price and its Hiveblood. Found trees load as builds beside their own.

## Layout

| File | What it is |
|---|---|
| `app/womb-engine.js` | The sums: what a gift is worth with a set of points, what each node adds, the way to a node. It holds no rate, level or price; also runs in Node |
| `app/womb-map.js` | Where each node is drawn and the outline round each tree. Only the drawing. The client's layout, with cramped nodes moved apart (`ROOM` in `tools/wombgifts.py`). A node a patch added is put beside one it is linked to |
| `builds.json` | The found trees: node ids, name and gift level |
| [`farming.sql`](../../schema/farming.sql) | The table `wombgift_search`: which saved trade search gives the price of each rare item and gift |
| `app/womb.js`, `app/womb.css` | The view, `Views.wombgifts`, for the owner's [app](../app/README.md). Load `womb-engine.js` and `womb-map.js` first |
| `tests/` | `test_wombgift_planner.py` runs `test_womb.js`: the sums, and the view in the app in Chromium, with a made-up tree (browser group of `tools/tests/run.py`) |
| [refs.md](refs.md) | Library pages used |

Addresses: `#wombgifts`, `#wombgifts--<lavish, ornate, signet or banded>`.

## Where each thing comes from

Rates, nodes and links are tables of the game database, empty in a fresh copy. Agents read the same rows, with `get_wombgift_rates` and
`get_wombgift_tree` of `tools/ask.py`.

| Data | Table | Filled by | From |
|---|---|---|---|
| Points, Hiveblood, lowest levels, logged births, estimates | `wombgift_rate` | `python tools/get.py wombgift_rates` | Pinned client tables, R-0717, `endgame/wombgift-odds` |
| Nodes, what they do, links | `wombgift_node`, `wombgift_effect`, `wombgift_link` | `python tools/get.py wombgift_tree` | The newest client, poe2db for the texts |
| Prices of currency | `prices.json` | `python tools/wombgifts.py prices`, also part of `tools/prices_refresh.py` | The official exchange feed |
| Prices of rares and gifts | `prices.json` | the same | The middle of the ten cheapest asks in the newest saved search named in `wombgift_search` |

`wombgifts.py` writes the tables out as `app/wombgifts/game.json` in the private folder, because the page can't open a database. After a patch: move
the pins, run both get commands and `wombgifts.py page`. Only a tree that was rearranged needs `wombgifts.py map`.

The owner's points, builds and typed prices are one document in the app's store, `prefs/womb`.

## How a gift is valued

- Items a gift = 1 + the extra-item chances; catalysts = items x (1 + the duplicate chances), which 1,152 logged gifts match. Shares of each catalyst come from
  1,316 logged gifts.
- A node that is taken is worth what the gift loses without it. A free node is worth what it would add to the points taken now, alone, so two nodes that need each other can
  each show nothing until one is taken. "› 3.3" marks a node that adds nothing itself but leads to 3.3 with the points left.
- Rare rings, belts and amulets: the chance that the suffixes hit the wanted lines, drawn from the modifier pool that is left after the node's minimum levels and blocks.
- On a choice node the option worth most counts until the owner picks one.

## What is only an estimate

- Rows of `wombgift_rate` with evidence `estimate`: shares of ordinary orbs, of Greater and Perfect ones, of the three special amulets, and the weight of the tree's
  own minion and caster modifiers. `endgame/wombgift-odds` says what each rests on. The view marks them with ~ and says how much of a tree's value they carry.
- Prices of rares are asks, one price for a whole kind of item. An item nobody has searched has no price and counts as nothing until one is saved or typed:
  `python tools/wombgifts.py missing` lists them.
- Nodes that only improve rolls show no worth: nobody has measured what better rolls add to a price.
- Revelatory gifts have no tree of their own, so they aren't here (library `endgame/genesis-tree`).
- `builds.json` was searched by hand and by swapping nodes at the prices of 27 December 2026. Search again when prices move a lot.

## Keeping it fast and still

- The pictures (grey copies, gold, purple and white glowing frames, the nest) are made once in `prepare()`. Raise `LOOK` when it makes other ones. CSS filters, opacity fades and `<use>` on nodes made every hover slower and moved the pictures by part of a pixel.
- A zoom is laid out at its last size before it starts and then only scaled, so nothing shifts when it ends. Only the open tree is laid out again.
- The last tree, pictures and prices are kept on the device (IndexedDB `app-womb`) and shown first; the files are read after that, one at a time, and the page is only rebuilt when the tree changed.
- Each node has one fixed place for its number (`spots()`), chosen once per screen size and part of the drawing. Placing them again at every zoom made them flicker and change sides.
- Zoomed in, a number grows less than its node (`shrink()`).

## Using it

- A click takes a node or takes it off. A node with options is taken with its best one, and the click opens the list with what each option is worth; its point comes off with the button there. Saved builds keep the options.
- A tooltip is the node's name and the game's own text, nothing else (the owner, 27 December 2026). The value stands beside the node.
- Save shows while the points, options or level differ from the saved build. It updates an own build and asks for a name for anything else.
- Turning the wheel, or pinching, past the end of the zoom gives a little and then goes through: out of a tree to all four, or into the tree under the pointer (`turn()`, `squeeze()`).
