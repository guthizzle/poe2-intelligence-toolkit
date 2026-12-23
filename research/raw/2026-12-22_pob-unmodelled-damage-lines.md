---
id: R-0352
title: Damage-relevant lines PoB 0.27 does not parse, Oracle-only hidden nodes, and an Oracle Falling Thunder check
summary: 85 trigger/repeat/more-damage lines PoB leaves unparsed (Lioneye's +2 repeats, visages, Apparition); Oracle-only nodes.
source_type: pob-data
source_url: pob:fe64d19f4060:src/Data/ModCache.lua, src/TreeData/1_0/tree.lua, src/Data/Misc.lua; data/uniques; poe.ninja Deadeye Ice Shot sort=dps
retrieved: 2026-12-22
game_version: 1.0.0
captured_by: thread "Invent powerful builds nobody plays" (Claude)
---

## Capture

### Method

ModCache.lua entries whose parse leaves an unparsed remainder (second field
not nil), filtered for repeat / trigger / copy / echo / double / "more
damage" wording, then matched to tree node stats and unique mods. A line on
this list is ignored, or only partly counted, by PoB's DPS.

### Lines PoB does not (fully) count, by source

- T:Avalanche* | Tempests destroyed by Projectiles Trigger Icy Slam under enemies within their radius
- T:Avatar of Evolution* | Double Adaptation Effect
- T:Blade Catcher | Defend with 200% of Armour against Critical Hits
- T:Careful Planning | Traps Triggered by breaking Stealth grant bonuses to the skills they Trigger based on order Triggered:
- T:Chance for Branching Fissures | 12% Surpassing Chance for Fissures to Branch an additional time
- T:Corrupted Lifeforce* | 15% more Damage against Enemies affected by Blood Boils
- T:Coursing Energy | Lightning Damage from Hits against enemies on Shocked Ground Contributes to Electrocution Buildup
- T:Crashing Wave | 10% increased Critical Hit Chance against targets that are on Low Life
- T:Crippling Toxins | 25% chance for Attacks to Maim on Hit against Poisoned Enemies
- T:Damage | 20% increased damage against Demons
- T:Damage | 20% increased damage against Undead enemies
- T:Deadly Current* | Brinerot Arc Chains an additional time
- T:Devastating Devices | Traps Triggered by breaking Stealth gain bonuses based on order Triggered:
- T:Echoing Pulse | Echoed Spells have 25% increased Area of Effect
- T:Elemental Surge* | When you Consume a Charge, Trigger Elemental Surge to gain 1 Cold Surge
- T:Elemental Surge* | When you Consume a Charge, Trigger Elemental Surge to gain 1 Fire Surge
- T:Elemental Surge* | When you Consume a Charge, Trigger Elemental Surge to gain 1 Lightning Surge
- T:Empowering Remnants | 15% chance for Remnants you create to grant their effects twice
- T:Eye for Trouble | 30% increased Damage against High Alert Enemies
- T:Finish the Job | 25% increased Critical Damage Bonus against High Alert Enemies
- T:Gain Maximum Frenzy Charges on Gaining Frenzy Charge | 2% chance that if you would gain Frenzy Charges, you instead gain up to your maximum number of Frenzy Charges
- T:Gain Maximum Power Charges on Gaining Power Charge | your maximum number of Power Charges
- T:Heartstopper | Take 50% more Damage over Time if you haven't started taking Damage over Time in the past second
- T:Heat Mirage* | Consuming Redblade-Forged causes a Forged Mirage to Echo the Strike
- T:Hoarfrost | Fragment Skills fire 3 additional Projectiles if no Fragments have been triggered Recently
- T:Hunter | 50% increased Immobilisation buildup against Constructs
- T:Hunter | 50% increased damage against Demons
- T:Hunter | 50% increased damage against Undead enemies
- T:Hunting Companion | Culling Strike against Beasts while your Companion is in your Presence
- T:Immobilisation Buildup | 10% increased Immobilisation buildup against Constructs
- T:Impenetrable Shell | Defend with 150% of Armour against Hits from Enemies that are further than 6m away
- T:Infused Edge | Recover 2% of maximum Mana on kill against enemies affected by Necrotic Poison
- T:Infused Limits | +1 to maximum number of Elemental Infusions
- T:Leave No Trace* | Skills detonated by Detonators deal 20% more Damage
- T:Lightning Strikes* | Conduit of the Stormy Seas also Triggers Brinerot Arc when you use a Strike within its radius
- T:Maim Chance | 5% chance for Attacks to Maim on Hit against Bleeding Enemies
- T:Mind Phylacteries* | Can instead consume 20% of maximum Mana to trigger Charms with insufficient charges
- T:Myriad Flurry* | Tempests no longer copy Projectiles
- T:Mystic Avalanche | Final Echo of Cascadable Spells also Cascades to either side of the targeted Area along a random axis
- T:Necromantic Ward | 30% increased damage against Undead enemies
- T:No Mercy* | Deal up to 40% more Damage to Enemies based on their missing Concentration
- T:Non Lethal | 10% chance for Attacks to Maim on Hit against Bleeding Enemies
- T:Now and Again* | Cascadable Spells have 20% chance to Echo
- T:Now and Again* | Repeatable Spells have 20% chance to Repeat an additional time
- T:Perforation | 20% chance for Bleeding to be Aggravated when Inflicted against Enemies on Jagged Ground
- T:Predatory Instinct* | Reveal Weaknesses against Rare and Unique enemies
- T:Price of Power* | Damaging Spells consume a Power Charge if able to trigger Abyssal Apparition
- T:Primal Bounty* | Expend an Owl Feather when you Dodge to trigger Primal Bounty
- T:Prize of the Hunt | 10% chance that if you would gain Frenzy Charges, you instead gain up to your maximum number of Frenzy Charges
- T:Projectile Bulwark | Defend with 120% of Armour against Projectile Attacks
- T:Ritual Cadence | Invocation Skills cannot gain Energy while Triggering Spells
- T:Ritual Cadence | Invocation Skills instead Trigger Spells every 2 seconds
- T:Ruination | 30% Surpassing Chance for Fissures to Branch an additional time
- T:Sand in the Eyes | Blind you inflict with Hits against Enemies is also applied to You
- T:Sharpened Storm | Dagger Skills have 20% chance to double number of Projectiles fired
- T:Specialty Sapper | Electrocute you inflict with Hazards can be Consumed an additional time
- T:Specialty Sapper | Freeze you inflict with Hazards can be Consumed an additional time
- T:Spirit of Daresso | Sword Skills used from Ready Stance have 20% chance to be Echoed
- T:Target: The Lord's Labyrinth* | Trigger Dart Traps when one of your Hazards detonate
- T:Tawhoa's Overgrowth | Fissures Branch an additional time
- T:The Catha's Guidance* | Stags deal 20% more damage per leap
- T:Vivid Stampede* | Expend all Vivid Wisps to trigger Vivid Stampede when you Attack
- T:Weapon Mastery: Bombardment* | Repeatable Attacks have 20% chance to Repeat an additional time
- T:Weapon Mastery: Conviction* | Final Strikes can be performed twice in succession
- T:Whoever Pays Best* | Skills can store up to double their maximum Glory
- T:Zealous Inquisition* | Chance is doubled against Undead and Demons
- U:amulet | When you cast a Spell, set a Mana Flask with greater than 50% of maximum Charges remaining to 50% That Spell deals 2% more Chaos Damage over Time per Flask Charge removed this way
- U:belt | Trigger Geyser Skill when you use a Flask
- U:boots | Skills which leap into the air Trigger Thunderous Impact when you land
- U:gloves | On-Kill Effects happen twice
- U:helmet | Thorns can Retaliate against all Hits
- U:helmet | Trigger Curtain Call when your Marks Activate
- U:offhand | Enemies in your Presence have double Power
- U:offhand | Parried enemies take more Spell Damage instead of more Attack Damage
- U:offhand | Stun Threshold is Doubled while Blocking
- U:weapon | Copy a random Modifier from each enemy in your Presence when you Shapeshift to an Animal form Modifiers gained this way are lost after 30 seconds or when you next Shapeshift
- U:weapon | Energy Generation is doubled
- U:weapon | Hits with this Weapon have 5% chance to Trigger Molten Shower per 25 Strength
- U:weapon | Repeatable Attacks with this Bow Repeat +2 times if no enemies are in your Presence
- U:weapon | Trigger Anchor Drop Skill when you Heavy Stun Rare and Unique Enemies
- U:weapon | Trigger Blood Moon Crystals on Hitting a Bleeding and Frozen target
- U:weapon | Trigger Eternal Screams when you Pin a target
- U:weapon | Trigger Raise Husk if a Minion is killed this way
- U:weapon | Trigger Suspend in Time on casting a Spell
- U:weapon | When you Consume a Charge Trigger Chaotic Surge to gain 2 Chaos Surges

(T: = passive node, * = ascendancy node, U: = unique slot. Uniques named
for the lines used below: "Repeatable Attacks with this Bow Repeat +2 times if
no enemies are in your Presence" = **Lioneye's Glare** (Heavy Bow, level 61);
"Energy Generation is doubled" = Seeing Stars (mace); "On-Kill Effects happen
twice" = Killjoy (gloves).)

Also partly parsed: "Damage Penetrates 20% Elemental Resistances for each
time you've used a Skill that Requires Glory in the past 6 seconds" (Oracle
node Call Upon the Deep) is read as a flat 20%; Prize of the Hunt is read as
"10% FlaskCharges". Moment of Vulnerability's "+98% of damage dealt to
temporal visages is also dealt to the original targets" has no ModCache entry.

### Presence

`base_presence_radius` = 40 (4.0 m, Misc.lua); poe2db keyword: "By default
this has a 4 metre radius".

### Oracle-only nodes (unlockConstraint ascendancy="Oracle", revealed by The Unseen Path)

Notables include: Call Upon the Deep (above), Prize of the Hunt / Gift of the
Plains / Strength of the Deep (10% chance to fill Frenzy / Power / Endurance
to maximum), Power of the Storm (50% increased damage if you've triggered a
skill recently), Cower Before the First Ones (30% increased damage of every
type), Calculated Hunter (50% increased Critical Damage Bonus against
Uniques, 5% reduced skill speed), Relinquish Your Life (21% of damage as
extra chaos, 53% increased life cost), Exhaust All Power (Archon buffs),
Unquenchable Iron (18% of physical as extra lightning), Night's Bite (spells
12% as extra chaos), Corruption Endures (7% chance to avoid death from hits),
Deadly Thorns (35% increased physical), Everlasting Bloom (30% skill effect
duration). Ladder: Cower Before the First Ones is on 59% of Oracles.

### Oracle Falling Thunder check (headless PoB, workspace file "Falling Thunder Invoker - dev.xml", first loadout)

| Variant | Full DPS | eHP |
|---|---|---|
| As built (Invoker) | 20.6M | 22.9k |
| Ascendancy nodes removed | 11.5M | 18.2k |
| Removed + custom "Inevitable Critical Hits" (Forced Outcome) | 11.5M | 18.2k (crit already 100%) |

### Ladder use of Lioneye's Glare (2026-12-20 snapshot, R-0044)

Amazon Ice Shot (165 characters): Lioneye's Glare 57%. Deadeye Ice Shot
(5,531 characters): not in its top-10 uniques. Live poe.ninja 2026-12-22,
Deadeye Ice Shot sorted by DPS: #1 2.1M, #10 1.0M (poe.ninja's calc).

### Lioneye's Glare vs a rare bow (headless PoB, ladder sample deadeye-ice-shot, R-0046)

Ice Shot as main skill: rare Warmonger Bow 322k; swapped for Lioneye's Glare
at top rolls (240% phys, +500 accuracy) 92k, because the rare has added
physical damage and +projectile skill levels. PoB ignores the +2 repeats, so
in game the Lioneye's version is at most about 3 x 92k = 275k on this build.

## Capture notes

The keyword filter is a heuristic; lines without those words were not
reviewed. Unique matching used data/uniques by-slot pages, so U: shows a
slot, not a name.
