# Datasets index

Row counts are for the full datasets. A fresh copy builds some of them, with fewer rows, and lacks others (prices, ladder, keywords,
achievements, atlas passives, game constants): [governance/setup.md](../governance/setup.md) lists what is missing.

| Id | Folder | Game version | Rows | Summary |
|---|---|---|---|---|
| D-passive-tree-diff-0_5-to-1_0 | [passive-tree-diff-0_5-to-1_0/](passive-tree-diff-0_5-to-1_0/README.md) | 1.0.1 | 2013 | Every new, removed, changed and relinked passive node (main tree and ascendancies) from 0.5 to 1.0.1. |
| D-passive-weights | [passive-weights/](passive-weights/README.md) | 1.0.0c | 18254 | What each passive node added in PoB (% DPS and % effective life) per kind of build, averaged over 36,000 runs, 1.0.0c. |
| D-prices | [prices/](prices/README.md) | 1.0.0c | 4840 | Dated prices of currency, gems, uniques, craft bases, finished rares and tablets, never overwritten; compare and average them. |
| D-skill-gems-1_0 | [skill-gems-1_0/](skill-gems-1_0/README.md) | 1.0.1 | 1283 | Every skill, spirit, meta and support gem (plus ascendancy/item skills) with stats at levels 1 and 20 and 1.0 change flags. |
| D-uniques | [uniques/](uniques/README.md) | 1.0.1 | 526 | Every 1.0.1 unique (526): base, class, level, mods with ranges, flavour, 1.0 change vs 0.5. By name, slot, mechanic. |
| D-build-stages | [build-stages/](build-stages/README.md) | 1.0.1 | 16 | Build stages by level (1-20, 20-40, 40-60, 60-80), then map tiers, full juice, super; quest points and penalty by level. |
| D-affinities | [affinities/](affinities/README.md) | 1.0.1 | 97 | All 97 Affinities (Lesser, Moderate, Greater): the modifier tag each counts on equipped items and every bonus in order. |
| D-item-bases | [item-bases/](item-bases/README.md) | 1.0.1 | 2302 | Every 1.0.1 item base (2302): class, level, attributes, defences/damage, implicits, tags, mod pool. |
| D-item-mods | [item-mods/](item-mods/README.md) | 1.0.1 | 3360 | Every mod each base can roll (100 pools, Prospero's Coins included): prefix/suffix tiers, ilvl, weights, corrupted, desecrated, essences, runes. |
| D-monsters-1_0 | [monsters-1_0/](monsters-1_0/README.md) | 1.0.1 | 3605 | All 3,605 monsters of the client: life, damage, armour, evasion, energy shield, resistances by rarity and level. |
| D-passives-1_0 | [passives-1_0/](passives-1_0/README.md) | 1.0.1 | 2041 | Full text of every 1.0 main-tree passive (keystones, notables, small, quest rewards, the anointed jewel socket), its ids and the emotions that anoint it. |
| D-ascendancies | [ascendancies/](ascendancies/README.md) | 1.0.1 | 268 | Full text of every 1.0 ascendancy notable and choice option, one page per ascendancy (27). |
| D-ladder | [ladder/](ladder/README.md) | 1.0.0c | 124044 | Dated poe.ninja snapshots: ascendancy shares, archetypes with supports/uniques/keystones, defences, passive tree heatmaps. |
| D-trade | [trade/](trade/README.md) | 1.0.0c | 9106 | Official trade site mod ids, item names and filters; tools/trade_link.py turns item text into a working trade link. |
| D-achievements-1_0 | [achievements-1_0/](achievements-1_0/README.md) | 1.0.1 | 113 | All 113 achievements and league challenges: name, objective, how many sub-items, every sub-item (e.g. Liberator's 131 bosses). |
| D-atlas-passives-1_0 | [atlas-passives-1_0/](atlas-passives-1_0/README.md) | 1.0.1 | 432 | All 432 1.0 atlas passive nodes: core tree and 6 league trees (Incursion = Temple), with kind and stat ids. |
| D-atlas-tree | [atlas-tree/](atlas-tree/README.md) | 1.0.1 | 281 | The atlas trees as the game draws them: the 281 nodes that can be taken, with their words, options, links, place and what opens them. |
| D-hideout-decorations | [hideout-decorations/](hideout-decorations/README.md) | 1.0.1 | 708 | All 708 hideout decorations that exist in PoE2, with the hash a .hideout file uses, category, cost kind, looks and the hideout it comes with. |
| D-game-constants-1_0 | [game-constants-1_0/](game-constants-1_0/README.md) | 1.0.1 | 261 | All 261 client GameConstants (stun, freeze, electrocute, ailment, culling, stealth, trap, party...). |
| D-world-areas-1_0 | [world-areas-1_0/](world-areas-1_0/README.md) | 1.0.1 | 558 | Every 1.0 client area (558): act, area level, kind, waypoint, bosses, connections, how hidden ones are reached. |
| D-wombgift-rates | [wombgift-rates/](wombgift-rates/README.md) | 1.0.1 | 627 | What each wombgift costs and gives: Hiveblood, points, logged births, lowest levels, labelled estimates. |
| D-wombgift-tree | [wombgift-tree/](wombgift-tree/README.md) | 1.0.1 | 238 | Every Genesis Tree node of four gifts: what it does, its text and the nodes it is linked to. |
| D-stonefist | [stonefist/](stonefist/README.md) | 1.0.1 | 413 | What each explicit glove modifier becomes on a Martial Artist with Way of the Stonefist. |
| D-pob-facts | [pob-facts/](pob-facts/README.md) | 1.0.1 | 14271 | What Path of Building's files say that no other table holds: the passive tree's drawing, gem ids, skill levels, which stats it counts. |
| D-keywords | [keywords/](keywords/README.md) | 1.0.1 | 911 | The game's own definition of all 911 keywords (Detonator Skills, Culling Strike, Bleeding...), one row each. |
| D-client-stats | [client-stats/](client-stats/README.md) | 1.0.1 | 30201 | All 30,201 stats of the client, the pieces that modifiers, passives and buffs are made of, by the client's own names. |
| D-buffs | [buffs/](buffs/README.md) | 1.0.1 | 3677 | All 3,677 buffs and debuffs of the client with the stats each gives, its limit, and the number for what a second one does. |
| D-conditions | [conditions/](conditions/README.md) | 1.0.1 | 144 | Every state the game's lines wait for (Surrounded, Blinded, Ignited, Low Life ...), with what makes or eases it and every line it switches on. |
| D-npc-dialogue | [npc-dialogue/](npc-dialogue/README.md) | 1.0.1 | 2650 | All 2,650 dialogue options of the client with their NPC, script and the quest flags that open, close or switch them off. |
