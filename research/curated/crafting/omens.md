---
id: crafting/omens
title: Omens: steering crafting currency (1.0)
summary: What every 1.0 crafting omen does to the next orb, essence or desecration, plus non-crafting omens and 1.0 removals.
domain: crafting
game_version: 1.0.1
confidence: confirmed
status: current
sources: [S-0031, S-0570, S-0600, S-0604]
updated: 2026-12-27
reviewed: pending
---

## In short

An omen does nothing on its own. **While it sits in your inventory**, it changes the next
use of one kind of currency, then is consumed. Ritual favours offer omens (the Queen's Ritual
has 10 extra in its first set), and Abyssal Depths chests can drop exclusive Abyssal omens.
Sinistral means prefixes, Dextral means suffixes. Text below is the game's. [S-0031]

## Crafting omens

| Next... | Omen | Effect |
|---|---|---|
| Chaos Orb | Whittling | removes the lowest-level mod |
| Chaos Orb | Sinistral / Dextral Erasure | removes only a prefix / suffix |
| Orb of Alchemy | Sinistral / Dextral Alchemy | maximum number of prefixes / suffixes |
| Regal Orb | Sinistral / Dextral Coronation | adds only a prefix / suffix |
| Exalted Orb | Greater Exaltation | adds two mods |
| Exalted Orb | Sinistral / Dextral Exaltation | adds only a prefix / suffix |
| Exalted Orb | Catalysing Exaltation | consumes all catalyst quality to favour that mod type |
| Orb of Annulment | Greater Annulment | removes two mods |
| Orb of Annulment | Sinistral / Dextral Annulment | removes only a prefix / suffix |
| Orb of Annulment | Light | removes only Desecrated mods |
| Alloy, Perfect or Corrupted Essence | Sinistral / Dextral Crystallisation | the removed mod is a prefix / suffix; not needed when the side the new mod goes on is full (crafting/essences, Steering) |
| Vaal Orb | Corruption | always changes the item |
| Divine Orb | Blessed | rerolls only implicits |
| Divine Orb (on a Rare) | Sanctification | Sanctifies: each mod x78% to x122%, then no more crafting |
| Orb of Chance | Chance | doesn't destroy the item |
| Orb of Chance | the Ancients | random unique of the same item class |
| Desecration | Sinistral / Dextral Necromancy | adds only a prefix / suffix |
| Desecration (weapon, jewellery; not ribs) | Sovereign / Liege / Blackblooded | guarantees an Ulaman / Amanamu / Kurgal mod; likely all three options are that lord's (see Pitfalls) |
| Desecration | Abyssal Echoes | reroll the revealed options once |
| Desecration | Putrefaction | replaces all mods with up to 6 unrevealed mods and corrupts |

## Sanctification odds

Each mod rolls its own x0.78 to x1.22 and most likely rounds to the nearest whole number, so level mods can pass their cap:
+5 levels become +6 in about 27%, stay in 45%, drop to +4 in 27%; +4 becomes +5 in about 22%. Runes keep their values.
Likely, from four items and saved listings; an older patch note says "rounds up". [S-0570]

## Other omens

Not crafting: Refreshment and Resurgence (refill flasks/charms or life, mana, ES at Low
Life), Amelioration (75% less XP loss on death), Answered Prayers (shrines), Secret
Compartments (strongbox reopens), the Hunt (Azmeri spirits), Reinforcements (rogue exiles),
Gambling and Bartering (vendors), and Sagas for Expedition logbooks. [S-0031]

## 1.0 changes

- **Removed from drops**: Omen of Chaotic Rarity, Chaotic Quantity, Chaotic Monsters and
  Chaotic Effectiveness (they made a Chaos Orb reroll a waystone avoiding one stat).
- Amanamu's Void Omens now only have a chance to drop; all Abyssal omens scale with item
  quantity but have a lower base chance. [S-0031]

## Pitfalls

- Homogenising Coronation and Exaltation (same mod type as an existing one) were removed in 0.4 and have no 1.0.1 price, though
  the client still names them. Older craft videos lean on them: those routes are dead. [S-0600]
- Lord omens: all three revealed options come from the named lord, so a lord with three or fewer mods on the side you force always
  offers the one you want. Likely: shown in 0.3 and in five 1.0 videos (bows, wands, maces, rings); the omen's text promises only one.
  What is sure on a base: `python tools/craft_rules.py "<base>" --lords`. [S-0600] [S-0604]
- Two omens that affect the same currency can both be in your inventory; how they combine
  is not stated in local data.
- Omen of Recombination still exists as client data, but the Recombinator is disabled.
