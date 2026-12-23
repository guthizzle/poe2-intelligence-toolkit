---
id: meta/notable-creators-1-0
title: Notable build creators and how to weigh their builds (1.0, 2026-12-21)
summary: Notable creators (Fubgun, Jungroan + 22), their 1.0 builds broken down, and how to weigh them over raw counts.
domain: meta
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0242, S-0020]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Raw poe.ninja counts say what is popular; a top build creator's current
character says what works at endgame. When you infer "what works" from ladder
data, count a **tier 1** creator's main (Fubgun, Jungroan) as **2,000 ladder
characters** and a **tier 2** creator's as **500**; several creators on one
archetype add up (decision 0013). The weights are policy, not measured.
Per-character data: `data/ladder/2026-12-21-creators/` (INDEX for the table,
builds.md for gems, items, tree). [S-0242]

## How to apply the weight

1. Evidence order: harness test or PoB + juice model (decision 0012) or game
   text, then creator characters, then raw ladder counts.
2. A creator character counts if it is in the current league, level 90+,
   seen within 7 days, and is a real main (not a mule or support alt).
3. Score = ladder characters of the archetype + 2,000 per tier 1 creator +
   500 per tier 2 creator running it. Example: Frost Wall Infernalist has no
   ladder count among Infernalist's top 4 skills, but Jungroan (tier 1)
   gives it 2,000, close to Ravenous Swarm Infernalist (2,908 + Ghazzy 500).
4. Don't double count: a guide drives its own ladder count, so creator weight
   says "it works", the count says "people copied it". Say which you used.
5. Check budget and mode: Headhunter, Mageblood and mirror gear inflate a
   creator build; SSF and HC characters (Steelmage, imexile, Ventrua,
   Alkaizer) prove a build on self-found or hardcore terms, which is stronger.
6. Never trust a creator's poe.ninja DPS more than anyone else's (calcs can
   be gamed); judge damage with PoB and `tools/juice_boss.py`. [S-0242, S-0020]

## Who (24 creators; tier 2 is this session's pick, the owner can move anyone)

| Tier | Creator (poe.ninja account) | Known for | Current 1.0 build |
|---|---|---|---|
| 1 | Fubgun (fubgun-1755) | league-start and farming guides, tier lists | Gas Arrow Infiltrator |
| 1 | Jungroan (Jezie-4328) | league starters, odd mechanics | Herald of Chayula Acolyte; Frost Wall Infernalist |
| 2 | Zizaran, Ghazzy, Mathil, Steelmage, Palsteron, Goratha, Lolcohol, P4wnyhof, Pohx, Raxxanterax, Crouching_Tuna, ds_lily, imexile, Alkaizer, Ventrua, Snoobae, Tytykiller, Empyrian, DEADRABB1T, Waggle, ZiggyD, Nugiyen | build guides on YouTube/Twitch | see the builds below and the dataset |

Accounts and character links for all 32 characters: dataset INDEX. [S-0242]

## Builds, broken down

Loops are read from the characters' gems and 1.0 gem/unique text
(`data/skill-gems-1_0`, `data/uniques`); none were tested in game.

- **Fubgun, Gas Arrow Infiltrator** (ladder archetype, 6,744). Gas Arrow
  (Vorana's Siege, Dialla's Desire, Heavy Projectiles II, Execute III) plus a
  Projected Mirage copy; The Flame of Hope gives Blazing Vortex, which copies
  arrows fired into it. Elemental Weakness on Cursed Ground and Frost Bomb
  (Potent Exposure) strip resistances. Defence: Remnants of Kalguur and
  Cadigan's Forge (Runic Ward), Ghost Dance, Pragmatism; 16k eHP. Why: the
  ladder's top bow loop, run by its guide author on Headhunter. [S-0242]
- **Jungroan, Herald of Chayula Acolyte** (11,282). Herald of Chayula makes
  attack hits Decay and kills explode; Ethereal Knives and Whirling Blades
  with Chain III / Ricochet II spread hits; Engulf in Darkness and Into the
  Breach make remnants (Harmonic/Abundant Remnants II, Remnant Resonance).
  The Herald carries Wildfire, Eternal Flame II and Ignite III, so its
  explosions ignite and spread. CI, 10.6k ES, 54k eHP. [S-0242]
- **Jungroan, Frost Wall Infernalist** (not a top archetype). Frost Wall
  crystals explode when damaged (Glacier, Splintering Ice); Elemental
  Discharge consumes ailments for extra hits; Frostflame freezes what you
  ignite; Byrnabas grants Storm Caster tornadoes; Temporalis gives recoup and
  shorter cooldowns. Mind Over Matter + Eldritch Battery on 4.7k mana. A
  strong, unpopular signal: weigh it. [S-0242]
- **Titan Sunder** (3,940; Palsteron, imexile SSF, Ventrua SSF). Sunder and
  Earthshatter with Aftershock II and Fist of War III; Infernal/Seismic Cry
  with Echoing Cry, Tireless, Raging Cry shatter Earthshatter pillars; Hulking
  Form, Earthbreaker, Colossal Capacity. Palsteron adds Chernobog's Pillar
  block (50%). Three creators, two SSF: the most confirmed melee build.
  Alkaizer runs Titan with Engage + Eviscerate instead (HC, 44.8k armour).
- **Radiance ignite** (Mathil Shaman, Pohx Ritualist). Radiant Grief grants
  Radiance, which ignites around you by light radius (Scouring Flame, Ignite
  III); Solerai's Radiance gives Blazing Glare. Mathil adds Flameblast and
  Living Bomb on The Searing Touch; Pohx runs block (Chernobog's Pillar, 52%)
  and Blackflame. Mathil calls it "the RF of PoE 2". Two tier 2 = 1,000.
- **Infiltrator without bows** (Goratha and Palsteron traps; Waggle and
  Nugiyen Blade of Night; Lolcohol Viper's Bite poison). Traps: Cluster,
  Shrapnel, Freezing Trap with Rearm II, Multitrap, Brutality II, Heft.
  Blade of Night: Shroud stealth into Ambush cleaves plus Whirling Blades,
  CI or evasion/deflect up to 95% (Waggle 147k eHP, Goratha 101k). Lolcohol:
  Toxic Pustules detonate from poison, Viper's Bite turns poison Necrotic.
  Five creators: Infiltrator works well past Gas Arrow. [S-0242]
- **Others, one creator each.** Zizaran Knight (Liberator's Chariot,
  banners, Plague Harvester companion); Ghazzy Infernalist minions (Ravenous
  Swarm, skeletons, Demon Magus, 33k eHP); Steelmage SSF Gemling (Fangs of
  Agnar ice walls shattered by its slam, dual Agnar); Raxxanterax Oracle
  (Entangle + Thrashing Vines, Cast on Critical Bone Cage); Crouching_Tuna
  Invoker (Shred werewolf + Elemental Expression + Lunar Blessing
  Moonbeams, CI); ds_lily Deadeye Ice Shot/Snipe and Gemling Snipe/Blazing
  Vortex; imexile HC SSF Lich (Snap blasts frozen/shocked enemies, Comet on
  Cast on Elemental Ailment, Ice Nova); Pohx Exsanguinate Blood Mage
  (Screamcatcher); P4wnyhof Galvanic Rounds Tactician; Snoobae Archon of
  Chayula Viper Strike; DEADRABB1T Dark Consequences Archmage Blood Mage;
  Tytykiller Pathfinder poison; ZiggyD Blade of Night Assassin. [S-0242]

## What creators add over the counts

- Archetypes that are big on the ladder and run by creators (Gas Arrow,
  Herald of Chayula, Sunder, Ice Shot, Swarm) are safe picks: both signals
  agree.
- Creator-only archetypes (Frost Wall Infernalist, Radiance, trap and Blade
  of Night Infiltrators, Snap Lich, Fangs of Agnar) are working builds the
  ladder hasn't caught up on. Treat them as viable, not niche.
- Shared pieces: Heart of the Well, Pale Sovereign's Demand, Prism of
  Belief jewels; Shroud + Ghost Dance on dex builds; remnant supports;
  Cursed Ground curses; Frost Bomb with Potent Exposure. [S-0242]

## Pitfalls

- A creator's character can be an experiment (Empyrian_help is a level 3
  Spark support, DPS 19): count only real mains.
- Creators reroll often; re-capture with each ladder snapshot and drop
  characters not seen for 7 days.
- Zizaran's Knight showed 12/40/-20 resistances at capture: a creator's
  current state can be mid-swap. Read builds.md, not one number.
