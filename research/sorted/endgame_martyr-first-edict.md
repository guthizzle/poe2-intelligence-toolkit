---
id: S-0016
title: Martyr of the First Edict (Site of the Chosen) and its new 1.0 reaction lines
summary: First level-100 character to sacrifice itself in Site of the Chosen is deleted; others claim +1 passive point.
domain: endgame
from: [R-0030, R-0031, R-0032, R-0033, R-0280, R-0284]
game_version: 1.0.0
status: curated
---

## Claims

- Site of the Chosen (`MapUniqueReactor_04`) has "Enter the Chamber" (requires `HoodedMentorKilled`;
  fail text "The Martyr must be strong. The Martyr must be brave. You are not worthy."), a chamber
  that plays a sacrifice animation, and "Claim a Mote Of The Martyr's Power" (disabled by
  `MoteInteractionDone`). The map and chamber existed in 0.5.5. (1.0.0) [R-0030, R-0031]
- New in 1.0: flag 6500 `SacrificedForSkillPoint` fires event 1779 ("I've given everything I can.",
  "Time I shuffled off this mortal coil."); flag 1683 `MoteInteractionDone` fires event 1780 ("Their
  sacrifice will not be in vain.", "Power pinched from a corpse. My favourite!"). (1.0.0) [R-0032]
- Community: the first level-100 character in a league to sacrifice itself is deleted; every other
  character in that league can then claim one extra passive point. (0.5/1.0) [R-0033]

## Activation chain

Labels: [CONFIRMED] = shown by a cited client row or file (not an in-game test); [COMMUNITY] = web or player report; [INFERENCE] = reasoning. Confidence uses the harness terms (likely / unverified); no step is confirmed in game yet.

1. Reach Site of the Chosen in the endgame. [R-0030] [CONFIRMED] client data; likely
2. Kill the boss that sets `HoodedMentorKilled`. [R-0031] [CONFIRMED] client data; likely
3. As a level-100 character (community), "Enter the Chamber": the character is sacrificed and
   deleted; line event 1779. [R-0031, R-0032, R-0033] [CONFIRMED] client, [COMMUNITY] outcome; likely
4. Every other character in that league: "Claim a Mote of the Martyr's Power" for +1 passive point;
   line event 1780. [R-0031, R-0032, R-0033] [CONFIRMED] client, [COMMUNITY] outcome; likely

### 2026-12-21 sweep: happened in 1.0

- poe2wiki: the first level-100 character to enter the chamber can be voided and is ranked "Martyr of
  the First Edict" on the leaderboard (screenshot); all other characters in that league claim one extra
  passive point from the glowing sphere. game8 banner: "1.0 Martyr: Congrats, ResurrectEndlessFlame!
  ... Claim your Passive Point at the Site of the Chosen". (1.0.0) [R-0280, R-0284]

## Conflicts

- None found.

## Gaps

Closed 2026-12-23:

- In secrets/secrets-1-0, section 10. The level 100 condition comes from the community and the event has already happened in this league.
