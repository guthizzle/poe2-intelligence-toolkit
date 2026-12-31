# Trade searches: how they are made, set up and stopped

Every search made for this toolkit on the official trade site is booked with one service on the owner's computer
(`tools/trade_service.py`, decision 0024). Links made by `tools/trade_link.py` send nothing and don't need it.

**The risk, first.** The game's website terms (clause 7) forbid automated software without written approval, and
the developer docs bar undocumented addresses such as the trade search (S-0551). Counting the requests makes a rate
limit lock unlikely. It doesn't make them allowed: the account could still be warned, limited or banned. So a new
installation is **off** until its owner turns visits on.

## How it works

1. A Claude session in the owner's Chrome books a **visit**: one search, or one look at the owner's own sales. The booking
   fails if the budget can't cover all of it.
2. It opens the site's normal trade page with the search filled in. The page sends its own requests, with the owner's sign-in.
3. A small Chrome extension tells the service about each one: time, kind, result and the site's own limits, never what was searched.
   It counts the owner's searches by hand the same way. It sends nothing to the site.
4. The session reads the listings the page shows and hands them to the service, which keeps them without seller or buyer names.

The ledger is one SQLite file outside Git. The computer and Chrome must be on. With the service off or the ledger missing, no
visit starts. No sign-in, cookie, seller name or buyer name is stored.

## Limits

- 200 requests in any 6 hours for all threads and runs together, and 360 with the owner's own in that browser. The owner can set
  other numbers with `limit`, for good or until a time (decision 0037); `status` shows the ones in force.
- A visit starts only if fewer than 3 were made in 10 seconds, 8 in a minute and 12 in 5 minutes. One visit at a time.
  `limit --pace` sets another number for 5 minutes, at most 36, and the one for a minute with it (two fifths, at least 8).
- The site states its own limits in every reply, separately for searching, reading listings and sales (R-0646). Visits stop at
  60% of a long one. They include the owner's searches in any browser on the same connection.
- An allowance is a purse the owner opens with `allow`: an optional lifetime cap, `--locked` until released.

What a visit costs: the page's 4 lists, the search, and one for every 10 listings. A link always opens cheapest first, so newest
first costs a second search and reading. So 20 listings cost 7, or 9 newest first, and the sales cost 5.

## What stops it

| What happened | Goes on |
|---|---|
| Rate limit or lock (429), also on a search by hand | After the time the site named, or the owner's `resume` if it named none; visits must be turned on again |
| A refused search or reading (401, 403), or a server error, during a visit | The owner's `resume`, and visits turned on again |
| A visit with no request reported, more than booked, no long limit from the site, over 60% of one, or not finished in 10 minutes | The same |

The owner can let one allowance go on by itself after a missing count: `python tools/trade_service.py self-restart <allowance>
--said "<the owner's words>"` (`--off` ends it). It covers only a visit that showed its listings, with nothing refused, whose requests or
long limits weren't reported. That visit counts as everything it booked, and the allowance waits 30 minutes. Other allowances still wait
for `resume`, and so does every other kind of stop.

A page that doesn't open is only written down and stops nothing; end that visit with `trade.read()`.

## Use it

The owner turns visits on until a stated time: `python tools/trade_service.py visits --said "<the owner's words>" --until <UTC>`;
`disable` ends them. Then, for each search, in one tab of the owner's Chrome:

1. On `http://127.0.0.1:8377/`: `await trade.open({ by: "<thread>", what: "<why>", allowance: "<id>", search: {/* one of queries.json, or { history: true } */} })`.
   It books the visit and opens the page. "too soon: wait N seconds" means wait and ask again.
2. On the trade page: run all of [tools/trade_page.js](../tools/trade_page.js) with its first line set to that search. It reads what the page
   shows and goes back to the service page.
3. There: `await trade.read()` saves it and says what it cost. If the page failed, go back by hand and call the same.

Later `python tools/trade_service.py result <visit> --out <folder>` on that computer, or `await trade.result(visit)`. `status` shows
what is used, booked and free, every stop and every request.

Never open a trade search page without a booked visit, or call the trade site from a script. Say who is asking when asked, and
never add timing meant to look human.

## Set it up (Windows, once, about five minutes)

Only when the owner has said yes to installing it.

1. `python tools/trade_service.py init --db C:\Users\<you>\poe2-trade\trade.sqlite`
   makes an empty ledger, a key and a ready copy of the extension beside it. Use a folder that isn't synced to a cloud drive.
2. Coming from the old request log: `python tools/trade_service.py carry-over <trade-requests.tsv>`.
3. In Chrome open `chrome://extensions`, turn on Developer mode, choose "Load unpacked" and pick the `trade-extension` folder.
4. Start it with Windows: press Win+R, open `shell:startup`, and make a shortcut there to
   `pythonw.exe "<checkout>\tools\trade_service.py" serve --watch`. Double-click it once to start now.
5. Open `http://127.0.0.1:8377/`: it should say visits are off.
6. `allow` each purse, then `visits`. No visit starts before this.

**Update:** run `init` again with the same `--db` (the ledger is kept), reload the extension, restart the service.
**Remove:** delete the shortcut and the extension. The ledger stays until its owner deletes it.

## Listings and sales the owner looks at (Firefox add-on)

The add-on in `tools/listing_addon` saves every item listing the trade page loads in the owner's own Firefox, straight into the saved
listings that `listings.py` and `item_value.py` price from (decision 0034). It copies replies the page received anyway: it never
searches, scrolls, clicks or refreshes, so it uses none of the site's limits and nothing of our limit. Its requests aren't in the ledger.

- One listing is saved once. A new price is added to its history, and "still there" at most once a day.
- The whole item of each new row stays in the private folder (`browsed/whole/`), never shared, to fill in what a row turns out to lack.
- Seller names are never stored, nor what was searched. The owner's own listings are left out while they are signed in.
- The owner's own sales are saved when they open their sales page: every kind of item, without buyers, in `sales/history.browsed.jsonl`.
  Item and time together make a sale, so one that a visit read too counts once in `sold.py`.
- Currency exchange offers aren't saved: the official feed covers those.
- With two game accounts, each has a Firefox profile of its own, and every sale is labelled by it: `main`, `crafting-alt`, or `unknown` when that isn't certain
  (`tools/accounts.py`, decision 0042). Both can be open at once. The add-on goes into each profile; `python tools/accounts.py` shows them.
- The refresh button of the companion app shows the owner new rows at once, read from this folder (`projects/app/README.md`, "What Firefox saved"). It only reads.
- With the toolkit's program missing or failing, the button shows "!" and listings wait in Firefox until it works again.

Set it up (Windows or Linux, once):

1. `python tools/browsed.py setup`. With `--share <address of a private Git repository>` the listings are also pushed there every five
   minutes while Firefox is open. Other machines fetch them when a price or craft job starts, if a clone of it lies beside the checkout.
2. Normal Firefox keeps only add-ons signed by Mozilla. The owner signs in at https://addons.mozilla.org/en-US/developers/addon/submit/agreement,
   accepts the agreement, picks "On your own" (not listed publicly), uploads the zip that step 1 names and downloads the signed file; opening it installs it.
   To try it without signing: `about:debugging`, This Firefox, Load Temporary Add-on. That lasts until Firefox closes.
3. Look at any trade search, then `python tools/browsed.py show`.

The same program times the owner's maps from the game's log (`tools/map_times.py`) and shares them under `trade/browsed/maps/`. It starts at the
first listing looked at after Firefox opens and runs until Firefox closes; the log keeps what was played in between, so nothing is lost.

The screen is read by a second program that has nothing to do with Firefox: with the owner's yes, `python tools/browsed.py at-sign-in on` (Windows)
starts it at every sign-in, without a window. While the game is the window in front it reads (`tools/screen_reader.py`) bone reveals (`tools/reveals.py`),
crafting rolls (`tools/rolls.py`) and boss fights (`tools/boss_kills.py`), shared under `trade/browsed/` in a folder each. After an update that changed a tool
it starts again by itself within a few minutes. `at-sign-in off` takes it back. The game must run at 16:9, in a window or borderless. Only small text rows are kept, never a picture.

For what Firefox runs, a change to `tools/browsed.py` needs only a Firefox restart. A change to the add-on needs a higher version in its manifest and signing again.
**Remove:** remove the add-on in Firefox. Saved listings stay.

## Backups and repair

The service copies the ledger to `backups/` beside it at start and daily, and keeps 14. If the file is lost or damaged,
no visit starts: stop the service, run `restore <backup>`, start it. No visit starts for 6 hours after that, because
requests made since the backup are unknown. Never start an empty ledger instead.

## What it can't do

- It can't see searches from another device or browser, such as an owner who trades in Firefox (the add-on there saves listings but counts nothing). The site's own count is the
  check on that, and it is only read with a visit's first reply.
- It can't stop someone who opens a trade page or writes their own request. `tools/check.py` refuses such code in this
  repository, and a hook (`tools/trade_paths.py`) blocks such commands where the repository's hooks are loaded.
  Claude project threads may not load them, so there the rule rests on instructions.
- It can't look at the same listings again: the page has no such view. A narrow search, cheapest first, comes closest.
- `trade_page.js` reads the page's own markup, so a redesign of the site breaks it. The tests use a pretend page.
  Until 2026-12-31 it missed the word Corrupted on some listings. `listings.py add` marks those that carry an enchantment only corruption gives;
  a saved "not corrupted" from an older search that didn't filter on it can still be wrong.
  It made 7 real visits on 2026-12-23 (4 cheapest first, 3 newest first); the first one's rows were compared with the page and matched.
