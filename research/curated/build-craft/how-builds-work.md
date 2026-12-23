---
id: build-craft/how-builds-work
title: How a PoE2 build is put together (jobs, loops, mapping vs bossing)
summary: A build is jobs (damage, clear, mobility, defence, sustain, enablers) joined by loops; map them first.
domain: build-craft
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0100, S-0020, S-0026]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

Labels: **text** = 1.0 game text; **player** = first-hand play
(R-0100); **inference** = reasoning, untested.

## In short

- A build is not "a skill plus the highest-DPS supports". It is a set of
  **jobs** that every character needs, each done by some skill, support,
  node or item, and usually tied together by a **loop** (one thing makes a
  resource, another spends it). [S-0100]
- Before you suggest anything, map each piece of the build to its job and
  trace the loop. A gem with a job can only be removed if something else
  takes over that job. **player** [S-0100]
- A build must work in **two modes**: mapping (many weak enemies, moving
  constantly) and bossing (one strong target). Most bad advice optimises one
  mode and silently breaks the other. **player**, **inference**
- Then use [review-checklist](review-checklist.md); supports are judged with
  [judging-supports](judging-supports.md). Worked example:
  [worked-example-lich](worked-example-lich.md).

## The jobs

| Job | What it does | Typical pieces (1.0) |
|---|---|---|
| Single-target damage | Kills bosses and rares | Main skill + damage supports; PoB's DPS number measures this job only |
| Clear | Kills packs fast while moving | Area, chain/pierce/fork, cascades, on-kill explosions, Remnant explosions (Explosive Transmutation) |
| Mobility | Moves you through maps, dodges boss hits | Travel skills (Blink, Lightning Warp), movement speed, cooldown recovery |
| Defence | Keeps you alive | Life/ES/mana pools, armour, evasion, block, resist caps, MoM, Arctic Armour-style buffs ([mechanics/ehp](../mechanics/ehp.md)) |
| Sustain | Keeps resources flowing | Mana regen, leech, Remnants, charge paybacks ([mechanics/recovery](../mechanics/recovery.md), [mechanics/skill-costs](../mechanics/skill-costs.md)) |
| Enablers | Make the loop run | Charge, Infusion and Remnant generators, meta gems, keystones ([mechanics/charges-remnants](../mechanics/charges-remnants.md), [mechanics/meta-gems-energy](../mechanics/meta-gems-energy.md)) |
| Setup/debuffs | Make the damage land harder | Curses, exposure, shock/freeze, armour break ([mechanics/mitigation](../mechanics/mitigation.md)) |

One gem often does more than one job (Spell Cascade on Comet adds clear and,
on big targets, damage **player**), and one job is often shared (Mana
Remnants feed sustain **and**, with Khatal's, mobility). [S-0100]

## Loops: how the pieces connect

The ladder's builds mostly run a generate-then-spend loop [S-0020]
(meta/ladder-1-0): Engage makes Frenzy Charges that Eviscerate spends; Rapid
Shot builds Heat that Incendiary Shot spends; Snap makes Infusions that
Firestorm or Comet consume. Charges do nothing on their own; something must
consume them. **text** [S-0026]

To find a build's loop, read in this order (the tree is where it hides):

1. Keystones and ascendancy nodes (`python tools/tree_path.py list <build.xml>`).
2. Notables that say "when you consume", "on pickup", "per charge",
   "instead".
3. Persistent (Spirit) gems and meta gems, and what they make or trigger.
4. What the main skills consume (Infusions, charges) and what makes it.

Example (a mana-stacking Lich): Living Bomb and Siphon Elements make Infusion
Remnants, Elemental Equilibrium changes their element, Spark and Comet
consume them, **Infusion of Power** turns each consumption into a Power
Charge, **Price of Power** spends it for 40% more damage and **Well of
Power** returns 3% max mana. Missing that loop is how a thread "assumed"
0.5 charges a second. **text** [S-0100]

## Mapping versus bossing

| | Mapping | Bossing |
|---|---|---|
| Targets | Many, weak, spread out | One, strong, often large |
| What matters | Area, projectile behaviour, on-kill effects, movement and travel cooldowns, resource refilled by kills | Sustained hit damage, debuffs, avoiding big hits, resource over a long fight |
| Kill-based effects | Fire constantly (Remnants on kill, explosions) | Rarely or never fire |
| PoB's default number | Doesn't measure it | Roughly measures it (one target, set config) |

- A change that adds boss DPS but removes clear or mobility is a trade, not
  an upgrade: say what is lost. **player**
- Effects fed by kills (Remnants on kill, on-kill explosions) look strong in
  maps and dry up on a boss; check the boss-mode source (Mana Remnants'
  crit spawn is once per 2 s). **text**, **inference** [S-0100]
- A build that cannot map is not finished, however high its
  boss number. **player**

## Pitfalls

- Treating PoB's DPS figure as the build's score. It scores one job.
- Treating an "unused" Spirit gem as waste. Ask what job it does first
  (Blink = mobility, Explosive Transmutation = clear). **player**
- Assuming a resource rate ("0.5 power charges a second") instead of reading
  the tree for what produces it.

## Open questions

- How the player weighs mapping speed against boss DPS when they conflict (ask
  per build).
