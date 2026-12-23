---
id: S-0043
title: Flasks and charms
summary: Flask charges from kills by power, refills, base recovery and duration, effect ends on full, charm triggers and slots.
domain: mechanics
from: [R-0008, R-0038, R-0051, R-0070, R-0071, R-0073]
game_version: 1.0.0
status: curated
---

## Claims

- Flasks recover Life or Mana, are not consumed, and need charges. Charges come from kills: Normal = half Power, Magic = Power, Rare/Unique = twice Power. (1.0.0) [R-0070]
- Monster constant `monster_base_flask_charges_percent_of_monster_power` = 50 (the half-Power base). (1.0.0) [R-0071]
- Checkpoints, Waypoints and Wells refill flasks (and charms); flasks hold charges only while in a flask slot. (1.0.0) [R-0070]
- Flask quality: 1% more Life and Mana recovery per quality. Charm quality: 1% increased duration per quality. (1.0.0) [R-0070]
- Client inventory has two flask slots (Flask 1, Flask 2). (1.0.0) [R-0071]
- Life flask bases: Lesser 50 life/3 s, 60 charges max ... Ultimate 920 life/3 s, 75 max; all use 10 charges. Mana flask bases: Lesser 50 mana/2 s ... Ultimate 310/3 s; Anemic Flask 333 mana, 50 max. All use 10 charges. (1.0.0) [R-0038, R-0071]
- Unique flask lines "Effect is not removed when Unreserved Life/Mana is Filled" (Blood of the Warrior, Opportunity, Melting Maelstrom) exist because by default a flask's effect ends when the resource is full (confirmed by the 1.0 notes, below). (1.0.0) [R-0008, R-0051]
- Lavianga's Spirits (Gargantuan Mana Flask): "This Flask cannot be Used but applies its Effect constantly", (70-80)% reduced Amount Recovered. PoB does not model the constant-effect line. (1.0.0) [R-0008, R-0071]
- Uhtred's Chalice: mana recovery from flasks can Overflow maximum Mana during effect. (1.0.0) [R-0008]
- Life flask mods include "% of Recovery applied Instantly" (20-30%) and a full-instant mod with 50% reduced amount. (1.0.0) [R-0038]
- Oasis: Cannot use Charms / 30% more Recovery from Flasks. Eternal Youth: 50% less Life Recovery from Flasks. Emergency Aid: Companions use your Life Flasks when reaching Low Life. Trarthan Ingenuity: Grenade skills require consuming 10 Mana Flask charges. (1.0.0) [R-0071]
- Quest: Goddess of Justice, 30% increased Life Recovery from Flasks or 30% increased Mana Recovery from Flasks (choice). (1.0.0) [R-0073]
- Charms are used automatically when their condition is met, need charges, gain charges equal to half the monster's Power per kill, and are refilled by Checkpoints and Wells. Glossary says max charm slots is 3 (outdated, see Conflicts). (1.0.0) [R-0070]
- Charm bases: 13 (Thawing, Staunching, Antidote, Dousing, Grounding, Stone, Silver, Ruby, Sapphire, Topaz, Amethyst, Golden, Cleansing), 40 charges max (Golden 80), 20-40 per use, 1-4 s duration; each names its trigger and buff. (1.0.0) [R-0038, R-0071]
- Charm slots come from belt implicits ("Has 1 Charm Slot" on base belts; uniques up to 3 or +2) and the Clan Relics quest (+1 or +2 slots, with 30% increased charm charges gained and/or 30% increased charm effect duration). (1.0.0) [R-0038, R-0008, R-0073]
- Ritual Blooms: Vivid +5 charges to all Charms, Primal +5 to all Mana Flasks, Wild +5 to all Life Flasks. Monster mod "Siphons Flask Charges" removes 3 flask and charm charges every 3 s within 3.6 m. (1.0.0) [R-0070]
- Flasks, charms, gems and jewels are never "Equipped" items. (1.0.0) [R-0070]

- Official 1.0 notes: "You can now have up to a maximum of 6 Charm Slots (previously 3)." (1.0.0) [R-0051]
- Official 1.0 notes confirm "the Flask effects are removed when the resource reaches Full"; flask passives that gave bonuses during flask effects now give them for a fixed duration instead. (1.0.0) [R-0051]
- 1.0 tree: Mana Flask Recovery Rate passives about 2.5x (most 25%, was 10%); Life Recovery from Flasks passives about 2x (most 20%, was 10%); flask charges-per-second passives about 2.5x (most 0.25/s, was 0.1). 23 new Mana Flask passives (Witch/Sorcerer area) and 35 new Flask passives (Huntress/Ranger area). (1.0.0) [R-0051]
- Melting Maelstrom can now have only one instance of its flask effect active at a time (previously unlimited). (1.0.0) [R-0051]

## Conflicts

- Charm slot cap: glossary says 3 [R-0070]; client inventory lists Charm 1-6 [R-0071]; official 1.0 notes say the maximum is now 6 (previously 3) [R-0051]. Resolved on the curated page in favour of 6: the glossary text is out of date.

## Gaps

- Whether a new flask use while one is active queues, replaces or stacks in 1.0 is not captured.
- Lavianga's Spirits recovery cadence (amount per what period while constant) is unknown.
