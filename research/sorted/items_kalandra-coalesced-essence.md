---
id: S-0014
title: Kalandra chain - four uniques to Coalesced Essence, thrown into the Fractured Lake for a blade
summary: Exchange 6 smelts Redbeak, Bluetongue, Greentusk and Mageblood into Coalesced Essence; Kalandra takes it at the lake.
domain: items
from: [R-0030, R-0031, R-0032, R-0033, R-0034, R-0037, R-0280, R-0282, R-0283, R-0284, R-0530, R-0531, R-0532, R-0533, R-0534, R-0535]
game_version: 1.0.0
status: curated
---

## Claims

- Exchange 6 inputs are Redbeak, Bluetongue, Greentusk and Mageblood; its 2x2 output is Coalesced
  Essence (`MoltenLump`) (inference, strong; see S-0011). (1.0.0) [R-0030]
- Misc_15-17 (flags 7109, none, 7111) play in order: hesitation ("It breaks my heart to do this..."),
  "Something entirely new remains...", then "This must be the most powerful material known to
  Wraeclast" / "now, to find a worthy forge" / "now I've got this lump of... whatever it is. What
  next?". (1.0.0) [R-0032]
- Misc_18-20 (flags 7112-7114): "Is Kalandra herself... speaking to me?", "I return it gladly / As you
  command", "A gift... from Kalandra. A fine blade." All are session flags. (1.0.0) [R-0030, R-0032]
- Kalandra lines (all new in 1.0): "Come... do not be afraid.", "You hold... that which was once
  mine... but... is now more...", "Please... give it to the lake.", "I thank you...". (1.0.0) [R-0030]
- In The Fractured Lake (`MapUniqueLake`) mirror room: `CausewayTrigger` (blockage that starts
  blocked) plays "Come... do not be afraid." on `SeenMirror`; `CausewayEnd` about 350 tiles further
  is a throw-item interaction (`AbyssThrowItems`) with states hidden / shown / used. (1.0.0) [R-0031]
- `CausewayEnd` only exists once flag 7127 `ConqueorsVarekPostCrafting` is set; that flag sits with
  Varek's Conquerors reforging-bench tutorial flags. Nothing else in the client uses it. (1.0.0) [R-0030, R-0031]
- Inference (medium-high): the blade is Echo of Kalandra (Primordial Blade = ItemConditions 29, gold
  price 0, previously Iter Exsilium, "shattering of glass" flavour). (1.0.0) [R-0030, R-0034]
- Inference (low-medium): the smelter is Kamasa's Crucible in Act 3 The Molten Vault (or the Molten
  Vault map), whose rooms are full of Vaal crucibles and gold channels, matching the exchange 6 art
  and the internal name `MoltenLump`. No placement ties it there. (1.0.0) [R-0030, R-0031]
- Trade 2026-12-14: 0 Coalesced Essence, 0 Echo of Kalandra listings. (1.0.0) [R-0037]

## Activation chain

Labels: [CONFIRMED] = shown by a cited client row or file (not an in-game test); [COMMUNITY] = web or player report; [INFERENCE] = reasoning. Confidence uses the harness terms (likely / unverified); no step is confirmed in game yet.

1. Collect Redbeak, Bluetongue, Greentusk (one-hand swords) and Mageblood (belt). [R-0030] [CONFIRMED] client data; likely
2. Find the exchange 6 smelter. Best candidate: Kamasa's Crucible, Act 3 Molten Vault. [R-0031] [INFERENCE] unverified (location)
3. Insert all four; player hesitates (Misc_15), then "Something entirely new remains..." (Misc_16). [R-0032] [CONFIRMED] client data; likely
4. Take Coalesced Essence (2x2); "now, to find a worthy forge" (Misc_17). [R-0030, R-0032] [INFERENCE] likely
5. Have finished Varek's Conquerors reforging-bench step (flag 7127), or the causeway end will not exist. [R-0030, R-0031] [CONFIRMED] gate, [INFERENCE] its meaning; likely
6. Open The Fractured Lake carrying the Essence; at the mirror Kalandra says "Come... do not be
   afraid." and the player asks "Is Kalandra herself... speaking to me?" (Misc_18). [R-0031, R-0032] [INFERENCE] likely
7. The causeway unblocks; walk to `CausewayEnd`; Kalandra: "Please... give it to the lake." [R-0031] [INFERENCE] likely (order inferred)
8. Interact: throw the Essence into the lake; "I return it gladly" (Misc_19); Kalandra "I thank you...". [R-0031, R-0032] [INFERENCE] likely
9. Receive a blade: "A gift... from Kalandra. A fine blade." (Misc_20); probably Echo of Kalandra. [R-0032, R-0034] [INFERENCE] likely (item inferred)

### 2026-12-21 sweep: still unsolved

- No one has reported Coalesced Essence or Echo of Kalandra: poe2wiki "not yet found", "not yet been
  listed on the official trade site"; vaal.tools "Obtainability in game not yet confirmed"; no
  poe.ninja line for either. [R-0280, R-0283, R-0284]
- poe2wiki adds a hidden "Has a Level Requirement of 90" on Echo of Kalandra. [R-0280]
- Rival theory (X, Moblacksoil, unverified): carry a real Mirror of Kalandra into The Fractured Lake.
  It explains "that which was once mine" but not the four-unique exchange or "now, to find a worthy
  forge". [R-0284]
- Echo of Kalandra shares gold price 0 with Zalatl's Ire, Gatecrasher, Graveturn Bell and Silver
  Wolves Heirloom [R-0030], four of which GGG says were disabled at launch [R-0282]. Inference
  (`confidence: unverified`): Echo of Kalandra may not be obtainable yet; GGG did not name it.

### 2026-12-22 sweep: community locates the smelter step at the Molten Vault map

- Players say the step is "gated behind the boss of the Molten Foundry Map" (endgame Molten Vault,
  `MapVaalFoundry`, area level 65, boss Gulzal, the Living Furnace), and that the boss "is supposed
  to trigger the lava eruption and flood the map"; the boss now "stands still completely AFK", which
  blocks the "sword interaction" (three swords plus Mageblood, suspected to give "some kind of
  ingot"). No one reports the exchange screen opening. [R-0531, R-0535]
- 1.0.0c (12-17) changed Gulzal: "much tankier than intended" fixed. [R-0530]
- Tried without result (Sportskeeda 12-18): Fractured Lake with Mirror dropped, with Kalandra's
  Touch, with many items; three swords at the Forgemaster's Bench; four socketed swords; the four
  uniques together. [R-0534]
- Fractured Lake: players report new Kalandra lines and "what looks like a hidden path that might
  require a specific rare item". [R-0531]
- Still no Coalesced Essence or Echo of Kalandra: 0 listings, 0 level-90+ users, wiki
  `is_in_game = false` for the Essence, gold price 0 for Echo. [R-0532, R-0533, R-0535]
- This moves the smelter from Act 3 The Molten Vault (G3_9) to the endgame map (theory backed by
  community reports, not proven). [R-0531]

## Conflicts

- Exchange 6 art: stone smelter with gold relief [R-0031] vs "Karui-style lava forge" in sibling
  R-0019 (open PR). Same image.
- Coalesced Essence 2x2 [R-0030] vs 1x1 [R-0034].
- Flag 7127 as a real gate vs a copied placeholder [R-0031]: unresolved.

## Gaps

Closed 2026-12-23:

- In secrets/secrets-1-0, section 6, as a theory with a two-run test. The other flavour texts belong to a separate rune recipe, as noted.
