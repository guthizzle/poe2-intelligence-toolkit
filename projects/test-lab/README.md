# Test lab: in-game tests read from hard data

Id: `P-test-lab` · Status: active (tools tested on synthetic data, on the owner's
real Client.txt and screenshots; the app's capture on their PC passed T-0001,
R-0382)

## Goal

Answer the questions that only the game can settle, with a full scientific
method (governance/testing.md) and results that Claude reads from data, never
from the owner's eye. Built after the owner found burst-meter clunky (2026-12-21):
the owner now only picks a test in the test pool app and plays the steps it gives.

## How it gets data (all ToS-safe, decision 0011)

The same channels Exiled Exchange 2 and Exile UI use, and nothing that
touches the game process:

| Channel | What it gives | The owner's action |
|---|---|---|
| Client.txt | areas + area level, level ups, deaths, NPC dialogue, chat, passives, "Screenshot saved." markers, all on a ms clock | none |
| Clipboard | exact item/gem text (Ctrl+Alt+C adds tiers and ranges) | Ctrl+C over the thing |
| F8 screenshots | character sheet, tooltips, menus (OCR) | F8 |
| Screen pictures (the app) or Game Bar | globe numbers, boss life and stun bars, buff icons per frame | Win+Alt+R if asked |
| PoB / build export | the fixed setup | none |

## The owner: how to run a test

Double-click `PoE2 Test Pool.cmd` in `<repo>\PoE2 tests\`,
pick a test, press Start, go to the game. F9 is next, F10 is back.

## Claude: tools

- `app/`: **the test pool app** (2026-12-22), what the owner uses for every test:
  [app/README.md](app/README.md). Results land in `PoE2 tests\results\` in
  their harness folder.

- Older, for a run with no test file: `capture/capture.ps1` (+ `start-test.cmd`): writes a session folder to
  `%USERPROFILE%\Videos\poe2-tests\<label>_<time>\` with `client.txt` (log
  lines of the run), `clipboard.jsonl`, `screenshots/`, Game Bar clips,
  `frames/<region>/<tick>.png` and `manifest.json`. Claude has read access to
  `Videos` and the log folder on their PC.
- `capture/regions.json`: HUD boxes at 1920x1080, calibrated by Claude from
  one F8 screenshot (T-0001). The owner never drags boxes.
- `testlab.py`: `log`, `item`, `session`, `ocr`, `frames`, `track`, `steps`,
  `gain`, `compare`, `classify` (run `python testlab.py -h`). Needs numpy,
  opencv-python and the tesseract binary; the linked machine's shell has all
  three.
- `tests/test_testlab.py`: synthetic checks with known answers (log parsing,
  item text, OCR of a changing number, fill tracking, steps and gains net of
  regen, compare/classify).
- `projects/burst-meter` stays the tool for hit-vs-poison splits on a boss
  bar; Claude runs it the same way.

## What has been checked on real data (2026-12-21)

- `log` on the owner's LatestClient.txt (1 MB): 1,979 events; engine lines that
  look like dialogue are dropped by the log's source column; the tick column
  advanced 893.5 s across a 14 min 54 s AFK pair, so it is a ms clock.
- `ocr --numbers` on their F8 screenshot (game font, shop prices): 8 of 8
  numbers right with tight boxes; a loose box that included a coin icon read
  90 as "9%". Boxes must hug the number.
- Not yet checked: `capture.ps1` on Windows (it parses under PowerShell 7;
  the Windows calls run first in T-0001) and the HUD box positions.

## Layout

See [INDEX.md](INDEX.md). Library pages used: [refs.md](refs.md).

## Rules

- Every test is a protocol in `protocols/` (template:
  governance/templates/test-protocol.md).
- Results are knowledge: land them in `research/raw/` (`source_type:
  in-game`, protocol id, session folder names, the numbers), not here.
