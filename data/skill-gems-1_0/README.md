---
id: D-skill-gems-1_0
title: Skill gems, 1.0.1 (PoB data + 1.0 patch-note flags)
summary: Every skill, spirit, meta and support gem (plus ascendancy/item skills) with stats at levels 1 and 20 and 1.0 change flags.
game_version: 1.0.1
rows: 1286
source: tools/gem_catalogue.py on PoB 0.28.0 (vendor/pob-poe2.lock b949cfcb0de8), diffed vs PoB 0.25.0; 1.0 flags from R-0005
updated: 2026-12-30
---

> **The tables are not in Git.** `python tools/setup_toolkit.py` builds them on your machine from Path of Building
> ([governance/setup.md](../../governance/setup.md)). Counts, sources and samples on this page describe the fuller build from client data;
> a Path of Building build has slightly fewer rows, and mod weights are mostly unknown in it.

## Caveats (read first)

- **Numbers are 1.0 (PoB 0.27.0, 2026-12-20).** Rebuilt 2026-12-21; PoB 0.25.0
  had kept 0.5 skill data. Spot check: Plague Bearer stores 6% (matches the
  1.0 notes, skills/plague-bearer). `data_status` says how far to trust a row.
- **`pob_change`** compares with PoB 0.25.0 (the old pin, 0.5 numbers):
  891 gems changed and 280 were added, so most numbers moved in 1.0.
- **What comes with a gem is on its page too:** a banner's aura, the bolt an ammunition gem fires, and each minion's own skills
  (all of a djinn's commands), under a line with its name. A minion's damage isn't: PoB works it out for its level. A support's
  triggered skill has its own section at its levels 1 and 20, because the gem's data doesn't say which level it gets.
- **Names PoB lacks.** 33 are old names ("old name: read ..."): the page points to the gem's 1.0 name. Three were removed (Catharsis, Inexorable Critical II, Projectile Acceleration III). Break
  Endurance (R-0649), Toxic Residue, Scattered Fragments and Queen's Procession are in the game but not in PoB, so their text is
  read from poe2db (`tools/poe2db_gems.py`, list: `not-in-pob.tsv`) and PoB can't score them.
  Dreamer's Knell is marked unused in the client. No name is left unexplained.
- **The notes misname one gem:** Elemental Armament III became Elemental Confluence, not Elemental Conflux (a Spirit gem).
- **45 gems can no longer be obtained in 1.0** but PoB still lists them
  (`data_status` "removed in 1.0").
- **Names:** `name_1_0` holds the new name for 33 renamed gems. Watch the
  swap: 0.5 Galvanic Shards is 1.0 Shockburst Shards, and 0.5 Shockburst
  Rounds is 1.0 Galvanic Rounds.
- PoB is a calculator, not the game: a few stats it cannot model render as
  "Undescribed stats". Confirm surprising numbers on poe2db and log the lookup.
- Patch-note flags come from pattern matching (R-0005). They say that a gem
  changed and which aspects the line mentions, not the new values.

## Files

| File | Use |
|---|---|
| `lookup/INDEX.md` | Start here: links to small lists by kind+colour, source, tag, mechanic, and 1.0 change type. |
| `gems/<slug>.md` | One page per gem: header facts, description, rendered stats at level 1 and 20, quality at 20%, 1.0 status. |
| `gems.csv` | All rows for tools. Do not load it whole into context; grep a name. |
| `_build.json` | Counts from the last build. |

## How to look things up

- By name: `grep -i '^<name>,' data/skill-gems-1_0/gems.csv` gives the summary
  row and the `file` column; or open `gems/<slug>.md` directly (slug = lower
  case, punctuation dropped, spaces to `-`; duplicate names get `-<id>`).
  Searching a 1.0 name: also grep the `name_1_0` column.
- By tag, colour, kind, source or mechanic (poison, chaos, minion...):
  open `lookup/INDEX.md`, then one list. Each list is a table with kind,
  colour, tier, 1.0 status and the page link.
- What changed in 1.0: `lookup/changes/` (new, unobtainable, renamed,
  reworked, changed, PoB 0.25 data changes).

## Schema (`gems.csv`)

| Column | Meaning |
|---|---|
| name | PoB (0.5) name. "Bind Spectre" replaces PoB's `Spectre: {0}`; `Companion: {0}` is Tame Beast. |
| name_1_0 | Name in 1.0 (differs only when renamed). |
| id | PoB variant id (game metadata id); `notes-<slug>` for rows from the notes only. |
| kind | active, spirit (persistent/reserves Spirit), meta (Cast on X, Invocation-style), support. |
| gem_type | PoB gemType: Spell, Attack, Buff, Minion, Warcry, Support... |
| source | gem (drops as uncut gem), lineage (lineage support), ascendancy (granted by ascendancy node), item (granted by unique), other (Tier 0: weapon-granted, etc.). |
| colour | red/green/blue from Str/Dex/Int requirement; two colours for hybrid; white for none; unknown for notes-only rows. |
| tier | Gem tier (uncut gem level needed); 0 for non-drop skills. |
| max_level | 20 for skills, 1 for supports. |
| tags | Game tag string. |
| weapons, family | Weapon requirement; support family (only one per family per skill). |
| req_level_1 / req_level_max | Character level to use at gem level 1 / 20 (or 1). |
| cost_1 / cost_max | Mana or other cost; for supports the cost multiplier. |
| spirit_1 / spirit_max | Spirit reservation. |
| cast_time | Base cast time (spells) or PoB castTime (attacks use weapon speed). |
| attack_speed_mult, dmg_mult_1/max, crit_chance | Attack speed multiplier, attack damage multiplier (baseMultiplier), base crit chance. |
| cooldown, uses | Cooldown in ms and stored uses at max level. |
| notes_1_0 | From the official 1.0.0 notes: not listed, changed, reworked, renamed, unobtainable, new in 1.0. |
| notes_detail | Renamed to, new tier, converted to, aspects touched (cost, spirit, dmg, qual, cd, speed, dur, area, limit, crit), "numbers changed". |
| pob_change | PoB 0.24.0 -> 0.25.0: added in 0.25, changed in 0.25, not in PoB, or empty. |
| data_status | How far to trust the numbers (see Caveats). |
| mechanics | Keyword tags from the rendered text (used by the mechanic lists). |
| file | Path of the gem page. |

## How it is built and refreshed

1. `python tools/pob_sync.py` (add `--update` when PoB ships new data).
2. `python tools/pob_sync.py --old` fetches PoB 0.25.0 (`vendor/pob-poe2-old.lock`), the last version with
   0.5 numbers. The build stops without it.
3. `pip install lupa`, then `python tools/gem_catalogue.py`.
4. Update `rows` and `source` above and the row in `data/INDEX.md`.

Stat text is rendered from PoB's StatDescriptions with a simplified describer;
lines it cannot render are listed as "Undescribed stats" with raw ids. The lock's
`skill_data: "1.0"` key tells the tool the pinned PoB has 1.0 numbers.
