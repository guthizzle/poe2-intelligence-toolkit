---
id: R-0697
title: Unique internal names and hidden collection slots in the 1.0.1 client
summary: 1.0.1 client: Words maps internal unique names to shown names; UniqueStashLayout hides 10 slots until found.
source_type: client-files
source_url: dat-export f583c80 (1.0.1): Words.csv (Wordlist 6, Text vs Text2), UniqueStashLayout.csv (ShowIfEmptyChallengeLeague, ShowIfEmptyStandard)
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: secrets hunt session
---

## Capture

Words.csv, Wordlist 6 (uniques): Text is the internal name, Text2 the name shown in game. Rows where they differ, among
names that earlier looked sourceless:

| Internal (Text) | Shown (Text2) |
|---|---|
| Kingsguard | The Biting Gale |
| Infernoclasp | Molten Tenet |
| Splinter of Loratta | Splinter of Lorrata |
| The Dancing Mirage | Vow of Naoma |
| The Immortan | The Road Warrior |
| Horns of Bynden | Horns of Brynden |
| Husk of Dreams | Reverie |
| Brynabas | Byrnabas |
| Aerisvane's Wings | Pledge of Absolution |

All nine shown names are in the pinned PoB unique files; The Road Warrior is marked "Source: No longer obtainable".

UniqueStashLayout.csv rows with ShowIfEmptyChallengeLeague and ShowIfEmptyStandard both empty (slot hidden until found):
Forbidden Gaze, The Wailing Wall, Merit of Service, Molten Tenet (Infernoclasp), Wylund's Stake, The Fallen Formation,
The Deepest Tower, Guiding Palm (two rows), Echo of Kalandra, Silver Wolves Heirloom. Rows shown in league only:
Belmund's Bane, Belmund's Bandolier, Reins of the Lord, Cradle of Blood, Penance, Sable Edge, Pale Sovereign's Demand.
RenamedVersion, BaseVersion and IsAlternateArt are empty on all 518 rows.

Achievements.csv holds no achievement for any exchange or hidden unique.

## Capture notes

Read directly from the CSV export. Molten Tenet, The Fallen Formation and Guiding Palm's forms appear in the
2026-12-24 poe.ninja capture, so they drop; the other hidden slots are retired uniques (PoB "No longer obtainable") or
known switched-off items.
