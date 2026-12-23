---
id: R-0071
title: PoB 0.27.0 game data for resources, costs, charges and keystones
summary: Client constants (regen, recharge, Low threshold, charges, leech cap), 1.0 keystones, cost types, gem cost lines.
source_type: pob-data
source_url: pob:fe64d19f4060:src/Data/Misc.lua, src/TreeData/1_0/tree.lua, src/Data/Costs.lua, src/Data/ModCache.lua, src/Data/InventorySlots.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: Curate resources and costs mechanics (thread session)
---

## Capture

### Character constants (Misc.lua, "From Metadata/Characters/Character.ot")

- `character_inherent_mana_regeneration_rate_per_minute_%` = 240
- `energy_shield_recharge_rate_per_minute_%` = 750
- `life_per_level` = 12, `mana_per_level` = 4
- `max_endurance_charges` = 3, `max_frenzy_charges` = 3, `max_power_charges` = 3
- `maximum_righteous_charges` = 5, `maximum_blood_scythe_charges` = 5
- `base_pay_cost_over_start_of_skill_animation` = 1
- `elemental_damage_taken_goes_to_energy_shield_over_4_seconds_%_per_absorption_charge` = 12
- `chance_to_deal_triple_damage_%_per_brutal_charge` = 3, `stun_threshold_+%_per_brutal_charge` = 10
- Monster.ot: `monster_base_flask_charges_percent_of_monster_power` = 50

### Game constants (Misc.lua, "From GameConstants.dat")

- `DefaultLowStatusThresholdPercent` = 35
- `EffectiveMaxDamageForLeech` = 40000
- `OldLeechModsEffectiveness` = 20
- `BaseShieldRegenCooldownTimeMs` = 4000
- `KeystoneAlternateESRecoveryPhysicalDamagePercentageRecoupedAsES` = 5
- `FragileRegrowthPercentLifeRecoveryOverTimePerStackLost` = 10, `FragileRegrowthPercentManaRecoveryOverTimePerStackLost` = 10, `FragileRegrowthMaxBaseStacks` = 10
- `BloodwellMagnitudePerChargesMultiplier` = 0.1
- `VampiricStrikePhysicalAttackDamageLeechedAsLifePermyriad` = 3000

### Keystones, 1.0 tree (TreeData/1_0/tree.lua)

- **Zealot's Oath**: Excess Life Recovery from Regeneration is applied to Energy Shield / Energy Shield does not Recharge
- **Embrace the Night**: You have no Spirit / Base Maximum Nightguard is 100 / +10 to Maximum Nightguard per Level / If you would lose Energy Shield or Life from taking Damage, Reserve that much Nightguard instead if able / Nightguard Reservation lasts for 5 seconds
- **Indomitable Will**: Modifiers which add a percentage of maximum Energy Shield to your Stun or Ailment Threshold add a percentage of maximum Mana to your Stun or Ailment Threshold instead
- **Oasis**: Cannot use Charms / 30% more Recovery from Flasks
- **Resonance**: Gain Power Charges instead of Frenzy Charges / Gain Frenzy Charges instead of Endurance Charges / Gain Endurance Charges instead of Power Charges
- **Giant's Blood**: You can wield Two-Handed Axes, Maces and Swords in one hand / Triple Attribute requirements of Martial Weapons / Inherent Life granted by Strength is halved
- **Emergency Aid**: Your Companions use your Life Flasks when reaching Low Life
- **Vaal Pact**: 50% more amount of Life Leeched / Leech Life 67% less quickly / Cannot Recover Life other than from Leech / Life Leech effects are not removed when Unreserved Life is Filled
- **Eternal Youth**: Life Recharges instead of Energy Shield / 50% less Life Recovery from Flasks
- **Trarthan Ingenuity**: You can use Grenade Skills with any Main Hand Martial Weapon / Grenade Skills require consuming 10 Mana Flask charges
- **Conduit**: If you would gain a Charge, Allies in your Presence gain that Charge instead
- **Trusted Kinship**: You can have two Companions of different types / 30% more Reservation Efficiency of Companion Skills / 20% less Reservation Efficiency of non-Companion Skills
- **Ancestral Bond**: Your Totem Limit is doubled / No Charge requirement for placing Totems / Totems reserve 75 Spirit each
- **Mind Over Matter**: All Damage is taken from Mana before Life / 50% less Mana Recovery Rate
- **Wildsurge Incantation**: Storm and Plant Spells: / deal 50% more damage / cost 50% less / have 75% less duration
- **Scarred Faith**: 5% of Physical Damage prevented Recouped as Energy Shield per monster Power / Energy Shield does not Recharge / You cannot Recover Energy Shield from Regeneration / You cannot Recover Energy Shield to above Armour
- **Blood Magic**: You have no Mana / Skill Mana Costs Converted to Life Costs
- **Pain Attunement**: Deal 20% more Damage for 8 seconds when you are Hit by an Enemy when on Low Life / Hits against you have 50% more Critical Damage Bonus
- **Chaos Inoculation**: Maximum Life is 1 / Immune to Chaos Damage and Bleeding
- **Eldritch Battery**: Convert 100% of maximum Energy Shield to maximum Mana / Mana Costs are Doubled
- **Lord of the Wilds**: You can equip a non-Unique Sceptre while wielding a Talisman / 50% less Spirit / Non-Minion Skills have 50% less Reservation Efficiency

### Lich nodes (same tree; full set in D-ascendancies/lich)

- **Crystalline Phylactery**: Can Socket a non-Unique Basic Jewel into the Phylactery / 100% increased Effect of bonuses gained from Socketed Jewel / 50% more Mana Cost of Skills if you have no Energy Shield
- **Soulless Form**: 10% of Damage taken bypasses Energy Shield / No inherent Mana Regeneration / Regenerate Mana equal to 6% of maximum Life per second
- **Necromantic Conduit**: While you are not on Low Mana, you and Allies in your Presence have Unholy Might / Lose 5% of maximum Mana per Second

### Cost types (Costs.lua, "Skill costs data (c) Grinding Gear Games")

Resource strings: `{0} Mana`, `{0} Life`, `{0} Energy Shield`, `{0} Rage`,
`{0} Runic Ward`, `{0}% Mana`, `{0}% Life`, `{0}% Runic Ward`,
`{0}% Unreserved Mana`, `{0} Mana per second`, `{0} Life per second`,
`{0}% Mana per second`, `{0}% Life per second`, `{0} Energy Shield per second`,
`{0}% Energy Shield per second`, `{0}% Energy Shield`, `{0} Rage per second`,
`{0} Runic Ward per second`, `{0} Souls Per Use`.

### How PoB parses key lines (ModCache.lua)

- "Mana Costs are Doubled" -> ManaCost MORE 100
- "50% more Mana Cost of Skills if you have no Energy Shield" -> ManaCost MORE 50, condition not HaveEnergyShield
- "50% less Mana Recovery Rate" -> ManaRecoveryRate MORE -50
- "All Damage is taken from Mana before Life" -> DamageTakenFromManaBeforeLife BASE 100
- "Skill Mana Costs Converted to Life Costs" -> HybridManaAndLifeCost_Life BASE 100
- "You have no Mana" -> Mana OVERRIDE 0
- "Convert 100% of maximum Energy Shield to maximum Mana" -> EnergyShieldConvertToMana BASE 100
- "Leech Life 67% less quickly" -> LifeLeechRate MORE -67; "50% more amount of Life Leeched" -> LifeLeechAmount MORE 50
- "This Flask cannot be Used but applies its Effect constantly" -> **unsupported** (no mod; PoB ignores Lavianga's Spirits)

### Inventory slots (InventorySlots.lua)

`Flask 1`, `Flask 2`, `Charm 1` ... `Charm 6` (eight slots on the flask belt row).

### Gem lines (Skills data at the same pin, as rendered in D-skill-gems-1_0)

- Support cost multipliers on 234 supports: 120% (141 gems), 110% (42), 130% (19), 115% (15), 150% (11, e.g. Spell Echo, Unleash, Multitrap, Second Wind I-III), 140% (3), 200% (2: Fist of War III, Zarokh's Revolt), 90% (1: Dialla's Desire).
- Efficiency I: "Supported Skills have 30% less Cost". Efficiency II: "Supported Skills have 40% less Cost".
- Zenith I: "Supported Spells deal 30% more Damage while you are above 90% of your Maximum Mana" (120% cost multiplier). Zenith II: same damage line plus "Supported Skills have 25% increased Mana Cost Efficiency".
- Archmage (100 Spirit): "Non-Channelling Spells Gain 4% of Damage as extra Lightning damage for each 100 maximum Mana you have"; "Non-Channelling Spells cost an additional 8% of your maximum Mana" at level 1, 6.1% at level 20; quality "10% increased Reservation Efficiency".
- Atmospheric Mana (30 Spirit, new in 1.0): "Insufficient Mana doesn't prevent casting or Triggering Spells if you reached Low Mana Recently while a Supported Skill is active".
- Clarity I (10 Spirit): "30% Increased Mana Regeneration Rate while a Supported Skill is active"; Clarity II (20 Spirit): 50%.
- Lifetap: "Supported Skills have Mana Costs Converted to Life Costs".
- Atziri's Communion (lineage): "Supported Skills Reserve a percentage of your maximum Life equal to 66% of base Spirit Reservation".
- Uhtred's Rite: "Supported Skills have 20% increased Mana Cost Efficiency if you've used a Mana Flask in the past 8 seconds".
- Animus Splinters: "20% increased Cost Efficiency".

## Capture notes

- Misc.lua is generated from the client tables named in its comments, so
  these are client values, not PoB guesses. ModCache shows how PoB models a
  line, not how the game does.
- Charm 1-6: the client has six charm positions, but the glossary caps
  charm slots at 3 (R-0070). Treat 3 as the usable cap.
