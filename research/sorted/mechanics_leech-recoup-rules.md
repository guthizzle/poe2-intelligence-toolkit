---
id: S-0204
title: Leech rate limits and recoup duration history
summary: No max leech rate: one instance per resource (highest rate first, 0.5.0), 40k damage cap; recoup 8 s since 0.1.
domain: mechanics
from: [R-0200, R-0201, R-0202, R-0203]
game_version: 1.0.0
status: curated
---

## Claims

- Only one Leech instance per resource applies at a time; the highest-recovery-rate instance recovers until it expires, then the next-highest applies. (0.5.0, official) [R-0202]
- Hits count as at most 40,000 damage for leech (EffectiveMaxDamageForLeech 40000). (0.5.0-1.0.0) [R-0200, R-0202]
- No maximum-leech-rate stat exists in the 1.0 client (0 matches); leech speed stats ("leech_rate_+%", life/mana/ES variants) do. (1.0.0) [R-0200]
- Leech lasts one second per instance; PoB divides 1 s by leech rate mods and models no rate cap. (1.0.0, PoB 0.27.0) [R-0200, R-0201]
- Recoup: recover the stated % of Hit damage taken over 8 seconds. (1.0.0) [R-0200]
- maxroll's defence guide of 27 Dec 2024 (0.1) already gives recoup "over 8 seconds"; no patch note changes it. (0.1-1.0.0) [R-0202, R-0203]
- Recoup triggers "when you take damage from a Hit"; Sacrifice "does not count as taking damage". (1.0.0) [R-0200]

## Conflicts

- None.

## Gaps

- None.
