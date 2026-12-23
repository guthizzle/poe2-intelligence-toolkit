---
id: "0026"
title: Rules for a kind of work are printed when that work starts
summary: CLAUDE.md keeps what always holds; build, craft, price and research rules moved to governance/jobs, shown by start.
status: accepted
date: 2026-12-23
---

## Context

CLAUDE.md had grown to 16.8 KB and the agent brief to 9 KB, saying much the same twice. Both reach an agent once, when its
thread starts, so a follow-up job a day later ran without them (decision 0025). The owner approved the start command with a far smaller CLAUDE.md, and the roadmap asks for half the size with no rule lost.

## Decision

- CLAUDE.md holds what is true for every job. It may grow only by replacing something, and stays under 8 KB (a test checks).
- Each kind of job has one page in `governance/jobs/`: its tools, what each can't do, its rules, and what to save.
  `tools/task.py start` prints it.
- The agent brief is five points that lead to those two.

## Where every rule went

| Old CLAUDE.md section | Now |
|---|---|
| 0 Learn from the library, brief every agent | CLAUDE.md "Knowledge" and "Other agents"; brief points 1 and 5 |
| 1 Read as little as possible | CLAUDE.md "Knowledge"; filters for uniques and passives in jobs/build and jobs/research |
| 2 Pipeline, unreviewed pages | CLAUDE.md "Knowledge" and "Changing this repository"; `governance/pipeline.md`, `review.md` |
| 3 Game versions | CLAUDE.md "Knowledge" |
| 4 Indexes, check.py | CLAUDE.md "Changing this repository" |
| 5 Sub-projects | The same |
| 6 Decisions and honesty | CLAUDE.md "Honesty" and "Changing this repository"; jobs/research |
| 6b In-game tests | jobs/research; `governance/testing.md` had all of it |
| 7 status.md, templates, merging | CLAUDE.md "Changing this repository" |
| 8 PoB data, PoB is not proof | CLAUDE.md "Changing this repository"; jobs/build |
| 8b Build advice | jobs/build; `build-craft/review-checklist`. `finish` runs the checks |
| 8c Ledgers | jobs/build "Save what you learned"; `start` runs the verdict check |
| 8d Trade links, listings, trade searches | jobs/price; the ban on other routes also in CLAUDE.md "Honesty" |
| 8e Showing builds, workspace file | jobs/build |
| 8f Crafting | jobs/craft |
| 8g Prices | jobs/price |
| 9 Web lookups are gaps | CLAUDE.md "Knowledge"; jobs/research; `gaps/README.md` |

Agent brief points 1 to 9 are in CLAUDE.md, 10, 13, 15 and 16 in jobs/build, 11 and 12 in jobs/research, 14 in jobs/price.

## Limits

- An agent that never runs `start` sees only CLAUDE.md, which tells it to.
- Older pages and decisions name the old sections. The table above is the way from one to the other.
