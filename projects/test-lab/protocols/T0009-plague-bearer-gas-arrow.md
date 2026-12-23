---
id: T-0009..T-0012
title: Plague Bearer and Gas Arrow (nova poison scaling, Gas Arrow fill, Overwhelming Toxicity, cloud stacking)
summary: Plague Bearer support scaling and three Gas Arrow questions, read from boss-bar and buff frames.
game_version: 1.0.0c
status: answered
known_by: theoretical
answers: status.md "Plague Bearer recorded boss test", "burst-meter ... first real recording", "3 Gas Arrow tests"; skills/plague-bearer open questions 1-2
best_answer: per test below (skills/plague-bearer, mechanics/poison, S-0002, R-0009)
---

Shared fixed conditions: same character and gear; same boss type and map tier (area level from
Client.txt); no other damage on the boss during the measured window; boss without energy shield
and map without monster regeneration or ailment-avoid mods (checked from the map's Ctrl+C copy);
Ctrl+C on Plague Bearer and its supports at the start of each run. The boss bar is read with
`projects/burst-meter` (`burst_meter.py measure`) on a Game Bar recording, or with
`testlab.py track --region boss_bar --mode fill` on region frames; the first real run is also the
check of burst-meter's bar reading (its `LABEL_strip.png`, read by Claude).

## T-0009 Do supports scale Plague Bearer's nova poison?

> Pool check 2026-12-22: Settled by the sweep note below.

> Settled 2026-12-21 (sweep): game text puts "unscalable" on the nova hit only; Necrotic Poison "behaves identically to regular Poison", so Magnitude and duration should scale it (likely; PoB 0.27.0 models it so) [S-0002]. Run as an optional confirmation.

**Best answer now.** Lean **yes** (data hint): Plague Bearer's own quality stat is "increased
Magnitude of Poison", which would do nothing if magnitude didn't apply (R-0009, skills/plague-
bearer). Unscaled, the poison is 20%/s of the hit for 4 s ≈ 0.8 × the hit.

- **H1** magnitude applies: poison/hit with Deadly Poison II ≈ 2 × control (its 100% more).
- **H0** fully unscalable: poison/hit unchanged (within control spread).

| What | Captured by | Read by |
|---|---|---|
| poison/hit (hit is the stored amount, an in-run yardstick) | Game Bar recording of the boss bar, F8 just before release | `burst_meter.py measure` → `compare`; or `testlab.py track --mode fill` + `steps` |
| Stored amount before release | F8 of the buff | `ocr --numbers` on the buff counter |

Runs: control `T0009-C1..C3` (base), variable `T0009-V1..V3` (+ Deadly Poison II). Optional
`T0009-S1..S2` (Swift Affliction instead) for duration.

Steps (owner):
1. Start capture, label `T0009-C1`. **Ctrl+C** on Plague Bearer.
2. Fill Plague Bearer on trash, walk to the boss without hitting it. **Win+Alt+R**. **F8** with
   the buff visible.
3. Release Plague Bearer as the first damage on the boss. Then only dodge until the bar stops
   falling, plus 2 s. **Win+Alt+R**. Stop capture.
4. Repeat for C2, C3 on the same boss type. Socket Deadly Poison II, **Ctrl+C** on it, and run
   V1-V3 the same way.

Analysis (Claude): `burst_meter.py roi` once (Claude picks the box from a frame), `measure` per
run, `compare` all; check `LABEL_strip.png` edges sit on the bar end.

Pass/fail: H1 if mean poison/hit(V) / mean(C) ≥ 1.6 and beyond the control range; H0 if the
ratio is within the control range (and under 1.2). A hit chunk 30% smaller with Deadly Poison
(its "less Damage with Hits") would mean the hit is not fully unscalable (question 2).

## T-0010 Does Gas Arrow alone fill Plague Bearer?

> Pool check 2026-12-22: Answered, likely: yes. Plague Bearer stores a share of the damage your poisons deal, and Necrotic Poison from other skills counts; only its own nova's poison is left out [S-0002].

**Best answer now.** Yes, likely (skills/plague-bearer, S-0002).

- **H1** the stored amount rises while only Gas Arrow hits.
- **H0** it stays flat.

| What | Captured by | Read by |
|---|---|---|
| Stored amount every second | region `buffs` 20 fps (or F8 every 3 s) | `ocr --numbers` per frame/screenshot |

Runs: control = 20 s standing near the boss without attacking (stored must stay flat); variable
= 20 s of only Gas Arrow. 2 each.

Steps (owner): 1. Start capture `-Fps 20`, label `T0010-C1`; with Plague Bearer empty, stand near
a boss 20 s without attacking, **F8** at start and end. 2. Label `T0010-V1`: only Gas Arrow at
the boss for 20 s, **F8** at start and end. 3. Repeat both. Stop capture.

Pass/fail: H1 if the stored amount rises in both V runs and not in C; H0 if V stays within C's
change.

## T-0011 Does Overwhelming Toxicity change the cloud's Necrotic Poison?

> Pool check 2026-12-22: Answered, likely: no gain, and possibly a loss. Overwhelming Toxicity doubles the poison limit, which Necrotic Poison ignores, and halves poison duration; the cloud's poison stays for as long as the target is in the cloud [S-0001, R-0006].

**Best answer now.** No gain, likely (see the pool check above).

- **H1** boss life drain rate during the cloud changes by the node's stated amount.
- **H0** no change beyond control spread.

| What | Captured by | Read by |
|---|---|---|
| Boss bar drain %/s while one cloud ticks | Game Bar recording | `testlab.py track --mode fill` → slope between F8 marks |

Runs: control = node unallocated, variable = allocated (Ctrl+C on Gas Arrow both times); 3 each,
one cloud, no other damage.

Steps (owner): 1. Start capture, `T0011-C1`, **Win+Alt+R**. 2. **F8**, fire one Gas Arrow at the
boss, nothing else for 6 s. 3. Repeat twice. Stop. 4. Allocate the node, repeat as `T0011-V1..3`.

Pass/fail: H1 if the mean drain rate ratio V/C differs from 1 by more than the control spread and
matches the node's number ±15%; H0 otherwise.

## T-0012 Do overlapping Gas Arrow clouds stack Necrotic Poison?

> Pool check 2026-12-22: Answered: no. "A target cannot be affected by multiple poisons from Gas Clouds at once" (official 1.0.0 notes, R-0090).

**Best answer now.** No, they don't stack (R-0090).

- **H1** three clouds ≈ 3 × the drain of one.
- **H0** ≈ 1 × (no stacking).

| What | Captured by | Read by |
|---|---|---|
| Boss bar drain %/s | Game Bar recording | `track --mode fill`, slope per window; `compare --ratio 2.0` |

Runs: control = 1 cloud (3 runs), variable = 3 clouds on the same spot (3 runs).

Steps (owner): 1. Start capture, `T0012`, **Win+Alt+R**. 2. **F8**, one Gas Arrow, wait 6 s;
three times. 3. **F8**, three Gas Arrows on the same spot within 1 s, wait 6 s; three times.
4. **Win+Alt+R**, stop capture.

Pass/fail: H1 if the drain ratio ≥ 2.0; H0 if ≤ 1.3; between is partial stacking (report the
number).

## Result

Not run yet.
