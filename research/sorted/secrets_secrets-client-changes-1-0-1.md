---
id: S-0573
title: What 1.0.1 changed in the secret chains (client diff 1.0.0c to 1.0.1.1.2)
summary: Exchange 6 casts four uniques into fire; Essence feeds lake, well and Origin reactor; exchange 7 takes Elysium.
domain: secrets
from: [R-0673, R-0671, R-0677, R-0679, R-0030, R-0031, R-0032]
game_version: 1.0.1
status: open
---

## Claims

### Exchange 6 and the Kalandra chain
- In 1.0.0c, exchange 6's four input slots sat on exchange 5's input inventory and its output on
  exchange 5's output inventory. That explains the earlier "shared 8x4 grid" (S-0011) and may have
  broken it. 1.0.1 gives exchange 6 its own inventories, 134 and 135. (1.0.1) [R-0673]
- 1.0.1 removes exchange 6's output slot and shortens the window from 773 to 583. The window now has a
  confirm prompt, "Cast them into the fire?". Inference (likely): the four uniques are destroyed and the
  window gives nothing back; Coalesced Essence appears another way, probably from the forge. Echo of
  Kalandra's effect files have a forge drop with red, blue and green sockets (the three swords), which
  fits. (1.0.1) [R-0673, R-0671]
- Exchange 6 still checks class plus unique name: Redbeak, Bluetongue, Greentusk (One Hand Sword) and
  Mageblood (Belt). (1.0.1) [R-0673]
- Coalesced Essence has two new siblings: Perfect Coalesced Essence (icon glowing red, green and blue)
  and Depleted Coalesced Essence (icon grey). Their internal names are `AbyssUnderworldBoatTokenLeftEye`
  and `...RightEye`. (1.0.1) [R-0673, R-0671]
- Three places now take the Essence. (1.0.1) [R-0673, R-0671]
  - Fractured Lake `CausewayEnd`, still gated by flag `ConqueorsVarekPostCrafting`. Throwing now plays
    "LakeOfKalandra/Sword_Start" music and darkens the lake for 4 s.
  - New `AbyssWell2` "Throw Coalesced Essence", in the Act 2 Well of Souls beside the normal well.
  - New `ArbiterMicrowave2` in the Origin Engine room of the Origin Tower. It is invisible until the
    server sets it visible, needs the map owner, and has slots `lump` (Coalesced Essence only) and
    `seed` (Origin Spark).
- New Kalandra line (text only; its .ogg is not in the client): "Swear to me. Be my herald. Echo my
  coming across your domain. Do you accept?". New player event Misc_21, flagless: "Yes." / "Aye." /
  "Okay.". Inference (likely): Misc_21 answers Kalandra. (1.0.1) [R-0673, R-0671]
- Echo of Kalandra gold price 0 -> 50741. The three uniques that 1.0.1 enabled went the same way, 0 to
  nonzero. Its stash slot is now hidden while empty, and it got new animation and effect files: a kneel
  timeline `mirrored_blade` and lake-throw, forge-throw and mirror-break effects. Inference (likely):
  Echo of Kalandra is obtainable from 1.0.1. (1.0.1) [R-0673, R-0671]
- No one reports Coalesced Essence or Echo of Kalandra as of 2026-12-24. (1.0.1) [R-0679]

### Molten Vault / Gulzal
- `ForgeController` (Molten Vault boss room): `boss_encounter` is now a checkpoint state. Killing the
  boss no longer makes it targetable by itself; it becomes targetable only when the lava flow reaches
  stage 4 and the fight is not running (before it, or after it). (1.0.1) [R-0671]
- New uber Gulzal (`VaalForgemasterMAPUBER_`) with five placement markers in both boss rooms. Gulzal's
  idle animation was changed to `idle_no_audio`. Nothing in the client proves the reported "idle Gulzal"
  bug is fixed, and the patch notes don't mention it. (1.0.1) [R-0671]

### Exchange 7: Elysium -> Requiem (new)
- New `UniqueExchange7`: one 2x3 input, condition One Hand Sword named "Elysium", and one 2x3 output. It
  reuses exchange 5's art and window size. (1.0.1) [R-0673]
- Inference (likely): the output is Requiem. Requiem is a one-hand sword with Elysium's icon, both
  flavours are Zarokh's, and poe2db lists them as related. Requiem still has no client mod rows and
  gold 46020; the Trial of the Sekhemas files are unchanged. The opener is server-side; its place is
  unknown. (1.0.1) [R-0673, R-0677, R-0671]

### Unchanged chains
- Exchange 2 (Eye of Chayula), exchange 3 (Hinekora), exchange 4 (Makoto), exchange 5 (Sacred Flame):
  no table or area-file change. Eye of the Dreamer still has no gold row and no stash row. (1.0.1)
  [R-0673, R-0671]
- No quest flag added, removed or renamed; quest-gated ascendancy nodes unchanged. (1.0.1) [R-0673]
- Graveturn Bell: gold 0, stash shown, no new mods, not in notes: still off. Silver Wolves Heirloom:
  gold 0 and now hidden in the stash: still pulled. (1.0.1) [R-0673, R-0677]
- Gatecrasher 9680, Goldshaper 23210, Zalatl's Ire 41448 gold (were 0) confirm the patch note. (1.0.1) [R-0673]

### Verisium
- Redbeak (340 Verisium, Medved's Crest), Bluetongue (310, Medved's), Greentusk (1720, Uhtred's) and
  Edge of Confluence (2500, Uhtred's) gained Runeforged bases at the Verisium Anvil. The unique name and
  item class are kept. Inference (likely): upgraded copies still pass exchange 6, which checks only
  class and name. (1.0.1) [R-0673]
- The Anvil is the Expedition crafting bench. No table ties it to exchange 5, 6 or 7, ItemConditions
  doesn't name a Runeforged base, and no forge object is shared. 1.0.1 also added 19 Runemastered armour
  uniques that the notes don't list, so the four exchange items are part of a broad batch (inference).
  (1.0.1) [R-0673]

## Conflicts

- The Essence's next step: lake throw (S-0014) vs the Well of Souls throw vs the Origin reactor with an
  Origin Spark. The client has all three and doesn't say which item each gives. Theory: one turns plain
  Essence into Perfect, one turns it into Depleted, and the lake takes one of them for the blade.
- Misc_21 "Yes." answers Kalandra's question (wording) vs the "Cast them into the fire?" prompt (it is
  flagless, like Misc_16).

## Gaps

- Which input gives Perfect and which gives Depleted Coalesced Essence. Which form the lake wants.
- Where the exchange 6 output appears now, and where the exchange 7 opener is.
- Whether Requiem has server-side mods (it has none in the client).
- What uses the new `Equipment` item condition and `ThrowInteraction1-4`.
