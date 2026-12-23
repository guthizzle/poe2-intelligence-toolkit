---
id: R-0094
title: PoB 0.27.0 source and data on mana recovery scope, Mana Remnants, Atmospheric Mana, infusion loop
summary: PoB stat ids and code for MoM scope, Mana Remnants 2 s timer, Atmospheric Mana 4000 ms, Siphon, Verisium, Lavianga.
source_type: pob-data
source_url: pob:fe64d19f40608af7595d4a737441c7651aa33e2f:src/Modules/CalcDefence.lua, CalcPerform.lua, CalcOffence.lua, Data/Skills/*.lua, Data/StatDescriptions/*.lua, Data/ModCache.lua, Data/Bases/flask.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: Settle open Lich mana mechanics (thread session)
---

## Capture

PoB 0.27.0 (pinned commit fe64d19). Quoted from the files named in `source_url`.

### Mind Over Matter and "Mana Recovery Rate" (Modules)

- ModCache: `c["50% less Mana Recovery Rate"]` = `ManaRecoveryRate MORE -50`.
- CalcDefence.lua 1677: `output.ManaRecoveryRateMod = calcLib.mod(modDB, nil, "ManaRecoveryRate")`.
- CalcDefence.lua 1686-1703 (regeneration): `inc = Sum("INC", ManaRegen, ManaRecoveryRate)`,
  `more = More(ManaRegen, ManaRecoveryRate)`, `regen = baseRegen * (1 + inc/100) * more`.
  Increased Mana Recovery Rate adds to the same sum as increased Mana Regeneration Rate.
- CalcDefence.lua 1718: `recoveryRate = Sum("BASE", "ManaRecovery") * recoveryRateMod`. Flask
  recovery is added as `ManaRecovery` BASE (CalcPerform.lua 1838, `flaskTotal / flaskDur`), so the
  recovery-rate multiplier (MoM's 50% less) applies to flask recovery per second.
- Recoup (CalcDefence.lua 777) and leech (CalcOffence.lua 5262) also multiply by
  `RecoveryRateMod`.
- Instant on-kill gains (CalcOffence.lua 4902-4904, `LifeOnKill`, `ManaOnKill`) are summed raw;
  no recovery-rate multiplier is applied.
- calcFlaskRecovery (CalcPerform.lua 1811-1817) only counts a flask's recovery when the flask
  has `ManaEffectNotRemoved` (or the global flag); otherwise it returns nothing.

### Lines PoB does not parse (ModCache value `nil` = unsupported)

- "Recover 3% of maximum Mana when you consume a Power Charge" (Well of Power)
- "Recover 1% of maximum Mana when you consume a Power Charge" (small node)
- "Gain a Power Charge when you consume an Elemental Infusion" (Infusion of Power)
- "Spells which do not already consume Power Charges consume a Power Charge if able to deal 40%
  more Damage" (Lich Price of Power)
- "Increases and Reductions to Mana Regeneration Rate also apply to amount of Mana Recovered by
  Flasks" (Celestial Concoction)
- "This Flask cannot be Used but applies its Effect constantly" (Lavianga's Spirits)

### Mana Remnants (Data/Skills/act_int.lua, ManaRemnantsPlayer)

- constantStats: `mana_remnants_spawn_remnant_on_crit_vs_elemental_ailment_enemy_every_X_ms` =
  2000; `mana_remnants_chance_to_spawn_orb_on_killing_enemy_with_elemental_ailment_%` = 25;
  `base_remnant_duration_ms` = 8000. Stat `mana_remnants_mana_gain_per_globe` (level 1: 28).
  Quality: `mana_remnants_mana_gain_per_globe` 2 per 1% quality.
- The stat id and its text ("no more than once every 2 seconds") name no per-enemy scope.
  Per-enemy limits elsewhere in the stat descriptions are worded "each enemy", e.g. "Can Hit each
  enemy only once every {0} seconds".

### Atmospheric Mana (Data/Skills/sup_int.lua, SupportAtmosphericManaPlayer)

- constantStats: `support_atmospheric_mana_spells_usable_without_mana_cost_for_X_ms_on_reaching_low_mana`
  = 4000. 30 Spirit. Requires Persistent AND Buff.
- Stat text variants: "Insufficient Mana doesn't prevent casting or Triggering Spells if you
  reached Low Mana Recently while a Supported Skill is active" and "... if you reached Low Mana in
  the past {0} seconds ...".
- Other stat texts use the same event wording, e.g. "Gain 1 Endurance Charge on reaching Low
  Life, only once every 2 seconds".

### Triggered spells and cost (Data/StatDescriptions)

- "Trigger Socketed Spells when you Spend at least {0} Mana on an Upfront Cost to Use or Trigger
  a Skill, with a 0.1 second Cooldown"
- "Trigger a Socketed Lightning Spell on Hit, with a 0.25 second Cooldown / Socketed Lightning
  Spells have no Cost if Triggered"
- "Trigger a Socketed Spell when you Use a Skill, with a 8 second Cooldown / Spells Triggered
  this way have 150% more Cost"

### Siphon Elements (skill_stat_descriptions.lua 26340-26414)

- "{0}% chance per Power to spawn a Cold Remnant on Freezing a target"
- "{0}% chance to spawn a Fire Remnant on Igniting a non-Ignited target" (no "per Power")
- "{0}% chance to spawn a Lightning Remnant on Shocking a non-Shocked target" (no "per Power")
- Quality stats: each of the three `infusion_remnants_%_chance_to_spawn_*` at 0.1 per 1% quality.
  Base 5% each (D-skill-gems-1_0 level 20 text).

### Powered by Verisium (Data/Skills/other.lua, PoweredByVerisiumPlayer)

- Spell, Cooldown, GeneratesInfusion. Cast time 0.7 s. Cost is Ward.
- Level 7: cooldown 6.4 s, 49 Ward, `verisium_infusion_skill_number_of_verisium_infusion_to_grant`
  = 2. Level 1: 7 s, 20 Ward, 1. Level 20: 5.1 s, 155 Ward, 4.
- Description: "Spends Ward to generate Verisium Infusions, which can be used in place of any
  Elemental Infusions."

### Gargantuan Mana Flask (Data/Bases/flask.lua)

- `flask = { mana = 185, duration = 2, chargesUsed = 10, chargesMax = 75 }`.
- Lavianga's Spirits (Data/Uniques/flask.lua): "This Flask cannot be Used but applies its Effect
  constantly", "(70-80)% reduced Amount Recovered".

## Capture notes

PoB is a community model, not game code. What it parses or applies is evidence of how its
authors read the text, not proof of server behaviour. Lines PoB leaves unparsed are not modelled
at all, so PoB budgets omit Well of Power, Infusion of Power, Price of Power, Celestial
Concoction and Lavianga's Spirits.
