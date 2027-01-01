---
id: "0077"
title: A build meets the standing rules before anyone reads it
summary: A build meets the rules that hold for every build, at every stage, before a reader sees it; one rebuild per read.
status: working
date: 2027-01-01
---

## Context

One build of ten stages needed seven readers. Each found something real, and most of it no longer needed a reader: two kinds were already printed by `build_check.py`, as two of about eighty warnings, and were passed over. Each
find was mended where it was named, with a rebuild for each, and the next reader met the same kind one stage further.

## Decision

- **A gate before the reader.** `last_read.py pack build` refuses while the check of the file has an open fault, or an open warning of a standing rule (`review_checks.STANDING`: points, supports, slots, Spirit, rewards, rings,
  anointment, stages and so on). It names each kind once, with every stage it is in. A reason in the reasons file settles a kind for all stages. An answer on the way (`pack interim`) isn't held up.
- **What the seven found is checked now:** supports, Spirit and Mind Over Matter also in the campaign, from level 20; levels that no stage is made for (`stage-gap`); points that a later stage spends much better (`late-payoff`);
  pieces bought for one map stage and replaced at the next (`bought-twice`); things the request names and no answer mentions (`message_check.py --asked`); an in-game file that the reader wasn't shown.
- **One rebuild a read.** After a fail, `pack` wants `--cause` for every topic the reader named: what was changed for the whole kind, and where else it was.

Tried on two of the seven versions, at today's rules: the first, which its reader failed, has 30 open things of 10 kinds; the one that passed has 26 of 6 kinds, and each of those needs one reason or a mend.

## Consequences

- A build that keeps something on purpose needs a written reason for it before the first read, not after.
- The check of ten stages takes about a minute. `pack` uses the last result while neither the file, its reasons nor the tools changed (`local/checks/`, safe to delete).
- Left to the reader, as no function can judge it: whether the headline number says what it seems to, whether what was left out comes with its trade, and whether the list of purchases reads as one plan.
- 15% for a better use of points, and mana under half of life as too thin a shield, are our choices.
