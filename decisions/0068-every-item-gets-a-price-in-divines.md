---
id: "0068"
title: Every item gets a price in divines
summary: No label stands in for a price; past the saved listings the price grows with how far past them the item is.
status: accepted
date: 2026-12-30
---

## Context

Decision 0066 answered some top items with "one of a kind", "mirror tier" or "only a minimum" and gave no price. The owner said that every item is to be priced, the top ones too
(chat, 2026-12-30). The rest of 0066 stands: how near an item is to the best its base can roll still comes from the rolls, never from a list of bases or mods.

## Decision

- `item_value.py` gives every rare one price in divine orbs, a range and how sure it is. It never answers with a label, and never falls back on the price of weaker items without raising it.
- An item whose damage or defence is past both its base's natural best and everything saved of its kind is priced from the saved ones, then raised by e^(19 x how far past). `best_of_its_kind`
  in the answer says how much that did and why. Confidence is then VERY LOW and the range wide.
- Other top items get no raise of their own.

## Consequences

- 1,039 near-top saved items were priced with every item as good or better hidden. The middle estimate was 1.08 times under the ask, half were within 1.47 times and 8 in 10 within 2.48.
  So a raise for all top items would have made them worse.
- The raise rests on about a dozen items, two of them robes, and one body armour asks far less than it says. It is the weakest part: more items past their natural best will move the 19.
- Rejected: a fixed "a mirror" for such items, because it says the same of an item just past the best and of one far past it.
