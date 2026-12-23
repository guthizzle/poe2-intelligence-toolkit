---
id: endgame/tablets-and-juice
title: Tablets, waystone corruption and how a 1.0 map reaches ~20 modifiers
summary: Tablet rarity, mods, currency, 1/3/6 + city slots; Vaal waystones to 5+5; city map 14 mods, 18 at most.
domain: endgame
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0239, S-0240, S-0553]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

**Tablets** go in the map device next to the waystone and add a mechanic (or +1 level, or a
Powerful boss) to the next 10 maps. Slots open at **1, 3 and 6 waystone mods**, and a **4th in
cities** with History of the Precursors: Cartography [S-0239]. Tablets are magic (1 prefix, 1
suffix); the atlas nodes Divine Power and Environment of the Exceptional each let them be rare
with +1 mod, **up to 4 mods** with both [S-0240]. A waystone holds 3+3 mods; a **Vaal Orb** can
push a rare waystone to **5 prefixes + 5 suffixes** [S-0240]. A full-juice city map therefore
carries about **14 map mods** (10 waystone + 4 of Undertaking), up to 18 with a corrupted area and
a Corrupted Precursor Beacon (19 outside a city) [S-0553], close to "like 20 modifiers".

## Tablets

| Base | Implicit (10 maps; unique 5 or 1) |
|---|---|
| Breach, Expedition, Delirium, Ritual, Abyss, Temple | adds that mechanic (Temple: Vaal Beacons) |
| Irradiated | +1 monster level |
| Overseer | Map Boss becomes a Powerful Map Boss |

- **Currency** that works: Regal (magic to rare), Exalted (add a mod to a rare), Alchemy, Chaos
  (all tiers). **Not Vaal Orb**: tablets can't be corrupted; the **Ancient Infuser** (Temple
  currency) corrupts one unpredictably (guides: extra mod past the limit, up to +10 uses, type
  change, or destroyed; odds unpublished) [S-0240].
- **Uses**: 10, one per map; Divine Power 8% chance not to use one [S-0240].
- **Stacking**: tablets of one type stack (more or bigger encounters). Three Delirium tablets
  restore the full (pre-0.5.3) fog scaling (endgame/delirium) [S-0240] [S-0241].
- **Tablet effect**: Matriarch's Power +5% per tablet; city maps -25% (Cartography); Hilda's
  Ancient Inscriptions +8% per different tablet; Jado's Partial Translations random up to +40%.
- **Mods that make the boss harder**: Challenger's (prefix, every pool) 10-15% increased
  Effectiveness; of Undertaking (suffix) +1 random map modifier; of Contest unique monsters +1
  rare modifier; Breach of the Hand rares +5-20% Effectiveness; Abyss of Escalation +8-12%
  Effectiveness per closed pit; Delirium of Madness +15-30% deliriousness [S-0240]. Full pools:
  `data/item-mods/pools/tablet-*.md`.
- Overseer suffixes only add loot/content; no tablet has a boss life or damage stat [S-0240].
- **Unique tablets** (9): e.g. Cruel Hegemony (Overseer: map bosses +1 modifier), Clear Skies
  (Delirium: fog never dissipates), Unforeseen Consequences (Abyss: 14-18 Abysses) [S-0240].

## Waystones

- 6 explicit mods (3+3); the tier 16 pool is in `data/item-mods/pools/waystones-map-key-highest.md`.
- **Vaal Orb** outcomes: nothing; tier +/-1 (the only way to tier 16); every mod turned into a
  prefix or a suffix; or extra mods up to **5+5** (one guide: "up to 8"). Early Access odds were
  25% each; 1.0 odds unpublished [S-0240].
- Jado's Unexpected Missions: corrupted waystones +1 mod [S-0240].
- **Desecration** swaps a mod (adds one, removes a random one if full); it never adds to the
  count. The desecrated pool holds of Cycling and other Abyss mods [S-0240].
- **Liquid Emotions** can still enchant a waystone in the 1.0 client (players 7-50% Delirious),
  though 0.4.0 notes said they no longer instil on waystones [S-0240].

## Counting a full-juice city map

| Source | Map mods | Note |
|---|---|---|
| Rare waystone | 6 | 3+3 |
| Vaal "add mods" outcome | +4 (to 10) | 5+5 |
| Jado's Unexpected Missions | +1 | Jado only; can't take Doryani then |
| 4 tablets with of Undertaking | +4 | one per tablet, random waystone mods |
| Corrupted / Cleansed area | +1 or +2 (chance) | Cataclysm's Wake 20% on Powerful-boss maps; Volatile Connection 15% |
| Corrupted Precursor Beacon | +1 or +2 | only maps next to a player hideout; also 10-15% Effectiveness |
| Ancient modifiers (Corrupted Mirage +2) | 0 | never in cities |
| Conquerors castle map (Fortified Field +2) | +2 | special league maps, not city maps |

So 14 is the standard full-juice city count, 15-18 with the chance-based extras: Doryani can add a second area modifier, and
Jado's +1 can't be had with it [S-0553]. Tablet lines
(up to 4 per tablet) are on top but are tablet mods, not map mods [S-0240].

## Pitfalls

- A tablet slot needs waystone mods: a 0-mod waystone takes no tablet (client), whatever some
  guides say [S-0240].
- Tablet effect does not scale waystone mods; Patriarch's Power (+3% per tablet) and Doryani's
  Improved Calibration (+25% prefix or suffix) do [S-0240].
- The Overseer tablet's boss upgrade has no number in client data; the model treats it as loot
  only (endgame/map-bosses).

## Open questions

None open. Vaal and Ancient Infuser odds are server side and unpublished; they change how often
you get a 10-mod waystone, not what it does.
