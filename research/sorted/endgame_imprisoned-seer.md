---
id: S-0015
title: Imprisoned Seer - once-only unique gift in the Conquerors Act 3 Foreboding Village mission
summary: A Nameless Seer in the Foreboding Village treasury offers one unique; the door opens with the boss's Cultist's Key.
domain: endgame
from: [R-0030, R-0031, R-0033, R-0531]
game_version: 1.0.0
status: curated
---

## Claims

- NPC 670 `NamelessSeerConq` "Imprisoned Seer" is a ChooseOneUniqueNPCs gift (row 5) with NPCTalk
  "Take Gift" and once-only flag 7133 `ConquerorsNamelessSeerUniqueTaken`; same mechanism as the
  atlas Nameless Seer. (1.0.0) [R-0030]
- He is placed in the Conquerors battlefield `act3_pictsvillage` arena room (181,213), inside the
  "Cultist's Storeroom" behind the "Treasury" door, which starts blocked; Lythara's glyph "Touch of
  the King" is beside him. (1.0.0) [R-0030, R-0031]
- The endgame version (Commune of the Lost) has a random pick-one chest at that spot instead, so the
  Seer is campaign-mission only. (1.0.0) [R-0031]
- The arena boss is Viper Napuatzi (`ViperNapuatziConquerorsBoss`); the key is "Cultist's Key"
  (flags 6498 key held, 7131 door opened). Mobalytics: the leader "will drop a Key when defeated".
  (1.0.0) [R-0030, R-0031, R-0033]

## Activation chain

Labels: [CONFIRMED] = shown by a cited client row or file (not an in-game test); [COMMUNITY] = web or player report; [INFERENCE] = reasoning. Confidence uses the harness terms (likely / unverified); no step is confirmed in game yet.

1. In the Conquerors league campaign, run the Act 3 mission Foreboding Village. [R-0030] [CONFIRMED] client data; likely
2. Reach the "Circle of Ceremony" arena and kill Viper Napuatzi. [R-0031] [CONFIRMED] client data; likely
3. Pick up the Cultist's Key she drops. [R-0030, R-0033] [CONFIRMED] key item, [COMMUNITY] boss drops it; likely
4. Open the Treasury door into the Cultist's Storeroom. [R-0031] [CONFIRMED] client data; likely
5. Talk to the Imprisoned Seer, choose "Take Gift". [R-0030, R-0031] [CONFIRMED] client data; likely
6. Pick one unique (once only). [R-0030] [CONFIRMED] once-only flag; likely; pool unknown

### 2026-12-22 sweep: player reports

- Five independent forum posts (12-13 to 12-19) describe the Seer's "menu for choosing a unique",
  "in the treasury room", "act 3 Varric quest", once only: closing the menu without picking marks
  "the Seer's interaction ... as completed" and no gift follows. The chain is now player-confirmed.
  [R-0531]
- Pitfall from the same posts: pick before closing the menu, and free inventory space first (a
  full inventory soft-locks the window). [R-0531]

## Conflicts

- None found.

## Gaps

Closed 2026-12-23:

- In secrets/secrets-1-0, section 9. The list of uniques the Seer can offer is on the server: unknown.
