---
id: T-0060
title: How often does Catalysing Elements explode on a Gale Tornado?
summary: Catalysing Discharges in 10 seconds of one Lundara's Gale Tornado on Shocked Ground, with one and two Berek's rings, and with neither.
game_version: 1.0.1
status: done
known_by: in-game measurement [R-0721]
answers: Whether Catalysing Elements belongs in the Gale Tornado Invoker, and whether Berek's rings set it off without ground
best_answer: "Every boosted twister can set it off, with one 0.5 s cooldown shared by all elements: 1.2 a second at no cooldown recovery. Berek's rings set it off without ground. Every discharge sits on the Tornado, never on the twisters."
---

## Question and best answer now

Catalysing Elements triggers a discharge "when boosted by an allied Elemental Ground Surface" [gem/catalysing-elements], with a 0.5 s
cooldown [mechanics/ignited-ground#what-interacts-with-it]. Lundara's Gale fires five twisters every 2.5 s [gem/lundaras-gale]. The text
doesn't say whether each twister counts or only the Tornado, nor whether Berek's rings ("count as being boosted") set it off.

## Hypotheses

Rates for 10 s after the Tornado lands, with about 60% increased Cooldown Recovery Rate.

- **H1** Every boosted twister can set it off: about 20 discharges, and never fewer than 12.
- **H2** Once per Gale volley: 3 to 9.
- **H0** Once per Tornado: 1 or 2.
- **R** The rings set it off without ground: the ring runs match the ground runs. Otherwise they match the control.
- **S** Each element has its own cooldown: both rings give at least 1.5 times one ring. Only readable if R holds.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Discharges a take | `screen` recording at 30 fps, no enemies in sight | frames compared with the control takes by a tool; the judged frames are saved |
| Supports, cooldown recovery, ring and boot lines | Ctrl+C and one screenshot | `testlab.py item` |

## Fixed conditions

A character of level 52 or higher in the hideout, no monsters. Tornado with exactly Lundara's Gale and Catalysing Elements. No Byrnabas (its own
tornado would be counted), no Elemental Conflux. One cast a take, the same circles run in every take.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `none` | no ground, no Berek's ring | 3 |
| Ground | `boots` | Wake of Destruction, Shocked Ground | 3 |
| One ring | `grip` | Berek's Grip, no ground | 3 |
| Two rings | `both` | Berek's Grip and Berek's Pass, no ground | 3 |

## Steps (owner)

`app/pool/T0060.txt`.

## Analysis (Claude)

1. In each take find the frame where the Tornado appears; the window is the 10 s after it.
2. Count new round flashes that the control takes never show. Lightning and cold ones apart in `both`.
3. Compare the medians with the hypotheses; correct the rate for the copied Cooldown Recovery Rate.

## Pass/fail

- H1 at a median of 12 or more in `boots`, H2 at 3 to 9, H0 at 2 or fewer; 10 or 11: repeat.
- R if the `grip` median is at least half the `boots` median.
- Inconclusive if any control take shows a discharge. If no take at all shows one, a discharge may need an enemy: repeat beside one.

## Result

Run 2026-12-28, twelve complete takes [R-0721], summed up in [S-0609]. Flashes a Tornado: none in the control, about 13 with Shocked Ground,
with one ring and with two.

- **H1 holds**, at a lower rate than predicted because the character had no known Cooldown Recovery Rate: three discharges every 2.5 s. The gaps
  (0.88, 0.88, 0.74 s) are what a 0.5 s cooldown makes of one twister each 0.44 s.
- **R holds**: one ring matches the ground.
- **S fails**: two rings give the same number, each lightning or cold. The cooldown is shared.
- Weak spot: no take had ground without the support. The gaps fit the cooldown so closely that the flash can hardly be anything else.
- Not measured: several Tornadoes at once, and more Cooldown Recovery Rate.
- **Where they land** [R-0722]: all 44 discharges looked at sit on the Tornado (about 2 m), none on a twister that has moved away. So the support
  adds damage only to what stands in the Tornado, and a plain damage support clears better.
