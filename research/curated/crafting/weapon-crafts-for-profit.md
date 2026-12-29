---
id: crafting/weapon-crafts-for-profit
title: Rare weapon crafts that sell for profit
summary: Physical quarterstaff craft step by step, caster staves and foci with two crafted mods, and every other slot scored.
domain: crafting
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0544, S-0541, S-0540, S-0265, S-0263, S-0262, S-0018, S-0598]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

The **physical quarterstaff** is still the best craft: about 4 to 5 divines profit a try on a 2 to 4 divine stake
if 30% never sell, 2 if half never do, nothing if 70% never do. The odds are calculated, and a sale is taken at 67.5% of the
ask, a judgement. **Prices move daily, so the figures here are only those saved by 23 December**: `python tools/weapon_craft.py list` and `python tools/craft_profit.py list` score every craft at the
newest saved prices (`data/prices/README.md`). [S-0541]

## The quarterstaff craft

1. Buy a **magic Dreaming Quarterstaff**, item level 77+, no attack speed, with 155%+ increased Physical
   Damage, or 135%+ if it is much cheaper. `tools/weapon_craft.py show` prints what to pay.
2. **Greater Essence of Haste**: rare, with 23-25% attack speed guaranteed.
3. **Greater Exalted Orb + Omen of Sinistral Exaltation**, twice: two random prefixes.
4. Plain **Exalted Orbs** until the suffixes are full, so every mark in step 5 keeps its side.
5. **Sanguine Iron** (Greater Forgemark) on every added *prefix* that gives no physical damage, then reforge once:
   an item with a fractured mod can't be marked again. Leave the suffixes alone. **Not Crimson Iron: it stops at item
   level 64** (crafting/desecration-and-forgemarks). About 1.5 marks a staff. [S-0541]
6. Two Greater Iron Runes, then stop. **No quality needed to list it**: the trade site already shows damage at 20%
   quality, but it counts only the runes that are in the item. [S-0544]

| Physical DPS | From 155%+ | From 135-154% | Ask, saved by 23 December |
|---|---|---|---|
| under 700 | 17% | 27% | under 1 |
| 700-799 | 21% | 29% | 3 to 5 |
| 800-859 | 30% | 22% | 10 to 12 |
| 860-899 | 10% | 6% | 30 |
| 900-949 | 7% | 6% | 40 |
| 950-999 | 6% | 5% | 30 (few listed) |
| 1,000+ | 9% | 5% | 65 |

Current asks: `python tools/prices.py show "quarterstaff pdps"`.

**Bankroll (same prices; rerun `tools/weapon_craft.py batch`):** 5 tries from 135%+ cost 11 divines and average
+20 / +12 / +3 if 70 / 50 / 30% sell (22 / 39 / 63% chance of a loss). 8 from 155%+ and 7 from 135%+ cost 45 and average
+67 / +35 / +2 (5 / 21 / 53%). About 40% of the income is the few staves at 950+.

**Selling is slow.** One of 93 forged 800+ staves left the site in 47 minutes, and none of 33 at 950+ in
18. Price at the bottom of the band, and don't start a second batch until half the first has sold. [S-0540]

**Few people use one.** Only 1,206 ladder characters wear a rare quarterstaff and 227 a Dreaming one, against 93 listed at 800+.
Make one batch of about 5, and wait for sales before the next. [S-0544]

## How many people could buy it

Ladder characters wearing a rare one, 20 December (`python tools/wearers.py`; both list tools print it as `worn`): [S-0544]

| Base | Wearers | All of its kind | Best craft here at 70% sold |
|---|---|---|---|
| Greatsword, Holy or Balanced Longsword | 22,154 | 25,068 | +0.2 to +0.4 on 1.8, with + attack levels |
| Paralysing or Voltaic (lightning) Staff | 882 | 10,314 | loses 1.1 on 14.7 |
| Warmonger or Obliterator Bow | 9,798 | 13,586 | the routes tried lose, + attack levels too |
| Siege, Desolate or Extravagant Crossbow | 4,659 | 8,838 | about 0 (physical) |
| Sacred Focus | 1,240 | 6,334 | even on 3.2 |
| Trarthan Cannon | 353 | 8,838 | don't buy more |
| Dreaming Quarterstaff | 227 | 1,206 | +4.6 on 3.7 from 155%+, +4.2 on 2.1 from 135%+ |

**Greatsword with +3 attack levels**: from 135-154%, staff steps 2 to 4, one Sanguine Iron only if exactly one added prefix is
junk. If it reaches about 700 physical DPS, add Astrid's Creativity, Omen of Dextral Crystallisation and Perfect Essence of
Battle (2.4). Most tries lose their stake; 7% end at 20 divines or more. Weights are borrowed, so test 10 first. [S-0544]

## Trarthan Cannons already owned

Don't buy more: 3,945 characters wear Redemption, the unique on this base at about 0.07 divines. From 155-169% physical:
Greater Essence of Abrasion, one sinistral Greater Exalt, one Exalted Orb, then a Preserved Jawbone revealed at the Well of Souls
(take attack speed first). With 11%+ attack speed, one Sanguine Iron on a junk prefix, last. Then read average physical damage
times attacks per second in the tooltip, before quality and runes. 520 finishes at 700 physical DPS, 570 at 760, 605 at 800.
Below 520, finish only with a good suffix (extra grenade projectiles or cooldown uses, +3 projectile levels, ailment
magnitude); price-check a 51+ fire or 100%+ elemental attack damage prefix; dump the rest. [S-0544]

## Other crafts

Profit a try when results sell at 67.5% of the ask, at the prices saved by 23 December. The staff and focus rows used to be
worked out at 90%, beside 67.5% for the weapons. None of these uses basic Forgemarks:

| Craft | Stake | All sell | 70% sell | 50% sell |
|---|---|---|---|---|
| Lightning caster staff, two crafted mods (below) | 14.7 | +4.7 | -1.1 | -5.0 |
| Sacred Focus, two crafted mods (below) | 3.2 | +1.3 | 0.0 | -0.9 |
| Spear: staff steps 2 to 4 | 0.3 | +0.7 | +0.4 | +0.2 |
| Two-handed sword from 135-154%, staff steps 2 to 4 (weights borrowed from maces) | 1.2 | +0.8 | +0.2 | -0.2 |
| Talisman, mace, bow, focus with cast speed only | 0.3 to 3.6 | +0.1 to -1.2 | loses | loses |

[S-0541]

**Lightning caster staff**: magic, item level 81+, +5 lightning spell levels and 70%+ spell crit (about 12 divines, only 14 listed).
Greater Essence of Sorcery, one sinistral Greater Exalt for 43%+ of damage as extra, two Exalts, Sanguine Iron on the
added prefix if it missed, then Astrid's Creativity and a Transcendent Alloy (no omen: the suffixes are full). Crit
survives 2 times in 3. 41% of tries make the full staff (asks from 60). [S-0541]

**Sacred Focus**: magic with +1 all spell levels (about 1 divine). Greater Essence of Seeking, two sinistral Greater Exalts for
energy shield, two Exalts, Incurable Hide on junk prefixes. Under 200 energy shield, stop. Otherwise the same three
finishing steps. 24% of tries make 250+ with crit (asks from 25). [S-0541]

Swords, axes, claws and flails have no published weights [S-0265]; daggers have had them since 2026-12-23 [S-0018]. Skip the **Infernal Crossbow**: part of its
base damage is fire, so its physical DPS stays low whatever `data/item-bases` says. [S-0540]

## What loses money or can't work

- **Basic Forgemarks on endgame bases**: they stop at item level 64. [S-0541]
- **Adding +3 attack levels to a finished staff** with Astrid's Creativity, a Perfect Essence of Battle and Dextral
  Crystallisation: it works, but loses the attack speed 1 time in 3 and the rune's socket for good, about 5% damage [S-0598]. It only breaks
  even, except on staves of about 1,050 total damage or more. [S-0541]
- **Two extra damage prefixes on a cheap caster staff**: 1 in 10, not enough at the cheapest asks. [S-0541]
- **Perfect Exalts, Ancient Jawbones and Perfect Forgemarks** on the quarterstaff: each adds less than it costs.
- **A desecrated prefix** (Jawbone + Omen of Sinistral Necromancy): the omen costs far more than a second exalt and a
  Forgemark, for the same result. [S-0265]
- **Energy shield body armours and unfinished caster staves**: thousands are listed for pennies. [S-0265]
- **Three good mods on rings, belts, quivers, sceptres, helmets, boots or Sapphires**: such copies ask 1 to 2
  divines or less, thousands at a time. Better copies are unproven, not ruled out: crafting/other-slots-for-profit. [S-0540]
- **Rolling white bases for one top mod** makes about 2 divines per 100 bases, and the clicks are the limit.

## Bigger bankrolls

Nothing uses 300 or 1,000 divines at once; the number of buyers is the limit. Spread a bigger stake over staves
(5 at a time) and lightning caster staves (one at a time); both have few buyers. [S-0544]

## Pitfalls

- Mod groups: only one "+N to Level of Skills" mod, one attack speed mod and one "% increased Physical
  Damage" mod per item, desecrated versions included (accuracy hybrid is a separate group).
- One-handers have one rune socket, two-handers and bows two. The trade site's physical DPS counts runes and
  assumes 20% quality.

## Open questions

None open. At the Well of Souls one of three options is always a bone-only line and each other one in about 9% of cases
(crafting/desecration-and-forgemarks); the tool uses that since 2026-12-29, almost the same as the 35% for every option before. It matters only to crafts
that reveal a jawbone (the Cannons above); the quarterstaff doesn't. The first real batch checks the quarterstaff's odds.
