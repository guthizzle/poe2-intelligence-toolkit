---
id: S-0225
title: Flask re-use while active, and the charm slot cap text
summary: Second flask use queues by default (game text "do not Queue"); glossary charm "capped at 3" is stale, cap 6.
domain: mechanics
from: [R-0051, R-0251, R-0253, R-0255]
game_version: 1.0.0
status: curated
---

## Claims

- Pathfinder notable Enduring Elixirs: "Life Flask Effects are not removed when Unreserved Life is Filled / Life Flask Effects do not Queue". (1.0.0) [R-0253]
- Stat `mana_flask_effects_not_removed_at_full_mana`: "Mana Flask Effects are not removed when Unreserved Mana is Filled / Mana Flask Effects do not Queue". (1.0.0) [R-0253]
- Those lines only make sense if, by default, a life or mana flask used while its effect runs is queued behind it. (1.0.0, inference from game text) [R-0253]
- Community 1.0 guide: "Drinking again while a flask is active does not stack the healing; the second use starts after the first one ends." (1.0.0) [R-0255]
- Glossary Flask entry says nothing about re-use while active. (1.0.0) [R-0251]
- Glossary Charm entry: "The maximum number of Charm slots is capped at 3." (1.0.0 client) [R-0251]
- Community 1.0 guide: charm slot maximum 6; two charms of the same type don't fire together; a charm can't reactivate while its buff is active. (1.0.0) [R-0255]

## Conflicts

- Glossary "Charm slots capped at 3" [R-0251] vs official 1.0 notes "up to a maximum of 6 Charm Slots (previously 3)" [R-0051]. The glossary sentence names slots, so it is the pre-1.0 cap, not a limit on active charms.

## Gaps

- Whether a queued use spends its charges at once or when it starts (not stated anywhere found).
