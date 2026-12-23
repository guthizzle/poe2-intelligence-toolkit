---
id: mechanics/meta-gems-energy
title: Meta gems, Energy and triggered spells
summary: How Cast on X gems and Invocations gain and spend Energy in 1.0; rates, charges, Infusions, unobtainable gems.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0025, S-0092, S-0210]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

Labels: **text** = 1.0 game text or client data [S-0025, S-0210]; **PoB
model** = how Path of Building calculates it, not stated by the game;
**likely** = consistent indirect evidence; **inference** = untested
reading. Numbers are gem level 20 before
quality.

## In short

- A meta gem gains **Energy** from its own event and spends it to trigger the
  spells socketed in it. Each meta gem keeps its own count. **text**
- **Cost of a socketed spell = 100 Energy per second of base cast time**
  ("10 Energy per 0.1 seconds"). Comet (2.4 s) costs 240; Spark (0.7 s) 70.
  Modifiers to total use time count **double**. Cast speed does not lower it.
  **text**
- **Cast on X gems** (Critical, Elemental Ailment, Block, Charm Use, Dodge,
  Minion Death...): max Energy = sum of all socketed spells' costs. At max
  they trigger **all** socketed spells and "lose all Energy", so excess
  above max is wasted. **text**
- **Invocations** (Spellslinger, Elemental, Barrier, Reaper's): store up to
  **500** Energy. You press the Invocation (0.2 s cooldown) and it spends
  Energy to trigger the socketed spells, more than once if it has enough.
  **text**
- **Triggered skills never generate Energy** ("Energy cannot be gained from
  direct effects of Triggered Skills"). A trigger cannot feed itself. **text**

## Energy per gem

| Meta gem | Where from | Energy gained | Notes |
|---|---|---|---|
| Cast on Critical | Absent Amulet implicit, Uncut Spirit Gem 14+ | 1 per Power of enemy crit, scaled by the hit's share of the enemy's Ailment Threshold; 57% increased | 100 Spirit; **socketed spells deal 20% less damage** |
| Cast on Elemental Ailment | Absent Amulet, gem | Shock 1/Power; Ignite 1/Power x threshold share; **Freeze 10/Power**; 57% inc. | 100 Spirit |
| Elemental Invocation | Portent Amulet, gem | same rates; 68% inc.; quality +100 max Energy | 60 Spirit, Invocation |
| Cast on Block | Svalinn | 25 per Block | triggered spells **cost nothing** |
| Curse on Block | **not obtainable in 1.0** (S-0210) | 25 per Block | triggers socketed Curses |
| Cast on Charm Use | Bijouborne | **2 per Charge the charm uses** | see pitfalls |
| Cast on Dodge | Absent Amulet, gem | 2 per metre dodge rolled | 100 Spirit |
| Cast on Minion Death | Lament Amulet, gem | 50 per Persistent Minion killed, x minion Power | 30 Spirit; no minion-making spells |
| Thundergod's Wrath | Mjölner | 3/Power hit with Melee Attacks x threshold share | Lightning spells only; cost nothing; 200 damage_+% |
| Fire Spell on Hit | Smith of Kitava (Heat of the Forge) | same as above | Fire spells only; cost nothing; 400 damage_+% |
| Spellslinger | Dueling Wand implicit | 2 per 0.1 s of base cast time of **spells you cast** | Invocation; no Spirit shown |
| Barrier Invocation | Lament Amulet, gem | 1 per 10 ES lost to enemy hits | 30 Spirit |
| Reaper's Invocation | Lament Amulet, gem | 30/Power killed with Melee Attacks | 30 Spirit |
| Feral Invocation | Portent Amulet, gem | 1 per 20 Mana spent | 60 Spirit; makes visages with a Shapeshifting Attack, not spells |
| Cast on Melee Kill / Melee Stun | **not obtainable in 1.0** (S-0210) | text: 300 per melee kill / 200 (Stun), 1000 (Heavy Stun) per Power; stat ids say centi-Energy per Power (3 / 2 / 10) | level 8 only, 60 Spirit; socketed spells get a **0.2 s cooldown**; Melee Kill gives 50% more damage |

Absent, Lament and Portent Amulet meta gems have **no Spirit reservation**.
All of the above **text** [S-0025].

**Energy per hit is capped at the target's Monster Power.** The Ailment
Threshold share is "capped at 100%", so a crit or hit bigger than the enemy's
Ailment Threshold gives no extra (official 1.0.0 notes) **text** [S-0025].
Monster Power (client glossary): Unique enemies always 20; others average
1 (strong 2-3, weak 0.5 or less) x 1 (Normal), 2 (Magic), 5 (Rare)
[S-0210].

1.0 changes **text** [S-0025]: Cast on Critical lost "a hidden multiplier"
(less Energy than 0.5) and its buff is 10% increased Crit Chance (was 20%).
Cast on Elemental Ailment's ignite Energy now scales with the ignite's share of
the threshold, so ignite magnitude and duration add Energy. Fire Spell on Hit
gives 20-400% increased damage (levels 1-20).

## Worked examples (text maths)

- CoC + Comet on a unique boss: needs 240 Energy; a crit dealing at least the
  boss's Ailment Threshold gives the cap, 20 x 1.57 = 31.4, so 8 such crits
  per Comet. Smaller crits give less, in proportion.
- Spellslinger + Comet: casting Spark (0.7 s) gives 14 x 1.57 = 21.98 Energy.
  Each Comet costs 240, so a full 500 bar holds 2 Comets (~23 Sparks to fill).
- Cast on Charm Use: a charm using 20 charges gives 40 x (1 + increases)
  Energy.

## Modifiers to Energy

- Boundless Energy I / II: 35% / 45% increased Energy. Energy Capacitor
  (Invocations): 80% increased max Energy. Energy Retention: 35% chance each
  triggered spell refunds half its cost. **text**
- Items: Seeing Stars "Energy Generation is doubled"; Collapsing Horizon
  "Trigger skills refund half of Energy spent"; Idle Hands 25% on Full Mana (only from a Vaal Cultivation Orb, D-uniques);
  Idol of the Martyr 40% (and 25% reduced Spirit); runes and affinities add
  increased Energy, max Energy, or consume-half chances for Invocations. **text**
- Some skills feed Energy badly (hidden stat): Flame Wall and Solar Orb -50%;
  Incinerate, Candlemaker's Incinerate, Soul Extraction, Flame Breath -98%.
  Midnight Zenith "cannot cause Meta Skills to generate Energy". **text**

## Pitfalls

- **Elevore makes Cast on Charm Use dead.** 1.0 Elevore: "Charms use no
  Charges", and Cast on Charm Use gains Energy per Charge used, so it
  gains none. Pre-1.0 Elevore ("Charms gain 1 charge per Second") did work. Pragmatism
  1.0 says "Charms cannot be Used". **text**
- **Cast speed does nothing for the cost**; only base cast time and total-use
  -time modifiers (counted double) change it. Low-cast-time spells are cheap to
  trigger; Comet and Lightning Conduit (2.4 s) are expensive.
- **More spells in a Cast on X gem raises the bar for all of them** and they
  all fire together. Excess Energy is lost (PoB model), so many small events
  waste less than a few big ones.
- **Spellslinger needs self-cast spells**; triggered spells (from CoC, Charged
  Sparks...) give it nothing. Persistent and proxy-used spells can't go in it.
- **Invocation bar caps at 500**: a socketed total above 500 can never
  trigger (Energy Capacitor raises it).
- **Mana costs**: triggered spells pay their cost unless a line says
  otherwise (Cast on Block, Fire/Lightning Spell on Hit "cost nothing"). Game
  texts treat triggering as paying an "Upfront Cost to Use or Trigger a
  Skill" **text** [S-0092].
- **Infusions and charges**: triggered spells consume them like cast spells;
  Infusion Inhibitor exists to stop "Spells you use or Trigger yourself" from
  doing so **text** [S-0092].
- **CoC's 20% less damage** applies to every socketed spell.
- **PoB shows self-cast DPS** for Spellslinger, Barrier/Reaper's/Feral
  Invocation, Cast on Minion Death and Cast on Melee Kill/Stun: it does not
  model their triggers. Do the Energy maths by hand.

## Interactions

- **Triggered spells consume your charges and Infusions** like cast ones.
  Charge Inhibitor and Infusion Inhibitor stop it for skills "you use or
  Trigger yourself"; no Cast-on or Invocation gem has a "cannot consume"
  line (Mirage meta gems do). Only spells whose text names the charge or
  Infusion consume it, and each repeat consumes its own. **text** [S-0210]
  See mechanics/charges-remnants.
- A triggered spell's own cooldown still limits how often it fires
  (**likely**: PoB models it, and Cast on Melee Kill/Stun only make sense
  this way, as they give socketed spells a 0.2 s cooldown) [S-0210].
- Totems and other objects using your skills share your skill's cooldown and
  can consume your charges and Infusions (1.0 text).
- Rates per Power mean packs give more Energy than single small monsters; a
  unique boss is Power 20 (client glossary).

## Open questions

None open.

- Triggered spells and charges/Infusions: they consume them (Inhibitor gem
  text, S-0210).
- Cast on Melee Kill / Melee Stun: 0.2 s cooldown on socketed spells; not
  obtainable in 1.0 (no Uncut Gem, no item grant, no source) [S-0210].
- Untiered Cast on Shock/Freeze/Ignite/Death/when Stunned/when Damage
  Taken/while Channelling and Curse on Block: legacy data, not obtainable in
  1.0. Shock/Freeze/Ignite became Cast on Elemental Ailment in 0.3.0 [S-0210].

- Meta-triggered spells pay their mana cost unless a line says they cost
  nothing (S-0092, settled by the Lich mana thread).
