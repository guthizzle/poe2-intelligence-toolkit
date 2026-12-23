---
id: T-0056
title: How fast does burning ground set off new Gas Arrow clouds?
summary: Explosions a second when Gas Arrow is fired nonstop onto the burning footprints of Birth of Fury.
game_version: 1.0.0c
status: parked
known_by: theoretical
answers: Gas Arrow Gemling, about 25.6M averaged if every cloud explodes; 20M needs about 1.7 explosions a second while shooting
best_answer: Likely every shot. Players report clouds going off on burning ground, and most ladder Gas Arrow builds carry a source of it, but nobody gives a rate.
---

> Parked: run it only if the owner picks a build it decides.

## Question and best answer now

"The cloud will detonate if hit by a Detonator Skill" [gem/gas-arrow]. Players' guides say the Ignited Ground of Flamewalker (Birth of
Fury) sets clouds off too. Ground could do that the moment a cloud touches it, or only on a tick. Clouds that explode at the same moment
hit a target once [skills/gas-arrow], so a slow tick would waste shots.

## Hypotheses

N is explosions a second; A is arrows landing a second, both from the same recording.

- **H1** Every cloud explodes as it lands: N / A is 0.9 or more at both attack speeds.
- **H0a** The ground works on a tick: N stays the same at both speeds, below A.
- **H0b** The ground doesn't set clouds off: N is 0.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Explosions and arrow impacts | screen recording at 60 fps, `screen` | Claude, from saved frames |
| Gem, bow and boots | Ctrl+C at the start | `testlab.py item` |

## Fixed conditions

- No Detonator skill, no Leave No Trace and no other source of fire. No monsters near.
- Shots land on the spot just walked over, less than 4 seconds after walking.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0056-C` | Birth of Fury off | 2 |
| Variable 1 | `T0056-V1` | Birth of Fury on, normal attack speed | 3 |
| Variable 2 | `T0056-V2` | Birth of Fury on, a bow or gear with at least 25% higher attack speed | 3 |

## Steps (owner)

`app/pool/parked/T0056.txt`:

1. Copy the text of the gem, the bow and the boots with Control C.
2. Boots off: start the recording and hold Gas Arrow on one spot for 4 seconds. Twice.
3. Boots on: walk back and forth over one spot, then the same. Three times.
4. Raise attack speed by at least 25% and repeat step 3.

## Analysis (Claude)

1. Count arrow impacts and explosions frame by frame over 3 seconds of steady shooting.
2. Take the median N and A of each run type.

3. Throw out takes where a shot lands off the burning ground.

## Pass/fail

- The control is valid if no cloud explodes without the boots. Otherwise something else sets them off and nothing is concluded.
- **Pass:** median N of 1.7 or more while A is about 2.3. **Fail:** N below 1.7.
- **H1** if N / A is 0.9 or more in both run types. **H0a** if N is below 0.9 A and differs by under 10% between them. **H0b** if N is 0.

## Result

Not run.
