---
id: crafting/currency
title: Crafting currency and what each orb does (1.0)
summary: Every basic 1.0 crafting orb: what it does, drop levels, Greater/Perfect tiers, quality, socket limits.
domain: crafting
game_version: 1.0.0
confidence: confirmed
status: current
sources: [S-0031, S-0237, S-0018]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

PoE2 crafting is mostly **adding and swapping mods one at a time**. Normal items become
Magic with Transmutation (1 mod) and gain a second with Augmentation; Regal makes them Rare
(+1 mod); Exalted adds mods to a Rare; Chaos swaps one random mod for another; Annulment
removes one. There are no reroll-everything orbs like PoE1's Alteration or Scouring.
**Greater** and **Perfect** versions do the same thing but only roll mods at or above a
minimum modifier level, so they skip low tiers. Omens (crafting/omens) steer these orbs.
Item text below is the game's own. [S-0031]

## The orbs

| Currency | Works on | Does |
|---|---|---|
| Orb of Transmutation | Normal | Magic with 1 mod |
| Orb of Augmentation | Magic | adds 1 mod |
| Regal Orb | Magic | Rare, adds 1 mod |
| Orb of Alchemy | Normal or Magic | Rare with 4 random mods |
| Exalted Orb | Rare | adds 1 mod |
| Chaos Orb | Rare | removes 1 random mod, adds 1 random mod |
| Orb of Annulment | Magic or Rare | removes 1 random mod |
| Orb of Chance | Normal | becomes a random unique of the base, or is destroyed |
| Divine Orb | any | rerolls the numbers of its mods |
| Fracturing Orb | Rare with 4+ fracturable mods | locks a random mod forever (fractured) |
| Hinekora's Lock | any | shows the result of the next currency before you use it; any change clears it |
| Mirror of Kalandra | any | makes a Mirrored copy (copies can't be crafted) |
| Vaal Orb | any | corrupts it (crafting/corruption) |

Minimum modifier level of the tiered versions:

| Orb | Greater | Perfect |
|---|---|---|
| Transmutation, Augmentation | 44 | 70 |
| Regal, Exalted, Chaos | 35 | 50 |

## Quality, sockets, gems

- Quality: Blacksmith's Whetstone (martial weapons), Arcanist's Etcher (wand, staff,
  sceptre), Armourer's Scrap (armour), Glassblower's Bauble (flasks), Gemcutter's Prism
  (skill gems). Breach **Catalysts** add quality to rings and amulets (Refined ones to jewels)
  that boosts one type of mod (life, fire, attack...) and replaces other quality.
- **Artificer's Orb** adds an augment socket to a martial weapon, wand, staff or armour.
  Socket counts per base: **1** on helmets, gloves, boots, shields, foci, wands, sceptres and
  one-handed weapons; **2** on body armours, staves, bows, crossbows, talismans and two-handed
  weapons; none on rings, amulets, belts, quivers. An **Exceptional** item ("an additional
  Augment Socket", game text) and a Vaal corruption socket each add 1, so the hard cap is **3**
  (one-handed/small armour) or **4** (body/two-handed), as in PoB's base data. Base counts are
  community text; the caps are PoB data (`likely`). [S-0237]
  Augments (runes, soul cores, idols) can be swapped for others but not taken out; **Orb of
  Extraction** destroys the item and returns its augments unless they are socket-bound.
  What each augment grants: `D-item-mods` (`data/item-mods/socketables.md`).
- **Jeweller's Orbs** set a skill gem's support sockets to 3 (Lesser), 4 (Greater) or 5
  (Perfect).
- **Fluxes** (Blazing, Chilling, Crackling, Void) turn one random resistance mod into fire,
  cold, lightning or chaos resistance; Perfect Flux sets an item's skills to level 20. [S-0031]

## Where orbs drop

An orb can drop only in areas at or above its **drop level** (client): Transmutation,
Augmentation, Fracturing 1; Regal, Exalted, Alchemy, Artificer's, quality scraps 5; Chaos, Chance, Bauble, Gemcutter's 12; Lesser Jeweller's 25; Divine, Vaal, Annulment,
Mirror 35; Greater Jeweller's 45; Greater Transmutation/Augmentation, Hinekora's Lock 46;
Perfect Jeweller's 65; Greater Regal/Exalted/Chaos and Perfect Transmutation/Augmentation 72;
Perfect Regal/Exalted/Chaos 79. Drop **rates** are server-side: the client has no drop table and
no public PoE2 weight table exists; per-map figures online are unsourced. Use trade
prices (poe.ninja) as the practical rarity signal. [S-0237]

## Which mods can roll

Which mods a base can roll, at which item level, and their weights: dataset `D-item-mods`
(`data/item-mods/`), rules in sorted note S-0018. A mod tier rolls only if the item level
is at least the mod's level; Greater/Perfect orbs add a floor on top. [S-0031]

**Six runes open an extra pool.** Each says "Can roll <X> modifiers", one per item, socket-bound, and can't be taken out:
Uhtred's Sidereus (boots, Chronomancy), Kolr's Hunt (gloves, Marksman), Katla's Gloom (gloves, Decay), Vorana's Carnage
(helmets, Berserking), Thrud's Might (weapons, Destruction), Medved's Tending (body armours, Soul). They drop from level 65;
poe2db lists them as Runeshape combinations. [S-0018]

## 1.0 changes

- Fracturing Orb now needs 4 *fracturable* mods (desecrated mods don't count).
- Fluxes change one resistance mod and can't create duplicates.
- The Reforging Bench is now the **Forgemaster's Bench**.
- Staff, wand and focus +level-to-spells mods are now prefixes, capped at +4 / +3 / +1. [S-0031]

## Pitfalls

- Fractured, Corrupted, Mirrored and Sanctified items can't be crafted by most methods.
- The **Recombinator** (merge two items) is disabled and its omen removed; it is not a 1.0
  crafting route (crafting/desecration-and-forgemarks).
- poe2db lists every currency the client holds; a listed item may not drop in 1.0.

## Open questions

None open.

- In-game check (drop rates): with a loot filter that shows all currency, log every orb from 100
  maps of one tier and waystone setup; report counts per map per orb.
