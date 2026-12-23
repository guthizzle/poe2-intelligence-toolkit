# PoE2 Test Pool: the app the owner runs tests with

One small Windows window that lists the pending tests. The owner picks one, and a
box over the game (also spoken) gives each step. The app does all the timing
and capture; Claude reads the results folder. Nothing to install: the first
start compiles `TestPool.cs` with the C# compiler that is part of Windows.

It reads the clipboard only when the text starts with "Item Class:" (what the
game copies), the game's Client.txt, and the screen only while the game's
window is in front. It never sends a key and never opens the game process
(decision 0011). Between recordings it does almost nothing: no polling of the
game, one light timer.

| Key | Does |
|---|---|
| F9 | next step, start a recording, take the picture |
| F10 | redo the recording that is running, or go back one step |

## The artifact (2026-12-22)

The page can be published as a private Claude artifact (capabilities `desktop`
and `db`); keep its link outside the repository. On a phone it shows every test, its steps and what is done.
Installed from the Claude app on Windows, it also has Start buttons: it writes
the current `TestPool.cs` and `pool\` files into the folder below, builds the
recorder if needed, runs `TestPool.exe --run T-0038` and saves the outcome in
the `runs` collection (`runs/T-0038`: folder, complete, at).

After any change to `TestPool.cs` or `pool/`: `python app/page/build.py <out>`,
then publish `index.html` and `files.json` over the same artifact. That
updates their PC the next time the owner presses Start there. The page never deletes a
file: a test that left the list is moved to `pool\old\`.

## On the owner's PC

`%USERPROFILE%\PoE2 Test Pool\` when the page installs it, or `PoE2 tests\` in the clone: `PoE2 Test Pool.cmd`, `TestPool.cs`,
`pool\`, `results\`. That folder is a copy of this one and is not tracked by
git, so after a change here copy the changed files there (device_commit_files).
The launcher rebuilds the app when `TestPool.cs` is newer than the exe.

## Add or change a test (no code)

Add `pool/T0043.txt` for protocol T-0043 (name = id without the dash), run
`python tests/test_pool.py`, and copy it to the PC. The app lists it next time
its window is opened. What belongs in the pool: protocols/README.md. `pool/parked/` holds
tests for builds the owner has not picked; the app and the page do not list them. When a
test is answered or dropped, delete its file here and move it to `pool\old\` on the PC.

```
id: T-0043
order: 9                        (place in the list, most useful first)
title: The question, in plain words?
minutes: 3                      (a guess)
build: The build it decides
why: Why it matters, with the build's numbers.
need: One thing the owner must have ready: character, level, gear, gem, place. One line each.
do: What the owner does, in a sentence.
means: What one result would change.
means: What the other result would change.

copy gem /Rapid Shot/ | Hover Rapid Shot and press Control C.
do | Anything the owner does alone, then F9.
shot sheet | Open the character sheet.             F9 saves a full-size PNG
wait 60 | Don't attack.                            carries on by itself
rec 3 air mana@20 | After the beep, hold fire.     F9, 2 s baseline, beep, 3 s
rec+ 5 boss mana,boss@20 | Now hit the boss.       straight on from the rec before, same areas and rate
rec * drain mana@20 | Cast until empty, then F9.   open-ended, 5 minutes at most
repeat 3
...                                                {n} and {of} become 1..3 and 3
end
```

The text after `|` is read aloud, so write "Control C" and "Multishot 1", and
one action per step. The `/pattern/` is a regular expression that the copied
text must match. Screen areas (at 1080 high, they scale with the screen):

| Area | Box x,y,w,h | Saved as |
|---|---|---|
| `life` | 0,700,560,380 | full size: life and energy shield globe, flasks |
| `mana` | 1360,700,560,380 | full size: mana globe |
| `boss` | 480,0,960,170 | full size: boss life and stun bars |
| `buffs` | 0,0,1000,200 | full size: buff icons, top left (T-0001 showed the position is right) |
| `screen` | whole screen | half size |

The strips are wide on purpose: Claude finds the exact number box in the saved
pictures, so nothing has to be calibrated first.

## What a run leaves (`results\T0043_<time>\`)

| File | Content |
|---|---|
| `manifest.json` | `complete`, areas with boxes, and `records`: every copy, shot and take with its label and start/end tick; `void: true` means it was redone |
| `frames/<area>/<tick>.jpg` + `frames.csv` | pictures; the csv has frame, ms, phase, take, without the redone takes. Phase is the label, `<label>.pre` is the 2 s before the beep |
| `screenshots/` | the app's shots (`<label>_<tick>.png`) and any F8 shots (`f8_...`) |
| `clipboard.jsonl`, `timeline.jsonl`, `client.txt` | copies with labels, every step, the log lines of the run |

All ticks are the clock of Client.txt's second column. Read it with
`python testlab.py session <folder>`, then e.g. `testlab.py track
<folder>/frames/mana --box <x,y,w,h inside the strip> --out mana.csv`;
`blink_rate.py` and `sprint_speed.py` take `<folder>/frames/screen`.

## Checks

`TestPool.exe --run T-0038` starts one test and closes (exit code 0 finished,
2 already open, 3 stopped early, 4 could not start). `--check` reads every test file; `--selftest` also tries the
hotkeys, voice, clipboard and recorder and times them. Both write
`selftest.json`. `--any-window` records without the game in front.
