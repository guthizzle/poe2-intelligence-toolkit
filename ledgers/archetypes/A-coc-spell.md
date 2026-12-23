---
id: A-coc-spell
title: "Archetype template: trigger-engine caster (Cast on Critical / Cast on Ailment)"
summary: Self-cast hitter feeds a meta gem that triggers payload spells; loop via Infusions, Remnants or charges.
game_version: 1.0.0c
updated: 2026-12-21
status: current
confidence: likely
---

## When to use it

A spell you cast yourself (the "feeder") generates Energy for a meta gem
(Cast on Critical, Cast on Elemental Ailment) that fires one or more payload
spells. The owner's favourite family (V-0009). Examples: their Spark + CoC Lich, Stormweaver Cast on Elemental Ailment staff casters
(meta/archetypes-1-0).

## Job map (starting shell)

| Job | Slot | What fills it | Library |
|---|---|---|---|
| Feeder (damage + Energy) | self-cast spell, 5 supports | many hits per cast (Spark, Snap) | mechanics/meta-gems-energy |
| Payload | meta gem + 1-3 spells | area spells that consume Infusions | mechanics/charges-remnants |
| Clear | payload area, cascades, or an on-pickup spell | Spell Cascade, Explosive Transmutation | build-craft/judging-supports |
| Mobility | Blink (Spirit) + cooldown support | Khatal's on a Remnant skill | C-0003 |
| Sustain | Mana Remnants, efficiency, regen | see Lich budget | mechanics/skill-costs, mechanics/recovery |
| Defence | ES / MoM / Runic Ward | Remnants of Kalguur | mechanics/energy-shield, mechanics/damage-taken-order |

## Supports by job

- Feeder: supports that raise hits per second or Energy, not single-hit PoB
  DPS. Pierce III on Spark (C-0001). Considered Casting only on self-cast
  (C-0009).
- Payload: Spell Cascade for area and big-boss multi-hit (C-0002, PV-0002);
  Boundless Energy II as a meta support lowers crits needed (C-0017).
- Never Charge Regulation when Price of Power spends every charge (C-0008).

## Defence, resistances, rarity

- Cap fire, cold, lightning at 75% first (V-0025; mechanics/resistances).
- Rarity 100% minimum, 150% ideal from gear (items/item-rarity; V-0024).
- Eldritch Battery: only local ES and mana count, not global % ES (C-0006).

## Tree

- Read every "when you consume" and "per charge" line first
  (`python tools/tree_path.py list`). Lich loop: Infusion of Power, Price of
  Power, Well of Power (C-0004); Elemental Equilibrium to steer Infusion
  colours (C-0005).

## Score it

- Check the feeder's stat set (PV-0010) and campaign Spirit (PV-0011).
- Multiply feeder single-target and CoC energy by the re-hit factor
  (PV-0001) and payload by cascade impacts (PV-0002); say you did.
- `python tools/juice_boss.py ttk --pob <export.xml> --element <type>`:
  the Lich at ~400k took ~333 s; the bar is ~7M PoB DPS for under
  10 s (endgame/juiced-map-boss).

- Build feel: the Lich dev file counts 2 (Spark, and Powered by Verisium, a 5 s cooldown Ward spell; mark it `--auto` if it is not pressed). Blink is on dodge, Comet triggered, Explosive Transmutation and Remnants set once (`tools/build_feel.py`). Trigger casters reach 1-2 buttons naturally (build-craft/build-feel).

## Traps

V-0019 (PoB-ranked swaps), V-0020 (tree by name), C-0010 (Elevore + Cast on
Charm Use), C-0016 (Verisium doesn't feed Infusion of Power).

## Change log

| Date | Change | From |
|---|---|---|
| 2026-12-21 | Build feel line added (R-0322) | build-craft/build-feel |
| 2026-12-21 | Seeded from the Lich threads | a finished build |
