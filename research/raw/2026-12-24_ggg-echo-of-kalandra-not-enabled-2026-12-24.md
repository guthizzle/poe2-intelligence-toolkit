---
id: R-0690
title: GGG on X, 2026-12-24, Echo of Kalandra condition met but reward not enabled (crash bug)
summary: GGG (X, 24 Dec): Echo of Kalandra's hidden condition is met but a crash bug keeps it off; enabled once fixed.
source_type: official
source_url: https://x.com/pathofexile/status/2135956411855351828 (read through https://thecircuitry.to/brief/b766fbfe-a052-47f2-9b8a-442a5b670c0c; X itself refused the fetch)
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: Claude research session
---

## Capture

Secondary summary of the @pathofexile post (brief published 2026-12-24 04:32 UTC): the hidden condition for Echo of
Kalandra has been met, but a last-minute crash bug keeps it from being enabled; it will be made available once fixed.
The summary names no other secret, Chayula or the Dreamer.

Official site posts checked the same day (JSON API): 1.0.1 Hotfix 3 (25208) and Hotfix 4 (25389) name no secret; site
search for "Echo of Kalandra" finds no staff post.

Client (dat-export f583c80): Goldshaper has no UniqueGoldPrices row yet drops in 1.0.1; Echo of Kalandra has a gold
price (50741) yet is off. 1,253 of 1,885 unique names have no gold row, most of them PoE1 names; Eye of the Dreamer
(Words 63) is among them. ItemConditions 14 `UniqueExchange2Input1`: item class Amulet, unique name Eye of Chayula,
no other condition (same shape as exchange 3, which works).

## Capture notes

Exact wording of the X post not seen; treat the paraphrase as reliable in substance, not in words.
