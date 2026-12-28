---
id: mechanics/ignited-ground
title: Ignited Ground sources
summary: Every 1.0 source of Ignited Ground (burning ground), how it ignites, what scales it, and what interacts with it.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0019, S-0219, S-0568, S-0609]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

Labels: **confirmed** = 1.0 game text or data says so [S-0019] [S-0219]; **likely** = follows from client data or rules, not tested in game (an in-game check is given under Open questions).


## The headline
- **Only 9 player sources exist**, and 7 of them are skills that make their own ground. Nothing gives a generic "your fire skills leave burning ground".
- **Passive tree and ascendancies: zero creators.** No node, keystone, ascendancy node (any class) or anoint creates Ignited Ground. Invoker makes Chilled and Shocked Ground, but has no fire version. No node lost burning ground in 1.0.
- **Item affixes: zero creators.** No rare affix, essence, desecrated, corrupted, rune, soul core, idol, jewel, flask, charm or tablet mod makes it. The only items are Birth of Fury and Beira's Anguish.
- **Birth of Fury changed in 1.0:** the old "Drop Ignited Ground while moving" line was removed (only old copies keep it). New copies grant the Flamewalker skill instead.

## How it works (confirmed, poe2db 1.0 glossary)
- Ignited Ground keeps inflicting Flammability on enemies standing on it and ignites them when it reaches 50%. It never rolls a random ignite chance.
- Default 4 s and 2 m radius unless the source says otherwise. It is one of the three Elemental Ground Surfaces (with Chilled and Shocked).
- Each source sets its own ignite base: "as though dealing X Fire damage" (a flat range by level, the creating hit, or a share of your max Life or Mana).
- Ignites from Ignited Ground do not Compound. Ground surfaces can spread ailments back to their inflicter.

## Skills that create it
| Source | Where from | 1.0 text (short) | Condition | Label |
|---|---|---|---|---|
| Explosive Spear | skill gem T1 | Frenzy-Charged explosion creates Ignited Ground, 2 m, 8 s, ignites "as though dealing the explosion's damage" | spend a Frenzy Charge | confirmed |
| Concussive Trap | skill gem T3 | since 1.0.1 it fires explosive projectiles from an ignited target, with the same Ignited Ground as the old cone of embers (1.5 m, 4 s), also where the target stands [S-0568] | trap hits an already ignited enemy | confirmed |
| Incinerate | skill gem T9 | "Consumes a Fire Infusion if possible to also create Ignited Ground", lasts 8 s | needs a Fire Infusion | confirmed |
| Ball Lightning | skill gem T11 | with a Fire Infusion, creates Ignited Ground every 0.35 s as it travels, 0.9 m, 4 s | needs a Fire Infusion | confirmed |
| Spear of Solaris | skill gem T13 (Glory) | skybeam pulses and creates expanding Ignited Ground, 2 m growing to 100% more radius | max Glory (from Freeze, Shock or Ignite) | confirmed |
| Walking Calamity | skill gem T13 (Bear form, Glory) | Large Meteor: "Ignited Ground duration is 5 seconds" | max Glory; Large Meteor only. Only a stat line says this, not the description | confirmed (stat line) |
| Burning Inscription | support gem T4 | when a Runic Inscription expires, triggers Ignited Ground igniting as though dealing 20% of your max Mana, 2 m, 4 s | skills that make Runic Inscriptions (curses, Bone Blast, Dominate, Profane Ritual, Repulsion) | confirmed |
| Flamewalker | skill from Birth of Fury (new in 1.0) | persistent buff: "Drops Ignited Ground while moving, which lasts 6 seconds"; ignites can Spread; level 9 ignites as though dealing 206-309 Fire | while moving | confirmed |

## Items that create it
| Source | Slot | 1.0 text (short) | Condition | Label |
|---|---|---|---|---|
| Birth of Fury | boots | grants Level 9 Flamewalker (above) | none | confirmed |
| Beira's Anguish | charm (Dousing Charm, lvl 32) | "Creates Ignited Ground for 4 seconds when used", igniting as though dealing 500% of your max Life | charm is used when you become Ignited | confirmed |
| Birth of Fury, old copies | boots | "Drop Ignited Ground while moving, which lasts 8 seconds", 10% of max Life | pre-1.0 copies only; removed in 1.0.0 | confirmed (legacy) |

## Indirect: makes burning ground but is not an Ignited Ground source
| Source | What happens | Label |
|---|---|---|
| Oil Grenade, Oil Barrage (T9) | Oil Ground catches fire when touched by Ignited Ground, an ignited enemy or a Detonator. Burning oil adds 150% (Grenade) / 100% (Barrage) of the attack's fire damage as unscalable ignite damage and keeps its Exposure. The game data links burning oil to the ignited_ground buff | confirmed. The glossary calls it "Oil Ground that has been Ignited", a separate surface; treat it as burning oil, not Ignited Ground (likely) [S-0219] |
| Flame Breath (Wyvern, T13) | "Immolation radius is 2 metres" is its secondary hit area; it ignites by hits (200% more Flammability, 60% less ignite magnitude, compounding). No text or stat mentions Ignited Ground | not a source (likely) [S-0219] |
| Flame Wall | ignites everything in its area, but it is a wall, not a ground surface, and the ground supports can't support it | confirmed (not a source) |

Checked and found no Ignited Ground in 1.0: Fireball, Firestorm, Flameblast, Solar Orb, Living Bomb, Ember Fusillade, Infernal Cry, Magma Barrier, Volcano, Volcanic Fissure, Molten Blast, Rolling Magma, Forge Hammer, Fury of the Mountain, Explosive Grenade, Fire Trap, Xoph's Pyre, Infernal Step, Spirit of Ngamahu, Searing Flame, Ignite, Fan the Flames, Eternal Flame, Wildfire, Fire Exposure, Consecrate, Holy Descent, Sigil of Power, Hammer of the Gods.

## Map and monster sources (hurt you)
| Source | Text | Label |
|---|---|---|
| Waystone suffix "of Flames" (4 tiers) | "Area has patches of Ignited Ground", 4/5/6/7 patches per 100 tiles; also 15% more Waystones, monsters 15% more effectiveness | confirmed |
| Monster mod "Burning Ground on Death" ("Heated") | client display text links it to the Ignited Ground keyword | confirmed [S-0219] |
| Monster mod "Trail of Fire" ("of Flames") | client display text "[IgnitedGround\|Trail of Fire]"; FlameWalkerDaemon, twin of the Shocked Ground trail | confirmed [S-0219] |
| Strongbox monsters | trail and on-death variants of the two mods above | confirmed name |
| Expedition "Volcanic Rune" | "Ignited Ground Trails" | confirmed |
Defence: Birth of Fury says "Flammability cannot be inflicted on you". Ground ignites only at 50% Flammability, so the wearer cannot be ignited by Ignited Ground (likely) [S-0219]. The Flamewalker anoint gives 40% reduced ignite magnitude on you.
Damage to players: the waystone mod's hidden value (2000/4000/6000/6000 "ground fire damage per 10 seconds" for tiers 1-4) feeds the ignite; the Ignited Ground debuff itself has no damage stat (unlike the Sanctum "Burning Ground"), so it does not burn directly. Ignite immunity makes it harmless (likely) [S-0219].

## What scales it
| Stat or source | Effect | Label |
|---|---|---|
| Persistent Ground I/II (T2/T5), Lasting Ground | 50% increased ground surface duration; II also "cannot be destroyed except by expiring". Supports every creator above (Flamewalker included) | confirmed. Persistent Ground III "can no longer be obtained" in 1.0; Lasting Ground's drop source is unknown |
| Encroaching Ground (T2) | 10% more radius per second, up to 50% (1.0; was 20% up to 100%) | confirmed |
| Area of effect, Coagulation notable (anointable) | "20% more Area of Effect of Ground Surfaces you create"; Ignited Ground is an Elemental Ground Surface | confirmed [S-0219] |
| Ignite magnitude, ignite duration, faster ignite | scale the ignite the ground applies (ground ignites "as if" by a hit) | likely [S-0219] |
| Fire damage and generic damage | scale the "as though dealing" base: Flamewalker's base is secondary (scalable) damage; Burning Inscription and Beira's Anguish carry no "unscalable" tag (only Oil's bonus does) | likely for skill grounds; Beira's Anguish and Burning Inscription best-evidenced, see Open questions [S-0219] |
| Chance to ignite / Flammability magnitude (Ignite support) | ground reaches 50% Flammability sooner, so ignites faster | confirmed rule [S-0219] |
| Crit | skill grounds with their own crit chance (Ball Lightning 7%) can roll crits on the fake hit (data + PoB); item grounds list no crit chance | best-evidenced, see Open questions [S-0219] |
| "Effect of ground surfaces" | no such stat for Ignited Ground (only Consecrated and Jagged have one) | confirmed absence |

## What interacts with it
| Source | Interaction | Label |
|---|---|---|
| Flamewalker notable (anoint) | "Gain 15% of Damage as Extra Fire Damage while on Ignited Ground"; 40% reduced ignite magnitude on you | confirmed |
| Desert's Scorn (anoint only) | enemies on Ignited Ground take 25% increased Cold Damage (on Chilled Ground, 25% increased Fire) | confirmed |
| Berek's Respite (ring) | wind skills always count as boosted by Ignited Ground | confirmed |
| The Taming (ring) | 25-50% chance each to count as boosted by Ignited, Shocked and Chilled Ground (1.0 nerf from always) | confirmed |
| Tornado, Twister, Cyclone, Arctic Cyclone (Shiversting), Perfect Squall (Windripper), Eye of Winter, Lundara's Gale | take on the ground's element: about 50% of damage gained as fire; Tornado and Cyclone also apply the ground's debuff | confirmed. 1.0: wind skills can hold all three elements at once |
| Whirling Slash, Whirlwind Lance | "Elemental Whirlwinds" gain 50% as the matching type | confirmed; both carry the skill type InteractsWithElementalGround, so ground is what makes them elemental (likely) [S-0219] |
| Catalysing Elements support (T5) | triggers a fire Catalysing Discharge when the skill is boosted by allied Ignited Ground (0.5 s cooldown). In game (1.0.1): each Lundara's Gale twister can set it off, all elements share the one cooldown, and Berek's rings count as ground. Each discharge sits on the Tornado (about 2 m), never on the twisters, so it doesn't help Gale's clear [S-0609] | confirmed |
| Bloodmark amulet suffix "of Blood" (Bloodvial of Sevira, Conquerors league craft) | "Skills which can be boosted by Elemental Ground Surfaces can also be Boosted by Blood Ground" | confirmed |
| Oil skills | Ignited Ground lights Oil Ground (see above) | confirmed |

## Path of Building gaps (0.27)
PoB does not model the 50% Flammability threshold, Persistent or Lasting Ground duration, Beira's Anguish, or the Berek's Respite and The Taming lines. The "on Ignited Ground" config option exists and the Flamewalker notable parses.

## Open questions
None open.
- Lasting Ground: no crafting type or tier in 1.0 data, the same as Persistent Ground III ("can no longer be obtained"); treat it as unobtainable (likely) [S-0219].
- Zalatl's Ire has no modifiers in the 1.0 client tables or on poe2db (it can drop since 1.0.1 [S-0568]); Requiem is a cold crossbow skill. Neither is a known source [S-0219].
- In-game check (players): run an "of Flames" waystone with ignite immunity (a Dousing Charm active, or any "cannot be Ignited" source); standing on a patch should deal no damage. Without it you take only an ignite, after a short Flammability build-up.
- In-game check (scaling): with Burning Inscription or Beira's Anguish, read the ignite DPS on a dummy, add 100% increased fire damage, and read it again. Higher = damage mods scale the base; equal = they don't.
- In-game check (crits): with Ball Lightning infused, stack critical damage bonus and compare the ground ignite DPS on a dummy over several ignites; some ignites much larger than the rest = ground ignites crit.
