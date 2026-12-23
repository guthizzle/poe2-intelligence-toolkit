---
id: T-0024..T-0030
title: Core mechanics and build-craft tests (chill floor, cold heavy stun, crit re-roll, self-hit armour, MoM vs ES, Spark Pierce, Comet Cascade)
summary: Seven game-text vs PoB conflicts and build-craft inferences, measured from globe numbers, boss bars and icons.
game_version: 1.0.0c
status: answered
known_by: theoretical; T-0026: unverified; T-0028: unverified (player reports); T-0030: unverified (a player's word)
answers: status.md "Core mechanics conflicts", "Self-hit test", "Mind Over Matter + ES", "Build-craft in game (S-0100)"
best_answer: per test below (S-0023, S-0028, S-0030, S-0100, mechanics/*, build-craft/*)
---

Shared fixed conditions: one character per test, gear and gems unchanged except the variable
(Ctrl+C on the skill and the changed item at the start of each run); the same enemy type and map
tier (area level from Client.txt); no flasks; boss tests on a boss without energy shield or
regeneration. Boss bar and boss stun bar via `boss_bar` / `boss_stun` regions or a Game Bar
recording (Claude picks the box once). Needs T-0001.

## T-0024 Are chills under 30% ignored?

> Pool check 2026-12-22: Settled by the sweep note below.

> Settled 2026-12-21 (sweep): the game is right. Glossary: "Chills smaller than 30% will be ignored"; PoB's 1% flag is a model shortcut. 30% chill needs cold damage of 30% of the ailment threshold (no modifiers) [S-0216]. Optional confirmation of the floor.

**Best answer now.** **Yes, ignored**: game text "chills under 30% are ignored" (R-0063,
mechanics/shock-and-chill). PoB chilling at 1% of threshold is a model shortcut (S-0030).

- **H1** a cold hit too weak for a 30% chill shows no chill on the enemy.
- **H0** a chill debuff appears.

| What | Captured by | Read by |
|---|---|---|
| Chill debuff icon under the boss bar after each hit | Game Bar recording, F8 before each hit | Claude reads the debuff row in the frames 0.2-1 s after each F8 and saves them |

Runs: positive control = a strong cold hit (normal setup) chills (5 hits); variable = the same
skill weakened (level 1 copy, no cold damage modifiers) on a high-life rare/unique (5 hits).
Claude estimates each hit's chill from PoB's chill formula to confirm the weak hits are < 30%.

Steps (owner): 1. Start capture `T0024`, **Win+Alt+R**. **Ctrl+C** on both gem copies. 2. Control:
**F8**, one cold hit on the boss, wait 3 s; 5 times. 3. Swap to the weak copy; **F8**, one hit,
wait 3 s; 5 times. 4. **Win+Alt+R**, stop.

Pass/fail: H1 if control shows a chill on ≥ 4 of 5 and the weak copy on 0 of 5; H0 if the weak
copy chills on ≥ 2 of 5.

## T-0025 Can cold damage build heavy stun?

> Settled 2026-12-21 (sweep): no conflict. Glossary: cold "cannot build up Heavy Stun", and PoB sets ColdCannotHeavyStun on every build (CalcSetup.lua:101) (confirmed) [S-0220]. Not needed.

**Best answer now.** **No**: game text "Cold hits apply Chill and build Freeze but cannot build
Heavy Stun" (R-0063). PoB including Cold in its heavy stun buildup is a model difference (S-0030).

- **H1** a pure cold skill leaves the boss's stun bar flat.
- **H0** the stun bar rises with cold hits.

| What | Captured by | Read by |
|---|---|---|
| Boss stun bar fill after 10 hits | region `boss_stun` (or recording) | `track --mode fill --axis x`, value before vs after |

Runs: positive control = 10 physical hits (the bar must rise); variable = 10 hits of a skill with
only cold damage (no physical, no conversion: checked from its Ctrl+C text). 2 each.

Steps (owner): 1. Start capture `-Fps 20`, `T0025`. **Ctrl+C** both skills. 2. **F8**, 10
physical hits on a fresh boss; walk off until the bar empties. 3. **F8**, 10 cold hits. 4. Repeat.
5. Stop.

Pass/fail: H1 if cold raises the bar < 1% while physical raises it > 5%; H0 if cold raises it
> 3%.

## T-0026 Does a critical hit need a second accuracy roll?

> Pool check 2026-12-22: Best answer stands; no build number has been traced to it, so it is set aside.

> Sweep 2026-12-21: best answer yes for attacks (second roll at the same hit chance), never for spells; no PoE2 dev text [S-0222]. Still worth running.

**Best answer now.** **No re-roll** (lean, inference): no 1.0 game text mentions one (S-0028),
and PoE2's accuracy text says a hit either hits or is evaded; PoB's re-roll is a PoE1 carry-over
(mechanics/damage-calculation lists it as a conflict).

- **H1** on-crit events per attack ≈ hit chance × crit chance.
- **H0** ≈ hit chance² × crit chance (re-roll).

| What | Captured by | Read by |
|---|---|---|
| Count of an on-crit event with no cooldown (e.g. a charge gained on crit) over 100 attacks | region `buffs` 20 fps | Claude counts gains in the frames; `classify` |
| Hit and crit chance | PoB export of the setup, enemy evasion from the monster's level | `classify` |

Setup: needs an on-crit effect with no cooldown and a visible counter, and an evasive target
where PoB's hit chance is 50-70% (so the two hypotheses differ by ≥ 30%). Claude names the
setup for the character used before the run.

Steps (owner): 1. Start capture `-Fps 20`, `T0026`. **Ctrl+C** the skill. 2. **F8**, attack the
evasive target 100 times (count by holding the key ~100 attack times; Claude counts swings
from the frames). 3. Stop.

Pass/fail: H1 if the observed rate is within 15% of hit × crit and ≥ 25% from hit² × crit; H0
the reverse. Binomial noise at 100 attacks is shown with the result.

## T-0027 Does armour reduce self-inflicted physical damage?

> Pool check 2026-12-22: Settled by the sweep note below.

> Settled 2026-12-21 (sweep): yes. Glossary: "Any damage that isn't damage over time is Hit damage", and upfront costs taken as damage are taken as a Hit, so armour applies (confirmed) [S-0200]. Optional confirmation.

**Best answer now.** PoB applies armour to self-hits (R-0054); no 1.0 game text says whether a
self-inflicted hit is a Hit for armour (R-0056). Lean **yes** (PoB's model; inference).

- **H1** the life lost per self-hit is smaller with armour, by the armour formula for that hit
  size.
- **H0** the same with and without armour.

| What | Captured by | Read by |
|---|---|---|
| Life lost per self-hit, net of regen | region `life_text` 20 fps, F8 before each | `steps --min-change 20` |
| Armour on the sheet | F8 of the character sheet | `ocr --stats` |

Runs: control = armour removed (unequip the armour pieces, max life checked), variable = full
armour; 5 self-hits each (Boneshatter Trauma or whatever self-hit the build has).

Steps (owner): 1. Start capture `-Fps 20`, `T0027`. Sheet **F8**. 2. **F8**, one self-hit, wait
2 s; 5 times. 3. Remove the armour pieces, sheet **F8**, repeat step 2. 4. Stop.

Pass/fail: H1 if the armoured loss is below the control's range and within 15% of the formula's
prediction; H0 if within the control's range.

## T-0028 With Mind Over Matter, does a hit take ES before mana?

> Pool check 2026-12-22: Settled by the sweep note below.

> Settled 2026-12-21 (sweep): ES first, then MoM's mana share, then Life (likely: player report, guides, PoB; MoM text unchanged 0.1-1.0) [S-0201]. Optional confirmation.

**Best answer now.** PoB: ES, then MoM's mana share, then life (R-0054); game text says only "All
Damage is taken from Mana before Life" (R-0055). Lean **ES first** (PoB; inference).

- **H1** while ES > 0, hits lower ES and mana doesn't drop (beyond its trend).
- **H0** mana drops while ES is still above 0.

| What | Captured by | Read by |
|---|---|---|
| ES and mana at each incoming hit | regions `es_text` and `mana_text` 20 fps | `track` both, `steps` on each at the same times |

Runs: variable only, 10 hits taken from a weak monster with ES above 50%; the control is each
series' own trend before the hit.

Steps (owner): 1. Start capture `-Fps 20`, `T0028`, with MoM. 2. Stand in a weak pack, don't
cast, take 10 hits while ES stays above half. 3. Stop.

Pass/fail: H1 if ≥ 9 of 10 hits show an ES step and no mana step; H0 if ≥ 3 show a mana step
while ES > 0.

## T-0029 How often does one Spark hit one boss, with vs without Pierce III?

> Pool check 2026-12-22: Settled by the sweep note below.

> Settled 2026-12-21 (sweep): one cast hits one target at most once per 1 s over its 2 s life (client stat spark_min_time_between_target_clearing_ms 1000), so at most 2 hits per cast with or without Pierce; Pierce only makes the second hit more likely [S-0223]. Optional confirmation.

**Best answer now.** Inference (S-0100): with Pierce, a projectile survives its first hit and can
hit the same target again after the 1 s lockout in its 2 s life, so up to 2 hits; the second at
20% less (Pierce III: "20% less damage per enemy pierced"). Without Pierce it ends on the first.

- **H1** boss life lost per cast with Pierce ≈ 1.5-1.8 × without.
- **H0** ≈ 1.0 ×.

| What | Captured by | Read by |
|---|---|---|
| Boss bar lost in the 3 s after a 5-cast burst | Game Bar recording or region `boss_bar`; F8 before each burst | `track --mode fill`, `gain`-style drop per window; `compare --ratio 1.4` |

Runs: control = Spark without Pierce III (3 bursts), variable = with it (3 bursts), same boss.

Steps (owner): 1. Start capture, `T0029`, **Win+Alt+R**. **Ctrl+C** on Spark. 2. **F8**, cast
Spark 5 times at the boss, then stop and wait 3 s; 3 times. 3. Swap in Pierce III, **Ctrl+C** on
Spark, repeat. 4. **Win+Alt+R**, stop.

Pass/fail: H1 if the ratio ≥ 1.4 and beyond control spread; H0 if ≤ 1.15.

## T-0030 Do Comet's Spell Cascade impacts hit one large boss more than once?

> Pool check 2026-12-22: **In the pool.** The answer is only likely, and it decides the Comet Lich: about 5.8M with two impacts, 7.2M with three, less than without Spell Cascade if only one lands [R-0363, PV-0002].

> **Answered by the owner 2026-12-22: all three can hit** (R-0387). Player knowledge, not a measurement; the test was not run and is no longer needed.

> Sweep 2026-12-21: yes, each cascade impact hits what its area reaches; one per side, 30% less (likely; 0.1 report, Cascade unchanged) [S-0223]. Optional confirmation.

**Best answer now.** Spell Cascade adds two impacts beside the target area, with 20% less area
and 30% less damage (S-0100). On a large boss the side impacts may overlap its body (inference),
so per cast 3 × 0.7 = 2.1 of a plain Comet; if they miss, 0.7.

- **H1** life lost per Comet with Cascade ≈ 1.4-2.1 × without.
- **H0** ≈ 0.7 ×.

| What | Captured by | Read by |
|---|---|---|
| Boss bar lost per Comet | Game Bar recording; F8 before each cast | `track --mode fill`, `steps` per cast; `compare --ratio 1.2` |

Runs: control = Comet without Cascade (one 30 s take, 8 casts about 3 s apart), variable = with
(the same), the same large boss. No other damage and no Infusions, since a Fire Infusion adds a
second blast. Each cast is its own reading; compare the medians, and leave out crits (steps about
twice the others) in both takes.

Steps (owner): the app take above.

Pass/fail: H1 if the ratio ≥ 1.2; H0 if ≤ 0.85; between means the side impacts hit sometimes
(report the share).

## Result

Not run yet.
