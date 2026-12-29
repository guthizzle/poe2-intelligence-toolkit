---
id: skills/herald-of-ash
title: Herald of Ash
summary: Link it for the ignite (Searing Flame, area, Wildfire); damage supports only raise a tiny hit made of flat attack damage
domain: skills
game_version: 1.0.1
confidence: likely
status: current
sources: [S-0613]
updated: 2026-12-29
reviewed: pending
---

## In short

The burn comes from Overkill and can't be scaled by damage. Link, in order: Searing Flame III, Magnified Area II, Wildfire, Eternal Flame I, Fire
Mastery. Skip Fire Attunement, Elemental Armament, Deadly Herald and Close Combat: they raise the tooltip number, which is a separate tiny
hit, not the burn. The game recommends them because they fit the skill's tags [S-0613].

## How it works

- **The burn:** 30% (gem level 1) to 49% (level 20) of Overkill, taken as unscalable Fire damage, ignites at the usual 20% a second for 5 s
  (`mechanics/ignite`). It needs Overkill of 20% of the enemy's maximum Life [S-0613].
- **The tooltip number (likely):** the explosion's own hit: base 0 plus "Adds ... Damage to Attacks" from rings, gloves and the like. In PoB
  the weapon's own damage and its local added damage don't count; its "Gain as Extra" lines scale it [S-0613].
- **Does that hit land?** Probably (about 80%, an estimate): since 1.0 the data makes the explosion an Attack that Hits, no longer marked "no hit
  damage". Its text names only the ignite [S-0613].

## Numbers

A plain main hit killing a normal monster at full Life, 20% quality, no resistance (own arithmetic on PoB hits [S-0613]):

| Level | Small hit | Burn a second | Over 5 s | Monster Life |
|---|---|---|---|---|
| 14 | 30 | 14 | 72 | 118 |
| 41 | 68 | 328 | 1,641 | 1,353 |
| 62 | 36 | 903 | 4,515 | 5,478 |

## Interactions

- **Searing Flame III:** 150% more Magnitude of Ignite. "Unscalable" is said of the damage, not the ignite, so it should apply (likely).
- **Wildfire** spreads the ignite 1.5 m after 0.5 s, more than the explosion's own 1.2 m. Ranked above Eternal Flame I by judgement: with
  Searing Flame III a normal monster burns to death well within 5 s, so duration helps only against tougher ones.

## Pitfalls

- Never Elemental Focus or Immolate: no ignite, although the tooltip may rise.
- With Searing Flame the tooltip may fall (40% less hit damage) while the burn rises.
- PoB shows 0 for the skill (it opens the buff part) and never counts the burn.

## Open questions

None that change a link. In-game check of the hit: with Elemental Focus on the herald nothing ignites. Kill a monster beside another with a
single target strike in a low area, three times with the herald on and three with it off, recorded. The neighbour loses Life only with it
on: it hits.
