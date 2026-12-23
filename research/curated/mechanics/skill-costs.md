---
id: mechanics/skill-costs
title: Skill costs and cost multipliers
summary: 1.0 skill costs: cost types, support multipliers, less cost, efficiency, Eldritch Battery x2, Phylactery x1.5.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0040, S-0041, S-0092, S-0212]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

A skill's cost starts from its gem cost (plus flat extras such as Archmage's
% of maximum Mana), is multiplied by every support's cost multiplier, then by
increased/reduced cost, then by each "more/less cost" line, and is finally
divided by (1 + cost efficiency). Eldritch Battery ("Mana Costs are Doubled")
and Crystalline Phylactery (50% more Mana Cost with no ES) are separate "more"
multipliers, so together they triple mana costs [S-0040]. In-game tooltip
numbers match this order: Archmage's added cost goes in **before** the support
multipliers, and Battery's doubling applies to the whole cost [S-0212].

## How it works

- **Upfront vs per second.** "3 Mana" is paid once per use; "3 Mana per
  second" is paid while the skill runs. The difference matters for "Take Mana
  Costs as Damage": upfront becomes a Hit, per-second becomes damage over time [S-0040].
- **Resources.** Costs can be Mana, Life, ES, Rage, Runic Ward, Souls, a % of
  Mana/Life/ES/Ward, or % of unreserved Mana, flat or per second [S-0040].
- **When it is paid.** A client flag says players pay the cost over the
  start of the skill animation; the exact timing isn't described [S-0040].
- **No cost vs 0 cost.** Since 1.0, inherently triggered skills and supports
  that showed "0 Mana Cost" have no cost at all, so added costs (extra Mana,
  Life or Rage) no longer attach to them [S-0040].
- **Not enough mana** stops the skill, except under Atmospheric Mana: casting
  and triggering spells still work if you reached Low Mana (35% or less) in
  the past 4 s while a supported skill is active [S-0040, S-0041].
- **Atmospheric Mana is an event, not a state.** Its internal stat is "spells
  usable without mana cost for 4000 ms on reaching low mana". Reading the
  wording: the 4 s window starts when you drop to 35% or below; sitting under
  35% does not restart it; going back above 35% (a remnant, regen while not
  casting) and dropping again starts a new window. **Inference**, untested;
  no source names a re-trigger cooldown [S-0092].
- **Triggered spells pay their cost.** Game texts say so ("Upfront Cost to
  Use or Trigger a Skill", "no Cost if Triggered" as a special case, "150%
  more Cost" for triggered spells, Atmospheric Mana's "Triggering Spells"),
  so a Cast on Critical spell costs its mana when triggered [S-0092].

## The formula (PoB 0.27; tooltip-checked)

cost = round( (gem cost + flat added cost) x product(support multipliers)
x (1 + increased cost) x product(more/less cost) / (1 + cost efficiency) ) + flat "+N cost"

- Support multipliers are multiplied together first (PoB floors to 4 digits) [S-0040].
- **Efficiency is a divisor**, not a "less": 25% increased efficiency means
  cost / 1.25 = 80%, 100% increased means 50% [S-0040].
- PoB rounds each step (down when raising, up when lowering), so it can be a
  point off the game [S-0040].
- **Checked in game (0.2.0 tooltips):** Spark base 119, supports 1.15 x 1.2^4
  = x2.385: 283. With Archmage (6.2% of 1,908 Mana): (119 + 118.3) x 2.385 =
  565, shown 565 (adding after supports would give 401). With Eldritch Battery
  (3,047 Mana): (119 + 188.9) x 2.385 = 734, x2 = 1,468, shown 1,468
  [S-0212]. 1.0 changed support multipliers, not the calculation.
- Increased cost, "less cost" and efficiency are all multipliers, so their
  relative order only shifts rounding by about a point [S-0212].

## Numbers

| Source | Line | Effect on cost |
|---|---|---|
| Support gems | "N% cost multiplier" | 110-150% on most; 120% is the commonest (141 gems); 200% on Fist of War III, Zarokh's Revolt; 90% on Dialla's Desire [S-0040] |
| Efficiency I / II | 30% / 40% less Cost | x0.70 / x0.60 [S-0040] |
| Zenith II | 25% increased Mana Cost Efficiency | / 1.25 [S-0040] |
| Uhtred's Rite | 20% increased Mana Cost Efficiency after a Mana Flask in the past 8 s | / 1.20 [S-0040] |
| Animus Splinters | 20% increased Cost Efficiency | / 1.20 [S-0040] |
| Archmage (100 Spirit) | non-channelling spells cost an extra 6.7% (gem 14, the lowest obtainable) to 6.1% (gem 20) of max Mana (data has 8% at gem 1) | added to base, then multiplied (tooltip-checked) [S-0040, S-0212] |
| Eldritch Battery | Mana Costs are Doubled (and all ES becomes Mana) | x2 [S-0040] |
| Crystalline Phylactery (Lich) | 50% more Mana Cost of Skills if you have no ES | x1.5; always on with Eldritch Battery [S-0040] |
| Wildsurge Incantation | Storm and Plant spells cost 50% less | x0.5 [S-0040] |
| Runic Bindings | 2% reduced cost efficiency each, up to 10 | cost / 0.98 ... / 0.80 [S-0040] |

**Worked example** (a mana-stacking Lich on the 0.5 tree, PoB): Spark (157 + Archmage 214) x 1.32 x
1.20 x 3.00 / 1.35 = 1,302 mana. The x3.00 is Eldritch Battery x Phylactery.

## Interactions

- **Eldritch Battery + Phylactery.** Battery converts 100% of ES to Mana, so you
  always have 0 ES and the Phylactery's "no Energy Shield" condition is always
  met: x3 on every mana cost [S-0040].
- **Archmage scales with the multipliers.** Its % of max Mana is added before
  multipliers (tooltip-checked, S-0212), so with x3 from Battery and Phylactery a level-20 Archmage
  costs about 18% of max mana per spell before supports. Stacking mana does not
  help, because cost and pool grow together [S-0040].
- **Life costs.** Blood Magic (no Mana; mana costs become life costs) and
  Lifetap (same for supported skills) move the cost to Life. PoB converts the
  base cost first, then applies generic "Cost" and Life-specific modifiers, so
  mana-only lines (Mana Cost Efficiency, "Mana Costs are Doubled") stop
  applying [S-0040]. The client's Stat Conversion rule says the same: a
  converted stat scales with modifiers to the new stat, not the old [S-0212].
- **Mind Over Matter** doesn't touch costs but halves mana recovery, so it
  makes high costs harder to sustain ([mechanics/recovery](recovery.md)).

## Pitfalls

- "less Cost" (Efficiency) and "increased Cost Efficiency" (Zenith II) are
  different maths: 40% less is x0.60, 40% increased efficiency is /1.40 = x0.71.
- Reduced efficiency (Runic Bindings) raises cost.
- PoB doesn't model every cost line; check unusual ones on the gem page in
  D-skill-gems-1_0.

## Open questions

None open.

- Order of operations and Archmage: settled by tooltip numbers (above,
  S-0212). PoE1's official 3.25.0 Hotfix 7 fixed Archmage to add its cost
  "before multipliers" too.
- Per-gem 1.0 base costs and multipliers live in D-skill-gems-1_0, not here.
- In-game check (only to confirm 1.0 rounding, optional): equip one spell
  with Archmage and one 120% support, note Spark's base cost B and your
  maximum Mana M; the tooltip should read floor((B + Archmage% x M) x 1.2).
