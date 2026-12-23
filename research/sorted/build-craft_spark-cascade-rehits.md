---
id: S-0223
title: Spark re-hits on one boss (with and without Pierce) and Spell Cascade impacts on one large boss
summary: Spark: one cast hits a target once per 1 s over 2 s (2 hits); Pierce helps odds, not cap. Cascade impacts each hit.
domain: build-craft
from: [R-0243, R-0240, R-0247, R-0090, R-0387]
game_version: 1.0.0
status: curated
---

## Claims

- Spark projectiles last 2 s; projectiles fired at the same time can hit the same target no more than once per second (1.0.0) [R-0243] [R-0090]; client stat `spark_min_time_between_target_clearing_ms` 1000 [R-0243].
- So one Spark cast can hit one boss at most twice at base duration (first hit after some travel time, then once more 1 s later while any projectile of that cast is alive); more duration raises the cap by one per extra second (arithmetic on 1.0 text) [R-0243].
- The cap is per cast and shared by all its projectiles; Pierce does not raise it (1.0.0) [R-0243] [R-0240].
- Without Pierce the projectile that hits is spent; a later hit must come from another projectile of the same cast that is still alive and reaches the boss after the 1 s (projectile rule: only one projectile of a group can hit each target) (1.0.0) [R-0240].
- With Pierce III the projectile passes through and keeps wandering ("Pierce all Targets"), so the second hit is more likely, but Pierce III deals 20% less damage per enemy pierced (`support_pierce_damage_+%_final_per_pierced_target` -20), which plausibly applies to its own re-hit (1.0.0) [R-0243].
- PoB models neither the 1 s rule nor re-hits (counts one hit per cast) [R-0243].
- Spell Cascade 1.0: 1 cascade each side along a random axis (2 extra impacts), all impacts 20% less area, cascades a further 20% less, 30% less damage (1.0.0) [R-0243]. Comet base radius 2.8 m [R-0243].
- Separate cascade impacts can each hit the same large monster: a 0.1 report saw Comet + Cascade + Echo hit one large monster up to 4 times (0.1) [R-0247].
- All three Spell Cascade Comets can hit one boss (player knowledge; how often is not measured) (1.0.0c) [R-0387].
- PoB counts one Comet impact per cast for damage (cascades only counted for triggers) [R-0243].

## Conflicts

- None.

## Gaps

- Real hit rate per cast on a boss (depends on wander paths) and the cascade spacing vs boss hitbox: in-game tests on build-craft/judging-supports.
