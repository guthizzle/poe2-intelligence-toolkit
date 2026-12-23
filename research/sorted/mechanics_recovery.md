---
id: S-0041
title: Life, mana and ES recovery, thresholds and recovery keystones
summary: Mana regen 4%/s, ES/Life recharge, leech rules, recoup 8 s, overflow, sacrifice, Low/High thresholds, MoM, Vaal Pact.
domain: mechanics
from: [R-0051, R-0070, R-0071, R-0072, R-0073]
game_version: 1.0.0
status: curated
---

## Claims

- Players regenerate 240% of maximum Mana per minute inherently (4% per second). (1.0.0) [R-0071, R-0072]
- No inherent Life regeneration constant exists for players in the client constants (only mana). (1.0.0) [R-0071] *(absence of a constant; inference)*
- Strength: +2 maximum Life per point. Intelligence: +2 maximum Mana per point. Dexterity: +6 Accuracy per point. Attributes give nothing else unless stated. Per level: +12 Life, +4 Mana. (1.0.0) [R-0070, R-0071]
- Energy Shield Recharge: after a base delay of 4 s without losing ES, recharges at 12.5% of max per second; further loss resets the delay. (1.0.0) [R-0070, R-0071]
- Life Recharge (Eternal Youth): same 12.5%/s after 4 s; ES recharge rate and faster-start modifiers also apply to Life Recharge. (1.0.0) [R-0070]
- Chaos damage removes twice as much Energy Shield. Bleeding and Poison bypass ES. (1.0.0) [R-0070]
- Leech: recovers Life, Mana, ES or Rage over one second, based on Hit damage. Only one instance per resource recovers at a time. All leech of a resource is removed when that resource is full. (1.0.0) [R-0070]
- Hits over 40,000 damage count as 40,000 for leech, keeping the damage-type ratio. (1.0.0) [R-0070, R-0071]
- Monsters have Leech Resistance that increases with monster level. (1.0.0) [R-0070]
- Life Leech modifiers don't apply to Energy Shield Leech. (1.0.0) [R-0070]
- Recoup: when you take damage from a Hit, recover a percentage of the damage taken over 8 seconds. (1.0.0) [R-0070, R-0072]
- Overflow: recovery that can overflow goes up to 1.5x the maximum. (1.0.0) [R-0070]
- Sacrifice is loss of a resource that is not damage; can't sacrifice what you don't have; Sacrificing Life can't take you below 1. (1.0.0) [R-0070]
- Life Loss is not damage, isn't mitigated or absorbed by ES, and can kill. (1.0.0) [R-0070]
- Low Life / Low Mana / Low Energy Shield: 35% of maximum or less. High Mana: 65% or more. Client constant DefaultLowStatusThresholdPercent = 35. (1.0.0) [R-0070, R-0071]
- Recently means the past 4 seconds. (1.0.0) [R-0070]
- Arcane Surge: 15% increased Cast Speed and 20% more Mana Regeneration Rate. (1.0.0) [R-0070]
- Mind Over Matter: All Damage is taken from Mana before Life / 50% less Mana Recovery Rate. (1.0.0) [R-0071]
- Vaal Pact: 50% more amount of Life Leeched / Leech Life 67% less quickly / Cannot Recover Life other than from Leech / Life Leech effects are not removed when Unreserved Life is Filled. (1.0.0) [R-0071]
- Zealot's Oath: excess Life Recovery from Regeneration is applied to ES / ES does not Recharge. (1.0.0) [R-0071]
- Eternal Youth: Life Recharges instead of ES / 50% less Life Recovery from Flasks. (1.0.0) [R-0071]
- Chaos Inoculation: Maximum Life is 1 / Immune to Chaos Damage and Bleeding. (1.0.0) [R-0071]
- Scarred Faith: 5% of Physical Damage prevented Recouped as ES per monster Power; ES does not Recharge; no ES from Regeneration; can't recover ES above Armour. (1.0.0) [R-0071]
- Embrace the Night: no Spirit; Nightguard 100 base +10 per level; damage to ES/Life reserves Nightguard instead for 5 s. (1.0.0) [R-0071]
- Indomitable Will: %-of-ES Stun/Ailment threshold modifiers use maximum Mana instead. (1.0.0) [R-0071]
- Pain Attunement: 20% more Damage for 8 s when Hit on Low Life / Hits against you have 50% more Critical Damage Bonus. (1.0.0) [R-0071]
- Soulless Form (Lich): no inherent Mana Regeneration; regenerate Mana equal to 6% of maximum Life per second; 10% of damage bypasses ES. Necromantic Conduit: lose 5% of max Mana per second; Unholy Might while not on Low Mana. (1.0.0) [R-0071]
- Quest rewards: Venom Draught of Clarity 25% increased Mana Regeneration Rate (one of three choices); Eye of Hinekora 5% increased maximum Mana; Medved's Boon 5% increased max Life and Mana (one of three boons). (1.0.0) [R-0073]
- Clarity I/II (10/20 Spirit): 30%/50% increased Mana Regeneration Rate while active. (1.0.0) [R-0071]

- 1.0 notes: Arcane Surge now lasts 8 seconds (previously 4). Small recoup passives now 4% (previously 3%); 5 new Recoup Speed passives in the Druid area. (1.0.0) [R-0051]

## Conflicts

- None found.

## Gaps

- Maximum leech rate per second (if any cap exists in 1.0) is not in any captured source.
- Exactly which recovery kinds "Mana Recovery Rate" covers (regen, leech, flasks, recoup) is not stated by game text; PoB applies MoM's 50% less to flasks (lich-mana budget). Inference until tested.
- R-0051 (full 1.0 notes) was grepped for recovery lines; recoup duration and leech rules are not mentioned there.
