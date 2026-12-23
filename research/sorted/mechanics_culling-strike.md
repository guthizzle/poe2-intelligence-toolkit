---
id: S-0549
title: Culling Strike thresholds and where PoB shows them
summary: Culling is a life threshold (35/20/10/5%), not a chance; PoB shows it in Calcs, Other Effects.
domain: mechanics
from: [R-0596, R-0595]
game_version: 1.0.0
status: curated
---

## Claims

- Culling Strikes kill Normal enemies at 35% life or below, Magic 20%, Rare 10%, Unique 5%, checked before the Hit's
  damage is applied (glossary, game version unknown) [R-0595]. PoB 0.27.0 and the client constants of 1.0.0c have the
  same four numbers [R-0596].
- PoB 0.27.0 shows it on the Calcs tab, "Other Effects" box, "Culling Strike" row; Culling DPS is in the sidebar [R-0596].
- PoB's crit-only cull figure is threshold x (1 - (1 - crit)^hits per second), not a chance per hit [R-0596].
- Culling Strike I and II give a boss-target attack 5% in PoB, a 1.0526 multiplier, whatever the crit chance [R-0596].

## Conflicts

None.

## Gaps

- Unverified: how it looks in the PoB window, which was not opened. Positions are from its source.
- Unverified for 1.0: that the threshold is checked before the damage; only the glossary says it.
