---
id: items/item-value
title: What makes an item valuable (1.0)
summary: Value = demand over supply. Rares: T1-2 mods, ilvl 75+, fracture, slot mods. Uniques: enabling + scarce. Gems: lvl 20.
domain: items
game_version: 1.0.0c
confidence: likely
status: current
sources: [S-0244, S-0243, S-0253]
updated: 2026-12-23
reviewed: 2026-12-23 by Claude (separate session, not the owner)
---

## In short

An item is worth what buyers pay, so value is **demand over supply**, not
power alone. Demand comes from what builds need (the ladder wears it); supply
from how often it drops or how hard it is to craft. A rare goes from the 1
exalted floor to 50+ divine when it has **several tier-1 or tier-2 mods
(3 to 5 instead of 0 to 1) of the mods its slot is bought for**, on an item
level 75 to 82 base, usually fractured or with a desecrated or crafted top
mod. A unique is expensive when it **enables a build and is scarce**
(Mageblood, Headhunter), not when it is popular (Heart of the Well, 40% of
the ladder, 0.6 div). Prices: `data/prices/<date>/`. [S-0244]

## The value drivers

| Driver | Why it matters | Evidence (2026-12-21) |
|---|---|---|
| Demand: the mod or item is on many builds | More buyers | Movement Speed on 98% of rare boots; Spirit on 55% of rare amulets [S-0244] |
| Scarcity: top tiers are rare to roll | Fewer sellers | Bow T1 % Physical weight 25 vs 1,000 for low tiers; +3 Projectile amulet weight 100 [S-0244] |
| Item level | Top tiers need ilvl 75 to 82 (e.g. 35% Movement Speed ilvl 82) | 1-ex rares average ilvl 44-68, 50+ div ones 74-82 [S-0244] |
| Number of good mods | Each extra T1-2 mod in a wanted family multiplies value | T1-2 mods: 0.3-1.3 (1 ex) vs 2.9-5.1 (50+ div) [S-0244] |
| Locked or added mods | Fractured (locked) and desecrated/crafted mods are how top rares are made | 50+ div: 20-85% fractured, 30-85% desecrated; 1 ex: 0-10% [S-0244] |
| Open affixes, base, quality, sockets | Room to craft; the right base type; rune sockets | Top bases per slot: `data/item-bases`, base tiers in R-0043 (filter project) |
| Corruption | Locks the item; a good corruption line (Spirit, + levels, rarity) adds value, a bad one kills it | 0-25% of 50+ div rares corrupted; see crafting/corruption [S-0244] |
| Build enabling (uniques, lineage gems) | No substitute, so buyers pay any price | Mageblood 415, Atziri's Communion 188 [S-0244] |
| Supply shock and league age | Prices fall as supply builds; sinks and new builds lift them | 7-day change column in `data/prices` |

## Rares: what each slot is bought for

The mods that decide a rare's price, from ladder demand (R-0312) and 50+ div
listings (R-0313). Detail per slot with counts: items/rare-mods-by-slot.

- **Boots:** Movement Speed first (T1 35% at ilvl 82), then Life, resistances, Rarity.
- **Amulet:** Spirit, + skill levels (Melee, Projectile, Spell), Rarity, Life/ES, resistances.
- **Ring:** resistances (incl. all elemental), Rarity, Life, added attack damage, Mana.
- **Helmet / gloves / body:** Life, % and flat ES (or Armour/Evasion), resistances, Rarity (helmet, gloves), + Melee levels and added attack damage (gloves), Spirit (body).
- **Belt:** Life, Armour, resistances, Mana, charm and flask lines.
- **Attack weapons and quivers:** % and flat Physical, Attack Speed, + Attack/Melee/Projectile levels, crit; elemental added damage.
- **Caster weapons and foci:** + Spell levels, % more Spell Damage, Cast Speed, Spell crit, Gain % as Extra.
- **Sceptre:** % Spirit, allies' damage and attack speed, + Minion levels.
- **Tablets:** Rarity in Map, Monster Rarity, Effectiveness. **Waystones:** uncorrupted ones sell higher.

Resistances and Rarity are what almost every build must fill (the owner's rules:
capped resistances first, 100-150% rarity, items/item-rarity), which is why
they lead demand on every jewellery and armour slot. [S-0244, S-0243]

## Uniques, gems, currency

- **Uniques:** price ~ how badly builds need it / how many exist. Popular
  league-start uniques are cheap (huge supply). Few-listing build-enablers
  are dear: Temporalis 2,156 div (19 listed), The Last Flame relic 1,545 (14),
  Mageblood 415, Voices 365, Headhunter 360. Runemastered/Runeforged variants
  (extra Verisium implicits) sell above the plain item (The Vertex 8.5 vs
  16.8 div). Roll range matters too; poe.ninja gives one price per unique,
  so price a top roll from real listings (`python tools/trade_service.py`). [S-0244]
- **Gems:** level 20 is a cliff. Uncut Skill Gem level 20 is 3.21 div, level
  19 0.064; Spirit gem 20 is 2.79 vs 0.10. Lineage supports go from 0.003 to
  188 div by build demand. [S-0244]
- **Currency:** Perfect orbs (only roll high-level mods) cost 30-700x the base
  orb; Fracturing Orb 1.8 div because fracturing is how top rares are made.
  [S-0244]

## How prices move through a league (few items, two past leagues)

- **Popular uniques crash in week one and stay down**, even when the build is
  popular: The Vertex 13 to 0.44 div in five days in Forbidden Rites. Don't
  stockpile them; buy one to use. [S-0253]
- **Consumables with late demand rise**: Vaal Cultivation Orb was up 1.3x and
  2.5x from day 10 to day 21 in the last two leagues. [S-0253]
- **Mageblood** peaked in week one, then halved by day 30; **Temporalis** kept
  climbing for a month (Forbidden Rites only). [S-0253]
- Check an item's own history before betting on it: endpoints in R-0345.

## How to price an item

Look for a saved price first: `python tools/prices.py show "<name>"` (value, age, source) and `history` for
its average and trend. Prices typed on this page are from 21 December.

1. Find its category in `data/prices/<date>/INDEX.md` (uniques, gems,
   currency). Say the snapshot date; prices move daily.
2. For a rare: list its mods with tiers; keep the ones its slot is bought for
   (above). Search with `python tools/trade_service.py`, the only way to the
   trade site (decision 0024), for instant-buyout items with those mods at
   round minimums, adding one mod at a time; read the cheapest few. [S-0244]
3. Fewer than ~5 matches means a rare item (price by the closest weaker
   matches) or an over-tight search. A far-too-cheap listing of a popular
   item that never sells is price fixing; ignore it. [S-0244]

## Pitfalls

- Prices here are asks (instant buyout) and poe.ninja estimates, not sales.
- Trade search with a currency option only matches listings in that currency
  (a divine filter misses exalted listings).
- A perfect item nobody's build wants is worth little: check ladder demand
  (`data/ladder/<date>/`) before crafting to sell. [S-0244]
- A mod's tier depends on the base's pool: check `data/item-mods` pool files.
