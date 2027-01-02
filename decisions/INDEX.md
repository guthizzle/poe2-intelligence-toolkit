# Decisions

`working` = in force, not explicitly confirmed by the owner. `accepted` = the owner confirmed it
([governance/review.md](../governance/review.md)). A request that led
to a decision is quoted in its Context, but is not a confirmation of the design.

| Id | File | Status | Summary |
|---|---|---|---|
| 0001 | [0001-governing-structure.md](0001-governing-structure.md) | accepted | Repository layout: raw → sorted → curated pipeline, indexed folders, sub-projects in projects/. |
| 0002 | [0002-game-version-tagging.md](0002-game-version-tagging.md) | accepted | Every research file states its game version; patches mark affected curated pages stale. |
| 0003 | [0003-path-of-building-access.md](0003-path-of-building-access.md) | accepted | PoB PoE2 data is pinned by commit and fetched sparsely into vendor/; local install paths sit in local/paths.json. |
| 0004 | [0004-lua-runtime-for-pob-skill-data.md](0004-lua-runtime-for-pob-skill-data.md) | accepted | tools/gem_catalogue.py loads PoB skill files with lupa because they are Lua code; check.py stays dependency-free. |
| 0005 | [0005-poe2db-as-unique-source.md](0005-poe2db-as-unique-source.md) | accepted | Uniques come from a dated poe2db snapshot (raw jsonl) built into data/uniques; PoB 0.5.5 uniques are the 0.5 side. |
| 0006 | [0006-item-mod-catalogue-sources.md](0006-item-mod-catalogue-sources.md) | accepted | Bases and mod pools come from RePoE/dat-export (client 1.0.0.4); spawn weights from a dated poe2db snapshot. |
| 0007 | [0007-log-web-lookups-as-gaps.md](0007-log-web-lookups-as-gaps.md) | accepted | Agents log web fetches in gaps/lookups.md; gaps looked up twice go to status.md; check.py enforces it. |
| 0008 | [0008-meta-snapshots.md](0008-meta-snapshots.md) | accepted | Dated poe.ninja builds snapshots land raw, build into data/ladder, and feed a new curated meta domain. |
| 0009 | [0009-brief-every-agent.md](0009-brief-every-agent.md) | accepted | One brief in governance/agent-brief.md; a SubagentStart hook injects it; check.py guards the hook and custom agents. |
| 0010 | [0010-build-craft-domain.md](0010-build-craft-domain.md) | accepted | Curated build-craft domain (gem jobs, supports by job, suggestion format); brief point 10 makes build threads use it. |
| 0011 | [0011-data-driven-in-game-tests.md](0011-data-driven-in-game-tests.md) | accepted | Tests follow a protocol template with controls; Claude reads logs, clipboard, OCR and frames; memory reading is out. |
| 0012 | [0012-full-juice-boss-model.md](0012-full-juice-boss-model.md) | accepted | tools/juice_boss.py models a 1.0 full-juice city map boss; every build thread scores TTK and max hit on it. |
| 0013 | [0013-weight-notable-creators.md](0013-weight-notable-creators.md) | accepted | Notable creators' characters are captured by name and outweigh raw ladder counts (tier 1 = 2,000, tier 2 = 500). |
| 0014 | [0014-build-experience-ledgers.md](0014-build-experience-ledgers.md) | accepted | ledgers/ holds verdicts, PoB-vs-game, combos, PoB deltas, upgrade prices, post-mortems, archetypes; tools/ledger.py. |
| 0015 | [0015-learned-tree-weights.md](0015-learned-tree-weights.md) | accepted | tools/tree_weights.py learns node values from every PoB run (ledgers/pob-deltas); ladder share is only a prior. |
| 0016 | [0016-automated-shopping-lists.md](0016-automated-shopping-lists.md) | accepted | tools/shopping_list.py makes a build's trade links per stage, resistances capped, with no trade searches. |
| 0017 | [0017-prices-are-dated-snapshots.md](0017-prices-are-dated-snapshots.md) | accepted | Every price is a timed row under data/prices, never overwritten; the newest is used, averages are context. |
| 0018 | [0018-pob-is-not-proof.md](0018-pob-is-not-proof.md) | accepted | PoB never proves something exists: builds must pass tools/obtainable.py, and searches use its allowed lists. |
| 0019 | [0019-rare-prices-from-saved-listings.md](0019-rare-prices-from-saved-listings.md) | accepted | Price rares from saved listings first, then one broad search per slot; one request count for all threads and browsers. |
| 0020 | [0020-listing-history-and-confidence.md](0020-listing-history-and-confidence.md) | accepted | Keep every look at a listing by its id, value rares only from strong matches, never call a missing listing sold. |
| 0021 | [0021-working-decisions-and-pr-check.md](0021-working-decisions-and-pr-check.md) | accepted | Unreviewed pages are usable if labelled, unconfirmed decisions are "working", and GitHub runs check.py on every PR. |
| 0022 | [0022-search-before-indexes.md](0022-search-before-indexes.md) | accepted | tools/find.py is the first step for any question; its index lives in memory, with no saved database or embeddings. |
| 0023 | [0023-one-tool-layer-for-agents.md](0023-one-tool-layer-for-agents.md) | accepted | Ten read-only tools with one answer format for any AI client; command line first, MCP second; files stay the source. |
| 0024 | [0024-one-door-to-the-trade-site.md](0024-one-door-to-the-trade-site.md) | working | Trade searches are visits to the site's own page, booked with one local service, counted by an extension; default off. |
| 0025 | [0025-tools-keep-the-process.md](0025-tools-keep-the-process.md) | accepted | Every tool checks its version; one start and one finish command per job; a private log; receipts anyone can re-run. |
| 0026 | [0026-rules-live-with-the-job.md](0026-rules-live-with-the-job.md) | accepted | CLAUDE.md keeps what always holds; build, craft, price and research rules moved to governance/jobs, shown by start. |
| 0027 | [0027-secrets-section.md](0027-secrets-section.md) | accepted | Secrets have a library section of their own, with one page per major patch. |
| 0028 | [0028-where-things-go.md](0028-where-things-go.md) | accepted | Git holds what helps any copy; what one copy learns, prices or builds goes to its private folder, by command. |
| 0029 | [0029-one-command-per-kind-of-data.md](0029-one-command-per-kind-of-data.md) | accepted | tools/get.py has a command for each kind of data; setup runs them all; fetch_data offers them to agents. |
| 0030 | [0030-data-in-databases.md](0030-data-in-databases.md) | accepted | Game tables are read from db/game.sqlite through tools/db.py; pages of the library, docs and code stay text. |
| 0031 | [0031-saved-records-in-a-database.md](0031-saved-records-in-a-database.md) | accepted | db/records.sqlite reads in every save of the private folder; a changed or vanished row is kept and reported. |
| 0032 | [0032-library-holds-what-changes-play.md](0032-library-holds-what-changes-play.md) | accepted | A finding goes in the library only if it changes what an agent would build, craft, price or play. |
| 0033 | [0033-rares-get-a-reasoned-estimate.md](0033-rares-get-a-reasoned-estimate.md) | accepted | A rare is priced from several factors; what is missing is named, and an agent may change one with evidence. |
| 0034 | [0034-listings-the-owner-browses.md](0034-listings-the-owner-browses.md) | working | Listings and own sales the owner sees in Firefox are saved once each, with price history and no names; it sends nothing. |
| 0035 | [0035-craft-simulator-in-the-app.md](0035-craft-simulator-in-the-app.md) | accepted | The Crafts page has a guided simulator: rules in the toolkit, odds and the owner's crafts in the private folder. |
| 0036 | [0036-one-allowance-restarts-after-a-missing-count.md](0036-one-allowance-restarts-after-a-missing-count.md) | accepted | A trusted allowance waits 30 minutes after a missing request count; every other stop waits for the owner. |
| 0037 | [0037-the-owner-sets-the-trade-limit.md](0037-the-owner-sets-the-trade-limit.md) | accepted | 200 requests in 6 hours stays the default; the owner can set another number, for good or until a time, in the ledger. |
| 0038 | [0038-agent-tools-may-save-hideouts.md](0038-agent-tools-may-save-hideouts.md) | accepted | Agents save owned decorations and hideout layouts with setters; each save is new rows in the private folder. |
| 0039 | [0039-one-waiting-path-of-building.md](0039-one-waiting-path-of-building.md) | working | On Linux the first Pob starts a PoB that waits, and each later one is a copy of it, in 0.02 seconds instead of 3 to 4. |
| 0040 | [0040-every-tool-measures-itself.md](0040-every-tool-measures-itself.md) | accepted | Each command logs time, errors and stated quality per step in a small database, without being switched on. |
| 0041 | [0041-blind-picks.md](0041-blind-picks.md) | working | Versions that trade one thing for another go to a judge who doesn't know who made which; the tool measures. |
| 0042 | [0042-two-accounts.md](0042-two-accounts.md) | accepted | A label (main, crafting-alt, unknown) on every sale and owned item, by Firefox profile; prices come from all. |
| 0043 | [0043-crafts-are-judged-by-real-sales.md](0043-crafts-are-judged-by-real-sales.md) | superseded | A craft's price counts for what the owner's sales of that base brought; without them its profit is unproven. |
| 0044 | [0044-ailments-both-ways.md](0044-ailments-both-ways.md) | working | A ticked ailment counts for the share of the boss fight it is really up; what ailments do to you only warns. |
| 0045 | [0045-try-a-route-that-is-not-on-the-list.md](0045-try-a-route-that-is-not-on-the-list.md) | superseded | Each craft job tests one new route, and no route is recommended before a retest on fresh rolls. |
| 0046 | [0046-clean-layers-everywhere.md](0046-clean-layers-everywhere.md) | accepted | Facts live in database tables, tools hold the logic, and agents get few functions named for one purpose each. |
| 0047 | [0047-crafts-are-worked-out-from-tables.md](0047-crafts-are-worked-out-from-tables.md) | accepted | A route finder invents crafts from rules, weights and prices; no craft list or note is a source. Replaces 0043 and 0045. |
| 0048 | [0048-the-way-to-a-mirror-is-played-out.md](0048-the-way-to-a-mirror-is-played-out.md) | working | money_route.py picks saved crafts per amount of money by simulation; the app's file is made from the database. |
| 0049 | [0049-builds-are-kept-in-tables.md](0049-builds-are-kept-in-tables.md) | accepted | Status, numbers, withdrawals and in-game results of every build are rows; notes and lists about builds are archived. |
| 0050 | [0050-what-the-app-shows-comes-from-tables.md](0050-what-the-app-shows-comes-from-tables.md) | accepted | Menu, tests, questions, atlas farms, wombgift searches and account settings are rows; a file is only what a page reads. |
| 0051 | [0051-receipts-say-whose-numbers.md](0051-receipts-say-whose-numbers.md) | accepted | Own sums read NUMBERS UNCHECKED, archived craft files stay shut, web visits are logged, top gear is a tool. |
| 0052 | [0052-one-relational-model.md](0052-one-relational-model.md) | accepted | A fact stands once, a link is a key SQLite checks, a list is rows; what matches nothing goes to `unmatched`. |
| 0053 | [0053-saved-items-point-at-the-games-tables.md](0053-saved-items-point-at-the-games-tables.md) | accepted | Listings, crafts, sales and gear hold a base id, each line a modifier id; key tables make the keys real. |
| 0054 | [0054-one-set-of-fight-simulations.md](0054-one-set-of-fight-simulations.md) | accepted | One engine plays every fight; hit rates, triggers and assumptions are rows; agents call named functions. |
| 0055 | [0055-every-kind-of-job-has-a-proof.md](0055-every-kind-of-job-has-a-proof.md) | working | A new job kind, tool, is proven by check.py and named tests; .build files and results without a price get receipts. |
| 0056 | [0056-one-way-to-aim-a-search.md](0056-one-way-to-aim-a-search.md) | working | Every build search obeys the same words for what to keep, ban, raise and hold, given as arguments or saved under a name. |
| 0057 | [0057-saved-records-keep-the-same-model.md](0057-saved-records-keep-the-same-model.md) | accepted | Every saved row stands whole once; all tables hang on it, and point at the game and at each other by key. |
| 0058 | [0058-listings-say-which-lines-are-valuable.md](0058-listings-say-which-lines-are-valuable.md) | accepted | Which modifiers are worth money is learned from the saved listings, never from a list written by hand. |
| 0059 | [0059-a-craft-to-keep-is-judged-by-what-finishing-one-costs.md](0059-a-craft-to-keep-is-judged-by-what-finishing-one-costs.md) | working | For gear somebody keeps, crafts are ranked by what it costs until one is finished, failures begun again. |
| 0060 | [0060-small-passives-are-judged-by-worth-per-point.md](0060-small-passives-are-judged-by-worth-per-point.md) | accepted | A small passive may stand alone in a tree when PoB says it beats the best whole cluster in reach per point. |
| 0061 | [0061-one-page-on-how-to-build.md](0061-one-page-on-how-to-build.md) | accepted | One short prompt replaces five build pages; long pages open only with a reason that is announced and filed. |
| 0062 | [0062-stages-of-20-levels-then-map-tiers.md](0062-stages-of-20-levels-then-map-tiers.md) | accepted | Levels 1-20, 20-40, 40-60, 60-80, then map tiers, full juice and super, each map stage against its own boss. |
| 0063 | [0063-a-craft-is-shown-only-after-separate-readers-pass-it.md](0063-a-craft-is-shown-only-after-separate-readers-pass-it.md) | working | A craft must fit one buyer and pass at least four separate readers before anybody is offered it. |
| 0064 | [0064-the-owners-rules-are-rows-and-one-last-reader-holds-work-against-them.md](0064-the-owners-rules-are-rows-and-one-last-reader-holds-work-against-them.md) | working | The rules of the owner are rows with their words and scope; one fresh reader holds finished work against them. |
| 0065 | [0065-memory-notes-hold-only-what-no-table-can.md](0065-memory-notes-hold-only-what-no-table-can.md) | working | Notes keep the owner's words and the running state, about 30 short ones; the agent text says each rule once. |
| 0066 | [0066-top-items-are-held-against-the-best-their-base-can-roll.md](0066-top-items-are-held-against-the-best-their-base-can-roll.md) | accepted | Mirror level comes from the best possible rolls and what buyers pay for, never from a list of bases or mods. |
| 0067 | [0067-what-pob-leaves-open-counts-at-its-worse-side.md](0067-what-pob-leaves-open-counts-at-its-worse-side.md) | working | Bonuses tied to a hit taken, a recent crit or an item's level count as the build really gets them, in every tool. |
| 0068 | [0068-every-item-gets-a-price-in-divines.md](0068-every-item-gets-a-price-in-divines.md) | accepted | No label stands in for a price; past the saved listings the price grows with how far past them the item is. |
| 0069 | [0069-own-sales-prove-a-craft-but-never-rank-it.md](0069-own-sales-prove-a-craft-but-never-rank-it.md) | accepted | A craft without own sales is ranked by the same numbers as any other, called unproven and made once or twice first. |
| 0070 | [0070-reads-around-the-storage-only-shrink.md](0070-reads-around-the-storage-only-shrink.md) | working | check.py refuses new tool functions that open data files and larger circles of imports; both lists only shrink. |
| 0071 | [0071-prompts-functions-storage.md](0071-prompts-functions-storage.md) | working | Agents get a toolkit prompt, then their job's, step by step; a rule a function can check lives in that function. |
| 0072 | [0072-a-prediction-is-held-against-what-happened-at-its-own-time.md](0072-a-prediction-is-held-against-what-happened-at-its-own-time.md) | working | Sales, fights and crafts are compared by themselves with what we said before; what keeps missing files a gap. |
| 0073 | [0073-a-big-price-change-needs-a-fresh-search-and-its-reason.md](0073-a-big-price-change-needs-a-fresh-search-and-its-reason.md) | working | advise refuses a price over a third from the last one without a search of the last 6 hours and the reason. |
| 0074 | [0074-enablers-are-tried-with-what-they-switch-on.md](0074-enablers-are-tried-with-what-they-switch-on.md) | working | A search tries what brings a state about together with what waits for it, at the state's share of a fight. |
| 0075 | [0075-reviewers-judge-the-big-things-first.md](0075-reviewers-judge-the-big-things-first.md) | working | One brief for every reviewer asks first whether it does its job; a fault named twice has its cause mended first. |
| 0076 | [0076-a-build-starts-from-its-engine-not-from-single-pieces.md](0076-a-build-starts-from-its-engine-not-from-single-pieces.md) | working | Before a search, engine.py names the stat or event to push per class; a class without its own engine isn't compared. |
| 0077 | [0077-a-build-meets-the-standing-rules-before-anyone-reads-it.md](0077-a-build-meets-the-standing-rules-before-anyone-reads-it.md) | working | A build meets the rules that hold for every build, at every stage, before a reader sees it; one rebuild per read. |
| 0078 | [0078-a-failed-review-mends-causes-and-the-next-one-waits-for-that.md](0078-a-failed-review-mends-causes-and-the-next-one-waits-for-that.md) | working | Each finding is a bug or a cause at the source; a cause holds up the next review until it is shown gone. |
| 0079 | [0079-a-very-fast-batch-counts-as-a-whole.md](0079-a-very-fast-batch-counts-as-a-whole.md) | accepted | About 40 divines for the usual batch is enough when it is very fast; items and materials fit in one inventory. |
| 0080 | [0080-a-concept-starts-from-the-limit-it-breaks.md](0080-a-concept-starts-from-the-limit-it-breaks.md) | accepted | limits.py maps what breaks cooldowns, costs, recovery and more; a build that breaks none is called ordinary. |
