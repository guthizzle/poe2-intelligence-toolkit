---
id: mechanics/shock-and-chill
title: Shock and Chill
summary: Shock: 20% increased damage taken, chance 1% per 4% ailment threshold. Chill: 30-50% slow from cold hits.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0030, S-0028, S-0216]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

**Shock** makes the target take 20% increased damage (hits and damage over
time) for 8 s on monsters (4 s on players). Lightning hits get a chance to
shock of 1% per 4% of the target's ailment threshold dealt. **Chill** slows
the target; cold hits always chill, with a magnitude from the cold damage
relative to the ailment threshold, from 30% to a default maximum of 50%,
lasting 8 s on monsters (2 s on players) [S-0030].

## Shock

- **Effect**: 20% increased damage taken, raised by increased Shock
  Magnitude, limited by maximum shock effect. It is "increased damage taken",
  so it adds with other increased damage taken (Intimidate) [S-0030] [S-0028].
- **Chance**: `lightning damage / ailment threshold x 25` percent, then
  increased/more chance to shock and Ailment Application modifiers. 4% of
  threshold -> 1%; 100% of threshold -> 25%; 400% -> 100% [S-0030].
- **One shock** applies (strongest debuff) unless something lets shocks
  stack [S-0028].

## Chill

- Cold hits chill without a chance roll. Magnitude depends on chilling
  damage vs the ailment threshold; at least 30%, at most 50% by default.
  Chills under 30% are ignored, so small cold hits do not chill [S-0030]
  [S-0216].
- Formula: magnitude = `100 x cold damage / threshold x (1 + increased chill
  magnitude)` (client constant ChillEffectMultiplier 100; PoB uses cold
  damage before enemy mitigation) [S-0030] [S-0216].
- **The 30% floor**: with no chill magnitude modifiers a hit needs cold
  damage of at least **30% of the target's ailment threshold** to chill, and
  50% of threshold reaches the 50% cap. With X% increased chill magnitude the
  floor is `30% / (1 + X/100)` of threshold (100% increased: 15%) [S-0216].
- **Slows on bosses**: slow effects have 15% less effect on Magic, 30% on
  Rare, 50% on Unique monsters, 10% less per extra player, and never take a
  monster below 25% speed [S-0030].

## Ailment threshold

A monster's elemental ailment threshold rises with level (PoB table from the
client: 15 at level 1, 74,191 at level 83); a player's is half their life
[S-0030].

## Numbers

| Item | Value |
|---|---|
| Shock | 20% increased damage taken; 8 s monsters, 4 s players |
| Shock chance | 1% per 4% of ailment threshold |
| Chill | 30% min, 50% default max; 8 s monsters, 2 s players |

From [S-0030].

## Where PoB differs or assumes

- PoB computes shock chance from damage **after** enemy mitigation and ignite
  flammability from damage **before** it; game text says "dealt" for shock
  and gives no explicit order [S-0030].
- PoB marks a hit as chilling once cold damage passes 1% of the threshold;
  the game ignores chills under 30% (client glossary). The game is right:
  treat PoB's "chills" below 30% of threshold as no chill [S-0216].
- PoB's shock breakdown table still shows a PoE1-style formula
  (`50 x (damage/threshold)^0.4`); the debuff PoB applies is the flat 20%
  base [S-0030].

## Pitfalls

- Shock helps ailment and DoT builds too (it changes the target).
- Converted lightning damage shocks; lightning converted away does not.

## Open questions

None open. 30% floor = cold damage of 30% of ailment threshold before
chill magnitude modifiers (likely: client constant + PoB formula; the 30%
ignore rule itself is confirmed by the glossary) [S-0216].

- In-game check: pick a normal monster of known level (threshold from the
  PoB table above), use a cold hit that deals about 25% of that threshold:
  no chill icon. Raise it to about 35%: chill
  appears at about 35% slow. 50%+ of threshold: 50%.
