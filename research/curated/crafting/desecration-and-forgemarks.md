---
id: crafting/desecration-and-forgemarks
title: Desecration, fracturing, forgemarks and benches (1.0)
summary: Abyss desecration, fracturing, Conquerors forgemarks (how mods roll), bloodmarks, Forgemaster's Bench.
domain: crafting
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0031, S-0237, S-0263, S-0541, S-0603, S-0604, S-0610]
updated: 2026-12-29
reviewed: pending
---

## In short

Three ways to put a mod on an item that normal orbs can't: **desecration** (Abyss bones add
a hidden Desecrated mod you reveal later), **fracturing** (lock a mod forever) and, in the
1.0 Conquerors of Wraeclast league, **forgemarks and bloodmarks** (replace a mod you choose).
The Recombinator, which merged two items, is disabled. [S-0031]

## Desecration (Abyss)

| Bone | Target | Limit |
|---|---|---|
| Gnawed / Preserved / Ancient Jawbone | Rare weapon or quiver | Gnawed: item level 64 or lower; Ancient: only mods of level 40+ |
| Gnawed / Preserved / Ancient Rib | Rare armour | same |
| Gnawed / Preserved / Ancient Collarbone | Rare amulet, ring or belt | same |
| Altered Collarbone | Rare amulet, ring or belt | chance for otherworldly mods |
| Preserved Cranium | Rare jewel | "Unstable Desecration": rising chance to destroy each time |
| Preserved Vertebrae | Rare waystone | |

Desecrating adds an **Unrevealed** Desecrated mod (removing a random mod if the item is
full). Reveal it at the **Well of Souls**, choosing between options. An item with Desecrated
mods can't be desecrated again, and Desecrated mods can't be fractured. Desecrated mods carry
an Ulaman, Amanamu or Kurgal flavour; omens pick the flavour, the affix side, a reroll, or
Putrefaction (crafting/omens). Desecrated mod lists per base: `D-item-mods` pool files,
`desecrated-prefix/suffix` sections. [S-0031]

A desecrated mod still follows mod groups: a mace's "(110-154)% increased Physical Damage, 15% reduced
Attack Speed" can't join an ordinary "% increased Physical Damage" prefix, and desecrated attack speed
can't join another attack speed mod. [S-0263]

**What a reveal offers** (without a lord omen): one of the three options is always a bone-only modifier, when the item level allows one (mostly 65+) and its
group is free. Each of the other two is one as well in about 9% of cases (4 to 19%, counted on 32 real sets, bows and daggers); the rest are ordinary
modifiers by their usual weights. So the ordinary line you hope for has about two draws, not three. No site has weights for the bone-only ones; 35 seen on
bows fit even odds without proving them. Armour has no bone-only prefixes, sceptres no bone-only modifiers. The owner's own reveals: `python tools/reveals.py odds`. [S-0610]

**Clearing a missed reveal** without Omen of Light: with the side full and its other two modifiers fractured, a Perfect essence or
alloy that adds a modifier on that side can only replace the revealed one, and the next bone (with the Necromancy omen for that side)
replaces the crafted one. Essence of the Abyss can't do this: it doesn't replace a desecrated modifier (player report). [S-0603]
Without fractures, a Greater Forgemark material or Bloodvial on the revealed modifier frees the item for another bone. All four ways, with
their risks: crafting/crafting-methods. What clears it on one base: `python tools/craft_rules.py "<base>" --clears`. [S-0604]

## Fracturing

A Fracturing Orb locks a random mod of a Rare that has at least 4 fracturable mods. A
fractured mod can never be removed or changed, so later Chaos, Annul and Perfect-essence
steps can't hit it. High-level fractured mods raise the item's level requirement less than
normal ones. [S-0031]

## Forgemarks and bloodmarks (Conquerors of Wraeclast)

Castle treasuries in the league give materials that **replace a mod of your choice**:

| Material | Target | Puts |
|---|---|---|
| Crimson / Sanguine / Sovereign Iron | weapon or quiver | Forgemark / Greater / Perfect Forgemark |
| Scarlet / Incurable / Undying Hide | armour or belt | same three |
| Vermilion / Auric / Eternal Gold | amulet or ring | same three |
| Raw Bloodstone | jewel | Forgemark |
| Sanguar Resin (weapon, quiver), Sanguar Thread (armour, belt) | | Upgrading Forgemark: upgrade that mod's tier at the bench |
| Bloodvial of Komaki (weapon), Eldra (armour), Rithva (amulet, ring), Sevira (amulet, belt) | | Bloodmark in place of a chosen **suffix** |

The 1.0 notes describe the result as "random fractured modifiers which are then locked onto
the item even when doing other crafts". Bloodmark mod lists: `D-item-mods` pool files,
`conquerors-prefix/suffix` sections. [S-0031]

**Item level limit**: a basic Forgemark material (Crimson Iron) works only up to **item level 64** (player knowledge). poe2db
doesn't show it, but listings agree: 98 of 99 fractured mods on item level 65+ gear are level 35 or higher. Scarlet
Hide and Vermilion Gold are assumed to stop there too. On endgame bases use the Greater or Perfect material; no limit
is shown for those. [S-0541]

**After the reforge** you can keep crafting around the fractured mods, except with anything that adds another
fracture (player knowledge). [S-0541]

**How the new mod is picked** (game text): Reforging the item at the bench turns each Forgemark
into a new **Fractured** mod "from the pool of Modifiers that could normally appear on the item",
so item level caps the tier and the normal mod weights apply (community). A basic Forgemark can
roll any tier; a **Greater** Forgemark has a Minimum Modifier Level of **35**, a **Perfect** one
**50** (low tiers removed, weights otherwise unchanged). No limit on Forgemarks per item, but an
item that already has a Fractured mod can't be Forgemarked; one Bloodmark per item. Upgrading
Forgemarks (Sanguar Resin/Thread/Oil) raise the marked mod one tier, only in Acts 1-2 and on
item level 35 or lower; they also raise what an essence or bone gave. [S-0237] [S-0604]

**Outside the league**: once reforged, the mods are ordinary fractured mods, so the item works
anywhere and keeps them when the league moves to Standard (community; fracturing is a core
mechanic). Conquerors of Wraeclast runs as Standard, Hardcore and SSF league variants with the
same items; the materials and the reveal slot are Conquerors league content. [S-0237]

## Forgemaster's Bench

Renamed from the Reforging Bench in 1.0 (poe2db still uses the old name). It holds 93
"Three to One" recipes (3 of something become 1 of the next tier: essences, runes, Liquid
Emotions, waystones tier to tier) and 78 recipes that turn listed items into specific items
(for example 60 Breach Rings into an unidentified rare Grasping Mail). [S-0031]

## Recombinator

Not in 1.0. It was a 0.2 Expedition mechanic, later disabled and Omen of Recombination removed
(community note next to a Runes of Aldur league note). The 1.0 notes don't bring it back and
poe2db counts 0 PoE2 Recombinator objects; the client still holds its old UI strings and the
omen's base, which is leftover data, not a return (`likely`). [S-0031] [S-0237]

## Open questions

None open.

- In-game check (Recombinator): in the Ruins of Kingsmarch, open Gwennen's and the other
  Expedition vendors' menus; no Recombine option confirms it is gone.
- In-game check (outside the league): a reforged item's Forgemark mods show as Fractured on the
  tooltip; that state is what migrates to Standard.
