# Vendor

Pinned third-party sources the harness reads from. The checkouts themselves
are not committed (they are large); only the lock files are.

| Source | Lock | Checkout | What it gives us |
|---|---|---|---|
| Path of Building (PoE2) | [pob-poe2.lock](pob-poe2.lock) | `vendor/pob-poe2/` | Game data as PoB ships it: skills, supports, uniques, bases, mods, passive trees for every version (tree.lua only), plus the calc modules (`src/Modules/`, `ModDB.lua`, `ModStore.lua`) for reading PoB's formulas (R-0060). |
| Path of Building with 0.5 numbers | [pob-poe2-old.lock](pob-poe2-old.lock) | `vendor/pob-poe2-old/` | PoB 0.25.0, the last with 0.5 skills and uniques: the "before" side of the gem and unique comparisons. It never moves. Fetch with `python tools/pob_sync.py --old`. |
| RePoE PoE2 export + dat-export | [repoe-poe2.lock](repoe-poe2.lock) | `vendor/repoe-poe2/`, `vendor/dat-export/` | Client 1.0.0.5.3 tables: item bases, mods with spawn tags, runes/soul cores; essences too. Fetched by `tools/repoe_items_capture.py`, landed raw (R-0601), built into data/item-bases and data/item-mods. |
| poe2db.tw | none (dated snapshots) | `vendor/poe2db/<date>/` | HTML cache for `tools/poe2db_uniques.py`, `tools/poe2db_modscan.py` (`mods/`) and `tools/poe2db_modpools.py`; captured data is landed raw (R-0008, R-0010, R-0039). Never read the cache to answer questions. |

- `pob-carried.jsonl`: which passives still measured the same when the pin or the patch moved, written by
  `tools/weights_carry.py`. It is what lets older saved PoB results count. The versions it compares lie in `vendor/pob-poe2-at-<commit>/`.
- Fetch the pinned checkout: `python tools/pob_sync.py` (about 40 MB, data only).
- Move the pin to upstream's newest commit: `python tools/pob_sync.py --update`,
  then commit the changed lock file and log it in `status.md`.
- The owner's installed PoB follows the upstream `beta` branch and auto-updates, so it
  can run ahead of the pin. On 2026-12-11 both were at commit `9a094f808`
  (PoB 0.25.0); the pin moved to PoB 0.27.0 (`fe64d19f4060`, 1.0 skill data)
  on 2026-12-21. When they differ, numbers from the app and from `vendor/` may too.
- Agents: do not open these Lua files whole. Look up datasets in `data/` first;
  if you must read vendor data, `grep -n '"<Skill Name>"'` and read only the
  matching block. Anything learned this way is landed as a raw entry with
  `source_type: pob-data` and the lock's commit.
