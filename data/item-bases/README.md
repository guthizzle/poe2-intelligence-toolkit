---
id: D-item-bases
title: Item bases, 1.0.1
summary: Every 1.0.1 item base (2302): class, level, attributes, defences/damage, implicits, tags, mod pool.
game_version: 1.0.1
rows: 2302
source: R-0686 (RePoE client export 1.0.1.1.2) via tools/item_catalogue_build.py; decision 0006
updated: 2026-12-24
---

> **The tables are not in Git.** `python tools/setup_toolkit.py` builds them on your machine from Path of Building
> ([governance/setup.md](../../governance/setup.md)). Counts, sources and samples on this page describe the fuller build from client data;
> a Path of Building build has slightly fewer rows, and mod weights are mostly unknown in it.

Companion: [../item-mods/README.md](../item-mods/README.md) (what each pool can roll).

## Look things up without loading the set

| You know | Open |
|---|---|
| The base name | grep it in [names.md](names.md): class, requirement, pool link |
| The class | [by-class/INDEX.md](by-class/INDEX.md), then one class file (base stats, implicit, tags, pool, id) |
| Everything about one base | `grep '"name": "<Name>"' bases.jsonl` |

`names.md` is 200 KB: grep it, don't read it.

## Coverage

- 1952 equippable or craftable bases in 39 classes: weapons, armour, shields, foci, quivers,
  jewellery, flasks, charms, jewels, waystones (Map), tablets, relics, fishing rod, plus 318
  socketables (runes, soul cores, idols; class `Augment`, effects in
  [../item-mods/socketables.md](../item-mods/socketables.md)).
- Release state `released` or `unique_only` (the Golden demigod bases, Timeless Jewel, and rune-made bases that need a named unique).
  `released` is the client's word, not proof of a drop: `python tools/obtainable.py --gone` lists the bases no rare can have.
  Currency, gems, quest items, fragments, cosmetics and hidden items are left out.
- Some names repeat (marked `*` in names.md): e.g. two Golden Blade bases, quest or league
  variants of body armours. Each row keeps its client id.
- The hidden 1.0 two-hand sword bases are here (Covetous Blade, Primordial Blade).

## Schema (`bases.jsonl`)

| Field | Meaning |
|---|---|
| id | Client metadata path |
| name, item_class, class_name | e.g. `Broadsword`, `One Hand Sword`, `One Hand Swords` |
| domain | Mod domain (`item`, `flask`, `misc` jewels, `area` waystones, `tablet`, `sanctum_relic`) |
| release_state | `released` or `unique_only` |
| made_from | On `unique_only` rune-made bases: the uniques the Verisium Anvil makes it from |
| drop_level | Level it starts dropping |
| requirements | level, strength, dexterity, intelligence |
| properties | Base stats as the client has them: armour/evasion/energy_shield/ward {min,max}, physical_damage_min/max (**all of the base's damage, its own fire, cold, lightning or chaos included**: Thunder Talisman's 39-222 is 27-155 physical plus 11-66 lightning; the 49 bases with such damage also have own_physical_min/max, 27-155, and fire_, cold_, lightning_ or chaos_damage_min/max, 11-66, from Path of Building's base list; `price_match.base_hit` reads them. Tables built before 2026-12-29 get them with `python tools/pob_items_capture.py --base-damage`), attack_time (ms), critical_strike_chance (1/100 %), range, block, movement_speed (1/100 %), flask charges and recovery |
| implicits | `[{id, text}]` (some implicits have no display text, e.g. the sword parry display mod) |
| tags | Spawn tags (decide the mod pool) |
| size | Inventory width, height |
| grants | Granted skill or buff, when the base has one |
| mod_pool | Pool slug in `data/item-mods/pools/` |
| duplicate_name | true when another base shares the name |

## How it is built and refreshed

Built together with D-item-mods; see [../item-mods/README.md](../item-mods/README.md).

## Known wrong rows

- **Infernal Crossbow**: listed items show about 18-106 physical plus 10-57 fire, not 29-164 physical (R-0565, S-0540).
