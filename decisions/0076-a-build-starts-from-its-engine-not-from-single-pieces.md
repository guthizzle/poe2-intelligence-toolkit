---
id: "0076"
title: A build starts from its engine, worked out per class, not from pieces tried one at a time
summary: Before a search, engine.py names the stat or event to push per class; a class without its own engine isn't compared.
status: working
date: 2027-01-01
---

## Context

A skill's best known concept was missed though nearly all its pieces had been found. Each was measured alone on a draft where the stat they share was small, lost, and was written off; its income was
counted about nine times too low; and the class comparison then tuned a tree that left that class's own mechanic out. The prompt asked the right question, and no function answered it.

## Decision

- **`tools/engine.py`** reads every line of the game's text and prints, for a skill: how many hits, explosions and so on one use makes, what triggers on them, and for each class the stat that feeds itself, with what raises it, gives
  it back, turns it into damage and into defence. `task.py start build` and a draft print its short form.
- **Two or three concepts, each put on a draft whole**, are compared before any search (`governance/how-to-build.md`).
- **`engine_pieces.py` measures every listed piece** on a build that already has the heart of the engine, with the stat as high as gear would bring it. Agents given only the list still passed good pieces by. What Path of
  Building can't count is listed as not measured, each to be decided by hand, and engines within a few times of each other on a draft are called undecided.
- **A search waits until every listed piece of the chosen engine is in or out, with a reason** (`engine_pieces.py decide`), since agents told to look at the list still left lines of it unmentioned. An engine the agent found itself goes in with `--with`.
- **Unique jewels are pieces too** (added 2027-01-01). Two that fitted a build were never weighed: the lists of pieces held no jewels, the gear search named them in a line nobody had to answer, and one of them counted for a quarter
  of its worth on gear without modifier tags. `unique_jewels.py` finds the lines that do most, in a jewel's place and in a new socket, for damage, life and mana. `engine_pieces.py -o` saves each to be decided, and
  `build_check.py` runs it on the last stage, where each that pays needs an answer before the first read (decision 0077). On the build that started this it names both by itself.
- **`fair_compare.py` refuses two classes** when one has an engine of its own with the skill and its build isn't made on it. `--engine "<why>"` says why it can't work.

## Consequences

- It reads words. It orders leads and proves nothing, and skills whose engine is a state or a detonation get "no stat stands out".
- Blind tests with fresh agents, idea stage only, pieces of the best known version found out of nine, one number a run:

  | Skill | Before both tools | With `engine.py` | While `engine_pieces.py` was being made | As decided here |
  |---|---|---|---|---|
  | the one that started this | 1 | 4.5, 5 | 3, 8, 5 | 7 |
  | a second, with a trigger engine | 3 | 3, 5, 8 | 8, 3 (it never ran the tool) | 8 |
  | a third, never tuned on (list remade from the ladder) | not comparable | 6 | 9 | 6 |

  Runs on one version differ by up to five pieces, so the counts alone don't prove a gain. What did change: on the last version all three runs gave a verdict with a reason on every listed piece (147 pieces), where earlier ones left
  lines unmentioned. Some of those verdicts still turn down what the best known version wears, each with a reason a reader can check.
