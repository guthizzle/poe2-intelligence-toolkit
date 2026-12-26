---
id: R-0711
title: Dodge roll distance and time, and the shared cooldown of Travel Skills
summary: PoB 0.28.0 roll formula (4.6 m, 1 s, both scaling with movement speed), what adds distance, shared travel cooldowns.
source_type: pob-data
source_url: "pob:b949cfcb0de8:src/Modules/CalcTriggers.lua, src/Modules/CalcSetup.lua; https://poe2k.com/db/gems/skills/dodge-roll; https://github.com/kaporli/pob2-tools/pull/384; https://mobalytics.gg/poe-2/guides/dodge-roll-mechanic; https://poe2db.tw/us/Shadowstep"
retrieved: 2026-12-26
game_version: 1.0.1
captured_by: thread "Find movement as fast as Blink"
---

## Capture

- PoB, Cast on Dodge: base distance 4.6 m, base time 1 s. Distance x root(movement speed multiplier), cut to 0.1 m; time = 1 s / root(movement speed
  multiplier x roll speed) / action speed. PoB "assumes rolling continuously". Together: metres a second = distance x movement speed x root(roll speed).
- poe2k: the hidden Dodge Roll skill gives 4.6 m; patch 0.3 raised it from 3.7. Its speed is not changed by cast speed.
- pob2-tools (another calculator, pull request 384): roll time from the animation, 1.0 s, "replaceable from 0.8 s".
- Mobalytics' guide, written when a roll was 3.7 m: rolling over and over covers the same ground as running. That fits the formula: 3.7 m in 1 s is running speed.
- Distance in the 1.0.1 item tables: Surefooted Sigil +1 m; Rune of Liberation +0.3 m (boots, limit 1); boots modifiers +0.4 to 0.5 m (Chronomancy)
  and +0.1 to 0.2 m (desecrated); Lioneye's Glare -1 m when rolling repeatedly; Gemling's Cast on Dodge quality 0.025 m per 1%.
- Decree of Flight: 20 to 30% faster Dodge Roll, 30% increased Movement Speed.
- Queen of the Forest: 25% movement speed plus 1% per 600 Evasion Rating, up to 75%; other modifiers don't apply except for Sprinting.
- Game keyword Travel Skills: "If you have multiple Travel Skills with cooldowns, their cooldowns are shared."
- Shadowstep (Nightwalker boots, poe2db): teleport like Blink, 0 mana, no Spirit listed; cooldown 6 s at level 1, 4 s at 20, 3 s at 30, 2 s at 40;
  4.9 m at 20, 5.3 m at 30, up to +1 m from quality; 100% increased cooldown recovery if used in Stealth.

## Capture notes

The roll formula is PoB's. Nobody has published a timed run of chained rolls on 1.0.
