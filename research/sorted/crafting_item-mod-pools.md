---
id: S-0018
title: How item mod pools are defined in the 1.0 client data
summary: Spawn-tag first-match rule, ilvl gating, tiers, weights and special pools for item mods, 1.0.0.
domain: crafting
from: [R-0038, R-0039, R-0261, R-0262, R-0650]
game_version: 1.0.0
status: curated
---

## Claims

- A mod's spawn weights are an ordered tag list; the first tag the base has decides the weight,
  so a `default 0` entry ends the list (1.0.0, client 1.0.0.4) [R-0038]. Unverified as a rule in
  game; it reproduces poe2db's pool sizes for 71 of 87 pools [R-0039].
- A mod's `required_level` is the minimum item level for it to roll; tiers of one family are
  separate mods at rising levels (e.g. 13 life tiers on body armour from level 1 to 80) (1.0.0) [R-0038].
- The client export only flags eligibility (weights 1 or 0); poe2db shows weights such as 1000,
  500 and 250 for about half the pools (1.0.0) [R-0038, R-0039].
- Desecrated (Abyss) mods are their own domain and carry `ulaman_mod`, `amanamu_mod` or
  `kurgal_mod` tags after a `default 0`, so those tags never change who can roll them (1.0.0) [R-0038].
- Conquerors-domain mods (poe2db calls the list "Bloodmark") roll by slot tags like other mods
  and are separate from normal prefixes and suffixes (1.0.0) [R-0038, R-0039].
- Corruption upgrades are generation `unique` mods tagged `upgraded_corruption_mod`; jewel
  versions carry only a `default` tag and poe2db lists them on jewels only (1.0.0) [R-0038, R-0039].
- 1.0 adds tag-gated pools that no base carries: `soul`, `chronomancy`, `marksman`, `decay`,
  `berserking`, `destruction`; poe2db lists them per slot (1.0.0) [R-0038, R-0039].

- Minion life recovery flask mods (FlaskHealsMinions1-5, "Grants (51-56)% ... (75-80)% of Life
  Recovery to Minions", levels 10/28/46/64/82) spawn on `life_flask` only; mana flask bases carry
  `mana_flask, flask, default`. poe2db's own record of those mods on its Mana Flasks page has
  `spawn_no: ['life_flask', 'default']`: the page shows the shared flask list, not what can roll. (1.0.0) [R-0261, R-0262]
- The six tag pools are opened by six Aldur "rune-warping" socketables (client
  `Metadata/Items/SoulCores/RuneWarping*`, drop level 65, limited to 1, socket-bound, cannot be
  removed): Uhtred's Sidereus, boots, chronomancy; Kolr's Hunt, gloves, marksman; Vorana's Carnage,
  helmets, berserking; Thrud's Might, weapon, destruction; Medved's Tending, body armours, soul;
  Katla's Gloom, gloves, decay. Each says "<slot>: Can roll <X> modifiers" plus a small Bonded bonus.
  poe2db lists them as Runeshape combinations (Kolr's Hunt "Lv70+"). (1.0.0) [R-0261, R-0262]
- poe2db shows spawn weights for daggers since 2026-12-23 at the latest (25 to 1100, all 157 modifiers); on
  2026-12-15 it had none. None of the weights it already showed changed. (1.0.0) [R-0650, R-0039]

## Conflicts

- Resolved 2026-12-21: Mana Flasks: poe2db lists 5 "Grants (x)% of Life Recovery to Minions" mods [R-0039]; the
  client spawn tags exclude them from mana flasks [R-0038]. poe2db's own spawn tags for them are
  life_flask only [R-0262], so they cannot roll on Mana Flasks.

## Gaps

Closed 2026-12-23:

- Weights: poe2db added daggers and changed no weight it already had [R-0650]. The classes neither site covers are listed in data/item-mods/README.md and read "unknown". Rolling such a base many times and counting would measure them.
- Essences: Lesser to Greater need a Magic item and add their mod, Perfect and special ones remove a random mod of a Rare first (crafting/essences). A Crystallisation omen picks the side (crafting/omens). The pick itself is made on the server.
