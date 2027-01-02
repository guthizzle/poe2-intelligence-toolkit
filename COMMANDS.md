# What agents can call

Everything the toolkit offers, one line each. `python tools/check.py` fails when a command is missing from this page.
For how to run one: `python tools/<name> --help`. Longer descriptions: [tools/INDEX.md](tools/INDEX.md).

## Ask a question

Quick lookups that change nothing in your builds. Run as `python tools/ask.py <name>`; AI apps can also call them directly.

- `get_item`: what an item, gem, unique, rune or currency does, and its latest saved price
- `get_item_mods`: which modifiers an item base can roll, and the odds
- `get_wombgift_rates`: what a wombgift costs and what comes out of it, with how sure each number is
- `get_wombgift_tree`: every Genesis Tree node of a gift, what it does and what it is linked to
- `get_atlas_tree`: every node of an atlas tree, its options and what opens it
- `filter_uniques`: uniques by slot, level, mechanic or wording
- `get_mechanics`: how a game mechanic works
- `get_item_value`: what a rare is worth, with every factor behind the price
- `get_top_player_gear`: what creators and top ladder players wear in a slot, with the rolls
- `get_crafts`: which crafts make money with the divines you have, and the steps of one
- `get_asking_prices`: what listings of a base with the modifiers you name ask now
- `get_craft_asking_prices`: what listings like a craft's finished items ask now
- `get_exchange_prices`: what currency and materials sold for in the last hours, many at once
- `get_exchange_moves`: which materials rose and fell against the market, and how much each kind traded
- `get_modifier_values`: what each modifier on a base is worth, or each combination of them
- `get_base_values`: which bases with the modifiers you name ask the most
- `get_listing_turnover`: how many of a search's cheapest listings were gone when it ran again
- `get_own_listing_values`: each item you have for sale beside our estimate and what your like ones sold for
- `get_tier_values`: what every tier of one modifier asks on a base or a kind of item, and which tiers nobody lists
- `get_source_values`: every modifier the Genesis Tree, an essence, a bone or a rune gives, with its affix name for a loot filter and what items with it ask
- `get_market_history`: what something costs now and cost before
- `get_build`: what is in one of your builds, with its numbers
- `simulate_fight`: average damage over a boss fight, with the triggers, explosions, afterimages, bleeds and poison Path of Building can't count
- `simulate_pack_clear`: how fast a build clears a screen of packs, and what kills them
- `simulate_mana`: whether mana, and life where skills cost life, last that fight
- `simulate_charges`: whether a build makes enough charges for what spends them
- `get_fight_rules`: the hit rates and assumptions those three use, and where each comes from
- `get_jewel_reach`: which passives a radius jewel reaches in every socket of a build's tree, and what they cost in points
- `get_build_stages`: the stages every build is made in, and the passive points and resistance penalty at a level
- `get_small_passive_worth`: whether small passives on their own beat whole clusters for a build, per point
- `get_respec_order`: the order to give passives back and take new ones, so worn gear keeps its attributes
- `make_poc_gear`: gear that could exist, made for a build that has to be proven
- `get_owned_better`: gear you own that clearly beats what a loadout wears
- `get_stonefist_gloves`: what glove modifiers become on a Martial Artist with Way of the Stonefist
- `get_fight_plan`, `save_fight_plan`: look up or save what you press in a boss fight with a build
- `get_verdicts`: what you said about past builds and ideas
- `get_test_results`: what in-game tests showed, and where Path of Building is wrong
- `search_knowledge`: search everything the toolkit knows
- `read_source`: open one of those search results
- `get_decorations`, `save_decorations`: look up hideout decorations, and save which ones you have
- `get_hideout`, `save_hideout`, `set_hideout_piece`: read, save or change a hideout layout
- `get_search_aims`, `save_search_aims`: read or save what every build search must keep and aim for
- `check_hideout`, `make_hideout_file`: check a layout, and write the file you import
- `fetch_data`: download missing game data or fresh prices

## Every job

- `task.py`: starts a job with what is already known (`--blind` keeps back how others play the skill), and checks it at the end; `prompt <kind>` shows what an agent is told; also shows where the hours of all jobs went, and `times --split` every minute of one build
- `shared_records.py`: brings your rules, minimums, verdicts and builds to another copy of the toolkit, such as one on a second account
- `find.py`: searches the library, tests, past builds and decisions
- `ledger.py`: your verdicts, tried combinations (`tricks "Cyclone Invoker"`: those that fit a build, also from videos) and known Path of Building mistakes
- `owner_rules.py`: the rules you gave, in your own words, with the date, what they are for and what checks them
- `last_read.py`: one fresh reader looks at a finished build or craft the way you will see it: whether it is worth making first, then causes, small slips last. It waits until the rules that hold for every build are met at every stage, and every thing you named has an answer
- `review_causes.py`: what failed reviews found, over all builds, crafts, pages and the recorder; a cause that isn't fixed at its source holds up the next review
- `fair_compare.py`: two builds, or one skill on two classes, side by side; it refuses the pair when one had more gear, jewels, points or searching than the other
- `effort_review.py`: for as long as the build process is being mended, a fresh reader weighs the time a finished build took against what it gained, and says what to keep, speed up, change or drop
- `text_numbers.py`: whether a build's notes, reply and gem labels tell the numbers the build really has
- `message_check.py`: checks the words of a reply: pictures for tree advice, no act names, whole prices, no words of our own checks
- `metrics.py`: which steps of the tools are slow or fail, and what a change to a tool did
- `notes_check.py`: whether the agents' notes stay short and hold no old results
- `gaps.py`: reports a tool that fell short, or data that had to come from the web
- `deep_dive.py`: a long explanation of one concept for an agent that is stuck; it must tell you why it opened one

## Make a build

- `build_stages.py`: the stages of a build, from levels 1-20 to super investment, and what a character has at a level
- `quick_build.py`: one endgame build, from idea to finished files
- `make_build.py`: a build with several stages, from a short plan
- `whats_left.py`: what a build still needs before it is finished, in order
- `skill_brief.py`: one page of facts about a skill, with the states its tags lead to
- `skill_test.py`: a two-minute look at how strong a skill could be, its best enabler included, at endgame or at any level
- `mechanic.py`: everything in the game that gives, uses or scales a mechanic
- `limits.py`: the limits every character lives under, everything in the game that breaks one, and which skills that sets free: where a build idea starts
- `engine.py`: what a skill makes a lot of, what pays for that, and which one stat to push to extremes on each class
- `engine_pieces.py`: tries every piece of such an engine on a build, alone and together, and says which pieces Path of Building can't count
- `event_pairs.py`: what makes something happen often, beside what goes off each time it happens
- `ingame_build.py`: the in-game planner file, also with the whole finished build shown from a level you name
- `shopping_list.py`: trade links for every item in a build
- `set_price.py`: what everything a build wears costs, piece by piece
- `builds.py`: every build made here: its status, its numbers and if they still hold, and what happened in game
- `build_view.py`: one build as a phone page
- `build_data.py`: fills the builds page of the owner's app from the build files
- `tree_art.py`: fetches the game's passive tree art and packs it for the builds page
- `characters.py`: lists your own characters and fetches any of them as a build file
- `owned.py`: the gear you already own, so builds count it as free
- `share_code.py`: turns a Path of Building code into a file, and back

## Improve a build

- `upgrades.py`: what to buy or change next, the best set for a budget, or the order to get a finished build
- `listed_set.py`: the saved trade listings that do most worn together, for a budget
- `packages.py`: uniques, passives, modifiers, runes and skills that only pay together with others, such as Constricting Command with everything that needs you Surrounded
- `spirit_setups.py`: which auras and curses fit your Spirit, and the cheapest way to get more
- `make_gear.py`: gear that could exist, made for an idea that has to be proven
- `gear_search.py`: the best gear for all slots together, also for a set amount of divines or for levelling
- `owned_set.py`: the best set made of gear you already own, before anything is bought
- `gear_tune.py`: improves the gear a build already wears, towards a goal and limits you choose
- `tree_weights.py`: the best passive tree, also for every stage with passives kept only until a level, and the best supports
- `tree_sets.py`: separate passives for two weapon sets, such as one for maps and one for bosses; it can start from the tree your character has
- `aims.py`: what every search must keep, never take and aim for, saved under a name
- `respec_order.py`: the order to give passives back and take new ones, so worn gear keeps its attributes at every step
- `res_runes.py`: which resistance runes your best gear really needs, and the smallest change that frees the others for Iron Runes
- `owned_better.py`: gear you own that clearly beats what a loadout wears
- `stonefist.py`: what gloves turn into on a Martial Artist, and what the build does with them
- `unique_jewels.py`: every unique jewel on a build, with the lines that do most, in a jewel's place or a new socket, and whether such a copy is for sale
- `time_lost.py`: Time-Lost jewels on a build: the best sockets, sizes and modifiers, or one real jewel tried in every socket
- `small_passives.py`: what small passives give on their own per point, beside the best whole clusters
- `tree_path.py`: how many points a tree change costs, and what a radius jewel reaches in every socket; without a build also the notables and small passives around every socket or keystone, for anybody or an Oracle
- `tree_picture.py`: draws a tree, or all stages of a build in one picture, each in its own colour
- `try_out.py`: compares your own ideas side by side, or makes one change (another base, a support) in every loadout
- `mana_fix.py`: fixes a build that runs out of mana
- `build_settings.py`: shows or changes a build's Path of Building settings

## Judge a build

- `idea_score.py`: how well each of an idea's ten answers works, 0 to 3, weakest first, and which questions foretold a pass
- `fail_fast.py`: whether a first draft can become a build at all, cheapest checks first
- `build_check.py`: the full check for faults
- `uptimes.py`: what the damage counts all the time, how long each part is really up on a boss, and the damage with that counted
- `juice_boss.py`: how fast it kills a fully juiced boss, and whether it survives
- `fights.py`: plays a boss fight hit by hit for what Path of Building can't count, such as triggers, afterimages, bleeds, buffs that build up, skills kept up several at a time, poison and explosions, and gives the average damage
- `pack_clear.py`: how fast a build clears a screen of packs, and what a spread or explosion on kill would add
- `mana_fight.py`: whether mana lasts a whole boss fight
- `charge_budget.py`: whether it makes enough charges
- `ailments.py`: how often it really shocks, freezes, ignites or bleeds a boss, and what those do to you
- `fight_average.py`: average damage over a fight instead of the peak
- `map_speed.py`: how fast it travels
- `map_times.py`: how long each of your maps took, with deaths, read from the game's log; catches up by itself whenever you look at trade in Firefox
- `reveals.py`: writes down the three choices of every bone you reveal, by looking at the screen, and shows how often each line comes; runs by itself once `browsed.py at-sign-in on` was given
- `boss_kills.py`: shows the real damage you did to each boss, read off the screen while you play, and how far it is from Path of Building
- `outcomes.py`: what we told you beside what really happened: damage against your boss fights, prices against your sales, crafts, in-game tests, and what nobody has tested yet
- `rolls.py`: counts what your own orbs landed and compares it with the community weights; rolls write themselves down while you craft, once `browsed.py at-sign-in on` was given
- `crafts.py`: shows your real crafts step by step, from buying the base to selling the item, with time, cost, profit and what we had said; it puts them together by itself from what the screen reader saved
- `situations.py`: damage and life standing still, moving and from 5 metres away
- `blind_pick.py`: lets somebody pick between versions without knowing who made which, and counts who wins
- `build_feel.py`: how many buttons it presses while mapping
- `build_numbers.py`: where a number comes from, why two builds differ, or a table of the numbers you choose
- `obtainable.py`: whether everything in it, or one named thing, exists in 1.0
- `affix_check.py`: whether its rare items are possible
- `support_check.py`: whether its supports work with their skills
- `gem_fit.py`: whether its weapons can use its gems
- `levelling_tree.py`: whether each levelling tree only adds to the last
- `build_place.py`: where a build's files go, which build a Live import belongs to, and which files lie in the wrong folder
- `build_order_check.py`: whether the campaign passives connect in order

## Craft

- `craft.py`: finds new ways to craft an item, or the way to a finished item you name (to sell, or what it costs until you have one to keep), ranks them, shows each step with what to do after a miss, adds up one shopping list for several, says what to do with an item you have, whether locking (fracturing) one of its lines is worth it, and what a Vaal Orb would make of it It offers only crafts that separate readers passed, and gives trade links to price what a craft ends as.
- `craft_starts.py`: writes the trade searches that show which half-finished items can be bought today, so that a craft doesn't start from one that sold days ago.
- `craft_targets.py`: finds, on every base alike, which finished items ask far more than items that are nearly the same, so that the search for a craft starts from the market and not from somebody's idea.
- `money_route.py`: the way from nothing to a mirror: which saved crafts to make at which amount of money, and how many days it takes
- `mods.py`: what a base can roll, with tiers and odds
- `craft_rules.py`: whether a craft is possible at all, what clears a missed bone reveal, and what a lord omen is sure to offer
- `craft_sim.py`: the data the craft finder works with: what every base can roll, the odds and what materials cost
- `craft_desk.py`: the Crafts page beside a pretend game, for a reader who only uses it
- `craft_follow.py`: goes through every item and every reveal a craft's page can lead to, and tells where the page is wrong
- `craft_weapon.py`: works out the next step and the price of a weapon you are crafting, from its own lines
- `craft_page.py`: puts the saved crafts into your app again; finding a craft does it by itself
- `wearers.py`: how many players wear a base
- `top_gear.py`: what creators and top ladder players wear in a slot, line by line, and how few of each are for sale

## Prices and trade

- `prices.py`: every saved price, with its date
- `prices_refresh.py`: today's prices in one go
- `exchange_feed.py`: what currency and materials really sold for, day by day too, and what rose or fell against the market
- `flips.py`: currency to buy with chaos and sell for divines right now, with the orders to type
- `item_value.py`: what a rare is worth, with every factor behind the price; you can change one
- `listings.py`: the saved trade listings of rares, and how many of the cheapest were gone when a search ran again
- `asking_prices.py`: what listings of one base or a whole slot with these modifiers ask, beside your own sales, or of what a craft makes
- `market_report.py`: what modifiers, each of their tiers, combinations of them and bases with them are worth, from listings and your own sales, and every modifier of the Genesis Tree, essences and the like with its affix name
- `browsed.py`: saves every trade listing you look at in Firefox, and your own sales when you open your sales page; `at-sign-in on` lets Windows start the screen reading, which has nothing to do with Firefox
- `accounts.py`: which of your accounts a sale or a piece of gear belongs to
- `my_listings.py`: what you have for sale, each ask beside our estimate and your own like sales, and the listings on your craft planner page
- `owner_questions.py`: the questions waiting for you on your app's Questions tab, your answers, and what they changed
- `owner_tests.py`: the in-game tests waiting for you on the same tab, and their results
- `app_menu.py`: the pages on your app's menu: add one, change it, or put it away
- `sold.py`: what your rares really sold for
- `money.py`: how far you are from a mirror, and what sells fast, for your app's Money tab
- `price_page.py`: packs the newest prices for your app's Price check tab, where you paste an item to see what it's worth
- `price_error.py`: how far off our prices are for each modifier and kind of item, measured on what you sold and what stayed unsold; `--planned`: what crafts would have been planned at for each rare you sold
- `atlas_trees.py`: which atlas points to take first for each farm, and the data behind the Atlas tab
- `decorations.py`: every hideout decoration, which ones you have and how big they are
- `hideout.py`: your hideout layouts: change a piece, check that nothing clips, draw it in 3D, write the file you import
- `campaign_kit.py`: lays out your stash tab for a levelling run, for your app's Campaign tab
- `loot_filter.py`: one loot filter for a build from level 1 to your own endgame filter: big weapon jumps lit up, outgrown things hidden. It also lists what a filter shows and hides of everything with a price, and what a changed filter adds and hides
- `wombgifts.py`: today's prices for the Wombgifts tab, and which Genesis Tree pays best
- `database_page.py`: fills the Database section of your app with every table; runs by itself after a job
- `trade_link.py`: a trade site link for one item
- `trade_service.py`: books and counts live trade searches; off unless you allow them

## Game data

- `get.py`: downloads any kind of game data that is missing or old
- `db.py`: any question across all the game tables
- `table_model.py`: whether every table links to the others with real keys, a list of those links, and which names fit nothing
- `records.py`: any question across everything saved: prices, verdicts, tests
- `monsters.py`: a monster's life, damage and resistances

## Upkeep

Agents run these to look after the toolkit, not to answer you.

- Setup and checks: `setup_toolkit.py`, `check.py`, `private_check.py`, `trade_paths.py`, `layers.py`, `job_watch.py`, `toolkit.py`, `paths.py`
- Library pages: `land.py`, `review_page.py`, `review_queue.py`, `datasets.py`
- After a patch or Path of Building update: `patch_effects.py`, `official_notes.py`, `pob_sync.py`, `rerun_builds.py`, `recheck.py`,
  `weights_carry.py`, `modifier_diff.py`, `tree_diff.py`
- Behind other commands: `ask.py`, `mcp_server.py`, `pob_headless.py`, `agent_brief.py`, `try_model.py`
- Collecting data: `poe2db_uniques.py`, `poe2db_gems.py` (gems Path of Building lacks), `poe2db_modpools.py`, `poe2db_modscan.py`, `repoe_items_capture.py`, `pob_items_capture.py`,
  `pob_uniques_capture.py`, `prices_capture.py`, `prices_backfill.py`
- Building tables: `ascendancy_build.py`, `client_tables.py`, `creators_build.py`, `gem_catalogue.py`, `item_catalogue_build.py`,
  `keywords_build.py`, `ladder_build.py`, `ladder_tree_build.py`, `passives_build.py`, `pob_facts.py`, `pob_names_build.py`, `prices_build.py`,
  `trade_data_build.py`, `uniques_build.py`

## When something isn't in the data

A command names what is missing, for example "no item mod matches". The agent then makes its own decision and says that it is its own.
