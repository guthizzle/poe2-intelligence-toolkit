# Index: test-lab

| File | Summary |
|---|---|
| [README.md](README.md) | Goal, data channels, the owner's one-time setup, tools, what was checked on real data |
| [refs.md](refs.md) | Library pages relied on |
| [app/README.md](app/README.md) | The test pool app the owner runs: keys, test file format, result folder, how to update their PC |
| `app/page/recorder.js`, `recorder.css` | The item recorder as a part of the companion app: Run, Ctrl+C, Save |
| `app/TestPool.cs`, `app/PoE2 Test Pool.cmd` | The app (one C# file) and its double-click launcher, which builds it |
| `app/page/index.html`, `app/page/build.py` | The artifact version of the app (phone list, Start on the PC) and the script that packs it for publishing |
| `app/pool/T*.txt` | One file per pending test: the steps the app gives |
| `testlab.py` | Analysis CLI: log, item, session, ocr, frames, track, steps, gain, compare, classify |
| `requirements.txt` | numpy, opencv-python (plus the tesseract binary for OCR) |
| `capture/capture.ps1` | Older plain capture without steps: log lines, clipboard, F8 shots, Game Bar clips, region frames |
| `sprint_speed.py` | T-0035 analysis: ground speed from a guided capture, sprint vs run vs cry |
| `blink_rate.py` | T-0036 analysis: seconds between Blinks from camera jumps |
| `capture/start-test.cmd` | Double-click launcher for capture.ps1 |
| `capture/regions.json` | HUD boxes at 1920x1080 (calibrated by T-0001) |
| `tests/test_pool.py` | Checks every test file of the app |
| `tests/test_testlab.py`, `tests/test_sprint_speed.py`, `tests/test_blink_rate.py` | Synthetic self-tests with known answers |
| [protocols/INDEX.md](protocols/INDEX.md) | Every in-game test protocol (T-ids) |
