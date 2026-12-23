---
id: A-curse-toads
title: "Archetype template: Curse toads (Dark Consequences)"
summary: A curse with Doedre's Undoing makes Witchtoads that do the damage; stack area limits, curse levels and curses.
game_version: 1.0.0c
updated: 2026-12-23
status: current
confidence: likely
---

## When to use it

Casters who want one mapping button and boss damage without weapon cost. Not
for levels under 65: Doedre's Undoing and Liminal Coil both need 65.

## Job map (starting shell)

| Job | Slot | What fills it | Library |
|---|---|---|---|
| Damage | curse + 5 supports | Elemental Weakness, Doedre's Undoing, Overabundance II | skills/dark-consequences |
| Per-curse damage | wand | Liminal Coil and four more curses on bosses | skills/dark-consequences |
| Mobility | Blink | Cooldown Recovery II; Temporalis when rich | mechanics/map-speed |
| Until 65 (first choice) | Volcano to 40, Firestorm from 41; bosses: that plus Living Bomb | Blackflame Covenant by about level 12 on the toad tree, six points refunded at 65; no Blink before 65 | ledgers/combos.jsonl |
| Until 65 (older) | Essence Drain, Contagion | five supports each from the first gem (twink), Lifesprig, Prism of Belief +3 Essence Drain | A-dot, build-craft/judging-supports |
| Bosses until 65 | Decay spender | Dark Effigy (31), Soul Extraction (41) on a +spell levels wand (the owner's pick), or Soulrend from a Rending Staff (33); Decaying Hex on Despair | skills/decay |

## Supports by job

- Curse: area limit first, then more damage to the toads' chaos hit.
- `tools/support_check.py` accepts supports that only affect the granted skill.

## Defence, resistances, rarity

- Budget helmet: Crown of the Victor until a +4 or +5 Vertex; skip Wind Dancer and
  Ghost Dance without Evasion (R-0361).
- Budget: energy shield body and belt with resistances, 100% rarity on five slots.
- Rich: Mageblood (Gold twice) for eHP and rarity.
- Chaos resistance 50 to 75% from early maps on (owner, V-0058). A ring and a glove
  suffix do it; keep the gloves' cast speed for Greater Arcana.

## Tree

- Stormweaver's Multiplying Squalls. Withering Disintegration only from 65.
- No attack speed, no Invocation Spell Damage. Start from the owner's level 100 tree (R-0606):
  Dynamism and Lingering Horror early, Arcane Intensity last;
  its stages only add, and the search script and its results are in the project
  files, workspace/archive/temporalis-tree-search/.

## Score it

- Add Liturgy's +1 limit by hand (PV- rows for curse-limit-affinity). PoB
  counts five curses on the target; packs take less.
- Add the 4 s opening to kill times, and simulate its mana. The four extra curses
  stay at total level 18.

## Traps

- Essence Drain with Withering Disintegration (combos ledger).

## Change log

| Date | Change | From |
|---|---|---|
| 2026-12-22 | Created | a finished build |
| 2026-12-22 | Twink campaign: five supports from level 1 | V-0045 |
| 2026-12-22 | Contagion stays gem level 1 with utility supports (Unleash, Chaotic Freeze, area, cast speed); Chain III on Essence Drain | V-0047 |
| 2026-12-22 | Campaign boss skill: Soulrend from 33 | V-0052 |
| 2026-12-23 | Tree rebuilt, chaos resistance floor, curse gem levels, opening mana | V-0057, V-0058, R-0602 |
| 2026-12-23 | Fire levelling with Blackflame Covenant; the owner finds Essence Drain poor on bosses | V-0062 to V-0066 |
