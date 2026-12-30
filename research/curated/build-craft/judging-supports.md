---
id: build-craft/judging-supports
title: Support sockets: what may go together, and where PoB miscounts
summary: Lookup of support socket rules (category, Lineage, levels, attributes) and of what PoB under- and overcounts.
domain: build-craft
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0100, S-0040, S-0042, S-0031, S-0223, S-0264, S-0602]
updated: 2026-12-30
reviewed: pending
---

Labels: **text** = 1.0 game text; **player** = a player's experience (R-0100);
**inference** = reasoning, untested.

## In short

A lookup, not reading: which supports may be socketed together, and where PoB's number for one is wrong. How to judge a support is in
`governance/how-to-build.md`.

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

## Open questions

None open.

- In-game check (Spark): one boss, cast Spark once, watch its life bar or
  hit flashes for 2 s; repeat 20 casts with and without Pierce III. Expect at
  most 2 hits per cast; Pierce wins if it lands the 2nd hit more often.
- In-game check (Comet + Cascade): cast at a large boss's centre 20 times;
  count casts where side impacts visibly hit it. Cascade gains on that boss
  if 2+ impacts land on most casts [S-0223].
