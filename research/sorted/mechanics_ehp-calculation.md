---
id: S-0024
title: How PoB computes eHP (and what moves it)
summary: PoB 0.27.0 Total EHP = hits to die x enemy hit; default enemy is a level 82 pinnacle boss; avoidance multiplies it.
domain: mechanics
from: [R-0046, R-0054]
game_version: 1.0.0
status: curated
---

Labels: [P] PoB 0.27.0 code, [C] computed from it, [D] poe.ninja capture, [I] inference.

## Claims

- PoB "Total EHP" = TotalNumberOfHits x totalEnemyDamageIn (the raw enemy hit summed over damage types). (1.0.0) [R-0054] [P]
- TotalNumberOfHits = hits needed to empty the pools with block, deflect and avoid applied per hit, divided by (1 - not-hit chance) for evade and "avoid all damage from hits". (1.0.0) [R-0054] [P]
- Block, deflect and avoid scale each hit's damage by their average; evade divides the hit count. So eHP grows as 1/(1 - chance) and is unbounded as chance nears its cap. (1.0.0) [R-0054] [P][I]
- Pools are unreserved Life (35% of max if the Low Life config is on), ES recovery cap, unreserved mana for MoM, Ward, Guard, allies that take damage first. (1.0.0) [R-0054] [P]
- Default enemy: "Guardian/Pinnacle Boss" (config default index 3), level max(config, 82). Each of Physical/Fire/Cold/Lightning = round(monster damage table x 1.5 x 8/4.4), chaos = that / 2.5; 3% elemental penetration placeholder; enemy crit 5%, +30% crit damage. (1.0.0) [R-0054] [P]
- [C] Level 82 pinnacle default: 965 per type and 386 chaos, 4,246 total raw damage per hit. Standard Boss: 482/193 (2,121). "No" boss: 121/48 (532).
- Enemy damage type default "Average" averages melee, projectile, spell and spell-projectile not-hit chances; choosing one type uses only that. (1.0.0) [R-0054] [P]
- Gain on block (life/mana/ES/ward on block) is added per hit in the EHP loop unless "Disable EHP gain on block" is ticked. (1.0.0) [R-0054] [P]
- "EHP calc unlucky" config (Average/Unlucky/Very Unlucky) squares avoidance chances once or twice. (1.0.0) [R-0054] [P]
- Recoup and life-loss prevention are tracked inside the hit loop (LimitEHPSpeedup), so they raise eHP. (1.0.0) [R-0054] [P]
- Maximum hit taken per type is computed separately from eHP. (1.0.0) [R-0054] [P]
- poe.ninja shows its own DPS and eHP per character; the owner noted some players game them with configurations that make no sense as a build. (1.0.0) [R-0046] [D]

## Conflicts

- None.

## Gaps

- What config poe.ninja runs PoB with (enemy preset, conditions, flasks,
  charges), and whether it uses the player's exported config. Not captured;
  poe.ninja is not reachable from this container.
