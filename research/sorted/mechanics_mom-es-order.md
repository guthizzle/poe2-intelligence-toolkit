---
id: S-0201
title: Mind Over Matter versus Energy Shield order, and MoM with bleed/poison
summary: ES takes hits before MoM mana (player report, guides, PoB); MoM text unchanged 0.1-1.0; bleed/poison hit mana.
domain: mechanics
from: [R-0200, R-0201, R-0203]
game_version: 1.0.0
status: curated
---

## Claims

- MoM text: "All Damage is taken from Mana before Life" / "50% less Mana Recovery Rate"; identical in every tree from 0.1 to 1.0. (0.1-1.0.0) [R-0200, R-0201]
- Energy Shield "protects your Life by taking damage instead"; bleed and poison bypass ES "to remove Life directly". (1.0.0) [R-0200]
- Player report (Jan 2025, same MoM text): with CI + MoM, ES drops while mana stays full; mana is used once ES is 0. (0.1) [R-0203]
- mobalytics order guide (Jan 2026): ES is lost first, then MoM mana, then Life. conquestcapped 1.0 guide: ES first; MoM takes all damage "including damage over time" from mana. (0.4-1.0) [R-0203]
- PoB order: Aegis, Guard, ES, MoM mana share, Life. Bleed/poison degen (ES bypass) goes to mana by the MoM share, rest to life. (PoB 0.27.0) [R-0201]
- 1.0.0 to 1.0.0c notes change neither MoM nor pool order. (1.0.0) [R-0202]

## Conflicts

- None between sources; the keystone text alone ("before Life") does not order ES and mana.

## Gaps

- No 1.0 controlled test; no dev statement.
