---
id: R-0321
title: Pinned PoB under-reserves Spirit and carries charge config into levelling stages
summary: PoB fe64d19f reserves Spirit only for Eternal Rage of 7 buffs; Use Frenzy Charges makes consumed-Frenzy nodes live.
source_type: pob-data
source_url: pob:fe64d19f40608af7595d4a737441c7651aa33e2f:src/Modules/CalcDefence.lua; src/Modules/ConfigOptions.lua
retrieved: 2026-12-21
game_version: 1.0.0c
captured_by: thread "Build the Frenzy Spiral Deadeye"
---

## Capture

### Spirit reservation (headless PoB, Frenzy Spiral endgame tree, level 96)

- mainOutput: Spirit 232, SpiritReserved 100, SpiritUnreserved 132.
- activeSkillList entries with `grantedEffectLevel.spiritReservationFlat`:
  Combat Frenzy 30, Charge Regulation 30, Eternal Rage 100, Alchemist's Boon 30,
  Herald of Ice 30, Ghost Dance 30, Wind Dancer 30 (sum 280).
- Only Eternal Rage gets `skillData.SpiritReservedBase` (100). The other six
  reserve nothing in PoB, so PoB showed 132 Spirit free while the set needs 280.
- Same on the Acts 3-4 stage (level 45): Spirit 60, reserved 0, need 150.
- The ladder character (poe.ninja naneinf-0006/spiralvali) runs Combat Frenzy,
  Charge Regulation, Eternal Rage, Alchemist's Boon, Herald of Ice = 220 of 232.
  Ghost Dance and Wind Dancer were added by this harness and overbook it by 48.

### Charge config in levelling stages

- ConfigOptions `useFrenzyCharges` ("Do you use Frenzy Charges?"), when on,
  also makes "if you've consumed a Frenzy Charge in the past 8 seconds" true.
- Acts 1-2 stage (level 25, Electrocuting Arrow, no Frenzy consumer): TotalDPS
  1422 with it on, 989 off (+44% from Frenetic, The Frenzied Bear and two
  "Damage if Consumed Frenzy Charge" smalls). Acts 3-4 (Rain of Arrows, which
  consumes a Frenzy Charge for more arrows): 11307 on, 6877 off.
