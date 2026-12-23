---
id: skills/gas-arrow
title: Gas Arrow: one poison per target, and the explosion is the damage
summary: Cloud 273-779% as one Necrotic Poison, explosion 307-876% fire. On one boss the explosion is worth 5.6 s of poison.
domain: skills
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0557, S-0001, S-0020, S-0563]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

An arrow leaves a gas cloud for 4 seconds. The cloud puts **one** Necrotic Poison on each enemy inside, and a **Detonator**
skill blows it up for fire damage. More clouds don't stack on one target. One explosion is worth about 5.6 seconds of the
cloud's poison, so a boss build scales the explosion as fire; poison supports suit clearing and levelling [S-0557].

## Numbers

| Gem level (character level) | Arrow | Cloud | Explosion | Mana |
|---|---|---|---|---|
| 7 (22) | 49% | 273% | 307% | 19 |
| 11 (41) | 60% | 362% | 407% | 29 |
| 15 (64) | 73% | 496% | 558% | 41 |
| 20 (90) | 94% | 779% | 876% | 62 |
| 21 | 98% | 857% | 964% | 67 |

Percent of weapon damage. Tier 7, bow only. Radius 1.8 m; the cloud grows 20% a second, up to 80% [S-0557].

**Poison against explosion** (own sum). Poison is 20% of the hit's physical and chaos damage a second [S-0001]. At level 20
the cloud gives 156% of the weapon's physical and chaos damage a second for as long as the target stands in it. The
explosion gives 876% at once: 5.6 seconds of poison, the same ratio at every level. Before supports, resistances and
armour.

## How it works

- **The cloud** poisons "as though hitting". The poison stays while the target is inside, isn't counted towards the poison
  limit, and can't be spread. "A target cannot be affected by multiple poisons from Gas Clouds at once" [S-0557].
- **The explosion** turns all physical into fire. Clouds that explode together hit a target once [S-0557].
- **Detonators.** With a bow: Detonating Arrow (tier 9, level 31). Without a weapon rule: Fire Trap (tier 5),
  Detonate Dead (tier 7), Detonate (tier 9), and the Explosive Retreat support on a skill
  that puts you into Stealth. Black Powder Blitz comes only from an item.
  Explosive Shot and Explosive Grenade need a crossbow. Ignited enemies no longer set it off [S-0557].

## Interactions

| Aim | Take | Leave |
|---|---|---|
| Explosion (bosses) | Fire Mastery, Heavy Projectiles, Elemental Armament, Fire Attunement (25% as extra fire); fire resistance reduction | Deadly Poison: 25-30% less hit damage |
| Cloud (clear, levelling) | Deadly Poison (75%, then 100% more), Swift Affliction (30% more, shorter), + gem levels | Corrosion (breaks armour), Fire Attunement (fire doesn't poison) |
| Clear | Bursting Plague, Encroaching Ground, more arrows | |

- **Ladder.** 62% of 10,700 Infiltrators play it (23 December), all-fire: The Flame of Hope turns the bow to fire and grants Blazing Vortex,
  which copies the arrows; Elemental Weakness and Frost Bomb strip resistance [S-0020, S-0563].
- **Pathfinder.** Overwhelming Toxicity doubles the limit of ordinary poisons. It does nothing for the cloud, only for other
  poison skills beside it.

**Levelling.** Poisonburst Arrow from level 1, Plague Bearer with the first 30 Spirit (10), Toxic Growth for bosses (14), Gas
Arrow at 22 with a level 7 Uncut Skill Gem [S-0557]. Steps: `projects/gas-arrow-leveling/plan.md`.

## Pitfalls

- Most guides predate 1.0 and stack clouds or poison limit for boss damage. Neither works on the cloud now [S-0557].
- PoB lists arrow, cloud and explosion as separate parts and can't know how often you detonate. Multiply the explosion by
  your own detonations a second.

## Open questions

- Damage per detonation in play: the sum above is from text. Test: one boss, no other damage; film ten detonations and ten
  clouds left to run out, read the life lost with `tools/bossbar.py`. Expect a ratio near 5.6 with no supports.
