---
id: S-0028
title: Enemy mitigation: resistances, penetration, exposure, armour, damage taken, hit vs DoT
summary: How resistances, penetration, exposure, armour and damage-taken debuffs apply to hits, skill DoT and ailments in 1.0.
domain: mechanics
from: [R-0060, R-0063, R-0051]
game_version: 1.0.0
status: curated
---

## Claims

- Resistances reduce damage of their type (Fire, Cold, Lightning, Chaos) up to a maximum; monsters' base maximum is 75%; PoB clamps enemy resist between -200% and 90% (1.0.0) [R-0063] [R-0060].
- Penetration treats the resistance as lower by the amount when calculating hit damage; down to 0% minimum by default; it only affects hits and does not affect ailments (1.0.0) [R-0063].
- PoB: penetrated resist = max(resist - pen, minPen) when resist > minPen, otherwise unchanged (so pen does nothing against negative resist); minPen 0 unless a mod lowers it (1.0.0) [R-0060].
- Ignoring resistances: damage is not modified by the target's resistance stats at all (1.0.0) [R-0063].
- Exposure is a debuff lowering total elemental resistances, by default -30% for 4 s, sources may override; can push resistance negative; 15%/30%/50% less effect on Magic/Rare/Unique (1.0.0) [R-0063].
- PoB applies the strongest exposure per element as a flat resist reduction on the enemy (so it also affects DoT and ailments), floor((value + extra) x (1 + effect)); its config default value is 20 (1.0.0) [R-0060].
- Debuffs of the same type do not stack: only the strongest copy applies, unless stated (1.0.0) [R-0063].
- Armour reduces hit damage, by default only Physical, more effective against small hits; PoB/monster formula DR% = armour / (armour + 10 x damage); enemy phys DR cap 75% (players 90%) (1.0.0) [R-0063] [R-0060].
- Armour Break lowers armour; at 0 the target is Fully Broken for 15 s (4 s on players) and non-players take 25% increased physical damage from hits; players break 3x armour vs Normal and 2x vs Magic monsters; armour broken below 0 gives more physical hit damage, capped by base armour (1.0.0) [R-0063].
- PoB hit multiplier = (1 + sum of increased damage taken) x more damage taken x (1 - effective resist) (1.0.0) [R-0060].
- Shock: 20% increased damage taken; Intimidate: 10% increased damage taken and 10% reduced damage dealt; Withered: 5% increased damage over time taken per stack, up to 10 (1.0.0) [R-0063].
- Hit damage is any damage that is not damage over time (1.0.0) [R-0063].
- PoB skill DoT: damage modifiers with the Dot flag (inc, more), resist and damage taken apply; no penetration; physical DoT is reduced only by flat physical damage reduction, not armour (1.0.0) [R-0060].
- Damaging ailments take target debuffs that change mitigation (Shock, exposure, resist curses) but not hit-only modifiers (Penetration, Armour Break) (1.0.0) [R-0063].
- Bleeding and Poison bypass energy shield; Chaos damage removes twice as much energy shield (1.0.0) [R-0063].

## Conflicts

- Exposure default: game text -30% [R-0063] vs PoB config value 20 [R-0060]. The official 1.0.0 notes (R-0051, sorted in S-0023) say exposure went from -20% to -30%, so PoB's config value is the stale pre-1.0 number.

## Gaps

- Whether exposure magnitude is per source (e.g. Fire Exposure support) or always 30 unless stated: support text in PoB only gives duration (8 s).
