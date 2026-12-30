---
id: D-item-mods
title: Item mod pools, 1.0.1
summary: Every mod each base can roll (100 pools, Prospero's Coins included): prefix/suffix tiers, ilvl, weights, corrupted, desecrated, essences, runes.
game_version: 1.0.1
rows: 3360
source: R-0686 (RePoE client export 1.0.1.1.2, essence tables from the same client) + R-0684 (poe2db prefixes, suffixes and weights) + R-0039 (poe2db essence and special lists) via tools/item_catalogue_build.py; decision 0006
updated: 2026-12-24
---

> **The tables are not in Git.** `python tools/setup_toolkit.py` builds them on your machine from Path of Building
> ([governance/setup.md](../../governance/setup.md)). Counts, sources and samples on this page describe the fuller build from client data;
> a Path of Building build has slightly fewer rows, and mod weights are mostly unknown in it.

Companion: [../item-bases/README.md](../item-bases/README.md) (every base, and which pool it uses).

## Look things up without loading the set

| You want | Open |
|---|---|
| **Mods, tiers, weights and odds for one base** | `python tools/mods.py "Dreaming Quarterstaff" physical --floor 35` (says where each weight came from) |
| Which pools have real weights | `python tools/mods.py --pools` |
| Mods for base X | grep `X` in [../item-bases/names.md](../item-bases/names.md), open the pool it links (one file) |
| Mods for an item class / attribute type | [pools/INDEX.md](pools/INDEX.md), then one pool file |
| Bases that can roll mod Y | grep Y's text in one file of [families/INDEX.md](families/INDEX.md); the Where column lists classes and pools |
| Tiers and values of one mod | the pool file (family rows T1..Tn), or `grep '"id": "<ModId>"' mods.jsonl` |
| What an essence adds | [essences.md](essences.md) (all targets) or the pool file's essence section |
| Runes, soul cores, idols | [socketables.md](socketables.md) (grep a class name or rune name) |

Grep, don't read: `mods.jsonl` is 2 MB; the families files are up to 55 KB.

## Pool files

One file per set of bases that roll exactly the same mods (100 pools). Sections:

- `prefix`, `suffix`: the normal pool. Columns: Family, Tier (T1 = best, of n), ilvl (minimum
  item level), Affix name, Text with (min-max) ranges, Weight, Mod id.
- `corrupted`: Vaal corruption implicits. `corruption-upgrade`: upgraded corruption mods.
- `desecrated-prefix/suffix`: Abyss (desecrated) mods. `conquerors-prefix/suffix`: Conquerors
  of Wraeclast mods (poe2db's "Bloodmark" list).
- `essence`: what each essence puts on these bases (poe2db per-pool list where it exists,
  else the client EssenceMods rows for the class).
- `special: ...`: poe2db-only pools gated by a tag no base has (soul, chronomancy, marksman,
  decay, berserking, destruction), Breach ring/amulet/belt lists, Delirium liquid jewel mods.

## Rules and caveats

- **Eligibility** is computed from the client data: same domain as the base (or desecrated /
  conquerors), and the first spawn tag the base has carries weight > 0. Checked against poe2db:
  prefix + suffix counts match for 71 of 87 pools with a poe2db page (decision 0006 lists why
  the rest differ). `confidence: likely`.
- **Weights** here are poe2db's (R-0650); blank = unknown. `tools/mods.py` fills the holes from Craft
  of Exile (R-0374) and labels every weight poe2db, coe, coe (equal: an estimate) or unknown. With
  both, every class has weights except swords, axes, claws, flails, traps, Diamond, Time-Lost jewels,
  relics, tablets, waystones, str/dex/int armour and bases with no attribute. Neither site publishes those
  (poe2db looked at again on 2026-12-23: it had added daggers and changed no weight it already had). Don't borrow
  them from a similar class: among the seven martial weapon classes with weights, taking a modifier's weight from
  the other six is right only 72% of the time (`confidence: likely` that it is no better for the missing ones).
- Tiers are numbered per pool; the same mod can be T3 on one class and T2 on another.
- `daggers-ethereal-blade` is a skill-made base with no random mods.
- Values and essence tables are client 1.0.1.1.2 (R-0686).
- **1.0.1 frequencies:** the notes made some ring and amulet modifiers more or less frequent, and poe2db still showed the old weights
  a day later (R-0684). `tools/mods.py` multiplies those by the notes' figures and guesses a weight for the two new Puppet Master
  suffixes on sceptres; it labels both.
  Hotfixes can change them; rebuild on each patch.
- **Prospero's Coins** are the pool `coin`: every modifier has item level 1 and the client gives all but two the same chance, so tier 1 is the one with
  the bigger numbers. The client doesn't say which coins roll which tier. Its two coin bases have the same name and tags.
- **Path of Building** holds its own copy of these modifiers. `python tools/modifier_diff.py` lists where the two
  disagree; run it after a rebuild or a new PoB pin and explain anything new in `tools/modifier_diff_known.json`.

## Schema (`mods.jsonl`)

| Field | Meaning |
|---|---|
| id | Client mod id |
| affix | Prefix/suffix name (empty for implicits) |
| domain, generation_type | e.g. `item` + `prefix`; `desecrated`, `conquerors`; `corrupted`; `unique` (implicits, corruption upgrades) |
| family, groups | Mod type and exclusive groups (one mod per group on an item) |
| ilvl | Required (minimum) item level |
| text | Display text, markup stripped, ranges as (min-max) |
| stats | `[{id, min, max}]` |
| mod_tags | Tags the mod has (used by omens/fossil-like filters) |
| spawn_tags | Base tags that allow it (positive weight in the client list) |
| pools, tier_in_pool, weight_in_pool | Pools that can roll it, its tier in each, poe2db weight where known |
| essences | Essences that grant it |

## How it is built and refreshed

1. `python tools/repoe_items_capture.py` (fetches the pins in `vendor/repoe-poe2.lock`) writes
   `research/raw/<date>_repoe-poe2-items.jsonl`. Move the lock first for a new patch.
2. `python tools/poe2db_modpools.py <date>` writes `research/raw/<date>_poe2db-modpools.jsonl`.
3. Land both raw entries, then
   `python tools/item_catalogue_build.py <repoe jsonl> <2026-12-15 poe2db jsonl> --weights <newest poe2db jsonl>`
   (poe2db stopped naming the mods of essences and special pools, so those lists stay with the first capture) rebuilds this folder and
   `data/item-bases/` (generated files only; READMEs are hand-written).
