---
id: T-0055
title: Does Malady turn a bow's "Always Poison" craft into Bleeding?
summary: Seconds a boss keeps losing life after one bow shot with the "Always Poison on Hit with Attacks" craft, with and without Malady.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: Bleeding Snipe Gemling, at 29.9M Full DPS (the shot bleeds) or about 3M (it doesn't)
best_answer: Yes, likely. Malady swaps the base chance to Poison, and the craft is a plain 100% chance with no other condition than an attack.
---

> Parked: run it only if the owner picks a build it decides.

## Question and best answer now

"Chance to inflict Bleeding with Supported Skills is calculated from their base chance to Poison instead" [gem/malady]. The craft's stat is
`chance_to_poison_on_hit_with_attacks_%` at 100 (`data/item-mods/mods.jsonl`, ConquerorsBowPoisonOnHit1). No text found says whether a
chance from an item counts as the skill's base chance. Path of Building doesn't read Malady.

## Hypotheses

L is how long the boss's life keeps falling after the shot's own drop. Bleeding lasts 8 seconds on monsters [keyword/bleeding], Poison 4
[keyword/poison].

- **H1** The craft is swapped: with Malady, L is about 8 s; without it, about 4 s.
- **H0a** The craft is ignored: with Malady, L is 0.
- **H0b** The craft isn't swapped: with Malady, L is about 4 s, as without it.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar | screen recording at 30 fps, `boss` region | `testlab.py track --mode fill` |
| Bleeding or Poison icon under the bar | the same recording | Claude, from saved frames |
| Gem and bow | Ctrl+C at the start | `testlab.py item` |

## Fixed conditions

- Snipe with no other support. Nothing that changes how long ailments last, makes them deal damage faster or aggravates them, and no other
  source of Bleeding, Poison or Ignite.
- One boss that stands still and dies in 10 to 40 shots.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0055-C` | no Malady | 3 |
| Variable | `T0055-V1` | Malady in the skill | 4 |

## Steps (owner)

`app/pool/parked/T0055.txt`:

1. Copy the text of the gem and the bow with Control C.
2. Without Malady: start the recording, fire one Snipe after the beep, then don't attack until it ends. Three times.
3. Put Malady in. The same, four times.

## Analysis (Claude)

1. Track the bar. The shot is one sudden drop; L is the time from it to the last loss of life.
2. Throw out takes with no drop, or with a second one.
3. Read the ailment's icon in a frame 1 second after the drop.

## Pass/fail

- The control is valid if L is 3 to 5 s in at least 2 of 3 takes. Otherwise the setup is wrong and nothing is concluded.
- **H1** if at least 3 of 4 variable takes have L of 7 s or more.
- **H0a** if every variable take has L under 0.5 s. **H0b** if every variable take has L of 3 to 5 s.

## Result

Not run.
