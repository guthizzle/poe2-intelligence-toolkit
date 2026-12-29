---
id: crafting/essences
title: Essences: guaranteed mods (1.0)
summary: Essence tiers (Lesser to Perfect), special essences and alloys, corrupting essences and its odds, 3-to-1.
domain: crafting
game_version: 1.0.1
confidence: likely
status: current
sources: [S-0031, S-0238, S-0263, S-0541, S-0576, S-0592, S-0598, S-0603, S-0604]
updated: 2026-12-27
reviewed: pending
---

## In short

An essence adds **one specific, guaranteed mod**. The mod depends on the essence type, its
tier and the item it is used on (Essence of the Body gives life on armour, belts and
jewellery). **Lesser, normal and Greater** essences turn a **Magic item into a Rare** and add
the mod. **Perfect** essences, the special essences and **Alloys** instead work on a **Rare**:
they remove a random mod and add theirs. Essences drop from essence monsters, which are
frozen in crystal until you break them free. [S-0031]

Every essence mod per base: `D-item-mods` (`data/item-mods/essences.md`, or the essence
section of each pool file).

## One Crafted Modifier per item, two with Astrid's Creativity

Essence mods count as **Crafted Modifiers**, and an item can only have **one** (game text). So an item
that got a Greater essence takes no Perfect one, essence or Alloy, until its crafted mod is gone: every crafter shown putting one
crafted mod over another had **Astrid's Creativity** and both crafts free [S-0604]. Whether it works without that rune when the
crafted mod is the only one that can be removed is unproven. The test: put a Greater essence on a magic
item, then try any Alloy on that rare, and note whether the game refuses it or which mod it removes. The rune
**Astrid's Creativity** (about 1.5 divines, limited to 1) allows one more on
anything with a socket. It is **bound to its socket** (player knowledge; 32 of 32 two-craft listings still hold it), so the item
loses that rune for good: count its damage without one [S-0598]. Order: Greater essence (needs a Magic item), then
Astrid's Creativity, then an Alloy or Perfect essence, which removes from its own side when that side is full
(see Steering). A fractured mod is never the one removed. [S-0263] [S-0541]

Alloys also turn a spare mod into a finished one: slam a mod on the side with only locked mods, then target that side
with the omen (one way of many). [S-0541]

## Tiers

| Tier | Used on | Effect |
|---|---|---|
| Lesser, normal, Greater | Magic | becomes Rare, + the guaranteed mod (higher tier, higher values) |
| Perfect | Rare | removes a random mod, adds a stronger guaranteed mod (often unique to Perfect, such as Gain % as extra damage on weapons, +levels on wands and staves) |
| Corrupted (from corrupting essence monsters) | Rare | like Perfect |

Special essences, all "remove a random mod and add": **Hysteria** (different mod per slot,
such as +1 minion skills on helmets, 30% movement speed on boots), **Delirium** (body armour
allocates a random notable), **Horror** (60% increased effect of socketed augments on gloves
or boots), **Insanity** (belt: on corruption the item gains two enchantments), **Abyss**
(Mark of the Abyssal Lord, which makes the next Preserved bone as good as an Ancient one [S-0604]; it can't replace a desecrated modifier [S-0603]), **Breach** (+20% maximum quality on jewellery, as a fractured
mod; a prefix on amulets. With 34% or more Sibilant quality a +3 spell levels amulet counts as +4;
20% isn't enough [S-0592]). **Alloys** (Runic, Adaptive, Protective, Expansive, Swift, Cyclonic, Prismatic, Mystic,
Sovereign, Celestial, Transcendent, The Runebinder's, The Runefather's) follow the same rule
with their own mod lists. [S-0031]

## Getting better essences

- **Forgemaster's Bench**, "Three to One": 3 essences of a tier become 1 of the next tier
  (Lesser to normal, normal to Greater).
- **Corrupting the essence monster** with a Vaal Orb before you free it can add an essence,
  reroll them all to one type, upgrade them to Greater, or turn Greater into Corrupted
  essences, or release the monsters at once (community text). The Atlas option Archaic
  Corruption adds a 13% chance to corrupt an essence an extra time (1.0). [S-0031]
- Odds (one community source, a currency seller, no method, `unverified`): about 35% reroll all,
  35% monsters freed at once, 25% add an essence, 4% no change, 1% upgrade to Greater/Corrupted.
  The client holds no weights. The 1.0 atlas multi-choice **Corrupted Lattices** confirms the
  outcome kinds: Stable Prison (corruption can't release the monsters), Duplication (25% to
  duplicate a corrupted essence monster), Deepened Corruption, Ruptured Flesh. [S-0238]

## Steering

**First look at the side the new mod goes on.** It needs a free place there, and the mod removed has to make one: [S-0576, S-0592]

| The side the new mod goes on | What can be removed | Omen of Crystallisation |
|---|---|---|
| full (3 mods) | only a mod of that side | not needed, don't pay for it |
| has an open place | any mod, prefix or suffix | needed to choose: Sinistral removes a prefix, Dextral a suffix |

So plan the order: fill that side first (cheap Exalted Orbs) and the other side is safe for nothing. Leave it open, with an omen for
the other side, to turn a junk prefix into a new suffix, or the reverse. A fractured mod is never removed. Of n removable mods on a full
side, each goes 1 time in n. The route finder (`craft.py`) follows this.
Examples: Essence of the Breach (a prefix) with three prefixes, or a Transcendent Alloy (a suffix on staves) with three suffixes, needs no omen.

## Pitfalls

- A Perfect essence on a Rare with a mod you want can remove that mod; fill the
  side the new mod goes on, use a Crystallisation omen, or fracture the keeper first (Steering).
- A Perfect essence often gives a different modifier from its smaller versions. **Perfect Essence of Haste gives 20 to 25% chance
  to gain Onslaught on killing hits, not attack speed**; Greater Essence of Haste gives the speed, only on a Magic item. No essence
  adds attack speed to a Rare weapon. Look it up in `data/item-mods/essences.md`. [S-0031]
- 1.0 made Essence of the Breach's quality mod fractured (permanent).

## Open questions

None open.

- **Same group (likely).** When an Alloy, Perfect or Corrupted essence is used on a rare that already has a modifier of its
  own group, that modifier must be the one removed, because an item can't hold two of one group. No source states it, and
  The route finder counts every removable modifier alike. Test: 12 equal rares with a cast
  speed suffix and two others, a Transcendent Alloy with an Omen of Dextral Crystallisation on each, item text copied before
  and after. Cast speed goes all 12 times: confirmed. It stays even once: not so.

- In-game check (corruption odds): in low-tier maps, Vaal 100+ essence monsters before freeing
  them, without Archaic Corruption or Corrupted Lattices, and tally each result (added, rerolled,
  freed, no change, upgraded). Compare with the 35/35/25/4/1 split above.
