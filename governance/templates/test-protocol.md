---
id: T-0000
title: <question, as a yes/no or a number>
summary: <one line, under 120 characters>
game_version: <version the prediction is for, e.g. 1.0.0c>
status: ready | parked | run | answered | dropped
known_by: <theoretical | unverified | PoB result | in-game measurement [R-NNNN of the saved run]; see governance/testing.md>
answers: <status.md item, S-id or curated id this settles>
best_answer: <the answer the evidence supports now, labelled text / PoB / players / inference>
---

## Question and best answer now

<One paragraph. What is asked, what the evidence says today (cite R-/S-/curated
ids), and how sure. Never "unknown" alone: give the best-evidenced answer.>

## Hypotheses

- **H1** <prediction, with the number it implies>
- **H0** <the alternative, with its number>

Each must predict a different value of the measured quantity.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| <e.g. mana gained at pickup, net of regen> | <capture.ps1 region mana_text at 20 fps / F8 screenshot / Ctrl+C clipboard / Client.txt line> | <`testlab.py track` + `gain` / `ocr --numbers` / `item` / `log --grep`> |

Hard data only: Claude reads it with a tool. Nothing is judged by eye.

## Fixed conditions

<Everything held the same across runs: character, gear, gems, passives, area,
enemy type, map mods, buffs and flasks off, standing still, UI layout. Say how
each is checked (e.g. a Ctrl+C copy of the gem at the start of each run).>

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| Control | `<test>-C` | none | ≥ 3 |
| Variable | `<test>-V` | <the one thing changed> | ≥ 3 |

Change exactly one thing between control and variable.

## Steps (owner)

1. <numbered, explicit, one action each; include every F8 and every Ctrl+C>
2. ...

Keep them short: capture and analysis are Claude's job.

## Analysis (Claude)

1. <exact commands, e.g. `python testlab.py track ... --region mana_text --out C1.csv`>
2. ...

## Pass/fail

- H1 if <threshold, e.g. every variable run within 10% of 487 and none within 10% of 244>.
- H0 if <threshold>.
- Inconclusive if <e.g. control spread > 10%>: <what to change and rerun>.

## Result

<Filled after the run: run folders, numbers, verdict, R-id where it landed,
PoB's prediction for the same conditions and the PV- row in
ledgers/predictions.jsonl.>
