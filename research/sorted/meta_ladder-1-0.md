---
id: S-0020
title: 1.0 ladder meta, 2026-12-20 snapshot
summary: What the 1.0 ladder plays (shares, archetypes, supports, uniques, defences) and the game text behind each loop.
domain: meta
from: [R-0008, R-0044, R-0045, R-0046, R-0047]
game_version: 1.0.0
status: curated
---

Labels: [D] poe.ninja data, [T] game text (poe2db or PoB tree), [I] inference
from combining the two. Shares are of the search's characters (level 90+,
Conquerors of Wraeclast, 2026-12-20). Per-archetype numbers live in
`data/ladder/2026-12-20/archetypes.md`; only the load-bearing ones are here.

## Claims: whole ladder

- 124,058 characters. Master at Arms 24%, Acolyte of Chayula 14%,
  Infiltrator 9%, Deadeye 6%, Gemling Legionnaire 6%, Infernalist 6%, Titan
  5%; the other 20 ascendancies 4% or less each. (1.0.0) [R-0044] [D]
- Non-crit is the norm: "No Crit" trait 92%, "Crit" 14%. Damage traits:
  Physical 54%, Chaos 27%, Fire 26%, Cold 25%, Lightning 18%. (1.0.0) [R-0044] [D]
- Top weapon setups: Bow/Quiver 15%, Dual Two Handed Sword 15%, Dual Dagger
  12%, Staff 7%, Crossbow 7%. (1.0.0) [R-0044] [D]
- Giant's Blood is the most taken keystone (30%); its text: wield two-handed
  axes, maces and swords in one hand, triple attribute requirements, halved
  life from Strength. Treefingers also grants it. (1.0.0) [R-0008, R-0044, R-0047] [D][T]
- Most worn uniques (pseudo "Rare X" items left out): Heart of the Well 40%,
  Nascent Hope 34%, Pale Sovereign's Demand 29%, Beira's Anguish 27%,
  Greentusk 25%, The Fall of the Axe 20%, The Flame of Hope 14%. (1.0.0) [R-0044] [D]
- Nascent Hope (charm): ES recharge starts on use. Beira's Anguish (charm):
  Ignited Ground on use. (1.0.0) [R-0008] [T]
- Defence split by ascendancy (median of 100 listed): ES builds (ES above
  life in 85%+ of rows) are Acolyte of Chayula, Infiltrator, Lich, Martial
  Artist, Disciple of Varashta, Abyssal Lich; life builds (ES above life in
  under 5%) are Master at Arms, Titan, Knight, Smith of Kitava, Warbringer,
  Witchhunter. Life 1 rows (Chaos Inoculation) are common on Stormweaver,
  Lich, Martial Artist, Disciple, Chayula. (1.0.0) [R-0044] [D]
- Highest median eHP: Martial Artist 60k, Witchhunter 45k, Knight 41k; lowest:
  Infernalist, Stormweaver, Oracle, Shaman around 14-15k. (1.0.0) [R-0044] [D]
- poe.ninja's `skills` list ranks utility skills (Engage, Sandblast, Shroud,
  Infernal Cry, Herald of Ash, Elemental Weakness) above damage skills; the
  `dps.skill` of listed rows is the damage skill. (1.0.0) [R-0044] [D]

## Claims: shared building blocks

- The Flame of Hope (bow) grants Level 12 Blazing Vortex and Avatar of Fire,
  adds fire damage, and spreads its Ignites. Blazing Vortex copies arrows,
  spears and bolts fired into it. It explains Blazing Vortex as a top skill
  on bow ascendancies (Deadeye, Chayula, Pathfinder, Ritualist, Tactician). (1.0.0) [R-0044, R-0045] [D][T][I]
- Greentusk (one-hand sword): Engage applies Parried while it is in the off
  hand; in the main hand all hits count as consuming Parried. Engage
  consuming Parried grants a Frenzy Charge. Eviscerate and Spiral Volley
  consume Frenzy Charges. Greentusk is on 95%+ of Master at Arms Eviscerate,
  Deadeye Spiral Volley and Assassin Eviscerate builds. (1.0.0) [R-0044, R-0045] [D][T]
- Exposure and curses for elemental builds: Elemental Weakness (-46 to -59%
  elemental res curse), Frost Bomb (30% then up to 50% Elemental Exposure),
  Oil Grenade (30% exposure, ignitable oil). Infiltrator runs Elemental
  Weakness 91% and Frost Bomb 73%. (1.0.0) [R-0044, R-0045] [D][T]
- Herald of Ash (overkill ignites) is the top herald on melee (Titan 94%
  spirit use, Smith of Kitava 90%). Infernal Cry converts physical to fire,
  empowers melee and makes enemies Combust on death. (1.0.0) [R-0044, R-0045] [D][T]

## Claims: archetypes

Each: share of its ascendancy; loop from game text; key supports and pieces.

- Master at Arms Engage/Eviscerate/Sandblast (Engage 81%, Eviscerate 79%,
  Sandblast 71% of MaA). Engage on Greentusk makes Frenzy Charges; Eviscerate
  spends them (3 strikes per charge, 480% more attack speed, teleporting,
  killing blows extend it); Sandblast builds Glory from attack hits and makes a
  10 s damaging disk; Infernal Cry 42%. Manifold Master adds a weapon set;
  Pit Fighter grants Blood of the Arena (life leech from Blood Loss) and
  Abundance lets leech overflow life. Dual two-handed swords 71% via Giant's
  Blood 91%. Median life 2.9k, no ES. (1.0.0) [R-0044, R-0045, R-0047] [D][T][I]
- Acolyte of Chayula Herald of Chayula melee (64%). Dual daggers 77%.
  Herald of Chayula makes attack hits inflict Decay and attack killing blows
  explode for chaos damage not based on weapon; supports Chaos Mastery,
  Magnified Area II, Execute III, Deadly Herald. Into the Breach (Waking
  Dream) spawns Flames of Chayula; Choice of Power makes them purple; Lucid
  Dreaming +50% remnant effect. Shroud 74% and Whirling Blades 71% (20
  impaling knives). Chaos Inoculation 44%, Chayula's Gift 38%. (1.0.0) [R-0044, R-0045, R-0047] [D][T]
- Acolyte of Chayula bow (Ice Shot 20%, Blazing Vortex 19%): Flame of Hope
  and Cadiro's Gambit (random special arrows), Snipe, Freezing Mark, Keeper
  of the Flame 60%. (1.0.0) [R-0044, R-0045] [D][T]
- Infiltrator Gas Arrow (59%; dps.skill for 71 of 100 rows). Flame of Hope
  100%. Gas Arrow converts all physical to fire and leaves a cloud that
  inflicts Necrotic Poison and blows up when hit by a Detonator; Blazing
  Vortex 99%. Elemental Armament II 99%, Heavy Projectiles II 95%, Fire
  Mastery 73%. Target: Cadigan's Forge gives Runic Ward from body armour
  defences; Remnants of Kalguur makes ward remnants; Cadigan's Masterwork
  (The Grand Heist) gives random runic modifiers including 15% gained as
  extra fire/cold/lightning; Expert Planning +1 cooldown use. Median ES 3k,
  eHP 16k (lowest of the big archetypes). (1.0.0) [R-0044, R-0045, R-0047] [D][T]
- Deadeye Ice Shot (75%; dps.skill for 72 of 100). Ice Shot fires 7 shards
  in a cone (projectile count cannot be modified); Freezing Mark makes a
  target easier to freeze and grants 30% of damage as extra cold when it
  freezes; Snipe consumes Freeze for a big explosion; Barrage 77%, Blazing
  Vortex 84%, Herald of Ice 99%. Supports Elemental Armament II, Ice Bite II,
  Rapid Attacks II, Fork. Point Blank 90%, Endless Munitions, Gathering Winds. (1.0.0) [R-0044, R-0045, R-0047] [D][T]
- Titan Sunder (70%). Slam fissure whose hits cause shockwaves; Sundered
  Armour on fully broken targets. Earthbreaker gives slams 35% surpassing
  chance to Aftershock; Hulking Form +50% small passive effect. Earthshatter
  86%, Herald of Ash 85%, Infernal Cry 74%. Supports Aftershock II, Fist of
  War III, Rapid Attacks II, Heft. Chernobog's Pillar 47%, Blood Magic 59%. (1.0.0) [R-0044, R-0045, R-0047] [D][T]
- Spirit Walker companions (Wild Protector 100%, Zekoa 79%). Wild Protector
  is a bear spirit that maims, leeches and intimidates; Zekoa is a unique
  tamed beast (The Natural Order). The Mórrigan's Balance gives companions
  60% of main-hand weapon damage, so they wear The Hammer of Faith (300-350%
  increased physical) 72% and Treefingers 88%. Supports Rapid Attacks II,
  Rage III, Feeding Frenzy II. (1.0.0) [R-0044, R-0045, R-0047] [D][T][I]
- Infernalist Ravenous Swarm minions (41%). Untargetable insect swarms that
  poison and break armour, plus Skeletal Storm Mage/Warrior/Cleric, Demon
  Magus, Pain Offering 86%; Bones of Ullr 86%. Beidat's Will and Beidat's
  Hand each reserve 33% life for spirit and ES per life: median 2.5k life and
  6.9k ES. (1.0.0) [R-0044, R-0045, R-0047] [D][T]
- Dark Consequences casters (Blood Mage 39%, Lich 44%, Infernalist 21%): the
  skill explodes a Witchtoad for chaos spell damage when Witchtoads leap at
  enemies; Doedre's Undoing support on 100%, with Spell Cascade, Imminent
  Doom, Efficiency II. Blood Mage version has the ladder's highest median
  listed DPS (1.7M). What summons the Witchtoads is not in the captured
  text. (1.0.0) [R-0044, R-0045] [D][T]
- Assassin Blade of Night (48%). Dual daggers; Shroud dashes into Stealth and
  leaves a blinding Shade; Blade of Night, Shadow Assault and Eclipse gain
  from Ambush/Stealth; Prospero's Blade lets you equip Prospero's Coins.
  (1.0.0) [R-0044, R-0045, R-0047] [D][T]
- Gemling Legionnaire crossbow (Rapid Shot 29%). Rapid Shot loads 100 heated
  bolts building Heat; Incendiary Shot consumes Heat for 100% more ignite
  magnitude; Oil Grenade covers enemies in ignitable oil with 30% exposure.
  Virtuous Barrier, Advanced Thaumaturgy (gem quality gives extra effects),
  Gem Studded. Median life 3.3k. (1.0.0) [R-0044, R-0045, R-0047] [D][T]
- Blood Mage Exsanguinate (49%). Screamcatcher 81% (+83-97% more spell
  damage, +3 physical spells, Eternal Screams on Pin, deals no elemental
  damage); Pin and Run anoint 34%. Sanguimancy (skills cost life) with Life
  Remnants, Vitality Siphon (20% spell leech), Grasping Wounds. (1.0.0) [R-0044, R-0045, R-0047] [D][T]
- Knight: Shield Wall 27%, Plague Harvester companion 36%, Raise Shield 18%.
  Summon Squire and War Banner near 100%, Bannerlord (Karui Standard), The
  Hallowed Monarch 98%, Astramentis, Geofri's Sanctuary, Aegis Aurora.
  Median eHP 47k (top among big archetypes); poe.ninja's listed DPS for
  Knight is low (median 5.9k). (1.0.0) [R-0044, R-0047] [D]
- Stormweaver staff casters (Firestorm 67%, Spark 55%, Snap 50%, Ice Nova
  33%): Cast on Elemental Ailment 94% and Mana Remnants 97%; Storm's
  Recollection, Refracted Infusion, Strike Twice, Shaper of Storms; Firestorm
  consumes elemental Infusions, Snap creates them from frozen/shocked/ignited
  enemies. Chaos Inoculation 56-71%. Call of the Brotherhood 61-78%. (1.0.0) [R-0044, R-0045] [D][T]
- Lich Essence Drain (55%): Atziri's Disdain 82%, Soulless Form, Eternal
  Life, Crystalline Phylactery; median ES 9.5k. (1.0.0) [R-0044] [D]
- Smaller but distinct: Shaman Sunder with Ancestral Warrior Totem 99% and
  The Hammer of Faith 90%; Smith of Kitava Shield Wall (Smith's Masterwork)
  and Infernal Step (Oro's Sacrifice 100%); Martial Artist Hollow Form (images
  using socketed melee attacks; median eHP 83k); Disciple of Varashta Ice
  Nova / Navira's Fracturing on chilled ground, CI, ES 9.3k. (1.0.0) [R-0044, R-0045] [D][T]

## Claims: tree and ceilings

- Heatmaps (passive allocation share per search) show each archetype's
  cluster: Master at Arms Battle Trance/Ricochet/Remorseless/Tempered
  Defences 79-91%; dex/int evasion-ES block (Flow Like Water, Mindful
  Awareness, Step Like Mist) on Chayula, Infiltrator, Deadeye, Assassin,
  Martial Artist; companion wheel (Bond of the ...) at 81-99% on Spirit
  Walker and Knight companion builds; Raw Power/Practiced Signs/Pure Energy
  on casters; Titan Split the Earth 97%. Tables: data/ladder/2026-12-20/tree/. (1.0.0) [R-0046] [D]
- Top-100-by-DPS per ascendancy: #10 values range from 14M (Chayula) and 10M
  (Master at Arms) down to 288k (Warbringer). Whole-ladder #1 DPS 29M
  (Eviscerate), #1 eHP 1.1M. (1.0.0) [R-0046] [D]
- Dark Consequences and Thunderous Impact are the #1-DPS skill on many
  ascendancies whose usage data does not centre on them; the owner (2026-12-20)
  says players game poe.ninja's calc for inflated numbers. (1.0.0) [R-0046] [D][I]

## Conflicts

- None between sources. Note: poe.ninja DPS for minion, wall and totem
  builds (Knight, Tactician, Ritualist) looks far lower than their ladder
  standing suggests; likely poe.ninja's DPS model, not weakness. [R-0044] [I]

## Gaps

- What creates the Witchtoads that trigger Dark Consequences (Doedre's
  Undoing text not captured).
- Main-tree notables per archetype: only 15 sample characters (R-0046); no
  whole-ladder node shares.
- Tactician, Ritualist, Pathfinder, Oracle and Witchhunter loops are listed
  in the data but not explained here.
