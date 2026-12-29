---
id: S-0611
title: Boss life measured from the damage total on the life bar
summary: The tables' boss life holds within 2%; a Powerful Map Boss from tier 11 has about twice it.
domain: endgame
from: [R-0726, R-0727]
game_version: 1.0.1
status: curated
---

## Claims

- The number above a boss's life bar is the total damage to its life; it starts again after 2 to 3 seconds without damage and in a new form (1.0.1) [R-0726] [R-0727]
- Damage to energy shield isn't in it (1.0.1) [R-0726] [R-0727]
- Boss life is base life at the level x the monster's multiplier x 29: read within 2% on three bosses, once the doubling below is counted (1.0.1) [R-0726]
- Count Geonor and Geonor, the Putrid Wolf had 2.02 and 1.97 times that life in a tier 13 map (1.0.1) [R-0726]
- A Powerful Map Boss has about double life from tier 11 up (1.0.1) [R-0727]

## Conflicts

- No client table gives Powerful bosses more life [S-0240] vs twice the life [R-0727] and Geonor measured at twice [R-0726]: the measurement decides that some tier 11+ bosses have it. That they have it for being Powerful rests on the site.

## Gaps

- Whether Geonor was marked Powerful in that map: the video doesn't show the Atlas. `python tools/boss_kills.py show` collects more bosses.
