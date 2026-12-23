---
id: D-uniques
title: Unique items, 1.0.0
summary: Every 1.0.0 unique (517): base, class, level, mods with ranges, flavour, 1.0 change vs 0.5. By name, slot, mechanic.
game_version: 1.0.0
rows: 517
source: R-0048 (poe2db snapshot 2026-12-19; first build R-0008, 2026-12-11) via tools/uniques_build.py; 0.5 side from vendor/pob-poe2-old.lock (PoB 0.25.0); checked against vendor/pob-poe2.lock and R-0370; corrected from R-0090
updated: 2026-12-23
---

> **The tables are not in Git.** `python tools/setup_toolkit.py` builds them on your machine from Path of Building
> ([governance/setup.md](../../governance/setup.md)). Counts, sources and samples on this page describe the fuller build from client data;
> a Path of Building build has slightly fewer rows, and mod weights are mostly unknown in it.

**Sources.** The text comes from poe2db.tw (captured 2026-12-19) and every unique
was then checked against the current Path of Building, which has the 1.0 uniques.
Where poe2db was wrong it is corrected here from the official 1.0.0 notes, or
where Path of Building and copies listed on poe.ninja both say otherwise.
[source-differences.md](source-differences.md) lists every correction and every
difference left, with the reason.

**Not published.** Nobody has published modifiers for Gatecrasher, Graveturn
Bell, Requiem, Silver Wolves Heirloom and Zalatl's Ire. They are in the client,
and no source, including poe.ninja's listings, shows what they do.

## Find a unique without loading the set

| You know | Open |
|---|---|
| The name | [names.md](names.md) (one line each: slot, base, level, 1.0 change, stats coverage), then `grep '"name": "<Name>"' uniques.jsonl` for the full record |
| The slot | [by-slot/INDEX.md](by-slot/INDEX.md), then one slot file (each unique is a `## Name` section) |
| A mechanic (poison, chaos, spirit, minion...) | [by-mechanic/INDEX.md](by-mechanic/INDEX.md), then one mechanic file (table with only the matching lines) |
| What changed in 1.0 | [changes-0_5-to-1_0.md](changes-0_5-to-1_0.md) |
| Whether the text can be trusted | [source-differences.md](source-differences.md) |

Grep slot or mechanic files for a name rather than reading them whole; the
weapon (40 KB) and body-armour (32 KB) slot files are the largest.

## Files

| File | Use |
|---|---|
| `uniques.jsonl` | One JSON object per unique, sorted by name. The full record. |
| `names.md` | Name lookup table. |
| `by-slot/<slot>.md` | Readable mods per slot: helmet, body-armour, gloves, boots, amulet, ring, belt, weapon, offhand, jewel, flask, charm, relic, tablet, unknown (no base known yet). |
| `by-mechanic/<mechanic>.md` | 57 mechanics, each a table of uniques and their matching lines. |
| `changes-0_5-to-1_0.md` | New, reworked, rebalanced, renamed, quietly changed, and missing uniques. |
| `source-differences.md` | Corrections, unpublished uniques, second names, and where the sources still differ. |

## Schema (`uniques.jsonl`)

| Field | Type | Meaning |
|---|---|---|
| name | string | 1.0 name |
| slug, source | string | poe2db page name and URL |
| slot | string | Slot file it is listed in; `unknown` if poe2db shows no base yet |
| item_class, culture | string | e.g. `Helmets`; culture prefix poe2db shows in 1.0 (`Ezomyte`, `Vaal`, `Kalguuran`), else empty |
| base_type | string | e.g. `Goliath Greathelm` |
| level | int or null | Required level; `requirements` keeps the full text (attributes too) |
| grants_skills | list | `Level 14 Werewolf Pack` etc. |
| implicit, explicit | list | Mod lines as poe2db prints them. Ranges are `(lowest—highest)` with an em dash |
| cultivated_mods | list of lists | Alternative mod sets poe2db lists under "Cultivated Uniques" for this item |
| some_copies | list | Lines that only some copies have, from PoB (a dash there is a plain hyphen). Which one a copy has is rolled or picked, such as Mageblood's legacies or what The Watcher in the Dark reveals |
| utility_lines, hidden_lines | list | Flask/charm utility lines; internal stats poe2db prints (art variations etc.) |
| flavour | string | Flavour text, lines joined by `\n` |
| mechanics | list | Mechanic tags from the pattern table in `tools/uniques_build.py` |
| change_0_5_to_1_0 | string | `new`, `reworked`, `rebalanced` (all three from the 1.0.0 notes), `changed` (poe2db's per-item 1.0.0 history only), `changed-no-note` (no note, but its text or base changed, and Path of Building's did too), `unchanged`, `not-in-pob-0.5` |
| renamed_from | string | Old name when the notes rename it (e.g. Molten Tenet from Infernoclasp) |
| patch_notes_1_0 | list | The 1.0.0 note lines for this unique |
| stats | string | `ranges` (rolled ranges), `fixed` (its modifiers have no numbers to roll), `not-published` (nobody has published its modifiers; `note` says where was looked). A build from a new capture can also give `single-roll` (fixed numbers, perhaps one observed copy: check it) or `partial` |
| pob_0_5_diff | object or null | Mod lines only here / only in PoB's 0.5.5 data, and `base_in_0_5` if the base changed |
| pob_1_0_diff, difference_reason | object or null, string | The same against the current PoB, and why they differ |
| corrections | list | What was corrected here and the source |
| second_names | list | Other names the notes use for this item (The River is Viper's Pledge) |
| released_in | string | League or version poe2db says it first appeared in |
| on_poe2db_list | bool | False if read from its own page but not on poe2db's unique list (new and not yet listed, or possibly legacy) |
| note | string | Fetch problems, if any |

## How to read it

- The official notes beat poe2db where they disagree. Known cases are corrected
  in the data; `corrections` says which.
- `changed-no-note` (50) are 1.0 changes the notes don't list; both sources
  changed. Most change the item (Cracklecreep's spreading ignite went from 1
  second to 0.5), a few only reword it. `pob_0_5_diff` shows both texts.
- Every belt went from 1-3 to 1-2 Charm Slots in 1.0. That is not counted as a
  change to each belt.
- An item that rolls one of several lines shows one of them, or a placeholder
  such as `[Random Curse]`. `some_copies` lists them all, as PoB has them. For
  Grip of Kulemak that is every modifier PoB offers for it; a ring carries up to four.
- Mechanics are text matches over mod lines, grants and cultivated mods; the
  mechanic files show the matching line so you can judge it.
- Existing items keep old mods unless the notes say a Divine Orb updates them.

## Refresh

1. `python tools/pob_sync.py` and `python tools/pob_sync.py --old` (the build reads both).
2. `python tools/poe2db_uniques.py --date <today>` (needs poe2db.tw allowed in
   the environment) writes `research/raw/<date>_poe2db-uniques.jsonl`. Land
   it as a new raw entry; do not overwrite an old snapshot.
3. `python tools/uniques_build.py research/raw/<date>_poe2db-uniques.jsonl`,
   then update `rows`, `source` and counts here and in `data/INDEX.md`.

4. The build stops if a correction in `tools/uniques_known.json` no longer
   applies, and prints every difference or unpublished item that has no reason
   there. Look each one up (official notes, PoB, poe.ninja's listings), then add
   the correction or the reason.
