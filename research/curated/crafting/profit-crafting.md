---
id: crafting/profit-crafting
title: Crafting for profit: tablets, fractures and how to judge a craft
summary: Which crafts make money and why: Irradiated Tablets with one search string, fracture margins, bankroll and stop rules.
domain: crafting
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0262, S-0031, S-0263]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Rare gear: see crafting/weapon-crafts-for-profit. This page covers tablets, fractures and judging any craft.

Other tablet types, some better: crafting/tablets-for-profit. Finishing **Irradiated Tablets** pays a little on a small bankroll: about +4.5
divines per 100 blanks at 22 December prices if everything sells at 67.5% of its ask (the assumption every craft tool
uses since 23 December; at 90% it was +9 to +10). It is hard to go broke, because misses still sell. At those prices every fracture the tool lists loses money. Prices move daily: `python tools/craft_profit.py list` scores
every craft at the newest saved prices and says how old they are. [S-0262]

## The tablet recipe

1. Transmute and augment normal Irradiated Tablets with basic orbs. Every tablet mod has one
   tier, so greater and perfect orbs add nothing.
2. Stash search `"random mod|sed eff"`. Regal then Exalt the matches. A magic tablet with the random
   modifier is listed higher than most finished ones, so try to sell it first.
3. Alchemy everything else. It works on magic items and rolls 4 new mods. [S-0031]
4. Search the same string again, then `"of rare mon" "monster rarity"`, and price the matches.
5. Sell the rest at about 2 chaos. A 3-to-1 only wins when a dud brings less than about 1.2 chaos.

Buying magic tablets that already have Monster Effectiveness and doing only the
Regal + Exalt pays about the same, +4.6 per 100, with fewer duds. [S-0262]

| Rare, 10 uses left | Chance per blank |
|---|---|
| Random modifier + Effectiveness | 0.4% |
| Random modifier | 2.5% (+1.4% as magic) |
| Effectiveness + Rare Monsters | 1.2% |
| Effectiveness + Monster or Item Rarity | 3.8% |
| Rare Monsters + Monster Rarity | 1.1% |
| Anything else | 90% |

What each sells for: `python tools/prices.py show "Irradiated Tablet rare, 10 uses"`.

## Judging any craft

- **Expected profit** = chance of each result x its price, less the whole stake. Count what a miss
  still sells for: it is often half the income.
- **Use exact-roll prices.** An any-roll average says nothing about an item bought for one mod.
- **Use the newest price and check it against its average**: `python tools/prices.py history "<item>"`.
  One far from its average can swing back before you sell.
- **Asking prices are not sales.** The craft tools assume 67.5% of the ask. Check that listings disappear.
- **Weights**: `python tools/craft_profit.py odds amulet "Level of all Melee" --min 3 --floor 70`. It
  refuses pools whose weights are placeholders.
- **Bankroll**: with a small edge, one in four odds and 5.6 divines a try, 20 divines doubles 48% of
  the time and is lost the rest. Keep one try under about 5% of the bankroll for that kind of craft.

## Pitfalls

- Tablets with few uses left look cheap in searches. Filter for 10 uses.
- The Fracturing Orb needs 4 mods that can be fractured, so a hidden desecrated mod no longer
  improves the odds (crafting/desecration-and-forgemarks).
- Raw material prices move: Aldur's Legacy rose 45% in two days, so a rune craft can win or lose
  on timing alone.

## Open questions

None open. Tablet weights are unpublished; the counted range above is the best evidence, and a
long sales history would check it.
