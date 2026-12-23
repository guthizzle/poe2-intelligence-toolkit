---
id: S-0263
title: Rare weapon crafts to sell, and the one-Crafted-Modifier rule
summary: One Crafted Modifier per item, exclusive mod groups, weapon prices by physical DPS, which weapon crafts pay.
domain: crafting
from: [R-0385, R-0384, R-0374, R-0370, R-0039]
game_version: 1.0.0c
status: curated
---

## Claims

- An item can only have one Crafted Modifier. Every essence tier's mod counts as crafted. (1.0.0c) [R-0384]
- Astrid's Creativity (rune, limited to 1) allows one more; it takes a socket and cost 2.08 divines. [R-0384] [R-0370]
- The desecrated mace mod "(110-154)% increased Physical Damage, 15% reduced Attack Speed" shares its group with the ordinary "% increased Physical Damage" prefix, so an item has one or the other. Listings agree. [R-0385] [R-0039]
- Every "+N to Level of all ... Skills" mod, crafted or desecrated ones included, shares one group: no amulet has both +3 to a type and +1 to all. [R-0385]
- Desecrated attack speed on spears, bows and talismans shares the attack speed group. [R-0039]
- Prices rise steeply with physical DPS: quarterstaves 700 from 2 divines, 800 from 10, 860 from 30; spears 500 from 0.3, 550 from 3, 620 from 14, 700 from 48. [R-0385]
- Near-finished weapons that can still take the crafted +3 cost as much as finished ones; the cheap ones already hold a crafted or fractured mod that blocks it. [R-0385]
- Magic bases with 155%+ physical: quarterstaves from 1 to 2 divines, two-hand maces 1 to 2, swords 2 to 7, spears and talismans under 0.2. [R-0385]
- Scored with real weights and sales at 68% of the ask (tools/weapon_craft.py): quarterstaves +3.1 divines a try on 2.8, or on 1.2 from a 135% base; spears +0.5 on 0.5; talismans +0.1; maces -1.3; a 170% quarterstaff base -1.6. [R-0385] [R-0374] [R-0370]
- None of the 8 cheapest 800-859 quarterstaves left the site in 22 minutes; 2 of the 10 cheapest 700+ two-hand swords did in 8. [R-0385]
- White-base rolling for one top mod (+3 amulet, +4 staff) makes about 2 divines per 100 bases, one hit in 150 to 260 bases. [R-0385] [R-0374]

## Conflicts

- None. Sword weights are unpublished, so sword crafts can't be scored; with mace weights they lose money.

## Gaps

- How the Well of Souls picks its options (normal against Abyss mods) is unpublished. The model assumes 35% Abyss; at 10% the quarterstaff makes about 0.9 divines more a try, at 60% about 0.9 less.
