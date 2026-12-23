---
id: T-0031
title: Does a second flask use while one is running queue, refresh or stack?
summary: Mana flask used twice in a row; the mana series' rate and duration tell queue, refresh and stack apart.
game_version: 1.0.0c
status: answered
known_by: theoretical
answers: status.md "Lich mana confirmations ... second flask use queue/refresh/stack"; mechanics/flasks-charms open question
best_answer: no game text found (mechanics/flasks-charms); inference: one flask buff icon per flask suggests one effect at a time (queue or refresh), not stack
---

## Question and best answer now

> Settled 2026-12-21 (sweep): queues. Pathfinder's Enduring Elixirs "Life Flask Effects do not Queue" and the mana twin imply queueing is the default (confirmed, game text) [S-0225]. Optional confirmation.

Using the same Mana Flask again while its recovery is still running: does the second use wait
(queue), restart the timer losing the rest (refresh), or run alongside (stack)? No 1.0 game text
or test found (mechanics/flasks-charms, open questions). Best guess (inference): not stack, since
the buff bar shows one effect per flask; between queue and refresh there is no evidence.

## Hypotheses

With a flask of amount A over duration D (from its Ctrl+C text) and the second use at D/2:

- **Stack** rate doubles for D/2: total ≈ 2A, ends at 1.5 D.
- **Queue** rate stays 1×, total ≈ 2A, ends at 2 D.
- **Refresh** rate stays 1×, total ≈ 1.5A, ends at 1.5 D.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Mana series: recovery rate above regen, total and end time | region `mana_text` 20 fps, F8 at each use | `track`; `gain` windows; slope per 0.25 s |
| A and D | Ctrl+C on the flask | `item` |

## Fixed conditions

Hideout or a cleared area, not casting, mana below 40% so it can't hit max, no Lavianga's or
other flask effects, no Arcane Surge. Same flask every run.

## Runs

| Run | Label | Change | Repeats |
|---|---|---|---|
| Control | `T0031-C` | one use | 3 |
| Variable | `T0031-V` | second use at about half the duration | 3 |

## Steps (owner)

1. Start capture `-Fps 20`, label `T0031`. **Ctrl+C** on the mana flask.
2. Spend mana to under 40%, stand still 2 s. **F8**, use the flask. Wait until mana stops rising
   faster than regen plus 2 s. Three times (control).
3. Spend mana again. **F8**, use the flask; at half its duration (Claude gives the seconds from
   its copy) **F8** and use it again. Wait until it stops. Three times (variable).
4. Stop capture.

## Analysis (Claude)

1. `track` the frames; regen from 2 s before the first F8 (`gain` trend).
2. Control: total A_c and duration D_c per use (check against the copy).
3. Variable: rate in the second half vs the first, total, end time relative to the first F8.

## Pass/fail

- Stack if the rate after the second F8 is ≥ 1.7 × the first and total ≥ 1.8 A_c.
- Queue if the rate stays 0.8-1.2 × and the end comes at ≥ 1.8 D_c with total ≥ 1.8 A_c.
- Refresh if the rate stays 0.8-1.2 ×, end at about 1.5 D_c, total 1.3-1.7 A_c.
- Anything else: report the numbers; rerun with the second use at D/4.

## Result

Not run yet.
