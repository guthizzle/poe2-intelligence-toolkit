---
id: T-0035
title: Does a sprint keep going while Ancestral Cry triggers Volcanic Steps?
summary: Does a sprint survive Ancestral Cry's triggered Volcanic Steps, from ground scroll speed in a recording.
game_version: 1.0.0c
status: dropped
known_by: theoretical
answers: S-0251
best_answer: Yes (inference). Sprint ends when you use a skill, and the steps are triggered, not used.
---

## Question and best answer now

Ancestral Cry triggers a slam every 1.2 m travelled (S-0251). Sprint ends on
skill use (mechanics/map-speed). A trigger is not a use, so the sprint should
continue. Likely, but no text says so directly.

## Hypotheses

- **H1** Sprint continues: speed with the cry active equals sprint speed without it (ratio 1.00).
- **H0** The first step ends the sprint: speed falls to run speed, ratio (1 + m) / (1.5 + m), which is 0.71 at 20% movement speed.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Ground scroll speed, pixels per second | the app, `T0035` (guided, spoken; half-size screen pictures at 15 per second) | `sprint_speed.py` (phase correlation between pictures) |
| Gem level | Ctrl+C on the gem at start and end | `gem.txt` |

## Fixed conditions

One character, same gear, one zone, no flasks or movement buffs. All stretches
go sideways across the screen, because the camera tilt squashes up and down.

Needs: a level 52 character with 92 Strength (PoB formula) and Ancestral Cry
made from a level 13 Uncut Skill Gem (Tier 13, S-0251; level needed from PoB
data). No gear: the gem works unarmed ("Any Melee Martial Weapon or Unarmed").
Any fire skill that ignites earns the 100 Glory: a normal monster gives 1,
magic 2, rare 5, unique 20. Glory starts to drain after 15 s without gain.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `sprint` | sprint, cry not active, 6 s | about 75 frames |
| Reference | `run` | run without sprinting, 7 s | about 90 frames |
| Variable | `cry` | sprint with the cry active, 8 s | about 100 frames, 1 cry (2 if easy) |

One cry is enough: the two answers differ by about 25 to 30% and each frame
pair is its own reading. It replaces the usual three repeats to keep the test
short. If the result is unclear, repeat it.

## Steps (owner)

1. Stand on open ground with no monsters near and start T-0035 in the test pool app.
2. In game, press Ctrl+C on Ancestral Cry. The voice then tells you when to sprint and when to run; go sideways across the screen.
3. When told, ignite monsters until Ancestral Cry is ready, use it, and sprint sideways until it runs out. If the sprint stops by itself, just keep running.
4. Press Ctrl+C on Ancestral Cry again.

## Analysis (Claude)

1. Find when the cry was active from the pictures (slams erupt under the character).
2. `python projects/test-lab/sprint_speed.py <folder>/frames/screen --cry <from> <to>`

## Pass/fail

- Invalid if run / sprint is 0.85 or more, or under 30 usable cry frames.
- H1 if cry / sprint is within 7% of 1.00.
- H0 if cry speed is within 7% of the run speed.
- Anything else: unclear, repeat.

## Result

Dropped 2026-12-22, not run: the Sprinting Volcano Titan was not picked (V-0043), so no
build depends on it. The best answer stands.
