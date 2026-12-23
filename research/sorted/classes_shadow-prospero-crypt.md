---
id: S-0013
title: Shadow-only secret crypt and Prospero's Offer (Act 1 Cemetery of the Eternals)
summary: A grave in Cemetery of the Eternals opens only for Shadows; Prospero's shade there later offers Assassins a Coin.
domain: classes
from: [R-0030, R-0031, R-0033, R-0034, R-0531, R-0533]
game_version: 1.0.0
status: curated
---

## Claims

- New Quest 149 `ShadowProsperoOffer` "Prospero's Offer" (Act 1); NPCs ShadowProspero and
  ShadowProsperoOffer; flags `IsShadow`, `GraveLocationSeen`, `ShadowProsperoOfferSeen/Taken`,
  `IAmAnAssassin`, `HasAssassinContracts`, `Prospero_SecretSeen`, `ProsperoMet`. (1.0.0) [R-0030]
- `gravesecretdoor_2.ot` in G1_7 is a proximity trigger (radius 40) that requires `IsShadow`; first
  visit plays `A1_ShadowEntrance`, opens the grave and plays "Come... Perandus...", then enables the
  `GraveyardSideDoor` transition, which is invisible to non-Shadows. (1.0.0) [R-0031]
- The door sits in room `grave_secret_2.arm` (tag `secret_grave_v2`) and leads to
  `shadow_crypt_01.arm` (no portals sector, crypt lighting). (1.0.0) [R-0031]
- Prospero's shade appears on `GraveLocationSeen`, hides on `Prospero_SecretSeen`, needs `IsShadow`;
  6-line dialogue ("Your debt remains unfulfilled... the river has forked"). (1.0.0) [R-0031]
- The offer NPC spawns only with `HasAssassinContracts`: "You impress, Shadow..."; taking it: "So be
  it... Assassin." Reward: choose 1 of 3 level-22 Prospero's Coins with fixed mod pairs (attack
  damage + backstabs; all defences + Slink Away; stealth move speed + Lurk in the Shadows). (1.0.0) [R-0030, R-0031]
- With `HasAssassinContracts`, the Act 5 Lumerius and Act 6 Beast caches also give a Prospero's Coin.
  (1.0.0) [R-0030]
- poe2db: Assassin notable Prospero's Blade "Unlocks: Soul Contracts; Unique Bosses drop Prospero's
  Coins". raiddex lists Prospero's Offer as an Act 1 quest. Neither explains the crypt. (1.0.0) [R-0033, R-0034]

## Activation chain

Labels: [CONFIRMED] = shown by a cited client row or file (not an in-game test); [COMMUNITY] = web or player report; [INFERENCE] = reasoning. Confidence uses the harness terms (likely / unverified); no step is confirmed in game yet.

1. Play a Shadow (`IsShadow`). [R-0030] [CONFIRMED] client data; likely
2. In Act 1 Cemetery of the Eternals, walk within radius 40 of the secret grave tile. It opens with
   music and "Come... Perandus...". [R-0031] [CONFIRMED] client data; likely
3. Take the side-door transition into the shadow crypt. [R-0031] [CONFIRMED] client data; likely
4. Talk to Prospero's shade (6 lines). [R-0031] [CONFIRMED] client data; likely
5. Take the Assassin ascendancy and allocate Prospero's Blade (inference: sets `HasAssassinContracts`). [R-0034] [COMMUNITY] notable text, [INFERENCE] flag link; likely
6. Return to the crypt; Prospero's Offer NPC appears; accept. [R-0031] [INFERENCE] likely
7. Choose one of three level-22 Prospero's Coins. [R-0030] [CONFIRMED] client data; likely

### 2026-12-22 sweep: player reports

- A Shadow player (forum 3877 reply, 12-13): the Cemetery of the Eternals event is "meant to be a
  Shadow-only event. I won't spoil it." A non-Shadow reached an empty smoky room by a bug (stood
  outside the boss door after the fight started) and heard "something named Shade" say
  "Ahh...Perandus...". [R-0531]
- poe2wiki (12-22) Cemetery and Shadow pages do not describe the crypt; "Prospero's Offer" has no
  wiki hit. [R-0533]
- One Shadow report plus one accidental entry support step 1-2 (one player-confirmed, not two
  independent full reports). [R-0531]

## Conflicts

- None found.

## Gaps

Closed 2026-12-23:

- In secrets/secrets-1-0, section 8, with the in-game check. The trigger for the grave is most likely walking near it; the exact tile differs per map layout, so there is none to give.
