---
id: items/uniques-explained
title: Uniques: how they work and how to judge one
summary: How uniques roll, what can change them, how to look one up, how to judge one for a build, and what 1.0 changed.
domain: items
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0559, S-0530, S-0244, S-0255, S-0568]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

A unique has a fixed set of modifiers on a fixed base; only the numbers roll, inside printed ranges. Its worth to a build is
a rule no rare can have, so ask what it replaces: a rare in that slot brings life, resistances and rarity that a unique
usually doesn't. `data/uniques` has the text of all 517, bar five whose modifiers nobody has published [S-0559].

## How it works

| You want to | Do this |
|---|---|
| Get one | Most drop anywhere; some from one boss only: [unique-sources](unique-sources.md). An Orb of Chance on a Normal item of its base can make one |
| Improve the numbers | Divine Orb, within the ranges |
| Go past the range | Vaal Orb: each value x0.78 to x1.22, or an enchantment, or a socket; it can also do nothing or harm: [corruption](../crafting/corruption.md) |
| Swap modifiers | Vaal Cultivation Orb: replaces up to two on a corrupted Vaal unique (what can come: `cultivated_mods`, on 48 uniques). Any other unique, and a Vaal unique that isn't corrupted, turns into a different one |
| Better base | A Runemastered version, at the Verisium Anvil; it prices above the plain one |
| Add or remove a modifier | Not possible. Uniques take no Exalted, Chaos, Essence or desecration; corruption upgrades give them basic values only [S-0255] |

**Old copies.** An item from before 1.0 keeps its old text, unless the patch note says a Divine Orb updates it [S-0559].

## Look one up

- By name: `python tools/find.py "<name>"`. By slot or mechanic: `data/uniques/by-slot/`, `data/uniques/by-mechanic/`.
- Lines that differ between copies (Mageblood's legacies, Grip of Kulemak) are in the record's `some_copies`.
- Price: ask for the roll you need. A price for "any roll" is the price of the worst one.

## Judging one for a build

1. Name the line you are buying it for, and check that the build meets its condition as often as you count it.
2. Price the slot: what would the best rare give in damage, life, resistance and rarity?
3. Check that PoB reads the line (`python tools/ledger.py corrections "<name>"`). A line PoB can't read counts as nothing,
   and one it reads as always on can count for too much: [worked-examples](../build-craft/worked-examples.md).
4. Check the downside line against every other item: resistances, charms, Spirit.

## What 1.0 changed

66 new, 49 reworked, 67 rebalanced, and 50 changed without a note [S-0559]. Another 29 are named in the notes without saying what kind of change. List: `data/uniques/changes-0_5-to-1_0.md`.
A guide older than December 2026 may describe a different item. For poison and chaos builds [S-0559]:

| Unique | Now |
|---|---|
| Splinter of Lorrata | "Poison inflicted with this weapon is Necrotic": this weapon's poison only |
| Icefang Orbit | 25-35% increased Magnitude of Poison; its chance to poison is gone |
| Quatl's Molt | Grants Serpent Bearer; "Cannot be Poisoned" |
| Nebuloch | Consumes an Endurance Charge to gain 150% of damage as extra Chaos |
| Palm of the Dreamer | 100% reduced Spirit |
| Pragmatism | +17% Chaos Resistance; "Charms cannot be Used" |

## Pitfalls

- Patch-note names and game names differ for seven of them: [unique-sources](unique-sources.md).
- Scarce isn't the same as valuable: value comes from builds that need it [S-0244].

## Open questions

- What Gatecrasher, Graveturn Bell, Requiem, Silver Wolves Heirloom and Zalatl's Ire do: unknown. Not in poe2db, PoB or
  poe.ninja's listings. Gatecrasher and Zalatl's Ire can drop since 1.0.1 [S-0568], so listings will show them.
