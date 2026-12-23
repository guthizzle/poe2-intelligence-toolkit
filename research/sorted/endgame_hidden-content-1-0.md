---
id: S-0017
title: Other hidden 1.0 content - reaction-line method, Risen Flesh, Mageblood legacy, Act 5 mechanisms, open flags
summary: Lesser 1.0 secrets and leads: Misc reaction lines as a finder, Blood Mage Risen Flesh, Mageblood legacy, Act 5/6, flags.
domain: endgame
from: [R-0030, R-0031, R-0032, R-0033, R-0034, R-0037, R-0280, R-0282, R-0283, R-0284, R-0500, R-0501, R-0530, R-0531, R-0532, R-0533, R-0534, R-0535]
game_version: 1.0.0
status: curated
---

Labels: [CONFIRMED] = shown by a cited client row or file (not an in-game test); [COMMUNITY] = web
report; [INFERENCE] = reasoning. The harness has no campaign domain, so campaign leads sit here.

## Claims

### Reaction lines as a discovery method

- 20 new events `Misc_01`..`Misc_20` (CharacterAudioEvents 1781-1800) plus rows 1779/1780 give every
  class a line for a hidden action. Flagged events fire when the server sets a QuestFlag; unflagged
  ones are fired by server script. No client file sets them. (1.0.0) [R-0031, R-0032]
- Mapped so far: Misc_06/07 exchanges 2/3; Misc_11-13 exchange 4; Misc_14 Soulflame; Misc_15-20
  Kalandra chain; 1779/1780 Martyr. Unmapped: Misc_01-03, 05, 08, 09/10. Misc_04 likely Mageblood.
  (1.0.0) [R-0032]

### Blood Mage "[DNT] Risen Flesh"

- PassiveSkills 6879 "[DNT] Risen Flesh" (no stats) and 6869 Minion Damage carry flag 6358
  `BloodMinionsUnlocked`; new in 1.0; absent from GGG's tree export (PoB 1.0). Four "[DNT] Summon
  Bloodbound" gems have no granter; Bloodbound is the Sanguar/Sevira faction. (1.0.0) [R-0030]
- Inference (`confidence: unverified`): meant to unlock Bloodbound minions; probably not live in 1.0.0.

Chain: 1. Play Blood Mage [R-0030] [CONFIRMED]. 2. Something server-side (likely a Sanguar/Sevira
encounter) sets `BloodMinionsUnlocked` [R-0030] [INFERENCE] unverified. 3. Two hidden nodes appear
[R-0030] [INFERENCE] unverified, low.

### Mageblood "added to its legacy" (Misc_04)

- New mod `ConquerorsBeltMagebloodLegacy1` "of Blood" is in Mageblood's own MagesLegacy family,
  belt-only, in the Conquerors reforge domain, tagged `conquerors_vampire_mod`. Bloodvial of Sevira
  applies a Bloodmark in place of a chosen suffix on an Amulet or Belt; the Reforging Bench turns it
  into a mod. (1.0.0) [R-0030]
- Misc_04: "My belt... I've added to its legacy." (Shadow: "added a Perandus"). (1.0.0) [R-0032]

Chain: 1. Own Mageblood [R-0030] [CONFIRMED] item. 2. Get a Bloodvial of Sevira (Conquerors
currency) [R-0030] [CONFIRMED] item. 3. Apply it to Mageblood, choose a suffix [R-0030] [CONFIRMED]
currency text; [INFERENCE] unique allowed, likely. 4. Reforge at the Conquerors Reforging Bench
[R-0030] [CONFIRMED] bench strings; likely. 5. Gain a fifth "Legacy of X"; Misc_04 fires [R-0030,
R-0032] [INFERENCE] likely.

### Unmapped Misc events (leads only)

- Misc_01-03 ("Bandit Lord's Band" flags): ring glimmers on gold pickup, "grows heavy... changed"
  after gold gambling, "coursed with energy" on finishing an area. The ring itself is not in the
  client (PoE1 has The Bandit Lord's Band, a gold-find ring). (1.0.0) [R-0030, R-0032]
  Chain: equip ring -> pick up gold -> gamble gold (Obscurities vendor, inference) -> finish the area
  [R-0032] [INFERENCE] unverified; item unknown.
- Misc_08 `FieryAbsolutionAcquiredAudio`: "Behold! I bear your weapon against you!". Best candidate:
  the Arbiter of Ash's blade (`sword_visible`, corpse-sheathed Hollow Knight blade "set by the boss
  when it emerges"). (1.0.0) [R-0031, R-0032] [INFERENCE] unverified, low.
- Misc_09/10: "A sword just fell from the shield..." / "Not a bad piece...". No client clue. [R-0032]
- Misc_05: "The tree lives! ... it serves me now" (Shadow: "That twig"). No client clue. [R-0032]

### Flags with no visible owner

- 7158 `Hinekora_SecretSeen`, 6651 `CorruptionNobleCemeteryUniqueTaken` (a unique taken in the
  Conquerors Crimson Cemetery; no gift row), 5763 `Act5OldMapDeviceActivated`, 6073
  `Act5EstatesOfTheHighTemplarReturnedFromMap`, 6921-6925 `AssassinCoinQuestShade1-5` (no rows).
  (1.0.0) [R-0030]
- 6500 `SacrificedForSkillPoint` is resolved: it is the Martyr event (S-0016). [R-0032]

### Act 5 and Act 6 mechanisms (pinned on the map, mechanism concealed)

- Eternal Pantheon: altar "Switch" (4 s) moves the secret Sin entrance ("Dark Descent" pin); Ring of
  Statues puzzle (flags Seen/Complete/Incorrect); Kitava shrine. (1.0.0) [R-0030, R-0031]
  Community: each click flips the statue and its two neighbours; three adjacent lowered, then click
  the middle one for gold and an item (same page says no confirmed solution). [R-0033]
- Undercroft bookshelf "Secret Panel" opens the Den of Pleasure. Cisterns: waterfall secret entrances,
  two hidden smugglers' stash rooms, a Rafe-only button. Noble Terraces: Alchemy, Chance and Regal
  bells. (1.0.0) [R-0030, R-0031]
- Estate of the High Templar "Hidden Room" (pin 710): community says click the bust beside the golden
  wardrobe upstairs; it holds a map device the client marks "inoperative for now". Dead end today.
  (1.0.0) [R-0031, R-0033]
- Act 6 Asala's Dream "Serene Interloper": free Kaladi at the waterfall; she gives one unique ("Take
  Gift", once, flag 5877). (1.0.0) [R-0030, R-0031, R-0033, R-0034]
- Qimah boons: seven new static rewards; boons 1-6 are small buffs, boon 7 trades them all for +5%
  experience. Owner (likely the Qimah djinn) and location unknown. (1.0.0) [R-0030]
- Breach endgame: quest text "Explore the hidden path beyond the Genesis Tree"; session flags for a
  secret door, the Mysterious Acolyte and Ailith. Shown in the quest tracker. (1.0.0) [R-0030]

### Uniques with odd sources

- Gold price 0: Echo of Kalandra, Zalatl's Ire (no client mods), Graveturn Bell, Silver Wolves
  Heirloom, Gatecrasher. Eye of the Dreamer has no stash row or price. (1.0.0) [R-0030]
- Trade 2026-12-14: all 0 listings except Gatecrasher (not searched); Sable Edge has 12 listings, all
  sampled ilvl 82, on Covetous Blade. (1.0.0) [R-0037]
- Covetous Blade, Cursed Blade and Primordial Blade (ItemConditions 27-29) are new conditions used by
  no client inventory. Inference (`confidence: unverified`): the bases of Sable Edge, Makoto and Echo
  of Kalandra are checked by server-side recipes or rewards; a uniform ilvl 82 on Sable Edge suggests a
  fixed-level source, not random drops. (1.0.0) [R-0030, R-0037]
- Leftovers not activatable: "[DNT-UNUSED] Ancestral Shadows", "Hidden Totem 1/2", disabled third
  ascendancies (Ranger2, Duelist3, Druid3, Shadow3). (1.0.0) [R-0030]

### 2026-12-21 sweep

- Gold price 0 explained for four uniques: GGG disabled Zalatl's Ire, Gatecrasher, Graveturn Bell (and
  Thunderstep, Grasp of Undeath) at launch "to be enabled in the coming days", and pulled Silver Wolves
  Heirloom. Thunderstep was fixed in 1.0.0c; no note up to 1.0.0c Hotfix 5 re-enables the others.
  (1.0.0) [R-0282]
- Sable Edge: poe2wiki "Drops from Sevira, Sovereign of Silas" (Conquerors boss); 3,546 listings.
  That explains the fixed ilvl 82 seen on 2026-12-14. (1.0.0) [R-0280, R-0283]
- No community source found for Mageblood's fifth legacy, Blood Mage Risen Flesh, Misc_01-03, 05, 08,
  09/10 or the Qimah boon 7 as of 2026-12-21. [R-0284]

### 2026-12-22 quest-flag and dialogue sweep (1.0.0c)

- 1.0.0b/c added no quest flags, player reaction events or reaction-line mappings. The relevant
  tables match 1.0.0 byte for byte. (1.0.0c) [R-0500]
- Qimah boons 1-7 are the "Seven Pillars". Boon 7 is "Alima's Disgrace": +5% Experience Gain in
  exchange for losing the six boons' stats. You choose one pillar, so it is not a secret. In 1.0 the
  only Qimah areas are the Conquerors "Arid Reservoir" and "Dried Cistern", and the pillars' location
  there is an inference. Details in S-0500. (1.0.0c) [R-0500, R-0501]
- No achievement is hidden. Misc_01-03, 05, 08 and 09/10 still have no NPC line or item in the
  client. (1.0.0c) [R-0500]

### 2026-12-22 sweep (community and dev reports)

- GGG, 12-16: "There's still a couple of secrets that we've added for the Full Release that haven't
  yet been discovered". See S-0513. [R-0530]
- Disabled uniques: Grasp of Undeath now drops (6,650 listings, 10 level-90+ users); Zalatl's Ire,
  Gatecrasher, Graveturn Bell still absent. See S-0514. [R-0532, R-0535]
- Mageblood fifth legacy: still no player report. Destructoid says Sevira Bloodvials work on "any
  non-unique amulets or belts"; the client text says only "on an Amulet or Belt". poe2wiki lists the
  Sevira bloodmark "Legacy of <Utility Flask>: Grants a single Mage's Legacy modifier". [R-0533,
  R-0534, R-0535]
- Cradle of the Nine Children's Library: a bookshelf with a Twilight Doctrine (experience); not a
  hidden chain. [R-0531, R-0533]

## Conflicts

- Ring of Statues: a stated solution vs "no confirmed solution yet" on the same page [R-0033].

## Gaps

Closed 2026-12-23:

- In secrets/secrets-1-0, section 11: Sable Edge drops from Sevira, the boon's likely place is the Arid Reservoir, and the unexplained voice lines are listed as leads with no chain.
