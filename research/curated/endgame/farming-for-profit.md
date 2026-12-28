---
id: endgame/farming-for-profit
title: What to farm for money in 1.0 maps
summary: Logged div per map: juiced Expedition 3.3, cheap Abyss 2.2 to 2.7, Ritual 2.4, tier 1 Breach 1.25; castle loop.
domain: endgame
game_version: 1.0.1
confidence: unverified
status: current
sources: [S-0589, S-0590, S-0591, S-0593, S-0594, S-0595, S-0596, S-0608]
updated: 2026-12-28
reviewed: pending
---

## In short

Pick a farm by the character and the bank, not by "div per hour" titles. Most characters run **cheap Abyss maps for the Abyssal
Depths**: tablets with increased chance to lead to a Depths, since omens hardly drop above ground [S-0590]. A strong one with about 90 div to stake and 100%+ item rarity runs **juiced Grand Expedition**. Add
the **castle loop** and sell the Signets [S-0589]. Reprice before advising: `python tools/exchange_feed.py now "<item>"`.

## Numbers

Net is from listed drops at the official feed's prices of 24 December 2026, after the cost of the map [S-0589] [S-0590]. Rows
marked * use the creator's own prices of 22 to 24 December [S-0591].

| Farm | Maps logged | Cost per map | Net per map | Needs |
|---|---|---|---|---|
| Juiced Grand Expedition | 67 | 1.3 div | 3.3 div | 8-modifier waystone, three Irradiated Tablets with +1 random modifier, Grass node, Doryani, 127% rarity |
| Abyss and Delirium, Amanamu | 71 | 0.19 div | 2.7 div (1.9 without Omen of Light) | two Abyss Tablets with Depths chance, one Delirium Tablet with Simulacrum Splinters |
| Abyss, Ulaman | 100 | 0.13 div | 2.6 div (1.3 without Omen of Light) | three Abyss Tablets with Depths chance; 36% item rarity was enough |
| City Abyss, Ulaman | 30 | about 1 div | 2.7 div | fast clearing in cities |
| Amanamu Abyss | 20 | 0.6 chaos | 2.2 div (1.5 without one Omen of Light) | three cheap Abyss Tablets; only their number counts in the Depths |
| Cleansed maps * [S-0608] | 60 | 0.1 div | 1.7 div, Expedition loot included | corrupted zones cleared first, Healing the Land (needs the Burning Monolith), tablets with monster rarity and rare monsters |
| Ritual, omen chance * | 50 | 0.2 div | 2.4 div (1.6 without unique drops) | one Freedom of Faith, two Ritual Tablets with omen chance, pack size on the waystone |
| Breach and 200% Delirium * | 50 | 0.5 div | 2.0 div | Wraeclast Besieged, Breach and Delirium Tablets; hard maps |
| Breach in tier 1 maps * | 43 | 0.07 div | 1.25 div | three Breach Tablets with Wombgift quantity; sells level 65 Banded and Lavish Wombgifts; no strong build |
| Ritual, Head of the King chains and cities | 10 and 6 | 0.7 and 1.1 div | 1.7 and 1.8 div | stun protection |
| Essences while climbing | 35 | 1.2 chaos | 0.4 div | nothing |

**Cleansed maps suit a build that only runs and kills**: no altar, circle or chest to stop for. The log's 0.38 Fracturing Orbs a map, about 0.55 raw Divines from the ground and 0.1 Perfect Exalted Orbs come to about 2.3 div a map net
at 28 December prices, Expedition loot left out (calculated) [S-0608]. Rare Temple Tablets with rare monsters and monster rarity were 1 chaos on 22 December and also bring beacons, so crystals fill up on the side (inference). The orb's
price moves fast: 2.6 div on 24 December, 4.3 on 28 December.

## The castle loop

1. Fight war battles on tier 15 or higher maps, burning-sword icons first: those are said always to give a Beckon Warlord, plain ones half the
   time. It reopens one story castle. Lower tiers stopped giving it in 1.0.1 [S-0589] [S-0590].
2. Clear the castles and open their vaults. 62 castles gave 60 of Sevira's Signets [S-0590]; the set of three sold for 9.1 div on 24 December [S-0589].
3. Each battle and castle costs about 3,500 Supplies, and an ordinary tier 15 map gives about 3,500, so one loop from three burning-sword
   battles needs about six other maps. From crossed swords alone it is nearer nine (about 32,000 Supplies).
   Claims near 20 div an hour spent a saved stock [S-0589].

An army of 2,000 to 4,000 Power is enough when the player kills the enemy; 20,000 is for better battle loot [S-0590]. Stay near the minimum shown, since enemy Power
follows it [S-0591]. Battles near the start run out, and new ones only
spawn around player-owned castles: go to your own faction's, whose centre opens from about 10 maps away [S-0594]. A Beckon opens a closed castle, so stop fighting
wars once all three are open; burning-sword nodes take no tablets [S-0594]. Commanders earn about 1 div per three or four maps while the player is away, at the cost of troops (claimed) [S-0590].

**The army** [S-0593]: one tester's 20 battles showed the next enemy Power at half the average of the last five armies fielded; the game's floor is 1,800. If that rule
holds, an average of 3,600 or less keeps the enemy at 1,800. **To bring a big enemy down** [S-0595], don't force the minimum: the smallest army that wins will do, since matching the enemy's Power already lowers it
fight by fight, and so does losing. Use tier 1 waystones: they lower the enemy's level, not its Power. Troop buffs aren't counted in Power, so mix buffers in. A tier 15 battle, once the army is dead, can be restarted with all troops. As Ezomyte, build towards 45 Seraphs of Blind Devotion (1,800 Power, a claimed no-loss army), then up to 90 (our inference; the
Cathedral, 41,503 Supplies): 225 Life a Power against at most 134 for the others, and stacks side by side give each other 50% more Life. Before that, Champions
or Cleavers in front with single Adventurers behind. Sieges need a siege weapon in one of the eight stacks. Counts here are for ordinary troops: Veteran ones
count 50% more Power and Elite ones 100% more, so divide the target by the Power per troop on the stack [S-0596]. A failed castle map gives no Signet on a second try.
Maps with the war Supplies icon give 10,000 to 12,000 Supplies, so two pay for a loop.

## Small extras

- Save waystones with a high waystone drop chance for boss maps: three sources say they can give a second key, such as a Head of the King [S-0590].
- Always open a Fallen Stars rumour: its Expedition map lets the player pick the reward [S-0591], such as a Perfect Flux, 25.5 div on 24 December [S-0590].
- Tablets found are income: Ritual with extra rerolls and Breach with two extra rare monsters sell best [S-0591].

## Pitfalls

- Logs are runs creators chose to publish, 6 to 100 maps long. Tell the player to log 20 maps and compare.
- Two sites still count the four Chaotic omens that 1.0 removed (endgame/ritual), which makes Ritual bosses look far too good.

## Open questions

None open. Best evidence for the return is the table above, `unverified` because of the sample sizes. To settle it for one character: 20 maps
of each farm at the same waystone modifiers, all drops exported, priced on the same feed hour.
