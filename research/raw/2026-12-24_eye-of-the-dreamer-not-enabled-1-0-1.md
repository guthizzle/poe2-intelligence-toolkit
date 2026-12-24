---
id: R-0689
title: 1.0.1 client and in-game, Eye of the Dreamer has no gold price or stash slot; gift line absent in game
summary: Eye of the Dreamer (Words 63) has no UniqueGoldPrices or UniqueStashLayout row; in game the gift line never showed.
source_type: client-files
source_url: dat-export f583c80 Words.csv, UniqueGoldPrices.csv, UniqueStashLayout.csv, NPCs.csv; in-game report 2026-12-24
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: Claude research session
---

## Capture

Words 63 "Eye of the Dreamer": no row in UniqueGoldPrices, none in UniqueStashLayout. For comparison Makoto (Words 758)
gold 42621 and stash row 457; Hinekora's Will (Words 745) gold 36813 and stash row 492.
NPCs 971 `Metadata/NPC/Info/ChayulaBook` = "The Word of the Dreamer" (the Visions I-V lore book, NPCTalk 2255-2259).

In game, 1.0.1, 2026-12-24, a player past Xesht and the Ailith cliff step: with the Eye of Chayula in the bag the
Dreamer says "Return it to me..."; worn, he does not. His dialogue showed only Introduction, Who Are You?, Who Is The
Enemy?, What Do You Want In Return?, The Melding, The Final Move, Goodbye (no "Gift the Eye of Chayula"). Reading the
whole book changed nothing.

## Capture notes

Gold-price rows are the signal that 1.0.1 used for uniques it enabled (R-0673). Whether a fresh visit or relog shows
the line was not yet tested.
