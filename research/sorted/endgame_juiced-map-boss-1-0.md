---
id: S-0239
title: How waystone mods, tablets, atlas, cities and Delirium scale a 1.0 map boss
summary: Boss life = level x29 x2.5 x mods; Effectiveness, Delirium add Toughness; city 4th tablet; Delirium server side.
domain: endgame
from: [R-0038, R-0062, R-0090, R-0271, R-0286, R-0287, R-0288, R-0289, R-0290, R-0301, R-0594]
game_version: 1.0.0
status: curated
---

## Claims

### Life, damage, resistances (client data)
- Map bosses are Unique monsters: +2800% final life (x29) and -35% final damage from rarity; +85% life per extra player (1.0.0) [R-0286].
- A regular atlas map boss has LifeMultiplier 250% and DamageMultiplier 250% (median of 125; life range 100-350%) (1.0.0) [R-0286].
- Base monster life at level 80 is 31,065, at 81 31,997 (level 80 jumps 25% over 79) (1.0.0) [R-0286]. So an unjuiced T16 map boss has about 31,065 x 29 x 2.5 = 2.25M life.
- The client's per-map-level boss life/damage tables are all 0: no hidden tier scaling beyond the level table (1.0.0) [R-0286].
- Monster max resistance is 75% unless the monster's own resistance is higher (PoB constant and boss resist rows up to 90) (1.0.0) [R-0286] [R-0290].
- 29 of 125 regular map bosses have no resistances; others have 45 or 90 to one element, or 15 to all (1.0.0) [R-0286].

### Toughness and Effectiveness
- Every 2% increased Effectiveness gives 2% more Toughness (so Effectiveness x1.5 means damage taken / 1.5); it adds no damage (client keyword) (1.0.0) [R-0286].
- Toughness T% increased: damage taken / (1 + T) (client keyword) (1.0.0) [R-0062] [R-0286].
- Waystone bonus lines give "more" Effectiveness (final): Infernal 16, Impacting 13, Puncturing 13, of Flames 15, of the Unwavering 13, of Enfeebling 16 (1.0.0) [R-0038] [R-0286].
- Increased Effectiveness: tablet Challenger's 10-15% each; atlas The Journey Ahead: Effectiveness 25%; Nemesis Rising 25% (rares only) (1.0.0) [R-0038] [R-0271].

### Tablets, atlas and cities
- Map device tablet slots open at 1, 3 and 6 waystone modifiers; a 4th slot exists for city maps (History of the Precursors: Cartography, which also gives -25% tablet effect in cities) (1.0.0) [R-0286] [R-0271].
- Matriarch's Power: +5% tablet effect per tablet; Patriarch's Power: +3% map modifier effect per tablet (1.0.0) [R-0271].
- Divine Power / Environment of the Exceptional: tablets can be rare with +1 modifier (1.0.0) [R-0271].
- of Undertaking (tablet suffix): map has 1 additional random modifier (1.0.0) [R-0038].
- Overseer Tablet "Empowers the Map Boss" = makes it a Powerful Map Boss; client data has no combat numbers for that (1.0.0) [R-0286].
- City biomes carry no numeric bonuses; ancient modifiers never appear in cities in 1.0, so Precursor Tower bonuses add nothing to a city map (1.0.0) [R-0286] [R-0090].
- A waystone holds at most 6 explicit mods (3 prefix, 3 suffix: Rarity table) (1.0.0) [R-0286].

### Delirium
- Map bosses in Delirium maps are always 100% delirious (0.4 notes, on poe2db 1.0 page; 1.0 guide agrees) [R-0288] [R-0289].
- Trial of Madness fog maps run 10% to 200% deliriousness (poe2db 1.0) [R-0288].
- Higher delirium gives monsters more damage and more Toughness (client keyword) [R-0288].
- Pre-0.5.0 player numbers: 50% delirious = x1.5 toughness, 100% = x2 (community) [R-0289]. The same player says 0.5 lowers the bonus, so x2 is older than both cuts below.
- 0.5.0 (R-0288 says 0.4; see S-0241) reduced the life/damage bonus by an unstated amount; 0.5.3 halved fog scaling, with 3 Delirium Tablets restoring the old scaling (official) [R-0287] [R-0288].
- PoB's option (100% = 80% less damage taken, 30% increased damage, cap 100%) predates both changes (pob-data) [R-0290].
- Juiced boss cross-check: a 0.3 player saw a 26M HP juiced map boss (community) [R-0289].

## Conflicts

- Boss deliriousness in a Trial of Madness fog map: "always 100%" [R-0288] [R-0289] vs the map being up to 200% [R-0288]. Resolved for the model: default 200% (the owner's full-juice spec, the harsher case), 100% as a switch; in-game test T-0032.
- Delirium toughness per 100%: PoB x5 (80% less) [R-0290] vs player x2 [R-0289] vs 0.4 and 0.5.3 reductions [R-0287] [R-0288]. Best evidence: +0.5 toughness per 100% deliriousness (player x2 at 100%, then fog scaling halved in 0.5.3), so x1.5 at 100% and x2 at 200%. Kept as a model input; test T-0032.
- Reviewed 2026-12-22: +1.0 Toughness per 100% with 3 Delirium tablets is an upper bound. "Its previous value" in 0.5.3 is the 0.5.0-0.5.2 value, already below the player's x2 [R-0287] [R-0289] [R-0301].
- How "more Effectiveness" lines combine: the model multiplies them. All six use one stat, `map_monster_potency_+%_final_from_map` [R-0286], and values of one stat normally add (inference). Adding gives Effectiveness x3.81 / x4.37 instead of x4.44 / x5.67 (expected / worst).
- ES from of Buffering: the model takes it from the boss's full life (922k). For players PoB takes it from base life before multipliers [R-0594]; with the Unique +400% ES [R-0286] that would be about 112k (inference).
- All three together, with the boss at 100% delirious: 26M / 30M effective HP, against 56M / 72M as modelled. Neither end is proven.

## Gaps

- Per-percent Delirium toughness and damage: server side. Best evidence used; settled by T-0032.
- Powerful Map Boss (Overseer) combat bonus: no number anywhere found. Settled by T-0032 part B.
- Map curse magnitudes (Elemental Weakness, Enfeeble, Temporal Chains): read from the debuff tooltip, T-0032 part C.
