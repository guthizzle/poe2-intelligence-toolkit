# Datasets index

Row counts are for the full datasets. A fresh copy builds some of them, with fewer rows, and lacks others (prices, ladder, keywords,
achievements, atlas passives, game constants): [governance/setup.md](../governance/setup.md) lists what is missing.

| Id | Folder | Game version | Rows | Summary |
|---|---|---|---|---|
| D-passive-tree-diff-0_5-to-1_0 | [passive-tree-diff-0_5-to-1_0/](passive-tree-diff-0_5-to-1_0/README.md) | 1.0.0 | 1962 | Every new, removed, changed and relinked passive node (main tree and ascendancies) from 0.5 to 1.0.0. |
| D-passive-weights | [passive-weights/](passive-weights/README.md) | 1.0.0c | 17716 | What each passive node added in PoB (% DPS and % effective life) per kind of build, averaged over 36,000 runs, 1.0.0c. |
| D-prices | [prices/](prices/README.md) | 1.0.0c | 4840 | Dated prices of currency, gems, uniques, craft bases, finished rares and tablets, never overwritten; compare and average them. |
| D-skill-gems-1_0 | [skill-gems-1_0/](skill-gems-1_0/README.md) | 1.0.0 | 1283 | Every skill, spirit, meta and support gem (plus ascendancy/item skills) with 1.0 stats at levels 1 and 20 (PoB 0.27) and 1.0 change flags. |
| D-uniques | [uniques/](uniques/README.md) | 1.0.0 | 517 | Every 1.0.0 unique (517): base, class, level, mods with ranges, flavour, 1.0 change vs 0.5. By name, slot, mechanic. |
| D-item-bases | [item-bases/](item-bases/README.md) | 1.0.0c | 2270 | Every 1.0.0 item base (2270): class, level, attributes, defences/damage, implicits, tags, mod pool. |
| D-item-mods | [item-mods/](item-mods/README.md) | 1.0.0c | 3023 | Every mod each base can roll (99 pools): prefix/suffix tiers, ilvl, weights, corrupted, desecrated, essences, runes. |
| D-monsters-1_0 | [monsters-1_0/](monsters-1_0/README.md) | 1.0.0c | 3465 | All 3,465 monsters of the client: life, damage, armour, evasion, energy shield, resistances by rarity and level. |
| D-passives-1_0 | [passives-1_0/](passives-1_0/README.md) | 1.0.0 | 2029 | Full text of every 1.0 main-tree passive (keystones, notables, small, quest rewards), its ids and the emotions that anoint it. |
| D-ascendancies | [ascendancies/](ascendancies/README.md) | 1.0.0 | 269 | Full text of every 1.0 ascendancy notable and choice option, one page per ascendancy (27). |
| D-ladder | [ladder/](ladder/README.md) | 1.0.0c | 124044 | Dated poe.ninja snapshots: ascendancy shares, archetypes with supports/uniques/keystones, defences, passive tree heatmaps. |
| D-trade | [trade/](trade/README.md) | 1.0.0c | 9106 | Official trade site mod ids, item names and filters; tools/trade_link.py turns item text into a working trade link. |
| D-achievements-1_0 | [achievements-1_0/](achievements-1_0/README.md) | 1.0.0c | 113 | All 113 achievements and league challenges: name, objective, how many sub-items, every sub-item (e.g. Liberator's 131 bosses). |
| D-atlas-passives-1_0 | [atlas-passives-1_0/](atlas-passives-1_0/README.md) | 1.0.0 | 431 | All 431 1.0 atlas passive nodes: core tree and 6 league trees (Incursion = Temple), with kind and stat ids. |
| D-game-constants-1_0 | [game-constants-1_0/](game-constants-1_0/README.md) | 1.0.0c | 257 | All 257 client GameConstants (stun, freeze, electrocute, ailment, culling, stealth, trap, party...). |
| D-world-areas-1_0 | [world-areas-1_0/](world-areas-1_0/README.md) | 1.0.0c | 558 | Every 1.0 client area (558): act, area level, kind, waypoint, bosses, connections, how hidden ones are reached. |
| D-keywords | [keywords/](keywords/README.md) | 1.0.0c | 919 | The game's own definition of all 919 keywords (Detonator Skills, Culling Strike, Bleeding...), one row each. |
