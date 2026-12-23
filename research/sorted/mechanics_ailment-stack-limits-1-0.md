---
id: S-0215
title: Damaging ailment stack limits and base magnitudes in 1.0 client data
summary: Ignite, bleed, poison each default to 1 counted instance; poison 20%/s (1200/min) unchanged in 1.0.
domain: mechanics
from: [R-0230, R-0231, R-0232, R-0234]
game_version: 1.0.0
status: curated
---

## Claims

- Poison base magnitude is 20% of pre-mitigation physical + chaos hit damage per second; client constant PoisonHitDamagePercentPerMinute = 1200 (= 20%/s), the same as Ignite (1200) and below Bleed (1800) (1.0.0) [R-0230] [R-0231]
- No 1.0 client constant gives an ignite, bleed or poison limit; the limits are expressed only by "additional" stats (1.0.0) [R-0230]
- Ignite: the client stat number_of_additional_ignites_allowed reads "You can inflict an additional Ignite on an Enemy", which implies a default of one; no 1.0 mod, passive or skill stat set uses it (1.0.0) [R-0230] [R-0232]
- Bleed: the client stat bleeding_stacks_up_to_x_times reads "You can inflict Bleeding on an Enemy up to {0} times", which implies a default of one; no 1.0 mod, passive or skill uses it (1.0.0) [R-0230] [R-0232]
- Poison: the glossary refers to "the maximum number of Poisons that can affect a target"; raisers are "+N of your Poisons at the same time" (items, poison16/poison30 passives, Escalating Poison, Master at Arms) and Pathfinder's "Double the number" (1.0.0) [R-0230] [R-0231] [R-0232]
- PoB models all three with a default of 1 counted instance (1.0.0) [R-0232]
- Community: "By default, Poison is limited to 1 stack on a target" (Mobalytics, updated 2026-12-10); early-access forum counts imply base 1 (1.0.0) [R-0234]
- Skills with poisons_you_inflict_can_stack_infintely in 1.0: Plague Bearer nova, Serpent Bearer nova, Viper's Bite (serpent), Cobra Lash, Acidic Concoction (and its cloud) (1.0.0) [R-0230]

## Conflicts

- None.

## Gaps

- No official or client line states "1" outright for any of the three; the value is inferred from the "additional"/"+1" stat wording, PoB and guides.
