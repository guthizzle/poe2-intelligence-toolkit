---
id: mechanics/impale
title: Impale and Festering Wounds
summary: One hit stores 30% of its physical damage, a different attack adds it. PoB counts none of it. Feeds poison.
domain: mechanics
game_version: 1.0.1
confidence: likely
status: current
sources: [S-0564, S-0614, S-0615]
updated: 2026-12-30
reviewed: pending
---

## In short

Impale takes two skills: one hit stores 30% of its physical damage in the target, and a **different** attack takes it out and adds it to its own hit.
A hit that can inflict Impale never extracts it. Path of Building counts none of this, so a build that lives on Impale looks far weaker there than it is [S-0564]. `python tools/fights.py play` does:
its low reading has minions take none out.

## Numbers

| What | Value |
|---|---|
| Stored by each Impale | 30% of the hit's physical damage before mitigation, times Impale Magnitude |
| Most on one target | 20 (60 before 1.0) |
| Taken out by each attack hit | 1, the strongest first |
| Added to the extracting hit | what was stored, as physical damage before mitigation; nothing scales it further |
| Spectral Impale | the same as chaos damage, and an explosion of 60% of what was stored within 1.5 m |
| Extracted from a poisoned target | an eruption of 20% of what was stored within 1.5 m, and Festering Wounds on each target hit (the text gives no number; one is assumed here) |
| Festering Wound | 2% more effect of Poison on the target, up to 20 (40%), 8 s each |

All from [S-0564].

## Worked example

A knife hit of 10,000 physical damage with 100% more Impale Magnitude stores 10,000 x 30% x 2 = 6,000. The next attack that can extract adds 6,000 to its
hit, before the target's armour. If the target is poisoned, everything within 1.5 m also takes 1,200, and gets Festering Wounds.

## What gives it

- Inflict: Ethereal Knives, Whirling Blades, Bonestorm, Graven Stakes, Impaling Blade, Bonespear Field, the Impale and Crystalline Shards supports, hits with
  Belmund's Bane, critical hits with Dreadfist, Winter's Bite on frozen enemies (5 times), Master at Arms' Empowered Attacks.
- Take out more: Excision (1 more a hit), Surpassing chance to extract on passives, jewels and traps, Maligaro's Extraction (up to 50 in one use), Blade Vortex, Eternal Screams (up to 2 more).
- Hold more or stronger: Vivisection (+5) and Shuriken (+2) on the tree, Penance; Impale Magnitude on passives, jewels and daggers.
- Spectral: Infiltrator's "Impales inflicted are Spectral" (Maligaro's Workshop). Electrocution Trap makes Impales Electrified: extra lightning damage and Electrocute when extracted.

The exact lines: `python tools/ask.py get_item --name "<name>"` and `python tools/mods.py`.

## Pitfalls

- The Impale support stops that skill from extracting, so put the damage in the other skill. With Dreadfist only the critical hits
  can't extract; its other hits still can.
- Extraction needs an attack: a spell only extracts when its own text says so.
- A Festering Wound needs the target poisoned at the moment of extraction. At one a time, 20 of them take 2.5 extractions a second.

## Who takes it out, and how long it lasts

- No text limits extraction to the one who impaled: enemies' hits could do it until 1.0.1, and minions set off Bonestorm's forerunner debuff in 0.1.1
  [S-0614]. A guide for 0.5.1 plays on it: Living Lightning's minions extract the player's Bonestorm Impales [S-0615]. So minions that attack very likely
  extract yours. Not filmed in 1.0 yet. Test: 20 Bonestorm Impales on a sturdy enemy, stop, film the
  Impale count with Ravenous Swarm on and with it off; on, it must fall to 0.
- On a monster an Impale never expires [S-0614].
- Bonestorm: count 20 spikes on a large boss, about 10 on a small one, one Impale each (a 0.1.1 guide, likely still true) [S-0614]. PoB by itself
  counts one stage, about 3.6 times too low; our calculator sets all 20.
