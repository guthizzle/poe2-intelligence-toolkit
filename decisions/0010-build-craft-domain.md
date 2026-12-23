---
id: "0010"
title: A curated build-craft domain, and a build-review rule in the agent brief
summary: Curated build-craft domain (gem jobs, supports by job, suggestion format); brief point 10 makes build threads use it.
status: accepted
date: 2026-12-21
---

## Context

On 2026-12-21 a thread optimised the owner's mana-stacking Lich by PoB
single-target DPS and mana per second. It suggested removing Pierce III from
Spark, Spell Cascade from Comet and Khatal's Rejuvenation from Mana
Remnants, dropping Blink or Explosive Transmutation for Spirit, and a tree
swap by node name only; it also assumed a power-charge rate the tree
explains. The owner: agents must understand how a build is put together, and the owner
wants the knowledge base to teach it (R-0100). The library had mechanics
pages but nothing on how pieces of a build fit together or how to judge a
change.

## Decision

- Add curated domain `build-craft` (research/curated/build-craft/): reasoning
  pages (how builds work, judging supports, review checklist) plus worked
  examples from the owner's own builds. Claims go through the pipeline like any
  other (R-0100..R-0102, S-0100); player statements are labelled as such.
- Agent brief point 10: any agent that reviews, scores or changes a build
  runs build-craft/review-checklist and uses its suggestion formats.
- `tools/tree_path.py` gives node stats and point costs from the pinned PoB
  tree so tree suggestions can state them.

## Consequences

- `tools/check.py` DOMAINS gains `build-craft`.
- Each later build thread that gets corrected by the owner should add the lesson
  here (land their words raw, add to S-0100 or a new note, update a page or add
  a worked example).
- Pages are `likely`, not `confirmed`, until the in-game questions on them
  (Spark re-hits, Spell Cascade on one boss) are tested.

Confirmed by the owner on 2026-12-23 in chat, from the one-page list of working rules ("Confirm all but some"; the only change named was a section of its own for secrets, decision 0027).
