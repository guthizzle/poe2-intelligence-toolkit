---
id: S-0212
title: Skill cost order of operations, Archmage and conversion
summary: Archmage cost is added before support multipliers (tooltips fit); doubling hits the whole; conversion drops % mods.
domain: mechanics
from: [R-0220, R-0222, R-0223, R-0224, R-0090]
game_version: 1.0.0
status: curated
---

## Claims

- In-game tooltips (0.2.0): Spark base 119, supports 1.15 x 1.2^4: 283;
  with Archmage (6.2% of 1908 Mana): 565; with Eldritch Battery too (3047
  Mana): 1468. Only "(base + Archmage) x support product, floored, then x2"
  gives both numbers. (0.2.0) [R-0223]
- PoE1 3.25.0 Hotfix 7: Archmage's added mana cost was fixed to be added
  before multipliers, not after. (PoE1 3.25.0) [R-0224]
- PoB applies: support product (floored to 4 digits), x (base + added
  cost), floor, x increased, x each more, / efficiency, round, + flat. This
  matches the tooltip numbers above. (1.0.0) [R-0222] [R-0223]
- 1.0 notes change many support cost multipliers but not the cost
  calculation. (1.0.0) [R-0090]
- Stat Conversion glossary: a converted stat scales with percentage
  modifiers to the new stat, not the old. Blood Magic converts "Skill Mana
  Costs ... to Life Costs". So mana-only cost modifiers stop applying once
  converted. (1.0.0) [R-0220]
- No glossary entry defines cost or its order. (1.0.0) [R-0220]

## Conflicts

- Forum posters read the 0.2 numbers as "Archmage after supports" [R-0223
  posts] vs the arithmetic, which only fits "before" [R-0223 check]. The
  arithmetic wins.

## Gaps

- Where increased cost, "less cost" and efficiency sit relative to each
  other is not tested, but they are all multipliers, so order only moves
  rounding by about 1 point.
