---
id: build-craft/judging-supports
title: Judging supports by the skill's job; what PoB undercounts; socket rules
summary: Judge supports by the skill's job, not PoB DPS; what PoB undercounts (re-hits, cascades, cooldowns); socket rules.
domain: build-craft
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0100, S-0040, S-0042, S-0031, S-0223, S-0264, S-0602]
updated: 2026-12-26
reviewed: pending
---

Labels: **text** = 1.0 game text; **player** = a player's experience (R-0100);
**inference** = reasoning, untested.

## In short

- First name the skill's job ([how-builds-work](how-builds-work.md)), then
  ask what each support does **for that job**. A support that does nothing
  in PoB's single-target sum can be the reason the skill works (Pierce III on
  Spark, Khatal's on Mana Remnants). **player** [S-0100]
- For a clear skill, first pick what makes it clear (chain, repeats, area,
  spread), then fill the rest with damage. The owner on Essence Drain without Chain
  and Contagion without Unleash: close to mandatory. **player** [S-0264]
- Prefer **adding** to **replacing**: fill open support sockets, or put a
  global support (Clarity II) on another persistent buff with free sockets,
  before taking a support out. **player** [S-0100]
- Respect the socket rules below; many "obvious" swaps are illegal.

## Supports by job

| Skill's job | Judge a support by | Examples (1.0 text) |
|---|---|---|
| Main single-target damage | More damage per mana and per second on one target, re-hits | Considered Casting (35% more, 15% less cast speed; own casts only) |
| Clear | Area covered, extra targets, on-kill chains | Spell Cascade (2 extra impacts, 30% less damage), Pierce, chain, fork |
| Mobility | Cooldown, uses, distance | Cooldown Recovery II (40% increased), Khatal's (up to 40% while stacked) |
| Sustain / Remnant makers | More or bigger Remnants, pickup range | Abundant Remnants II (35% chance of one more), Remnant Potency, Harmonic Remnants |
| Persistent buff carrying a global support | Spirit fit and socket room | Clarity II (50% increased mana regen while active, 20 Spirit) |
| Triggered by a meta gem | What the meta gem lets it use; costs, Energy | Considered Casting can't support triggered skills **text** |

All rows **text** for the gem lines [S-0100]; which job they serve is the
point of the table.

## Where PoB undercounts (so don't trust a zero)

| PoB shows | What it misses | Status |
|---|---|---|
| Pierce III "adds nothing" on Spark single target | One cast hits one boss at most once per second over its 2 s life: 2 hits max at base duration (one more per extra second), with or without Pierce. Without Pierce the 2nd hit needs another live spark of that cast to reach the boss; Pierce keeps the hitting spark alive, so the 2nd hit lands more often (but 20% less per pierce). Its big value is clear. The owner: "essential". | **player** + **text**; cap 2 **text**, Pierce's hit-rate gain **likely** [S-0100] [S-0223] |
| Spell Cascade "loses DPS" on Comet | One more impact each side (3 total, 30% less each): more pack coverage; each impact hits a boss its area reaches, so 3 x 0.7 = 2.1x if all land, 1.4x for 2, 0.7x for 1 | **player**; all three can hit one boss (player knowledge; how often is not measured) [S-0100] [S-0223] |
| Khatal's / cooldown supports add 0 DPS | Travel cooldown (Blink 3.5 s at 20) is mapping speed and boss dodges | **text** + **player** [S-0100] |
| Remnant and on-kill effects | PoB ignores pickups, kill rates; Explosive Transmutation clear | **inference** |
| Mana income from mechanics PoB can't read | Remnants, charge paybacks, some notables | work it out per build |

PoB also **overcounts**. It scores Payoff and Trigger supports as if their
condition always held: Armour Implosion without anything that breaks armour,
Lunar Bombardment without gaining Frenzy Charges, Immolate on the skill that
is meant to cause the ignite. It also still lists supports 1.0 removed. Pick
from `python tools/obtainable.py --allowed supports --no-conditional`, and add
a conditional support back only when the build meets its condition (R-0395).

Rule: when PoB says a support adds nothing, find out what the support is
**for** before calling it dead weight. If you can't tell, ask.

## Socket and slot rules (1.0)

- A support affects only the skill it is socketed into; in a meta gem it is
  connected to every skill in it. Meta gems can't go in meta gems. **text**
- A skill gem has 3, 4 or 5 support sockets (Jeweller's Orbs,
  [crafting/currency](../crafting/currency.md)); corrupting can add or remove
  one ([crafting/corruption](../crafting/corruption.md)). PoB files don't
  record the count: a group with fewer than 5 supports **may** have open
  sockets, so ask or check. **text** [S-0031]
- **Five supports work from level 1.** A Perfect Jeweller's Orb goes on any
  skill gem and ordinary supports have no level requirement, so a twink run fills every
  damage skill at once. The gate is attributes: 5 per support of its colour,
  summed over all skills (two caster skills with five each need about 40
  Intelligence and 10 Dexterity). **text**, **player** [S-0100]
- **One copy of each skill gem** in the main sockets (skills inside persistent
  buff gems don't count). So two weapon sets can't hold the same skill with
  different supports: tick the one gem for both sets, and it uses the active
  set's weapon and passives with the same supports. It never swaps sets by
  itself; the player presses the swap key. **text**, **in game** [S-0602]
- No two supports of the same **category** in one skill; the same support can
  go in different skills (a mana-stacking Lich runs Spell Cascade twice, Execute III
  three times). **text** [S-0100]
- **Lineage** supports need a level: **65** for 82 of 87, 25 for Kulemak's
  Dominion and Kurgal's Leash, unknown for the other three (`data/skill-gems-1_0/lineage-levels.tsv`). PoB
  doesn't enforce it; `tools/support_check.py` does. **in game** [S-0264]
- **Lineage** supports (Khatal's, Vorana's, Rakiata's...): one copy across
  all skills. Supports that give global benefits to persistent reservation
  skills (the Clarity family) can't be doubled either. **text**
- Each support socketed adds about 5 of its colour's attribute to a
  cumulative requirement. Kalguuran supports are capped by level (1 at 1, up
  to 6 at 80). **text** [S-0100]
- Persistent supports with Spirit (Clarity II, 20) cost Spirit; check the
  budget ([mechanics/spirit-reservation](../mechanics/spirit-reservation.md)),
  including campaign Spirit PoB leaves out. **text** [S-0042]
- Cost multipliers stack ([mechanics/skill-costs](../mechanics/skill-costs.md)):
  Considered Casting 115%, Khatal's 120%, Cooldown Recovery II 130%. **text** [S-0040, S-0100]

## Pitfalls

- Scanning every support in PoB and ranking by DPS. It ranks one job.
- Swapping a support out to make room when a socket elsewhere is free.
- "Swap X for Y" without checking category, Lineage or Spirit limits.

## Open questions

None open.

- In-game check (Spark): one boss, cast Spark once, watch its life bar or
  hit flashes for 2 s; repeat 20 casts with and without Pierce III. Expect at
  most 2 hits per cast; Pierce wins if it lands the 2nd hit more often.
- In-game check (Comet + Cascade): cast at a large boss's centre 20 times;
  count casts where side impacts visibly hit it. Cascade gains on that boss
  if 2+ impacts land on most casts [S-0223].
