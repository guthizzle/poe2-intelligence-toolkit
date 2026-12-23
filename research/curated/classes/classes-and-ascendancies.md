---
id: classes/classes-and-ascendancies
title: Classes and ascendancies (1.0)
summary: 10 classes, 27 ascendancies, starting attributes, life and mana, and the trial runs behind the 8 points.
domain: classes
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0022, S-0228]
updated: 2026-12-22
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

PoE2 1.0 has **10 playable classes** and **27 ascendancies** (26 plus Abyssal Lich,
an alternate Lich). Duelist and Shadow are new in 1.0. Every class shares one passive
tree and starts at a different point on it; the class sets the starting attributes
and which ascendancies it can take. A character earns **8 ascendancy points** in four
steps of 2 from the Trial of the Sekhemas or the Trial of Chaos, and cannot change
ascendancy afterwards (Lich and Abyssal Lich are the exception). [S-0022]

Full notable text: dataset `D-ascendancies` (`data/ascendancies/`, one page each).
What the ladder plays: `meta/ladder-1-0`.

## Classes and ascendancies

| Class | Start str/dex/int | Level 1 life / mana | Ascendancies |
|---|---|---|---|
| Warrior | 15 / 7 / 7 | 58 / 48 | Titan, Warbringer, Smith of Kitava |
| Duelist (new 1.0) | 11 / 11 / 7 | 50 / 48 | Master at Arms, Knight |
| Mercenary | 11 / 11 / 7 | 50 / 48 | Tactician, Witchhunter, Gemling Legionnaire |
| Ranger | 7 / 15 / 7 | 42 / 48 | Deadeye, Pathfinder |
| Huntress | 7 / 15 / 7 | 42 / 48 | Amazon, Spirit Walker, Ritualist |
| Shadow (new 1.0) | 7 / 11 / 11 | 42 / 56 | Assassin, Infiltrator |
| Monk | 7 / 11 / 11 | 42 / 56 | Martial Artist, Invoker, Acolyte of Chayula |
| Witch | 7 / 7 / 15 | 42 / 64 | Infernalist, Blood Mage, Lich (or Abyssal Lich) |
| Sorceress | 7 / 7 / 15 | 42 / 64 | Stormweaver, Chronomancer, Disciple of Varashta |
| Druid | 11 / 7 / 11 | 50 / 56 | Oracle, Shaman |

Level 1 life and mana are before gear and passives: life = 16 + 12 per level
+ 2 per Strength, mana = 30 + 4 per level + 2 per Intelligence (client base
16 / 30 for every class, PoB formula) [S-0228].

Marauder and Templar exist in the data but have no tree start and no ascendancies in
1.0. [S-0022]

Baselines every class shares (client constants): +12 life, +4 mana and +6 accuracy per
level and no attributes per level; maximum resistances 75%, maximum physical damage
reduction 90%, base maximum block 50%, 3 endurance, frenzy and power charges, +100% base
critical damage bonus, 2 weapon sets. [S-0022]

## Ascendancy points

| Points | Trial of the Sekhemas | Trial of Chaos |
|---|---|---|
| 1st 2 | Balbala's Barya, 1 floor (Act 2, area 22; Balbala drops it in Traitor's Passage) | Chimeral Inscribed Ultimatum, 4 trials (Act 3 Chimeral Wetlands; Temple of Chaos area 38) |
| 2nd 2 | Djinn Barya, 2 floors (area level 45+) | Inscribed Ultimatum with 7 trials (area level 60-74) |
| 3rd 2 | Djinn Barya, 3 floors (area level 60+) | Inscribed Ultimatum with 10 trials (area level 75+) |
| 4th 2 | Djinn Barya, 4 floors (area level 75+) | 10 trials plus Cowardly, Deadly and Victorious Fate, then the Trialmaster |

The floor and trial-count thresholds are client data: Sekhemas floors open at
Barya area level 1 / 45 / 60 / 75, and an Ultimatum has 4 trials below area 60,
7 at 60-74 and 10 at 75+. Which run gives which step comes from 1.0 guides, so
the mapping is `likely` [S-0228]. The older wiki levels for Sekhemas floors 2 and 4
(38, 80) don't match the client and are out of date; no 1.0 patch note mentions a
change [S-0228]. Without Cruel, 7-trial Ultimatums only exist from area 60
(end of Act 5, Act 6, maps). The 1.0 campaign has no guaranteed Djinn Barya
(the Early Access interlude bosses are gone) [S-0228]. The first 6 points
can still come before maps through the Sekhemas, with a 60+ Djinn Barya
dropped in late Act 5 or Act 6. Ascendancy skills level with the character, and meta gems cannot hold them.
[S-0022]

## Abyssal Lich

An alternate Lich with five notables shared and four switched: Umbral Well for
Necromantic Conduit (Skeletal Minions grant **Umbral Souls** instead), Steward of
Kulemak for Price of Power (Power Charges trigger **Abyssal Apparition**), Unwilling
Offering for Blackened Heart, and Rupture the Flesh for Rupture the Soul
(`D-ascendancies/abyssal-lich`). A Lich swaps between the two by taking Kulemak's
Invitation (reward of the endgame quest Abyssal Power) to the Well of Souls and using
the urn at the end of The Black Cathedral. [S-0022]

## Pitfalls

- Ascendancy choice is permanent; nodes can be refunded, the ascendancy can't be
  changed (Lich/Abyssal Lich excepted).
- 1.0 turned multi-choice nodes into lists; characters made before 1.0 must reselect.

## Open questions

None open. In-game check for the Chaos second step: with 2 points, run a
4-trial Inscribed Ultimatum (area below 60) to the end; if you get the
ascend prompt for points 3-4, 4 trials also count (one guide says so),
otherwise the 7-trial key is required.
