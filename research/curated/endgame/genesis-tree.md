---
id: endgame/genesis-tree
title: Genesis Tree point plans
summary: Split Lavish points between extra items and duplicates; open low-level gifts, since Hiveblood is the limit.
domain: endgame
game_version: 1.0.1
confidence: likely
status: current
sources: [S-0597]
updated: 2026-12-27
reviewed: pending
---

## In short

For Lavish Wombgifts, take the six points to **Complete Refinement**, three duplicate nodes, five extra-item nodes and **Wild
Growth** (10% chance of 5 more). That gives 2.90 x 1.90 = 5.5 catalysts a gift; the usual guide tree (all duplicates) gives 3.7. Open level 65 to 70 gifts and sell
high-level Lavish ones: the catalysts are the same and the Hiveblood is 157 instead of 559 [S-0597].

## How it works

- Expected births = (1 + sum of extra-item chance) x (1 + sum of duplicate chance). Above 100% is a sure extra plus the rest as a
  chance. 1,152 logged gifts match the multiplying rule within 2%; the 5.5 tree itself has no log [S-0597].
- Plan: 21000, 8280, 49971, 64886, 22854, 22316, then 51219, 23188, 26189, then 61017, 34789, 42866, 16590, 2149, 8504 (node ids).
- What each tree is worth at today's prices: `python tools/wombgifts.py rank`. Trees for Ornate, Signet and Banded are in
  `projects/wombgift-planner/builds.json`; nodes and links: `python tools/ask.py get_wombgift_tree <gift>`, odds: endgame/wombgift-odds.
- A minimum level takes the weaker tiers of that modifier out of the pool. On a level 70 Signet, Minion Resistance Modifier Level (60)
  leaves one of five resistance tiers, so the two sure minion lines are attack speed and critical ones more often (calculated from the
  pools, not logged). That pays only for a ring with speed, critical chance and critical damage together; 10,000 rings with just two of them are listed.

## Numbers

- Hiveblood a gift: Lavish 157 (level 65 to 70), 559 (79+); Banded 108 (65); Signet 325 (70), 1167 (82); Ornate 894 (75),
  1270 (79); Revelatory 405 (65), 3411 (80) [S-0597].
- Splash belts ("of Ravaging", Shepherd's Touch): 5% a belt, so one in about 13 gifts with five extra-item nodes [S-0597].
- Refined Breach Ring: 10% x 5% x 1.5 rings = one in 133 gifts. Absent Amulet: one
  in 71 logged Ornate, too few for a rate [S-0597].
- Lowest gift level: Absent Amulet 50, Lament 42, +1 to all spell skills on rings 45, so level 65 gifts will do (162 Hiveblood
  an Ornate, not 1,270). +3 skill amulets need 75, Greater orbs 72, Perfect orbs 79 [S-0597].

## Pitfalls

- Blocking cheap catalysts costs two points a group (duplicate node, then the block) and loses to extra items at the odds measured.
- Make Revelatory gifts at a low level: the Breachstone is the same for 405 Hiveblood as for 3,411.

## Open questions

Test for the 5.5: open 100 level 65 Lavish gifts on the plan and count catalysts from stash screenshots before and after. About
550 confirms it; below 435 rejects the multiplying rule.
