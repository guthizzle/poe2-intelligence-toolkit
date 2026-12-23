---
id: skills/dark-consequences
title: Dark Consequences (Witchtoads, Doedre's Undoing)
summary: Toad damage is areas times curses: Stormweaver reaches 6 areas and 24 hits/s; Liminal Coil pays per curse.
domain: skills
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0254, S-0264]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Link Doedre's Undoing to a curse. Casting it drops Cursed Ground, the ground
makes Witchtoads, and each toad's landing triggers Dark Consequences, which is
all the damage. Damage = areas x 4 toads per second x hit. Raise the area
limit, curse gem levels and, with Liminal Coil, the number of curses on the
target [S-0254].

## How it works

- Doedre's Undoing needs character level 65, so no toads before that [S-0264].
- Base limit 2 areas. Add Overabundance II (+1), Stormweaver's Multiplying
  Squalls (+2) and Moderate Liturgy Affinity (+1) for 6 areas, 24 hits/s.
- Moderate Liturgy's +1 is its third line, so it needs three equipped items with
  curse modifiers (for example wand rune, Vertex, a curse magnitude ring).
- The gem's 4-toad limit is per area. Cast speed only matters for laying the
  areas down again.
- Liminal Coil: up to 31% extra chaos and 31% extra physical per curse, no
  curse limit. The curses themselves do nothing (zero magnitude), so keep all
  five up on bosses. Packs hit by one curse take far less than PoB shows.

## Numbers

PoB Full DPS, five curses, not played:

| Set-up | Full DPS |
|---|---|
| Temporalis version, level 100, 75% chaos resistance | 28.1M |
| Upgraded, level 96: +5 Vertex, Liturgy, no Prism of Belief | 13.7M |
| Budget, level 96, Crown of the Victor, no roll-specific items | 3.8M |
| Midgame, level 86, same gear | 2.7M |
| Early maps, level 74, same gear | 1.3M |

Ascendancy on the same (earlier) gear: Stormweaver 24.6M, Blood Mage crit 21.2M,
Infernalist in demon form 21.1M, Lich 15.3M, Chronomancer 15.2M.

The tree is the owner's (2026-12-23); every stage is a part of it [S-0254].

## Mana

- Keep Despair, Enfeeble, Temporal Chains and Vulnerability at total level 18
  (gem level 18 minus your bonuses). Liminal Coil removes their effect anyway,
  below 18 high level monsters are immune, and a cast costs under half [S-0254].
- Opening on a boss is ten casts in about 4 s and can empty a 960 pool. Count
  it in kill times: Temporalis about 6 s on a full-juice boss, budget 20 s.

## Interactions

- The Vertex with +5 curse levels, Prism of Belief (+3 of the linked curse) and
  a +3 spell amulet are the largest upgrades after Liminal Coil.
- Each curse level is about 16% damage. The Prism's Elemental Weakness roll was
  27/120/400 div for +1/+2/+3 on 2026-12-22, so a budget build skips it; any-roll
  prices hide this [S-0254].
- Cheap helmet: Crown of the Victor (0.03 div) beats a plain Vertex. A +5 Vertex
  is about 100 div to buy and 60-100 to make with Cultivation Orbs (inferred odds) [S-0254].
- Temporalis and Mageblood add no damage; they buy Blink and survivability.
- Greater Arcana Affinity needs caster modifiers on the gear: losing the gloves'
  cast speed costs 14% damage [S-0254].
- Prices over time: items/item-value and S-0253.

## Pitfalls

- PoB doesn't read Liturgy's +1 limit; add "+1 to Limit" as a custom modifier.
- PoB doesn't count Dominate as a curse for Liminal Coil.
- Withering Disintegration stops all damage over time: keep it out of an
  Essence Drain levelling tree until the toads take over at level 65.
- 40% catalyst quality on an amulet costs a prefix (Essence of the Breach); a
  Breach Ring gets it free. Rare jewels hold two prefixes and two suffixes.
  PoB accepts gear that breaks these limits.
- Dynamism reads as zero in PoB until "Have you Triggered a skill Recently?"
  is ticked; toads trigger, so tick it [S-0254].
- Attack speed and Invocation Spell Damage passives do nothing for toads.
- PoB takes Oracle-only passives (Night's Bite, Comradery) on a Stormweaver
  without a warning. The game doesn't [S-0254].

## Open questions

- Do all six areas and every toad land on a boss in game? Best evidence: the
  limit texts all name the same limit, so yes. Test: count hits per second on a
  training target with 5 and 6 areas.
