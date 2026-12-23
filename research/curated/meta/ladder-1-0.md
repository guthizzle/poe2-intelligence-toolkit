---
id: meta/ladder-1-0
title: What the 1.0 ladder plays (snapshot 2026-12-23)
summary: 1.0 ladder at a glance: shares, dominant archetypes, shared building blocks, defences, reading poe.ninja data.
domain: meta
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0020, S-0205, S-0206, S-0207, S-0242, S-0563]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Snapshot of 124,044 level 90+ characters on poe.ninja, Conquerors of
Wraeclast league, twelve days after 1.0 launched. One build dominates:
**Master at Arms** (23% of the ladder) running an Engage → Frenzy Charge →
Eviscerate loop with dual two-handed swords. Next come **Acolyte of Chayula**
(14%, Herald of Chayula daggers or bows), **Infiltrator** (9%, Gas Arrow with
The Flame of Hope), then Gemling Legionnaire, Deadeye, Infernalist, Knight,
Titan and Assassin at 5 to 6% each. Few crit (90% "No Crit"). [S-0563]

**Moved since 20 December:** Knight 3.6% to 5.1% and Ritualist 1.8% to 3.4%.
Half the Blood Mages and Liches now use Dark Consequences. Mageblood is on 15%
of characters (was 8%). The 10th highest DPS of the big ascendancies rose 1.3
to 3.2 times. All of it: `data/ladder/2026-12-23/changes.md`. [S-0563]

Numbers: `data/ladder/2026-12-23/` (overview, archetypes, per ascendancy,
tree usage). How each archetype works: [archetypes-1-0](archetypes-1-0.md).

## How the ladder builds characters

- **Charge engines.** The most played loops generate a resource with one
  skill and spend it with another: Engage (on Greentusk) makes Frenzy Charges
  that Eviscerate or Spiral Volley spend; Glory skills (Sandblast, Eclipse,
  Archon of Chayula, Hammer of the Gods) charge from hits; Rapid Shot builds
  Heat that Incendiary Shot spends; Snap makes elemental Infusions that
  Firestorm, Comet and Ice Nova consume. [S-0020]
- **Projectile copying.** The Flame of Hope grants Blazing Vortex, which copies
  arrows, spears and bolts fired into it. That is why Blazing Vortex is a top
  skill on every bow ascendancy (Deadeye, Chayula, Pathfinder, Ritualist,
  Tactician, Infiltrator). [S-0020]
- **Elemental setup skills.** Elemental Weakness (curse), Frost Bomb
  (exposure), Oil Grenade (exposure and ignitable oil) and Freezing Mark
  (freeze → extra cold) sit beside the damage skill instead of in its links. [S-0020]
- **Two-handers in one hand.** Giant's Blood is the most allocated keystone
  (30%): Master at Arms, Shaman and Smith of Kitava hold two-handed weapons in
  one hand (Dual Two Handed Sword is the top weapon setup, 15%). [S-0020, S-0563]
- **Common glue items.** Heart of the Well (jewel, 50%), Nascent Hope (charm:
  ES recharge on use, 38%), Pale Sovereign's Demand (37%), Beira's Anguish
  (charm: Ignited Ground, 29%). [S-0563]

## Passive tree and ceilings

- Tree heatmaps (whole ladder, each ascendancy, 82 archetypes) with share and
  "lift" (how much more often than the ladder average) are in
  `data/ladder/2026-12-23/tree/`. Most allocated keystones: Giant's Blood 28% (30% with the copies items grant),
  Iron Reflexes 14%, Chaos Inoculation 8%, Withering Disintegration 8%,
  Whispers of Doom 6%. [S-0563]
- `data/ladder/2026-12-23/ceilings.md` gives #1/#10/#50 DPS and eHP. Use #10:
  #1 values are often calc-gamed, and the biggest number is not the best
  build (see [archetypes-1-0](archetypes-1-0.md)). [S-0020]

## Defence styles

| Style | Ascendancies (median of 100 listed characters) |
|---|---|
| Life, little or no ES | Master at Arms (3k life), Titan, Blood Mage, Knight (3.5k, eHP 48k), Smith of Kitava, Warbringer, Witchhunter |
| Hybrid life + ES | Spirit Walker, Deadeye, Assassin; Infernalist minions (2.5k life + 6.9k ES via Beidat's Hand, 20 December; other Infernalists have no ES) |
| ES first, often Chaos Inoculation (life 1) | Acolyte of Chayula, Infiltrator, Lich, Stormweaver, Martial Artist, Disciple of Varashta, Abyssal Lich |

Witchhunter and Martial Artist have the highest median eHP (60k and 58k);
Infernalist, Stormweaver, Oracle and Shaman the lowest (about 15k). [S-0563]

## Reading poe.ninja data (pitfalls)

- poe.ninja's "main skills" list ranks buffs and setup skills (Engage,
  Sandblast, Shroud, Infernal Cry, Herald of Ash, Elemental Weakness) above
  damage skills. The damage skill is the row's `dps.skill`; the dataset's
  overview lists that per ascendancy. [S-0020]
- Quartiles of life, ES, eHP and DPS come from the 100 characters a search
  lists first, not the whole ascendancy. [S-0020]
- poe.ninja's DPS for minion, wall and totem builds (Knight, Tactician,
  Ritualist) reads very low; treat it as poe.ninja's model, not weakness. [S-0020]
  Many Tactician characters are party banner supports with no DPS at all, so
  the overview's "Blazing Vortex 68" for Tactician is noise [S-0207].
- DPS and eHP use poe.ninja's own PoB rules on a level 82 pinnacle enemy,
  never the player's config ([ehp](../mechanics/ehp.md)) [S-0205].
- A skill can jump in "main skills" because poe.ninja lists it differently:
  Herald of Ice went from 3% to 16% while its gem stayed at 15 to 16%. Compare
  with `all-skills.md` first. [S-0563]
- "Uniques" on poe.ninja include pseudo items (Rare Ring, Magic Flask); the
  dataset's unique lists leave those out.
- poe.ninja lags the live game and only indexes characters it has seen; counts
  are characters, not players.

## Weighing counts against notable creators

Counts measure popularity, not what works. A top build creator's current
character is stronger evidence: count a tier 1 creator (Fubgun, Jungroan) as
2,000 ladder characters and a tier 2 creator as 500 when you infer what
works, and say which signal you used. Who, their builds and the rule:
[notable-creators-1-0](notable-creators-1-0.md) (decision 0013) [S-0242].

## Smaller ascendancies' loops

- **Dark Consequences** (top Blood Mage and Lich skill): the Doedre's
  Undoing support on a curse (Despair or Elemental Weakness) makes up to 2
  Cursed Ground areas. Each spawns a Witchtoad every 0.25 s (4 per area). The
  toads leap at enemies and explode as Dark Consequences [S-0206].
- **Tactician**: mostly a party banner support. A Solid Plan halves Persistent
  Buff reservation. The Fallen Formation's Enduring Legacy applies War,
  Defiance and Dread Banner auras without planting them. Watch How I Do It
  gives allies 25% of your weapon damage. Solo Tacticians run Engage +
  Greentusk Frenzy Charges into Glacial Lance, with projectile Pin locking
  targets (Right Where We Want Them) [S-0207].
- **Ritualist**: Unfurled Finger (+1 ring) and Mystic Attunement (25% increased bonuses
  from rings and amulets). The main build is a light-radius ignite aura:
  Radiant Grief's Radiance, Solerai's Radiance's Blazing Glare (blinds; faster
  ignites on blinded enemies) and Blackflame. Bow variants copy the Deadeye
  kit [S-0207].
- **Pathfinder**: poison bows (Gas Arrow, Poisonburst, Toxic Growth, Vine
  Arrow) with Overwhelming Toxicity (double poison stacks) and Plaguefinger.
  It moves through slows (Relentless Pursuit) and turns evasion into
  elemental reduction (Sustainable Practices). Ice Shot and Rapid Shot
  crossbow variants are also played [S-0207].
- **Oracle**: Forced Outcome makes every hit crit (Inevitable Critical Hits),
  so Cast on Critical triggers constantly. Wildsurge boosts plant and storm
  spells (Entangle, Thrashing Vines, Thunderstorm), and Screamcatcher boosts
  physical spells. The Lesser Harm makes enemy damage unlucky [S-0207].
- **Witchhunter**: Sorcery Ward (Obsessive Rituals), which Ceremonial
  Ablution lets take physical and chaos hits too, so ES is 0 but median eHP
  is 60k. Culling and Decimating Strike finish enemies. Crossbow loops:
  Permafrost Bolts freeze, and Fragmentation Rounds consume the Freeze in
  ice-shard explosions;
  Galvanic Rounds' beams detonate Stormblast Bolts [S-0207].

## Open questions

None open. The loops above are game text plus usage, not tested in game.
