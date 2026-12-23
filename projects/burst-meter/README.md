# Burst meter: measure a hit and its poison from a recording

Id: `P-burst-meter` · Status: active (tested on synthetic video only; first
real PoE2 footage still to check)

## Who runs it

Since 2026-12-21 Claude runs this tool, not the owner (governance/testing.md,
decision 0011): the owner records with Game Bar inside a
[test-lab](../test-lab/README.md) capture, and Claude picks the box, measures
and compares. The Windows setup below is only for running it by hand.

## Goal

PoE2 has no DPS meter, no damage log and (unlike PoE1) no hideout target
dummy: poe2db lists Target Dummy as PoE1-only. This tool turns a screen
recording of an enemy's life bar into numbers: how much of the bar the hit
took, how much the poison (or any damage over time) took afterwards, how long
it ran, and the ratio between runs. It was built to settle whether supports
(Deadly Poison, Swift Affliction, ...) scale Plague Bearer's nova poison
(`skills/plague-bearer`, open question 1), but works for any "hit, then
ailment" test.

It only reads pixels from a video file. It never touches the game, its
memory or its files, so it is as safe as watching a recording.

## The trick: poison/hit

You can't read enemy life numerically, only as a % of the bar. Plague
Bearer's release hit is the stored amount and is unscalable, so it is a fixed
yardstick inside every recording. The tool reports **poison/hit**: the
poison's total damage divided by the hit's. Add a support:

- poison/hit goes up by about the support's multiplier: it scales the poison.
- poison/hit stays within ~10%: it doesn't.

The ratio doesn't depend on the enemy's max life, so runs on different
bosses compare. Same boss type is still better, because armour hits the
Physical nova and chaos resistance hits the poison differently.

## Setup on Windows (once)

1. Install Python 3.11 or newer from python.org (tick "Add python.exe to
   PATH").
2. In a terminal:

   ```
   cd <repo>\projects\burst-meter
   py -m pip install -r requirements.txt
   py tests\test_synthetic.py
   ```

   The last line should print three PASS lines.

## Recording a run

Use the Xbox Game Bar (Win+Alt+R starts and stops; files land in
`Videos\Captures`) or OBS/ShadowPlay. Keep the same resolution for every run.

1. Fill Plague Bearer on trash, then walk to a boss **without hitting it**.
   Pick a boss whose life bar the release will move by roughly 5-30%; the tool
   warns below 0.5%. Avoid bosses with energy shield, and maps with monster
   life regeneration or ailment-avoidance mods.
2. Start recording with the boss's life bar on screen. Wait 2 seconds.
3. Release Plague Bearer as the first damage on the boss. Then do nothing
   (dodge only) until the bar has stopped falling, plus 2 seconds.
4. Stop recording. Note the stored amount the buff showed before release.
5. Change one thing (add Deadly Poison, or swap to Swift Affliction), and
   repeat on the same boss type. Two runs per setup if you can.

## Measuring

```
py burst_meter.py roi "%USERPROFILE%\Videos\Captures\run1.mp4"
```

Drag a box **inside** the boss life bar (not the frame, name or the armour
bar under it) and press Enter. This saves `roi.json`; reuse it for every
recording at the same resolution.

```
py burst_meter.py measure "...\run1.mp4" --roi roi.json --label base
py burst_meter.py measure "...\run2.mp4" --roi roi.json --label deadly
py burst_meter.py compare "...\base.json" "...\deadly.json"
```

Each `measure` writes next to the video: `LABEL.png` (life curve with the hit
and poison marked), `LABEL_strip.png` (bar crops every 0.25 s with the
detected edge as a cyan line: check it sits on the bar's end), `LABEL.csv`
and `LABEL.json`. Useful options: `--release 12.4` if it picks the wrong
drop, `--start/--end` to cut the video, `--max-life N` to turn % into damage,
`--window 6` to fix how long the poison is counted.

## How it reads the bar

- Colours in the box are clustered; whatever colours sit at the bar's left
  end count as "filled". So a red bar that tints while poisoned still reads
  as filled, and a "recent damage" trail or the dark background doesn't.
- Hit: the steep drop at release, dated at its midpoint, with the poison
  that ticks during the bar's animation projected back out of it.
- Poison: everything lost after that until the drain stops (where its rate
  falls to half its plateau), minus whatever the bar was doing in the 1.5 s
  before release (other poisons, regeneration).
- Precision: one pixel of a 400-pixel bar is 0.25%. On synthetic video it
  recovers hit and poison within ~3%.

## Limits

- Not yet run on real PoE2 footage; bar colours, animation and overlays are
  assumed, not checked. Look at `LABEL_strip.png` on the first real run.
- If the enemy dies, the poison is cut short (it warns).
- A boss phase change, shield or immunity during the drain spoils the run.

## Layout

See [INDEX.md](INDEX.md). Library pages used: [refs.md](refs.md).

## Rules

- Results are knowledge: land them in `research/raw/` (`source_type:
  in-game`, with game_version), not here.
