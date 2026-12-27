---
id: D-trade
title: Trade site lists (mods, items, filters)
summary: Official trade site mod ids, item names and filters; tools/trade_link.py turns item text into a working trade link.
game_version: 1.0.0c
rows: 9106
source: R-0332 via tools/trade_data_build.py
updated: 2026-12-21
---

> **The tables are not in Git.** `python tools/setup_toolkit.py` builds them on your machine from Path of Building
> ([governance/setup.md](../../governance/setup.md)). Counts, sources and samples on this page describe the fuller build from client data;
> a Path of Building build has slightly fewer rows, and mod weights are mostly unknown in it.

What `tools/trade_link.py` reads to make trade links. Don't write links or
stat ids by hand: the tool refuses anything the trade site doesn't know.

## Make a link

```
python tools/trade_link.py "Heart of the Well" --mod "Recover 2% of maximum Mana on Kill"
python tools/trade_link.py --category ring --rarity rare \
    --mod "18% increased Rarity of Items found" --mod "+40% to Cold Resistance" --max-price "5 divine"
```

`--help` lists the rest (one-of, must-not, base filters, league, status).
Before sending a link:

1. Put in every mod the build needs, with the lowest roll it accepts.
2. **Uniques: ask for a good roll** (owner, 2026-12-21: look for a well-rolled copy of a unique). The tool lists each rollable mod with a
   top-quarter minimum and makes no link until one is filtered.
   - Filter only the rolls the build uses. If unsure, compare low and high
     rolls in PoB (`Pob.swap`, tools/pob_headless.py).
   - Look one step past the normal maximum too: a corrupted unique can be up
     to 1.22x (crafting/corruption), and is often still cheap.
   - Corrupted gear can't be crafted further: also filter `rune_sockets=2:`
     on bows and other gear whose sockets the build fills, and `quality=20:`
     when quality matters.
   - Levelling uniques: add `lvl=:<level>`; runes in a socket can raise the
     requirement (a Widowhail was listed at level 50).
   - Heart of the Well and other random-mod uniques: name the mods, not just one.
   - Give the minimums and the cheapest price. When a better roll costs far
     more, say what the cheap and the good copy each cost.
3. Don't test the link, and don't call the trade site's search from any page or
   script (its limit is per connection). Get the link right instead:
   - ids, names and filters come from this folder (the tool refuses others);
   - each roll must exist at the item's level: `data/item-mods`, level needed is
     about 80% of the mod's item level;
   - at most three suffixes (resistances, attributes) and three prefixes;
   - leave room: a few required mods at about 70% of the best roll, the rest as
     "at least N of". Say that listing counts and prices are unknown.

## A whole build at once

`python tools/shopping_list.py <build.xml> --out <list.md>` makes a link for
every item of every stage loadout (decision 0016). Run
`python tools/pob_headless.py setup` once per container first; three stages take
about a minute. `--loadout "<title>"` picks stages. If the stages have an in-game
`.build` file, always pass it with `--timeline`: items are then listed where they
are first worn, and resistances are checked at every level instead of only at each
stage's end. Without one, `--from "<title>=<level>"` moves the level a stage's gear
must be wearable at. Attach the list it writes.

- **Mods**: only those that move the build in PoB.
- **Base and defence**: evasion, energy shield or armour like the planned item,
  weapon DPS, and the base type where the base's own mod matters.
- **Level**: the level the stage starts, except the first stage and a rare
  weapon, which use the stage's end.
- **Resistances**: spread over all rares, one or two each where possible, with
  cheap resistance runes. PoB confirms that the poorest copies the links allow,
  worn together, still cap; the list names the runes. Attributes, Spirit and
  100% rarity (maps) are kept the same way.
- **Rolls that are bad for you** ("70% reduced Recovery", "increased Cost") ask
  for the small number (`more_is_better` in tools/trade_link.py).
- **Two links per item**: a good copy, and a looser one (any roll for uniques).
- A problem (not capped, or a mod no item can have) is printed and the exit code
  is 1: change the plan, don't send it.

## How the site behaves (R-0332)

- `?q=<search JSON>` opens with the search filled in and run.
- A corruption or anoint enchantment is a separate kind: write `enchant: <text>` in `tools/trade_link.py`.
- A fractured (locked) modifier has its own id: write `fractured: <text>`. The filter `fractured_item=yes` only asks for some locked
  line, so it returns items whose locked lines are junk. `# Fractured Modifiers :: 1:1` keeps items with other locked lines out.
- `explicit.` ids also match fractured, crafted and desecrated copies of the
  mod, and equal mods on one item add up. The tool uses `explicit.` when it exists.
- "Adds # to #" mods are searched by the average of the two numbers.
- Some wordings have two ids (local and global, or two versions of a mod).
  The tool picks by item type, or accepts either id.
- "reduced" mods are searched as negative "increased" when that is how the site lists them.
- `securable` = instant buyout. `available` adds in-person trades.
- Weighted-sum searches were refused as too complex when not logged in; the tool doesn't make them.
- Weapon damage on the site is shown at 20% quality, whatever the item has (R-0586). Compare it with tooltip damage only after
  scaling the tooltip up. Runes count only once socketed.
- Limits on 2026-12-23: 600 searches and 1,000 readings in 3 hours, each with shorter limits too (R-0646). Read them from the replies, they change. For prices,
  follow "Pricing rares with few requests" below. `tools/trade_service.py` counts requests, keeps them to 200 per 6 hours, and stops on any refusal ([trade-access.md](../../governance/trade-access.md)). Never go around it.
- Search pages opened by hand count too. Read the wait from the site's message, never assume an
  hour. After a lock the 6-hour count stays nearly full: requests leave it six hours after they were made, not when the lock ends.

## Pricing rares with few requests (decision 0019)

Only when the owner has asked for prices. One request reads 10 full listings.

1. `python tools/listings.py find "<base>" --mod ... --stat ...` answers from saved listings. If they are fresh and at
   least five match, stop here. Free sites next: poe2fun.com/gearHistory
   shows inferred sales of one base per slot, free up to 5 divines; read it by hand, its terms bar bots (R-0592).
2. Write specs: **one broad search per slot** (base or category, one key mod at most, a minimum price), newest first,
   40 listings, and what the answer decides. Split by mod afterwards with `find`; never one search per mod combination.
3. `python tools/listings.py plan specs.json --out queries.json` skips what is saved.
4. Make each search as a booked visit to the trade page: `trade.open`, `tools/trade_page.js`, `trade.read`
   ([trade-access.md](../../governance/trade-access.md)). Only while the owner has visits turned on.
5. What sells: read the owner's own sales (`{ history: true }`) and save them with `tools/sold.py add`. The page can't show the same listings again.
6. `result <visit> --out <folder>` writes one file per search. The service already counted the requests.
7. Land the run raw, then save each file with `listings.py add <file> --source R-NNNN`. Adding a file twice is safe.
   Its first line says how many mods came with a tier: if none did, the site's tier field has moved; fix `tier` in tools/trade_rows.py.
8. Answer with `item_value.py <the copied item>`; `listings.py value` shows only the matches.

What `value` calls strong: same base, same mods, rolls within 10%, same fractured mods, corrupted alike. Confidence for the
median ask of the strong matches (approximate ones never count):

| Confidence | Strong matches | Middle half of the asks | Also |
|---|---|---|---|
| high | 10 or more | within 1.5x | whole item compared, prices under 24 hours old, search limits not near the asks |
| medium | 5 or more | within 2.5x | the best possible with `--mod`, where the item's other mods weren't compared |
| low | 3 or more | any | |
| no valuation | under 3 | | `item_value.py` reasons a price out from the other factors |

Checked on 23 December 2026 against 380 real listings: the 10% and three-match rules stay. Among the 220 newest listings asking
5 divine or more, the median of others with one or two of the same modifiers missed an item's own ask by about 2.2x, whether rolls
had to match within 5, 10, 15 or 25%, and the median ask of the base did no worse. No whole item had a strong match. So at that
price level a valuation needs more listings, not another tolerance. Rolled modifiers carry their tier in real replies (2,107 of
2,111; the four without are a crafted +2 to all Attack Skills). Implicits, enchants and runes don't.

Since 25 December 2026 `value` also gives an estimate from the nearest listings (`tools/price_match.py`): items reduced to damage
or defence at 20% quality, resistance, life and key lines, where a listing without the item's key lines never counts.
`python tools/listings.py backtest` measures it. On 1,511 listings asking 1 divine or more, its middle miss was 1.1x for near twins
(up to 1.0 apart) and 1.3x up to 2.5 apart when that kind of item had been searched for, but 2.4x from other searches only. So an item
worth real money gets its own search, and a broad sweep doesn't replace that. All of this is against asks, not sales.

The request count is the service's ledger: `python tools/listings.py budget`.

## Files

| File | Columns |
|---|---|
| `stats.tsv` | stat (id without its kind), text (`#` = number, `\n` = line break), kinds (explicit, rune, ...) |
| `items.tsv` | group, unique (blank for a base, gem or currency), type, variant (`legacy`) |
| `filters.json` | leagues; filters by id with group, text and options |

Look one up with `grep -i 'mana on kill' data/trade/stats.tsv`. Never load a whole file.

## How it is built and refreshed

After a patch or a new league, save the lists as the top of
`tools/trade_data_build.py` says, then update `rows` and `game_version` here.
