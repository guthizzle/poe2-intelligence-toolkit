---
id: S-0040
title: Skill costs and cost multipliers
summary: Cost types, upfront vs per-second, support multipliers, less cost, efficiency, Eldritch Battery, Phylactery.
domain: mechanics
from: [R-0051, R-0070, R-0071, R-0072]
game_version: 1.0.0
status: curated
---

## Claims

- An upfront cost lists an amount ("3 Mana"); a per-second cost lists a rate ("3 Mana per second"). (1.0.0) [R-0070]
- With "Take Mana Costs as Damage", upfront costs are taken as a Hit; per-second costs as damage over time, not a Hit. (1.0.0) [R-0070]
- Cost resources in client data: Mana, Life, Energy Shield, Rage, Runic Ward, % Mana, % Life, % ES, % Runic Ward, % Unreserved Mana, per-second Mana/Life/ES/Rage/Runic Ward (flat and %), Souls per use. (1.0.0) [R-0071]
- Character constant `base_pay_cost_over_start_of_skill_animation` = 1: cost is paid over the start of the skill's animation (name only; exact timing not described). (1.0.0) [R-0071]
- Efficiency modifiers are divisors: 50% increased efficiency -> 67% of base, 100% -> 50%; reduced efficiency makes the value larger. Glossary example is Reservation Efficiency. (1.0.0) [R-0070]
- Support gems carry a cost multiplier: 120% on 141 supports, 110% on 42, 130% on 19, 115% on 15, 150% on 11, 140% on 3, 200% on 2, 90% on 1 (Dialla's Desire). (1.0.0) [R-0071]
- Efficiency I: 30% less Cost; Efficiency II: 40% less Cost. Zenith II: 25% increased Mana Cost Efficiency (plus 30% more spell damage above 90% mana). (1.0.0) [R-0071]
- Archmage adds a cost of 8% (gem level 1) to 6.1% (level 20) of maximum Mana to non-channelling spells, and gives 4% of damage as extra Lightning per 100 maximum Mana. Reserves 100 Spirit. (1.0.0) [R-0071]
- Eldritch Battery: "Convert 100% of maximum Energy Shield to maximum Mana / Mana Costs are Doubled". (1.0.0) [R-0071]
- Crystalline Phylactery (Lich): "50% more Mana Cost of Skills if you have no Energy Shield". (1.0.0) [R-0071]
- Blood Magic: "You have no Mana / Skill Mana Costs Converted to Life Costs". Lifetap support: "Supported Skills have Mana Costs Converted to Life Costs". (1.0.0) [R-0071]
- Wildsurge Incantation: Storm and Plant Spells cost 50% less (and 50% more damage, 75% less duration). (1.0.0) [R-0071]
- Atmospheric Mana (30 Spirit): insufficient Mana doesn't prevent casting or Triggering Spells if you reached Low Mana Recently while a supported skill is active. Recently = past 4 seconds. (1.0.0) [R-0070, R-0071]
- Uhtred's Rite: 20% increased Mana Cost Efficiency if you've used a Mana Flask in the past 8 s. Animus Splinters: 20% increased Cost Efficiency. (1.0.0) [R-0071]
- Runic Bindings: each grants 2% reduced Skill cost Efficiency (up to 10). (1.0.0) [R-0070]
- PoB models "Mana Costs are Doubled" as 100% more Mana Cost and Phylactery as 50% more Mana Cost, so together x3. (1.0.0) [R-0071]
- PoB order: support multipliers multiplied together (floored to 4 digits), applied to base cost plus flat additions (Archmage's % of max mana); then increased/reduced cost, then more/less resource cost, then more/less cost, then divide by (1 + cost efficiency); round upfront costs to whole numbers; then add flat "+N cost". (1.0.0) [R-0072]

- Official 1.0 notes: inherently triggered skills and supports that had 0 Mana Cost now have no Cost, so added costs (Mana, Life, Rage) no longer apply to them. (1.0.0) [R-0051]

## Conflicts

- None found.

## Gaps

- Whether Archmage's added cost is multiplied by support multipliers in game (PoB says yes) is not confirmed by game text.
- Whether "Doubled" stacks multiplicatively with other more/less cost in game (PoB: yes) is not stated by game text.
- Full 1.0 notes are now raw (R-0051); only the lines above were sorted from them.
