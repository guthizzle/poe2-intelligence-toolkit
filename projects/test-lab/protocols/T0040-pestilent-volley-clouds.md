---
id: T-0040
title: Does every Pestilent Volley gas cloud on one boss explode when a Detonator hits?
summary: Mana gained with Thief's Torment when Fire Trap detonates 0, 1 and 2 volleys of gas clouds on one poisoned boss.
game_version: 1.0.0c
status: dropped
known_by: theoretical
answers: R-0356 (Pestilent Volley detonation build at 13M or up to 8x that)
best_answer: No (1.0.0 notes, R-0090): overlapping gas clouds exploding together hit a target once, so the test is not needed.
---

## Question and best answer now

Pestilent Volley fires 8 knives at 20% quality. Each knife lodged in a poisoned
enemy creates a Gas Cloud, and a Detonator hit makes the cloud explode for 898%
of weapon damage. PoB counts one explosion per volley [R-0356]. The game text
says one cloud per knife. No cloud limit is in PoB's or poe2db's data, though
the skill carries the Limit tag. Likely, not tested.

## Hypotheses

Thief's Torment gives 15 Mana per enemy hit with attacks. Gas explosions and
Fire Trap are attack hits.

- **H1** Every lodged knife's cloud explodes: about 15 x (1 + 8) = 135 Mana at
  the detonation after one volley, and about 255 after two volleys.
- **H0** One explosion per detonation: 30 Mana after one volley and after two.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Mana over time | `capture.ps1` region `mana_text`, 20 fps | `testlab.py track`, `steps` |
| Gem levels and quality, ring text | Ctrl+C at the start | `testlab.py item` |
| Moment of each detonation | F8 just after the trap goes off | Client.txt "Screenshot saved." |

## Fixed conditions

One character with daggers, Pestilent Volley at 20% quality and no support,
Fire Trap with no support, Thief's Torment worn, no other Mana on hit, no leech,
no flasks, Mana below half before each detonation. One unique boss that stands
still and survives 10 s, poisoned by one Viper Strike (or any poison hit)
before each volley. Point-blank range, nothing else near.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0040-C` | poison, no volley, Fire Trap on the boss | 3 |
| Variable 1 | `T0040-V1` | poison, one volley, wait 1 s, Fire Trap | 3 |
| Variable 2 | `T0040-V2` | poison, two volleys, wait 1 s, Fire Trap | 3 |

## Steps (owner)

1. Start the capture with `start-test.cmd -Fps 20` and the label `T0040`.
2. Press Ctrl+C on Pestilent Volley, Fire Trap and the ring.
3. Spend Mana until it is below half (use any skill on empty air).
4. Viper Strike the boss, throw Fire Trap under it, and press F8 when it explodes.
5. Repeat steps 3 and 4 twice more.
6. Spend Mana, Viper Strike the boss, throw one Pestilent Volley into it, wait
   one second, throw Fire Trap under it, press F8 when it explodes. Do this 3 times.
7. Same as step 6 with two volleys before the trap. Do this 3 times.
8. Press Enter to stop the capture.

## Analysis (Claude)

1. `python testlab.py session <folder>`; mark each F8 in the Mana track.
2. Mana jump at each detonation = Mana 0.3 s after the F8 minus Mana just before
   the trap exploded, net of regeneration (`testlab.py gain`).
3. Explosions = jump / 15. Subtract the control's count (Fire Trap's own hit).

## Pass/fail

- H1 if V1 shows 6 or more extra explosions and V2 shows more than V1.
- H0 if V1 and V2 each show 0 to 1 extra explosion.
- In between: the extra count is the real multiplier on PoB's number. V2 equal
  to V1 means a cloud limit at that count.
- Inconclusive if the control is not 15 to 30 Mana.

## Result

Dropped before running (2026-12-22): the official 1.0.0 notes (R-0090, line 1927)
say "Fixed a bug where overlapping Gas Clouds exploding at the same time would
sometimes hit the same target multiple times". H0 holds by text.
