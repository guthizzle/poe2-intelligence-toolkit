---
id: S-0092
title: Mana recovery scope (MoM), Mana Remnants timer, Atmospheric Mana, infusion to Power Charge loop
summary: MoM recovery scope, Mana Remnants 2 s timer, Atmospheric Mana 4 s window, Siphon/EE/Verisium Power Charge loop.
domain: mechanics
from: [R-0094, R-0095, R-0096, R-0103]
game_version: 1.0.0
status: curated
---

## Claims

### Mind Over Matter's "50% less Mana Recovery Rate"

- PoB applies the recovery-rate multiplier to regeneration, flask recovery per second, recoup and
  leech; it applies none to instant on-kill gains. (1.0.0, PoB 0.27.0) [R-0094]
- Players report MoM halves a mana flask's recovery while keeping its duration. (0.4) [R-0096]
- Lavianga's Spirits under MoM: tooltip "58 Mana every 2 seconds" showed 14.5/s on the character
  sheet, half of 29/s. (0.4) [R-0096]
- Increased mana recovery rate adds to increased mana regeneration rate for regen; MoM's less
  multiplies. (PoB 1.0.0; players 0.1) [R-0094, R-0096]
- No source tests MoM against Mana Remnants pickups or "Recover X% of maximum Mana when you
  consume a Power Charge". Both are instant gains; PoB models neither. [R-0094]
- PoE1 players (same engine, same wording): recovery rate applies only to recovery over time
  (regen, leech, flasks); "instant does not have any rate". (PoE1) [R-0103]

### Lavianga's Spirits and Celestial Concoction

- Lavianga's (Gargantuan Mana Flask: 185 mana over 2 s) recovers continuously: the character
  sheet lists it as mana recovery per second from flasks, tooltip amount per 2 s. (0.4) [R-0094, R-0096]
- Players report a 0.5.2 bug (still reported September 2026): the flask's per-second mana is
  listed but not added to total recovery. Unknown in 1.0. (0.5) [R-0096]
- Celestial Concoction: "Increases and Reductions to Mana Regeneration Rate also apply to amount
  of Mana Recovered by Flasks". PoB does not parse it. (1.0.0) [R-0094, R-0095]

### Mana Remnants timer

- Crit spawn is a single skill stat, `..._every_X_ms` = 2000, text "no more than once every 2
  seconds", with no per-enemy scope; per-enemy limits are worded "each enemy" elsewhere.
  (1.0.0) [R-0094]
- 25% chance on killing an enemy with an Elemental Ailment; remnants last 8 s. (1.0.0) [R-0094]

### Atmospheric Mana

- Internal stat: spells usable without mana cost for 4000 ms "on reaching low mana". Text:
  insufficient Mana doesn't prevent casting or Triggering Spells if you reached Low Mana Recently
  while a Supported Skill is active. (1.0.0) [R-0094]
- The same "on reaching Low X" event wording is used by other stats (Endurance Charge on reaching
  Low Life, once every 2 s). (1.0.0) [R-0094]

### Triggered spells pay costs

- Stat texts treat triggered spells as having a cost: "Upfront Cost to Use or Trigger a Skill",
  "Socketed Lightning Spells have no Cost if Triggered", "Spells Triggered this way have 150% more
  Cost", and Atmospheric Mana's "casting or Triggering Spells". (1.0.0) [R-0094]

### Triggered spells consume Infusions and charges

- Infusion Inhibitor (1.0): "Supports Infusible Spells you use or Trigger yourself ... prevents
  them from consuming Infusions", so spells you Trigger yourself consume Infusions by default.
  (1.0.0) [R-0103]
- "Cannot consume Charges" is written onto specific triggered skills (Chaos Surge, Elemental
  Surge, Gemini Surge, Mirage Archer...), so triggered skills consume charges by default.
  (1.0.0) [R-0103]

### Verisium Infusions

- Glossary: a Verisium Infusion "can be used instead of any of the Elemental Infusions"; skills
  use non-Verisium Infusions first. Client data keeps it a separate buff with its own maximum.
  (1.0.0) [R-0103]
- One player (0.5, July 2026) ran Powered by Verisium with an Infusion of Power anoint and got no
  Power Charges. Another found Stormweaver's on-collect node ignores Verisium. (0.5) [R-0103]

### Lavianga's after 0.5.2

- Reports run to 2026-09-14 ("still bugged"), all about the character-sheet total; a separate
  report says the effect stops after death until re-equipped. No 1.0 note mentions Lavianga's.
  (0.5) [R-0103]

### Infusion and Power Charge loop (an example Lich tree)

- Siphon Elements: 5% (+0.1% per 1% quality) chance for a Lightning Remnant on shocking a
  non-Shocked target and a Fire Remnant on igniting a non-Ignited target (flat), Cold Remnant on
  Freezing at that chance per monster Power. (1.0.0) [R-0094]
- Elemental Equilibrium swaps created Infusion Remnants: Fire to Lightning, Lightning to Cold,
  Cold to Fire. (1.0.0) [R-0095]
- Infusion of Power: a Power Charge when you consume an Elemental Infusion. Price of Power: spells
  that don't already consume Power Charges consume one if able. Well of Power 3% and three 1%
  nodes: 6% of maximum Mana per Power Charge consumed. (1.0.0) [R-0095]
- Powered by Verisium level 7: 2 Verisium Infusions per cast, 6.4 s cooldown, 49 Ward; they "can
  be used in place of any Elemental Infusions". (1.0.0) [R-0094]
- Tree remnant nodes: 10% + 5% + 5% chance for an additional Remnant; 15% chance for Remnants to
  grant their effects twice. (1.0.0) [R-0095]

## Conflicts

- None between sources. PoB's "flask counted only with EffectNotRemoved" and the player
  character-sheet reading of Lavianga's agree that a constant flask is a per-second recovery.

## Gaps

- MoM vs Mana Remnants and power-charge mana (instant gains): no PoE2 test; PoE1 rule says not
  affected.
- Atmospheric Mana: whether staying under 35% keeps the window (wording says it doesn't), and
  whether there is a re-trigger cooldown.
- Verisium and Infusion of Power: one negative player report, no test in 1.0.
- Whether "additional Remnant" chances from supports and the tree add together.
- Whether Lavianga's character-sheet bug survives in 1.0 (no fix announced).
