---
id: mechanics/block
title: Block
summary: Block stops all damage of any blockable hit, spells and area included (not its Stun); base max 50%, cap 90%.
domain: mechanics
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0023, S-0202]
updated: 2026-12-21
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

A blocked Hit deals no damage, but you still take its Stun. Passive Chance
to Block comes from holding a Shield and from "chance to Block" mods; maximum
block starts at 50% and PoB caps it at 90%. Block covers every Hit not flagged
unblockable: attacks, spells, projectiles and area hits alike [S-0202]. Raising a shield is guaranteed
block and is separate from Chance to Block [S-0023].

## How it works

- Game text: "Blocking completely prevents the damage of an incoming Hit. You
  will still take any Stun from the Blocked hit. You can't Block while Stunned
  or Frozen." [S-0023]
- Scope: since 0.3.0 "Blocking is no longer limited to Strikes and
  Projectiles by default. All hits that are not specifically unblockable (with
  the red flash) can be blocked." There is no separate spell block in PoE2;
  PoB's spell block equals block chance unless a spell-only mod exists. 1.0
  did not change this. Damage over time can't be blocked [S-0202].
- Some boss skills cannot be blocked; they glow red with an audio cue during
  the windup [S-0023].
- Shields grant passive block plus a blocking skill (Raise Shield for armoured
  shields, Parry for Bucklers and Targes) [S-0023].
- Chance to Block counts only explicit chance-based mods; guaranteed block from
  raising a shield does not change it [S-0023].
- PoB: block = (shield base + flat) x (1 + increased) x more, capped at
  maximum block (50% base + "to maximum Block chance" mods, hard cap 90%)
  [S-0023].
- Fortified: +50% to maximum Block, +50% Block chance, doubles Stun Threshold,
  blocked hits add Heavy Stun buildup on you; ends on Heavy Stun or 4 s after
  the first hit you take [S-0023].
- Turtle Charm sets maximum block to 75% and you take 15% of the damage of
  blocked hits (was 20%); Defensive Stance +4% maximum; small block passives
  are 8% increased Block chance in 1.0 (was 6%) [S-0023].

## Pitfalls

- Block does not stop Stun or Heavy Stun buildup from the blocked hit.
- Unblockable boss skills are often the ones that kill.

## Open questions

None open.
