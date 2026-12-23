---
id: S-0100
title: Build craft: gem roles, what PoB misses, socket rules, suggestion format
summary: Claims behind the build-craft pages: rules for build advice and the game text that backs or bounds each.
domain: build-craft
from: [R-0100, R-0101, R-0102, R-0062, R-0324, R-0325, R-0357]
game_version: 1.0.0c
status: curated
---

## Claims

### Rules for advice (player knowledge)

- Every skill in a build has a job; Blink is the Lich's mobility and
  Explosive Transmutation its clear. Dropping a skill is only a suggestion if
  the gap it leaves is filled. (1.0.0c) [R-0100]
- Look for open support slots, or another persistent buff with empty slots,
  before swapping a support out. (1.0.0c) [R-0100]
- A tree suggestion names the node, its stats, what it replaces, and the
  points it costs. (1.0.0c) [R-0100]
- Read the build for its existing mechanics before suggesting (power charges
  come from consuming Infusions, visible on the tree). (1.0.0c) [R-0100]
- Pierce III is "basically essential" on Spark: one projectile can hit the
  target several times. (1.0.0c) [R-0100]
- Spell Cascade adds clear and damage to Comet. (1.0.0c) [R-0100]
- Khatal's Rejuvenation on Mana Remnants is "basically essential for Blink to
  function for mapping". (1.0.0c) [R-0100]
- Builds use PoB's Full DPS so the total DPS of the build shows: every damage
  source the build uses is ticked "Include in Full DPS". (1.0.0c) [R-0324]
- Levelling stages must not take passives and refund them in later acts:
  refunds cost gold. One full respec in a campaign run is fine when the build
  plays a different setup until some level; otherwise each stage adds the most
  important parts first, and nodes the build can't use yet (Frenzy Charge
  nodes before it makes charges) wait until it can. (1.0.0c) [R-0325]

### Game text

- Spark projectiles travel erratically until they hit or expire (2 s);
  projectiles fired at the same time can hit the same target no more than
  once per second. (1.0.0) [R-0101]
- Pierce III: projectiles pierce all targets, 20% less damage per enemy
  pierced. Pierce = pass through a target while still damaging it. (1.0.0)
  [R-0101, R-0062]
- Spell Cascade: the spell also lands on either side of the target area on a
  random axis; 20% less area (main and cascades), 30% less damage. (1.0.0)
  [R-0101]
- Cascadable = warcries and non-channelling spells that affect an area around
  you or a targeted location; a repeating cascadable spell doesn't cascade
  while repeating. (1.0.0) [R-0062]
- Khatal's Rejuvenation: collecting a supported skill's Remnant grants a stack;
  up to 8 stacks, 5% increased cooldown recovery rate each, 10 s per stack.
  (1.0.0) [R-0101, R-0102]
- Blink: 60 Spirit, replaces the dodge roll, cooldown 4.5 s (level 1) to
  3.5 s (level 20), 1 use. Travel skills with cooldowns share their
  cooldown. (1.0.0) [R-0101, R-0062]
- Infusion of Power: gain a Power Charge when you consume an Elemental
  Infusion. Well of Power: recover 3% of max Mana per Power Charge consumed.
  Price of Power (Lich): spells that don't already consume Power Charges
  consume one for 40% more damage. Elemental Equilibrium swaps the element of
  Infusion Remnants you create (Fire->Lightning, Lightning->Cold,
  Cold->Fire). (1.0.0) [R-0101]
- Support rules: a support applies only to the skill it is socketed in; no two
  supports of the same category in one skill (allowed across skills); one copy
  of a Lineage support across all skills; no duplicate supports that grant
  global benefits to persistent reservation skills; each socketed support adds
  about 5 of its attribute to a cumulative requirement; a support in a meta
  gem is connected to every skill in that meta gem; meta gems can't go in
  meta gems. Kalguuran support limit by level: 1 / 2 (17) / 3 (33) / 4 (45) /
  5 (65) / 6 (80). (1.0.0) [R-0062]
- Jeweller's Orbs set a skill gem's support sockets to 3 / 4 / 5
  (crafting/currency). (1.0.0) [R-0061 via S-0031]
- Five supports are possible from a gem's first level: the Perfect Jeweller's Orb
  text has no level condition and supports have no level requirement, only 5 of
  their colour's attribute each, added up over all skills [R-0357]. The owner: the game allows this at once for skill gems [R-0357].
- Considered Casting can't support triggered or persistent skills; Clarity II
  supports persistent buffs (50% increased mana regen while active, 20
  Spirit). (1.0.0) [R-0101]

### Inference (untested; labelled on the curated pages)

- Pierce lets a Spark projectile survive its first hit and, travelling
  erratically for its 2 s, hit the same target again after the 1 s lockout,
  so one cast can hit one target up to twice; without Pierce the projectile
  ends on its first hit. PoB's single-target number does not show this.
  [R-0101, R-0100]
- Khatal's at 8 stacks gives 40% increased cooldown recovery; with
  Cooldown Recovery II (40%) and Blink 20 (3.5 s) that is about 3.5 / 1.8 =
  1.9 s per Blink while stacks are up (increased modifiers add). Stacks need
  a steady supply of Mana Remnants, which mapping kills give and a single
  boss gives less often (crit spawn once per 2 s). [R-0101, R-0102]
- Spell Cascade on Comet: three impact areas instead of one cover more of a
  pack (clear); on a boss large enough to sit in more than one impact, more
  than one area hits. PoB scores one target in one area. [R-0101, R-0100]

## Conflicts

- None between sources. The earlier thread's claim "Pierce III adds nothing
  single target" is PoB output, not game text, and contradicts R-0100's
  player report; the inference above explains the gap.

## Gaps

- How many times a Spark projectile actually re-hits one boss in practice
  (in-game test).
- Whether Spell Cascade's impacts can hit one large boss more than once.
- How many support sockets each gem in a build has (PoB XML doesn't
  record it).
