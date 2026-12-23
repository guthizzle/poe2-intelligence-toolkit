---
id: S-0031
title: Crafting currency, omens, essences, corruption and benches, 1.0
summary: What each 1.0 crafting currency, omen, essence, corruption tool, desecration bone and forgemark does, and 1.0 changes.
domain: crafting
from: [R-0051, R-0061, R-0062]
game_version: 1.0.0
status: curated
---

Item text = game client text (poe2db item lines). Wiki = poe2db community text, mixed age.

## Claims: rarity and modifier currency (item text, 1.0.0) [R-0061]

- Transmutation: Normal to Magic with 1 mod. Augmentation: adds a mod to a Magic item.
  Greater / Perfect versions of both have Minimum Modifier Level 44 / 70.
- Regal: Magic to Rare, +1 mod. Exalted: adds a mod to a Rare. Chaos: removes a random mod and
  adds a random mod (Rare). Greater / Perfect versions of these three: Minimum Modifier Level 35 / 50.
- Alchemy: Normal or Magic to Rare with 4 random mods. Chance: Normal to Unique or destroys it.
- Annulment: removes a random mod. Divine: rerolls numeric values. Mirror: makes a Mirrored copy.
  Hinekora's Lock: foresee the next currency's result; any change to the item removes it.
- Fracturing Orb: fractures (locks) a random mod on a Rare with at least 4 Fracturable mods.
  Fractured mods can't be removed or altered; Desecrated mods can't be fractured. [R-0062]
- Quality: Whetstone (martial weapon), Etcher (wand, staff, sceptre), Armourer's Scrap (armour),
  Glassblower's Bauble (flask), Gemcutter's Prism (skill gem). Catalysts (Breach) add quality that
  boosts one mod type on rings and amulets, or on jewels (Refined), and replace other quality types.
- Sockets: Artificer's Orb adds an Augment socket to a martial weapon, wand, staff or armour.
  Jeweller's Orbs set a skill gem to 3 / 4 / 5 support sockets (Lesser / Greater / Perfect).
- Augments (runes, soul cores, idols) can be replaced by other augments but not removed by normal
  means; Orb of Extraction destroys an item and returns its non-socket-bound augments. [R-0061] [R-0062]
- Sanctify (Omen of Sanctification + Divine on a Rare): multiplies each mod's values by 78-122%;
  a Sanctified item can't be crafted further. [R-0061] [R-0062]

## Claims: omens (item text unless noted) [R-0061]

- Omens act on the next matching currency while in your inventory. Crafting omens: Whittling
  (Chaos removes lowest-level mod), Sinistral / Dextral Erasure (Chaos removes only prefix /
  suffix), Sinistral / Dextral Alchemy (max prefixes / suffixes), Sinistral / Dextral Coronation
  (Regal adds only prefix / suffix), Homogenising Coronation / Exaltation (same type as an existing
  mod), Greater / Sinistral / Dextral Exaltation (two mods / prefix only / suffix only), Greater /
  Sinistral / Dextral Annulment (two mods / prefix / suffix), Catalysing Exaltation (consumes
  catalyst quality to favour that mod type), Corruption (Vaal Orb always changes the item),
  Blessed (Divine rerolls only implicits), Sanctification, Chance (Chance Orb doesn't destroy),
  the Ancients (Chance gives a random unique of the class), Sinistral / Dextral Crystallisation
  (Alloy, Perfect or Corrupted Essence removes only prefix / suffix), Light (Annulment removes only
  Desecrated mods), Abyssal Echoes (reroll revealed desecrated options once), Sovereign / Liege /
  Blackblooded (desecration guarantees an Ulaman / Amanamu / Kurgal mod on weapons or jewellery),
  Putrefaction (desecration replaces all mods with up to 6 unrevealed mods and corrupts), Sinistral
  / Dextral Necromancy (desecration adds only prefix / suffix).
- 1.0: Omen of Chaotic Rarity, Quantity, Monsters and Effectiveness (waystone Chaos omens) are no
  longer obtainable. Amanamu's Void Omens now only have a chance to drop; Abyssal Omens scale with
  quantity but have a lower base chance. (1.0.0) [R-0051]
- The Queen's Ritual has 10 additional Omens in its first set of Favours (Mysterious Rites atlas
  node). Chests at the end of Abyssal Depths can rarely drop exclusive Omens. (wiki) [R-0061]

## Claims: essences [R-0061]

- Lesser, normal and Greater essences upgrade Magic to Rare adding one guaranteed mod; Perfect and
  special essences (Hysteria, Delirium, Horror, Insanity, Abyss, Breach) and Alloys remove a random
  mod from a Rare and add a guaranteed mod. The mod depends on essence tier and item type. (item text)
- Essence of the Breach adds +20% maximum quality to jewellery as a Fractured mod (1.0 change). [R-0051]
- Vaal Orb on an imprisoned essence monster can add an essence, reroll them to one type, upgrade
  to Greater, or turn Greater into Corrupted essences. (wiki) [R-0061]
- Forgemaster's Bench "Three to One" turns 3 of an essence tier into 1 of the next (also runes,
  Liquid Emotions, waystone tiers). (poe2db bench data) [R-0061]
- 1.0: Doryani's Archaic Corruption atlas option adds a 13% chance when corrupting essences to
  corrupt them an additional time. (1.0.0) [R-0051]
- Per-base essence outcomes: D-item-mods `essences.md`.

## Claims: corruption [R-0061] [R-0062]

- Vaal Orb corrupts and modifies unpredictably. Corrupted items can't be crafted by most methods;
  no penalty to use them. (item text, keyword)
- Outcomes (wiki): no change; reroll up to half the explicit mods (uniques: 0.78x-1.22x magnitude
  instead); add a red Vaal (corruption) enchantment; add a socket to martial weapons and armour past
  the limit. Gems: level +/-1, socket +/-1. Waystone T15 corrupted can become T16, the only source.
- Post-corruption tools (item text): Architect's Orb (corrupted equipment or jewel, may destroy),
  Crystallised Corruption (gem), Core Destabiliser (soul core), Ancient Infuser (tablet), Vaal
  Cultivation Orb (Vaal uniques), four Orbs of Sacrifice (upgrade a Rare's corruption enchantment,
  remove a random mod), Vaal infusers (quality up to +10% over max, may corrupt).
- 1.0: Headhunter can roll a special corruption enchantment; Strugglescream can corrupt into a
  Rare; Vaal Cultivation pool edited. (1.0.0) [R-0051]

## Claims: desecration, forgemarks, other [R-0061] [R-0062] [R-0051]

- Desecration (Abyss bones) adds an Unrevealed Desecrated mod, removing a random mod if full;
  reveal at the Well of Souls; an item with Desecrated mods can't be desecrated again. Gnawed bones:
  max item level 64; Ancient: minimum modifier level 40. Preserved Cranium (jewel, "Unstable
  Desecration" risks destruction), Preserved Vertebrae (waystone).
- Conquerors league: castle treasuries give forgemark materials: Iron (weapon/quiver), Hide
  (armour/belt), Gold (amulet/ring), Bloodstone (jewel) put a Forgemark / Greater / Perfect
  Forgemark in place of a chosen mod; Sanguar Resin / Thread mark a mod to upgrade its tier at the
  bench; Bloodvials put a Bloodmark in place of a chosen suffix. Notes: "replacing unwanted
  modifiers with random fractured modifiers which are then locked onto the item".
- 1.0: Reforging Bench renamed Forgemaster's Bench. Fluxes now transform one random resistance mod
  and can't create duplicates. Fracturing Orb needs 4 Fracturable mods. Staff/wand/focus spell
  level mods are now prefixes and capped lower (+4 / +3 / +1 all spells). (1.0.0) [R-0051]
- Recombinator: disabled and Omen of Recombination removed (wiki, beside a Runes of Aldur note);
  1.0 notes don't mention it; poe2db counts no PoE2 Recombinator object. [R-0061] [R-0051]

## Conflicts

- Crafting wiki says Dextral Coronation adds "a prefix"; item text says "only suffix modifiers".
  Item text wins (wiki typo). [R-0061]

## Gaps

- Drop sources and rates of each currency; how many augment sockets each base allows; how the
  forgemark tier is picked; corruption outcome weights; whether Recombinator returns later.
