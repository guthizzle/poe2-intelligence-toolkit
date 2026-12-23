---
id: R-0057
title: PoB 0.27.0 game data for meta gems, Energy, triggered spells, charges and Infusions
summary: PoB client data: every 1.0 meta gem and hidden trigger support, Energy stats/text, charge and Infusion constants.
source_type: pob-data
source_url: pob:fe64d19f4060:src/Data/Skills/*.lua, src/Data/StatDescriptions/meta_gem_stat_descriptions.lua, src/Data/Misc.lua, src/Data/Bases/amulet.lua, src/Data/Bases/wand.lua, src/Data/Uniques/*.lua, src/TreeData/1_0/tree.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: Curate triggers and energy mechanics (thread session)
---

## Capture

PoB's `src/Data` files are generated from the game client by PoB's exporter,
so stat ids, values and stat-description text below are game data. Rendered
gem text at levels 1 and 20 is already in D-skill-gems-1_0 (`gems/<slug>.md`).

### 1. Stat-description text (meta_gem_stat_descriptions.lua)

Every hidden trigger support carries
`generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time = 10`,
rendered with `divide_by_one_hundred_2dp_if_required` (10 -> 0.1):

- With `generic_ongoing_trigger_triggers_at_maximum_energy` (Cast on X gems):
  "Has 10 maximum Energy per {0} seconds of base cast time of Socketed Spells"
- Without it (Invocations): "Socketed Spells consume 10 Energy per {0} seconds
  of base cast time when Triggered"
- `trigger_meta_gem_damage_+%_final`: "Socketed Skills deal {0}% more Damage" /
  "Socketed Skills deal {0}% less Damage"
- `base_skill_cannot_generate_energy` (active_skill_gem_stat_descriptions.lua):
  "This Skill cannot cause Meta Skills to generate Energy"
- `no_cost` (gem_stat_descriptions.lua): "Supported Skills Cost nothing"
- `active_skill_energy_generated_+%_final` has no description text (hidden stat).
- Other meta text lines: "Socketed Skills cannot consume Charges";
  "Socketed Spells deal {0}% increased Damage when triggered".

### 2. Energy-related stats on non-meta skills (Skills/*.lua constantStats)

| Skill | Stat | Value |
|---|---|---|
| Flame Wall | active_skill_energy_generated_+%_final | -50 |
| Solar Orb | active_skill_energy_generated_+%_final | -50 |
| Incinerate | active_skill_energy_generated_+%_final | -98 |
| Candlemaker's Incinerate | active_skill_energy_generated_+%_final | -98 |
| Soul Extraction | active_skill_energy_generated_+%_final | -98 |
| Flame Breath (Wyvern) | active_skill_energy_generated_+%_final | -98 |
| Midnight Zenith | base_skill_cannot_generate_energy | (flag) |
| Trail of Caltrops | generic_ongoing_trigger_does_not_use_energy | (flag) |
| Boundless Energy I | energy_generated_+% | 35 (requires GeneratesEnergy) |
| Boundless Energy II | energy_generated_+% | 45 |
| Energy Capacitor | skill_maximum_energy_+% | 80 |
| Energy Retention | trigger_skills_refund_half_energy_spent_chance_% | 35 |

### 3. Game constants (Misc.lua, data.gameConstants / characterConstants)

- `max_power_charges` = 3, `max_frenzy_charges` = 3, `max_endurance_charges` = 3.
- `BaseMaximumInfusionCount` = 3; `BaseInfusionDurationMs` = 20000;
  `InfusionRemnantBaseDuration` = 12000.
- PoB's CalcSetup.lua adds `ChargeDuration` BASE 15 (seconds) for all charges.

### 4. Where meta gems come from (Bases, Uniques, tree)

- Absent Amulet (level 50, `grantedSkillsHaveNoReservation = true`), variant
  implicit grants one of: Cast on Elemental Ailment, Cast on Critical, Cast on
  Dodge, Rhoa Mount, Archmage, Trinity, Eternal Rage.
- Lament Amulet (level 42, no reservation) variants include Barrier Invocation,
  Cast on Minion Death, Reaper's Invocation. Portent Amulet (level 42, no
  reservation) variants include Elemental Invocation, Feral Invocation.
- Dueling Wand base implicit: "Grants Skill: Level (1-20) Spellslinger".
- Svalinn (Crucible Tower Shield): "Grants Skill: Level (1-20) Cast on Block".
- Mjölner (Torment Club): "Grants Skill: Level (1-20) Thundergod's Wrath".
- Bijouborne (Double Belt): "Grants Skill: Level (1-20) Cast on Charm Use".
- Smith of Kitava notable Heat of the Forge: "Grants Skill: Fire Spell on Hit".
- Cast on Melee Kill and Cast on Melee Stun are gems in Gems.lua with
  `Tier = 0`, `naturalMaxLevel = 1`; no unique, base or node grants them in
  this PoB data.
- Elevore (Uniques/helmet.lua), Version Current: "(50-80)% increased Evasion
  Rating", "+(30-50) to maximum Life per Charm", "+(20-30) to Dexterity", "Use a
  Random Charm when you Deflect a Hit", "Charms use no Charges". Pre-1.0
  versions had "Charms gain 1 charge per Second" and +(1-2) Charm Slots.
- Pragmatism (Uniques/body.lua) Version 1 (pre-1.0) had "Charms use no
  Charges"; Current has "Charms cannot be Used".

### 5. Meta gems and their hidden supports (Skills/*.lua, extractor output)

Each meta gem has a visible skill (`Meta...Player`) and a hidden support
(`Support...Player`) applied to the gems socketed in it. Rows: skill types,
quality per 1%, gem level 1 and 20 level rows, constantStats, stats, and stat
values at gem level 20.

### MetaBarrierInvocationPlayer (act_int.lua)
- name: "Barrier Invocation"
- description: "While active, gains Energy when your Energy Shield is damaged by Enemy Hits. Using the Invocation once sufficient Energy is gathered will consume the Energy to trigger socketed Spells, and can trigger them multiple times if it has enough Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, Invocation, GeneratesEnergy, TriggersOtherSkill, Cooldown
- quality per 1%: energy_generated_+%=0.75
- gem level 1 row: cooldown = 0.2, levelRequirement = 0, spiritReservationFlat = 30, storedUses = 1,
- gem level 20 row: cooldown = 0.2, levelRequirement = 90, spiritReservationFlat = 30, storedUses = 1,
- constantStats: generic_ongoing_trigger_maximum_energy=500; barrier_invocation_gain_1_energy_per_X_energy_shield_damage_taken_when_hit=10
- stats: energy_generated_+%, base_deal_no_damage
- stat values at gem level 20: 57

### SupportBarrierInvocationPlayer (act_int.lua)
- name: "SupportBarrierInvocationPlayer"
- requireSkillTypes: Spell, Triggerable, AND
- excludeSkillTypes: InbuiltTrigger
- addSkillTypes: Triggered
- quality per 1%: dummy_stat_display_nothing=0.001
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: triggered_by_generic_ongoing_trigger, generic_ongoing_triggerer_is_invocation_skill
- stat values at gem level 20: 97.699996948242

### MetaCastOnCritPlayer (act_int.lua)
- name: "Cast on Critical"
- description: "While active, gains Energy when you Critically Hit enemies and triggers socketed Spells on reaching maximum Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, GeneratesEnergy, TriggersOtherSkill
- quality per 1%: base_reservation_efficiency_+%=0.5
- gem level 1 row: levelRequirement = 0, spiritReservationFlat = 100,
- gem level 20 row: levelRequirement = 90, spiritReservationFlat = 100,
- constantStats: cast_on_crit_gain_X_centienergy_per_monster_power_on_crit=100
- stats: energy_generated_+%, generic_ongoing_trigger_triggers_at_maximum_energy, generic_ongoing_trigger_maximum_energy_is_total_of_socketed_skills, base_deal_no_damage
- stat values at gem level 20: 57

### SupportMetaCastOnCritPlayer (act_int.lua)
- name: "SupportMetaCastOnCritPlayer"
- requireSkillTypes: Spell, Triggerable, AND
- excludeSkillTypes: InbuiltTrigger
- addSkillTypes: Triggered
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: trigger_meta_gem_damage_+%_final=-20; generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: triggered_by_generic_ongoing_trigger, generic_ongoing_trigger_triggers_at_maximum_energy
- stat values at gem level 20: 97.699996948242

### MetaCastOnDodgePlayer (act_int.lua)
- name: "Cast on Dodge"
- description: "While active, gains Energy when you dodge roll and triggers socketed spells on reaching maximum Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, GeneratesEnergy, TriggersOtherSkill
- quality per 1%: base_reservation_efficiency_+%=0.5
- gem level 1 row: levelRequirement = 0, spiritReservationFlat = 100,
- gem level 20 row: levelRequirement = 90, spiritReservationFlat = 100,
- constantStats: cast_on_dodge_roll_gain_X_centienergy_per_unit_travelled_while_dodge_rolling=200
- stats: energy_generated_+%, generic_ongoing_trigger_triggers_at_maximum_energy, generic_ongoing_trigger_maximum_energy_is_total_of_socketed_skills, base_deal_no_damage
- stat values at gem level 20: 57

### SupportMetaCastOnDodgePlayer (act_int.lua)
- name: "SupportMetaCastOnDodgePlayer"
- requireSkillTypes: Spell, Triggerable, AND
- excludeSkillTypes: InbuiltTrigger
- addSkillTypes: Triggered
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: triggered_by_generic_ongoing_trigger, generic_ongoing_trigger_triggers_at_maximum_energy
- stat values at gem level 20: 97.699996948242

### MetaCastOnElementalAilmentPlayer (act_int.lua)
- name: "Cast on Elemental Ailment"
- description: "While active, gains Energy when you Freeze, Shock, or Ignite enemies, and triggers socketed spells on reaching maximum Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, Fire, Cold, Lightning, GeneratesEnergy, TriggersOtherSkill
- quality per 1%: energy_generated_+%=0.75
- gem level 1 row: levelRequirement = 0, spiritReservationFlat = 100,
- gem level 20 row: levelRequirement = 90, spiritReservationFlat = 100,
- constantStats: cast_on_ignite_gain_X_centienergy_per_monster_power_on_ignite=100; cast_on_shock_gain_X_centienergy_per_monster_power_on_shock=100; cast_on_freeze_gain_X_centienergy_per_monster_power_on_freeze=1000
- stats: energy_generated_+%, generic_ongoing_trigger_triggers_at_maximum_energy, generic_ongoing_trigger_maximum_energy_is_total_of_socketed_skills, base_deal_no_damage
- stat values at gem level 20: 57

### SupportMetaCastOnElementalAilmentPlayer (act_int.lua)
- name: "SupportMetaCastOnElementalAilmentPlayer"
- requireSkillTypes: Spell, Triggerable, AND
- excludeSkillTypes: InbuiltTrigger
- addSkillTypes: Triggered
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: triggered_by_generic_ongoing_trigger, generic_ongoing_trigger_triggers_at_maximum_energy
- stat values at gem level 20: 97.699996948242

### MetaCastOnMinionDeathPlayer (act_int.lua)
- name: "Cast on Minion Death"
- description: "While active, gains Energy when one of your Persistent Minions is Killed, and triggers socketed Spells upon reaching maximum Energy. Very underlevelled Minions will incur an Energy generation penalty. Cannot socket Spells which create Minions."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, Minion, GeneratesEnergy, TriggersOtherSkill, AttackInPlace, Minion
- quality per 1%: energy_generated_+%=1
- gem level 1 row: levelRequirement = 0, spiritReservationFlat = 30,
- gem level 20 row: levelRequirement = 90, spiritReservationFlat = 30,
- constantStats: cast_on_minion_death_gain_1_energy_per_X_minion_relative_defensiveness_%=2
- stats: energy_generated_+%, generic_ongoing_trigger_triggers_at_maximum_energy, generic_ongoing_trigger_maximum_energy_is_total_of_socketed_skills, base_deal_no_damage
- stat values at gem level 20: 57

### SupportMetaCastOnMinionDeathPlayer (act_int.lua)
- name: "SupportMetaCastOnMinionDeathPlayer"
- requireSkillTypes: Spell, Triggerable, AND
- excludeSkillTypes: CreatesMinion, InbuiltTrigger
- addSkillTypes: Triggered
- quality per 1%: dummy_stat_display_nothing=0.001
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: triggered_by_generic_ongoing_trigger, generic_ongoing_trigger_triggers_at_maximum_energy
- stat values at gem level 20: 97.699996948242

### MetaCastCurseOnBlockPlayer (act_int.lua)
- name: "Curse on Block"
- description: "While active, gains Energy when you Block and triggers socketed Curses on reaching maximum Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, GeneratesEnergy, TriggersOtherSkill, AttackInPlace
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 90,
- constantStats: cast_on_block_gain_X_centienergy_on_block=2500; skill_desired_amount_override=1
- stats: energy_generated_+%, generic_ongoing_trigger_triggers_at_maximum_energy, generic_ongoing_trigger_maximum_energy_is_total_of_socketed_skills, base_deal_no_damage
- stat values at gem level 20: 57

### SupportMetaCastCurseOnBlockPlayer (act_int.lua)
- name: "SupportMetaCastCurseOnBlockPlayer"
- requireSkillTypes: AppliesCurse, Triggerable, AND
- excludeSkillTypes: InbuiltTrigger
- addSkillTypes: Triggered
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: triggered_by_generic_ongoing_trigger, generic_ongoing_trigger_triggers_at_maximum_energy
- stat values at gem level 20: 97.699996948242

### MetaElementalInvocationPlayer (act_int.lua)
- name: "Elemental Invocation"
- description: "While active, gains Energy when you Freeze, Shock or Ignite an enemy. Using the Invocation once sufficient Energy is gathered will consume the Energy to trigger socketed Spells, and can trigger them multiple times if it has enough Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, Invocation, Fire, Cold, Lightning, GeneratesEnergy, TriggersOtherSkill, AttackInPlace, Cooldown
- quality per 1%: generic_ongoing_trigger_maximum_energy=5
- gem level 1 row: cooldown = 0.2, levelRequirement = 0, spiritReservationFlat = 60, storedUses = 1,
- gem level 20 row: cooldown = 0.2, levelRequirement = 90, spiritReservationFlat = 60, storedUses = 1,
- constantStats: generic_ongoing_trigger_maximum_energy=500; elemental_invocation_gain_X_centienergy_per_monster_power_on_shock=100; elemental_invocation_gain_X_centienergy_per_monster_power_on_ignite=100; elemental_invocation_gain_X_centienergy_per_monster_power_on_freeze=1000
- stats: energy_generated_+%, base_deal_no_damage
- stat values at gem level 20: 68

### SupportElementalInvocationPlayer (act_int.lua)
- name: "SupportElementalInvocationPlayer"
- requireSkillTypes: Spell, Triggerable, AND
- excludeSkillTypes: InbuiltTrigger
- addSkillTypes: Triggered
- quality per 1%: dummy_stat_display_nothing=0.001
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: triggered_by_generic_ongoing_trigger, generic_ongoing_triggerer_is_invocation_skill
- stat values at gem level 20: 97.699996948242

### MetaReapersInvocationPlayer (act_int.lua)
- name: "Reaper's Invocation"
- description: "While active, gains Energy when you kill an enemy with a Melee Attack. Using the Invocation once sufficient Energy is gathered will consume the Energy to trigger socketed Spells, and can trigger them multiple times if it has enough Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, Invocation, GeneratesEnergy, TriggersOtherSkill, AttackInPlace, Cooldown
- quality per 1%: energy_generated_+%=1
- gem level 1 row: cooldown = 0.2, levelRequirement = 0, spiritReservationFlat = 30, storedUses = 1,
- gem level 20 row: cooldown = 0.2, levelRequirement = 90, spiritReservationFlat = 30, storedUses = 1,
- constantStats: generic_ongoing_trigger_maximum_energy=500; melee_kill_invocation_gain_X_centienergy_per_monster_power_on_melee_kill=3000
- stats: energy_generated_+%, base_deal_no_damage
- stat values at gem level 20: 57

### SupportReapersInvocationPlayer (act_int.lua)
- name: "SupportReapersInvocationPlayer"
- requireSkillTypes: Spell, Triggerable, AND
- excludeSkillTypes: InbuiltTrigger
- addSkillTypes: Triggered
- quality per 1%: dummy_stat_display_nothing=0.001
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: triggered_by_generic_ongoing_trigger, generic_ongoing_triggerer_is_invocation_skill
- stat values at gem level 20: 97.699996948242

### MetaSpellslingerPlayer (act_int.lua)
- name: "Spellslinger"
- description: "While active, gains Energy when you cast Spells. Using the Invocation once sufficient Energy is gathered will consume the Energy to trigger socketed Spells, and can trigger them multiple times if it has enough Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, Invocation, GeneratesEnergy, TriggersOtherSkill, AttackInPlace, Cooldown
- quality per 1%: energy_generated_+%=0.75
- gem level 1 row: cooldown = 0.2, levelRequirement = 0, storedUses = 1,
- gem level 20 row: cooldown = 0.2, levelRequirement = 90, storedUses = 1,
- constantStats: generic_ongoing_trigger_maximum_energy=500; spellslinger_invocation_gain_X_centienergy_per_10ms_base_cast_time=20; skill_desired_amount_override=1
- stats: energy_generated_+%, base_deal_no_damage
- stat values at gem level 20: 57

### SupportSpellslingerPlayer (act_int.lua)
- name: "SupportSpellslingerPlayer"
- requireSkillTypes: Spell, Triggerable, AND
- excludeSkillTypes: InbuiltTrigger, Persistent, UsedByProxy
- addSkillTypes: Triggered
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: triggered_by_generic_ongoing_trigger, generic_ongoing_triggerer_is_invocation_skill
- stat values at gem level 20: 97.699996948242

### MetaCastOnBlockPlayer (act_str.lua)
- name: "Cast on Block"
- description: "While active, gains Energy when you Block and triggers socketed Spells on reaching maximum Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, GeneratesEnergy, TriggersOtherSkill, AttackInPlace
- quality per 1%: cast_on_block_gain_X_centienergy_on_block=0.25
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 90,
- constantStats: cast_on_block_gain_X_centienergy_on_block=2500; skill_desired_amount_override=1
- stats: energy_generated_+%, generic_ongoing_trigger_triggers_at_maximum_energy, generic_ongoing_trigger_maximum_energy_is_total_of_socketed_skills, base_deal_no_damage
- stat values at gem level 20: 57

### SupportMetaCastOnBlockPlayer (act_str.lua)
- name: "SupportMetaCastOnBlockPlayer"
- requireSkillTypes: Spell, Triggerable, AND
- excludeSkillTypes: InbuiltTrigger
- addSkillTypes: Triggered
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: triggered_by_generic_ongoing_trigger, generic_ongoing_trigger_triggers_at_maximum_energy, no_cost
- stat values at gem level 20: 97.699996948242

### MetaCastOnMeleeKillPlayer (act_str.lua)
- name: "Cast on Melee Kill"
- description: "While active, gains Energy when you kill enemies with Melee Attacks and triggers socketed spells on reaching maximum Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, GeneratesEnergy, TriggersOtherSkill
- constantStats: cast_on_melee_kill_gain_X_centienergy_per_monster_power_on_melee_kill=300
- stats: generic_ongoing_trigger_triggers_at_maximum_energy, generic_ongoing_trigger_maximum_energy_is_total_of_socketed_skills, base_deal_no_damage

### SupportMetaCastOnMeleeKillPlayer (act_str.lua)
- name: "SupportMetaCastOnMeleeKillPlayer"
- requireSkillTypes: Spell, Triggerable, AND
- excludeSkillTypes: InbuiltTrigger, CannotHaveCooldown
- addSkillTypes: Triggered, Cooldown
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10; trigger_meta_gem_damage_+%_final=50
- stats: triggered_by_generic_ongoing_trigger, generic_ongoing_trigger_triggers_at_maximum_energy

### MetaCastOnMeleeStunPlayer (act_str.lua)
- name: "Cast on Melee Stun"
- description: "While active, gains Energy when you Stun enemies with Melee Attacks and triggers socketed spells on reaching maximum Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, GeneratesEnergy, TriggersOtherSkill
- constantStats: cast_on_melee_stun_gain_X_centienergy_per_monster_power_on_stun=200; cast_on_melee_stun_gain_X_centienergy_per_monster_power_on_heavy_stun=1000
- stats: generic_ongoing_trigger_triggers_at_maximum_energy, generic_ongoing_trigger_maximum_energy_is_total_of_socketed_skills, base_deal_no_damage

### SupportMetaCastOnMeleeStunPlayer (act_str.lua)
- name: "SupportMetaCastOnMeleeStunPlayer"
- requireSkillTypes: Spell, Triggerable, AND
- excludeSkillTypes: InbuiltTrigger, CannotHaveCooldown
- addSkillTypes: Triggered, Cooldown
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: triggered_by_generic_ongoing_trigger, generic_ongoing_trigger_triggers_at_maximum_energy

### MetaFeralInvocationPlayer (act_str.lua)
- name: "Feral Invocation"
- description: "While active, gains Energy when you spend Mana. Using the Invocation once sufficient Energy is gathered will consume the Energy to create visages which attack once with a socketed Shapeshifting Attack, creating multiple visages if it has enough Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, Invocation, GeneratesEnergy, TriggersOtherSkill, AttackInPlace, Cooldown
- quality per 1%: energy_generated_+%=1
- gem level 1 row: cooldown = 0.2, levelRequirement = 0, spiritReservationFlat = 60, storedUses = 1,
- gem level 20 row: cooldown = 0.2, levelRequirement = 90, spiritReservationFlat = 60, storedUses = 1,
- constantStats: generic_ongoing_trigger_maximum_energy=500; feral_invocation_clone_spawn_delay_ms=400; feral_invocation_gain_1_energy_per_X_mana_spent=20; feral_invocation_distance_from_target=20
- stats: energy_generated_+%, base_deal_no_damage_over_time, hide_minion_frame
- stat values at gem level 20: 57

### SupportFeralInvocationPlayer (act_str.lua)
- name: "SupportFeralInvocationPlayer"
- requireSkillTypes: Attack, Shapeshift, AND
- excludeSkillTypes: Meta, HasUsageCondition, Triggered, Persistent, UsedByProxy, SupportedByFeralInvocation, NOT, AND
- addSkillTypes: UsedByClone, UsedByProxy, SupportedByFeralInvocation
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: skill_invocation_energy_cost_per_X_ms_of_base_attack_time=10; skill_disabled_unless_cloned=1
- stats: generic_ongoing_triggerer_is_invocation_skill, shapeshift_ignore_form_check, ignore_talisman_inherent_form_restriction, is_feral_invocation, ignore_skill_weapon_restrictions, skill_does_not_pathfind
- stat values at gem level 20: 97.699996948242

### MetaCastLightningSpellOnHitPlayer (act_str.lua)
- name: "Thundergod's Wrath"
- description: "While active, gains Energy when you Hit enemies with Melee Attacks and triggers socketed Lightning spells on reaching maximum Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, Lightning, GeneratesEnergy, TriggersOtherSkill, AttackInPlace
- quality per 1%: energy_generated_+%=0.75
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 90,
- constantStats: cast_lightning_spell_on_hit_gain_X_centienergy_per_monster_power_on_hit=300; skill_desired_amount_override=1
- stats: energy_generated_+%, generic_ongoing_trigger_triggers_at_maximum_energy, generic_ongoing_trigger_maximum_energy_is_total_of_socketed_skills, base_deal_no_damage
- stat values at gem level 20: 57

### SupportMetaCastLightningSpellOnHitPlayer (act_str.lua)
- name: "SupportMetaCastLightningSpellOnHitPlayer"
- requireSkillTypes: Spell, Triggerable, Lightning, AND, AND
- excludeSkillTypes: InbuiltTrigger
- addSkillTypes: Triggered
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: damage_+%, triggered_by_generic_ongoing_trigger, generic_ongoing_trigger_triggers_at_maximum_energy, no_cost
- stat values at gem level 20: 200

### MetaCastOnCharmUsePlayer (other.lua)
- name: "Cast on Charm Use"
- description: "While active, gains Energy when one of your Charms is used and triggers socketed Spells on reaching maximum Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, GeneratesEnergy, TriggersOtherSkill, AttackInPlace
- quality per 1%: energy_generated_+%=0.75
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 90,
- constantStats: cast_on_using_charm_gain_X_centienergy_per_charm_charge_used_on_using_charm=200; skill_desired_amount_override=1
- stats: energy_generated_+%, generic_ongoing_trigger_triggers_at_maximum_energy, generic_ongoing_trigger_maximum_energy_is_total_of_socketed_skills, base_deal_no_damage
- stat values at gem level 20: 57

### SupportMetaCastOnCharmUsePlayer (other.lua)
- name: "SupportMetaCastOnCharmUsePlayer"
- requireSkillTypes: Spell, Triggerable, AND
- excludeSkillTypes: InbuiltTrigger
- addSkillTypes: Triggered
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: triggered_by_generic_ongoing_trigger, generic_ongoing_trigger_triggers_at_maximum_energy
- stat values at gem level 20: 97.699996948242

### MetaCastFireSpellOnHitPlayer (other.lua)
- name: "Fire Spell on Melee Hit"
- description: "While active, gains Energy when you Hit enemies with Melee Attacks and triggers socketed Fire spells on reaching maximum Energy."
- castTime: 0
- skillTypes: HasReservation, OngoingSkill, Meta, Persistent, Buff, Fire, GeneratesEnergy, TriggersOtherSkill, AttackInPlace
- quality per 1%: energy_generated_+%=1.5
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 90,
- constantStats: cast_fire_spell_on_hit_gain_X_centienergy_per_monster_power_on_hit=300; skill_desired_amount_override=1
- stats: energy_generated_+%, generic_ongoing_trigger_triggers_at_maximum_energy, generic_ongoing_trigger_maximum_energy_is_total_of_socketed_skills, base_deal_no_damage
- stat values at gem level 20: 57

### SupportMetaCastFireSpellOnHitPlayer (other.lua)
- name: "SupportMetaCastFireSpellOnHitPlayer"
- requireSkillTypes: Spell, Triggerable, Fire, AND, AND
- excludeSkillTypes: InbuiltTrigger
- addSkillTypes: Triggered
- gem level 1 row: levelRequirement = 0,
- gem level 20 row: levelRequirement = 0,
- constantStats: generic_ongoing_trigger_1_maximum_energy_per_Xms_total_cast_time=10
- stats: damage_+%, triggered_by_generic_ongoing_trigger, generic_ongoing_trigger_triggers_at_maximum_energy, no_cost
- stat values at gem level 20: 400

### SupportBoundlessEnergyPlayer (sup_int.lua)
- name: "Boundless Energy I"
- description: "Supports Meta Skills. Supported Skills generate Energy significantly faster."
- requireSkillTypes: GeneratesEnergy
- excludeSkillTypes: 
- addSkillTypes: 
- gem level 1 row: levelRequirement = 0, manaMultiplier = 15,
- constantStats: energy_generated_+%=35
- stats: 

### SupportBoundlessEnergyPlayerTwo (sup_int.lua)
- name: "Boundless Energy II"
- description: "Supports Meta Skills. Supported Skills generate Energy significantly faster."
- requireSkillTypes: GeneratesEnergy
- excludeSkillTypes: 
- addSkillTypes: 
- gem level 1 row: levelRequirement = 0, manaMultiplier = 15,
- constantStats: energy_generated_+%=45
- stats: 

### SupportEnergyCapacitorPlayer (sup_int.lua)
- name: "Energy Capacitor"
- description: "Supports Invocation Skills which Trigger other Skills. Supported Skills have significantly higher Maximum Energy."
- requireSkillTypes: Invocation
- excludeSkillTypes: 
- addSkillTypes: 
- gem level 1 row: levelRequirement = 0, manaMultiplier = 30,
- constantStats: skill_maximum_energy_+%=80
- stats: 

### SupportEnergyRetentionPlayer (sup_int.lua)
- name: "Energy Retention"
- description: "Supports Meta Skills. Supported Skills gain a chance to refund a portion of Energy used when Triggering other Skills."
- requireSkillTypes: GeneratesEnergy
- excludeSkillTypes: 
- addSkillTypes: 
- gem level 1 row: levelRequirement = 0, manaMultiplier = 10,
- constantStats: trigger_skills_refund_half_energy_spent_chance_%=35
- stats: 


### 6. Charge, Infusion and Remnant gem text (rendered in D-skill-gems-1_0, same PoB data)

Copied from `data/skill-gems-1_0/gems/<slug>.md` (level 20, or level 1 for
supports):

- Charge Regulation (30 Spirit): "19% increased Skill Speed while you have a
  Frenzy Charge"; "30% increased Critical Hit Chance while you have a Power
  Charge"; "20% more Armour, Evasion and Energy Shield while you have an
  Endurance Charge"; "Consumes one of each Charge every 10 seconds".
- Perpetual Charge: "Supported Skills have 25% chance to not remove Charges but
  still count as consuming them".
- Charged Sparks: "Generate a Power Charge with Supported Skills provides a
  Buff that causes your next 3 Spell casts to Trigger Spark".
- Power Siphon: "76% chance to grant an additional Power Charge on Cull".
- Pinnacle of Power: "Consume all Power Charges to master the elements ... Can
  only be used while you have maximum Power Charges."
- Siphon Elements (30 Spirit): "+5% chance per Power to spawn a Cold Remnant on
  Freezing a target"; "+5% chance to spawn a Fire Remnant on Igniting a
  non-Ignited target"; "+5% chance to spawn a Lightning Remnant on Shocking a
  non-Shocked target"; "Remnants can be collected from 38% further away".
- Mana Remnants (30 Spirit), description: "Picking up a Mana Remnant grants you Mana"
  (excerpt). Stats: "Spawn a Remnant on Critically Hitting a target
  affected by an Elemental Ailment, no more than once every 2 seconds"; "25%
  chance to spawn a Remnant on killing an enemy affected by an Elemental
  Ailment"; "Each Remnant grants 281 Mana"; "Remnants last for 8 seconds".
- Abundant Remnants I / II: "25% / 35% chance for Supported Skills to create an
  additional Remnant". Remnant Potency: "Remnants from Supported Skills have
  25% increased effect". Remnant Resonance: "40% increased effect"; "Effects of
  Remnants generated by Supported Skills occur 5 seconds after being
  collected". Harmonic Remnants I: "allowing those Remnants to be collected
  from further away". Selfless Remnants: "causing those Remnants to affect
  Allies in your Presence when collected instead of you".
- Base cast times (`castTime`, seconds): Comet 2.4, Lightning Conduit 2.4,
  Firestorm 1.4, Fireball 1.2, Arc 1.1, Ball Lightning 1, Hexblast 1, Ice Nova
  1, Frostbolt 0.8, Frost Bomb 0.8, Orb of Storms 0.8, Solar Orb 0.8, Snap
  0.75, Spark 0.7, Galvanic Field 0.65, Living Bomb 0.6, Ember Fusillade 0.4,
  Flameblast 0.25, Bonestorm 0.125.

## Capture notes

- Extracted by a throwaway regex script over the pinned PoB checkout
  (`vendor/pob-poe2.lock`, fe64d19f4060). Level rows for Cast on Melee Kill,
  Cast on Melee Stun and their supports are absent (single-level gems); the
  script printed nothing for them.
- `centienergy` stats are in hundredths: 100 = 1 Energy (PoB SkillStatMap
  divides by 100).
- Spirit, cooldown and level requirement come from the level rows; PoB's
  exporter keeps them from the client.
