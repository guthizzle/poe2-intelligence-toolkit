---
id: "0083"
title: An idea is ten answers, each sourced and scored
summary: A build idea answers ten questions while it is thought up, with a source for each claim; somebody else scores each answer 0 to 3, the weakest is named, and a build job makes no shopping list.
status: accepted
date: 2027-01-02
---
# 0083: An idea is ten answers, each sourced and scored

**Why.** The owner (project chat, 2 January 2027) cares more that an idea works when it is thought up than that it is caught later. Seven questions are theirs, three were added with
their yes: what makes it OP (asked first), what you press, what it needs and whether you can get it.

**What.**
- The idea part of `governance/how-to-build.md` is these ten questions. A claim about how something works names its source; a choice, such as the skill, needs none. "Unknown" is looked up
  then and there, or the idea changes. Path of Building supports a size, never that a thing works.
- `ledger.py pitch-check --file` and `last_read.py pack concept` refuse an idea with an answer missing, unknown or without a source that exists. They can't tell whether the source says so: a reader can.
- `idea_score.py` holds what 0, 1, 2 and 3 mean for each question. Whoever had the idea doesn't score it, an estimate stays under 3, and there is no average, which would hide a weak answer.
- The scores are kept beside what later reviews say (`idea_score.py learn`). Below ten reviewed builds they decide nothing.
- A build job makes no shopping list, and no check or reader asks for one. Whether the gear can exist and be had is still asked. This replaces the automatic part of decision 0016.

**Reverse it** when ideas made this way hold no better under review than the earlier ones.
