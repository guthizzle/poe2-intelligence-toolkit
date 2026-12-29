---
id: D-prices
title: Dated price snapshots (poe.ninja, trade site, sales)
summary: Dated prices of currency, gems, uniques, craft bases, finished rares and tablets, never overwritten; compare and average them.
game_version: 1.0.0c
rows: 13171
source: R-0311, R-0344, R-0370, R-0640, R-0655 (poe.ninja), R-0372, R-0373, R-0385, R-0565, R-0578, R-0580, R-0587, R-0588 (trade site, sales), R-0392 (backfill)
updated: 2026-12-23
---

What things cost at a given moment. A price is never changed or deleted: a new one is a new row or a
new folder. For *why* things cost what they do, read `research/curated/items/item-value.md`.

**The newest price is the one to buy, sell and score with. Averages are only context** (owner, 2026-12-22):
they show the usual price and whether today's is unusual. Never mix leagues: every tool uses only the prices of the newest
league in `LEAGUE_STARTS` (`tools/prices.py`). `POE2_LEAGUE="<name>"` before a command reads another league's.

## Use it

| You want | Run |
|---|---|
| What a rare is worth, and how sure that is | `python tools/listings.py value --item item.txt` (text copied in game), or `value "<base>" --mod "..."` |
| Repriced and disappeared rares, estimated movement | `python tools/listings.py trends "<base>"`, `turnover "<search>"` |
| A price now, with its age and source | `python tools/prices.py show "sinistral necromancy"` |
| The same at an earlier moment | add `--as-of 2026-12-22T04:00` |
| Its dated prices, recent average, trend, and whether it is unusual | `python tools/prices.py history "Fracturing Orb"` |
| What moved between two moments, and which crafts changed rank | `python tools/prices.py diff 2026-12-21 2026-12-22T14:40` |
| Which prices behind the scored crafts are too old | `python tools/prices.py age` |
| A category, most valuable first | `<snapshot>/<category>.md` (list in `<snapshot>/INDEX.md`) |
| Unique roll ranges as poe.ninja lists them | `grep '"name": "<Name>"' <captures>/<date>_poeninja-economy.jsonl` |

**Pages and craft files name a price, they don't type it in.** A craft file holds
`"price": "omens/Omen of Whittling"`; a page names the command that prints it. Quoting one in a reply:
say when it was taken.

## What a price covers

Every price shown carries one of three labels, worked out from its key when it is read, so no saved row changes:

- **exact**: every copy is the same thing: currency, runes, a normal base at one item level, a unique whose only roll is named.
- **any roll**: the cheapest copy of a unique or tablet, whatever it rolled. Never quote it for a copy with good rolls.
- **wide**: a search many different items meet. It is the price of the cheapest of them, not of any one item.

## Age limits

Old after **12 hours** (refresh before quoting), too old after **24** (don't act on it). From
`prices.py moves` on 21 and 22 December: in 12 hours half of the traded items moved 10% or more and one
in ten 25% or more; in 26 hours 14% and 37%. The Mirror rose from 1,313 to 1,952 divines in three days
and chaos moved 11% in 14 hours. Rerun `moves` as the league slows down and change the limits in the tool.

A price 30% or more from its recent average is flagged as unusual only where trade is active: 100 divines or 1,000 copies
traded, or 20 listed. Between the first four snapshots one busy item in ten moved that much, but a third of the thin ones:
those say **thin market** instead (`BUSY` in `tools/prices.py`).

## Where they are

In your private folder's `prices/` (`tools/paths.py`), never in Git: a fresh copy has none until you capture some. Pages here write
that folder as `data/prices`. One folder per snapshot (`2026-12-22/`, `2026-12-22T1440/`), `<day>/trade.tsv` and `listings.tsv`,
`backfill/` with daily averages from poe.ninja's own history, and `captures/`.

## Formats

`<snapshot>/prices.tsv` (poe.ninja): page, name, base, variant, corrupted, divine, listings,
volume_divine, change_7d_pct. Key: `<page>/<name>`; a unique with several rows uses the cheapest.

`<day>/trade.tsv` (trade site, sales, tablets):

| Column | Meaning |
|---|---|
| time | UTC, `2026-12-22T17:10Z` |
| key | the search in words, item first, same wording every time: `Irradiated Tablet rare, 10 uses, random modifier` |
| status | `listed` (asks), `sold`, or `estimate` (note says from what) |
| asks | raw prices, cheapest first: `10c 11c 1d 300e`. Not converted: the tool uses that moment's rates |
| listed, sample | the site's total (10000 is its cap), and how many were read |
| league, source, note | league name, raw id, anything else. No seller or buyer names |

`<day>/listings.tsv` (single rare listings, read with `python tools/listings.py find`, decision 0019): state (`listed`,
later `gone` or `still`), time, search, id, price as listed, listed (when the seller put it up), base, ilvl, stats, mods,
league, source. One row per look at a listing, kept forever like the other rows; no seller names (decision 0020).

- **id** is the full listing id and the only thing that makes two rows one listing. Items that look the same are not merged.
- A `still` row holds the price at that look. Its item columns are blank unless the item itself changed.
- `gone` means it was not on the site at that look: sold, taken down, moved or relisted, nobody can tell. Never write "sold".
- **stats**: `es= ev= ar= pdps= edps= sockets= quality= corrupted=` (0 or 1), `sanctified=1` on those that are (not known for what a visit saved before 2026-12-29), and the search's own limits: `floor=` and
  `cap=` (divines) and `cheapest=1`, because they decide which prices could be seen.
- **mods**: ` | ` between mods, ` / ` between the lines of one mod. In front: `F:` fractured, `D:` desecrated, `C:` crafted,
  `I:` implicit, `E:` enchant, `R:` rune. Behind: the site's tier, `{P1}` (best prefix) or `{S2}`, when it gives one.

`own.tsv` (`python tools/prices.py own`): asks and listing ids that are the seller's own. The rows they mark stay as saved,
but no price, count or valuation uses them: what you ask is no evidence of what others pay.

A listed price is the **2nd cheapest** ask unless a craft says otherwise, because the cheapest is often bait.
`tools/check.py` rejects bad rows.

## Add new prices

- **All that need no trade search**: `python tools/prices_refresh.py` captures poe.ninja, builds the snapshot, adds the
  official exchange's sales and reads them back.
- **poe.ninja** (currency, gems, uniques; works from the container): `python tools/prices_capture.py`
  (`--suffix b` for a second one that day), then `python tools/prices_build.py <jsonl>`. A second capture gets its own folder.
- **Trade site**: write the rows to a file, `python tools/prices.py add <file>`.
- **Earlier days**: `python tools/prices_backfill.py capture`, then `build`.
- poe.ninja rows with 1 to 5 listings are noisy.
