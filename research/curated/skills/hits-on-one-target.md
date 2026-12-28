---
id: skills/hits-on-one-target
title: How often one use hits one target, limits, and who pays for totems
summary: Hits per target, limits the gem data omits: Whirling Blades, Glacial Bolt, Molten Shower, Pestilent Volley gas clouds.
domain: skills
game_version: 1.0.0
confidence: likely
status: current
sources: [S-0554]
updated: 2026-12-28
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

A skill's text says whether several of its projectiles can hit one target; if it says nothing, count one hit
(keyword/projectile: one
projectile of a group can hit each target). That rule doesn't cover projectiles that explode where they land: several of
those explosions can hit one target, seen in game for Molten Shower in 1.0.1 (C-179847487681236114). PoB often counts one
hit where the game gives more, or the reverse. This page collects the skills somebody had to look up.

## How it works

| Skill | On one target | Limit or cost |
|---|---|---|
| Whirling Blades | "Multiple knives can hit the same target": 20 knives, 35% more with two weapons (D-skill-gems-1_0) | More when Ambushing, per Darkness spent |
| Escape Shot | One arrow, which always sets off Ice Fragments on impact; "Number of Projectiles cannot be modified" (D-skill-gems-1_0) | Whether several fragments hit one target isn't stated |
| Oil Barrage | Each projectile, fired in sequence; PoB's rate already counts them [S-0554] | Empowered: one Power Charge every 1.5 s, none gained meanwhile |
| Storm Lance | A lodged spear zaps every 0.8 s for 6 s; with a Frenzy Charge every 0.2 s for 1.5 s, then a detonation [S-0554] | 3 lodged spears |
| Glacial Bolt | Two walls per bolt, 8 s; each crystal explodes with a radius of 1.8 m [S-0554] | No limit per target is stated |
| Flame Pillar (support) | One pillar per hit that consumes an Ignite: 25% of what the Ignite had left, unscalable, after 1.5 s [S-0554] | 10 pillars; the skill can't Ignite, so it costs more than it gives |
| Molten Shower | Several balls of one shower hit the same boss, each as its own hit: a level 60 recording showed 9 hits from at most 5 triggers; count about 3 of 6 on a moving boss (C-179847487681236114) | Trigger chance and cooldown; all 6 at most |
| Pestilent Volley | One gas cloud per knife lodged in a poisoned target, but clouds exploding together hit once [S-0554] | No cloud limit is stated |

**Totems.** Since 1.0 you pay a skill's cost every time a totem uses it. Totems share your skill's cooldown and can
use up your charges and infusions [S-0554].

**Several curses.** Effects "per curse" count each one: [dark-consequences](dark-consequences.md).

## Pitfalls

- Combining Pestilent Volley with a Detonator pays one explosion a moment, not one per cloud. C-0037 assumed all of
  them, before the 1.0.0 notes were checked.
- Glacial Bolt crystals broken in their first 0.5 s by something other than you deal 80% less [S-0554].

## Open questions

- Glacial Bolt: how many crystals reach one boss. Best answer: count the explosions that overlap it at 1.8 m radius,
  so most of both walls on a large boss (likely, not measured). Test: count life lost per shattered wall in a recording.
