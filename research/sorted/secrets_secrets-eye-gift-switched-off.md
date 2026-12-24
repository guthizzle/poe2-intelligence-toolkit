---
id: S-0582
title: The Eye of Chayula gift line is switched off in the client
summary: "Gift the Eye of Chayula" requires flag NEVER_SET, GGG's switch-off for dialogue; so exchange 2 is off since 1.0.0.
domain: secrets
from: [R-0691]
confidence: likely
status: open
game_version: 1.0.1
---

## Claims

- The gift line (NPCTalk 2225) needs flag `NEVER_SET`, the same gate on dialogue that is plainly off in 1.0 (old
  endgame Expedition vendors, Navali's card trade). So the line cannot show, and exchange 2 is switched off; it has
  been since 1.0.0. (1.0.1) [R-0691]
- The line belongs to the back-room Dreamer the player talks to; no other Chayula version, quest moment or class is
  involved. (1.0.1) [R-0691]
- Recheck on each patch or hotfix: whether row 2225 still lists flag 72. (1.0.1) [R-0691]
- The back-room object and the back-room Dreamer are placed only in `hub.arm` (the Monastery of the Keepers, the
  room with Ailith and the stash), searched across every 1.0.1 .arm, .tmd and .ot; no other place holds either.
  (1.0.1) [R-0691]
