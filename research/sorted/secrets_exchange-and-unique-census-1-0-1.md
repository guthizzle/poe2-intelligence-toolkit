---
id: S-0586
title: Exchanges 5 and 7 off-switch check, Elysium-Azmadi lore link, unusual uniques (1.0.1)
summary: No off switch on exchange 5; exchange 7's Requiem has no mods (likely unfinished); Azmadi bears Zarokh's gift.
domain: secrets
from: [R-0696, R-0670, R-0672, R-0673]
game_version: 1.0.1
status: open
---

## Claims

- Exchange 5 has no off switch in the client: no dialogue, no NEVER_SET, output slot 2x4 unconditioned; the input (Sacred Flame) drops. Inference: the 2x4 output and the unused `UniqueExchange5Output1` condition point to a two-hand item, possibly Edge of Confluence. (1.0.1) [R-0696]
- Doryani's NPCTalk 1151/1152 flags (ActivateMechanism, MechanismTalk) belong to the Arbiter of Divinity unlock (precursor computer, Atlas gate) and touch no item. (1.0.1) [R-0696]
- The Arbiter arena's only player-interactable server object is "The Fourth Edict" (SacredFlameInteractionLocation); its interactable state is server-set. Theory: the best place to try exchange 5 (before starting the fight, carrying Sacred Flame). (1.0.1) [R-0696]
- Exchange 7: Requiem, the likely output, has no base and no mods on poe2db, while Echo of Kalandra (also unobtained) does. Off-switch signal: likely unfinished/off (about 70%). (1.0.1) [R-0696, R-0673]
- Lore: Elysium is "Zarokh's gift" to Azmadi, the Faridun Prince (glyph and flavour). Azmadi is the boss of the Sacred Reservoir map, whose boss room holds a server-only "Grand Barya" pedestal. New candidate opener for exchange 7, beside Zarokh (Sekhemas floor 4). Theory. (1.0.1) [R-0696]
- Bloodvials replace "a suffix modifier of your choice", which a unique cannot offer: Mageblood "of Blood" via Bloodvial is unlikely (about 80% false). (1.0.1) [R-0696]
- Hidden Items (class 62) are MTX placeholders and Gambler bases: no secret. (1.0.1) [R-0696]
- Uniques with stash row and gold but no PoB or poe2db entry (The Immortan, Husk of Dreams, Horns of Bynden, Aerisvane's Wings, Brynabas, Infernoclasp, Splinter of Loratta, The Dancing Mirage, Kingsguard) already existed in 1.0.0c; source unknown. (1.0.1) [R-0696]

## Conflicts
- Exchange 7 place: Sekhemas floor 4 / Zarokh (S-0572) vs Sacred Reservoir / Azmadi (this note). Neither has a client opener.

## Gaps
- Trade/ninja counts for the census names (not looked up: trade site off-limits).
- What sets `interactable` on The Fourth Edict, and whether the Grand Barya is targetable in the map.
