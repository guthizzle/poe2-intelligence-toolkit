---
id: "0069"
title: Own sales prove a craft, but never rank it
summary: A craft without own sales is ranked by the same numbers as any other, called unproven and made once or twice first.
status: accepted
date: 2026-12-30
---

## Context

The craft list kept coming back to one base the owner had sold before, though few characters wear it. The owner said that leaning on what was sold before is safe, but that no new craft
is ever found that way (chat, 2026-12-30). Three things did it:

- Crafts without own sales were ranked as if their items sold for a third less, which took half to nine tenths of their profit.
- Three checks refused only crafts without own sales: "nothing left at a third less" (57 of 208 saved crafts), "hardly ever loses" (53) and "stops half way" (65).
- Nothing in the list said how many characters wear such an item.

## Decision

- `craft.py best` ranks by profit for an hour of the owner's time. Whether own sales back the price changes nothing in the order.
- What is still unproven is said beside a craft (`craft_buyers.doubts`), never used to refuse it. "Stops half way" now holds for every craft, unless going on and saved items with as much room
  both say that stopping is right.
- Every craft shows how many characters wear a rare of its kind and of its base. `best --kinds` gives one craft for each kind of item, as crafts of one kind share their buyers.
- An unproven craft is made once or twice first. What it sells for goes in with `sold.py` and `craft.py tried`, and the price model learns from it.

## Consequences

- Some unproven crafts will be wrong about their price. One or two of each keep that small.
- A price that looks too good still has to pass separate readers and a fresh price search before anybody buys for it.
