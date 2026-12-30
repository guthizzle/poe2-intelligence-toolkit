---
id: "0058"
title: The saved listings say which lines are valuable
summary: Which modifiers are worth money is learned from the saved listings, never from a list written by hand.
status: accepted
date: 2026-12-30
---

## Context

The price tools held three lists of words, written by hand, of lines that make an item valuable. A line outside them counted for little when items were compared. The lists left out
82 lines that the listings show to be dear on some kind of item, such as % increased Strength on amulets, and held some that do little, such as item rarity on boots. The owner said
no modifier should be left out on a feeling, and that all of it should come from data (chat, 2026-12-29).

## Decision

- `tools/line_worth.py` learns from all saved listings what each line multiplies a price by on each kind of item, and how sure that is. `item_value.py`, `value_model.py`, `price_match.py`,
  `listings.py`, `price_error.py` and `market_report.py` ask it, and hold no list of good lines.
- A key line, one that an item must share to be a match, at least doubles the price even at the low end of what the listings allow.
- A line seen only on other kinds of item is judged by those. A line nobody has saved is reported as missing from the price. It is never called worthless.
- Skill levels, damage and defences are still named in the code, because they are counted in their own way: whole levels, and totals of the item.
- No line is excepted by hand. Mirror tier is said only for a bow like the one the owner knows to be mirrored (chat, 2026-12-30), and it takes both the modifiers and the rolls: three top
  physical prefixes, attack speed, projectile skill levels, critical hit chance and extra projectiles, each at 95% of its best roll or more. Other suffixes as good don't count, nor do
  these at lower rolls. Any other weapon is priced by the listings.

## Consequences

- On 9,475 listings priced without themselves the estimates are 1.48 times off in the middle instead of 1.50, and 8 in 10 are within 2.49 times instead of 2.61. Amulets with % increased
  attributes: 1.65 instead of 1.98. Against 116 of the owner's sales there is no difference
  beyond chance: similar items alone came a little closer, and with the direct matches the middle was a little further off (1.66 times instead of 1.46, 8 in 10 within 2.45 instead of 2.53).
- The worth is learned anew when listings are saved, about 20 seconds more on top of a minute or two.
- Saved searches look for good items, so a line often searched for looks somewhat dearer than it is.
