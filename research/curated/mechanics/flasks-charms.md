---
id: mechanics/flasks-charms
title: Flasks and charms
summary: Two flasks charged by kills by Power; re-use queues; effect ends at full; charms auto-trigger, up to 6 slots.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0043, S-0090, S-0092, S-0225]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

You have two flask slots (Life and Mana). Flasks are never used up: each
use spends charges (10 on every base) and recovers its amount over its
duration. Kills refill charges by monster Power (Normal half, Magic 1x,
Rare/Unique 2x); Checkpoints, Waypoints and Wells refill fully. Charms are
used automatically when their condition is met (frozen, poisoned, hit by
fire...), gain half the monster's Power in charges per kill, and you can have
up to 6 charm slots in 1.0 (3 before), opened by your belt and the Clan Relics quest [S-0043].

## How it works

- **Charges.** Gained on kill by Power; flasks and charms only hold charges
  while slotted [S-0043].
- **Recovery.** Base amount over base duration (e.g. Ultimate Life Flask 920
  Life over 3 s). Flask mods can make part or all of it instant [S-0043].
- **Effect ends at full.** The 1.0 notes say flask effects are removed when
  the resource reaches full; that is why some uniques say "Effect is not
  removed when Unreserved Life/Mana is Filled". Flask passives that used to
  work "during flask effect" now last a fixed duration instead [S-0043].
- **Re-use queues.** Using a life or mana flask while its effect is running
  doesn't stack or refresh: the new use waits and starts when the running one
  ends. The game text says so through its exceptions: Pathfinder's Enduring
  Elixirs ("Life Flask Effects do not Queue") and the mana twin stat ("Mana
  Flask Effects do not Queue"); a 1.0 guide states it outright [S-0225].
- **Quality.** Flasks: 1% more Life/Mana recovery per quality. Charms: 1%
  increased duration per quality [S-0043].
- **Charms.** Each base names its trigger and buff; 40 max charges (Golden
  Charm 80), 20-40 per use, 1-4 s duration [S-0043].
- **Charm slots.** A belt gives 1-2 charm slots (1-3 before 1.0) [S-0090];
  Forking, Invoking, Sinew and Stalking Belts always 1 (D-item-bases). Bijouborne
  adds +2, Pragmatism +1-3 (its charms can't be used), a Bloodmark +1; the Clan Relics quest (Keth or the Bone Pits) gives +1 slot
  plus either 30% increased charm charges gained or 30% increased charm
  duration. Cap: 6 in 1.0. The glossary line "The maximum number of Charm
  slots is capped at 3" is stale pre-1.0 text about slots, not a limit on
  active charms; the official notes say "up to a maximum of 6 Charm Slots
  (previously 3)" [S-0043] [S-0225].
- **Charm triggering.** Two charms of the same type don't fire at once (one
  waits for the next trigger), and a charm can't re-trigger while its buff
  runs (1.0 guide, `likely`) [S-0225].

## Numbers

| Base | Recovers | Duration | Max charges | Per use |
|---|---|---|---|---|
| Lesser Life Flask (lvl 1) | 50 Life | 3 s | 60 | 10 |
| Ultimate Life Flask (lvl 60) | 920 Life | 3 s | 75 | 10 |
| Lesser Mana Flask (lvl 1) | 50 Mana | 2 s | 60 | 10 |
| Ultimate Mana Flask (lvl 60) | 310 Mana | 3 s | 75 | 10 |
| Anemic Flask (unique base, id FourFlaskManaUnique1) | 333 Mana | 3 s | 50 | 10 |

Every base: dataset D-item-bases (`by-class/life-flasks.md`,
`mana-flasks.md`, `charms.md`; durations there are in tenths of a second).
Mods each base can roll: D-item-mods (`pools/life-flasks.md` etc.) [S-0043].

## Uniques and keystones that change the rules

| Source | Rule change |
|---|---|
| Lavianga's Spirits (Gargantuan Mana Flask) | Cannot be used; its effect applies constantly; (70-80)% reduced amount recovered. **PoB ignores it** |
| Melting Maelstrom, Blood of the Warrior, Opportunity | Effect not removed when unreserved resource is full (Melting Maelstrom: one instance at a time since 1.0) |
| Uhtred's Chalice | Mana flask recovery can Overflow max Mana during effect |
| Oasis (keystone) | Cannot use Charms / 30% more Recovery from Flasks |
| Eternal Youth (keystone) | 50% less Life Recovery from Flasks |
| Emergency Aid (keystone) | Companions use your Life Flasks at Low Life |
| Trarthan Ingenuity (keystone) | Grenade skills consume 10 Mana Flask charges |
| Goddess of Justice (quest choice) | 30% increased Life or Mana Recovery from Flasks |
| 1.0 passive tree | Mana Flask Recovery Rate nodes mostly 25% (was 10%), Life Recovery from Flasks 20% (was 10%), charge regen nodes 0.25/s (was 0.1); 58 new flask nodes |

All lines from S-0043. Full unique text: D-uniques `by-slot/flask.md`, `by-slot/charm.md`.

## Pitfalls

- Spamming a flask doesn't heal faster: extra uses wait their turn, so it
  is no burst heal [S-0225].
- PoB doesn't model Lavianga's Spirits; hand-calculate it. It recovers
  continuously: amount per base duration (Gargantuan: 185 over 2 s), shown in
  game as "Mana recovery per second from Flasks" on the character sheet.
  Mind Over Matter halves it [S-0092].
  mana/s = 185 x (1 + quality%) x (1 - 0.70 + increased flask recovery
  [+ increased mana regen with Celestial Concoction]) / 2 s x MoM 0.5.
  Quality is "more" (1% per quality); Goddess of Justice's 30% goes in the
  increased sum [S-0043, S-0092].
- Celestial Concoction ("Increases and Reductions to Mana Regeneration Rate
  also apply to amount of Mana Recovered by Flasks") puts your regen
  increases in the same sum as Lavianga's 70% reduced. PoB ignores it [S-0092].
- Players reported a 0.5.2 bug, still open in September 2026 and not named
  in any 1.0 note: Lavianga's per-second mana is listed but left out of the
  character sheet's total. The reports are about the sheet, not about mana
  not arriving, so count Lavianga's in a budget. A separate bug stops its
  effect after death until you re-equip it [S-0092].
- Flasks and charms are not "Equipped" items: "while wearing/equipped"
  lines don't count them [S-0043].
- Ritual Blooms add 5 charges to all charms (Vivid), mana flasks (Primal) or
  life flasks (Wild); the "Siphons Flask Charges" monster aura removes 3 flask
  and charm charges every 3 s [S-0043].

## Open questions

None open.

- Flask re-use queues and the charm cap is 6 (glossary "3" is stale) [S-0225].
  In-game check for re-use: with life well below what two uses recover, press
  the life flask twice in a row; queueing shows as life rising at the
  one-flask rate for two base durations (6 s on a 3 s flask), stacking as
  double rate for 3 s, refreshing as one rate for about 3 s plus the time
  between presses.
- Lavianga's cadence is continuous (S-0092). Its sheet-total bug has no fix
  note; watch the mana globe rather than the sheet to confirm it in 1.0.
