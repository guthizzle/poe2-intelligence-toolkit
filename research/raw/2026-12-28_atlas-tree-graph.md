---
id: R-0719
title: The atlas tree as the newest client draws it, and two league tree guides
summary: 281 nodes that can be taken, points per tree, what opens them, no import in the .build format; guide orders.
source_type: client-files
source_url: https://patch-poe2.poecdn.com/ metadata/atlasskillgraphs/atlasskillgraph.psg, client 1.0.1.2.2
retrieved: 2026-12-28
game_version: 1.0.1
captured_by: atlas tree job, 28 December 2026
---

## Capture

Client 1.0.1.2.2, file `metadata/atlasskillgraphs/atlasskillgraph.psg`, joined to PassiveSkills, AtlasPassiveSkillSubTrees and ClientStrings of the pinned
export, node texts from https://poe2db.tw/data/atlas-skill-tree/1.0/data_us.json. The whole result is the dataset `atlas-tree`.

- 281 nodes, 300 links. Nodes that cost a point: Core 75, Incursion 36, Ritual 36, Abyss 35, Breach 32, Delirium 31, Expedition 24. Core has 5 more that cost
  nothing, each opened by a unique map.
- The core tree is one connected tree of 75 nodes for 75 points.
- "Requirement" texts on core nodes: 28 none, 15 "Requires completing the Eastern or Western Gateway", 27 "Requires completing the Burning Monolith", one each for the
  Western Enigma Chamber, the Eastern one, either of them, the Matriarch Halls, the Patriarch Halls and "Requires defeating the Precursor Fortress Pinnacle Boss".
- No node of the Delirium tree is called "I'm not afraid of you!". A row of that name is still in PassiveSkills, outside the graph.
- Delirium node "I know your childhood fears…": 20% of Liquid Emotions found become Ancient ones.
- Grinding Gear Games' description of the `.build` file (https://www.pathofexile.com/developer/docs) names passives, skills and inventory slots of a character. It has no
  field for atlas passives.

Guides read the same day, both by ConquestCapped (blog posts, game version 1.0):

- Breach tree: Moment of Risk and Shape the Chains first, Breeding Program set to Lavish, the Hive nodes late, Frantic Invasion last.
- Delirium tree: options picked on that tree can't be undone.

Official exchange feed, 28 December 2026, 07:00 UTC: Concentrated Liquid Isolation 3.94 div, Ancient emotions about 0.135 div.
Official exchange feed, same hour: Perfect Essence of Battle 0.090 div, Perfect Essence of Enhancement 0.034 div.

## Capture notes

The graph, conditions and counts are client data. The guides are one creator's opinion. That Delirium's options are final comes from the guide only: the client text doesn't say so.
