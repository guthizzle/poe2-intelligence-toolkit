---
id: S-0510
title: Hidden areas, rooms and exchange objects in the 1.0.0.5.3 client
summary: Exchange-area objects and gates (Monastery back door, Sinkhole room, Molten Vault ForgeController); area reach.
domain: endgame
from: [R-0520, R-0521]
game_version: 1.0.0c
status: curated
---

## Claims

- Exchange 2 gate chain in client data: the Monastery back room is walled by six `HubBackDoorBlocker`
  that unblock on league flag `EndgameBreachEshAndTulKilled`; the Proclamation Chayula appears on
  `BreachBossKilledQuest` (Xesht) and leaves on `ChayulaProclamationDisappear`; only then is the
  Dreamer (back room, 479,616) interactable; the back-room object (489,604) turns targetable on
  `chayula_spoken_to`. (1.0.0c) [R-0520]
- Exchange 3 object is placed: Sinkhole graph has a fixed `hinekora` room reached by an Ancestor
  portal pair; `hinekora_01.arm` places Hinekora, NavaliHallsOfTheDead and `ArenaInteractable`
  (Hinekora_Misc_One on approach). Corrects R-0031 "not placed". (1.0.0c) [R-0520]
- Exchange 4 (Makoto) pattern: 6 `MerchantStatue` in Hushed Sanctuary, server-only, empty
  InteractionAction, hard-coded untargetable client, serialised animation; no separate bench object.
  No other `.ot` of 10,397 has that signature, so the mechanism is not reused elsewhere. (1.0.0c) [R-0520]
- Exchange 5: Burning Monolith has no item-slot or reaction-line object; boss and statue effects are
  `BreachClawBoss` (Arbiter of Ash), matching exchange 5's red-claw screen art. Computer room opens
  after `FinalPinnacleBossKilled`. (1.0.0c) [R-0520]
- Exchange 6: Kamasa's Crucible is only the Act 3 Molten Vault landmark title (no slot object). The
  endgame Molten Vault map's boss rooms place `ForgeController` (invisible marker, no display text,
  used nowhere else) that becomes targetable again when `boss_encounter` = 2 (after the Gulzal
  fight). Theory: this is the smelter opener. (1.0.0c) [R-0520]
- Swordmaster MTX hideout trader has a weighted special line when listing Echo of Kalandra
  ("This blade... I have never seen its like before."): Echo of Kalandra is a two-hand sword meant to
  be obtainable. (1.0.0c) [R-0521]
- Freight, The Voyage, Fetid, Arroyo, Karst, Terrace, Geode and Precursor Vault have no atlas row,
  pin, recipe or quest reference: not reachable in 1.0. Freight and The Voyage were unlisted in
  0.5.5 too. (1.0.0c) [R-0521]
- No orphan monster variety names a new hidden encounter; the orphans are standalone boss copies,
  helpers, landmark rares and league pools. (1.0.0c) [R-0521]

## Conflicts

- R-0031 says `ArenaInteractable` is placed in no file; R-0520 finds it in the Sinkhole map
  (R-0031 searched only campaign 4_4_2 files).

## Gaps

Closed 2026-12-23:

- In secrets/secrets-1-0, sections 2 and 6: the server-side triggers are covered there by step chains and in-game tests.
