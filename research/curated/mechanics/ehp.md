---
id: mechanics/ehp
title: eHP in PoB and poe.ninja (how it is computed and gamed)
summary: PoB Total EHP = hits to die x enemy hit; default lvl 82 pinnacle enemy; poe.ninja uses its own rules on that enemy.
domain: mechanics
game_version: 1.0.0
confidence: confirmed
status: current
sources: [S-0024, S-0023, S-0205]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

PoB's "Total EHP" is how much raw enemy damage you can take before dying: the
number of average enemy hits that empty your pools, times the size of one raw
hit. Evade divides the hit count; block, deflect and avoid shrink each hit; so
avoidance near its cap multiplies eHP many times. The default enemy is a level
82 (or higher) pinnacle boss [S-0024]. poe.ninja's eHP is PoB on that same
default enemy, with poe.ninja's own config rules, never the player's
[S-0205].

## How PoB computes it

1. Enemy hit: each of Physical, Fire, Cold, Lightning = monster damage table at
   the enemy level x 1.5 x a boss multiplier; Chaos = that / 2.5. Pinnacle
   multiplier 8/4.4, 3% elemental penetration, enemy crit 5% (+30% crit
   damage) [S-0024].
2. Mitigate it: damage taken as, armour, flat reduction, resistances
   (`mechanics/armour`, `mechanics/resistances`) [S-0023].
3. Scale each hit by block (`1 - block x block effect`), deflect
   (`1 - deflect x 40%`) and avoid chances [S-0024].
4. Count hits to empty pools in order (`mechanics/damage-taken-order`), with
   gain on block, recoup and life-loss prevention tracked per hit [S-0024].
5. Divide by the chance to be hit (evade, "avoid all damage from hits")
   [S-0024].
6. Total EHP = hits x raw hit size [S-0024].

## Numbers

Raw damage per hit for a level 82 enemy (computed from PoB) [S-0024]:

| Enemy preset | Each of phys/fire/cold/lightning | Chaos | Total |
|---|---|---|---|
| No boss | 121 | 48 | 532 |
| Standard Boss | 482 | 193 | 2,121 |
| Guardian/Pinnacle (default) | 965 | 386 | 4,246 |

## What inflates it (gaming levers)

These are PoB config and build levers that raise the number without making the
character safer in real play [S-0024]. On poe.ninja only the build levers
count; the config ones are fixed by its rules (next section) [S-0205]:

- Avoidance near cap: eHP ~ 1/(1 - chance), so 90% evade is 10x and 95% is
  20x, though a few unlucky hits still kill. The "EHP calc unlucky" setting
  undoes this; Average is the default.
- Enemy preset "No" boss or a low enemy level: smaller hits make armour far
  stronger and accuracy lower.
- Enemy damage type set to one type you resist or evade best, instead of
  Average.
- Conditions ticked as always on: full charges, flasks/charms active,
  Fortified, buffs with uptime, "on Full Life" bonuses.
- Gain on block counted every hit; recoup counted inside the hit loop.
- Ward, Guard and allies that take damage first add flat pool.

## poe.ninja's settings

poe.ninja makes each character's PoB from GGG's character data and sets the
config by its published rules (`poe.ninja/docs/pob-rules-poe2`); players
cannot give it their own config [S-0205].

- Enemy: PoB default, Guardian/Pinnacle boss, level 82 (965 per type, 386
  chaos). Its "Arbiter of Ash" rule changes nothing PoB can see: no export
  sets an enemy, and PoB has no such preset [S-0205].
- Always on: flasks (so Mageblood means all flasks up), charms, "Disable EHP
  gain on block", 1 nearby enemy and 1 nearby rare, enemy bleeding, chilled,
  ignited [S-0205].
- On when the build has the source: charges, rage, crit recently, Lifetap,
  Arcane Surge, warcry, exposure, wither 10, banner planted with max valour,
  moving, and "been hit recently" unless evade against the boss is 50%+, in
  which case Wind Dancer counts at max stages [S-0205].

Why #1 is about 1.1M: the #1 character (Master at Arms, 3.2k life + 0.7k
ES) has 75% evade, 95% deflect, 48% block, 89-90% damage reduction from
armour and capped resists. Deflect, block and evade together cut the damage
taken to 0.08x, so it takes about 228 pinnacle hits to empty 3.9k of pool: about 1.0M,
1.09M with leech. It is a real number under these rules. It is not a config
trick, but it says nothing about one-shots: that character's maximum physical
hit is only 9k [S-0205].

## Pitfalls

- eHP says nothing about one-shots: check PoB's maximum hit taken per type.
- Damage over time, degens and unblockable boss skills are outside the default
  calculation.
- Compare eHP only between builds with the same config.

## Open questions

None open.

- In-game check (optional): import a poe.ninja "Import Code for Path of
  Building" into PoB 0.27.0 and compare Total EHP with the site's value. They
  should match. A mismatch means poe.ninja runs another PoB version.
