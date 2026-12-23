---
id: T-0049
title: How long does one use of Fangs of Agnar take, in normal sword attacks?
summary: Time between Fangs of Agnar slams on a boss's life bar, against the time between Sword Slash hits with the same sword.
game_version: 1.0.0c
status: parked
known_by: unverified
answers: G-fangs-of-agnar-use-time; Fangs of Agnar bleed Titan at 20 to 21M averaged (2.8 attacks or less) or under 20M (more)
best_answer: About 2.5 normal attacks (a guess from similar multi-hit skills, which attack 45 to 60% slower). The real figure isn't published.
---

> Parked: run it only if the owner picks the build it decides.

## Question and best answer now

Fangs of Agnar swings twice and then slams [gem/fangs-of-agnar]. Its data gives a plain "attack time 1" and no speed penalty, and
four sites publish nothing [G-fangs-of-agnar-use-time]. Two similar skills in the game's data attack 45% (Shadow Extraction) and 60%
(Rapid Assault) slower, so 1.8 to 2.5 normal attacks. The build uses 2.5 (1.38 s). Not tested, low confidence.

## Hypotheses

Q is the time of one Fangs use divided by the time of one Sword Slash with the same sword. It cancels the character's attack speed.

- **H1** Q is about 2.5 (60% less attack speed), and at most 2.8: the build averages 20M or more.
- **H0** Q is 3.3 or more (70% less attack speed): it averages 18.8M or less.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Boss life bar | screen recording at 30 fps, `boss` region | `testlab.py track --mode fill`, then `steps` |
| The sword with its granted skill | Ctrl+C at the start | `testlab.py item` |
| Attacks per second of both skills on the sheet | app screenshot | `testlab.py ocr` |

## Fixed conditions

- The same Agnar, passives and gear for every take. No supports in either skill, and nothing that changes attack speed during a take
  (no Rage, Berserk, Frenzy Charges, Onslaught or flasks).
- One boss that stands still and lives through at least 20 Fangs uses. Same boss for every take.
- Fangs from 3 to 4 metres: inside the slam (5 metres) and outside the two swings (2.5 metres), so each use drops the bar once.
- Sword Slash from beside the boss.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `T0049-C` | hold Sword Slash for 8 seconds | 3 |
| Variable | `T0049-V1` | hold Fangs of Agnar for 15 seconds | 3 |

## Steps (owner)

`app/pool/parked/T0049.txt`:

1. Copy Agnar's text with Control C, and open the skill panel for a picture of each skill.
2. Stand beside the boss and hold Sword Slash for 8 seconds, three times.
3. Stand about two steps back and hold Fangs of Agnar for 15 seconds without moving, three times.
4. If the boss dies or walks off, repeat that take.

## Analysis (Claude)

1. Track the bar and list the sudden drops of each take. Bleeding shows as a slow slope, not as a drop.
2. The time of one use is the median gap between drops. Merge drops less than 0.3 s apart in the Fangs takes: that is the slam and
   its Ice Crystals.
3. Save the frames of one whole Fangs use, and check that each merged drop is a slam and not a swing.
4. Q = median Fangs gap / median Sword Slash gap.
5. Compare the Sword Slash gap with its sheet figure: more than 5% apart means the drops were misread.

## Pass/fail

- **H1** if Q is 2.8 or less in all three takes. Put the measured penalty into the build and average it again.
- **H0** if Q is 3.3 or more in all three takes.
- From 2.8 to 3.3 the build lands between 18.8M and 20M: just under the bar.
- Inconclusive if the three Fangs takes differ by more than 10%: 6 takes, on a boss that moves less.

## Result

Not run.
