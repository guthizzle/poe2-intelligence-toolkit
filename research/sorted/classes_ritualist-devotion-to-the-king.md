---
id: S-0010
title: Ritualist hidden notable Devotion to the King (Queen's Procession)
summary: Hidden Ritualist node unlocked by Ritual Sacrifice on the Queen in the Mists corpse; 516 ladder Ritualists have it.
domain: classes
from: [R-0030, R-0031, R-0033, R-0034, R-0035, R-0036, R-0280, R-0281, R-0283, R-0284]
game_version: 1.0.0
status: curated
---

## Claims

- Devotion to the King (PassiveSkills 7495, graph 38813) grants Queen's Procession and carries
  QuestFlag 5708 `AscendancyHuntress3HiddenNotableUnlocked` with bool_359 = 1. The Movement Speed
  node before it (7486, graph 30100) carries the same flag; nothing else references the flag. (1.0.0) [R-0030]
- Path: Ritualist start 36365 -> 22661 Movement Speed -> 30233 As the Whispers Demand (grants Ritual
  Sacrifice) -> 30100 Movement Speed -> 38813 Devotion to the King, a dead end. (1.0.0) [R-0030]
- Inference (`confidence: unverified`): bool_359 means "hidden until the flag is set"; the same
  pattern gates Archon of Chayula (flag 5523) and Blood Mage Risen Flesh (flag 6358). [R-0030]
- The node, the flag, the skill, the Queen in the Mists monster, Queen's Ritual and Mysterious Rites
  all exist in 0.5.5 data. The string `RitualSacrificeConsumeQueen` "You have proven your Devotion to
  the King" is new in 1.0 (absent in 0.5.5.10, present from 1.0.0.2.4, ClientStrings 9620). (1.0.0) [R-0030]
- The Queen in the Mists (MonsterVarieties 1143, a Lythara variant) has a client hook no other
  Lythara variant has: `Targetable { queens_sacrifice = true }`, stat `queen_in_the_mists = 1`, and a
  `ritualist_death` state: value 1 keeps the corpse, otherwise the body is not rendered. (1.0.0) [R-0031]
- Ritual Sacrifice normally targets "the Corpse of a Rare Monster"; the Queen is a unique boss
  (MonsterUniqueT2Boss). Inference: `queens_sacrifice` is the exception that lets Ritual Sacrifice
  target her. (1.0.0) [R-0030, R-0031]
- The Queen spawns in a Queen's Ritual (RitualRuneTypes `Queen1`, level 65+), enabled by the atlas
  Ritual notable Mysterious Rites (stat 25805; "Traveller's Woe" nodes add +20 chance each). poe2db:
  Mysterious Rites "Requires defeating the Ritual Pinnacle Boss", 8% Queen's Ritual chance. (1.0.0) [R-0030, R-0034]
- Community: completing a Queen's Ritual can open the optional Queen fight; she drops Corrupted
  Idols. (1.0.0) [R-0033]
- Forum, 0.5: players could not unlock the node. One player killed the Queen in the Mists, the
  Bodach and the King in the Mists and sacrificed themselves in the Crux of Nothingness without
  result; they do not say they used Ritual Sacrifice on the Queen's corpse. (0.5) [R-0035]
- Forum, 0.5: the King in the Mists says "You are very devout" when offered a large tribute; Aoife's
  dialogue mentions a "Queen" title and a concubine of the King. (0.5) [R-0035]
- poe2wiki: datamined in 0.5.5, "appears to not be currently implemented"; the Queen in the Mists is
  a Ritual unique based on Lythara, introduced 0.5.0. [R-0036]
- The "two undiscovered secrets" quote often linked to this node is from a PoE1 3.29 interview, not
  PoE2. [R-0033]
- No web source (poe2db, metabot, exiledb, maxroll, ezg, mein-mmo) gives an unlock method as of
  2026-12-14. [R-0033, R-0034]

## Activation chain

Labels: [CONFIRMED] = shown by a cited client row or file (not an in-game test); [COMMUNITY] = web or player report; [INFERENCE] = reasoning. Confidence uses the harness terms (likely / unverified); no step is confirmed in game yet.

1. Play a Ritualist; allocate As the Whispers Demand (Ritual Sacrifice). [R-0030] [CONFIRMED] client data; likely
2. Unlock Mysterious Rites on the Atlas (needs the Ritual pinnacle kill per poe2db). [R-0030, R-0034] [CONFIRMED] node, [COMMUNITY] requirement; likely
3. Run Rituals in maps until one is a Queen's Ritual; complete it to start the Queen fight. [R-0030, R-0033] [CONFIRMED] spawn rows, [COMMUNITY] trigger; likely
4. Kill the Queen in the Mists as the Ritualist; check that her corpse stays (`ritualist_death` = 1). [R-0031] [INFERENCE] unverified: what sets the state is server-side
5. Use Ritual Sacrifice on her corpse. Expected message: "You have proven your Devotion to the King". [R-0030, R-0031] [CONFIRMED] string and hook exist; [INFERENCE] unverified that this is the trigger
6. The server sets flag 5708; Movement Speed (30100) and Devotion to the King (38813) appear. [R-0030] [INFERENCE] unverified
7. Spend 2 ascendancy points after As the Whispers Demand to reach Devotion to the King and gain Queen's Procession. [R-0030] [CONFIRMED] client data; likely

### 2026-12-21 sweep: unlock confirmed by ladder data

- poe.ninja (2026-12-20, level 90+): 516 of 2,262 Ritualists have Devotion to the King allocated and
  540 use Queen's Procession. A hidden node can only be allocated once unlocked, so the unlock works in
  1.0. [R-0283]
- poe2wiki (2026-12-15) and poe2db community note: use Ritual Sacrifice on the Queen in the Mists'
  corpse; chat shows "You have proven your Devotion to the King" and the node appears. [R-0280, R-0281]
- Mobalytics Gloomswarm Ritualist guide (2026-12-18) is built on Queen's Procession and gives the same
  chain (Bodach quest kill, Mysterious Rites, Ritual Tablets until a Queen's Ritual); commenters report
  "6 hours" and "4 maps" to find one. [R-0284]
- The poe2wiki "not implemented" note (0.5.5) is superseded. Point cost: client data puts the node
  after Movement Speed, so 2 points beyond As the Whispers Demand [R-0030]; ConquestCapped's "4 points
  on the movement branch" is unsupported. [R-0284]

## Conflicts

- poe2wiki "appears to not be currently implemented" [R-0036] vs the 1.0-only unlock string and the
  Queen corpse hook [R-0030, R-0031]. The wiki line likely dates from 0.5, when the string was absent.
- Swarm hit interval 0.5 s (outof.games) vs 0.3 s (poe2db) [R-0033, R-0034]; probably version drift.

## Gaps

Closed 2026-12-23:

- In secrets/secrets-1-0, section 1, with the working step chain. The server's exact condition, the 0.5 history and the unexplained Mysterious Rites number are not in any file we can read and change none of the steps. The King in the Mists route has no evidence: use the Queen.
