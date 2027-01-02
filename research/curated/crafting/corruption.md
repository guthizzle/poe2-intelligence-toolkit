---
id: crafting/corruption
title: Corruption and the Vaal tools (1.0)
summary: Vaal Orb outcomes on equipment, uniques, gems and waystones, what you can still do to corrupted items, and 1.0 changes.
domain: crafting
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0031, S-0238, S-0254, S-0255, S-0541, S-0571, S-0617, S-0620]
updated: 2027-01-02
reviewed: pending
---

## In short

A **Vaal Orb** corrupts an item and changes it unpredictably. A corrupted item can't be
changed by most crafting, but there is no penalty for wearing it. Corruption is the gamble
at the end of a craft: it can add a red **corruption enchantment**, an extra socket, reroll
mods, or do nothing. A few Vaal tools work only on corrupted items. [S-0031]

**Runes and other socketables still go into a corrupted or sanctified item**, into the sockets it has.
Quality, a new socket, an anointment and crafting don't; on a corrupted one only the tools below do more
(one player's statement, no test). So buy a corrupted copy when nothing but runes has to go in: it can be
cheaper. [S-0620]

## Outcomes (community text)

| Item | Possible results |
|---|---|
| Non-unique equipment | no change; reroll up to half its explicit mods; add a corruption enchantment; add a socket to a martial weapon or armour past the normal limit |
| Unique equipment | no change; every mod value x0.78 to x1.22; corruption enchantment; extra socket |
| Skill gem | no change; level +1 or -1 (can pass max); support socket +1 or -1 |
| Waystone | no change; tier +1 or -1 with new mods; one half of its mods rerolled into the other (all prefixes or all suffixes); extra mods, up to 5 + 5 (guides, endgame/tablets-and-juice). Corrupting a tier 15 is the only way to get a **tier 16** |

Corruption enchantments come from a pool per item class and item level and don't replace
other enchantments (runes and soul cores don't replace them either). Omen of Corruption makes
the next Vaal Orb always change the item. [S-0031]

**Weights.** Every corruption enchantment has spawn weight 1, so each enchantment a base can get
is equally likely (boots: 8 boot enchantments; amulets, rings, belts 12; helmets, gloves, body
armour 7; an item also takes rows from its other tags). The weights of the outcome types (no
change, reroll, enchant, socket) are server-side; community guides give about **25% each** for
gear, uniques and gems, with no sample (`unverified`). Unique jewels: about 50% no change
(community). [S-0238]

## Tools for corrupted items (game text)

| Tool | Does |
|---|---|
| Architect's Orb | modifies a corrupted equipment or jewel item unpredictably, or destroys it |
| Orbs of Sacrifice: Yaomac's (weapon, quiver), Kopec's (armour), Kamasa's (amulet, ring, belt), Yugul's (jewel) | upgrade the corruption enchantment on a Rare and remove a random mod |
| Vaal Cultivation Orb | replaces up to 2 mods on a corrupted Vaal unique; turns any other unique, or an uncorrupted one, into a different corrupted unique of its class. Odds unpublished; plan on one orb per copy [S-0254] |
| Crystallised Corruption | modifies a corrupted skill gem, may destroy it |
| Core Destabiliser | modifies a soul core, may destroy it |
| Ancient Infuser | modifies a tablet and corrupts it |
| Vaal Armourer's / Blacksmith's / Arcanist's / Catalysing Infuser | quality up to 10% over the maximum, with a chance to corrupt. Odds unpublished; one maker's belief, not counted (`unverified`): none at 20%, then 5% more for each point, so 30% is reached 1 in 15 times [S-0617] |

Other sources of corrupted items: corrupted strongboxes, Trial of Chaos rewards, and the
one-use corruption altar in Act 3 Jiquani's Sanctum (community text). [S-0031]

## 1.0 changes

- Headhunter can roll a special corruption enchantment that replaces one specific stolen mod
  with another.
- Strugglescream (amulet) can now corrupt into a Rare.
- Vaal Cultivation Orb pool gained life-loss mods and lost two mana-scaling spell mods; it
  can't remove the lose-all-power-charges mod. [S-0031]

## Modifier limits for planned gear

- **An upgraded enchantment costs a modifier.** A rare upgraded with an Orb of Sacrifice has at
  most **5** modifiers, a jewel at most **3**. Six modifiers plus a value such as +75% to one
  resistance on boots, +2 to Level of all Skills on an amulet or 50% critical damage on a ring
  can't exist. [S-0255]
- The orb should upgrade the enchantment the item already has, and never removes a fractured mod: two guides and
  a player, not proven. Pay for +1 enchantments only as if it might fail. [S-0541] Listings of 1.0.1 point the same way: it
  keeps the type and, with two enchantments, upgrades one per orb (inference). [S-0571]
- With all six modifiers, only the basic values fit: +25%, +1 and 20% in those examples. [S-0255]
- Uniques can't be upgraded, so they get basic values only. [S-0255]
- An amulet's "+20% to Maximum Quality" uses a prefix; the Breach Ring has it as an implicit. [S-0255]
- One "Legacy of ..." rune per character, whatever the slot. [S-0255]

## Pitfalls

- Outcome-type odds are community estimates (about 25% each), not data. Don't promise an outcome.
- Fractured, Mirrored and Sanctified items also block most crafting.

## Open questions

None open.

- In-game check (outcome weights): Vaal 100+ cheap magic or rare armour pieces of one base
  (no Omen) and tally no change / reroll / enchant / socket; four results near 25 each confirm
  the community split.
