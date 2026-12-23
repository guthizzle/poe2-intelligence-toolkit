---
id: mechanics/bleed-sources
title: Bleed on hit sources
summary: Every 1.0 source of bleed on hit: items, Bloodmarks, skills that bleed by themselves, and what 1.0 removed.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0550]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

1.0 cut almost all generic chance to bleed. No passive node and no obtainable support gives it any more. What is left is
seven items that work on any hit, a few conditional ones, one league craft, and skills that bleed by themselves. The
strongest general source is Viper's Pledge: 50% on hit, and its Blood Sacrifice skill makes every attack bleed while the
buff lasts [S-0550].

How bleeding itself works: `mechanics/bleed`. Labels: **confirmed** = 1.0 game text or data says so;
**likely** = part of the evidence has no stated version. **Unverified**: nothing here was tested in game, and the skill
table below comes from skill text and PoB data only.

## Items that work on any hit

| Source | Slot | Value | Label |
|---|---|---|---|
| The Blood Thorn | quarterstaff, level 1 | always, hits with it | confirmed |
| Spiteful Floret | talisman, level 5 | 50% | confirmed |
| Viper's Pledge | dagger, level 39, new in 1.0 | 50%, plus Blood Sacrifice | confirmed |
| Saitha's Spear | spear, level 33 | 15-25%, plus 25-40% to Aggravate | confirmed |
| Sanguine Diviner | wand, level 2 | 25%, plus Bone Blast (40%) | confirmed |
| The Empty Roar | two-hand mace, level 22 | 10-20% | confirmed |
| Jagged Greataxe | two-hand axe base, level 40, any rarity | 15-25% implicit | confirmed |

All from [S-0550].

## Conditional items

| Source | Slot | Value | Condition | Label |
|---|---|---|---|---|
| Nighthowl | amulet | always | Hits that Freeze | confirmed |
| Shattered Moon | wand | 25-50% | Critical Hits with Spells | confirmed |
| Obsidian Dagger, Midnight Dirk | dagger bases, level 33 and 74 | always | Ambushing hits (attack from Stealth that breaks it) | confirmed |
| Death's Harp | bow, level 28 | always | 1st and 7th of Death's Chords only (glossary text, version unknown) | likely |
| Bloodmark "of Blood" | wand, staff | always | Physical Spell Hits; Conquerors league craft | confirmed |
| Bloodmark "of Blood" | crossbow | always | the final bolt; Conquerors league craft | confirmed |

All from [S-0550]. The Bloodmark is the only bleed modifier a rare item can have; the bases above bring theirs as implicits.

## Skills that bleed by themselves

Each applies to that skill only, except Blood Sacrifice [S-0550].

| Skill | Where from | What bleeds |
|---|---|---|
| Rake | spear gem | everything struck |
| Rapid Assault | spear gem | final stab and spearhead explosion |
| Perforate | sword gem | drill hits; Blood Waves from Blood Stance |
| Cyclone | gem | when Blood-Enhanced (Blood Stance or Blood Ground) |
| Sword Slash | default sword attack | Blood Wave from Blood Stance |
| Bloodied Blade | sword gem | explosion: Parried target or a Frenzy Charge spent |
| Gladiator's Prowess | dual swords gem | explosion: Parried target or a Frenzy Charge spent |
| Blade Plunge | two-hand sword gem | explosion from Blood Stance |
| Bone Blast | Bone Wand, Sanguine Diviner | 40% |
| Blood Sacrifice | Viper's Pledge | all Attack Hits while the buff lasts; costs 25% of maximum Life |
| Guillotine | Apron of Emiran | the hit, 10 s cooldown |
| Arohongui's Bloodmoon | Shattered Moon | 10% per stage, up to 100% |
| Arctic Cyclone | Shiversting | when Blood-Enhanced |
| Fangs of Agnar | Runemastered Vampiric Longsword | the hit |
| Bleeding Concoction | Pathfinder | the hit, and Aggravates |
| Azmerian Wolf | Sylvan's Effigy | lunge bite |

## Removed in 1.0

- Supports Bleed I-IV and Incision; First Blood, See Red and Hobble are not in the 1.0 support list either.
- Every bleed-chance passive, and the jewel, mace corruption and desecration modifiers.
- Atziri's Acuity: the Vaal-cultivated chance to bleed became magnitude. poe2db still shows the old line.
- Edyrn's Tusks and Venopuncture: only old copies keep theirs.

From [S-0550].

## Pitfalls

- Malady only swaps an existing poison chance for bleed chance; it adds none [S-0550].
- Magnitude, Aggravate and "faster" lines do nothing without one of the sources above [S-0550].

## Open questions

None. Three names that looked like uniques without stats are patch-note names (items/unique-sources) [S-0530]: Hand of the
Lords is Dreamer's Benediction and Reach of Night is Sable Edge, and neither inflicts Bleeding; The River is Viper's
Pledge, listed above. "Vow of Noama" is Vow of Naoma, which has no bleed line either (`data/uniques`).
