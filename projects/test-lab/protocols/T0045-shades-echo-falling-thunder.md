---
id: T-0045
title: Do Shades echo Falling Thunder with its Power Charge damage, and how long do they live beside a boss?
summary: Boss life lost to one Falling Thunder from Stealth with one Shade, against the same slam with none.
game_version: 1.0.0c
status: ready
known_by: theoretical
answers: C-0094 and C-0106 (Shade Thunder Gemling, 21 to 27M with echoes, 11M without)
best_answer: Yes by the game's text, each Shade at half damage, charges included; a boss hit likely kills them. Not tested.
---

## Question and best answer now

Ambushing with a melee attack makes your Shades echo it if a target is in
range [keyword/shade]. An echo deals 50% less damage and is otherwise identical
[keyword/echoing-skills]. Falling Thunder is a melee attack, is not
conditional, and lacks the "not used by duplicants" tag that Parry has in
PoB's skill data. So each Shade should add 50%, charge damage included. Likely, not tested.
Curtain Call's Shades have 788 life at level 13, less than one plain boss hit.

## Hypotheses

Ratio = boss life lost to a slam from Stealth with one Shade / the same slam
out of Stealth with no Shade, both with 3 Power Charges and both critical.

- **H1** The Shade echoes everything: ratio about 1.5.
- **H0** The Shade doesn't echo it: ratio about 1.0.
- An echo without the projectiles would sit just above 1.0: the cone is a small part of the damage.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar | `capture.ps1`, 20 fps | `projects/burst-meter` |
| Shades present, and when each vanishes | screen recording, 20 fps | frames saved and read by Claude |
| Gem levels, helmet | Ctrl+C at the start | `testlab.py item` |

## Fixed conditions

Fidelio, a quarterstaff, Resonance allocated. Falling Thunder with no supports.
Sniper's Mark with no supports. No Grim Bargain (Darkness adds damage to
Ambushing attacks), no Shade passives, no aftershocks, no damage over time.
One unique boss that loses under 10% of its life to a slam.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0045-C` | after the mark activates, wait until the Shade is gone, break Stealth with one plain strike, then slam | 8 |
| Variable | `T0045-V` | after the mark activates, slam at once | 8 |
| Shade life | `T0045-L` | after the mark activates, stand still beside the boss and press nothing for 8 s | 5 |

## Steps (owner)

`app/pool/T0045.txt`, about 15 minutes. In short:

1. Control C over Falling Thunder, Sniper's Mark, Fidelio and the quarterstaff. F9 on the passive tree.
2. With a Shade, 8 times: 3 metres from the boss, no charges, cast Sniper's Mark, strike until smoke appears, press Falling Thunder at once.
3. Without a Shade, 8 times: the same, but wait until the Shade is gone and strike once to leave Stealth before Falling Thunder.
4. Shade life, 5 times: beside the boss, cast the mark, strike until smoke appears, then move away and don't attack.

A Shade lasts 6 s, so the slams without one wait at least that long. A late strike that crits again gives a new Shade: that round is dropped.

## Analysis (Claude)

1. Read each step down in the life bar. Drop slams with other than 3 charges on the buff bar.
2. Keep critical slams only: the life lost falls into two groups about the critical bonus apart.
3. Ratio = median variable / median control. Report the control's spread.
4. For each Shade, time from smoke to vanishing, and whether a boss hit landed on it.

## Pass/fail

- H1 if the ratio is 1.35 to 1.65. H0 if it is under 1.1.
- Shades live long enough for five at once only if at least 4 of 5 last 6 s.
- Inconclusive if the control's critical slams differ by more than 20%, or fewer than 4 of either remain: repeat.

## Result

Not run.
