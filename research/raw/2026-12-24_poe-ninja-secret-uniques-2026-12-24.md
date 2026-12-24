---
id: R-0676
title: poe.ninja 2026-12-24 listings and ladder wearers of secret-linked and newly enabled uniques, Conquerors of Wraeclast
summary: Makoto 309 listings/67 chars, Hinekora's Will 388/18; Echo, Dreamer, Essence, Requiem, Graveturn, Silver Wolves: none.
source_type: community
source_url: https://poe.ninja/poe2/api/economy/stash/current/item/overview?league=Conquerors+of+Wraeclast&type=<UniqueWeapons|UniqueAccessories|UniqueArmours|UniqueFlasks|UniqueJewels|UniqueSanctumRelics> ; /poe2/api/economy/exchange/current/overview?type=<14 categories> ; https://poe.ninja/poe2/builds/conquerorsofwraeclast?items=<name> (protobuf search behind it)
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: secrets recheck 1.0.1, community/dev agent b (Claude), page-JS fetch in the in-app browser
supersedes: R-0532
---

## Capture

Figures in poe-ninja-2026-12-24.tsv beside this file (captured about 02:00-02:30 UTC, 12-24, some 6 hours after 1.0.1 went live).

- Builds counts are characters in poe.ninja's whole Conquerors of Wraeclast index (124,056 characters), not only level 90+, so they are not directly comparable with the 12-22 "level 90+" figures.
- An item name the index doesn't know returns the unfiltered total (124,056; checked with a nonsense name). Those rows are written "0 (not in index)".
- "Listings" is poe.ninja's listingCount, capped at 10,000.
- Coalesced Essence: no line in any of the 14 exchange categories (Currency, Essences, Fragments, Ritual, Breach, Delirium, Abyss, Expedition, UncutGems, LineageSupportGems, SoulCores, Idols, Runes, Omens). Only "Mirror of Kalandra" matches /kalandra/.
- Gatecrasher (1 character), Zalatl's Ire (4) and Goldshaper (4) are worn on the ladder within hours of 1.0.1 but have no economy line yet.

## Capture notes

The builds count was read from the search response's first field (the page shows the same number, "67 characters." for Makoto). poe.ninja indexes public ladder characters only.
