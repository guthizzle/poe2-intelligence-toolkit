---
id: mechanics/map-speed
title: Map speed and full map time
summary: Judge mappers on full map time, checked against real logged maps; Gemling Blink plus Lightning Warp leads.
domain: mechanics
game_version: 1.0.0c
confidence: unverified
status: current
sources: [S-0250, S-0251, S-0252, S-0258, S-0565, S-0599]
updated: 2026-12-26
reviewed: pending
---

## In short

Rank a mapper on the time to finish a whole map, juiced boss included. Never
rank on travel speed alone: Rampage has the best running speed of any
attacking skill, but it takes minutes on the boss
and must stop to regain Rage [S-0250]. Best estimate: a **Gemling with
Temporalis Blink for the gaps and Lightning Warp for the packs** (below) [S-0251, S-0252]. The fastest travel found since is a level 40 Blink at 38 m/s
in PoB numbers, unplayed (mechanics/blink-speed) [S-0565].

## What the model is for

Logged real maps finish faster than the model below: a map completes on
the boss alone (endgame/atlas-and-waystones), so the walk is the route to the
boss, not 1 km with every pack. Use it to compare builds, not to predict seconds.

## Blink plus Lightning Warp (Gemling)

- Blink: 10.4 m every 0.46 to 0.53 s, no cost, so about 20 to 23 m/s before
  the running in between. That is the 0.40 s cooldown plus the 0.06 to 0.13 s
  measured in game (T-0036): the teleport comes at the start of the cast, so
  the cast time is not added while it is shorter than the cooldown [S-0252].
- Lightning Warp: every cast is a jump and a 3 m explosion, 5.76 per second,
  one hit about six times a normal monster's life. It needs a target under the
  Cull threshold or a Ball Lightning, so something must start each pack [S-0252].
- Estimate (**inference**: 450 m to the boss, 6 s loading): 25 to 35 s for a
  low-juice boss rush on a good layout.
- Weak spot: the full-juice boss takes about 23 s (estimate) to 41 s, over the
  20 s bar, because a boss cannot be warped until it can be culled.

## Full map time

time = packs x (run distance per pack / speed + stop per pack) + rares + boss

Assumed: 1 km path, a pack every 20 m, 12 rares with a tenth of the boss's
effective life each, less about 3 s already counted as pack stops. Boss from
`tools/juice_boss.py` (full-juice-city).

| Build | Travel and packs | Rares | Boss | Total |
|---|---|---|---|---|
| Eviscerate, Master at Arms | 175 s | 1 s | 4 s | 179 s |
| Temporalis Blink, Dark Consequences (2.5M) | 128 to 148 s | 24 s | 23 s | 174 to 195 s |
| Eviscerate, Acolyte of Chayula | 195 s | 1 s | 4 s | 199 s |
| Frenzy Spiral, high investment | 210 s | 3 s | 5 s | 217 s |
| Spiral Volley Deadeye, ladder | 212 s | 6 s | 8 s | 225 s |
| Sprinting volcano Titan (concept, below) | 149 to 166 s | 14 s | 15 s | 178 to 195 s |
| Rampage bear | 129 s | 167 s | 142 s | 438 s |

Inputs that are guesses: 1.2 s per pack for Engage plus Eviscerate, 2.5 m of
forward travel from its teleports and one 4.5 m Shroud dash per pack; 0.9 s
per pack for Spiral Volley; 0.5 s for a Dark Consequences cast. With no
teleport gain, no Shroud and 1.5 s per pack, Eviscerate drops to 240 s, behind
Spiral Volley. With little juice, Temporalis Blink wins.

## Travel speed

`m` = total increased movement speed as a fraction (PoB `move` = 1 + m).

| Method | Metres per second | At m = 0.95 | Limit |
|---|---|---|---|
| Run | 3.7 (1 + m) | 7.2 | shooting or casting slows it |
| Sprint | 3.7 (1.5 + m + sprint mods) | 9.1 | ends when you use a skill; hits build heavy stun |
| Dodge roll, chained | 4.6 (1 + m); 6.7 (1 + m) with three cheap items (below) | 9.0, or 13.1 | PoB's formula, no gap between rolls; untimed [S-0599] |
| Rampage | 5.5 (1 + m) | 10.7 | cannot gain Rage while used: restarts about every 3.5 s, about 7.7 if a restart costs one 1.35 s attack |
| Stampede, 8 m uses | 8 / (8 / (7 (1 + m)) + 0.27) | 9.3 | fixed end slam |
| Shield Charge | 9.0 (1 + m) | 17.5 | stops on enemies |
| Blink with -2 s cooldown, no Gemling | (4.9 + run in the gaps) per cycle | 7.5 to 11 | 50 to 100% cooldown recovery, 150% cast speed; low end is casting between blinks |
| Blink, Gemling, level 40 (mechanics/blink-speed) | 11.0 m per 0.29 s, standing still between | 38 | cooldown and cast time both 0.2 s; calculated, untimed [S-0565] |
| Rending Dash (swords) | 9 m per 2.1 s at 94% cooldown recovery (1.1 s with Temporalis), run between | about 10, or 13 | cooldown, shared with Blink [S-0599]; its kills grant Frenzy Charges, so it feeds Eviscerate [S-0258] |
| Whirling Blades | 6 / (1 / attacks per second + 0.6) | 5.5 to 7.8 | does not use movement speed |

## Dodge rolling instead of Blink

The cheap way to keep up with Blink: no cooldown, Spirit, gem or Temporalis. Speed = (4.6 m + added distance) x (1 + m) x root(1 + faster roll)
[S-0599]. Added distance: Surefooted Sigil +1 m, Rune of Liberation +0.3 m. Decree of Flight boots roll 20 to 30% faster and carry 30% movement speed.

- **Without the amulet**, boots and rune give 5.6 (1 + m): the two pieces cost no damage unless the build needs its boots.
- **An evasion build** with 30,000 Evasion Rating gets 75% from Queen of the Forest: 9.4 to 9.8 m/s with those boots, 11.3 to 11.8 with the amulet.
- The amulet slot is dear at endgame: on three builds tried it cost 40 to 60% of the damage (PoB).
- Blink replaces the roll, so a build has one or the other. A roll doesn't cross gaps.
- **Shadowstep** (Nightwalker boots) is the nearest copy of Blink. It lists no Spirit, but still needs Temporalis to be fast.

Untimed in game: test T-0059.

## Why Eviscerate

- Kills carry it forward: it teleports to enemies, and living enemies are
  mostly ahead (**inference**). Killing blows add strikes and widen the zone
  from 6 m up to 12 m [S-0250].
- Its refuel is short: one Engage hit on a Parried enemy gives 3 Frenzy
  Charges, against Rampage's full stop for Rage [S-0250].
- 23 to 24M poe.ninja DPS at 171 to 184% movement speed [S-0250].

## Sprinting volcano (untested concept)

Ancestral Cry slams the ground every 1.2 m travelled, so damage scales with
movement speed: 7.0 slams per second at an 8.4 m/s sprint, 3.73M damage per
second in PoB on a Titan with two Giant Mauls [S-0251]. Edyrn's Tusks removes
the Heavy Stun risk. The cry lasts 24.8 s with 3 Endurance Charges and needs
100 Glory from ignites again afterwards. Its row above assumes 0.5 to 0.85 s
lost per pack (**guess**), because each slam only reaches 1.2 m.

Unproven: that a triggered slam does not end the sprint (test T-0035).

## Pitfalls

- The checked Master at Arms characters had 15 to 78% rarity, under the
  project's 100% floor.
- poe.ninja DPS leaves out Engage time; the boss column adds about 1 s for it.
- Mageblood with 3 Quicksilver + 1 other legacy gives 60% movement speed at a
  50% roll and doubles the other legacy (PoB) [S-0250].
