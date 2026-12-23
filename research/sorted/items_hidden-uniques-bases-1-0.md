---
id: S-0505
title: Hidden or no-drop uniques, hidden bases and hidden passive nodes in 1.0 (census)
summary: 1.0 no-drop uniques and hidden bases census; Requiem is a new unsolved lead; only 3 hidden ascendancy pairs.
domain: items
from: [R-0030, R-0031, R-0510, R-0511]
game_version: 1.0.0
status: curated
---

## Claims

### Uniques with no normal drop or no known source

- Exchange outputs: Eye of the Dreamer (no stash row, no gold row), Hinekora's Will, Makoto,
  Coalesced Essence (currency). Exchange 5's output slot has no condition; the only output
  condition names Edge of Confluence, which also drops normally. (1.0.0) [R-0030, R-0510]
- Gold price 0: Echo of Kalandra, Silver Wolves Heirloom, Zalatl's Ire, Graveturn Bell,
  Gatecrasher. (1.0.0) [R-0510]
- League-only stash rows (hidden in Standard): Belmund's Bane, Belmund's Bandolier, Reins of the
  Lord, Cradle of Blood, Penance, Sable Edge, Pale Sovereign's Demand. All are traded, so they
  drop in the league. PoB names only Sevira for Pale Sovereign's Demand. (1.0.0) [R-0510]
- Requiem: new in 1.0 (official note), stash row shown in Standard, gold 46020, no mods in
  poe2db or PoB, 0 poe.ninja listings on 2026-12-22. It has the same art as Elysium, and Zarokh,
  the Temporal speaks the flavour text of both. (1.0.0) [R-0510]
- Temporal Blade (level 76, "(8-12)% increased Skill Speed") is a new hidden one-hand-sword base
  that no known unique uses. Inference (`confidence: unverified`): it is Requiem's base. Requiem
  is the only new one-hand sword without a base, and its flavour is Zarokh "the Temporal".
  (1.0.0) [R-0511]
- "No stash row" alone does not prove exchange-only: Caged Mammoth has no stash row but 5,995
  listings. Eye of the Dreamer still stands out, because it has no gold row either. (1.0.0) [R-0510]

### Hidden bases

- New 1.0 hidden bases and their uniques: Covetous Blade = Sable Edge, Cursed Blade = Makoto,
  Primordial Blade = Echo of Kalandra (poe2db now lists its mods), Winged Dagger = Belmund's Bane,
  Featherweight Boots = Seven-League Step, Scarlet Pendant = Reins of the Lord, Loaded Belt =
  Belmund's Bandolier, Anemic Flask = Cradle of Blood, Maji Platemail = Pragmatism, Conscripted
  Instrument = Penance, Temporal Blade = none known. (1.0.0) [R-0511]

### Hidden passive nodes

- Only three ascendancy node pairs are quest-flag gated: Devotion to the King (Ritualist), Archon
  of Chayula (Acolyte) and Risen Flesh (Blood Mage, still `[DNT]`; PoB's tree has an edge to it
  but no node). No main-tree node is gated. (1.0.0) [R-0030, R-0511]
- The 1.0 quest-reward nodes (Goddess of Justice and others) carry an in-game hint string, so
  they are not secrets. (1.0.0) [R-0511]

### Exchange objects

- Exchanges 5 and 6 share inventory 129. Their six input slots tile its 8x4 grid without
  overlapping, and both write to output inventory 130. Inference (`confidence: unverified`): one
  object may host both exchanges, or they were built together. (1.0.0) [R-0510]
- The 1.0.0.5.3 client still has no object for exchanges 3-6. Only exchange 2's
  `backroomobject.ot` defines exchange states. (1.0.0) [R-0511]

## Conflicts

- Requiem base: none on poe2db [R-0510] vs "Dark Blade" on Mobalytics (looks auto-filled) [R-0510].

## Gaps

Closed 2026-12-23:

- In secrets/secrets-1-0, sections 5, 6 and 11, and items/unique-sources. Requiem has no modifiers in the client, so it cannot drop yet.
