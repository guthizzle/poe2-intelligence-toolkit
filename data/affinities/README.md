---
id: D-affinities
title: Affinities and their bonuses, 1.0.1
summary: All 97 Affinities (Lesser, Moderate, Greater): the modifier tag each counts on equipped items and every bonus in order.
game_version: 1.0.1
rows: 97
source: pob-poe2 b949cfc (Data/Affinities.lua, generated from the game's files) via tools/affinities_build.py
updated: 2026-12-30
---

> **The table is not in Git.** First setup builds it, and `python tools/get.py affinities` does it again at any time.

What an item that says "Grants Greater Menace Affinity" really gives. Pale Sovereign's Demand is the usual source.
Read one with `python tools/find.py "Greater Menace Affinity"`, or ask the tables `affinity` and `affinity_bonus` with `db.py sql`.

**How it counts** (Path of Building's code, which reads the game's files): bonus 1 needs one equipped item with a modifier of the tag, bonus 2 needs
two, and so on, and all earlier bonuses stay. An item counts once for a tag however many such modifiers it has. Implicit and explicit
modifiers both count. A tag isn't always the obvious word: the tags of a modifier are `modifier_label` in the game database.

## Schema (`affinities.jsonl`)

| Column | Meaning |
|---|---|
| id | `greater-menace-affinity` |
| name | As the item writes it |
| rank | Lesser, Moderate, Greater, or empty |
| tag | The modifier tag it counts |
| bonuses | The bonuses in order |
