---
id: "0082"
title: A price is what sells, not the lowest ceiling
summary: A craft is priced at the share of typical asks that own sales brought, at most the third cheapest as good.
status: working
date: 2027-01-02
---

## Context

Five of seven crafts failed review on their sale price, four of them because it was far too high. The finder took the lowest of several ceilings (what a buyer could take instead) and planned with that ceiling as if it were the price. A ceiling says what an item can't bring. Where few as good were on sale, the ceiling was far up, and nothing else held the plan down. The craft's page had another rule, item_value.py a third, and old sales stood among the listings at last week's price.

## Decision

- **Price = what ones like it typically ask, times the share of that own sales of the kind brought**, each sale held against the asks of its own day (`quick_sale.share`, learned by `price_error.py`).
- A kind with fewer than two own sales counts at the middle of what the other kinds brought, every kind with one vote. Under five it is called rough. Magic throw-aways count for nothing.
- **Never more than the third cheapest ask at least as good**: of weapons, the same class, +levels at least as high, and as much damage or nearly, also the elemental damage with attacks that the site's number leaves out.
- **One rule for the finder, the craft's page and item_value.py.** The page still shows the real asks.
- **No listings like it, no price:** `craft_market.sure()` says so, and which search would give one. It also says in words how sure a price is.
- Own sales teach the share; they are no listings. They still never rank one craft above another (decision 0069): a kind never sold gets the middle, not a penalty.

## How it is measured

`python tools/price_error.py --planned` plans every rare that sold with only the listings and sales from before it, and prints how far off that was by kind. Run it before and after any change to how crafts are priced, and keep the change only if it is closer on sales it wasn't set by.

## Consequences

Crafts found before `PRICED_SINCE` are out of date. Prices are rough for kinds never sold and for a kind's first few sales, lean low for the dearest jewellery, and can't see a kind whose sales were all dumped in one evening: a sale of one is worth more than another rule.
