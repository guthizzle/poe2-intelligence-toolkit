---
id: S-0500
title: Quest-flag and dialogue datamine 1.0.0c - what changed, Qimah pillars, achievements, leftover Misc leads
summary: 1.0.0b/c added no flags or reaction lines; Qimah boon 7 is Alima's Disgrace; no hidden achievements; Misc leads ranked.
domain: endgame
from: [R-0500, R-0501]
game_version: 1.0.0c
status: curated
---

Labels: [CONFIRMED] = shown by a cited client row or page; [INFERENCE] = reasoning, `confidence: unverified`.

## Claims

### 1.0.0 to 1.0.0c diff

- QuestFlags, SessionQuestFlags, CharacterAudioEvents, CharacterEventTextAudio, NPCConversations and
  Quest are identical between 1.0.0 (608515b) and 1.0.0c (11785c7). 1.0.0b/c added no secret flags
  or reaction events. (1.0.0c) [R-0500] [CONFIRMED]
- 1.0.0c changes: a gate copy of the Lachlann NPC ("Lachlann the Lost"), a rewritten Delirium
  Duelist taunt, Conquerors UI strings (the siege weapon from the Bandit Caravan, "Complete the
  Sanguar Sanctuary to proceed", "Coffers") and The Beast effects. None is a secret. (1.0.0c) [R-0500]

### Qimah boons 1-7 (closes the S-0017 "Qimah boon 7" lead)

- `QimahBoon1-7_New` carry the same stats as 0.5.5 `InterludeP2Sekhemas_01-07`. ClientStrings2 names
  them "The Seven Pillars": Tabana, Orbala, Ahkeli, Galai, Halani and Kochai boons, plus "Alima's
  Disgrace" (+5% Experience Gain; -5% Elemental Resistances, 3% reduced Movement Speed, 15% reduced
  Global Defences, -20% Presence, -12% Cooldown Recovery, 5% reduced Attributes). (1.0.0c) [R-0500]
  [CONFIRMED]
- poe2db (Interlude Qimah) says "Choose, and be graced": you pick one pillar. Boon 7 is an
  experience-for-power trade that the game shows openly. It is not a hidden secret. (0.5.5) [R-0501]
- 1.0 has no Interlude Qimah area. The only Qimah areas are the Conquerors Act 2 mission "Arid
  Reservoir" (level 32, battlefield topology `Act2_Qimah`) and "Dried Cistern" (level 65). The `_New`
  flags show that the pillars were re-added in 1.0. (1.0.0c) [R-0500] [CONFIRMED]
  Inference (`confidence: unverified`): the pillars are in the Arid Reservoir mission.
  In-game check: run the Conquerors Act 2 Arid Reservoir mission and look for seven pillars or a
  Sacred Well. Pass if the "Choose, and be graced" choice opens.

### Achievements

- None of the 113 achievements is hidden. Every one has a visible name and description;
  `HideAchievementItems` only hides the sub-list. (1.0.0c) [R-0500] [CONFIRMED]
- "Liberator" (defeat 100 different bosses) has a hidden 131-boss list. Every entry maps to a normal
  campaign, map or league boss (Lachlann's `BitterGuy`, `Husband`/`Wife`, `GemlingPet`, `DemonClaw`,
  the Precursor reactor guardians, and so on). No boss in it is a hidden one. (1.0.0c) [R-0500]
- "The Collector" lists 14 campaign landmark boons, from Beira to Source of the Blight. They are all
  shown in the UI. (1.0.0c) [R-0500]
- `PerandusCatchFish` (10 PoE1 fish) is a 0.5.5 carry-over in legacy set 8. Act 5 has a reward flag
  `G5_6_7_FishCaught` with no stats and no client text. (1.0.0c) [R-0500]
  Inference (`confidence: unverified`): fishing exists as a joke flag only. No fishing rod or fish
  item is in the 1.0 client [R-0500].

### Dialogue leads

- The Swordmaster (an MTX hideout trader, NPC 1174) has a one-off line, `Swordmaster_ListSwordSecret`
  "This blade... I have never seen its like before." It plays when you list a particular sword.
  (1.0.0c) [R-0500] [CONFIRMED]
  Inference (`confidence: unverified`): the sword is an exchange-only sword (Makoto, or Echo of
  Kalandra). This is a cosmetic easter egg that needs the MTX.
- The NPC tables have no line for Misc_01-03 (ring), Misc_05 (tree), Misc_08 (Fiery Absolution) or
  Misc_09/10 (sword from shield). These remain player-only lines fired by flag or by script.
  (1.0.0c) [R-0500] [CONFIRMED]
- The Knight's Sword (Conquerors Act 1) is a tracked side task: return the sword to the knight's
  grave. Its lines ("The knight is missing his sword...") are not the Misc_09 line. (1.0.0c) [R-0500]

### Ranked theories for the unmapped Misc events (`confidence: unverified`)

1. Misc_08 `FieryAbsolutionAcquiredAudio`: you take a boss's burning blade. The lines are "Beat ya
   to it mate, this is mine now!" and "Behold! I bear your weapon against you!". Best candidate: the
   Arbiter of Ash's sword (`sword_visible`, from S-0017). This is unchanged; there is no new client
   evidence. [R-0500]
2. Misc_01-03 (the Bandit Lord's Band): no ring item exists in 1.0.0c. The gold-themed rings that do
   exist (Perandus Seal, Andvarius, Ventor's Gamble) have no hidden stat. Treat this as cut or
   server-only content. [R-0500]
3. Misc_05 (the tree): the candidates are Lifesprig's Overgrown plant skill, a spectre of the
   Ritual Dryad tree, or a Conquerors spriggan troop. No client link exists. [R-0500]
4. Misc_09/10 (the sword from the shield): no 1.0 shield unique names or shows a sword. [R-0500]

## Conflicts

- None.

## Gaps

Closed 2026-12-23:

- In secrets/secrets-1-0, section 11: the likely place of the Seven Pillars, Echo of Kalandra as the sword the Swordmaster comments on, and the voice lines without a chain. Client tables hold only the lines, not what sets them off.
