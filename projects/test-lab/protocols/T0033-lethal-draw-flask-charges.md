---
id: T-0033
title: Does The Lethal Draw drain both life flasks, and does increased Charges gained scale per-second gain?
summary: Flask "Currently has N Charges" via Ctrl+C before/after bow attacks (A) and after 60 s of Alchemist's Boon (B).
game_version: 1.0.0c
status: done
known_by: A: unverified (seen by eye); B: in-game measurement [R-0335]
answers: Frenzy Spiral two-life-flask and flask-charge tree loadouts (R-0333, PV-0021)
best_answer: "A: inference yes (415/786 ladder SV Deadeyes run Waistgate, 6/6 sampled run two life flasks; PoB takes the highest-recovery life flask). B: unknown in 1.0 text; PoB does not apply it to per-second gain"
---

## Question and best answer now

A. The Lethal Draw: "Bow Attacks consume 12% of your maximum Life Flask
Charges if possible". With Waistgate and two life flasks, does it take
charges from one flask only, from whichever has charges, or from both?
Best answer (inference): from either. 415 of 786 ladder Spiral Volley
Deadeyes run Waistgate, and all 6 sampled run Opportunity plus a second
Ultimate Life Flask. PoB uses the highest-recovery life flask for the hit
(CalcSetup) [R-0331, R-0333].

B. Does "increased Charges gained" also scale per-second charge gain
(Alchemist's Boon, Overflowing Chalice, "Gains X Charges per Second")?
No 1.0 text settles it, and PoB does not apply it to per-second gain
[R-0333]. The Frenzy Spiral "+ flask charges" loadouts only beat the base
tree if it does.

## Hypotheses

- **A-H1** (either/both): after 16 Bow Shots, both flasks are below 75.
- **A-H0** (one flask): one flask stays at 75 and the other drains to 3
  (75 - 8x9); the 9th to 16th shots consume nothing.
- **A-H2** (both every shot): both flasks fall 9 per shot together, to 3
  after 8 shots.
- **B-H1** (scales): the "of the Eternal" flask (+X% Charges gained) holds
  about 40 x (1 + X/100) charges after 60 s (~67 at X = 66).
- **B-H0** (does not scale): both flasks hold about 40 after 60 s
  (0.67 charges/s from level-20 Alchemist's Boon).

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Charges in each flask ("Currently has N Charges") | Ctrl+C over the flask in the inventory (clipboard.jsonl, timestamped) | `testlab.py item` per capture |
| Time between slotting a flask and its Ctrl+C (B) | clipboard.jsonl timestamps (slotting Ctrl+C, then 60 s later) | `testlab.py session` |
| Gem levels and gear unchanged | Ctrl+C over Alchemist's Boon, the quiver and both flasks at the start of each run | `testlab.py item` |

Hard data only: nothing is judged by eye.

## Fixed conditions

- Hideout, no enemies (no kill charges). Do not enter a map, waypoint or
  well between captures: they refill flasks.
- A: Uhtred's Rite unlinked and Alchemist's Boon disabled, so nothing adds
  charges. Opportunity in the life slot. A white (no-mod) Ultimate Life
  Flask in the mana slot through Waistgate. Shots are the default Bow Shot,
  which has no Perfect Timing, so Opportunity never triggers.
- B: Alchemist's Boon on at the same gem level and quality for every run.
  Uhtred's Rite unlinked. No attacks. One mana flask slot is tested at a
  time.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| A control | `T0033-AC` | only Opportunity equipped | 3 |
| A variable | `T0033-AV` | Opportunity + white Ultimate Life Flask (Waistgate) | 3 |
| B control | `T0033-BC` | plain Ultimate Mana Flask freshly slotted | 3 |
| B variable | `T0033-BV` | "...of the Eternal" Ultimate Mana Flask freshly slotted | 3 |

## Steps (owner)

Start `capture.ps1 -Label <label>` before each run.

A (each run):
1. Walk through the hideout waypoint once to refill both flasks, then stand still.
2. Ctrl+C over Alchemist's Boon and over each flask.
3. Fire Bow Shot 8 times, then Ctrl+C over each flask.
4. Fire Bow Shot 8 more times, then Ctrl+C over each flask.

B (each run):
1. Put the test mana flask in the mana slot and Ctrl+C over it at once.
2. Wait at least 60 s without attacking (count from the clipboard timestamp).
3. Ctrl+C over the flask again. Unslot it (a flask loses its charges when unslotted).

## Analysis (Claude)

1. `python testlab.py item runs/<label>/clipboard.jsonl --grep "Currently has"`
   gives the charges per capture.
2. A: charges per flask after 8 and 16 shots, compared with 75 - 9k.
3. B: rate = (N2 - N1) / (t2 - t1) from the timestamps. The ratio BV/BC
   gives the multiplier.

## Pass/fail

- A-H1 if both flasks end below 75 in every AV run. A-H0 if one stays at
  75 and the other ends at 3 (±1). A-H2 if both reach 3 by shot 8.
  Inconclusive if AC does not end at 3 (±1): recheck that nothing added
  charges.
- B-H1 if BV/BC is within 10% of 1 + X/100 in every run. B-H0 if BV/BC is
  within 10% of 1.00. Inconclusive if the BC rate is not within 10% of
  0.67/s (Boon level or quality changed).

## Result

B (2026-12-21, R-0335, guided 61 s runs, Boon level 12 at 0.53/s): plain
0.665/s, Eternal (63%) 1.011/s, ratio 1.52, within 10% of 1.63: B-H1 passes.
Increased Charges gained scales per-second gain from Alchemist's Boon. The
first run (R-0334, short waits) was inconsistent and is superseded.
A: not captured; the owner saw both life flasks drain together (by eye), which
points to A-H2.
