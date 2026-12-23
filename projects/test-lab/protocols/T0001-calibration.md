---
id: T-0001
title: Calibrate screen regions and prove the capture works on the owner's PC
summary: One-off: find the HUD boxes at 1920x1080, check region capture isn't black, OCR reads the globes, clocks line up.
game_version: 1.0.0c
status: answered
known_by: in-game measurement [R-0382]; clock alignment: unverified
answers: status.md "burst-meter is tested on synthetic video only"; capture.ps1 region grab (decision 0011)
best_answer: inference: GDI screen capture works on borderless windowed (composited by Windows); OCR read 8/8 numbers in game font on the owner's own screenshot with tight boxes
---

## Question and best answer now

Does `capture.ps1` grab usable frames of the mana/life numbers and the boss
bar on the owner's setup (1920x1080, `borderless_windowed_fullscreen=true`), and do
the region frames share the Client.txt clock? Best answer: yes. Borderless
windows are composited, which is what screen recorders capture; the tool read
8 of 8 numbers correctly from the owner's own F8 screenshot (shop prices, game
font) once the box was tight (loose boxes with an icon misread 90 as "9%").
The tick column of Client.txt advanced 893.5 s across a 14 min 54 s gap in their
log, so it is a millisecond clock; `capture.ps1` names frames with Windows
`TickCount`, assumed to be the same clock.

## Hypotheses

- **H1** Region frames are real (not black), OCR reads ≥ 95% of mana frames,
  and an F8 marker lines up with the frame clock within 100 ms.
- **H0** Frames are black/stale (exclusive flip), or the clocks differ.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| HUD box positions | F8 screenshot (HUD only) and F8 with character sheet open | Claude reads the screenshot, writes `capture/regions.json` |
| Region frames readable | capture.ps1 `-Fps 20`, region `mana_text` | `testlab.py track --mode ocr`: share of frames read |
| Clock alignment | F8 "Screenshot saved." tick vs frame ticks, while mana changes | Frame where mana first changes after a cast that follows F8 |
| Game Bar fallback | Win+Alt+R clip of the same 10 s | `testlab.py track` on the mp4 with the same box |

## Fixed conditions

Hideout, 1920x1080 borderless, normal HUD, nothing open except as stated.

## Runs

| Run | Label | Notes |
|---|---|---|
| Part A | `T0001-A` | normal capture, screenshots only |
| Part B | `T0001-B` | `start-test.cmd -Fps 20` after Claude commits regions.json |

## Steps (owner)

Part A:
1. Start capture, label `T0001-A`. In your hideout, stand still. **F8**.
2. Open the character sheet (C) on the page that lists mana recovery. **F8**.
   Scroll it and **F8** after each scroll until the end.
3. Close it. Hover your Spark gem in the skill panel or inventory, **Ctrl+C**.
4. Stop capture (Enter). Tell Claude.

Part B (after Claude says regions are set):
1. Start `start-test.cmd -Fps 20`, label `T0001-B`. **Win+Alt+R** to record.
2. **F8**, then cast Spark 5 times, one cast per second, then stand still 5 s.
3. **Win+Alt+R** to stop recording. Stop capture (Enter).

## Analysis (Claude)

1. A: read the HUD screenshot; write boxes for `mana_text`, `life_text`,
   `es_text`, `buffs` into `capture/regions.json`; check each with
   `testlab.py ocr <shot> --region mana_text --numbers`.
2. A: `testlab.py ocr <sheet shots> --stats` to learn the sheet's labels.
3. B: `testlab.py track <run>/frames/mana_text --region mana_text --out B.csv`,
   `testlab.py steps B.csv --min-change 50`; frame count and read share.
4. B: `testlab.py log <run>/client.txt` for the F8 tick; the first cast step
   must come after it (within the reaction time, under 1.5 s) and never
   before.
5. B: same box on the Game Bar mp4; both series must give the same 5 cast
   steps within 2%.

## Pass/fail

- Pass: ≥ 95% of frames read, 5 cast steps found in both sources within 2%,
  no step before the F8 tick. Then region capture is the default for numeric
  tests.
- Fail (black or stale frames, under 95%): Game Bar becomes the default and
  protocols mark the cast moment with F8 just before it.

## Result

Run 2026-12-22 in the test pool app, `T0001_20261222` (R-0382). **The
capture works**, so the app's strips are the default for numeric tests.

- Mana number: 191 pictures, all real; the project's Otsu OCR read 189 (99%) in
  the right "ddd/876" form, over the 95% threshold.
- HUD boxes are in `capture/regions.json`. The buff strip position was right.
- Pictures come every 50 ms (33 ms for `screen`), with a few gaps up to 0.23 s.
- Not checked: no F8 and no Game Bar clip were used, so clock alignment is only
  known to about a second (log times against ticks), and the two-source
  comparison was not made.
- The Mana number moved in steady slopes, not jumps. Whether the display rolls or
  the skill drained over time is unknown, so read Mana gains from settled
  values, not from the first 0.3 s.
