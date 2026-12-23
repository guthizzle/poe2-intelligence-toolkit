---
id: mechanics/blink-speed
title: Blink as a movement engine (level, cooldown, cast speed, distance)
summary: Gemling Blink reaches 38 m/s in PoB numbers: level 40, 157% cooldown recovery, 252% cast speed, 44% quality.
domain: mechanics
game_version: 1.0.0c
confidence: unverified
status: current
sources: [S-0565]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

Seconds per jump = max(cooldown, cast time) + about 0.09 s; speed = distance
over that. With Temporalis (-2 s) all three of gem level, cooldown recovery and
cast speed must rise together, and only a Gemling doubles the distance. The
best build so far, 38 m/s, is calculated and not played [S-0565].

## Numbers

| Input | Effect |
|---|---|
| Blink level 20 / 30 / 40 | 3.5 / 3.0 / 2.5 s base cooldown; 4.9 / 5.3 / 5.5 m; level 40 is the last in the table |
| Temporalis | -2 s. PoB divides by cooldown recovery first and then never goes under 0.1 s; one player guide has the floor before recovery. It doesn't touch this build (0.198 s) |
| Quality 1% | 0.5% cooldown recovery; +0.125 m with Gemling's Advanced Thaumaturgy |
| Cast time | 0.7 s / (1 + cast speed) |

What the 38 m/s build has: 0.198 s cooldown, 0.199 s cast time, 11.0 m a jump,
28 m/s with one curse cast per two jumps, 10.4M Full DPS (8.1M without Shock),
27.4k effective life, 103% rarity [S-0565].

## What buys the speed

- **Mageblood, three Legacies of Silver:** 60% skill speed, and the fourth
  legacy is doubled. Jade keeps an evasion build alive, Gold gives 90% rarity.
- **Levels:** Prism of Belief +3 Blink, +2 all skills and +3 spells on the
  amulet, +1 on each ring, focus and wand rune, Uhtred's Augury with exactly
  Cooldown Recovery II and Dialla's Desire. That list alone stops short of 40:
  the build also needs a level 21 gem, Gemling's Neurological Implants (+2) and
  caster catalysts, which raise the levels on the amulet and rings.
- **Cooldown recovery:** boots 30% (Uhtred's Sidereus rune, 24-30%, level 78; not an ordinary roll), Owl Idol in a focus 12%, rings 12% each
  (desecrated), Heart of the Well 18%, helmet soul core 8%.
- **Cast speed:** focus 31% (only from a Transcendent Alloy; an ordinary focus stops at 27%), amulet 24%, rings 20% each (before catalysts),
  corrupted wand 15%, gloves 12%, and 1% per corrupted item from Atziri's Soul
  Core of Alacrity.
- **Distance:** anoint Paragon (+5% quality of all skills).

## Pitfalls

- "Spells have 21 to 25% increased Cooldown Recovery Rate" comes on belts, not
  rings, and only as one of the Breach caster modifiers, so an ordinary belt can't roll it.
- Blink is no dodge roll since 0.3.0, so Cast on Dodge doesn't fire from it. It
  is a Travel Skill, so Trail of Caltrops does.
- Cast speed from the tree cost a Gemling about a third of its damage for 40%.
- Liminal Coil holds one rune: a second socket on a wand isn't proven to exist.
- Blink costs no mana. The curse or spell between jumps does, and sets the pace
  of a full clear.

## Open questions

- Does Blink repeat every 0.29 s? Best answer: probably close, since R-0386
  measured only 0.06 to 0.13 s over a 1.41 s cooldown; how cast time limits it
  is PoB's model. Test: hideout, Temporalis and the same gear, dodge key held
  for 20 s, screen recorded at 60 pictures a second, once with a cast time
  above the cooldown and once with it below (swap one cast speed ring). A tool
  reads the time between new positions. The model holds if both medians are
  within 0.04 s of max(cooldown, cast time) + 0.09 s.
