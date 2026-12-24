---
id: R-0692
title: 1.0.1 client, NEVER_SET in object files; none in the Echo of Kalandra chain or the other exchanges
summary: NEVER_SET switches off objects too (ship helm, standing stones); no Echo, Makoto, Hinekora, Sacred Flame file uses it.
source_type: client-files
source_url: patch-poe2.poecdn.com/1.0.1.1.2 metadata .ot/.arm/.tmd (39,034 files); dat-export f583c80 NPCTalk.csv
retrieved: 2026-12-24
game_version: 1.0.1
captured_by: Claude research session
---

## Capture

Files using `NEVER_SET`: act4 town `shiphelm.ot` and the birdlevel `stonehengeact1-6.ot` (Targetable
`required_quest_flag = "NEVER_SET"`), hideout `navalinew.ot` (`block_league_flag`), expedition `dannig.ot`
(`serialisation_start_flag`), `ritualwendigobuildableeffigynonquest.ot`, `servichildzigguratencampment.ot`.
None of the Echo of Kalandra chain's objects (ForgeController in vaalfoundry boss.arm/boss_small.arm, CausewayEnd in
uniquelake mirror.arm, AbyssWell2, ArbiterMicrowave2) use it. The chain has no NPCTalk dialogue row. No NPCTalk row
for Makoto, Hinekora's Will, Sacred Flame, Elysium or Requiem exists.

## Capture notes

GGG said Echo of Kalandra is off (R-0690); nothing in the client shows how, so it is switched off on the server.
