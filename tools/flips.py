#!/usr/bin/env python3
"""Currency Exchange flips: what to buy with chaos and sell for divines today, after gold fees.

  python tools/flips.py [--bank 50] [--count 6] [--cap 90000]
        the flips worth doing now: what to type for the buy and the sell order, margin, profit, gold, hours to fill
  python tools/flips.py --page
        the same, and writes the owner's page flips/index.html and flips/latest.json in the private folder
  python tools/flips.py replay [--days 5]
        what these rules would have made on the recorded days, checked hourly or only 18:00 to 23:59 UTC

Why it works: people dump single items for chaos, and pay more for the same item in divines. The gap is measured on
the average price of completed trades (tools/exchange_feed.py's feed), never on an hour's best single trade.
It counts at most a twentieth of the traded amount as yours. The feed is one finished hour old and shows no live offers, so
look at the live ratio before every order. Gold fees: poe2db's list, per unit received (S-0575).
Hours are kept in the private folder, raw/exchange-hours/. Stdlib only.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import re
import statistics
import sys
import time
from pathlib import Path

import exchange_feed as feed
import metrics
import paths
import prices

FEES = "https://poe2db.tw/us/Currency_Exchange"
HOUR, SHARE, SPLIT = 3600, 0.05, 4
GOLD_DIVINE, GOLD_CHAOS = 800, 160
MIN_VOLUME, MIN_MARGIN, FLOOR, TREND = 300, 0.04, 0.02, -0.06
PRICE = (0.4, 12)    # divines each: below it a sale needs big lots, above it 10 div buys nothing
middle = statistics.median


def quotes(price: float, below: float = 0.015, above: float = 0.015) -> list[tuple[int, int]]:
    """(currency, items) ratios close to the price, for up to 16 items at a time: a small lot fills for more people."""
    got = [(round(price * k), k) for k in range(1, 17)]
    return [(c, k) for c, k in got if c and math.gcd(c, k) == 1 and -below <= c / k / price - 1 <= above]


def shrink(markets: list[dict], names: dict[str, str], league: str) -> dict:
    """One hour as {item: {"c"|"d": [average, items traded, items on offer, orbs on offer]}, "": chaos in divines}."""
    out: dict = {}
    for m in markets:
        v = m["volume_traded"]
        if m["league"] != league or not all(v.values()):
            continue
        for i, orb in (tuple(m["market_pair"]), tuple(m["market_pair"])[::-1]):
            if names.get(orb) not in ("Divine Orb", "Chaos Orb") or not names.get(i) or names[i] == "Divine Orb":
                continue
            if names[i] == "Chaos Orb":
                out[""] = v[orb] / v[i]
            else:
                stock = m.get("highest_stock", {})
                out.setdefault(names[i], {})["d" if names[orb] == "Divine Orb" else "c"] = [v[orb] / v[i], v[i], stock.get(i, 0), stock.get(orb, 0)]
    return out


def load(hours: int, league: str) -> list[tuple[int, dict]]:
    """The last finished hours, oldest first. Only hours not kept yet are fetched."""
    folder = paths.private("raw", "exchange-hours")
    folder.mkdir(parents=True, exist_ok=True)
    slug, end, names, out = re.sub(r"\W+", "-", league.lower()), int(time.time()) // HOUR * HOUR, None, []
    for back in range(hours, 0, -1):
        hour = end - HOUR * back
        file = folder / f"{slug}-{hour}.json"
        try:
            got = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            names = names or {k: x.get("name", "") for k, x in feed.base_items().items()}
            got = shrink(json.loads(feed.get(feed.FEED + str(hour)))["markets"], names, league)
            if "" not in got:    # not published yet
                continue
            file.write_text(json.dumps(got, separators=(",", ":")), encoding="utf-8")
            time.sleep(0.4)
        out.append((hour, got))
    if not out:
        raise SystemExit("The exchange feed gave no hour with a chaos to divine rate: no flips can be worked out.")
    return out


def read_fees(page: str) -> dict[str, int]:
    text = html.unescape(re.sub(r"<[^>]+>", "|", re.sub(r"<script.*?</script>", "", page, flags=re.S)))
    parts = [p.strip() for p in text.split("|") if p.strip()]
    out: dict[str, int] = {}
    for name, fee in zip(parts, parts[1:]):
        if re.fullmatch(r"\d[\d,]*", fee) and not name[0].isdigit():
            out.setdefault(name, int(fee.replace(",", "")))
    return out


def fees() -> dict[str, int]:
    """Gold per unit received, read again when the saved copy is a week old."""
    file = paths.private("raw", "exchange-gold-fees.json")
    if file.exists() and time.time() - file.stat().st_mtime < 7 * 24 * HOUR:
        return json.loads(file.read_text(encoding="utf-8"))
    got = read_fees(feed.get(FEES).decode("utf-8", "replace"))
    if got.get("Divine Orb") != GOLD_DIVINE or got.get("Chaos Orb") != GOLD_CHAOS:
        raise SystemExit(f"The gold fees at {FEES} changed or can't be read (Divine {got.get('Divine Orb')}, Chaos {got.get('Chaos Orb')}): check them before trusting a flip.")
    file.write_text(json.dumps(got, ensure_ascii=False), encoding="utf-8")
    return got


def judge(name: str, seen: list[tuple[int, dict]], fee: int | None) -> dict | None:
    """One item on the last 48 hours: prices, margin and how steady it is. None when it doesn't pass."""
    rows = [(h[""], h[name]["c"], h[name]["d"]) for _, h in seen[-48:] if "" in h and len(h.get(name, {})) == 2]
    if len(rows) < 42 or fee is None or name.startswith("Uncut ") or name == "Exalted Orb":
        return None
    last = [(h[""], h[name]["c"], h[name]["d"]) for _, h in seen[-6:] if "" in h and len(h.get(name, {})) == 2]
    if len(last) < 4:
        return None
    gaps = [sell[0] / (buy[0] * rate) - 1 for rate, buy, sell in rows]
    rate, sell = last[-1][0], middle(r[2][0] for r in last)
    buy = middle(r[1][0] * r[0] for r in last) / rate    # each hour at its own rate: chaos can move a fifth in three hours
    value = min(middle(r[1][0] * r[1][1] * r[0] for r in rows), middle(r[2][0] * r[2][1] for r in rows))
    now, trend = middle(gaps[-3:]), middle(r[2][0] for r in last[-4:]) / middle(r[2][0] for r in rows[-24:]) - 1
    margin, gold = min(middle(gaps[-12:]), now, sell / (buy * rate) - 1), fee + GOLD_CHAOS * buy + GOLD_DIVINE * sell
    if not PRICE[0] <= sell <= PRICE[1] or value < MIN_VOLUME or margin < MIN_MARGIN or sorted(gaps)[len(gaps) // 5] < FLOOR or trend < TREND:
        return None
    return {"item": name, "buy": buy, "sell": sell, "rate": rate, "fee": fee, "margin": margin, "low": sorted(gaps)[len(gaps) // 5], "trend": trend,
            "gold_each": gold, "gold_per_div": gold / (margin * buy * rate), "buys": middle(r[1][1] for r in last), "sells": middle(r[2][1] for r in last),
            "ahead": middle(r[2][2] for r in last), "bids": middle(r[1][3] / r[1][0] for r in last)}


def pick(seen: list[tuple[int, dict]], fee: dict[str, int], count: int, cap: float) -> list[dict]:
    names = {n for _, h in seen[-6:] for n in h if n}
    got = [x for n in sorted(names) if (x := judge(n, seen, fee.get(n))) and x["gold_per_div"] <= cap]
    return sorted(got, key=lambda x: -min(x["margin"], 0.15))[:count]


def order(x: dict, money: float) -> dict | None:
    """The two orders to type, for about this many divines, in whole numbers; None when no simple ratio comes close to the averages."""
    most = min(int(1.2 * money / (x["buy"] * x["rate"])), int(6 * SHARE * min(x["buys"], x["sells"])))
    tries = []
    for chaos, lot in quotes(x["buy"], above=0.025):
        for divines, block in quotes(x["sell"], below=0.025):
            step = lot * block // math.gcd(lot, block)
            if n := most // step * step:
                pay, gain = n // lot * chaos, n // block * divines
                if gain <= pay * x["rate"] * (1.05 + x["margin"]):    # more than that only comes from a price spike that is passing
                    tries.append((gain - pay * x["rate"], n, pay, gain))
    if not tries:
        return None
    profit, n, pay, gain = max(tries)
    return {**x, "count": n, "pay": pay, "gain": gain, "cost": pay * x["rate"], "profit": profit, "gold": n * x["fee"] + GOLD_DIVINE * gain,
            "gold_chaos": GOLD_CHAOS * pay, "hours_buy": [n / (SHARE * x["buys"]), (x["bids"] + n) / x["buys"]], "hours_sell": [n / (SHARE * x["sells"]), (x["ahead"] + n) / x["sells"]],
            "stop": 1.02 * pay * x["rate"] / n}


def plan(seen, fee, bank: float, count: int, cap: float) -> dict:
    flips = [f for x in pick(seen, fee, 99, cap) if (f := order(x, bank / SPLIT)) and f["profit"] >= MIN_MARGIN * f["cost"]]
    flips = sorted(flips, key=lambda f: -f["profit"])[:count]
    return {"until": seen[-1][0] + HOUR, "bank": bank, "chaos": 1 / seen[-1][1][""], "flips": flips}


def clock(hours: list[float]) -> str:
    """From a twentieth of the trade being yours to standing behind every offer there is."""
    low, high = sorted(max(1, round(h)) for h in hours)
    return f"about {low} h" if low == high else f"{low} to {high} h"


def show(p: dict) -> None:
    print(f"Flips for {p['bank']:g} div, completed trades to {time.strftime('%Y-%m-%d %H:%M', time.gmtime(p['until']))} UTC (official feed); 1 div = {p['chaos']:.1f} chaos\n")
    for f in p["flips"]:
        print(f"{f['item']}: buy {f['count']} for {f['pay']} chaos, sell {f['count']} for {f['gain']} div")
        print(f"   costs {f['cost']:.1f} div, profit {f['profit']:.2f} div ({100 * f['profit'] / f['cost']:.0f}%; the averages leave {100 * f['margin']:.0f}%, and {100 * f['low']:.0f}% or more in 4 of 5 hours of the last two days)")
        print(f"   gold {f['gold']:,.0f}, plus {f['gold_chaos']:,.0f} if the chaos is bought too; buy {clock(f['hours_buy'])}, sell {clock(f['hours_sell'])}; {f['ahead']:,.0f} on offer against {f['sells']:,.0f} sold an hour; price {100 * f['trend']:+.0f}% on the day")
    if not p["flips"]:
        print("No flip passes now. Don't force one.")


def replay(seen, fee, days: int, cap: float) -> None:
    """Pick on what was known, then trade the next 24 hours. An order fills only in an hour whose average was that good."""
    for label, active in (("checked every hour", lambda h: True), ("checked 18:00 to 23:59 UTC only", lambda h: time.gmtime(h).tm_hour >= 18)):
        ends = []
        for start in range(max(48, len(seen) - 24 * days), len(seen) - 23, 4):
            total = gold = 0.0
            for x in pick(seen[:start], fee, SPLIT, cap):
                n, cash, held, bid, ask, waited, may_buy, may_sell = x["item"], 50 / SPLIT, 0, None, None, 0, 0.0, 0
                for t in range(start, start + 24):
                    hour, rows = seen[t][1], [h[n] for _, h in seen[t - 6:t] if "" in h and len(h.get(n, {})) == 2]
                    if active(seen[t][0]) and len(rows) > 3:
                        orb = [h[""] for _, h in seen[t - 6:t] if "" in h and len(h.get(n, {})) == 2]
                        buy, sell = middle(r["c"][0] * o for r, o in zip(rows, orb)) / orb[-1], (0.97 if waited > 6 else 1) * middle(r["d"][0] for r in rows)
                        bid = max((c / k for c, k in quotes(buy)), default=None)
                        ask = min((c / k for c, k in quotes(sell)), default=sell)
                        may_buy, may_sell = cash, held
                    got = hour.get(n, {})
                    if bid is None or "" not in hour:
                        continue
                    waited = waited + 1 if held else 0
                    if "d" in got and got["d"][0] >= ask and may_sell:
                        k = min(may_sell, int(got["d"][1] * SHARE))
                        held, may_sell, cash, gold = held - k, may_sell - k, cash + k * ask, gold + k * ask * GOLD_DIVINE
                    if "c" in got and got["c"][0] <= bid:
                        k = int(min(may_buy / (bid * hour[""]), got["c"][1] * SHARE))
                        held, cash, may_buy, gold = held + k, cash - k * bid * hour[""], may_buy - k * bid * hour[""], gold + k * (fee[n] + GOLD_CHAOS * bid)
                left = [h[n]["d"][0] for _, h in seen[start + 18:start + 24] if "d" in h.get(n, {})]
                total += cash + held * 0.95 * (middle(left) if left else 0) - 50 / SPLIT
            ends.append((total, gold))
        if not ends:
            print(f"{label}: too few recorded hours")
            continue
        won = sorted(e[0] for e in ends)
        print(f"{label}: middle {middle(won):+.1f} div a day on 50, worst {won[0]:+.1f}, best {won[-1]:+.1f}, gold {middle(e[1] for e in ends):,.0f} ({len(ends)} overlapping days)")


def page(p: dict) -> str:
    esc = html.escape
    cards = []
    for k, f in enumerate(p["flips"], 1):
        warn = " Its price has been falling today, so do this one last." if f["trend"] < -0.02 else ""
        cards.append(f"""<li><h3>{k}. {esc(f['item'])} <b>+{f['profit']:.1f} div</b></h3>
<div class="two"><p><span>Buy order</span>I want <strong>{f['count']}</strong> {esc(f['item'])}<br>I have <strong>{f['pay']}</strong> Chaos Orbs</p>
<p><span>Sell order</span>I want <strong>{f['gain']}</strong> Divine Orbs<br>I have <strong>{f['count']}</strong> {esc(f['item'])}</p></div>
<p class="dim">Ties up {f['cost']:.1f} div for a {100 * f['profit'] / f['cost']:.0f}% margin. Expect {clock(f['hours_buy'])} to buy and {clock(f['hours_sell'])} to sell. Gold: {f['gold'] / 1000:,.0f}k, plus {f['gold_chaos'] / 1000:,.0f}k if you buy the chaos too.</p>
<p class="dim">Skip it if the live sell ratio is under {f['stop']:.2f} div each.{warn}</p></li>""")
    body = "\n".join(cards) or "<li>Nothing passes right now. Leave your money in divines and look again later.</li>"
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Currency flips</title>
<style>
:root{{color-scheme:light dark;--bg:var(--a-bg,light-dark(#f2f2f1,#121315));--panel:var(--a-panel,light-dark(#fff,#1b1c1f));--line:var(--a-line,light-dark(#dededc,#2f3136));--ink:var(--a-ink,light-dark(#17181a,#f3f3f1));--dim:var(--a-dim,light-dark(#55585e,#a6a9af))}}
*{{box-sizing:border-box;min-width:0}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}}
main{{max-width:900px;margin:0 auto;padding:16px max(16px,2.4vw) 64px}}h1{{margin:8px 0}}h2{{font-size:21px;margin:32px 0 8px}}h3{{font-size:18px;margin:0 0 10px;display:flex;flex-wrap:wrap;gap:4px 12px;justify-content:space-between}}
.dim{{color:var(--dim);margin:8px 0 0;max-width:75ch}}.flips{{list-style:none;margin:16px 0 0;padding:0;display:grid;gap:12px}}.flips li{{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:16px}}
.two{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px}}.two p{{margin:0;border:1px solid var(--line);border-radius:8px;padding:10px 12px}}.two span{{display:block;color:var(--dim);font-size:14px}}strong{{font-size:19px;font-variant-numeric:tabular-nums}}
ol.how{{padding-left:22px;max-width:75ch}}ol.how li{{margin:6px 0}}
</style></head><body><main><h1>Currency flips</h1>
<p class="dim">For {p['bank']:g} div, about a quarter per flip. Prices to <time datetime="{time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime(p['until']))}">{time.strftime('%d %b %H:%M', time.gmtime(p['until']))} UTC</time><span id="age"></span>. 1 div is {p['chaos']:.1f} chaos.</p>
<p class="dim">Best first. Start from the top until your money is used up; the rest are spares.</p>
<ol class="flips">{body}</ol>
<h2>How to do one</h2><ol class="how">
<li>Open the Currency Exchange at Alva. Use the chaos you already have first: buying chaos is most of the gold cost.</li>
<li>Pick the item under I Want and Chaos Orb under I Have. Hover the market ratio and hold Alt to see the other offers.</li>
<li>Type the buy order. If a large offer sits just ahead of yours, pay 1 chaos more each. Ignore offers for one or two items.</li>
<li>When it fills, place the sell order straight away. Sold means divines in hand: start the next one.</li>
<li>Not sold after about 6 hours? Ask 3% less. Cancelling loses the gold you paid, so don't fiddle with small changes.</li>
<li>Before you log off, turn everything you hold into sell orders. They keep selling while you are away.</li></ol>
<h2>What can go wrong</h2><ol class="how">
<li>The price drops while you hold the item. That is why no flip gets more than about a quarter of your money.</li>
<li>These are averages of finished trades, up to a few hours old, not live offers. Check the live ratio first.</li>
<li>Gold runs out before divines do. If gold is short, do only the flips with the least gold per divine.</li></ol>
<script>(function(){{var t=document.querySelector("time"),d=new Date(t.dateTime),h=Math.round((Date.now()-d)/36e5);t.textContent=d.toLocaleString([],{{weekday:"short",hour:"2-digit",minute:"2-digit"}});document.getElementById("age").textContent=h>5?", "+h+" hours ago: ask for fresh ones first":""}})()</script>
</main></body></html>
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", nargs="?", choices=["now", "replay"], default="now")
    ap.add_argument("--bank", type=float, default=50)
    ap.add_argument("--count", type=int, default=6)
    ap.add_argument("--cap", type=float, default=90000, help="most gold per divine of profit, with the chaos bought too")
    ap.add_argument("--days", type=int, default=5)
    ap.add_argument("--league", default=prices.LEAGUE)
    ap.add_argument("--page", action="store_true")
    a = ap.parse_args()
    if a.what == "replay":
        replay(load(24 * a.days + 49, a.league), fees(), a.days, a.cap)
        return 0
    p = plan(load(49, a.league), fees(), a.bank, a.count, a.cap)
    metrics.quality(flips=len(p["flips"]), profit_div=round(sum(f["profit"] for f in p["flips"]), 2), prices_hours_old=round((time.time() - p["until"]) / 3600, 1))
    show(p)
    if a.page:
        folder = paths.private("flips")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "latest.json").write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
        (folder / "index.html").write_text(page(p), encoding="utf-8")
        print(f"wrote {folder / 'index.html'}")
    return 0


if __name__ == "__main__":
    import toolkit
    with toolkit.command():
        sys.exit(main())
