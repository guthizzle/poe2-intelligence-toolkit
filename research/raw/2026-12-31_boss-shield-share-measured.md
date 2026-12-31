---
id: R-0734
title: Boss life off the life bar against the client's energy shield column, 68 campaign fights
summary: Bosses with 20% in the client's energy shield column had 0.79 times the tables' life, those with 0% had 0.98 times.
source_type: in-game
source_url: in-game
retrieved: 2026-12-31
game_version: 1.0.1
captured_by: boss kill session
---

## Capture

`tools/boss_reader.py` read life bar and damage total off the screen in campaign boss fights, area levels 7 to 64. Life is the damage dealt over the share
of the bar lost. It was divided by base life at the area level x the monster's multiplier x 29 (`data/monsters-1_0`). Fights where the number was
read in under half of the looks are left out.

| Energy shield column | Fights | Median of measured life / tables' life | Within 5% of (1 - column) |
|---|---|---|---|
| 0% | 51 | 0.98 | 35 |
| 5% | 5 | 0.94 | 5 |
| 10% | 4 | 0.89 | 3 |
| 15% | 3 | 0.84 | 3 |
| 20% | 5 | 0.79 | 4 |

Examples: Asinia, the Praetor's Consort 0.79 twice (levels 8 and 9), Ignagduk, the Bog Witch 0.78, Zicoatl, Warden of the Core 0.84, Captain Hartlin
0.94 and 0.97. One boss with 25% (Nero, Pontifex of Utopia) read 0.14 over a fight whose number was hidden for long, and says nothing.

## Capture notes

One player's fights. The rest are fights with several forms or a number that was hidden for a while. Lachlann of Endless Lament had 1.27 times the tables' life in both fights, unexplained.
