---
id: endgame/juiced-map-boss
title: The full-juice map boss (1.0) and how to judge a build against it
summary: Full-juice city boss 56-72M eHP (low end 26-30M); giga boss, 18 map mods and 30 in all, 230M (low end 82M).
domain: endgame
game_version: 1.0.0
confidence: unverified
status: current
sources: [S-0239, S-0240, S-0241, S-0553, S-0611]
updated: 2026-12-29
reviewed: pending
---

## In short

PoB can't model juice (no waystone mods, tablets, atlas tree or cities; Delirium stops at 100%
with pre-1.0 values) [S-0239]. Every build is judged against the **full-juice map boss**, made by
`python tools/juice_boss.py boss`, and scored with `python tools/juice_boss.py ttk --pob <export.xml>
--element <type>`. The default boss is a regular map boss in a tier 16 **city** map with a
**Vaal-corrupted 10-mod waystone**, **4 rare tablets (3 Delirium + Irradiated)** each with
Challenger's and of Undertaking, **200% Delirium fog**, the atlas difficulty choices and the
**Doryani** atlas master: **about 3.3M life + 0.9M ES behind x13.3 Toughness (56M effective
HP), up to x17 (72M) when the random extra mods roll badly**, with +45% elemental resistance,
-11% max player resistances and 22% elemental penetration. That is 14 map mods, the owner's about 20 range (endgame/tablets-and-juice). An unjuiced T16 boss is 2.25M.

**How sure (reviewed 2026-12-22):** life, resistances and every mod value match client data
(`likely`). The effective HP is the **harsh end**: three inputs are unproven and all lean the same
way, so the real boss could be as low as **26M expected / 30M worst**. Juiced kill times from the
tool are therefore ceilings and could be about half as long. See "Unproven inputs".

## How the boss is built

| Part | Value | Source |
|---|---|---|
| Base life | level table (81: 31,997) x 29 (Unique rarity) x 2.5 (median map boss) | [S-0239] |
| Level | tier 16 = 80; Irradiated Tablet +1 = 81 | [S-0240] |
| Waystone, 10 mods (Vaal: 5 prefix, 5 suffix) | Tough, Painful, Penetrating, Infernal, Impacting; of the Prism, of Exposure, of Buffering, of Enfeebling, of Flames (max rolls) | [S-0240] |
| Map mod effect | +12% (Patriarch's Power, +3% per tablet); prefixes x1.25 more (Doryani Improved Calibration) | [S-0240] |
| Tablets | 3 slots (1/3/6 mods) + city slot (Cartography); rare (Divine Power, Environment of the Exceptional); Challenger's 15% increased Effectiveness + of Undertaking (+1 random map mod) each | [S-0240] |
| Tablet effect | -5% (Matriarch's Power +5% per tablet, city -25%) | [S-0240] |
| Effectiveness | 4 x 15% x 0.95 + 25% (The Journey Ahead) + 2% per map mod (Doryani Evolutionary Pressure, 14 mods) = 110% increased, times the waystone "more Effectiveness" lines | [S-0239] [S-0240] |
| Delirium | 200%; 3 Delirium tablets = +1.0 Toughness and +30% damage per 100% (x3, +60%), an **upper bound**; one tablet = half | [S-0239] [S-0241], unverified |
| City | only the 4th tablet slot; no ancient modifiers in cities | [S-0239] |

**Toughness** multiplies: damage taken = 1 / (Effectiveness x Delirium toughness). Every 2%
increased Effectiveness is 2% more Toughness and adds no damage [S-0239].

The 4 random of Undertaking mods are shown two ways: **expected** (averaged over the rest of the
pool) and **worst** (Puncturing and of the Unwavering, the last two that add Effectiveness, then
Destructive and Fleeting, which only fill the slots: the tool picks ties by name).

## Unproven inputs

| Input | Modelled (harsh) | Other reading | Why it's open |
|---|---|---|---|
| Delirium Toughness | x3 | x2 or less | x2 at 100% is a player's figure from before 0.5.0, which cut the bonus by an unstated amount; the boss may also stay at 100% in a 200% fog |
| "more Effectiveness" lines | multiplied: x4.44 / x5.67 | added: x3.81 / x4.37 | all six lines are one client stat, and values of one stat normally add (inference) |
| Energy Shield from of Buffering | 0.92M | about 0.11M | PoB takes a player's "life as extra ES" from base life, before multipliers; no source for monsters |

All [S-0239]. The defaults stay as they are: the owner wants a harsh test, and no source proves the
lower readings.

## Numbers

| Preset | Life + ES | Toughness | Effective HP |
|---|---|---|---|
| no-juice | 2.25M | x1.0 | 2.25M |
| full-juice-6mod (6-mod waystone, no master, same tablets) | 3.10M + 0.87M | x6.3 / x10.2 | 25M / 40M |
| **full-juice-city** (default, harsh end) | 3.29M + 0.92M | **x13.3 / x17.0** | **56M / 72M** |
| citadel-pinnacle (Jamanra 608%, Pinnacle of Power x2) | 8.0M + 2.2M | x26.6 / x34.0 | 273M / 349M |

| **giga-juice** (hardest city map, harsh end) | 5.43M + 2.88M | **x27.7** | **230M** |

Expected / worst random mods. Default boss damage: +94% increased (Painful + Delirium), 33.6%
extra fire, 22% penetration, -11% max resistances; worst case adds Destructive (crit) and
Fleeting (+21% speed). Resistance: the boss's own plus 44.8%, capped at 75% unless its own is
higher; 29 of 125 map bosses have none, so the usual result is 45% [S-0239].

The model is harsh on purpose (owner: builds must kill fully juiced bosses easily). For a
lighter juice use `--preset full-juice-6mod`, or `--set tablet_list=Delirium,Overseer`,
`--set atlas_master=none`, `--set deliriousness=100`.

## The giga boss: 30 modifiers

The owner (2026-12-23) wants mana to last "a giga juiced boss", with about 30 modifiers on a map with about 20. That is
`--preset giga-juice`. Every modifier is named, so nothing is left to luck [S-0553]:

| Where | Count | Which |
|---|---|---|
| Waystone | 10 | the default's ten |
| of Undertaking, 4 tablets | 4 | Puncturing, of the Unwavering, Destructive, Fleeting |
| Corrupted Precursor Beacon | 2 | of Drought, of Smothering |
| Corrupted area | 2 | Vital (60% more life, 20% less damage), +1 level |
| On the boss: of Contest x4, beacon x1 | 5 | Siphons Mana (its one aura), Enraged, Crit Resistant, Extra Energy Shield, Extra Chaos Damage |
| On the boss: Delirium | 1 | one Delirium ability; no numbers published |
| Other lines acting on it | 6 | Challenger's x4, the beacon's Effectiveness, the fog |

- **18 is the most a city map can have.** Outside a city it is 19 (Corrupted Mirage +2, one tablet fewer). 20 or more would need
  Energized Ley Lines to double of Undertaking on that same map: unproven [S-0553].
- **Unproven inputs:** Delirium Toughness x2 instead of x3 takes a third off. more of them lines added instead of multiplied, and the
  smaller Energy Shield, take off the rest: with all three at their weakest it is **82M** (`mana_fight.py --low-end`).
- **Mana:** the aura drains 40% of maximum mana a second and stops recovery, but only at its ring's edge and in the circles it
  throws. Standing next to the boss is safe. of Smothering slows life and Energy Shield only, not mana. of Drought matters only when
  flasks refill, and the fight model gives them no refill. `--set desecrated="of Siphoning"` adds mana draining ground.
- **Crit Resistant is the biggest swing** for a crit build: 2.1 to 2.7 times as long at full DPS. For chaos builds it is Chaos Resistant.
- Swap the boss's own five with `--set boss_mods="..."` (names in `BOSS_MODS`, one aura at most).

`python tools/mana_fight.py <build.xml> --loadout "<name>"` plays the fight use by use. First results [S-0553], unreviewed and
calculated only:

| Build (Temporalis loadout) | Kill | Mana | Caught in the drain once |
|---|---|---|---|
| Toad Stormweaver | 11.9 s | lasts | 14.8 s |
| Rapid Shot Deadeye (2.4 bolts hitting, T-0038) | 22.2 s | lasts | 24.7 s |
| Eviscerate Deadeye | 41.8 s | dry at 20.6 s | 58.7 s |
| Falling Thunder Invoker | over 90 s | dry at 9.3 s | over 90 s |

## Judging a build

1. Save the build from PoB. The tool loads it in PoB (once per container: `python tools/pob_headless.py setup`)
   and reads that loadout's live DPS, defences and enemy resistance (default Pinnacle = 50%).
   `--saved` uses the numbers stored in the file instead, which can belong to another loadout.
2. `python tools/juice_boss.py ttk --pob <file.xml> --loadout "<name>" --element <main damage type> [--pen <your pen %>]`.
   For a build whose DPS drops after a burst: `--burst-dps <PoB> --burst-seconds <s> --dps <sustained>`.
3. Read TTK for the expected and worst bosses, and call it a ceiling. Default bars: **≤ 10 s easy, ≤ 20 s acceptable,
   over 20 s too slow** (harness default; decision 0012).
4. Read survivability: the tool prints the biggest unjuiced boss hit you can still take, per type.
5. Change inputs with `--set`, e.g. `--set waystone="Tough,Painful,Infernal,of the Prism,of Exposure,of Smothering"`
   (with `--set corrupted=false` for a 3+3 waystone), `--set tablet_list=Delirium,Breach,Ritual`,
   `--set atlas_master=hilda|jado|none`, `--set boss=citadel-geonor`, `--set desecrated="of Cycling"`,
   `--set extra_random_mods=2` (corruption, Corrupted Precursor Beacon).

Example (a Snap Lich, 295k PoB burst for 6 s then 150k, lightning): 333 s expected, 427 s
worst, 3.8 s unjuiced; at 295k sustained 172 s and 220 s. Against the 6-mod preset at 295k:
77 s and 124 s.

## Pitfalls

- PoB's Delirium 100% (80% less damage taken) is older than two reductions; don't use it.
- PoB's DPS already includes the resistance PoB set; the tool rescales from it, so pass
  `--pob-enemy-res` if you changed it by hand and the export lacks it.
- Physical damage: resistance doesn't apply; set enemy armour in PoB.
- Toughness applies to damage over time too. Ailment thresholds are a separate mod.
- Powerful (Overseer) bosses get no combat bonus in the model unless you pass `--powerful`, which doubles their life: one was
  measured at twice the tables' life [S-0611], client data has no number
  (endgame/map-bosses).

## Open questions

The three unproven inputs above. T-0032 (projects/test-lab/protocols/T0032-juiced-boss.md, parked)
settles the Delirium one and these:

- Delirium Toughness per 100%: +0.5 with one tablet, +1.0 with three (test parts A and A3).
- Boss at 200% vs "always 100%" in a 200% fog bank: modelled at 200% (A2).
- Overseer's Powerful Map Boss bonus: about double life by measurement [S-0611], modelled only with `--powerful` (B). Curse magnitudes (C).
- 2 Delirium tablets = 0.75 of full scaling is a linear inference between the 1 and 3 anchors.
