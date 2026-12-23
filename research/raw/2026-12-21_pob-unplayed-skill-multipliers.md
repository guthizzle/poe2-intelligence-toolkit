---
id: R-0310
title: PoB 0.27 numbers for rarely played 1.0 payoff skills (Sundering, Vulnerability, Forge, Tempest, Hailstorm...)
summary: Lvl 20: Sundering cold 1429% per consumed Freeze, visages pass 98-118%, Ice Burst 326%, Hailstorm 50 bolts.
source_type: pob-data
source_url: pob:fe64d19f4060:src/Data/Skills/act_dex.lua, act_str.lua, other.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: thread "Invent powerful builds nobody plays" (Claude)
---

## Capture (gem level 20 unless stated)

- **Elemental Sundering** (spear attack, attackSpeedMultiplier -20): pulse
  radius 5 m, deals no damage, `elemental_sundering_number_of_explosion_allowed`
  20. Explosions per consumed ailment, radius 1.6 m: Cold (Freeze)
  baseMultiplier 14.29, Fire (Ignite) 5.1, Lightning (Shock) 5.72. Cold
  statMap has `elemental_sundering_damage_+%_final_if_created_from_unique`
  (no value in the data). Explosions "Cannot inflict Freeze, Shock or Ignite".
  Cold baseMultiplier at level 25: 20.73.
- **Glacial Lance**: pierces all, 80% phys to cold, 157% more Freeze Buildup.
- **Tempest of the Snowy Peaks** (Master at Arms, Mutewind): "Non-Returning
  Projectiles that touch the Tempest are copied and Trigger a burst of ice
  at the end of their flight"; hit up to 10 times; 10 s; cooldown 6.
  **Ice Burst** baseMultiplier 3.26. Quality: copied projectiles gain added
  cold equal to 10% of thrown weapon's damage.
- **Master at Arms** nodes (D-ascendancies): One with Winter "Freeze you
  inflict can be Consumed +1 times before being removed"; Avalanche
  "Tempests destroyed by Projectiles Trigger Icy Slam"; Myriad Flurry
  "Tempests no longer copy Projectiles"; Heat Mirage "Consuming
  Redblade-Forged causes a Forged Mirage to Echo the Strike".
- **Forge of the Molten One**: Redblade-Forged every 0.6 s within 3 m of the
  sphere; it makes Strikes Trigger a Flare (**Redblade Flare** 1.63); sphere
  Slammed +6 (+4 quality) times; **Molten Eruption** 3.26, cooldown 0.1.
- **Perfect Strike**: attackSpeedMultiplier -70, normal 3.43, Perfect Strike
  wave 11.32, timing window 300 ms, 30% less damage per weapon while dual
  wielding (both hit), +3.5 m melee range, 40% phys to fire.
- **Moment of Vulnerability** (Oracle, Converging Paths): nova 4 m; hitting
  enemies Primed for Stun, Electrocution or Freeze makes a visage lasting as
  long as that immobilisation would; "+98% of damage dealt to temporal
  visages is also dealt to the original targets" (+20% at 20% quality);
  10 s before an enemy can be affected again.
- **Spear of Solaris**: needs 20 Glory; 1 Glory per Shock, Ignite or Freeze
  inflicted; impact 6.12 (+1.4 s attack time), 20 pulses every 0.2 s at
  1.22, Ignited Ground 14.29; projectile count can't be modified.
- **Hailstorm Rounds** (crossbow): store up to 50 bolts (+5 at quality),
  generated at the reload-time interval; 150% more reload speed; each bolt
  2.28, impact radius 1.0 m, spread over 4.0 m from the centre, 200 ms
  between hits; Totemable; attackSpeedMultiplier -45.
- **Tactician** nodes (D-ascendancies): Right Where We Want Them "Projectile
  Damage builds Pin; Pinned enemies cannot perform actions"; Suppressing Fire
  40% more Immobilisation buildup; Cannons, Ready! +1 totem, totems 30% more
  skill speed, only use skills when you fire an Attack Projectile.
- Reference: Eviscerate 2.65 per strike (attackSpeedMultiplier +40); Wind
  Serpent's Fury thrust 5.98, serpent 3.98 per Frenzy Charge; Abyssal
  Apparition casts at 50% less damage; Lightning Conduit cast time 2.4 s.

## Capture notes

PoB baseMultiplier = % of weapon (attack) damage. PoB does not say how many
times one Freeze is consumed per Sundering pulse; the extra-consume rule is
in mechanics/buildup-and-stun (Rares +1, Uniques +2).
