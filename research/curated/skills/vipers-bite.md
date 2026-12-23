---
id: skills/vipers-bite
title: Viper's Bite
summary: Dagger strike that turns stacked regular poisons Necrotic, likely past the limit; PoB misses it (1.8M vs 22M+).
domain: skills
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0256, S-0215]
updated: 2026-12-22
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Viper's Bite is a dagger strike that turns "all regular Poison on the target"
into Necrotic Poison and refreshes its duration [S-0256]. Necrotic Poison has
no stack limit [S-0215], so a fast poison skill can stack, then Bite to make
every stack count. PoB 0.27.0 does not model this [S-0256].

## How it works

1. Stack regular poisons with a fast skill such as Viper Strike. Only the
   strongest ones up to the limit deal damage.
2. Use Viper's Bite. The regular poisons become Necrotic and all deal damage.
3. A heavily poisoned target also lures a serpent, whose own poison is Necrotic.

Whether step 2 includes poisons over the limit is **likely, not confirmed**:
the text says "all", and a community guide says over-limit poisons stay on the
target for their full duration [S-0256].

## Numbers

Dual-dagger Assassin, best-roll gear with Mageblood, PoB 0.27.0 [S-0256]:

| Case | Full DPS |
|---|---|
| Over-limit poisons convert, tankier tree (21.6k eHP) | 22.2M |
| Over-limit poisons convert, damage tree (10.1k eHP) | 28.6M |
| They do not convert | 1.8M |
| Viper's Bite serpent alone, one per Bite | 5.8M |

## Pitfalls

- To model it, add "Targets can be affected by +500 of your Poisons at the
  same time" as a custom modifier, and always quote the 1.8M figure too.
- Damage takes a full poison duration (11.6 s here) to build, so steady DPS
  overstates short fights.
- Lethal Venom forbids stacking regular poisons, so it does not fit.

## Open questions

- Do over-limit poisons convert? Best answer: yes (likely). The in-game test is
  T-0039 in projects/test-lab.
