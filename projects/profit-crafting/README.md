# Profit crafting

Id: `P-profit-crafting` · Status: active

## Goal

Find crafts that sell for more than they cost: rare gear made with currency first, tablets as a side income. Exchange
swaps don't count. All prices are in divines.

## Layout

- [crafts.json](crafts.json): crafts with steps, costs and odds, each marked measured, sourced or estimated. It names
  prices; the values are in your saved prices. Read by `python tools/craft_profit.py`.
- [weapon-crafts.json](weapon-crafts.json): rare weapon crafts with steps, the base to buy and the price row for each
  damage band. Scored by `python tools/weapon_craft.py list|show|batch`.
- [sale-pace.json](sale-pace.json): inferred sales a day on seven bases, behind `python tools/craft_profit.py pace`, which ranks
  crafts by profit a day and caps the batch.
- [tablets.json](tablets.json): odds, price names and stash searches for tablet types. Scored by
  `python tools/tablet_craft.py list|show|risk|strings`.
- [sales.py](sales.py): merges pulls of a sales history and shows what sells. Keep the merged file in your private data folder.
- [refs.md](refs.md): library pages used.

A fresh copy has no prices, so nothing can be scored until you save some: `python tools/prices_capture.py` for currency,
`python tools/prices.py add` for a price you looked up. The recipes and odds are from December 2026 (1.0.0c).

## Updating

- **Prices**: `python tools/prices.py age` shows what is old, and `prices.py diff` which crafts changed rank. Searches for
  items go only through `tools/trade_service.py` ([governance/trade-access.md](../../governance/trade-access.md)).
- **Sales**: save your own trade history as JSON and run `sales.py merge`. Never save cookies or buyer names.

## Rules

- Agents on this sub-project form their picture of the game from the library first and cite harness ids
  (brief: `governance/agent-brief.md`).
- New knowledge found here is landed in `research/raw/`, not kept here.
