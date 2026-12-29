---
id: R-0726
title: Boss life worked out from the damage total the game shows, three fights in 1.0 videos
summary: Damage total over bar lost gives boss life within 2% of the tables; Geonor in a tier 13 map has twice that.
source_type: video
source_url: https://www.youtube.com/watch?v=QHdXqHR8znI
retrieved: 2026-12-29
game_version: 1.0.1
captured_by: boss kill session
---

## Capture

The game prints a number at the top right above a boss's life bar. Read twice a second with the length of the bar, on two public videos of a
Duelist (second one: https://www.youtube.com/watch?v=P0QCPCuF4OQ). Life is the slope of damage against bar lost.

| Boss, map | Bar lost while read | Damage total | Life worked out | Life by the tables | Times |
|---|---|---|---|---|---|
| Count Geonor, tier 13 (level 77) | 51% | 1,902,265 | 3.73M | 1.852M | 2.02 |
| Geonor, the Putrid Wolf, same map | 69% | 3.90M | 5.65M | 2.863M | 1.97 |
| Phya, Sentinel of the Cradle, tier 15 | 100% | 5.55M | 5.53M | 5.477M at level 80, 4.382M at 79 | 1.01 or 1.26 |

- The number only grows while damage goes on, damage over time included, fades about 2 to 3 seconds after the last damage, and then starts again from 0.
- It starts again when the boss changes form (Geonor to the wolf).
- With energy shield up it moved by a few thousand while the shield fell from full to none: damage to the shield isn't in it.
- Count Geonor's bar stopped at 49%, the start of his second form.

## Capture notes

Neither video shows the map's modifiers or says that the boss was a Powerful one. Phya's area level isn't shown either: 80 fits, 79 would need 26%
more life. Pixels of a compressed video: the bar's end is known to about half a percent.
