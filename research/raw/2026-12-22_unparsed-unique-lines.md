---
id: R-0379
title: Unique lines PoB 0.27 leaves unparsed, ladder use of the strongest, Nebuloch test, Rakiata's Flow 1.0 wording
summary: 102 unparsed damage-related unique lines; Nebuloch 8 chars but weak one-hand base; Rakiata 1.0 = empowered hits only.
source_type: pob-data
source_url: pob:fe64d19f40608af7595d4a737441c7651aa33e2f:src/Data/ModCache.lua (scan of data/uniques explicit lines); https://poe2db.tw/us/Rakiatas_Flow ; https://poe2db.tw/us/Nebuloch ; https://poe2db.tw/us/Redflare_Conduit ; https://poe.ninja/poe2/builds/conquerorsofwraeclast?items=<name> (2026-12-22 16:3x)
retrieved: 2026-12-22
game_version: 1.0.0c
captured_by: Invent powerful builds nobody plays (thread session)
---

## Capture

### 1. Rakiata's Flow wording (checked after the owner flagged the 1.0 change)

- 0.x gem text: "Supports Skills that Hit, causing those Hits to treat target
  Elemental Resistances as inverted."
- 1.0.0 notes (R-0090 txt line 1423, poe2db version history): "Rakiata's
  Flow: Now only Supports empowered Spells or Attacks (previously Supported
  any Skill that hit)." No hotfix to 1.0.0c changes it.
- 1.0 text (poe2db, PoB 0.27 gem data): "Hits with Supported Skills treat
  Enemy Monster Elemental Resistance values as inverted if Empowered."
- R-0378's juiced-boss estimate already used the 1.0 rule (empowered hits
  only, Mana Tempest as the empower source). tools/juice_boss.py now takes
  `--invert-share` (share of damage from empowered Rakiata hits).

### 2. Unparsed unique lines

ModCache scan of every explicit line in data/uniques: 102 damage-related
lines map to nil. The ones that change damage most, with poe.ninja character
counts (items=<name>):

| Unique | Unparsed line | Characters | Top PoB DPS on ninja |
|---|---|---|---|
| Nebuloch (1h mace, lvl 57) | Damaging Attacks which do not already consume Endurance Charges consume an Endurance Charge if able to Gain 150% of damage as Chaos damage | 8 | 80k |
| Grasp of Undeath (wand, lvl 25) | Spells you cast remove 100% of your maximum Life from a nearby Minion to deal (40-60)% more Damage | 10 | 1.1M |
| The Sentry (quarterstaff, lvl 11) | Ignites you inflict deal Damage 10% faster per Ignite you have inflicted Recently, up to a maximum of 200% | 13 | 1.0M |
| Spire of Ire (spear) | When you Consume a Charge Trigger Chaotic Surge to gain 2 Chaos Surges | 9 | 380k |
| Effigy of Cruelty (focus) | Critical Hits with Spells apply 3 Stacks of Critical Weakness | 27 | 2.1M |
| Redflare Conduit (body) | 20% chance to gain a Power Charge on Hit (1.0 rebalanced: +3 max Power Charges) | 252 | 467k |
| Rathpith Globe (focus) | 6% increased Spell Damage per 100 maximum Life | 312 | 6.6M |
| Olrovasara (1h mace) | max added Lightning = enemy Power per hit, up to 500 | 1,115 | 6.6M |
| Belmund's Bane (dagger) | Hits with this Weapon Impale 5 times | 1,978 | 4.2M |

Nebuloch was reworked in 1.0 (poe2db history: "now consumes an Endurance
Charge to gain 150% of damage as extra Chaos Damage ... Existing items are
unaffected"), so only newly dropped copies have the line.

### 3. Nebuloch test (headless PoB, Titan shell titan.xml, Hammer of the Gods)

- As built (rare two-hand mace): 0.98M.
- Nebuloch, empty off hand: 0.27M.
- Nebuloch plus the 150% line added by hand (every attack charged): 0.49M.

Charge source checked: Resonance keystone turns gained Power Charges into
Endurance Charges, so Redflare Conduit's 20% Power Charge on hit becomes 20%
Endurance on hit. One charge is spent per attack, so uptime = 0.2 x hits per
use (inference).
