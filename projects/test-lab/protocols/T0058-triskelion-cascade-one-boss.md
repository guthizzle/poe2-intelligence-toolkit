---
id: T-0058
title: How many Triskelion Cascade areas hit one boss?
summary: Boss life lost to one Comet empowered by Triskelion Cascade, divided by a plain Comet, beside the boss and 3 metres away.
game_version: 1.0.0c
status: parked
known_by: unverified
answers: Triskelion Cascade Comet, an idea that was not built. It gains nothing if one area hits, and at least 78% per empowered cast if two do
best_answer: Count one hit. More are possible on a large boss, but no source gives the distance of the six outer areas. About 60% sure of one.
---

> Parked: run it only if the owner picks the build it decides.

## Question and best answer now

Triskelion Cascade makes the next Cascadable spell "centred on your location", and it "Cascades to six areas around you in a Triskelion
pattern", with 11% less damage and 31% less area at gem level 20 [gem/triskelion-cascade]. Comet is Cascadable (PoB data). Nothing
published says how far out the six areas lie.

- **For one hit:** a player who tried it called it "just more aoe on skills that don't really need more aoe coverage" (official forum,
  thread 3884412, page 8, 3 June 2026, before 1.0). Seen by eye.
- **For more:** the side areas of Spell Cascade can hit the same large boss (C-0002, likely), so the game has no general rule against it.
  A Comet with 31% less area still reaches about 2.3 metres.

Best answer: count one, about 60% sure.

## Hypotheses

L is the boss life lost to one cast. N is the median L with Triskelion Cascade, divided by the median L of a plain Comet and by the
damage multiplier on the gem (0.89 at level 20 without quality).

- **H1** Outer areas reach the boss too: N is 2 or more.
- **H0** Only one area does: N is 1.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar | screen recording at 30 fps, `boss` region | `testlab.py track --mode fill`, then `steps` |
| Damage multiplier and gem level | Ctrl+C on Triskelion Cascade | the app's clipboard log |
| Where the areas land | the same takes, `screen` region | Claude looks at the frames and saves them |

## Fixed conditions

- Comet without quality, because its quality adds a chance to Echo. No Spell Echo, no Spell Cascade, no Infusion, no trigger, no minion.
- The same gear and the same spot for the plain and the empowered casts.
- One large boss without energy shield that stands still. One Comet takes 1% or more of its life.
- Casts are 10 seconds apart, longer than the cooldown (0.45 s cast, plus three times Comet's cast time at level 20).
- Runic Ward covers the cost, 155 at level 20.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control 1 | `T0058-C1` | plain Comet, standing against the boss | 10 |
| Variable 1 | `T0058-V1` | Triskelion Cascade first, same spot | 10 |
| Control 2 | `T0058-C2` | plain Comet, 3 metres from the boss's edge | 10 |
| Variable 2 | `T0058-V2` | Triskelion Cascade first, same spot | 10 |

## Steps (owner)

`app/pool/parked/T0058.txt`:

1. Stand against the boss. Start the recording, wait for the beep, cast Comet on the boss once, and do nothing until it ends (6 seconds).
2. Do 10 takes, then 10 with Triskelion Cascade used just before Comet. Wait 10 seconds between takes.
3. Step back about 3 metres and do both sets again.

## Analysis (Claude)

1. Track the bar. L is every drop from the cast to 2 seconds after the impact.
2. Throw out takes in which the boss moved or the cast was not empowered. Each run needs 8 good takes.
3. Compute N for each distance, with a 90% range by resampling the takes. The median keeps single critical hits from deciding it.
4. Second reading: the number of separate drops per cast, and the areas seen in the frames.

## Pass/fail

For each distance on its own:

- **H1** if N is 1.7 or more and its range stays above 1.4. N, rounded, is the number of areas that hit.
- **H0** if N is 1.3 or less and its range stays below 1.6.
- Inconclusive otherwise: 10 more takes.

H1 at either distance: the idea is worth building. H0 at both: drop it for bosses.

## Result

Not run.
