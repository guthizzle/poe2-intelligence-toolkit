---
id: S-0011
title: Unique exchange interfaces in 1.0 (UniqueExchange2, 3, 5, 6; 4 cross-referenced)
summary: Five new 1.0 exchange screens turn one unique (or four) into another; only exchange 2's opener is client-placed.
domain: items
from: [R-0030, R-0031, R-0032, R-0033, R-0034, R-0037, R-0280, R-0281, R-0282, R-0283, R-0284, R-0285, R-0530, R-0531, R-0532, R-0533, R-0520, R-0521]
game_version: 1.0.0
status: curated
---

## Claims

### Structure

- GraphicalItemExchange has BereksTaming (0.5) plus UniqueExchange2..6 (new in 1.0); there is no
  UniqueExchange1 and nothing past 6. (1.0.0) [R-0030]
- Each slot names the shared state it sets on the world object (`item_inserted` for exchanges 2-5,
  `item_1_inserted`..`item_4_inserted` and `output_inserted` for 6). Only exchange 2's object
  (`backroomobject.ot`) defines its state in client files; exchanges 3-6 openers are server-only.
  (1.0.0) [R-0030, R-0031]
- Player reaction events fire on `UniqueExchange2Used` (Misc_06) and `UniqueExchange3Used`
  (Misc_07). (1.0.0) [R-0032]
- Trade listings prove an item exists, not its source. Hinekora's Will and Makoto both have stash
  rows and gold prices, so they may also drop normally; Eye of the Dreamer has neither. (1.0.0) [R-0030, R-0037]

### Exchange 2: Eye of Chayula -> Eye of the Dreamer (Chayula, Monastery of the Keepers)

- Input: Amulet "Eye of Chayula" (Words 62), 1x1; output 1x1 unnamed. (1.0.0) [R-0030]
- Output is Eye of the Dreamer (inference, strong): Words 63, art `FourUniqueAmulet19b`, flavour "In
  dreams, he sees all."; no stash row, no gold price, not in the patch notes; poe2db shows no mods.
  (1.0.0) [R-0030, R-0033, R-0034]
- Chayula ("The Dreamer", NPC 953) in the Breach hub (Monastery of the Keepers) has
  `ChayulaStartCalloutEye`: "What is that you have?" / "A lost eye of mine... withered and weak." /
  "Return it to me...", then "Take this gift... with it... I shall aid you." / "Our bond...
  strengthens." Gated by league flag `ChayulaProclamationDisappear`. (1.0.0) [R-0030, R-0031]
- The back-room exchange object is tile-placed in `hub.arm` (489,604) next to Chayula (479,616) and
  becomes targetable on `chayula_spoken_to`. (1.0.0) [R-0031]
- `EyeOfChayulaHeldSession` (6376) is a session flag beside `UniqueExchange2Used` (6377). (1.0.0) [R-0030]
- Trade: 0 Eye of the Dreamer listings in league and Standard on 2026-12-14. (1.0.0) [R-0037]

Labels: [CONFIRMED] = shown by a cited client row or file (not an in-game test); [COMMUNITY] = web or player report; [INFERENCE] = reasoning. Confidence uses the harness terms (likely / unverified); no step is confirmed in game yet.

Chain:
1. Own Eye of Chayula (Breach unique). [R-0030, R-0034] [CONFIRMED] client data; likely
2. Progress the Breach questline until Chayula stands in the Monastery of the Keepers (after the
   "Proclamation"). [R-0031] [INFERENCE] likely
3. Enter with Eye of Chayula in inventory (sets `EyeOfChayulaHeldSession`); Chayula calls out "What
   is that you have?". [R-0030, R-0031] [INFERENCE] likely
4. Speak to Chayula (sets `chayula_spoken_to`); the back-room object becomes targetable. [R-0031] [CONFIRMED] client data; likely
5. Use the object; insert Eye of Chayula; take the output. Chayula: "Take this gift". [R-0030, R-0031] [INFERENCE] likely
6. Receive Eye of the Dreamer; player says e.g. "An eye for an eye, I guess. Thanks." [R-0032] [INFERENCE] likely (output inferred)

### Exchange 3: Hinekora's Sight -> Hinekora's Will (Hinekora, Act 4 Halls of the Dead)

- Input: Amulet "Hinekora's Sight" (Words 744); output 1x1. Output is Hinekora's Will (inference,
  strong: Words 745, art `FourUniqueAmulet21b`, paired flavour). (1.0.0) [R-0030, R-0034]
- `arenainteractable.ot` in G4_4_2 Halls of the Dead is server-activated and plays
  `Hinekora_Misc_One` on approach: "The amulet you bear... tethers your soul to my Halls. Bring it to
  me." It is not placed in client tiles (server spawns it); the ArenaTotem rooms are
  `tota_arena_01..03.arm`. (1.0.0) [R-0031]
- Misc_07 lines thank Hinekora by name ("Thank you, Hinekora. I shall wear it with pride."). (1.0.0) [R-0032]
- `Hinekora_SecretSeen` (7158) is new, beside `Prospero_SecretSeen`, referenced by no client file. (1.0.0) [R-0030]
- Trade: 20 Hinekora's Will listings, ilvl 66-80, earliest 2026-12-13 13:46 UTC. (1.0.0) [R-0037]

Labels: [CONFIRMED] = shown by a cited client row or file (not an in-game test); [COMMUNITY] = web or player report; [INFERENCE] = reasoning. Confidence uses the harness terms (likely / unverified); no step is confirmed in game yet.

Chain:
1. Own Hinekora's Sight (drop or Orb of Chance per game8). [R-0033] [COMMUNITY] likely
2. Go to Act 4 Halls of the Dead (G4_4_2), the totem arena with Hinekora's door. [R-0031] [INFERENCE] likely
3. Approach the arena interactable carrying (or wearing; unknown) the amulet; Hinekora: "The amulet
   you bear... Bring it to me." [R-0031] [INFERENCE] likely (server must set `active`)
4. Interact; insert Hinekora's Sight; take Hinekora's Will. [R-0030] [INFERENCE] unverified
5. Player: "Thank you, Hinekora..." (`UniqueExchange3Used`). [R-0032] [CONFIRMED] client data; likely

### Exchange 4: Hiltless -> Makoto (owned by S-0005)

See S-0005 ([items_makoto.md](items_makoto.md)) for the full claim set. New claims from this filing only:
- Misc_11-13 (flags 6395-6397) form a three-step chain: "This blade... It resonates strangely here /
  It knows this sacred place", "It draws my hand", "Two halves... reunited. A fine weapon made."
  (1.0.0) [R-0032]
- `aukunastatue.ot` (Shrine to the Black Sekhema) sits in the G2_6 Valley of the Titans folder but
  is placed only in the Confluence `aukunashrine_01.tmd`; it defines no `item_inserted`. Asala's
  Dream `worship.arm` has three Asala statues and 46 worshippers, a further low candidate. (1.0.0) [R-0031]
- Misc_09 "Huh? A sword just fell from the shield..." may be how Hiltless drops (`confidence: unverified`). [R-0032]
- Trade: 3 Makoto listings on Cursed Blade, ilvl 65, 66, 79, earliest 2026-12-13 21:33 UTC; Makoto
  has stash row 457 and gold price 42621. (1.0.0) [R-0030, R-0037]

### Exchange 5: Sacred Flame -> Edge of Confluence (location unknown)

- Input: Sceptre "Sacred Flame" (Words 1609), 2x3 in shared inventory 129; output 2x4 in 130;
  ItemConditions 18 `UniqueExchange5Output1` = Words 759 Edge of Confluence. (1.0.0) [R-0030]
- No player or NPC Misc line belongs to exchange 5; the Sacred Flame arena files hold no exchange
  hook. Art: demonic red clawed arms with molten glow in an iron frame. (1.0.0) [R-0031, R-0032]
- conquestcapped says Edge of Confluence can be chanced from an Arced Blade (low trust). (1.0.0) [R-0033]

Labels: [CONFIRMED] = shown by a cited client row or file (not an in-game test); [COMMUNITY] = web or player report; [INFERENCE] = reasoning. Confidence uses the harness terms (likely / unverified); no step is confirmed in game yet.

Chain:
1. Own Sacred Flame (dropped by the Arbiter of Ash per poe2db). [R-0034] [COMMUNITY] likely
2. Find the server-spawned forge/altar object. [R-0031] [INFERENCE] unverified, location unknown
3. Insert the sceptre; take Edge of Confluence. [R-0030] [CONFIRMED] slot data; unverified (location unknown)

### Exchange 6: Redbeak + Bluetongue + Greentusk + Mageblood -> Coalesced Essence

- Inputs: Redbeak (Words 34), Bluetongue (1508), Greentusk (1509), each 2x3, and belt Mageblood
  (1396), 2x1; output slot 2x2. Output is Coalesced Essence (BaseItemTypes 5872 `MoltenLump`, 2x2,
  ItemConditions 26) (inference, strong). (1.0.0) [R-0030]
- The full chain, including the Fractured Lake step, is in S-0014.

### 2026-12-21 sweep

- Exchange 3 is in the endgame map Sinkhole, not Halls of the Dead: poe2db community note "Carry
  Hinekora's Sight to Sinkhole. Find Navali at end of map, exchange Hinekora's Sight to Hinekora's
  Will." [R-0281]; YouTube "[PoE 2] Sinkhole Map Secret for Hinekora's Will Nobody Knows Yet" [R-0284].
  "Sinkhole" links to `MapSinkhole` (area level 65), an endgame map since 0.3 [R-0285]. The amulet is
  carried (inventory), not necessarily worn [R-0281]. Supply: 551 listings vs 6,169 for Hinekora's
  Sight; 11 level-90+ wearers [R-0283]. (1.0.0)
- Exchange 4: solved, see S-0005 (Hushed Sanctuary statue bench). [R-0280, R-0281]
- Exchange 5: no community report of the Sacred Flame exchange by 2026-12-21 [R-0284]. Edge of
  Confluence has 6,730 listings (Hiltless, a plain drop, has 10,000), so it drops normally and is not
  exchange-only [R-0283]. The `UniqueExchange5Output1` (Edge of Confluence) condition is attached to no
  slot [R-0285]; the output of exchange 5 is still not shown. (1.0.0)
- Exchange 2: no community report; Eye of the Dreamer has no poe.ninja line and no wiki page as of
  2026-12-21 [R-0280, R-0283, R-0284].
- Exchange 6: no report of Coalesced Essence or Echo of Kalandra existing; see S-0014. [R-0283, R-0284]
- Official notes through 1.0.0c Hotfix 5 say nothing about any exchange. [R-0282]

### 2026-12-22 sweep (community and dev reports)

- Exchange 3 location detail: the room is reached "via a portal behind the boss arena in Sinkhole"
  (behind Yama The White) and the exchange is "to Hinekora" (poe2wiki 12-22). [R-0533]
- Exchange 2: one player reports "additional dialogue lines from The Dreamer when you use the Eye of
  Chayula on him" and suspects the step is bugged; no Eye of the Dreamer in poe.ninja listings or
  ladder on 12-22. [R-0531, R-0532]
- Exchange 4: console reports show the Hiltless statue cut opens an "Exchange" window (PS5 cannot
  drag into it). [R-0531]
- Exchange 5: still no report; Sacred Flame 1,458 and Edge of Confluence 7,136 listings. [R-0532]
- Exchange 6: community hunt says the step is gated by the Molten Vault map boss (Gulzal), which
  stands AFK since about 1.0.0c; see S-0014 and S-0513. [R-0530, R-0531]

## Conflicts

- Coalesced Essence size: 2x2 (dat) [R-0030] vs 1x1 (poe2db) [R-0034].
- Edge of Confluence source: exchange 5 output [R-0030] vs Orb of Chance on Arced Blade [R-0033].
  Both can be true.
- Exchange 4 location: G2_6 shrine (server-spawned) vs Confluence tile vs Asala's Dream [R-0031];
  S-0005 adds Hushed Sanctuary and an in-game Confluence miss.

### 2026-12-22 client recheck (bundles 1.0.0.5.3)

- Exchange 2: the back room is behind `HubBackDoorBlocker` (unblock `EndgameBreachEshAndTulKilled`);
  the Dreamer is interactable only after `ChayulaProclamationDisappear` (Proclamation shown from
  `BreachBossKilledQuest`); the object enables on `chayula_spoken_to`. (1.0.0c) [R-0520]
- Exchange 3: `ArenaInteractable` is placed in Sinkhole `rooms/unique/hinekora_01.arm` beside Hinekora
  and Navali, reached by an Ancestor portal. (1.0.0c) [R-0520]
- Exchange 6: Molten Vault map `ForgeController` re-enables targeting at `boss_encounter` 2 (after
  Gulzal); theory for the smelter. Swordmaster has a special listing line for Echo of Kalandra.
  (1.0.0c) [R-0520, R-0521]

## Gaps

Closed 2026-12-23:

- In secrets/secrets-1-0, sections 2 to 6. Exchange 3 is solved (carrying the amulet is enough). Exchanges 5 and 6 have a best place and a test each.
- Whether an output keeps the input's item level: unknown, not published. Test: read the item level of a Hinekora's Sight and of the Will it becomes (Ctrl+Alt+C on both).
