# Wombgift planner: the whole Genesis Tree, with what each node is worth

Id: `P-wombgift-planner` · Status: active

## Goal

The owner sees all four Genesis Trees at once, opens one, places points under the game's own rules and sees in chaos what each node adds, what the tree can still drop, and
what a gift is worth against its price and its Hiveblood. Found trees load as builds beside their own.

## Layout

| File | What it is |
|---|---|
| `app/womb-engine.js` | The sums: what a gift is worth with a set of points, what each node adds, the way to a node, the found trees (`FOUND`) and every estimate (`GUESS`). No page and no prices; also runs in Node |
| `app/womb.js`, `app/womb.css` | The view, `Views.wombgifts`, for the owner's [app](../app/README.md). Load `womb-engine.js` first |
| `tests/` | `test_wombgift_planner.py` runs `test_womb.js`: the sums, and the view in the app in Chromium, with a made-up tree (browser group of `tools/tests/run.py`) |
| [refs.md](refs.md) | Library pages used |

Addresses: `#wombgifts`, `#wombgifts--<lavish, ornate, signet or banded>`.

## Where each thing comes from

`python tools/wombgifts.py` writes `app/wombgifts/` in the private folder. `--help` says how to make each file.

| File | Holds | When to make it again |
|---|---|---|
| `game.json` | Nodes, links, places, outlines, point limits, Hiveblood, the suffix pools of rings, belts and amulets | A patch that changes the tree or jewellery modifiers |
| `art.json` | Pictures of the nodes, as data. Without it the view draws plain symbols | Never, unless the art changes |
| `prices.json` | Exchange prices, asks saved by hand, what gifts cost, each with its date | `prices` in a few seconds, also part of `tools/prices_refresh.py`; `set` and `set-gift` after a trade search |

The owner's points, builds and typed prices are one document in the app's store, `womb/mine`.

## How a gift is valued

- Items a gift = 1 + the extra-item chances; catalysts = items x (1 + the duplicate chances), which 1,152 logged gifts match. Shares of each catalyst come from
  1,316 logged gifts.
- A node that is taken is worth what the gift loses without it. A free node is worth what it would add to the points taken now, alone, so two nodes that need each other can
  each show nothing until one is taken. "› 3.3" marks a node that adds nothing itself but leads to 3.3 with the points left.
- Rare rings, belts and amulets: the chance that the suffixes hit the wanted lines, drawn from the modifier pool that is left after the node's minimum levels and blocks.
- On a choice node the option worth most counts until the owner picks one.

## What is only an estimate

- `GUESS` has them all, with what each was fitted to: the shares of ordinary orbs, of Greater and Perfect orbs, the weight of the tree's own minion and caster
  modifiers, of the three special amulets, and what better rolls add to a price. The view marks odds and prices from there with ~ and says how much of a tree's value rests on them.
- Prices of rares are asks, one price for a whole kind of item. Most of what a tree gives sells for less than its best roll.
- Revelatory gifts have no tree of their own, so they aren't here (library `endgame/genesis-tree`).
- `FOUND` was searched by hand and by swapping nodes at the prices of 27 December 2026. Search again when catalysts or minion rings move a lot.
