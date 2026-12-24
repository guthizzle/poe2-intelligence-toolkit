---
id: R-0693
title: 1.0.1 client, full NPCTalk sweep (2,650 rows), Misc reaction-flag setters, NPC lines keyed to items
summary: No live hidden dialogue; 226 rows off by NEVER_SET; Misc flags set only server-side; coin bosses and Thrax lines.
source_type: client-files
source_url: dat-export f583c80 (client 1.0.1.1.2) NPCTalk, NPCTextAudio, CharacterAudioEvents, CharacterEventTextAudio, QuestRewardOffers, QuestRewards, AssassinCoinQuests, ChooseOneUniqueNPCs, ClientStrings; 11785c7 NPCTalk (1.0.0c); patch-poe2.poecdn.com/1.0.1.1.2 metadata text (/tmp/a2/txt, 39,034 .ot/.arm/.tmd)
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: Claude research session (secrets sweep d1)
---

## Capture

Column use (heuristic CSV names): `[rid]_28` = required quest flags (the gate), `[rid]_44` = blocking flags,
`NPCTextAudioKeys` = the NPC's reply. `QuestFlag2` holds flag 72 on many ordinary rows (glyphs, Cadiro) and is not a
gate. The `BaseItemTypes` column is empty on all 2,650 rows: no dialogue line is gated on a held item by column; held
items gate only through `*Held` quest flags (quest items) or server-side checks.

**1.0.0c to 1.0.1.** Rows matched by NPC id, option and order: one change only. Row 2405 Varric "Gemling Army"
(Conquerors Act 5 mission 4) no longer needs `ConquerorsG5Mission1Complete`, only `PietyLetterRead`. No row was added,
removed, re-scripted or released from `NEVER_SET`.

**NEVER_SET rows: 226** (list in `npctalk-never-set-rows-1.0.1.tsv`). By NPC: Doryani 63 (old endgame quests, reward
books), Alva 38, Dannig 26, Gwennen 12, Rog 11, Zelina 11, Zolin 11, The Hooded One 8, Farrow 8, Tujen 7, Varric 5
([DNT] lines), Krillson 3 (`_no_rod`, `_have_rod` `ActivateFishingQuest()`, "Claim Fish Reward"), Navali 3 (card trade),
Elder Madox 3 (incl. 2012 "Eat The Fruit"; rows 2011/2013 of the same name are live), Sekhema Asala 3, Cedrus 2 ([DNT]),
and one each: Renly, Mortimer, Zarka, Desert Map, Shambrin, Oswald, Servi, Lorandis, Lurking Creature 1879 "Abyssal
Lich" (ascendancy line), Aoife 2158 "The Queen In The Mists", The Dreamer 2225 "Gift the Eye of Chayula", Ogham Village.

**Rows that open or grant something, gate not NEVER_SET** (the full list is the `script` column of
`npctalk-1.0.1-all.tsv`). Screens opened by dialogue: passive/atlas refunds, ascendancy change, bestiary, currency
exchange, gem reshaping, waypoints, hideouts, `LoreweaveExchange` (Dannig 1348 "A Garment of Rings", live; 1309
"Weave a Lore" NEVER_SET), `VerisiumSmithingWindow` (Farrow), async trade, `InstillingWindow` (Madox). No dialogue opens a
`UniqueExchange` screen. Class lines (Characters column): 26 rows, all lore except 2208 Monk "Monk Reveal"
(`Call(MonkReveal)`) and 2209 "Archon of Chayula" (sets `ChayulaAlternateSkin`, opens the passive tree). Ascendancy
lines: 2059 Doryani "Gemling Danger" (Gemling Legionnaire, lore), 1879 (NEVER_SET), 2209.

**Flags set by dialogue (91), searched by name in all 39,034 client text files.** All gate campaign or league
objects of their own quest (doors, roots, portals, detonators, minimap icons) or nothing in the client. None gates an
exchange, a hidden object or a reward outside its own quest. Three flags set by Act 5 Grand Arena glyphs
(2270 Aurelius, 2271 Ferox, 2273 Gideon; `ThraxAureliusHeard`, `ThraxFeroxHeard`, `ThraxGideonHeard`; glyph 2272 Vira
sets none) have no client reader; NPCTextAudio has matching Thrax lines `CyclopsMiniBoss_PreEmerge_Aurelius`
"Aurelius was a true champion... in every sense!", `_Ferox` "Ahhhh... Ferox... the best beast tamer the arena had ever
known...", `_Gideon` "Gideon... a vile romantic...".

**Reward offers on caches.** QuestRewards 205 (offer 139 `A5LumeriusLoot`, level 62) and 215 (offer 140
`A6BeastLoot`, level 66) are Prospero's Coin with quest flag `HasAssassinContracts` (7103) and fixed mods: Act 5
`AssassinCoinPrefixGloryGeneration1` + `AssassinCoinRunningAssault1`; Act 6 `AssassinCoinPrefixChaosResistance2` +
`AssassinCoinReaper1`. `AssassinCoinQuests` has 89 rows: a boss monster, the coin (BaseItemTypes 5921) and a per-boss
flag `AssassinCoinQuest<Boss>` (list in `assassin-coin-bosses-1.0.1.tsv`): campaign bosses Acts 1-6, the Trialmaster,
Zarokh, Arbiters of Ash and Divinity, the Aberration, Uhtred, Medved, Vorana, Bodach, King in the Mists (two rows),
Tul, Esh, Xesht, Tangmazu, Tasgul, Vandroth, Kulemak, Xipocado, Atziri, the three Conquerors warlords, Lady Elswyth
(flag `...Sevira`). Ekbab and Iktab share one flag. Row 48 is "[DNT-UNUSED] Ice Wendigo".

**Misc reaction events** (CharacterAudioEvents 1781-1801; `misc-reaction-events-1.0.1.tsv`). Flags: Misc_01
`BanditLordsBandGoldFoundAudio`, Misc_02 `BanditLordsBandGoldGambledAudio`, Misc_06 `UniqueExchange2Used`, Misc_07
`UniqueExchange3Used`, Misc_08 `FieryAbsolutionAcquiredAudio`, Misc_11-13, 15, 17-20 flags named after the event.
Misc_03, 04, 05, 09, 10, 14, 16, 21 have no flag. Case-insensitive search of all 39,034 client text files for every
flag name, `Misc_<n>`, `BanditLord`, `FieryAbsolution` and `UniqueExchange`: no hit except Perennial King voice lines
(`MiscAttack`). The only client script tied to an exchange is the Dreamer's back-room object (`chayula_spoken_to`).
No item named Bandit Lord's Band or Fiery Absolution exists in Words or BaseItemTypes.

**NPC lines keyed to an item.** NPC `_Misc_` lines exist for three NPCs only: Chayula_Misc_One_A-C/Two/Three (Eye of
Chayula), Hinekora_Misc_One-Three (Hinekora's Sight), Kalandra_Misc_One/Two_A/Two_B/Three plus the new 1.0.1
`Misc_WildLine`. Other item lines: `Swordmaster_ListSwordSecret`; 147 `CadiroOn<Item>` lines for the MTX hideout
Cadiro (NPC 250, `Metadata/NPC/Epilogue/CadiroHideout`), 31 of whose items are in the 1.0 unique list (Eye of Chayula,
Hinekora's Sight, Mageblood, Headhunter, Atziri's Rule, Kaom's Heart, Tabula Rasa and others;
`cadiro-item-lines-1.0.1.tsv`); `Tang_Unique` ("Do you wear every unwashed garment..."). Only 1.0.1 addition to
NPCTextAudio: `Misc_WildLine` (row 29884). Cadiro's dialogue also has "Trade Divination Cards" (row 39, no gate) and
"[DNT-UNUSED] Disenchant Items"; BaseItemTypes has one divination card (Brother's Gift) and HideoutNPCs does not list
Cadiro.

**Other switched-off finds.** Krillson's fishing mission room exists (`ExtraTerrainFeatures` 0 `MissionFish`,
`terrain/missions/fish/mission_room.arm`) and his "Fishing" line 3 needs only `MapMission-Progressed`, but the rod and
reward lines are NEVER_SET and no fishing rod is in the 1.0 unique list. The bird-level standing stones
(`doodads/maps/birdlevel/stonehengeact1-6.ot`, Targetable `required_quest_flag = "NEVER_SET"`) are named
"[DNT-UNUSED] Avian Sigel - The Pale One / Golden One / Colorful One / Tiny One / ??? / ???" (ClientStrings 8508-8513);
their portal (`BirdPortal`, opens at `ritual_progress` 6) is placed in Act 1 Hunting Grounds `1_11/rooms/landmark.arm`.

## Capture notes

Client data only; nothing tested in game. What fires a Misc event, picks Thrax's pre-fight line or grants an Assassin
coin is decided on the server, so those links are read from names. The heuristic column names are guesses; the gate
column was checked against known cases (row 2225 lists flag 72, Krillson's rod lines). The `.otc` client files were not
in the extraction, but PoE2 `.ot` files carry their client sections inline.
