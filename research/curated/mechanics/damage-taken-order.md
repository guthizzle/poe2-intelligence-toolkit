---
id: mechanics/damage-taken-order
title: Order damage is taken in (Guard, ES, Mind Over Matter, Life)
summary: Per hit: allies, Guard, ES (chaos x2), MoM mana, then Life; MoM sits after ES and also takes bleed/poison.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0023, S-0201]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

After mitigation, a hit's damage is taken from your pools in this order
(PoB 0.27.0): allies that take damage first, Aegis, Guard, Energy Shield,
Mana (Mind Over Matter share), Life. In 1.0 the Mind Over Matter keystone reads
"All Damage is taken from Mana before Life" and "50% less Mana Recovery Rate"
[S-0023]. ES still goes before MoM's mana: "before Life" does not move mana
ahead of ES (`likely`) [S-0201].

## How it works

1. Allies that take a share first (spectres, totems, companion) [S-0023]. PoB
   also lists Frost Shield and Soul Link, which no 1.0 player can get
   (D-skill-gems-1_0 has neither).
2. Aegis-type and Guard buffers. Guard takes Hit damage before Life or ES; you
   hold one Guard buff at a time, up to 200% of max Life [S-0023].
3. Energy Shield, minus any bypass; chaos removes twice as much ES [S-0023].
4. Mind Over Matter: the MoM share of what remains after ES comes from
   unreserved mana. A player report on the same keystone text (0.1, CI + MoM:
   ES drained, mana untouched until ES hit 0), 2026 guides and PoB all put ES
   first [S-0201].
   MoM sources add up to 100% (keystone 100%; "4% of Damage is taken from Mana
   before Life"; Varashta's Intuition 100% of elemental; Harmony Within: hit
   damage from mana while current mana is higher than current life) [S-0023].
5. Life (with life-loss prevention such as Petrified Blood first), then Runic
   Ward once Life reaches 1, then the rest of Life [S-0023].

## Pitfalls

- MoM's 50% less mana recovery rate cuts mana regen, leech and flasks; a MoM
  build needs a large unreserved mana pool and recovery that survives the halving.
- Reserved mana is not in the MoM pool; only unreserved mana counts [S-0023].
- Eldritch Battery turns ES into mana, so with MoM the ES layer becomes mana.
- Bleeding and Poison bypass ES, so under MoM they come from mana first, then
  Life ("All Damage"; a 1.0 guide says MoM covers damage over time; PoB does
  the same; `likely`) [S-0023, S-0201].

## Open questions

None open. Best answer: ES before MoM mana; bleed/poison go to mana under MoM
(`likely`, S-0201).

- In-game check: hybrid ES + Life character with Mind Over Matter (no Eldritch
  Battery, no CI). Let one weak monster land a
  single hit at full ES and mana: if ES drops and mana does not, ES is first.
  Then take a bleed with ES full: if mana falls and Life stays full, bleed goes
  to mana under MoM.
