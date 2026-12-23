---
id: S-0005
title: How Makoto is obtained
summary: Makoto is made from Hiltless at a secret bench in Hushed Sanctuary, opened by hitting a statue with it.
domain: items
from: [R-0012, R-0013, R-0014, R-0015, R-0016, R-0017, R-0018, R-0019, R-0020, R-0021, R-0022, R-0023, R-0024, R-0025, R-0026, R-0280, R-0281, R-0283, R-0284, R-0285]
game_version: 1.0.0
status: curated
---

## Claims

- Makoto is a new 1.0.0 unique two-hand sword on Cursed Blade, level 65, granting level 15 Perfect
  Draw, with Entropic Wasting self-damage cleared by Perfectly Timing a skill (1.0.0) [R-0012]
- Cursed Blade is a hidden, unique-only base, so white Cursed Blades are not expected to drop
  (1.0.0) [R-0013]
- No source (poe2db, patch notes, community, trade) states a drop location as of 2026-12-13 (1.0.0) [R-0012]
- A unique exchange interface "UniqueExchange4" takes Hiltless as its only input; its output is not
  named in client data (1.0.0) [R-0013]
- Lore chain (inference, `confidence: unverified`): Hiltless flavour has the Black Sekhema tearing
  blade from hilt and willing to "pay any price"; Makoto's says "A deal was struck ... Her blade is
  restored". Together with the exchange row this suggests Makoto is made by exchanging Hiltless.
  The sibling exchange 5 turns Sacred Flame into Edge of Confluence, the same pattern. [R-0012, R-0013]
- No hilt item, currency or quest item exists in client data; UniqueExchange4 has one input slot
  (Hiltless) and no cost column (1.0.0) [R-0013, R-0014]
- A "Shrine to the Black Sekhema" object exists (StatueOfAukuna, flags AukunaStatueActivated /
  AukunaStatueItem). Its strings and audio events sit among desert Interlude Part 2 content
  (Crossroads, Djinn temple, Aqueduct fire boss) (1.0.0) [R-0014]
- The Aukuna shrine predates 1.0 (present in 0.5.5 data, Interlude Part 2, where Aukuna is a Djinn
  memory boss). UniqueExchange interfaces are new in 1.0. The 1.0 WorldAreas table has no Interlude
  areas; Qimah, the Galai Gates and the water temple return as Conquerors league battlefields with
  Act 2 (Arid Reservoir, Fortified Gate, Sacred Temple) (1.0.0) [R-0015]
- The Aukuna statue object ("Shrine to the Black Sekhema") is a kneel-to-worship quest object with
  a one-time active state [R-0016]. It is placed in the AukunaShrine_01 tile of the Confluence
  endgame map (MapSevenWaters, area level 65), not in Valley of the Titans. No client file names any
  unique exchange, so its link to Hiltless is not shown. Confluence's level 65 matches Makoto's
  level 65 requirement (1.0.0) [R-0017]
- No room, graph, fill list or generator file in any area requests the shrine tile (tag
  `aukuna_shrine`); it is only listed in Confluence's tileset. The owner searched all of Confluence in
  game and found no shrine. Likely a leftover tile that does not spawn (inference, client-side
  only) (1.0.0) [R-0018]
- Inference (`confidence: unverified`): the exchange for Hiltless is placed somewhere in 1.0 content,
  possibly the Act 2 league battlefields that reuse the Interlude maps; the old shrine itself may be
  gone. Location not in client tables. [R-0013, R-0015]
- Hiltless drops as an ordinary unique (chance an Arced Blade, buy it, or the Player Hideout reward
  pool); it can also be runeforged at the Verisium Anvil into a Runeforged Arced Blade, which is a
  different path from Makoto (1.0.0) [R-0014]
- No client object, placed doodad or table links any unique exchange to an area; the opening
  object is server-side. The Hiltless exchange screen shows a silver, crowned woman statue (1.0.0) [R-0019]
- Best lead (`confidence: unverified`): the Hiltless exchange is in Hushed Sanctuary, a new 1.0
  unique-merchant atlas map (level 65) with Kaladi, the Water Priestess, and interactable Asala
  statues; UniqueExchange2Used sits next to Kaladi's quest flag (1.0.0) [R-0020]
- Benevolence's "play makoto chaos slash effects" line is a shared visual-effect stat (Makoto's
  chaos slash on Benevolence's Chaos Incarnate mod); Benevolence is in no exchange, so it says
  nothing about obtaining Makoto (1.0.0) [R-0021]
- Makoto has a normal unique-stash slot and gold price, so it is meant to be obtainable (1.0.0) [R-0013]

- poe.ninja (2026-12-14 ~05:30 UTC) showed 0 Makoto wearers and 0 public stash listings, but the
  live trade site listed 3 Makoto in Conquerors of Wraeclast the same morning [R-0024], so Makoto is obtainable and poe.ninja lags (1.0.0) [R-0022]
- Makoto is one of three new hidden two-hand sword bases (Covetous Blade = Sable Edge, Cursed Blade =
  Makoto, Primordial Blade = level 90, no unique yet), each with its own unused-in-client
  ItemConditions row next to new currency Coalesced Essence. Exchange 4 and 5 both have a 2x4
  (sword-sized) output slot (1.0.0) [R-0022]
- Theory (`confidence: unverified`): exchange 4 (Hiltless) outputs Makoto. Exchange 5's output is
  likely Edge of Confluence (ItemConditions 18 `UniqueExchange5Output1`), not Sable Edge. [R-0013, R-0022]
- Makoto is obtainable: 3 trade listings, first indexed 2026-12-13 21:33 UTC, ilvl 65, 66 and 79,
  all uncorrupted (1.0.0) [R-0024]

- Every class has three new flag-triggered lines that fit a blade exchange in three steps: "This
  blade... it resonates strangely here" (Sorceress: "It knows this sacred place"), "It draws my
  hand...", "Two halves... reunited. A fine weapon made." The exchanges for Eye of Chayula and
  Hinekora's Sight use the same line system (1.0.0) [R-0023]
- Theory (`confidence: unverified`): carrying Hiltless into a "sacred place" triggers the first
  line; candidates by name are Sacred Temple (Act 2 Conquerors battlefield on old Interlude land) and
  the Sacred Reservoir map (level 65). [R-0015, R-0023]

- Lore ranking of "sacred places" (`confidence: unverified`): 1) Sacred Reservoir map (named for the
  Temporal, the time entity; built on Interlude 2's Qimah Reservoir where Aukuna's memory and shrine
  strings were; level 65), 2) Desert Forum (endgame Sacred Temple, new in 1.0), 3) Hushed Sanctuary.
  Hiltless says Aukuna would "pay any price to stay time's hand"; Makoto says an entity from an
  "unearthly domain" struck a deal. [R-0015, R-0020, R-0025]

- Re-ranked (`confidence: unverified`): the Trial of the Sekhemas (Zarokh's arena) is the only place
  game dialogue calls "this sacred place", and Zarokh mocks seeking "to turn back the hands of time",
  echoing Hiltless's "stay time's hand". It now ranks above Sacred Reservoir. [R-0026]

### 2026-12-21 sweep: exchange 4 solved by the community

- Makoto comes from Hiltless in Hushed Sanctuary: poe2wiki "Obtained by sacrificing a Hiltless on a
  secret crafting bench in Hushed Sanctuary found by attacking a certain statue with the sword" (added
  2026-12-15) [R-0280]; poe2db community note "Carry Hiltless to Hushed Sanctuary. Use Hiltless to
  attack the statue. Get to shove it in and there you have Makoto." [R-0281]; YouTube "How to Get
  Makoto ... Secret Hushed Sanctuary Recipe" and two Russian shorts on "the statue's secret" [R-0284].
  This confirms the R-0020 lead; the Confluence, Sacred Temple, Trial and Sacred Reservoir theories
  above are wrong. (1.0.0)
- Equipped vs carried: you strike the statue with Hiltless, so it must be wielded for that hit; it is
  then placed in the bench and consumed. [R-0280, R-0281]
- poe2wiki: Makoto "cannot be chanced" and is drop-restricted. [R-0280]
- Supply 2026-12-21: 144 poe.ninja listings; 59 level-90+ ladder characters wear it. [R-0283]
- The output slot of exchange 4 carries no item condition (Makoto is not named in the slot). [R-0285]

## Conflicts

- Base type: Cursed Blade (poe2db, PoB flavour id) vs Regalia Longsword (Mobalytics, probably
  pre-release placeholder) [R-0012]

## Gaps

Closed 2026-12-23:

- In secrets/secrets-1-0, section 4: the bench is in Hushed Sanctuary, opened by hitting the statue with Hiltless. Makoto cannot be chanced, and nobody has reported a drop.
