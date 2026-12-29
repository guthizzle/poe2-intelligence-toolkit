---
id: mechanics/charges-remnants
title: Charges, Infusions and Remnants
summary: Charges do nothing alone (3 max, 15 s); Infusions (3, 20 s); Remnants; makers, consumers, triggered spells, 1.0.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0026, S-0025, S-0044, S-0092, S-0210, S-0211, S-0243, S-0612]
updated: 2026-12-29
reviewed: pending
---

Labels: **text** = 1.0 game text or client data.

## In short

- **Charges** (Endurance, Frenzy, Power) "do not grant any inherent
  benefits"; skills and effects consume them. Max **3** of each, last **15 s**,
  refreshed when you gain another of that type. **text** [S-0026]
- **Infusions** (Fire, Cold, Lightning) are buffs that spells consume for a
  stronger version. Max **3**, last **20 s**. They come from **Infusion
  Remnants**, which last **12 s** on the ground. **text** [S-0026]
- **Remnants** (client glossary): "lingering objects in the world which are
  generally created by player Skills. Walking over a Remnant collects it to
  grant a bonus based on the type of Remnant. Remnants will generally
  disappear if not collected for some time." Types include Mana, charge and
  Infusion Remnants. **text** [S-0211]
- A loop is: something makes charges or Remnants, a skill consumes them, and
  a meta gem turns the events into triggered spells (mechanics/meta-gems-energy).

## Charges

Everything that grants a charge, with its condition: mechanics/charge-sources.

| Effect | Text (1.0) |
|---|---|
| Charge Regulation (30 Spirit) | Frenzy: 19% increased Skill Speed; Power: 30% increased Crit Chance; Endurance: 20% more Armour/Evasion/ES; consumes one of each every 10 s |
| Perpetual Charge (support) | 25% chance not to remove charges "but still count as consuming them" |
| Charged Sparks (support) | generating a Power Charge makes the next 3 spell casts trigger Spark |
| Power Siphon | Power Charge on cull, 76% chance for another |
| Pinnacle of Power | consumes all Power Charges; only usable at maximum |
| Lingering Illusion | destroyed copies drop a Remnant that grants a Power Charge |

What raises a maximum (1.0). **text** [S-0612]

| Source | Endurance | Frenzy | Power |
|---|---|---|---|
| Passive, also as an anoint | Endurance +1 | Fervour +1 (anoint only [S-0243]) | Overflowing Power +1 |
| Corruption +1, as an upgrade +2 | belt | gloves | helmet |
| Boots | - | Darkray Vectors +1 | Powertread +1 |
| Grip of Kulemak ring, some copies only | +1 | +1 | +1 |
| Idol, Shaman with Wisdom of the Maji only | Oak in boots +1 | Kraityn in gloves +1 | Alira in helmet +1 |
| Other | - | - | Legacy of Adonia's Ego in a wand +1; Adonia's Ego wand -1 to +1; Redflare Conduit +3, but you lose all at the maximum |

So Frenzy reaches **7** without a Grip of Kulemak (3, Fervour 1, gloves 2,
boots 1), **8** with one, and one more for that Shaman. A second Grip would
add another: the data shows no limit on wearing two, untested in game.
Three small tree nodes give 2% chance to gain up to max instead [S-0243].
Frenzy consumers that scale per charge (Eviscerate strikes, Spiral Volley
more damage) gain from each.

All **text** [S-0026]. A meta-gem line "Socketed Skills cannot consume Charges"
also exists in the client [S-0026]. Totems and other objects that use your
skills can consume your charges and Infusions, and share your cooldowns
(1.0 change) [S-0026].

## Infusions

- Made by Infusion Remnants: Orb of Storms (Lightning, on expiry), Snap,
  Lightning Warp, Frost Bomb, Living Bomb, Siphon Elements and others.
  **text** [S-0026]
- 1.0: Infusions from Living Bomb, Frost Bomb and Orb of Storms are collected
  automatically from any distance; 1.0.0C makes them vanish if you go very far
  away. At max Infusions a Remnant stays on the ground and no longer resets
  the buff timer. **text** [S-0026]
- Siphon Elements (30 Spirit): 5% chance per Power for a Cold Remnant on
  Freeze, 5% for Fire on igniting a non-ignited target, 5% for Lightning on
  shocking a non-shocked target. **text** [S-0026]
- Max Infusions: caster weapon suffixes "of Collecting" (+1) and "of
  Hoarding" (+2) were added in 1.0. **text** [S-0025]
- Chance not to consume: Ice Nova 20% (was 40%); Snakepit 5-10% for all
  elemental Infusions, only as one of the modifiers a Vaal Cultivation Orb can
  give it (D-uniques), not on an ordinary copy. Fire Infusion gives Firestorm 100% more damage. **text**
  [S-0026]

## Remnants (supports and spirit gems)

- Abundant Remnants I / II: 25% / 35% chance for an extra Remnant.
- Remnant Potency: 25% increased effect. Remnant Resonance: 40% increased
  effect, but it happens 5 s after pickup.
- Harmonic Remnants: collect from further away. Selfless Remnants: allies in
  your Presence get the effect instead of you.
- Mana Remnants (30 Spirit): a Remnant on crit vs an ailing target (once per
  2 s) and 25% on killing an ailing enemy; 281 Mana each; last 8 s.

All **text** [S-0026].

- **Mana Remnants' 2 s timer is global** (one timer for the skill, not one
  per enemy): the stat is a single `..._every_X_ms` = 2000 and the text has no
  "each enemy", which the game writes when a limit is per enemy. So bosses
  give at most 0.5 crit remnants per second before extra-remnant chances.
  **Inference from wording** [S-0092]. Test: crit two ailing enemies in turn
  for 10 s; 5 remnants means global, about 10 means per enemy.
- Passive tree: "chance to create an additional Remnant" (Remnant Attraction
  10%, small nodes 5%) and Empowering Remnants (15% chance to grant effects
  twice) apply to every Remnant you create, Infusion Remnants included.
  Whether tree and support "additional" chances add together is
  **unverified** [S-0092].

## Infusion to Power Charge loops

- **Siphon Elements** rolls once per **new** ailment: Lightning Remnant on
  shocking a **non-Shocked** target, Fire on igniting a non-Ignited one (5%
  + 0.1% per 1% quality, flat), Cold on Freezing (same chance **per monster
  Power**) **text** [S-0092]. A boss that stays shocked (8 s on monsters)
  gives one roll per 8 s at most; packs give one roll per new target.
- **Elemental Equilibrium** (tree) swaps the Infusion you create: Fire to
  Lightning, Lightning to Cold, Cold to Fire **text** [S-0092]. With Spark
  (consumes Cold) shocks feed Spark; freezes feed Comet (consumes Fire);
  ignites become Lightning Infusions, which those two don't use.
- **Infusion of Power** (tree): a Power Charge per Elemental Infusion
  consumed. Lich **Price of Power** then has the next spell consume it.
  Well of Power (3%) and the 1% small nodes pay mana per charge consumed
  **text** [S-0092].
- **Powered by Verisium** (Ward cost, cooldown): 2 Verisium Infusions per
  cast at level 7 (6.4 s cooldown, 49 Ward), 4 at level 20; usable in place
  of any Elemental Infusion, used after real ones **text** [S-0092].
  **They don't feed Infusion of Power** (best evidence): a player running
  Verisium with an Infusion of Power anoint got no Power Charges, the client
  keeps Verisium a separate buff, and Stormweaver's on-collect node also
  ignores it (players, 0.5) [S-0092].
- Rate model: charges/s = infusions consumed/s, capped by spells cast/s
  (one charge per spell) and by the 3-charge pool; mana/s = charges/s x
  mana per charge. **inference** [S-0092].

## Charge maximums, keystones and other counters

- **Maximum** 3 of each type is a client constant. 1.0 removed most "+max
  charges" tree sources: only notables that gave +2 remain, now +1. Example
  of a consumer's resource payback: Well of Power, 3% of max Mana per Power
  Charge consumed (was 5%; D-passive-tree-diff-0_5-to-1_0). **text** [S-0044]
- **Resonance**: gain Power instead of Frenzy, Frenzy instead of Endurance,
  Endurance instead of Power. **Conduit**: charges you would gain go to Allies
  in your Presence instead. **Ancestral Bond**: no charge requirement for
  placing totems. **text** [S-0044]
- Lich **Price of Power** cannot add a Power Charge consumption to spells that
  already consume them (one per spell). **text** [S-0044]
- Other counters with their own client maximums: Righteous charges 5, Blood
  Scythe charges 5; Brutal charges (3% chance of triple damage, 10% stun
  threshold each); Absorption charges (12% of elemental damage taken goes to
  ES over 4 s each). **text** [S-0044]
- Gainers: mechanics/charge-sources. Consumers: D-skill-gems-1_0 `lookup/mechanic/power-charge.md`
  (also frenzy, endurance), D-uniques `by-mechanic/charges.md`.

## Pitfalls

- Charges alone do nothing in PoE2; a "+1 max Power Charge" only helps if a
  skill or effect consumes or checks them. **text**
- Resource paid back per consumed charge (Well of Power, "per Power Charge
  consumed") scales with how many you consume, so it is capped by how often
  you can regain them, not by how many you hold. **text** (arithmetic)
- Perpetual Charge still counts as consuming, so on-consume effects fire.
  **text**
- **Spells triggered by meta gems consume your Infusions and charges** like
  cast spells. Charge Inhibitor and Infusion Inhibitor are worded for skills
  "you use or Trigger yourself" and stop it; no Cast-on or Invocation gem
  says "cannot consume" (Mirage meta gems do). So a CoC Comet eats a Fire
  Infusion and, with Price of Power, a Power Charge. **text** [S-0210, S-0092]
- Only skills whose text names the charge or Infusion consume it, and a
  skill that repeats must consume one per repeat. **text** [S-0211, S-0210]

## Open questions

None open.

- Remnant definition: client glossary, quoted in "In short" [S-0211].
- Meta-triggered spells consume Infusions and charges [S-0210, S-0092].
- In-game check: whether the Mana Remnants timer is global (wording says so;
  test above, S-0092).
