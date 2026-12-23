---
id: crafting/tablets-for-profit
title: Which tablet types to roll for profit
summary: Tablet types ranked by profit per 100 blanks (Ritual and Temple lead), wanted mods, tested stash searches.
domain: crafting
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0531, S-0262]
updated: 2026-12-22
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

**Ritual and Temple Tablets beat Irradiated**, and Delirium matches it when all results sell at 67.5% of the ask;
Expedition is about break-even, Abyss loses a little, and Breach and Overseer aren't worth rolling. Current ranking and profit at the newest saved
prices: `python tools/tablet_craft.py list`. One type in full: `show Ritual`. Spread of a batch:
`risk Ritual --blanks 100`. [S-0531]

## Method

Same as crafting/profit-crafting: Transmute + Augment, search, Regal + Exalt what lights up, Alchemy
the rest, search again, price the hits. Only the search changes. The value is in **suffixes**.

| Type | Search after both steps | What sells |
|---|---|---|
| Ritual | `"allow\|be omens\|random mod"` | extra Favour rerolls (`"allow"`) is the jackpot; Omens with Tribute (`"be omens" "sed trib"`) or cheaper Reroll (`"be omens" "ling favours at"`) are mid hits |
| Delirium | `"crum\|que bo\|ring mir\|or shard\|random mod"` | two of Simulacrum Splinters, Unique Bosses, Fracturing Mirrors, Mirror Shards |
| Temple | `"nal crys\|random mod\|nal rare mod"` | additional Crystal; the other two are small hits |
| Expedition | `"nal verisium r\|random mod"` | additional Verisium Remnant |
| Irradiated | `"random mod\|sed eff"` | crafting/profit-crafting |

(A backslash before `|` above is only table formatting.) Delirium pricing after the last step, best
first: `"or shard" "que bo|ring mir"`, `"crum" "que bo|ring mir|or shard"`, `"que bo" "ring mir"`,
`"or shard"`. `python tools/tablet_craft.py strings` tests every search against every possible mod
combination.

"1 additional random Modifier" sells on every type and sells best **magic**, so list it without Regal +
Exalt: about 2 divines on Delirium and Abyss, a few chaos on the others. "Unique Monsters have 1
additional Rare Modifier" is a small hit on Temple only. [S-0531]

## How they differ

- **Ritual**: about 6 jackpots per 100 blanks carry most of the profit, so batches swing widely and a
  small one can lose. Cheapest copies sell within minutes. [S-0531]
- **Delirium**: about 20 pairs per 100 and steady, but blanks cost most, and most of the profit
  depends on selling the misses at close to the blank price. [S-0531]
- **Temple**: about 17 hits per 100 on almost no stake. The best return on money. [S-0531]
- **Buying magic tablets** that already have a wanted Delirium suffix, or Omens on Ritual, then Regal
  + Exalt also pays; `show` prints the profit each.

## Pitfalls

- Asks, not sales: the tool assumes 67.5% of the ask, like every craft tool. Try `--duds 0` to see a type without selling its misses.
- Odds are counted from biased listings, not published weights. `list` shows low, middle and high.
- Blank prices move within the hour (Ritual rose about 18% between 17:18 and 18:13 on 22 December). `show Temple --blank 3c`
  scores a type at today's blank price and prints the most a blank may cost.
- Filter for 10 uses left when buying or comparing.

## Open questions

None open. The best odds are in S-0531; the check is the hit count of the next 300 Ritual blanks:
about 18 extra-reroll tablets expected, and under 10 means the low odds are right.
