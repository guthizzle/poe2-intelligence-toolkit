---
id: R-0729
title: Herald of Ash in the 1.0.1 client tables, against 0.5.5
summary: Herald of Ash's explosion lost its "no hit damage" mark in 1.0 and became an Attack that Hits, with no base damage.
source_type: client-files
source_url: https://github.com/repoe-fork/dat-export
retrieved: 2026-12-29
game_version: 1.0.1
captured_by: Claude
---

## Capture

Commits read: bf1623f (client 1.0.1.2.2), 41a9bbd (1.0.0.2.4), b4229b6 (0.5.5.10). Tables ActiveSkills, GrantedEffectStatSets,
GrantedEffectStatSetsPerLevel, SkillGemSupports.

- Skill types in 1.0: Buff, Attack, Hit, HasReservation, CausesBurning, Area, Fire, Herald, OngoingSkill, Persistent, AttackInPlace,
  UseGlobalStats, NonWeaponAttack. In 0.5.5 it had DamageOverTime and Duration, and not Attack, Hit, NonWeaponAttack or UseGlobalStats.
- Buff part: `herald_of_ash_overkill_threshold_%` 20, `base_deal_no_damage`.
- Explosion part (`HeraldOfAshOnKillPlayer`): `herald_of_ash_%_overkill_damage_as_fire_attack_damage` 30 (level 1) to 49 (level 20),
  `active_skill_base_area_of_effect_radius` 12, `always_ignite`, `replace_main_hand_unarmed_attack_stats_with_nothing_type`.
  Its ignored stats include `base_deal_no_damage`. Critical chance 0, damage multiplier offset 0 (100%), no base damage.
- The explosion had `display_statset_no_hit_damage` in 0.5.5 and has it no longer. In 1.0.1 74 other parts still carry it, among them Toxic
  Grenade's cloud, Oil Grenade's oil ground, Gas Arrow's gas and Herald of Ice's buff part.
- `always_ignite` is on 20 other skill parts, all of skills with the Hit type.
- Not on the explosion: `is_area_damage`, `base_skill_show_average_damage_instead_of_dps`, any "cannot hit" stat. Herald of Blood's
  explosion has the first two.
- Text of the overkill stat: "Ignites as though dealing {0}% of Overkill damage as unscalable Fire damage".
- Recommended supports are a stored list per gem. Herald of Ash: Fire Attunement, Eternal Flame I, Precision I, Elemental Armament II,
  Searing Flame I, Herbalism I, Searing Flame II, Deadly Herald, Magnified Area II, Searing Flame III, Fire Exposure, Precision II, Close
  Combat II, Fire Mastery. In 0.5.5: Magnified Area I, Precision I, Herbalism I, Cannibalism I, Deadly Herald, Direstrike I, Herbalism II,
  Direstrike II, Fire Mastery.

## Capture notes

The tables don't say how the client builds a tooltip, or that the hit lands. No developer post explaining either was found on 2026-12-29.
