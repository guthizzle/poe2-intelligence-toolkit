---
id: mechanics/energy-shield
title: Energy Shield and Recharge
summary: ES takes damage before Life; chaos removes double; bleed/poison bypass; recharge 12.5%/s after 4 s; CI, EB.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0023, S-0201]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Energy Shield takes damage instead of Life. Chaos damage removes twice as much
ES; Bleeding and Poison bypass ES and hit Life directly. Lost ES recharges at
12.5% of maximum per second after a 4 s delay, and any further ES loss restarts
the delay [S-0023].

## How it works

- Recharge rate mods ("increased Energy Shield Recharge Rate") change the
  12.5%/s; "faster start of Energy Shield Recharge" shortens the 4 s delay
  (PoB: delay / (1 + faster start)). The item modifier for faster start rolls
  up to 33% in 1.0 (was 55%) [S-0023].
- Life Recharge (Eternal Youth) uses the same 12.5%/s and 4 s, and ES recharge
  mods also apply to it [S-0023].
- ES bypass: "X% of Damage taken bypasses Energy Shield" (Heavy Buffer 5%) sends
  that share past ES [S-0023].
- Low Energy Shield = 35% of maximum or less [S-0023].

## Keystones that change ES (1.0 text)

- Chaos Inoculation: Maximum Life is 1; immune to Chaos damage and Bleeding.
- Eldritch Battery: convert 100% of maximum ES to maximum Mana; mana costs
  doubled.
- Zealot's Oath: excess life regeneration is applied to ES; ES does not
  recharge.
- Scarred Faith: 5% of physical damage prevented recouped as ES per monster
  Power; no recharge, no ES regeneration, ES cannot recover above Armour.
- Eternal Youth: Life recharges instead of ES; 50% less life from flasks.
- Embrace the Night (new in 1.0): no Spirit; Nightguard (100 base, +10 per
  level) is reserved instead of losing ES or Life, for 5 s.

All [S-0023].

## Pitfalls

- Damage over time keeps resetting the recharge delay while it ticks on ES.
- CI's immunity covers Bleeding and all Chaos damage (poison included), so
  the ES-bypassing ailments cannot touch a CI character's 1 Life.
- Order versus Mind Over Matter: ES takes hits before MoM's mana share
  (`likely`); see `mechanics/damage-taken-order` [S-0201].

## Open questions

None open.
