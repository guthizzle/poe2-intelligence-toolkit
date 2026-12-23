---
id: S-0012
title: Silver Wolves Heirloom soul tempering (Soulflames)
summary: Soulflame-tempering sword; GGG pulled it from 1.0 on 2026-12-16 ("stop looking"), so it has no source.
domain: items
from: [R-0030, R-0031, R-0032, R-0033, R-0034, R-0037, R-0280, R-0282, R-0283]
game_version: 1.0.0
status: curated
---

## Claims

- Silver Wolves Heirloom (Words 646, one-hand sword) is new in 1.0, "previously Domhan's Despair";
  poe2db lists 297 mods named `UniqueDomhan<Source>N`. Gold price 0. (1.0.0) [R-0030, R-0034]
- It carries `UniqueSwordCanEntrapSouls` (`local_can_entrap_souls`): "Can be Tempered in Soulflames";
  starting soul text "Currently Tempered with the Soulflame of Captain Oran". (1.0.0) [R-0030]
- KeywordPopups 401: "This weapon can be tempered in Soulflames of the fallen, replacing the
  modifiers granted by other Soulflames." So one soul at a time; a new one replaces the old. (1.0.0) [R-0030]
- New table `UniqueSoulEntrapment` (45 rows) maps monsters to souls: 12 class souls via Rogue Exiles
  (level 65 on those rows) and 33 boss rows (campaign plus "Endgame" map versions), e.g. Executioner,
  Geonor, Jamanra, Arbiter of Ash, Xesht, Sevira. Extra mod sets exist for Kulemak, Siren, Midwife,
  Tor Gul. (1.0.0) [R-0030]
- The Soulflame object (MiscObjects 1353, `soulentrapmentsoulwisp.ot`) is server-only, needs the item
  stat `local_can_entrap_souls` to interact, plays `SoulTempering` with weapons hidden. No client file
  spawns it. (1.0.0) [R-0031]
- Player reaction Misc_14 (no flag, all classes): "Your soul is bound to this blade!" (1.0.0) [R-0032]
- Souls for Duelist, Shadow, Templar, Druid, Marauder exiles, The Twisted Mother and The Virtuous
  Beast list no monster; Duelist exiles are "[DNT] Duelist Exile". Probably not obtainable at
  launch (`confidence: unverified`). (1.0.0) [R-0030]
- No community report of the mechanic as of 2026-12-14; 0 trade listings. (1.0.0) [R-0033, R-0037]

## Activation chain

Labels: [CONFIRMED] = shown by a cited client row or file (not an in-game test); [COMMUNITY] = web or player report; [INFERENCE] = reasoning. Confidence uses the harness terms (likely / unverified); no step is confirmed in game yet.

1. Obtain Silver Wolves Heirloom (source unknown; gold price 0 hints at a special source). [R-0030] [INFERENCE] unverified source
2. Wield it (the wisp checks the item stat; equipped vs carried unknown). [R-0031] [INFERENCE] likely
3. Kill a listed boss or a listed Rogue Exile (level 65+ for exiles, inference). [R-0030] [INFERENCE] likely
4. A "Soulflame" wisp spawns where it died; the sword shows `DomhansSwordSoulNearby`. [R-0030, R-0031] [INFERENCE] likely (timing inferred)
5. Interact with the Soulflame: `SoulTempering` animation, wisp consumed. [R-0031] [CONFIRMED] client data; likely
6. Sword's soul mods are replaced by that soul's set; "Currently Tempered with the Soulflame of X";
   player says "Your soul is bound to this blade!". [R-0030, R-0032] [INFERENCE] likely

### 2026-12-21 sweep: pulled from 1.0

- GGG (Kelly_GGG, 2026-12-16): "there was another unique that got disabled in 1.0. The Silver Wolves
  Heirloom. The problems with this Unique are much harder to solve, so it's going to be pulled for the
  time being. You can stop looking for it!" It has no source in 1.0; the Soulflame chain cannot be
  done until GGG brings it back. (1.0.0) [R-0282]
- poe2wiki marks it "not drop-enabled during this patch"; no poe.ninja line. [R-0280, R-0283]

## Conflicts

- None found.

## Gaps

Closed 2026-12-23:

- In secrets/secrets-1-0, section 7. GGG removed the sword from 1.0, so there is no source to find until it returns.
