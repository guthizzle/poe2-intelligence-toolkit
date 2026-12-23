---
id: S-0232
title: Queen's Procession 1.0 base damage and self heavy stun
summary: Queen's Procession 1.0: no base damage in client or PoB 0.27.0; Edyrn's Tusks likely blocks the self heavy stun.
domain: skills
from: [R-0040, R-0261, R-0262, R-0263]
game_version: 1.0.0
status: curated
---

## Claims

- Client 2026-12-18: the swarm's stat set still has only the self-damage stats (6-9 at L1, 39-59 at
  L20), BaseMultiplier -7500 (L1) to -2200 (L20), no weapon or base damage stat. (1.0.0) [R-0261, R-0040]
- poe2db 2026-12-21: "Attack Damage: (25—78)% of base"; level table 25% (L1) to 78% (L20);
  types UseGlobalStats, NonWeaponAttack; text "not based on your Weapon's damage". (1.0.0) [R-0262]
- PoB 0.27.0 (pinned) has no Queen's Procession skill data. (1.0.0) [R-0263 setup; grep of
  src/Data/Skills returns no QueensProcession entry]
- Edyrn's Tusks in PoB 0.27.0 and poe2db: "Cannot be Heavy Stunned while Sprinting" and "Possessed by
  Spirit Of The Boar" (current version). (1.0.0) [R-0040, R-0263]

## Conflicts

- None.

## Gaps

Closed 2026-12-23:

- Both best readings are now in secrets/secrets-1-0, section 1, marked unverified, with a test for the damage.
