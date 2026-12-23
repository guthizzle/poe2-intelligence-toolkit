---
id: S-0090
title: Official 1.0.0 patch notes, core-system claims by system
summary: Official 1.0.0 changes by system: ailments, debuffs, flasks, tree, skill rules, items, crafting, atlas, leagues.
domain: patches
from: [R-0090]
game_version: 1.0.0
status: curated
---

All claims are 1.0.0 and quote or closely paraphrase the official notes
[R-0090]. `L<n>` is the line in the R-0090 .txt where the claim sits.

Sorted here: Player Changes, Passive Skill Tree Changes, the general part of
Skill Changes, the general part of Item Changes, Endgame, League, Monster,
Quest and General changes. Not sorted here (and why): per-gem lines (S-0003,
from R-0005), new classes and ascendancy changes (S-0022, classes/ascendancy-changes-1-0),
unique item lines (D-uniques), individual base and affix value lines (the
item datasets are the source of truth; R-0090 L1600-1744 has them), bug fixes,
UI, microtransactions.

## Claims

### Ailments and debuffs (Player Changes, L584)

- Poison base duration 4 s (previously 2). Necrotic Poison does not count
  towards the poison limit. Gas Clouds inflict one Necrotic Poison that lasts
  while the target stays in the cloud; one gas-cloud poison per target. [R-0090]
- Bleeding base magnitude is 30% of the hit's pre-mitigation Physical damage
  per second (previously 15%). Base duration 8 s on monsters (previously 5);
  players and minions unchanged. [R-0090]
- Ignite base duration 5 s (previously 4). Wildfire-style spreading every
  0.5 s (from 1 s). [R-0090]
- Exposure is -30% to Elemental Resistances unless stated (previously -20%). [R-0090]
- Critical Weakness: +1% to Total (no longer Base) Critical Hit Chance per
  stack, so % crit modifiers don't scale it; 8 s (previously 4); max 10 stacks
  (previously 20). [R-0090]
- Armour Break and Fully Broken Armour last 15 s (previously 12). Fully Broken
  Armour: 25% increased Physical damage taken (previously 20%). Sundered
  Armour: an additional 25% (previously 20%). [R-0090]
- Impale: default limit 20 stacks (previously 60). Hits that can inflict
  Impale can never extract it. Extracting Impale from a Poisoned target
  explodes for unscalable Physical damage equal to 20% of the stored damage,
  1.5 m radius, and inflicts Festering Wounds (+2% effect of Poison per stack,
  4 s, up to 20 stacks). [R-0090]
- Freeze and Pin can be Consumed more than once before they end: Normal and
  Magic once, Rare twice, Unique three times. [R-0090]
- Withered: 5% increased Damage over Time taken per stack, up to 10 stacks
  (previously 5% increased Chaos damage taken). [R-0090]
- Corrupted Blood reworked: a debuff up to half max Life; Life lost to damage
  removes an equal amount of it to double that Life loss. [R-0090]
- New Decay debuff from some Chaos skills (Contagion, Essence Drain, Profane
  Ritual), removed by skills such as Soul Extraction. [R-0090]
- New Opening Blow keyword: a hit on an enemy at or above 65% life (Normal),
  80% (Magic), 90% (Rare), 95% (Unique) before the hit. [R-0090]
- Jagged Ground: base 4 s duration, slows enemy movement 40%. [R-0090]
- Volatility removed from the game; its supports are deleted on login. [R-0090]

### Character and buffs (Player Changes, L584)

- Arcane Surge lasts 8 s (previously 4). Up to 6 Charm slots (previously 3). [R-0090]
- Combo falloff is always 6 s. [R-0090]
- Dual wielding: skills that hit with both weapons use the average attack
  speed; triggered attacks from a weapon hit use that weapon; other triggered
  attacks alternate. [R-0090]
- Archon of Undeath: 25% more Undead Minion damage, 100% increased cooldown
  recovery for Undead Minion Command skills. [R-0090]
- Companions revive after 15 s; other minions 7.5 s. Player Power is 1
  (previously 5) where it matters. [R-0090]
- Hazards trigger and tick down only while armed. [R-0090]
- Flask rework intent: flask investment should sustain as well as leech;
  details across tree, skill and item sections. [R-0090]

### Passive tree (L883)

- Free full passive refund. 63 jewel sockets, now behind notables, none on
  attribute highways (`/reclaimjewels`). [R-0090]
- New keystones: Emergency Aid, Trarthan Ingenuity, Arcane Archery,
  Withering Disintegration, Indomitable Will, Embrace the Night. Pain
  Attunement and Unwavering Stance reworked; Dance with Death removed
  (items get Withering Disintegration). [R-0090]
- Max Endurance/Frenzy/Power charge nodes removed except the former +2
  notables, now +1. [R-0090]
- Almost all increased Critical Hit Chance removed from the tree. Bleed,
  Poison (and Incision), Armour Break, Blind, Daze and Impale sources removed
  from the tree. Slam aftershock chance is all Surpassing. [R-0090]
- Flask nodes: bonuses "during flask effect" become fixed durations; mana
  flask recovery rate nodes ~2.5x (most 25%, previously 10%); life flask
  recovery ~2x (most 20%); flask charges per second ~2.5x (most 0.25/s). [R-0090]
- Small Recoup nodes 4% (previously 3%). [R-0090]
- Node-level detail: dataset D-passive-tree-diff-0_5-to-1_0.

### Skill rules (Skill Changes, L923)

- Total Attack Time replaced by Added Attack Time everywhere. [R-0090]
- Cooldowns start when the effect begins, so interrupts don't spend them;
  bypassing a cooldown restarts it. [R-0090]
- Skill costs of totem-used skills are paid by the player each use; totems
  and similar objects share your skill's cooldown and can use your charges
  and infusions. [R-0090]
- Inherently triggered skills that had 0 Mana cost now have no cost, so added
  costs no longer apply (list at L944, includes Plague Bearer). [R-0090]
- Energy from ailment-threshold-based generation is capped at 100% of the
  threshold, so base energy per instance is at most the target's Monster
  Power. [R-0090]
- Molten Fissure aftershocks: can hit a target once per fissure, at most every
  0.5 s (previously 0.2 s), and 70% less damage. [R-0090]
- Ancestral Boost makes 2 Ancestors that deal 50% less damage; channelled
  strikes can be boosted; skills with a use condition can't. [R-0090]
- Spectres and Tamed Beasts: base-damage bug fixed, about 25% / 55% / 70%
  less spell and added-attack damage at gem level 10 / 20 / 30, partly offset
  for high-power attackers. New Undead minion type (list at L947). [R-0090]
- Limit skills now remove only as many old objects as new ones made. [R-0090]
- Poison clouds no longer detonate on ignited enemies. [R-0090]
- The Hooded One reshapes gems into an uncut gem of the same type and level
  for gold. [R-0090]

### Items and crafting (Item Changes, L1486)

- Caster gem levels cut and moved to prefixes: Staff +4 all spells
  (previously +6), +5 specific (prev. +7); Wand +3 (prev. +4), +4 specific
  (prev. +5); Focus +1 (prev. up to +2). [R-0090]
- Caster weapon "increased spell/type damage" prefixes become "more" damage
  (Wand Runic 52-57% more, Staff Runic 88-99% more, Focus up to 20-21%). [R-0090]
- Two-handed martial weapons ~1.3x one-handed damage (previously ~1.4x);
  two-hand added-damage affixes ~9% lower. Many weapon attack speeds and
  crits changed (L1600 on). [R-0090]
- Martial weapon crit affix is now increased local crit (T1 57-66%, prev.
  +4.41-5%). Crit chance can roll on gloves, crit damage can't. [R-0090]
- Body armour T1 life +225-250 (previously +200-214). [R-0090]
- Radius jewels' radius 30% smaller, existing items too. No crit chance, no
  bleed chance, no weapon-specific attack speed on jewels. Poison chance gone
  from corruption implicits and jewels. [R-0090]
- Item quality hard cap 50% (previously 40%), on the item's own quality. [R-0090]
- Shields split into Tower Shields, Crest Shields, Targes (Bucklers stay);
  Targes grant Parry. [R-0090]
- Fluxes transform one random modifier. Fracturing Orb needs at least 4
  Fracturable modifiers; Desecrated modifiers can't be fractured. Essence of
  the Breach adds +20% max quality as a fractured modifier. [R-0090]
- Aldur's Legacy runes are Socket-Bound; 7 new. Many rune values changed
  (L1561-1590). Belt implicits +1-2 charm slots (prev. +1-3); new belt
  prefix up to +0.56-0.62 flask charges/s. [R-0090]
- The Reforging Bench is now the Forgemaster's Bench (L1848). [R-0090]

### Endgame and leagues (L1745, L1767)

- Core Atlas tree rebuilt: 75 points to fill; points only from fortress maps
  with icons and quest objectives; difficulty nodes became multi-choice. [R-0090]
- League pinnacle bosses give 3 atlas points (previously 6), not Expedition. [R-0090]
- Crisis Fragments and Origin Cradle/Spark no longer scale with tablet
  "increased Waystones found". Six special maps (Jade Isles, Sacred
  Reservoir, Derelict Mansion, Sealed Vault, Patriarch and Matriarch Halls)
  can now be failed. [R-0090]
- Azmeri spirit atlas options reworked (Dam the River, Secrets of the Azmeri
  replaces Eastern Knowledge, Sacred Sap). [R-0090]
- Ritual omens of Chaotic Rarity/Quantity/Monsters/Effectiveness are no
  longer obtainable. Amanamu's Void Omens and Abyssal Omens are chance drops
  that scale with quantity. Simulacrum splinters drop during encounters. [R-0090]
- Interludes removed; their quests disabled; EA characters in them moved to
  Kingsmarch. [R-0090]
- Tamed Silverfist, Zekoa and Quadrilla Sergeant: 15% base crit (previously
  25%), no extra crit damage. [R-0090]

## Conflicts

- None found against curated pages. R-0090 matches S-0001 on poison
  (4 s, Necrotic Poison) and on Withered (R-0001).

## Gaps

- Per-base attack speed, crit and level-requirement lines (L1600-1744) are
  not checked against data/item-bases.
- Unique-item lines (L147-583) are not diffed against D-uniques here.
