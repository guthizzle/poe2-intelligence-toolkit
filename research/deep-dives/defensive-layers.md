---
title: Defensive layers that work together
summary: Which defences hold together, what each one misses, and pairs that the current builds use.
game_version: 1.0.1
confidence: likely
updated: 2026-12-30
reviewed: pending
---

**Rules** come from the library page named beside them. **Seen** is what the defences of 210 community build guides for 1.0 had in
common, read on 2026-12-30: their authors' word, not measured here.

## What each layer misses

| Layer | Stops | Misses | Library |
|---|---|---|---|
| Evasion | the whole hit, by chance: 51% at 10,000, 67% at 20,000 against level 82 | damage over time, ground, a run of bad luck | mechanics/evasion-deflection |
| Deflection | 40% of a hit, by chance: 54% at 10,000 rating | the other 60% of a slam | mechanics/evasion-deflection |
| Armour | small physical hits: 20,000 takes 67% off a 1,000 hit, 29% off a 5,000 one | big hits, damage over time, other types unless a line applies it to them | mechanics/armour |
| Block | the whole hit, by chance, spells too; cap 50% before modifiers | red-glow skills, damage over time, the stun of the blocked hit | mechanics/block |
| Energy Shield | adds a pool that refills by itself: 12.5% a second after 4 s | chaos takes double; bleeding and poison go past it; any loss restarts the wait | mechanics/energy-shield |
| Chaos Inoculation | chaos, poison and bleeding | Life is 1, so the shield is all there is | mechanics/energy-shield |
| Leech | long fights | needs something to hit; one instance at a time; ends when full unless a line says otherwise | mechanics/recovery |
| Recoup | every hit you survive | pays over 8 s, so not a burst | mechanics/recovery |
| Freeze, pin, stun | everything the enemy would do | immune bosses, damage already on the ground, a build with too little damage to cause it | mechanics/buildup-and-stun |

## Build it in this order

1. **Caps.** Fire, cold and lightning at maximum, then chaos. Overcap covers curses and exposure on you (mechanics/resistances).
2. **One avoiding layer and one shrinking layer.** Avoidance alone dies to the first hit that lands; shrinking alone dies to many.
3. **Pool for the biggest single hit** that gets through both. Read the largest hit of each type, not only effective life:
   avoidance near its cap lifts that number many times over and says nothing about a slam (mechanics/ehp).
4. **Two recoveries**, one of which works while you are being hit. Shield recharge doesn't.
5. **An answer for what hits aren't:** damage over time, stun, freeze and the like on you (`ailments.py`).

## Pairs that hold

- **Evasion with Energy Shield, each slot paying both.** Subterfuge Mask turns the helmet's shield into evasion one for one;
  Spectral Ward gives 1 shield per 12 evasion on the body armour. Seen: the most shared defence of the evasion classes, with
  Ghost Dance or leech into the shield as the recovery that works under fire.
- **Armour that also applies to elements, with block or a large leech.** Seen on Knights and the duelists: 12,000 to 22,000
  armour, over 3,000 life, leech allowed to overflow (up to 1.5 times the maximum, mechanics/recovery).
- **Chaos Inoculation with a large shield.** Seen from about 5,000 shield; earlier it is thinner than Life. Leech or gain on hit
  must reach the shield: life leech lines don't.
- **Control first, then avoidance.** Seen on most fast clears. Test it on an immune boss: what is left there is the real defence.
- **A defence that is also the damage:** a shield's armour as the base of a shield skill, block or evasion that a line turns into damage.
  The best buy when the engine reads it; no reason to choose the engine.

## Pairs that don't

- Two layers that both end when you are hit: shield recharge with a "not hit recently" bonus.
- Vaal Pact with any other life recovery. Zealot's Oath with recharge: the keystone turns it off.
- Eternal Life with anything that costs or restores Life while the shield is up.
- Mind Over Matter on a build that spends all its mana: the shield goes first, then mana, then Life, and mana recovery is halved
  (mechanics/damage-taken-order).
- Stealth, killstreak or shrine bonuses as the only layer: they are gone on a lone boss or after a death.

## Check it

`python tools/juice_boss.py ttk --pob <build.xml> --element <type>` for the largest hits on a juiced boss, `python tools/ailments.py <build.xml>`
for ailments on you, `python tools/build_numbers.py why <build.xml>` for where a number comes from.
