---
id: R-0717
title: Genesis Tree birth counts and gift costs as tables
summary: Every logged catalyst birth per type, refined ones too, and each gift's Hiveblood percent, in tables tools read.
source_type: community
source_url: https://docs.google.com/spreadsheets/d/1kVNSLtBIxgdwrRcKWrGT8ZzFvz3dwbJuSw0CTFUxVgE
retrieved: 2026-12-25
game_version: 1.0.1
captured_by: wombgift planner data, 2026-12-27
---

## Capture

Counts of births. Logs: L79 and L82 are lifewithoutpants, 576 Lavish gifts each at level 79 and 82, 7 October 2026 (0.5.5). DC is
DevilCat, 164 Lavish gifts, 17 December 2026 (1.0.0), https://devilcatpoe.com/en/leagues/breach-genesis-tree. The first two logs have one row of
refined catalysts per type for both levels together.

| kind | gift | item | L79 | L82 | DC |
|---|---|---|---|---|---|
| birth | Lavish | Sibilant Catalyst | 100 | 112 | 17 |
| birth | Lavish | Skittering Catalyst | 45 | 89 | 14 |
| birth | Lavish | Reaver Catalyst | 98 | 152 | 30 |
| birth | Lavish | Xoph's Catalyst | 140 | 135 | 49 |
| birth | Lavish | Esh's Catalyst | 113 | 147 | 48 |
| birth | Lavish | Neural Catalyst | 258 | 187 | 63 |
| birth | Lavish | Tul's Catalyst | 128 | 176 | 52 |
| birth | Lavish | Necrotic Catalyst | 92 | 110 | 36 |
| birth | Lavish | Chayula's Catalyst | 81 | 107 | 26 |
| birth | Lavish | Uul-Netol's Catalyst | 115 | 180 | 29 |
| birth | Lavish | Flesh Catalyst | 259 | 173 | 83 |
| birth | Lavish | Carapace Catalyst | 248 | 184 | 60 |
| birth | Lavish | Adaptive Catalyst | 200 | 153 | 56 |

| kind | gift | item | L79 and L82 |
|---|---|---|---|
| refined birth | Lavish | Refined Sibilant Catalyst | 19 |
| refined birth | Lavish | Refined Skittering Catalyst | 10 |
| refined birth | Lavish | Refined Reaver Catalyst | 27 |
| refined birth | Lavish | Refined Xoph's Catalyst | 40 |
| refined birth | Lavish | Refined Esh's Catalyst | 60 |
| refined birth | Lavish | Refined Neural Catalyst | 69 |
| refined birth | Lavish | Refined Tul's Catalyst | 46 |
| refined birth | Lavish | Refined Necrotic Catalyst | 24 |
| refined birth | Lavish | Refined Chayula's Catalyst | 14 |
| refined birth | Lavish | Refined Uul-Netol's Catalyst | 59 |
| refined birth | Lavish | Refined Flesh Catalyst | 64 |
| refined birth | Lavish | Refined Carapace Catalyst | 83 |
| refined birth | Lavish | Refined Adaptive Catalyst | 52 |

What a gift's own item text says it takes of the client's resource value for its level (R-0707):

| kind | gift | percent |
|---|---|---|
| Hiveblood percent | Lavish | 75 |
| Hiveblood percent | Banded | 80 |
| Hiveblood percent | Signet | 90 |
| Hiveblood percent | Ornate | 120 |
| Hiveblood percent | Revelatory | 300 |

Client table BaseItemTypes (1.0.1), drop level, not yet in R-0709: Greater Orb of Transmutation and Augmentation 46, Perfect ones 72,
Greater Jeweller's Orb 45, Perfect Jeweller's Orb 65.

## Capture notes

- The normal counts are those of R-0708. The refined counts are new here; they were read from the same spreadsheet on 25 December and add up
  to its totals (288 and 279). DC lists no refined ones.
- `python tools/get.py wombgift_rates` reads these tables, so keep their headings.
