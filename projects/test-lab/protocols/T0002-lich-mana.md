---
id: T-0002..T-0008
title: Lich mana stacker mechanics (MoM on instant mana, remnant timer, Verisium, Atmospheric Mana, CoC Infusions)
summary: Seven Lich mana tests from S-0092 rewritten with controls, numbered steps and tool-read data.
game_version: 1.0.0c
status: answered
known_by: theoretical; T-0004: unverified (player reports)
answers: status.md "Lich mana tests" and "Meta gems (S-0025, S-0092)"; workspace file workspace/builds/Witch/Mana Stacking Lich/lich-mana-open-questions.md
best_answer: per test below, updated with R-0103 (S-0092, mechanics/recovery, mechanics/charges-remnants, mechanics/skill-costs, mechanics/flasks-charms)
---

Shared fixed conditions (all seven): character and file `Lich mana stacker - 1.0 - upgrades.xml`
gear; same map tier and area level (checked from Client.txt `Generating level N area`); no flask
or charm used unless the test says so; standing still between steps; Arcane Surge not active (no
"more" regen). At the start of each run **Ctrl+C** over Spark, Comet, and the gem the test is
about, so Claude can check the levels and supports didn't change between runs. Needs T-0001 first
(regions calibrated). Numeric tests use `start-test.cmd -Fps 20` (capture regions).

## T-0002 Does Mind Over Matter halve a Mana Remnant pickup?

> Pool check 2026-12-22: Answered: not halved. Mind Over Matter is 50% less Mana Recovery **Rate**, and an instant gain has no rate [R-0055, R-0103, S-0092].

**Best answer now.** **Not halved** (best evidence, curated mechanics/recovery and
flasks-charms): MoM says "50% less Mana Recovery Rate" (R-0055); recovery rate scales recovery
over time, and an instant gain "does not have any rate" (PoE1 rule, R-0103); PoB applies the rate
to no instant gain (S-0092). Budget numbers: one remnant = 348 × 1.40 (Remnant Potency III) = 487.

- **H1** not halved: net gain per remnant ≈ 487.
- **H0** halved: ≈ 244.

| What | Captured by | Read by |
|---|---|---|
| Mana gained per pickup, net of regen | region `mana_text` at 20 fps, F8 right before each pickup | `track` → `gain --at <F8 times> --window 4` |
| Remnant base value | Ctrl+C on the Mana Remnants gem | `item` |

Runs: one session, label `T0002-V1`, 5 pickups (the variable is the pickup; regen before it is
the control, measured in the same run). Repeat in a second session `T0002-V2` if any pickup is
inconclusive.

Steps (owner):
1. In a map, spend mana to about half (cast at nothing), then stop casting.
2. Start capture with `-Fps 20`, label `T0002-V1`. **Ctrl+C** on Mana Remnants, Spark, Comet.
3. Crit an ailing enemy until a Mana Remnant drops, then stop casting. Wait 3 s standing still.
4. **F8**, then walk straight onto the remnant. Stand still 5 s. Don't cast, don't use flasks.
5. Repeat steps 3-4 until you have picked up 5 remnants (spend mana again if it gets near full).
6. Stop capture.

Analysis (Claude): `track <run>/frames/mana_text --region mana_text --out m.csv`; F8 ticks from
`log`; `gain m.csv --align-ms <first frame tick> --at <each F8 s> --window 4 --pre 2`;
`classify <gains> --hypotheses full=487 halved=244 --tolerance 0.12`. Void a pickup if mana hit
max inside the window.

Pass/fail: H1 if ≥ 4 of 5 gains classify "full"; H0 if ≥ 4 classify "halved"; anything else is
inconclusive (run V2 and check the Potency value from the gem copy).

## T-0003 Does MoM halve power-charge mana (Well of Power + three 1% nodes)?

> Pool check 2026-12-22: Answered: not halved, same reason as T-0002 [R-0103, S-0092].

**Best answer now.** **Not halved**, same evidence as T-0002 (an instant gain has no rate;
R-0103, mechanics/recovery). Gain per consumed charge = 6% of max mana = 232 at 3870 max
(R-0095, S-0092).

- **H1** not halved: cast with a charge costs 232 less than a cast without.
- **H0** halved: 116 less.

| What | Captured by | Read by |
|---|---|---|
| Mana change at one Spark cast | region `mana_text` 20 fps; F8 before each cast | `track` → `steps --min-change 60` near each F8 |
| Power charge count before the cast | region `buffs` frames | Claude reads the charge counter in the saved frame |

Runs: control `T0003-C` = 5 single Spark casts with 0 Power Charges; variable `T0003-V` = 5
single casts with exactly 1 Power Charge. Same session is fine.

Steps (owner):
1. Start capture `-Fps 20`, label `T0003`. **Ctrl+C** on Spark.
2. Control: with 0 Power Charges, stand still 2 s, **F8**, cast Spark once at nothing. Wait 2 s.
   Do this 5 times.
3. Variable: get 1 Power Charge (kill something until 1 shows), move away, stand still 2 s,
   **F8**, cast Spark once at nothing. Wait 2 s. Do this 5 times.
4. Stop capture.

Analysis (Claude): series as T-0002; `steps` gives the net cast step after each F8 (net of
regen); variable gain = mean(variable steps) − mean(control steps);
`compare --control <C steps> --variable <V steps>`; `classify <diff> --hypotheses full=232
halved=116 --tolerance 0.15`.

Pass/fail: H1 if the difference classifies "full" and beats control noise; H0 if "halved";
inconclusive if control steps spread more than ±10%.

## T-0004 Does the character sheet count Lavianga's flask mana in total recovery?

> Pool check 2026-12-22: Answered, likely: the sheet leaves it out of the total and the mana still arrives (player reports, no fix in any 1.0 note) [R-0096, S-0092]. Only the sheet would change, no build does.

**Best answer now.** **Still left out of the total** (best evidence, mechanics/flasks-charms):
players reported from 0.5.2 that "Mana recovery per second from Flasks" is listed but missing
from the total, still open in September 2026, and no 1.0 note mentions a fix (R-0096, S-0092).
The mana still arrives; only the sheet is wrong. With MoM the line shows half (14.5 of 29/s).

- **H1** (bug fixed) total(flask on) − total(flask off) ≈ the flask line.
- **H0** (bug still there) the total doesn't move while the line shows.

| What | Captured by | Read by |
|---|---|---|
| "Mana recovery per second from Flasks" and total mana recovery | F8 of the character sheet, flask off vs on | `ocr --stats A.png B.png` (diff table) |

Runs: control = sheet with the flask inactive, variable = sheet with it active; 3 pairs.

Steps (owner):
1. Start capture, label `T0004`. In your hideout, open the character sheet at the mana recovery
   lines. **F8**.
2. Use Lavianga's Spirits, keep the sheet open at the same lines, **F8** within 2 s.
3. Wait for the flask to end. Repeat steps 1-2 twice more.
4. Stop capture.

Analysis (Claude): `ocr <off> <on> --stats` per pair, using the sheet labels learned in T-0001.

Pass/fail: H1 if in all 3 pairs the total rises by the flask line ±2%; H0 if the total moves
by under 2% of the flask line while the line is present.

## T-0005 Is the Mana Remnants 2 s limit global or per enemy?

> Pool check 2026-12-22: Answered, likely: one shared limit (the skill has a single timer and no "each enemy" wording) [S-0092]. Bosses are one enemy, so no build number depends on it.

**Best answer now.** Global (inference from wording: one skill stat with no "each enemy",
which the game writes when a limit is per enemy; S-0092).

- **H1** global: at most 1 remnant per 2 s → 5 in 10 s.
- **H0** per enemy: about 10 in 10 s with two enemies.

| What | Captured by | Read by |
|---|---|---|
| Remnant pickups in 10 s: positive mana steps of at least 60% of the T-0002 per-remnant gain (casts are negative steps) | region `mana_text`; F8 at start and end | `track` → `steps --min-change 100`, count positive steps between the F8s |
| Remnant spawns (cross-check) | Game Bar recording | Claude counts spawn frames and saves them |

Runs: control `T0005-C` = one ailing enemy for 10 s; variable `T0005-V` = two ailing enemies
alternated for 10 s; 2 each.

Steps (owner):
1. Find two monsters that stay alive (a rare with a minion, or two tanky ones). Spend mana to
   about a third.
2. Start capture `-Fps 20`, label `T0005-C1`. **Win+Alt+R**.
3. Stand where remnants drop at your feet range (next to the enemy). **F8**, then crit only
   one enemy for 10 s, picking up every remnant as it drops. **F8** at 10 s.
4. **Win+Alt+R**, stop capture. Repeat as `T0005-V1` alternating the two enemies.
5. One more of each (`-C2`, `-V2`).

Analysis (Claude): count the positive steps between the two F8 marks (each one a pickup, sized
like T-0002's); cross-check with spawns counted in the recording. `compare --control <C counts> --variable <V counts>`.

Pass/fail: H1 if variable ≤ control + 1 and both ≈ 5; H0 if variable ≥ 1.6 × control.

## T-0006 Does Powered by Verisium count for Infusion of Power?

> Pool check 2026-12-22: Answered: Verisium gives no Power Charge (separate buff in the client, and a 0.5 player test) [R-0103, S-0092].

**Best answer now.** **No** (best evidence, S-0092 / R-0103): a Verisium Infusion "can be used
instead of any of the Elemental Infusions" but the client keeps it a separate buff, and the one
player test (0.5, July 2026) of Powered by Verisium with an Infusion of Power anoint got no Power
Charges. So the boss line of the budget is about 3 mana/s, not 100. The test confirms it in 1.0.

- **H1** consuming Verisium gives a Power Charge.
- **H0** it doesn't.

| What | Captured by | Read by |
|---|---|---|
| Power charge count before and after each Spark cast | region `buffs` at 20 fps | Claude reads the counter in saved frames; `ocr --numbers` on the charge count |

Runs: control `T0006-C` = 5 Spark casts with no Infusion (enemy already shocked, Verisium on
cooldown), variable `T0006-V` = 5 casts consuming only Verisium.

Steps (owner):
1. Start capture `-Fps 20`, label `T0006`. **Ctrl+C** on Powered by Verisium and Spark.
2. Shock a tanky enemy so it's already shocked. Control: with 0 charges and no Infusion icon,
   **F8**, cast Spark once. Wait 2 s. 5 times.
3. Variable: when Verisium's Infusion is up and no other Infusion is, **F8**, cast Spark once.
   Wait 2 s. 5 times.
4. Stop capture.

Analysis (Claude): charge count in the frame before each F8 and 1 s after the cast.

Pass/fail: H1 if ≥ 4 of 5 variable casts add a charge and no control cast does; H0 if no
variable cast does.

## T-0007 Atmospheric Mana: event on reaching low mana, or a state?

> Pool check 2026-12-22: Answered, likely: 4 free seconds each time you drop to low mana, not while you stay there (client stat text) [S-0092]. No current build runs Atmospheric Mana.

**Best answer now.** An event: "usable without mana cost for 4000 ms on reaching low mana";
sitting under 35% doesn't restart it, rising above 35% and dropping again does (inference from
wording, S-0092).

- **H1** mana stays flat (casts free) for 4.0 ± 0.3 s after first dropping below 35%, then
  spends again; it repeats after going above 35% and back.
- **H0** free for as long as you stay under 35%, or it never repeats.

| What | Captured by | Read by |
|---|---|---|
| Mana series while holding the cast key | region `mana_text` 20 fps | `track`; free window = time the series is flat (no cast steps) while casting |
| Casting is happening | Game Bar recording | Claude checks cast animations in saved frames |

Runs: control = same drain without Atmospheric Mana socketed (mana keeps falling below 35%);
variable = with it. 2 each.

Steps (owner):
1. Socket Atmospheric Mana where you'd use it. Start capture `-Fps 20`, label `T0007-V1`.
   **Win+Alt+R**. **Ctrl+C** on the gem.
2. **F8** and hold the Spark key at nothing until mana is empty or casts stop for 3 s.
3. Pick up one remnant or wait until mana is above 40%, then **F8** and hold Spark again until
   casts stop.
4. **Win+Alt+R**, stop capture. Remove the gem and repeat as `T0007-C1`. Then V2 and C2.

Analysis (Claude): find the 35% crossing (max from OCR), the flat stretch after it, its length;
second crossing likewise.

Pass/fail: H1 if both crossings in V give flat stretches of 3.7-4.3 s and C gives none; H0 if
the stretch lasts until mana rises or the second crossing gives none.

## T-0008 Do Cast on Critical and Spellslinger spells consume Infusions and Power Charges?

> Pool check 2026-12-22: Answered: triggered spells do use up Infusions and Power Charges (game text of Infusion Inhibitor) [R-0103].

**Best answer now.** **Yes** (game text, R-0103): Infusion Inhibitor "Supports Infusible Spells
you use or Trigger yourself ... prevents them from consuming Infusions", so triggered spells
consume Infusions by default; "Cannot consume Charges" is written onto specific triggered skills,
so the rest consume charges. Triggered spells also pay costs (S-0025).

- **H1** a CoC-triggered Comet removes a held Fire Infusion (and a Power Charge via Price of
  Power).
- **H0** it doesn't; only self-cast spells consume.

| What | Captured by | Read by |
|---|---|---|
| Infusion and charge icons before and after each trigger | region `buffs` 20 fps | Claude reads saved frames |

Runs: positive control `T0008-C` = hand-cast Comet holding one Fire Infusion (must consume);
variable `T0008-V` = CoC triggers Comet while holding one; 5 each. Spellslinger likewise if you
run it (`T0008-S`).

Steps (owner):
1. Start capture `-Fps 20`, label `T0008`. **Ctrl+C** on Cast on Critical and Comet.
2. Control: with exactly one Fire Infusion showing, **F8**, cast Comet by hand once. 5 times.
3. Variable: with exactly one Fire Infusion showing, **F8**, cast Spark until CoC triggers one
   Comet, then stop. 5 times.
4. Stop capture.

Analysis (Claude): icon state in the frame before F8 and after the Comet impact.

Pass/fail: H1 if ≥ 4 of 5 variable triggers remove the Infusion (control 5 of 5); H0 if none do.

## Result

Not run yet.
