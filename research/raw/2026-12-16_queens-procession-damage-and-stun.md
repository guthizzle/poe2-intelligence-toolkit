---
id: R-0040
title: Queen's Procession 1.0 damage stats, 0.5.5 diff, and Heavy Stun answers
summary: 1.0 client has no base damage for the swarm (0.5.5: 171-256 at gem 20); Heavy Stun fixes for its self-hits.
source_type: pob-data
source_url: repoe-fork/dat-export current/poe2/heuristics/csv 0a84014 (1.0.0.4.3) and b4229b6 (0.5.5.10); pob:bad4982:src/TreeData/1_0/tree.lua; https://poe2db.tw/us/Queens_Procession ; https://poe2db.tw/us/Edyrns_Tusks ; https://github.com/BunkerWars/poe2-ritualist-secret
retrieved: 2026-12-16
game_version: 1.0.0
captured_by: Queen's Procession build thread (Claude)
---

## Capture

### Skill stat set, 1.0 (dat-export HEAD)
- GrantedEffects 9649 `QueensProcessionReservationPlayer`: StatSet 9635, no AdditionalStatSets, LifeLeech 2, CastTime 1000.
- GrantedEffectStatSets 9635: ImplicitStats `cooldown_recovery_modifiers_also_apply_to_repeat_interval`,
  `base_skill_show_average_damage_instead_of_dps`, `player_is_not_inherently_immune_to_heavy_stun`,
  `self_hits_apply_heavy_stun`, `disable_visual_hit_effect`. ConstantStats: skill_desired_amount_override 1,
  locust_dash_additional_travel_distance 5, active_skill_base_area_of_effect_radius 30,
  locust_sprint_turn_rate 300, active_skill_heavy_stun_decay_after_action_delay_ms 4000,
  locust_dash_damage_+%_final_per_stack 2, maximum_locust_stacks 50,
  base_cooldown_modifiable_repeat_interval_ms 300, locust_dash_self_hit_stun_multiplier_+%_final 100.
- GrantedEffectStatSetsPerLevel (StatSet 9635): FloatStats only
  `active_skill_minimum/maximum_physical_self_damage_to_take` (0.8 / 1.2): level 1 = 6-9, level 20 = 39-59.
  AttackCritChance 0. BaseMultiplier -7500 (L1) to -2200 (L20), i.e. 25% to 78% attack damage.
- No weapon or added-damage stat in the set. Fifteen other 1.0 stat sets still carry
  `main_hand_weapon_minimum/maximum_physical_damage` (e.g. HeraldOfBloodExplosionPlayer, TriggeredTrailOfCaltropsPlayer).

### Same skill, 0.5.5.10 (dat-export b4229b6)
- GrantedEffectStatSets 8281: ImplicitStats also had `replace_main_hand_unarmed_attack_stats_with_nothing_type`;
  repeat interval 500 ms.
- Per level: FloatStats `main_hand_weapon_minimum/maximum_physical_damage` and the self-damage pair.
  Level 1: 6-9 weapon physical, 1-2 self damage, 6% crit, -5000. Level 20: 171-256 weapon physical,
  34-51 self damage, 6% crit, BaseMultiplier 8100 (181%).

### poe2db 1.0 tooltip (Queens_Procession)
- "While active, Sprinting turns you into a locust swarm which deals Physical Attack damage, which is not
  based on your Weapon's damage ... You take damage and gain Heavy Stun buildup if this Hits any targets,
  but damage you take from other sources while sprinting will not apply Heavy Stun or interrupt your sprinting."
- 3 m radius; hits every 0.3 s; cooldown recovery applies to hit frequency; self damage and 1 Swarm's Advance
  if it hits (max 50); 100% more stun buildup from that damage; 2% more damage per stack; stun buildup cannot
  empty while you have stacks; lose stacks 4 s after sprinting. Quality: up to 10% cooldown recovery.
- Types include NonWeaponAttack, AffectedByCooldownRate, HasReservation. Supported by Life Leech I-III, Bleed I-IV,
  Brutality, among 202 supports.

### Heavy Stun answers
- poe2db Edyrns_Tusks (Iron Cuirass, level 11): "(120-160)% increased Armour", "Cannot be Heavy Stunned while
  Sprinting", "Possessed by Spirit of the Boar", "(15-20) to (25-30) Physical Thorns damage". Version history:
  "1.0.0 - Rebalanced ... Now grants Cannot be Heavy Stunned While Sprinting, and Possessed by Spirit of the Boar.
  No longer has 50% reduced Slowing Potency ... No longer grants 50% chance to inflict Bleeding on Hit.
  Existing Items are not affected." (PoB bad4982 still shows the pre-1.0 Edyrn's Tusks.)
- PoB bad4982 1_0 tree: keystone Unwavering Stance "Cannot be Light Stunned / Hits taken while Sprinting only
  cause 35% Heavy Stun buildup / Movement Speed bonus from Sprinting is halved". Pathfinder notable Running
  Assault has "Cannot be Heavy Stunned while Sprinting" (not Ritualist).
- PoB bad4982 ModItem: "Adds (12-19) to (22-32) Physical Damage to Attacks" (level 75) rolls on ring, gloves, quiver.

### Ritualist ascendancy graph (PoB bad4982 1_0)
- Start 36365 links to Movement Speed 22661, Physical Damage 11776, Reduced Mana/Spirit/Resistances,
  Life Recovery Rate, Charm Charges. 22661 -> As the Whispers Demand -> Movement Speed 30100 -> Devotion to the King.
  11776 -> Corrupted Lifeforce. Reduced X -> Unfurled Finger -> Attributes 3223 -> Mystic Attunement.
- PoB has no skill data for Queen's Procession (only a name row in Export/Skills/SkillGems.txt).

### Third-party theorycraft
- BunkerWars/poe2-ritualist-secret (GitHub, read 2026-12-16): same inferred unlock (Ritual Sacrifice on the
  Queen in the Mists), "untested in game"; says base damage is not in the 1.0 client; proposes Edyrn's Tusks
  for the self-stun ("inference ... I haven't tested it").

## Capture notes

The tooltip text "not based on your Weapon's damage" survives in 1.0 while the stats that set the swarm's own
base were removed; what the swarm's damage is based on in 1.0 is not shown by the client.
