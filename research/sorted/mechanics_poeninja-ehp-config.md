---
id: S-0205
title: poe.ninja's PoB configuration for eHP and DPS, and why #1 eHP is ~1.1M
summary: poe.ninja runs PoB with its own rules on PoB's default lvl 82 pinnacle enemy; capped avoidance gives ~1.1M eHP.
domain: mechanics
from: [R-0210, R-0211, R-0046, R-0054]
game_version: 1.0.0
status: curated
---

Labels: [D] poe.ninja page/data, [P] PoB code, [C] computed here.

## Claims

- poe.ninja builds each character's PoB from GGG's character data and sets
  config by its own published rules; the player's own PoB config is never
  used (there is no way to give it one). (1.0.0) [R-0210] [D]
- Global rules on every character: "Arbiter of Ash", flasks enabled, charms
  enabled, "Disable EHP gain on block / suppress", nearby enemies = 1, nearby
  rare/unique = 1, enemy bleeding, chilled and ignited. (1.0.0) [R-0210] [D]
- Conditional rules switch on only when the build has the source: charges
  (e.g. Profane Ritual, Charge Profusion -> power/all charges), rage, crit
  recently (unless Resolute Technique), Lifetap, Arcane Surge, warcry used,
  impale, blind, wither (10), exposure, "Banner planted + max valour", moving,
  "Been hit recently, unless evade chance against the boss is at least 50%",
  "Wind Dancer at maximum stages when not hit recently". (1.0.0) [R-0210] [D]
- The 15 exported codes carry no enemy override: enemy is PoB's default
  Guardian/Pinnacle boss, level 82, 965 per damage type and 386 chaos, 50%
  elemental resistances, 3% elemental penetration, 5% crit for +30%. "Arbiter
  of Ash" is not a PoB preset (PoB 0.27.0 boss presets are PoE1 only). (1.0.0)
  [R-0210] [D][P]
- Flasks enabled means every equipped flask (and Mageblood) counts as up;
  charms enabled likewise. (1.0.0) [R-0210] [D]
- #1 eHP on the ladder (1,088,853, a Master at Arms with 3,213 life + 689 ES)
  has 75% evade, 95% deflect (cap) at 40% deflect effect, 48% block, 89%
  physical and 90% elemental damage reduction from 38k armour, 75% resists,
  Mageblood; raw enemy hit 968 per type / 387 chaos. (1.0.0) [R-0211] [D]
- [C] With PoB's formula (S-0024), damage reduction then resistances per type,
  x (1 - 0.95 x 0.40) deflect, x (1 - 0.48) block, divided by (1 - 0.75)
  evade: about 68 damage per hit, 228 hits from a 3,902 pool, x 4,259 raw
  per hit = about 973k. Leech/regen inside the hit loop make up the rest of
  1.09M. Avoidance alone multiplies eHP about 12x (0.62 x 0.52 x 0.25 = 0.081).
  [R-0211, R-0054]
- So the 1.1M is a real PoB number under poe.ninja's rules, not a config
  trick by the player; it is inflated by eHP's design (average-case avoidance,
  all flasks up, Wind Dancer max when evade >= 50%) and says nothing about
  one-shots: that character's max physical hit is 9,062. (1.0.0) [R-0211] [C]

## Conflicts

- R-0046 capture note (owner): some players game poe.ninja with
  configurations; R-0210 shows players cannot set config, so the gaming is
  in gear and setups that trip the rules (e.g. flask/charm uptime, banner,
  charge sources), not in PoB config. [R-0046] vs [R-0210]

## Gaps

- A headless PoB rerun was not possible: the vendored PoB is sparse (no
  HeadlessWrapper/runtime). The hand calculation above matches within ~11%.
