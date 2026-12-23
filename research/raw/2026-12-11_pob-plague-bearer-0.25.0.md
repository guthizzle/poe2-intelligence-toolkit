---
id: R-0002
title: Plague Bearer as defined in Path of Building PoE2 0.25.0 data
summary: PoB 0.25.0 data for Plague Bearer (still pre-1.0 values): 30 Spirit buff storing 4%; nova deals stored amount.
source_type: pob-data
source_url: pob:9a094f80853e:src/Data/Skills/act_dex.lua, src/Data/Gems.lua, src/Data/StatDescriptions/skill_stat_descriptions.lua
retrieved: 2026-12-11
game_version: pre-1.0
captured_by: harness setup thread (Claude)
---

## Capture

Gem (Gems.lua, `Metadata/Items/Gems/SkillGemPlagueBearer`):

- Dexterity gem, Tier 4, natural max level 20, requires 100 Dex at full level.
- gemType "Buff"; tags: Persistent, AoE, Physical, Chaos, Nova.
- Grants `PlagueBearerPlayer` and `PlagueBearerNovaPlayer`.

Buff (`PlagueBearerPlayer`, act_dex.lua):

- Description: "While active, stores a portion of the Poison Damage you deal.
  Using this Skill unleashes the stored Poison to damage and Poison enemies
  around you."
- Types: Buff, OngoingSkill, HasReservation, Persistent, AttackInPlace.
- Spirit reservation: 30 flat at every level 1-40.
- Constant stat `plague_bearer_gains_%_of_damage_from_inflicted_poisons` = 4.
- Quality: +0.1 of that stat per 1% quality (so up to +2 at 20%).
- Alt quality: 2.5% `poison_effect_+%_vs_non_poisoned_enemies` per 1%.
- `plague_bearer_maximum_stored_poison_damage` by gem level: 1: 43, 5: 288,
  10: 1320, 15: 4728, 18: 9638, 19: 12142, 20: 15257, 21: 15905, 22: 17245,
  25: 26320, 30: 33592, 40: 54716.
- Stat text: "Stores {0}% of Expected Poison damage, up to {1}" / "Deals
  Physical damage equal to the stored Poison".

Nova (`PlagueBearerNovaPlayer`, hidden):

- Types: Area, UsableWhileMoving, Nova, Physical, Chaos, Damage,
  UsableWhileShapeshifted. castTime 1.
- Cost listed as Mana 0 at every level.
- Base radius 18; `plague_bearer_nova_area_+%_final_per_incubation_%` 6.
- 100% base chance to Poison on hit; its own poisons are not stored
  (`active_skill_poisons_are_not_stored_by_plague_bearer`).
- -80% final stun multiplier on hit; can be used while moving at -70% movement
  speed.

## Capture notes

- PoB 0.25.0 is the 1.0 update (its changelog opens with "1.0 Updates"), but
  its Plague Bearer data is still pre-1.0: 4% and 15257 at level 20, where the
  1.0.0 notes say 6% and 22886 (R-0003).
- Metadata correction, 2026-12-11 (same day, before any use): game_version
  was first landed as 1.0.0 and is now pre-1.0. The capture itself is unchanged.
- PoB lists the nova's cost as Mana 0, while R-0001 says 1.0.0 changed
  "0 Mana Cost" skills including Plague Bearer to no cost. Likely the same in
  play; flagged in S-0002.
- "Incubation" is referenced by stat id only; its in-game meaning is not
  captured here.
