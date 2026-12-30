---
id: "0066"
title: Top items are held against the best their base can roll
summary: Mirror level comes from the best possible rolls and what buyers pay for, never from a list of bases or mods.
status: accepted
date: 2026-12-30
---

## Context

A sanctified robe with more energy shield than its base can roll was priced at 28 divines, because the saved listings held nothing like it and only weapons were compared with the best
of their base. One sort of bow had a rule of its own. The owner said that no such rule should be needed: the best possible rolls, passed by sanctifying, should make it clear that an item
is one of a kind (chat, 2026-12-30).

## Decision

- `value_model.standing()` says how near an item is to the best its own base can be: its damage or defence as a share of the most the base can roll, and each other line against its best
  natural roll, counted by how much buyers pay for that line (decision 0058). Six is perfect. Lines nobody wants count for nothing, however high.
- `item_value.top_of_kind()` gives no ordinary and no quick-sale price in three cases. The saved listings as good as the item ask a mirror or more in the middle. Or it is past what its base
  can roll, with good other lines, and nothing as good is saved: then it is one of a kind, at least a mirror. Or nothing as good is saved, short of that: only a minimum.
- Direct matches must have a like share of the base's most damage or defence, so a top item is no longer averaged with weak ones that share its lines.

## Consequences

- Of 9,565 saved listings, each held against the others, the two mirror answers fit 12 items: 6 asked a mirror or more, 6 asked 1,050 to 2,700 divines, none less.
- An unseen robe of the same sort, read later, asked 2,000 divines. The old way said 40, this one says one of a kind.
- Learning is not changed much elsewhere: estimates are 1.59 times off under 20 divines instead of 1.60, 1.42 as before from 20 to 150, and 1.66 instead of 1.77 above 600.
- A line of asks says little about one dear item, as owners overprice. Tests of the top read the cheapest items of a given quality, not those that ask a given price.
- Changed by decision 0068: the three answers without a price are gone, and every item gets one. How an item is held against its base stands.
