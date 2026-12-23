---
id: R-0053
title: PoB 0.27.0 1.0 tree and character constants, classes, starting attributes, ascendancy ids
summary: PoB 1.0 tree: 10 playable classes, start attributes, 27 ascendancy ids (incl. Abyssal Lich), per-level life/mana, caps.
source_type: pob-data
source_url: pob:fe64d19f4060:src/TreeData/1_0/tree.lua ; pob:fe64d19f4060:src/Data/Misc.lua
retrieved: 2026-12-21
game_version: 1.0.0
captured_by: Curate classes, crafting and endgame (thread session)
---

## Capture

`tree.lua`, table `classes` (order as in the file; attributes are str / dex / int;
internal ids in brackets):

| Class | Str | Dex | Int | Ascendancies |
|---|---|---|---|---|
| Ranger | 7 | 15 | 7 | Deadeye (Ranger1), Pathfinder (Ranger3) |
| Huntress | 7 | 15 | 7 | Amazon (Huntress1), Spirit Walker (Huntress2), Ritualist (Huntress3) |
| Warrior | 15 | 7 | 7 | Titan (Warrior1), Warbringer (Warrior2), Smith of Kitava (Warrior3) |
| Duelist | 11 | 11 | 7 | Master at Arms (Duelist1), Knight (Duelist2) |
| Mercenary | 11 | 11 | 7 | Tactician (Mercenary1), Witchhunter (Mercenary2), Gemling Legionnaire (Mercenary3) |
| Druid | 11 | 7 | 11 | Oracle (Druid1), Shaman (Druid2) |
| Witch | 7 | 7 | 15 | Infernalist (Witch1), Blood Mage (Witch2), Lich (Witch3), Abyssal Lich (Witch3b) |
| Sorceress | 7 | 7 | 15 | Stormweaver (Sorceress1), Chronomancer (Sorceress2), Disciple of Varashta (Sorceress3) |
| Shadow | 7 | 11 | 11 | Assassin (Shadow1), Infiltrator (Shadow2) |
| Monk | 7 | 11 | 11 | Martial Artist (Monk1), Invoker (Monk2), Acolyte of Chayula (Monk3) |

The tree lists these 10 classes only; it has no Marauder or Templar entry (poe2db lists
both with no ascendancies, R-0052).

Abyssal Lich nodes (`ascendancyName="Abyssal Lich"`, 19 nodes): the same notables as
Lich, except two differ in text: Necromantic Conduit "Skeletal Minions you would create
instead grant you Umbral Souls for each Minion you would have created"; Price of Power
"Damaging Spells consume a Power Charge if able to trigger Abyssal Apparition".

`Misc.lua`, `data.characterConstants` (from Metadata/Characters/Character.ot), selected:
`life_per_level` 12, `mana_per_level` 4, `accuracy_rating_per_level` 6,
`strength/dexterity/intelligence_per_level` 0, `base_maximum_all_resistances_%` 75,
`maximum_physical_damage_reduction_%` 90, `object_inherent_base_maximum_block_%_from_ot` 50,
`max_endurance/frenzy/power_charges` 3, `base_critical_hit_damage_bonus` 100,
`energy_shield_recharge_rate_per_minute_%` 750,
`character_inherent_mana_regeneration_rate_per_minute_%` 240, `base_evasion_rating` 7,
`base_number_of_weapon_sets` 2, `base_maximum_valour` 40, `base_heavy_stun_duration_ms` 3000.

## Capture notes

- Read from the pinned PoB checkout (vendor/pob-poe2.lock, 0.27.0, fe64d19). PoB copies
  these from the game client.
- D-ascendancies (built on 0.25.0) groups by `ascendancyName` and lists 26 ascendancies;
  Abyssal Lich is not a separate page there.
