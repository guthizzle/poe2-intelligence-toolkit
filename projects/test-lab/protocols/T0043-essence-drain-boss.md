---
id: T-0043
title: Does Essence Drain take a boss's life as fast as Path of Building says?
summary: Life-bar loss a second from single Essence Drain casts on a campaign boss of known life, against PoB and the tooltip.
game_version: 1.0.0c
status: ready
known_by: unverified
answers: roadmap 4.7 (one real damage test); how far to trust PoB's damage over time, and the boss life table (R-0656)
best_answer: Yes, within 10% (inference; PoB reads the gem's own numbers and the boss's life comes from the client's tables, but no damage number of either was ever measured here)
---

## Question and best answer now

No damage number from PoB has been checked in the game: the four measured rows in the ledger are about Spirit, charges, flask
charges and Blink. Essence Drain is the cleanest skill to check: its damage over time has no critical hits, no damage range
and no armour in the way, and three campaign bosses have 0% chaos resistance, no Energy Shield and a known life [R-0656].
Best answer: PoB is right within 10%. That is inference from game data, not a measurement.

It is decided for the Toad Stormweaver campaign, which the owner is playing. In that file's "Acts 3-4 (lvl 45)" stage PoB gives
Essence Drain 19,313 damage a second with 3 Withered on the boss, for 4.06 s. The wand in use differs from the file, so the
prediction is worked out from the copied gear.

## Hypotheses

Measured: D = share of the bar lost a second x the boss's life. P = PoB's damage over time for the same gear, no Withered.

- **H1** D / P is 0.90 to 1.10: PoB's damage over time and the boss life table both hold.
- **H0** D / P is under 0.85 or over 1.15: one of them is wrong. The tooltip (T) says which: T far from P means PoB is wrong
  about the character, T near P means the boss has other life or takes less damage than its table says.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Share of the boss's life lost over time | the app's `boss` strip, 20 pictures a second | `testlab.py track` (fill), then a straight line through each cast |
| How long one cast lasts | the same series | first and last moment the bar falls |
| Damage a second the game shows (T) | `shot tooltip` | `ocr --numbers` |
| Gear, gem, level | Control C on each worn item and the gem; `client.txt` | `testlab.py item`; PoB |
| Passives | `shot tree` | compared with the stage's tree by eye of Claude, frames named in the result |

## Fixed conditions

One boss: The Blind Beast (Isle of Kin, area level 46, 171,129 life), or Krutog, Lord of Kin (Volcanic Warrens, 47, 213,252),
or Mektul, the Forgemaster (The Molten Vault, 41, 117,711). All have 0% chaos resistance and no Energy Shield [R-0656].
Solo. Withering Presence off, no Contagion, no Dark Effigy, no Soul Extraction, no curse, no weapon swap: Essence Drain is
the only thing that damages the boss. The area level is read from `client.txt`; the gem copy must match before and after.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Quiet boss | `quiet` | nothing hits it for 3 s: does it regain life by itself? | 1 a fight |
| One cast | `cast1`, `cast2` | one Essence Drain, then nothing for 6 s | 2 a fight, 2 fights: 4 |

One cast should take about a third of the bar, so a fight has room for two. The quiet run is the control: any slope there is
subtracted. The projectile's own hit is left out by fitting only the time after it.

## Steps (owner)

The file `app/pool/T0043.txt`. About 8 minutes: a dozen copies, two short fights.

## Analysis (Claude)

1. `python testlab.py session <run>`: complete, area level, same gem copy twice.
2. `python testlab.py track <run>/frames/boss --box <bar inside the strip> --mode fill --out boss.csv`; full and empty come from
   the first and last pictures of the fight.
3. For each cast: a straight line from 0.4 s after the drop starts to 0.4 s before it ends; D = slope x life, less the quiet slope.
4. Put the copied gear on the "Acts 3-4 (lvl 45)" stage in a scratch copy, set level and gem level, Withered 0, boss chaos
   resistance 0: P is PoB's damage over time and duration.
5. Save D beside P with `python tools/ledger.py add predictions` whichever way it goes, and land the run raw.

## Pass/fail

- H1 if the median of the four casts is within 10% of P. H0 if it is more than 15% away. Between: two more fights.
- Void if the casts differ by more than 8% from their median, the quiet boss loses life, or the gem copies differ.

## Result

Not run yet.
