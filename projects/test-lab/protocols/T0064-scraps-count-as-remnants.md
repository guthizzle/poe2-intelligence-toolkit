---
id: T-0064
title: Does picking up a scrap from Scrap Collector count as collecting a Remnant?
summary: Mana regained a second after walking over scraps, with and without Arcane Remnants on the same amulet, in a hideout.
game_version: 1.0.1
status: ready
known_by: theoretical
answers: gem/scrap-collector with rune/rune-of-reach and passive/arcane-remnants, whether scraps set off what works on collecting a Remnant
best_answer: Yes, from game text and client data, about 90% sure. No player report was found either way.
---

## Question and best answer now

Rune of Reach's bonded line gives 3% of maximum Mana "when you collect a Remnant" [rune/rune-of-reach], for a Shaman only [keyword/bonded-modifiers].
Do scraps count? The gem calls them "Scrap Remnants" and "Scrap Part Remnant", has the Remnant tag, and the client marks the skill as one that generates
Remnants, so the Remnant supports fit it [gem/scrap-collector]. The rune and Arcane Remnants name no kind of Remnant. Best answer: yes, about 90% sure.

Arcane Remnants asks the same thing, "if you have collected a Remnant Recently" [passive/arcane-remnants], and any class can have it on an amulet.
So part A needs no Shaman. A yes there leaves only the rune itself unseen; part B sees that.

## Hypotheses

- **H1** Scraps count. Part A: for 4 seconds after the last scrap [keyword/recently] mana comes back about 1.5 times as fast, as 2% of maximum joins the
  4% everybody has. Part B: mana jumps by 3% of maximum for each scrap.
- **H0** They don't. Part A: the ratio is 1.0. Part B: no jumps.

## Measured quantity and data

| What | Captured by | Read by |
|---|---|---|
| Mana number, from the last scrap to 8 s after it | screen recording at 20 fps or more, mana number always shown | `testlab.py track --region mana_text`, then the slope of 0 to 4 s and of 5 to 8 s |
| When a scrap is picked up | the same recording, whole screen | the frames in which a scrap vanishes under the character, saved |
| Jumps (part B) | the same recording | `testlab.py gain`, net of regeneration |
| Amulet, helmet and gems | Ctrl+C | `testlab.py item` |

## Fixed conditions

- Same character, passives, gear and gems in every take. Only the amulet's anoint (A) or the helmet's rune (B) changes.
- No enemy near: no kill, leech or other Remnant. A hideout, or a cleared area without monsters.
- No flask, no Mana Remnants, Life Remnants or other skill that makes Remnants. No Harmonic or Magnetic Remnants, so that scraps aren't picked up from afar.
- Mana under half when the last scrap is picked up, so it can't fill within 8 seconds.

## Runs

| Run | Label | Change from control | Repeats |
|---|---|---|---|
| A control | `T0064-C` | spare amulet without an anoint | 3 |
| A variable | `T0064-V` | the same amulet, anointed with Arcane Remnants | 3 |
| B control | `T0064-BC` | Shaman, helmet without the rune | 3 |
| B variable | `T0064-BV` | Shaman with Wisdom of the Maji, the same helmet with Rune of Reach | 3 |

Part B only after a yes in part A, and only on a Shaman. A helmet with an empty socket, any crossbow, a grenade and Scrap Collector are enough.

## Steps (owner)

1. Put on the spare amulet. Copy it and Scrap Collector with Ctrl+C. Go to the hideout.
2. Start the recording. Throw grenades a few steps ahead of you until mana is under half. Stand still until they have exploded.
3. Walk through the scraps once, step clear of them, then stand still for 8 seconds. Stop the recording. Do 3 takes.
4. Anoint the same amulet with Despair, Guilt and Envy (the Ancient ones do the same). Copy it with Ctrl+C. Do 3 more takes.

## Analysis (Claude)

1. Track the mana number of each take. Mark the last scrap from the frames.
2. Early slope: 0 to 4 s after the last scrap. Late slope: 5 to 8 s after it. Ratio = early / late.
3. A take is void when no scrap was picked up, another scrap was touched later, or mana filled up.
4. Also note whether scraps vanish under the character when Ordnance is full. This is extra: it doesn't change the verdict.

## Pass/fail

- Valid only if every control ratio is between 0.9 and 1.1.
- H1 if every variable ratio is 1.25 or more.
- H0 if every variable ratio is under 1.1.
- Anything between: inconclusive. Do 3 more takes of each with 12 seconds of standing still.
- Part B: H1 if every take shows jumps of 3% of maximum mana (within half a percent) at the frames in which scraps vanish, and no control take does. H0 if no take does.

## Result

Not run.
