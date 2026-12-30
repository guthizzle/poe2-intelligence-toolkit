---
id: "0067"
title: What PoB leaves open counts at its worse side
summary: Bonuses tied to a hit taken, a recent crit or an item's level count as the build really gets them, in every tool.
status: working
date: 2026-12-30
---

## Context

Searches picked passives and items for numbers a character never sees: evasion that ends with the first hit, critical damage for those who haven't crit in 4 s on a build that crits every
second, a granted skill at level 20 that needs item level 90. Reviewers found each by hand in one practice build after another.

## Decision

`tools/pob/server.lua` settles these for every tool, so no search has to know them:

- `ehp` is the lower of effective life before the first hit and in the 4 s after one. `ehp_unhit` and `ehp_hit` hold both, and build_check.py names them where they differ.
- A line that needs no critical hit in the last 4 s counts for nothing when the build has one in that time more than nine times in ten.
- The skill an item grants is held to the item's level (combo C-179850532946922424). An item that names none counts as level 86, the best that drops.

A Mageblood is priced by its own four Legacies from saved listings (`tools/unique_copies.py`), and has no price when none is saved: the cheapest of any kind says nothing about a rare set.

## Consequences

- Effective life of a saved build with such a line can read lower than when it was saved.
- A build with one of these lines takes about twice as long for each try, as its defences are worked out in both states.
- That an item without a level drops at 86 is our choice. Every item level from 84 to 89 gives the same skill level.
