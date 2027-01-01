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
- **`fair_compare.py` refuses two classes** when one has an engine of its own with the skill and its build isn't made on it. `--engine "<why>"` says why it can't work.

## Consequences

- It reads words. It orders leads and proves nothing, and skills whose engine is a state or a detonation get "no stat stands out".
- Blind tests with fresh agents, pieces of the best known version found, old toolkit against new: the skill that started this 1 of 9 against 5 of 9, and the right class both times; a second skill 3 of 9 against 5 of 9, but the players'
  trigger engine was still measured and turned down; a third skill, never looked at while tuning, 5 of 9 against 3 of 9 with the same engine and class. One or two runs each, so small differences say nothing.
