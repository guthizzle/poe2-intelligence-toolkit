---
id: mechanics/buildup-and-stun
title: Freeze, Electrocute, Pin and Stun (buildup ailments)
summary: Freeze, Electrocute, Pin, heavy stun fill a buildup bar (primed 40-70%); cold never builds heavy stun; enabler list.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0030, S-0220, S-0221]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Freeze, Electrocute, Pin and Heavy Stun do not roll: hits add **buildup**
to a bar, and the effect lands at 100%. Cold hits build freeze; only
lightning from skills or effects that say so builds electrocute; pin needs a
pinning source; heavy stun builds from every damage type except cold
("Cold hits ... cannot build up Heavy Stun"; PoB agrees) [S-0220]. **Light
stun** is a separate per-hit chance from damage vs maximum life [S-0030].

## Freeze

- Cannot move or act; 4 s on monsters, 2 s on players [S-0030].
- Cold hit damage builds it; a higher ailment threshold means less buildup
  [S-0030].
- Consume effects: Rares allow 1 extra consume, Uniques 2 [S-0030].

## Electrocute

- Interrupts and prevents actions, 5 s (2 s on players per game constants)
  [S-0030].
- Only lightning damage from hits with specific skills or effects (e.g. the
  Electrocute support: "Lightning Damage from Supported Skills Contributes to
  Electrocution Buildup") builds it [S-0030].
- Same extra-consume rule as freeze [S-0030].

## Pin

- Stops moving, being moved and evading; light stuns on pin; 3 s (2 s on
  players); only from pinning sources [S-0030].

## Heavy stun and light stun

- **Heavy stun**: hits fill the stun bar; full bar = heavy stun lasting
  seconds, then harder to heavy stun again shortly. Players and minions
  usually can't be heavy stunned [S-0030].
- **Light stun**: any hit has a chance, up to 100% for a hit equal to the
  target's maximum life; under 15% counts as 0 [S-0030]. Best reading of the
  text: `chance% = 100 x hit damage / target max life x 1.5 (physical) x 1.5
  (player melee)`, capped at 100. Client constants LightStunRatioScale 58
  (players 44) exist, but no text or code says how they enter; PoB does not
  compute enemy light stun at all [S-0220]. Player keyword says under 10%
  counts as 0, the player constant says 15 [S-0220].
- Player physical and player melee damage each get 50% more light stun
  chance and heavy stun buildup (multiplicative: physical melee = 2.25x)
  [S-0030].
- Dazed enemies take 50% more stun buildup [S-0030].

## Priming

Enemies are Primed (for freeze, electrocute, stun or pin) at 40% buildup
(Normal), 50% (Magic), 60% (Rare), 70% (Unique). Many skills consume or
check Primed [S-0030].

## Numbers (game constants, PoB data)

| Buildup | DamageScale | Duration |
|---|---|---|
| Freeze | 2.1 | 4 s (players 2 s) |
| Electrocute | 1.7 | 5 s (players 2 s) |
| Pin | 4.2 | 3 s (players 2 s) |
| Heavy stun | 0.58 | 2 s monster base (`base_heavy_stun_duration_ms`) |

PoB's model: buildup % per hit = `hit x DamageScale / enemy threshold x
(1 + increased) x more x 100` [S-0030]. Confidence on the formula: PoB's,
not confirmed in game.

## Who can build Electrocute and Pin (1.0)

Without an enabler these never build; "increased buildup" alone does nothing
[S-0221].

- **Electrocute:** gems Conductive Runes, Electrocution Trap, Enervating Nova,
  Voltaic Grenade, Sulphite Grenade, Valako's Charge, Voltaic Barrier,
  Electrocuting Arrow (its rod makes all incoming lightning build), Blade
  Vortex / Maligaro's Extraction electrified blades, Kalguuran Standard
  Runemarks, Chargedflame's Volatile Sparks; supports Electrocute, Eonyr's
  Thunder; Neural Overload and Assassin's Mark electrocute Primed targets;
  Coursing Energy notable (on Shocked Ground); The Storm Lord (Master at
  Arms); uniques Kitoko's Current, Brain Rattler, Beyond Reach (chaos too);
  rune Legacy of Brain Rattler [S-0221].
- **Pin:** Artillery Ballista bolts, Bone Cage, Rain of Blades' Falling
  Blade; Pin support (Pin II/III no longer obtainable); Right Where We Want
  Them (Tactician, projectile damage), Touch of the Grave (physical spell
  crits); uniques Chainsting, Bushwhack, Spinehail, Screamcatcher; rune Legacy
  of Bushwhack [S-0221].
- **Scalers only:** Voltaic Mark, Stormshroud, Lockdown, Pinned, Suppressing
  Fire, buildup nodes, jewels, desecrated/minion suffixes, Sine Aequo, Agnar
  [S-0221]. **Turn pin off:** Bone Shrapnel, Darktongue's Reproach [S-0221].

## Where PoB differs or assumes

- PoB's average buildup uses damage before enemy mitigation while its
  min/max use mitigated damage. The game words buildup "based on the damage
  dealt" and says "Pre-mitigation" where it means that, so best answer:
  after mitigation (likely) [S-0220].
- Cold and heavy stun: PoB lists cold in its buildup table but switches it
  off with a flag on every build, so PoB matches the game (no heavy stun
  from cold) [S-0220].
- PoB's enemy threshold for these is one "poise" table by level times the
  matching threshold modifiers; the game names separate Stun, Freeze,
  Electrocute and Pinned thresholds [S-0220].

## Open questions

None open.

- In-game check (light stun formula): ranged lightning spell, no crit, no
  physical, vs Normal monsters of one type in a fixed area level; tune hits to
  about 30% of the monster's life (PoB enemy life for that level). Count light
  stuns over 100 hits. About 30% stunned = the plain `100 x damage / life`
  reading; a steady different ratio (for example near
  0.58 of that) = the ratio scale applies. Repeat at 60% to check it is linear.
- In-game check (mitigation): same freeze hit on two equal monsters, one with
  cold resistance lowered (exposure); a fuller bar on the exposed one means
  buildup uses damage after mitigation.
