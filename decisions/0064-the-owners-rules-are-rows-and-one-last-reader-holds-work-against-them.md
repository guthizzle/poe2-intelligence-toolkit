---
id: "0064"
title: The owner's rules are rows, and one last reader holds work against them
summary: The rules of the owner are rows with their words and scope; one fresh reader holds finished work against them.
status: working
date: 2026-12-30
---

## Context

The owner kept naming faults they had named before. Their rules stood in notes and long pages, so a maker had to have read the right one, and a reviewer judged by our checks and heard our reasons.
They asked for two things (chat, 2026-12-30): somebody who looks at the finished work the way they will, and rules that tools enforce.

## Decision

- **One place for rules.** Each is a row of `owner_rule` in the private folder: the rule, their own words, the date, the jobs, and the one build it is for if it was said about one.
  `tools/owner_rules.py` lists and changes them. A minimum with a number stays in `owner_bar`, which may now be for one build too. Of two that clash the newest counts.
- **A check before a line to read.** A rule says which tool checks it. `task.py start` prints only those none does.
- **One last reader.** `tools/last_read.py` packs what the owner would see, their request and their rules. No reasons of ours are in it. The reader goes through every part first and reads the rules second:
  readers who had the rules from the start looked at nothing else.
- **On the receipt.** `finish` of a build or craft wants a pass on that very file, or on that job for a craft. An objection may be kept with a reason, and the line then says so. So does a skipped reading,
  and every minimum the build is under, whatever reason was given.

## Consequences

- Every build and craft costs one more agent, and another after each fix.
- A reader can miss a fault. Tried on an old build and craft list with known complaints, the first two wordings missed one of them; the fourth had both. It was reworded knowing them, so it is no proof for new ones.
- A complaint that comes up after a pass becomes a rule, and a check where one is possible.
