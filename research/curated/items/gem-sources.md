---
id: items/gem-sources
title: Where a gem comes from
summary: An Uncut Gem of level N makes any gem of tier N or lower; others come from uniques, ascendancies or nowhere.
domain: items
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0555]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

A gem's **tier** is the lowest Uncut Gem level that can make it [S-0555]. Look it up with
`python tools/find.py --open gem/<name>` ("Tier", "source"). Tier 0 can't be made from an Uncut Gem at all.

## Numbers

| Kind | Tiers in 1.0 | Uncut gem |
|---|---|---|
| Skill gems (215) | 1, 3, 5, 7, 9, 11, 13 | Uncut Skill Gem of that level or higher |
| Spirit and meta gems (75) | 1 to 14 by gem | Uncut Spirit Gem |
| Support gems (486) | 1 to 5 | Uncut Support Gem |
| Lineage supports (88) | none | found or traded as themselves |
| From an item (185) | none | the unique or base that grants it |
| From an ascendancy (81) | none | the ascendancy passive |

Counts and sources: D-skill-gems-1_0, column `source`. Another 36 rows marked `gem` have no tier: old names and removed gems, not
something to look for.

## Pitfalls

- **Source "other"** (117 gems) is a leftover group: 86 supports, mostly removed, renamed or never released, and 31 skills that
  something else makes, some of them much played (Grim Pillars, Bitter Dead, Remnants of Kalguur). Before using one, put it in the
  build and run `python tools/obtainable.py <build file>`.
- **No known source in 1.0:** Cast on Melee Kill, Cast on Melee Stun, Cast on Death, Cast when Stunned, Cast when Damage
  Taken, Cast while Channelling and Curse on Block. The gem data says "item" for some of them, but no item can grant them
  [S-0555]. Cast on Shock, Freeze and Ignite can appear only as a skill an item grants.
- The Hooded One turns a gem back into an uncut gem of its type and level for gold, except gems no Uncut Gem can make [S-0555].

## Open questions

- None open. Which monster drops which uncut gem isn't in the client's tables and nobody has published it.
